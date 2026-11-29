"""Tests d'acceptation de C3, critères C3-10 à C3-12 : l'écart avec l'inventaire de J0 (R43).

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). La base est un extrait mot pour mot de
l'inventaire de J0 (`donnees/j0-extrait.md`) ; l'arbre en reproduit les comptes.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .arbre import (
    J0,
    arbre_j0,
    deriver_de_j0,
    ecrire_yaml,
    empire_yaml,
    lancer,
    lancer_json,
    modeles,
    recenser,
    skill,
)

ECARTS_DERIVES = {
    ("skill", "poste", "compte", 85, 84),
    ("mcp", "default", "compte", 1, 2),
    ("mcp", "default", "mcp:default:linear", False, True),
}


def _catalogue_j0(
    tmp_path: Path, modifier: Callable[[Path], None] | None = None
) -> tuple[Path, Path]:
    hermes = arbre_j0(tmp_path)
    if modifier is not None:
        modifier(hermes)
    config = empire_yaml(tmp_path, hermes)
    sortie = tmp_path / "sortie"
    assert recenser(config, sortie, "--modeles", str(modeles(tmp_path))) == 0
    return config, sortie / "catalogue.json"


def _ecarts(capsys, config: Path, cat: Path, *extra: str) -> tuple[int, dict]:
    return lancer_json(
        capsys, "ecarts", "--config", str(config), "--catalogue", str(cat),
        "--base", str(J0), *extra,
    )  # fmt: skip


def _projection(rapport: dict) -> set[tuple]:
    return {
        (e["type"], e["profil"], e["cle"], e["j0"], e["catalogue"])
        for e in rapport["ecarts"]
    }


def _explications(tmp_path: Path, explications: list[dict]) -> Path:
    return ecrire_yaml(tmp_path / "explications.yaml", {"explications": explications})


# ---------------------------------------------------------------- C3-10


def test_c3_10_un_arbre_conforme_a_j0_ne_donne_aucun_ecart(tmp_path, capsys):
    config, cat = _catalogue_j0(tmp_path)
    code, rapport = _ecarts(capsys, config, cat)
    assert rapport["ecarts"] == []
    assert rapport["non_expliques"] == 0
    assert set(rapport["sans_base"]) == {"outil", "modele"}
    assert code == 0


# ---------------------------------------------------------------- C3-11


def test_c3_11_les_ecarts_de_compte_et_de_nom(tmp_path, capsys):
    config, cat = _catalogue_j0(tmp_path, deriver_de_j0)
    code, rapport = _ecarts(capsys, config, cat)
    assert _projection(rapport) == ECARTS_DERIVES
    nomme = next(e for e in rapport["ecarts"] if e["cle"] == "mcp:default:linear")
    assert nomme["j0"] is False and nomme["catalogue"] is True
    assert all(e["explique"] is False for e in rapport["ecarts"])
    assert rapport["non_expliques"] == 3
    assert code == 1


def test_c3_11_un_profil_absent_de_j0(tmp_path, capsys):
    def ajouter_controleur(hermes: Path) -> None:
        dossier = hermes / "profiles" / "controleur"
        ecrire_yaml(dossier / "config.yaml", {})
        skill(dossier, "controle", "grille", "grille")

    config, cat = _catalogue_j0(tmp_path, ajouter_controleur)
    code, rapport = _ecarts(capsys, config, cat)
    assert _projection(rapport) == {("profil", "controleur", "profil", False, True)}
    assert code == 1


# ---------------------------------------------------------------- C3-12

EXPLICATIONS = [
    {"type": "skill", "profil": "poste", "raison": "Skill archivée par le curateur."},
    {"type": "mcp", "profil": "default", "cle": "compte", "raison": "Linear ajouté en J3."},
    {"type": "mcp", "profil": "default", "cle": "mcp:default:linear",
     "raison": "Linear ajouté en J3, entrée A-2026-11-17-02."},
]  # fmt: skip


def test_c3_12_les_explications(tmp_path, capsys):
    config, cat = _catalogue_j0(tmp_path, deriver_de_j0)
    fichier = _explications(tmp_path, EXPLICATIONS)
    code, rapport = _ecarts(capsys, config, cat, "--explications", str(fichier))
    assert _projection(rapport) == ECARTS_DERIVES
    raisons = {
        e["cle"] if e["type"] == "mcp" else e["type"]: e for e in rapport["ecarts"]
    }
    assert raisons["skill"]["raison"] == "Skill archivée par le curateur."
    assert raisons["compte"]["raison"] == "Linear ajouté en J3."
    assert raisons["mcp:default:linear"]["raison"] == (
        "Linear ajouté en J3, entrée A-2026-11-17-02."
    )
    assert all(e["explique"] is True for e in rapport["ecarts"])
    assert rapport["non_expliques"] == 0
    assert code == 0


def test_c3_12_une_explication_partielle_laisse_un_ecart(tmp_path, capsys):
    config, cat = _catalogue_j0(tmp_path, deriver_de_j0)
    fichier = _explications(tmp_path, EXPLICATIONS[1:])
    code, rapport = _ecarts(capsys, config, cat, "--explications", str(fichier))
    restants = [e for e in rapport["ecarts"] if not e["explique"]]
    assert [(e["type"], e["profil"]) for e in restants] == [("skill", "poste")]
    assert rapport["non_expliques"] == 1
    assert code == 1


def test_c3_12_une_explication_sans_raison_est_refusee(tmp_path):
    config, cat = _catalogue_j0(tmp_path, deriver_de_j0)
    fichier = _explications(tmp_path, [{"type": "skill", "profil": "poste"}])
    code = lancer(
        "ecarts", "--config", str(config), "--catalogue", str(cat), "--base", str(J0),
        "--explications", str(fichier),
    )  # fmt: skip
    assert code == 2
