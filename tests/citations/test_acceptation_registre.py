"""Tests d'acceptation de C5, critères C5-1, C5-2 et C5-6 : le registre, le refus d'un fait sans
source, les fonctions du paquet.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`).
"""

from __future__ import annotations

import pytest

from .montage import (
    CHAUDIERE,
    CITATION_ABSENTE,
    CITATION_ENTRETIEN,
    RAISONS,
    ecrire,
    fait,
    lot_vert,
    module,
    raisons,
    refus_de,
    registre,
    sans,
    verifier,
)

# ---------------------------------------------------------------- C5-1


def test_c5_1_un_lot_de_faits_sources_est_verifie(tmp_path):
    rapport = verifier(lot_vert(tmp_path))
    assert rapport["faits"] == 3
    assert rapport["verifies"] == ["chaudiere", "entretien", "loyer"]
    assert rapport["refuses"] == []


def test_c5_1_la_source_relative_part_du_registre(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    ecrire(vault / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        vault / "registres" / "faits.md",
        [fait("relatif", "../sources/chaudiere.md", CITATION_ENTRETIEN)],
    )
    # Le même chemin, lu depuis le dossier courant, tomberait sur un autre fichier, sans la
    # citation et hors de la racine.
    ecrire(tmp_path / "sources" / "chaudiere.md", "Un autre texte, sans la citation.\n")
    (tmp_path / "ailleurs").mkdir()
    monkeypatch.chdir(tmp_path / "ailleurs")
    assert raisons(verifier(reg, racine=str(vault))) == {"relatif": []}


def test_c5_1_le_tilde_se_developpe(tmp_path, monkeypatch):
    maison = tmp_path / "maison"
    monkeypatch.setenv("HOME", str(maison))
    ecrire(maison / "notes" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        maison / "registres" / "faits.md",
        [fait("tilde", "~/notes/chaudiere.md", CITATION_ENTRETIEN)],
    )
    assert raisons(verifier(reg, racine=str(maison))) == {"tilde": []}


def test_c5_1_les_champs_en_plus_sont_ignores(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    complet = {
        **fait("complet", "sources/chaudiere.md", CITATION_ENTRETIEN),
        "date": "2026-11-16",
        "adresse": "https://exemple.org/chaudiere",
        "etiquettes": ["maison", "entretien"],
    }
    reg = registre(tmp_path / "faits.md", [complet])
    assert raisons(verifier(reg)) == {"complet": []}


def test_c5_1_un_fait_sans_id_se_nomme_par_son_titre(tmp_path):
    reg = registre(
        tmp_path / "faits.md",
        [("chaudiere-2026 · La révision", {"fait": "La chaudière est révisée."})],
    )
    rapport = verifier(reg)
    assert [r["fait"] for r in rapport["refuses"]] == ["chaudiere-2026"]


# ---------------------------------------------------------------- C5-2

SANS_SOURCE = {
    "source absente": None,
    "source nulle": "nulle",
    "source vide": "",
    "source de blancs": "   ",
    "source nombre": 42,
    "source liste": ["sources/chaudiere.md"],
}


@pytest.mark.parametrize("cas", sorted(SANS_SOURCE))
def test_c5_2_un_fait_sans_source_est_refuse(tmp_path, cas):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    valeur = SANS_SOURCE[cas]
    donnees = fait("orphelin", "x", CITATION_ENTRETIEN)
    if valeur is None:
        donnees = sans(donnees, "source")
    elif valeur == "nulle":
        donnees["source"] = None
    else:
        donnees["source"] = valeur
    reg = registre(
        tmp_path / "faits.md",
        [donnees, fait("source", "sources/chaudiere.md", CITATION_ENTRETIEN)],
    )
    rapport = verifier(reg)
    assert raisons(rapport) == {"orphelin": ["sans_source"], "source": []}
    attendue = valeur if isinstance(valeur, str) and valeur != "nulle" else None
    assert refus_de(rapport, "orphelin")["source"] == attendue


def test_c5_2_les_manques_de_forme_se_cumulent(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    complet = fait("x", "sources/chaudiere.md", CITATION_ENTRETIEN)
    reg = registre(
        tmp_path / "faits.md",
        [
            {"id": "nu"},
            {**sans(complet, "fait"), "id": "sans-fait"},
            {**complet, "id": "citation-vide", "citation": "  "},
            {**complet, "id": "citation-liste", "citation": [CITATION_ENTRETIEN]},
            {**complet, "id": "fait-nombre", "fait": 2027},
            {**sans(complet, "source", "citation"), "id": "deux-manques"},
        ],
    )
    assert raisons(verifier(reg)) == {
        "nu": ["sans_fait", "sans_source", "sans_citation"],
        "sans-fait": ["sans_fait"],
        "citation-vide": ["sans_citation"],
        "citation-liste": ["sans_citation"],
        "fait-nombre": ["sans_fait"],
        "deux-manques": ["sans_source", "sans_citation"],
    }


def test_c5_2_un_bloc_illisible_est_refuse_sans_arreter_les_autres(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [
            fait("avant", "sources/chaudiere.md", CITATION_ENTRETIEN),
            ("casse · Un bloc cassé", "fait: [non fermé\nsource: x\n"),
            ("liste · Un bloc qui n'est pas une table", "- un\n- deux\n"),
            fait("apres", "sources/chaudiere.md", CITATION_ENTRETIEN),
        ],
    )
    rapport = verifier(reg)
    assert rapport["faits"] == 4
    assert raisons(rapport) == {
        "avant": [],
        "casse": ["entree_illisible"],
        "liste": ["entree_illisible"],
        "apres": [],
    }


def test_c5_2_la_forme_passe_avant_la_source(tmp_path):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [
            sans(fait("distante", "https://exemple.org/chaudiere", "x"), "citation"),
            sans(fait("absente", "sources/chaudiere.md", CITATION_ABSENTE), "fait"),
            sans(fait("introuvable", "sources/absente.md", "x"), "fait", "citation"),
        ],
    )
    assert raisons(verifier(reg)) == {
        "distante": ["sans_citation"],
        "absente": ["sans_fait"],
        "introuvable": ["sans_fait", "sans_citation"],
    }


def test_c5_2_la_liste_fermee_des_raisons():
    assert tuple(module().RAISONS) == RAISONS


# ---------------------------------------------------------------- C5-6


def test_c5_6_les_fonctions_du_paquet():
    citations = module()
    for nom in ("cle", "citation_dans", "verifier"):
        assert callable(getattr(citations, nom, None)), nom
    assert isinstance(citations.MOTS_MIN, int)
    assert isinstance(citations.RAISONS, tuple)


def test_c5_6_verifier_rend_le_rapport(tmp_path):
    reg = lot_vert(tmp_path)
    texte = reg.read_text(encoding="utf-8")
    reg.write_text(
        texte
        + "## absent · Un fait sans appui\n\n```yaml\n"
        + "id: absent\nfait: La chaudière est neuve.\nsource: sources/chaudiere.md\n"
        + f"citation: {CITATION_ABSENTE}\n```\n",
        encoding="utf-8",
    )
    rapport = verifier(reg)
    assert set(rapport) == {"registre", "faits", "verifies", "refuses"}
    assert rapport["registre"] == str(reg)
    assert rapport["faits"] == len(rapport["verifies"]) + len(rapport["refuses"]) == 4
    assert rapport["refuses"] == [
        {
            "fait": "absent",
            "raisons": ["citation_absente"],
            "source": "sources/chaudiere.md",
        }
    ]


USAGES_FAUX = (
    "registre introuvable",
    "registre sans en-tête",
    "racine qui est un fichier",
)


@pytest.mark.parametrize("cas", USAGES_FAUX)
def test_c5_6_verifier_leve_pour_un_usage_faux(tmp_path, cas):
    reg = lot_vert(tmp_path)
    options = {}
    if cas == "registre introuvable":
        reg = tmp_path / "absent.md"
    elif cas == "registre sans en-tête":
        reg = registre(
            tmp_path / "nu.md",
            [fait("f", "sources/chaudiere.md", CITATION_ENTRETIEN)],
            entete=False,
        )
    else:
        options["racine"] = str(tmp_path / "sources" / "chaudiere.md")
    with pytest.raises(ValueError):
        verifier(reg, **options)
