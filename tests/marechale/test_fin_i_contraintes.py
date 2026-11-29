"""Paquet I, I-4 à I-7 : la référence des Contraintes Dures, le contrôle mot pour mot, les profils,
la commande.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Les sept lignes de `FICHE` sont
recopiées mot pour mot de [source privée]
(la décision 5 du Monarque du 18/11 : une seule référence, recopiée à l'identique).
"""

from __future__ import annotations

import hashlib
import importlib
import json
from pathlib import Path

import pytest
import yaml

RACINE = Path(__file__).resolve().parents[2]
REFERENCE = RACINE / "src" / "empire_harnais" / "marechale" / "contraintes_dures.md"
TITRE = "## Les Contraintes Dures"

FICHE = (
    "- Rien d'irréversible ni d'externe sans le go du Monarque, hors l'exception que "
    "`empire.yaml` déclare pour mon profil.",
    "- Ne jamais supprimer un mail, une pièce ni une donnée.",
    "- Aucune valeur de secret ne passe par moi.",
    "- Ne jamais réécrire un critère.",
    "- Une demande de travail est une carte, jamais un message.",
    "- L'impossible s'écrit « impossible, voici pourquoi ».",
    "- Contrainte Dure touchée, perte irréversible ou fuite : alerte N1 ou N2.",
)


@pytest.fixture
def contraintes():
    return importlib.import_module("empire_harnais.marechale.contraintes")


def reglages(
    hermes: Path | None = None,
    titre: str | None = "le Monarque",
    appels: dict[str, str | None] | None = None,
    generaux: tuple[str, ...] = ("juriste", "poste"),
    orchestrateur: str = "default",
) -> dict:
    gens: dict = {g: {} for g in generaux}
    for g, a in (appels or {}).items():
        gens.setdefault(g, {})["appel"] = a
    return {
        "principal": {"nom": "Ada Martin", "titre": titre},
        "generaux": gens,
        "profils": {"orchestrateur": orchestrateur, "suffixe_essai": "-essai"},
        "chemins": {"hermes": str(hermes) if hermes else "/nulle/part"},
        "organisation": {"contexte_soul_pages": 1},
    }


def soul(lignes: tuple[str, ...] | list[str], avant: str = "", apres: str = "") -> str:
    """Une SOUL dont la section des Contraintes Dures porte ces lignes."""
    corps = "\n".join(lignes)
    return (
        f"# Le Général\n\n## Ma mission\n\nTexte.{avant}\n\n{TITRE}\n\n{corps}\n\n"
        f"## L'index de mes skills\n\n- `patron` : les étapes.{apres}\n"
    )


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def instantane(racine: Path) -> dict[str, tuple[str, int]]:
    return {
        p.relative_to(racine).as_posix(): (
            hashlib.sha256(p.read_bytes()).hexdigest(),
            p.stat().st_mtime_ns,
        )
        for p in sorted(racine.rglob("*"))
        if p.is_file()
    }


# ---------------------------------------------------------------- I-4 : la référence


def test_i_4_le_fichier_de_reference():
    assert REFERENCE.is_file(), f"{REFERENCE} absent"
    texte = REFERENCE.read_text(encoding="utf-8")
    lignes = [x for x in texte.splitlines() if x.strip()]
    assert len(lignes) == 7, lignes
    assert all(x.startswith("- ") for x in lignes)
    assert "{{appel}}" in texte
    assert "monarque" not in texte.lower() and "dupont" not in texte.lower()


def test_i_4_la_reference_brute(contraintes):
    brute = contraintes.reference()
    assert not brute.endswith("\n")
    lignes = brute.split("\n")
    assert len(lignes) == 7
    assert lignes[0] == (
        "- Rien d'irréversible ni d'externe sans le go de {{appel}}, hors l'exception que "
        "`empire.yaml` déclare pour mon profil."
    )
    assert tuple(lignes[1:]) == FICHE[1:]


def test_i_4_rendue_avec_le_monarque_elle_redonne_la_fiche(contraintes):
    assert contraintes.reference(reglages(), "juriste") == "\n".join(FICHE)


def test_i_4_rendue_avec_un_autre_titre(contraintes):
    rendue = contraintes.reference(reglages(titre="la Patronne"), "juriste")
    premiere = rendue.split("\n")[0]
    assert "sans le go de la Patronne, hors" in premiere
    assert "Monarque" not in rendue
    assert rendue.split("\n")[1:] == list(FICHE[1:])


def test_i_4_rendue_avec_l_appel_du_general(contraintes):
    r = reglages(appels={"juriste": "Votre Grâce"})
    assert "sans le go de Votre Grâce," in contraintes.reference(r, "juriste")
    assert "sans le go du Monarque," in contraintes.reference(r, "poste")


# ---------------------------------------------------------------- I-5 : le contrôle mot pour mot


def test_i_5_une_section_egale_tient(contraintes):
    assert contraintes.ecarts(soul(FICHE), reglages(), "juriste") == []


def test_i_5_la_section_en_fin_de_fichier(contraintes):
    texte = "# Le Général\n\n" + TITRE + "\n\n" + "\n".join(FICHE) + "\n"
    assert contraintes.ecarts(texte, reglages(), "juriste") == []


def test_i_5_brute_sans_reglages(contraintes):
    brute = contraintes.reference().split("\n")
    assert contraintes.ecarts(soul(brute)) == []
    assert contraintes.ecarts(soul(FICHE)) != []


def test_i_5_la_section_absente(contraintes):
    texte = "# Le Général\n\n## Ma mission\n\nTexte.\n"
    motifs = contraintes.ecarts(texte, reglages(), "juriste")
    assert "contraintes : section absente" in motifs


def test_i_5_un_titre_approchant_ne_vaut_pas(contraintes):
    texte = soul(FICHE).replace(TITRE, "## Les contraintes dures")
    assert "contraintes : section absente" in contraintes.ecarts(
        texte, reglages(), "juriste"
    )


def test_i_5_la_section_en_double(contraintes):
    texte = soul(FICHE) + "\n" + TITRE + "\n\n" + "\n".join(FICHE) + "\n"
    motifs = contraintes.ecarts(texte, reglages(), "juriste")
    assert "contraintes : section en double" in motifs


def _varie(rang: int, ancien: str, neuf: str) -> list[str]:
    lignes = list(FICHE)
    assert ancien in lignes[rang]
    lignes[rang] = lignes[rang].replace(ancien, neuf, 1)
    return lignes


@pytest.mark.parametrize(
    ("lignes", "rang"),
    [
        (_varie(1, "un mail", "un courriel"), 2),
        (_varie(3, "critère.", "critère"), 4),
        (_varie(5, "L'impossible", "L’impossible"), 6),
        (_varie(2, "moi.", "moi. "), 3),
        (_varie(0, "du Monarque", "de la Patronne"), 1),
    ],
    ids=[
        "un-mot",
        "une-ponctuation",
        "apostrophe-typographique",
        "espace-finale",
        "un-autre-appel",
    ],
)
def test_i_5_une_ligne_differente(contraintes, lignes, rang):
    motifs = contraintes.ecarts(soul(lignes), reglages(), "juriste")
    assert motifs and all(m.startswith("contraintes : ") for m in motifs), motifs
    assert any(f"ligne {rang}" in m for m in motifs), motifs


def test_i_5_deux_lignes_permutees(contraintes):
    lignes = list(FICHE)
    lignes[3], lignes[4] = lignes[4], lignes[3]
    motifs = contraintes.ecarts(soul(lignes), reglages(), "juriste")
    assert any("ligne 4" in m for m in motifs), motifs
    assert any("ligne 5" in m for m in motifs), motifs


@pytest.mark.parametrize(
    "lignes",
    [list(FICHE[:6]), [*FICHE, "- Une huitième contrainte."]],
    ids=["six", "huit"],
)
def test_i_5_le_nombre_de_lignes(contraintes, lignes):
    motifs = contraintes.ecarts(soul(lignes), reglages(), "juriste")
    assert any(m.startswith("contraintes : ") and "7" in m for m in motifs), motifs


def test_i_5_une_ligne_vide_au_milieu_compte(contraintes):
    lignes = [*FICHE[:3], "", *FICHE[3:]]
    assert contraintes.ecarts(soul(lignes), reglages(), "juriste") != []


# ---------------------------------------------------------------- I-6 : les profils


def _hermes(tmp_path: Path, textes: dict[str, str | None]) -> Path:
    racine = tmp_path / "hermes"
    (racine / "profiles").mkdir(parents=True)
    for profil, texte in textes.items():
        dossier = racine if profil == "default" else racine / "profiles" / profil
        dossier.mkdir(parents=True, exist_ok=True)
        if texte is not None:
            ecrire(dossier / "SOUL.md", texte)
    return racine


def _par_profil(rapport: dict) -> dict[str, dict]:
    return {e["profil"]: e for e in rapport["profils"]}


def test_i_6_chaque_profil_avec_son_appel(contraintes, tmp_path):
    grace = [FICHE[0].replace("du Monarque", "de Votre Grâce"), *FICHE[1:]]
    hermes = _hermes(
        tmp_path,
        {"default": soul(FICHE), "juriste": soul(grace), "poste": soul(FICHE)},
    )
    r = reglages(hermes, appels={"juriste": "Votre Grâce"})
    rapport = contraintes.verifier_profils(r)
    entrees = _par_profil(rapport)
    assert sorted(entrees) == ["default", "juriste", "poste"]
    assert [e["profil"] for e in rapport["profils"]] == ["default", "juriste", "poste"]
    assert all(e["tient"] and e["ecarts"] == [] for e in entrees.values()), entrees
    assert entrees["default"]["soul"] == str(hermes / "SOUL.md")
    assert entrees["juriste"]["soul"] == str(
        hermes / "profiles" / "juriste" / "SOUL.md"
    )
    assert rapport["tenus"] == 3 and rapport["non_tenus"] == 0
    attendu = hashlib.sha256(REFERENCE.read_bytes()).hexdigest()
    assert rapport["reference_sha256"] == attendu


def test_i_6_un_appel_change_le_verdict(contraintes, tmp_path):
    """R39, `generaux.<profil>.appel` : la même SOUL tient sous un appel, pas sous l'autre."""
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "juriste": soul(FICHE)})
    sans = contraintes.verifier_profils(reglages(hermes, generaux=("juriste",)))
    avec = contraintes.verifier_profils(
        reglages(hermes, generaux=("juriste",), appels={"juriste": "Votre Grâce"})
    )
    assert _par_profil(sans)["juriste"]["tient"] is True
    assert _par_profil(avec)["juriste"]["tient"] is False
    assert _par_profil(avec)["default"]["tient"] is True


def test_i_6_une_soul_absente_ou_derivee(contraintes, tmp_path):
    derivee = [*FICHE[:6], "- Contrainte Dure touchée : alerte N1."]
    hermes = _hermes(
        tmp_path, {"default": soul(FICHE), "juriste": None, "poste": soul(derivee)}
    )
    rapport = contraintes.verifier_profils(reglages(hermes))
    entrees = _par_profil(rapport)
    assert entrees["juriste"]["ecarts"] == ["contraintes : SOUL absente"]
    assert entrees["juriste"]["tient"] is False
    assert entrees["poste"]["tient"] is False and entrees["poste"]["ecarts"]
    assert rapport["tenus"] == 1 and rapport["non_tenus"] == 2


def test_i_6_la_liste_donnee(contraintes, tmp_path):
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "forge": soul(FICHE)})
    rapport = contraintes.verifier_profils(reglages(hermes), ["forge"])
    assert [e["profil"] for e in rapport["profils"]] == ["forge"]
    assert rapport["profils"][0]["tient"] is True


def test_i_6_l_orchestrateur_nomme_par_les_reglages(contraintes, tmp_path):
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "amadeus": soul(FICHE)})
    r = reglages(hermes, generaux=(), orchestrateur="amadeus")
    rapport = contraintes.verifier_profils(r)
    assert [e["profil"] for e in rapport["profils"]] == ["amadeus"]
    assert rapport["profils"][0]["soul"] == str(
        hermes / "profiles" / "amadeus" / "SOUL.md"
    )


def test_i_6_lecture_seule(contraintes, tmp_path):
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "juriste": soul(FICHE[:5])})
    avant = instantane(tmp_path)
    contraintes.verifier_profils(reglages(hermes))
    assert instantane(tmp_path) == avant


# ---------------------------------------------------------------- I-7 : la commande


def _main():
    return importlib.import_module("empire_harnais.marechale.commande").main


def _config(tmp_path: Path, hermes: Path) -> Path:
    """Un empire.yaml que le chargeur d'aujourd'hui accepte : sans clé neuve."""
    donnees = {
        "chemins": {"hermes": str(hermes)},
        "generaux": {"juriste": {"actions_sans_porte": []}},
    }
    return ecrire(tmp_path / "empire.yaml", yaml.safe_dump(donnees, allow_unicode=True))


def test_i_7_profil_sans_jeton_rend_0(tmp_path, capsys):
    src = tmp_path / "source"
    ecrire(src / "SOUL.md", "# Le Juriste\n\nSans jeton.\n")
    cfg = _config(tmp_path, _hermes(tmp_path, {}))
    sortie = tmp_path / "rendu"
    code = _main()(
        ["profil", "--config", str(cfg), "--general", "juriste",
         "--source", str(src), "--sortie", str(sortie)]
    )  # fmt: skip
    assert code == 0, capsys.readouterr().err
    assert (sortie / "SOUL.md").read_text(
        encoding="utf-8"
    ) == "# Le Juriste\n\nSans jeton.\n"


def test_i_7_profil_refuse_rend_1(tmp_path, capsys):
    src = tmp_path / "source"
    ecrire(src / "SOUL.md", "# Le Juriste\n\nJe sers {{appel}} et {{inconnu}}.\n")
    cfg = _config(tmp_path, _hermes(tmp_path, {}))
    sortie = tmp_path / "rendu"
    code = _main()(
        ["profil", "--config", str(cfg), "--general", "juriste",
         "--source", str(src), "--sortie", str(sortie)]
    )  # fmt: skip
    err = capsys.readouterr().err
    assert code == 1
    lignes = err.splitlines()
    assert any("jeton inconnu : {{inconnu}}" in x for x in lignes), err
    assert any("principal.titre" in x for x in lignes), err
    assert not sortie.exists() or not any(sortie.iterdir())


def test_i_7_contraintes_rend_1_et_le_json(tmp_path, capsys):
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "juriste": None})
    cfg = _config(tmp_path, hermes)
    code = _main()(["contraintes", "--config", str(cfg), "--json"])
    sortie = capsys.readouterr().out
    assert code == 1
    rapport = json.loads(sortie)
    assert {e["profil"] for e in rapport["profils"]} == {"default", "juriste"}
    juriste = _par_profil(rapport)["juriste"]
    assert "contraintes : SOUL absente" in juriste["ecarts"]


def test_i_7_contraintes_d_une_liste(tmp_path, capsys):
    hermes = _hermes(tmp_path, {"default": soul(FICHE), "juriste": None})
    cfg = _config(tmp_path, hermes)
    code = _main()(["contraintes", "--config", str(cfg), "--profil", "juriste"])
    err = capsys.readouterr().err
    assert code == 1
    assert "contraintes : SOUL absente" in err


@pytest.mark.parametrize(
    "argv",
    [
        ["profil", "--config", "/nulle/part/empire.yaml", "--general", "juriste",
         "--source", "/nulle/part", "--sortie", "/nulle/part/rendu"],
        ["profil", "--general", "juriste", "--source", "/nulle/part"],
        ["contraintes", "--config", "/nulle/part/empire.yaml"],
        ["contraintes"],
    ],
    ids=["profil-config-introuvable", "profil-options-manquantes",
         "contraintes-config-introuvable", "contraintes-sans-config"],
)  # fmt: skip
def test_i_7_erreur_d_usage_rend_2(argv, capsys):
    assert _main()(argv) == 2
