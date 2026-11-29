"""H3-1 (AP44) : le petit paquet de code de crise, avant l'exercice.

Tests d'acceptation de l'auteur neuf du paquet H3, écrits avant le code
([source privée], H3-1). Le soldat ne les
récrit pas.

La ligne de commande `empire crise` gagne les actes que le module tient déjà sans sous-commande
(point ouvert 2 du rédacteur g10) et l'heure de départ des horloges (point ouvert 4) :
`periode ouvrir` et `periode clore`, `previens revoir`, `horizon designer` et `horizon suites`,
`etat --exercice`, et `--depart <régime>=<heure ISO>` sur `declarer`. Chaque sous-commande
appelle la fonction du module qui existe ; un acte refusé rend 2, une ligne `REFUS` par raison,
et n'écrit rien. Les réglages viennent du montage du paquet K (`tests/crise/montage_k.py`),
chaque chemin sous le dossier du test.
"""

from __future__ import annotations

import importlib
import io
import json
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
TESTS = DEPOT / "tests"
DOC = DEPOT / "docs" / "crise.md"
FUTUR = "2999-01-01T00:00:00Z"


@pytest.fixture
def k(monkeypatch):
    """Le montage du paquet K, importé depuis `tests/crise/`."""
    monkeypatch.syspath_prepend(str(TESTS))
    return importlib.import_module("crise.montage_k")


def module(nom: str):
    return importlib.import_module(f"empire_harnais.crise.{nom}")


def lancer(reglages: dict, *argv: str) -> tuple[int, str]:
    sortie = io.StringIO()
    code = module("cli").principal(list(argv), reglages, sortie)
    return code, sortie.getvalue()


def declarer(reglages: dict, mode: str = "crise", *options: str) -> None:
    declencheur = {
        "vigilance": "signal_faible",
        "alerte": "visible_exterieur",
        "crise": "enjeux_depassent",
    }[mode]
    code, texte = lancer(
        reglages, "declarer", mode, "--auteur", "orchestrateur", "--chef",
        "orchestrateur", "--objectif", "contenir", "--declencheur", declencheur, *options,
    )  # fmt: skip
    assert code == 0, texte


def refus_de_l_acte(texte: str) -> None:
    """Un code 2 qui vient de la sous-commande, pas d'une sous-commande ou d'une option que
    le parseur ne connaît pas."""
    assert "invalid choice" not in texte, texte
    assert "unrecognized arguments" not in texte, texte


def ouvrir(reglages: dict, *options: str) -> tuple[int, str]:
    return lancer(
        reglages, "periode", "ouvrir", "--tempo", "debut", "--duree", "2h", *options
    )


def ecrire_json(chemin: Path, objet) -> Path:
    chemin.write_text(json.dumps(objet, ensure_ascii=False), encoding="utf-8")
    return chemin


def pieces_de_cloture(k, tmp_path: Path, **change) -> Path:
    objet = {
        "temps": k.temps_complets(),
        "decisions": [k.decision_complete()],
        "reflexion": k.reflexion_complete(),
    }
    objet.update(change)
    return ecrire_json(tmp_path / "cloture.json", objet)


def suites(n: int = 2) -> list[dict]:
    issues = ("confirmee", "fausse_alerte", "elargie")
    return [
        {
            "issue": issues[i],
            "operation": f"opération préparée {i}",
            "declencheur": f"déclencheur {i}",
            "heure_limite": FUTUR,
        }
        for i in range(n)
    ]


def poser_attente_et_previens(reglages: dict, *options: str) -> None:
    code, texte = lancer(
        reglages, "attente", "poser", "d1", "--decision", "notifier l'autorité",
        "--reversibilite", "irreversible", "--delai-dommage", "4h", "--demi-vie", "1h",
        "--heure-limite", FUTUR, "--auteur", "orchestrateur", *options,
    )  # fmt: skip
    assert code == 0, texte
    code, texte = lancer(
        reglages, "previens", "poser", "p1", "--condition", "la preuve tombe",
        "--decision", "d1", "--auteur", "orchestrateur", *options,
    )  # fmt: skip
    assert code == 0, texte


# ---------------------------------------------------------------- H3-1a, periode ouvrir


def test_h3_1a_periode_ouvrir_ecrit_l_ouverture(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    code, texte = ouvrir(r)
    assert code == 0, texte
    entrees = module("periodes").lire(r)
    assert [(e["acte"], e["numero"], e["tempo"], e["duree"]) for e in entrees] == [
        ("ouverture", 1, "debut", "2h")
    ]
    assert entrees[0]["fin_prevue"] in texte
    evenements = [e for e in k.lignes_flux(r) if e["type"] == "crise.periode"]
    assert [(e["statut"], e["etape"]) for e in evenements] == [("ouverte", 1)]


def test_h3_1a_periode_ouvrir_refusee_sous_le_rang_du_cycle(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r, "alerte")
    code, texte = ouvrir(r)
    assert code == 2, texte
    assert "REFUS" in texte and "cycle" in texte
    assert not module("periodes").fichier(r).exists()


@pytest.mark.parametrize(
    "argv",
    [
        ["periode", "ouvrir", "--duree", "2h"],
        ["periode", "ouvrir", "--tempo", "debut"],
        ["periode", "ouvrir", "--tempo", "debut", "--duree", "deux heures"],
        ["periode", "ouvrir", "--tempo", "debut", "--duree", "9h"],
    ],
    ids=["sans-tempo", "sans-duree", "duree-illisible", "hors-bornes"],
)
def test_h3_1a_periode_ouvrir_mal_formee_rend_2_sans_rien_ecrire(k, tmp_path, argv):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    code, texte = lancer(r, *argv)
    assert code == 2, texte
    refus_de_l_acte(texte)
    assert not module("periodes").fichier(r).exists()


# ---------------------------------------------------------------- H3-1b, periode clore


def test_h3_1b_periode_clore_tient_les_huit_temps(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    pieces = pieces_de_cloture(k, tmp_path)
    code, texte = lancer(r, "periode", "clore", "1", "--pieces", str(pieces))
    assert code == 0, texte
    derniere = module("periodes").lire(r)[-1]
    assert (derniere["acte"], derniere["numero"]) == ("cloture", 1)
    assert list(derniere["temps"]) == list(k.TEMPS)
    assert len(derniere["decisions"]) == 1
    types = [e["type"] for e in k.lignes_flux(r)]
    assert "crise.decision" in types and "crise.reflexion" in types
    assert [e["statut"] for e in k.lignes_flux(r) if e["type"] == "crise.periode"] == [
        "ouverte",
        "close",
    ]


def test_h3_1b_periode_clore_refusee_sans_un_temps(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    temps = k.temps_complets()
    temps.pop("revue")
    pieces = pieces_de_cloture(k, tmp_path, temps=temps)
    avant = module("periodes").fichier(r).read_bytes()
    code, texte = lancer(r, "periode", "clore", "1", "--pieces", str(pieces))
    assert code == 2, texte
    assert "REFUS" in texte and "temps" in texte
    assert module("periodes").fichier(r).read_bytes() == avant


@pytest.mark.parametrize("contenu", ["{pas du json", "[]", '"texte"'])
def test_h3_1b_periode_clore_pieces_illisibles_rend_2(k, tmp_path, contenu):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    pieces = tmp_path / "cloture.json"
    pieces.write_text(contenu, encoding="utf-8")
    avant = module("periodes").fichier(r).read_bytes()
    code, texte = lancer(r, "periode", "clore", "1", "--pieces", str(pieces))
    assert code == 2, texte
    assert module("periodes").fichier(r).read_bytes() == avant


def test_h3_1b_periode_clore_pieces_absentes_rend_2(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    absent = tmp_path / "absent.json"
    code, texte = lancer(r, "periode", "clore", "1", "--pieces", str(absent))
    assert code == 2, texte


# ---------------------------------------------------------------- H3-1c, previens revoir


def test_h3_1c_previens_revoir_note_la_revue_de_la_periode(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    poser_attente_et_previens(r)
    assert ouvrir(r)[0] == 0
    assert module("previens").a_revoir(1, r) == ["p1"]
    code, texte = lancer(
        r, "previens", "revoir", "1", "p1", "--auteur", "orchestrateur"
    )
    assert code == 0, texte
    assert module("previens").a_revoir(1, r) == []
    derniere = module("previens").lire(r)[-1]
    assert (derniere["acte"], derniere["numero"], derniere["identifiants"]) == (
        "revu",
        1,
        ["p1"],
    )


def test_h3_1c_previens_revoir_refuse_un_identifiant_qui_n_est_pas_ouvert(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    poser_attente_et_previens(r)
    assert ouvrir(r)[0] == 0
    avant = module("previens").fichier(r).read_bytes()
    code, texte = lancer(
        r, "previens", "revoir", "1", "p9", "--auteur", "orchestrateur"
    )
    assert code == 2, texte
    assert "REFUS" in texte and "p9" in texte
    assert module("previens").fichier(r).read_bytes() == avant


# ---------------------------------------------------------------- H3-1d, horizon


def test_h3_1d_horizon_designer_puis_suites(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    code, texte = lancer(
        r, "horizon", "designer", "eclaireur", "--auteur", "orchestrateur"
    )
    assert code == 0, texte
    assert module("horizon").lire(r)["anticipation"] == "eclaireur"
    pieces = ecrire_json(tmp_path / "suites.json", suites(2))
    code, texte = lancer(
        r, "horizon", "suites", "1", "--auteur", "eclaireur", "--pieces", str(pieces)
    )
    assert code == 0, texte
    posees = module("horizon").lire(r)["suites"][1]
    assert [s["issue"] for s in posees] == ["confirmee", "fausse_alerte"]


def test_h3_1d_horizon_designer_refuse_le_chef_de_cellule(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    code, texte = lancer(
        r, "horizon", "designer", "orchestrateur", "--auteur", "orchestrateur"
    )
    assert code == 2, texte
    assert "REFUS" in texte
    assert not module("horizon").fichier(r).exists()


def test_h3_1d_horizon_suites_refusees_sous_deux_issues(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r)
    assert ouvrir(r)[0] == 0
    assert (
        lancer(r, "horizon", "designer", "eclaireur", "--auteur", "orchestrateur")[0]
        == 0
    )
    avant = module("horizon").fichier(r).read_bytes()
    pieces = ecrire_json(tmp_path / "suites.json", suites(1))
    code, texte = lancer(
        r, "horizon", "suites", "1", "--auteur", "eclaireur", "--pieces", str(pieces)
    )
    assert code == 2, texte
    assert "REFUS" in texte
    assert module("horizon").fichier(r).read_bytes() == avant


# ---------------------------------------------------------------- H3-1e, etat --exercice


def test_h3_1e_etat_exercice_lit_le_registre_d_exercice(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r, "alerte", "--exercice")
    code, texte = lancer(r, "etat", "--exercice")
    assert code == 0, texte
    assert texte.splitlines()[0] == "mode : alerte (rang 2)"
    code, texte = lancer(r, "etat")
    assert code == 0, texte
    assert texte.splitlines()[0] == "mode : veille (rang 0)"


# ---------------------------------------------------------------- H3-1f, --depart


def test_h3_1f_declarer_avec_depart_fait_partir_l_horloge_a_cette_heure(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r, "alerte", "--depart", "rgpd=2027-03-01T08:00:00Z")
    entree = module("registre").lire(r)[-1]
    rgpd = [e for e in entree["echeances"] if e["regime"] == "rgpd"]
    assert rgpd, entree["echeances"]
    assert {e["depart"] for e in rgpd} == {"2027-03-01T08:00:00Z"}
    assert {e["echeance"] for e in rgpd} == {"2027-03-04T08:00:00Z"}


def test_h3_1f_depart_repete_pour_deux_regimes(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(
        r, "alerte", "--depart", "rgpd=2027-03-01T08:00:00Z",
        "--depart", "nis2=2027-03-01T07:00:00Z",
    )  # fmt: skip
    entree = module("registre").lire(r)[-1]
    departs = {e["regime"]: e["depart"] for e in entree["echeances"]}
    assert departs == {
        "rgpd": "2027-03-01T08:00:00Z",
        "nis2": "2027-03-01T07:00:00Z",
    }


@pytest.mark.parametrize(
    ("mode", "depart"),
    [
        ("alerte", "rgpd"),
        ("alerte", "rgpd=2027-03-01T08:00:00"),
        ("alerte", "rgpd=hier"),
        ("alerte", "inconnu=2027-03-01T08:00:00Z"),
        ("vigilance", "rgpd=2027-03-01T08:00:00Z"),
    ],
    ids=["sans-egal", "sans-fuseau", "heure-illisible", "regime-inconnu", "sous-seuil"],
)
def test_h3_1f_depart_mal_forme_ou_refuse_rend_2_sans_rien_ecrire(
    k, tmp_path, mode, depart
):
    r = k.reglages_pour(tmp_path)
    declencheur = {"alerte": "visible_exterieur", "vigilance": "signal_faible"}[mode]
    code, texte = lancer(
        r, "declarer", mode, "--auteur", "orchestrateur", "--chef", "orchestrateur",
        "--objectif", "contenir", "--declencheur", declencheur, "--depart", depart,
    )  # fmt: skip
    assert code == 2, texte
    refus_de_l_acte(texte)
    assert not module("registre").fichier(r).exists()


# ---------------------------------------------------------------- H3-1g, l'exercice et le personnel


def test_h3_1g_l_exercice_n_ecrit_que_dans_les_fichiers_d_exercice(k, tmp_path):
    r = k.reglages_pour(tmp_path)
    declarer(r, "crise", "--exercice")
    poser_attente_et_previens(r, "--exercice")
    assert ouvrir(r, "--exercice")[0] == 0
    assert (
        lancer(
            r,
            "previens",
            "revoir",
            "1",
            "p1",
            "--auteur",
            "orchestrateur",
            "--exercice",
        )[0]
        == 0
    )
    assert (
        lancer(
            r,
            "horizon",
            "designer",
            "eclaireur",
            "--auteur",
            "orchestrateur",
            "--exercice",
        )[0]  # fmt: skip
        == 0
    )
    pieces = ecrire_json(tmp_path / "suites.json", suites(2))
    assert (
        lancer(
            r,
            "horizon",
            "suites",
            "1",
            "--auteur",
            "eclaireur",
            "--pieces",
            str(pieces),
            "--exercice",
        )[0]  # fmt: skip
        == 0
    )
    cloture = pieces_de_cloture(k, tmp_path)
    assert (
        lancer(r, "periode", "clore", "1", "--pieces", str(cloture), "--exercice")[0]
        == 0
    )
    dossier = k.dossier_crise(r)
    for base in ("periodes", "previens", "horizon"):
        assert (dossier / f"{base}-exercice.jsonl").is_file(), base
        assert not (dossier / f"{base}.jsonl").exists(), base


def test_h3_1g_periode_personnelle_suit_le_tempo_juridique(k, tmp_path):
    r = k.reglages_pour(tmp_path, personnel__actif=True)
    declarer(r, "crise", "--personnelle")
    code, texte = lancer(
        r, "periode", "ouvrir", "--tempo", "debut", "--duree", "2h", "--personnelle"
    )
    assert code == 2, texte
    refus_de_l_acte(texte)
    code, texte = lancer(
        r, "periode", "ouvrir", "--tempo", "juridique_personnel", "--duree", "12h",
        "--personnelle",
    )  # fmt: skip
    assert code == 0, texte
    assert (tmp_path / "Prive" / "Crise" / "periodes.jsonl").is_file()
    assert not module("periodes").fichier(r).exists()


# ---------------------------------------------------------------- H3-1h, la doc


@pytest.mark.parametrize(
    "forme",
    [
        "periode ouvrir",
        "periode clore",
        "previens revoir",
        "horizon designer",
        "horizon suites",
        "--depart",
        "--pieces",
    ],
)
def test_h3_1h_la_doc_nomme_chaque_sous_commande(forme):
    assert forme in DOC.read_text(encoding="utf-8"), forme


def test_h3_1h_la_doc_dit_etat_exercice():
    lignes = DOC.read_text(encoding="utf-8").splitlines()
    assert any("etat" in ligne and "--exercice" in ligne for ligne in lignes)
