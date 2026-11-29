"""C7-5 à C7-9 · Les outils permanents sous le plafond, le noyau toujours visible (R75).

Tests d'acceptation de l'auteur neuf, écrits avant le code (`[source privée]`).
Le relevé est la sortie de `hermes -p <profil> prompt-size --platform <p> --json`, bâtie à la
forme de `hermes_cli/prompt_size.py:185-196` ; le harnais ne recalcule rien.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .test_c7_montage import (
    CORRESPONDANCE_DU_MODULE,
    ENSEMBLES_POSTE,
    NOYAU,
    ecrire,
    ecrire_config,
    ecrire_yaml,
    lancer_json,
    lancer_texte,
    par_profil_plateforme,
    releve_outils,
)

NEUF = {"clarify": 1, "kanban": 14, "memory": 1, "skills": 3, "file": 4,
        "terminal": 2, "web": 2, "browser": 14, "delegation": 1}  # fmt: skip
SANS_CLARIFY = {"kanban": 14, "file": 4, "cronjob": 1}
SANS_KANBAN = {"clarify": 1, "memory": 1, "skills": 3}


def _releve(tmp_path: Path) -> Path:
    """poste sur Telegram (5 ensembles, noyau entier) et en cron (sans clarify) ; chasseur
    sur Telegram (9 ensembles)."""
    dossier = tmp_path / "releve"
    releve_outils(dossier, "poste", "telegram", ENSEMBLES_POSTE)
    releve_outils(dossier, "poste", "cron", SANS_CLARIFY)
    releve_outils(dossier, "chasseur", "telegram", NEUF)
    return dossier


def _outils(capsys, cfg: Path, releve: Path, *extra: str):
    return lancer_json(
        capsys, "outils", "--config", str(cfg), "--releve", str(releve), *extra
    )


def test_c7_5_une_entree_par_profil_et_plateforme(tmp_path, capsys):
    releve = _releve(tmp_path)
    cfg = ecrire_config(tmp_path)

    _, rapport = _outils(capsys, cfg, releve)

    cles = [(e["profil"], e["plateforme"]) for e in rapport["profils"]]
    assert cles == [("chasseur", "telegram"), ("poste", "cron"), ("poste", "telegram")]
    poste = par_profil_plateforme(rapport)[("poste", "telegram")]
    assert poste["ensembles"] == sorted(ENSEMBLES_POSTE)
    assert poste["nombre_ensembles"] == 5
    assert poste["nombre_outils"] == 23
    assert poste["releve"] == str(releve / "poste" / "telegram.json")
    assert rapport["plafond"] == 7
    assert rapport["noyau"] == NOYAU


def test_c7_5_la_plateforme_vient_du_releve(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "discord", ENSEMBLES_POSTE, fichier="premier")
    cfg = ecrire_config(tmp_path)

    _, rapport = _outils(capsys, cfg, releve)

    assert [(e["profil"], e["plateforme"]) for e in rapport["profils"]] == [
        ("poste", "discord")
    ]


@pytest.mark.parametrize(
    "texte",
    [
        "Could not compute prompt-size breakdown: no model\n",
        '{"platform": "telegram", "tools": {"count": 3}}\n',
        '{"platform": "telegram", "toolsets_breakdown": [{"toolset": "file"}]}\n',
    ],
    ids=["pas-du-json", "sans-toolsets-breakdown", "groupe-sans-tool-count"],
)
def test_c7_5_un_releve_illisible_rend_2(tmp_path, capsys, texte):
    releve = _releve(tmp_path)
    fichier = ecrire(releve / "juriste" / "telegram.json", texte)
    cfg = ecrire_config(tmp_path)

    code, _, erreur = lancer_texte(
        capsys, "outils", "--config", str(cfg), "--releve", str(releve)
    )

    assert code == 2
    assert str(fichier) in erreur


def test_c7_6_le_plafond(tmp_path, capsys):
    releve = _releve(tmp_path)
    sept = dict(list(NEUF.items())[:7])
    releve_outils(releve, "juriste", "telegram", sept)
    cfg = ecrire_config(tmp_path)

    code, rapport = _outils(capsys, cfg, releve)

    entrees = par_profil_plateforme(rapport)
    chasseur = entrees[("chasseur", "telegram")]
    assert chasseur["nombre_ensembles"] == 9
    assert chasseur["tient"] is False
    (motif,) = [m for m in chasseur["motifs"] if m.startswith("plafond")]
    assert "9" in motif and "7" in motif
    assert entrees[("juriste", "telegram")]["nombre_ensembles"] == 7
    assert entrees[("juriste", "telegram")]["tient"] is True
    assert entrees[("poste", "telegram")]["tient"] is True
    assert code == 1


def test_c7_6_l_inconnu_compte(tmp_path, capsys):
    """Les trois outils de la recherche d'outils vont au groupe `(unknown)`
    (`hermes_cli/prompt_size.py:142`) : il compte comme un ensemble."""
    releve = tmp_path / "releve"
    sept = dict(list(NEUF.items())[:7])
    releve_outils(releve, "poste", "telegram", {**sept, "(unknown)": 3})
    cfg = ecrire_config(tmp_path)

    code, rapport = _outils(capsys, cfg, releve)

    poste = par_profil_plateforme(rapport)[("poste", "telegram")]
    assert "(unknown)" in poste["ensembles"]
    assert poste["nombre_ensembles"] == 8
    assert poste["tient"] is False
    assert code == 1


def test_c7_6_deux_valeurs_du_plafond(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", ENSEMBLES_POSTE)
    sept = ecrire_config(tmp_path, nom="sept.yaml", outils_permanents_max=7)
    trois = ecrire_config(tmp_path, nom="trois.yaml", outils_permanents_max=3)

    code_sept, rapport_sept = _outils(capsys, sept, releve)
    code_trois, rapport_trois = _outils(capsys, trois, releve)

    assert par_profil_plateforme(rapport_sept)[("poste", "telegram")]["tient"] is True
    assert code_sept == 0
    poste = par_profil_plateforme(rapport_trois)[("poste", "telegram")]
    assert poste["tient"] is False
    assert [m for m in poste["motifs"] if m.startswith("plafond")]
    assert rapport_trois["plafond"] == 3
    assert code_trois == 1


def test_c7_7_le_noyau_visible(tmp_path, capsys):
    releve = _releve(tmp_path)
    releve_outils(releve, "juriste", "telegram", SANS_KANBAN)
    cfg = ecrire_config(tmp_path)

    _, rapport = _outils(capsys, cfg, releve)

    entrees = par_profil_plateforme(rapport)
    cron = entrees[("poste", "cron")]
    assert cron["noyau_absents"] == ["demander"]
    assert "noyau : « demander » absent" in cron["motifs"]
    assert cron["tient"] is False
    juriste = entrees[("juriste", "telegram")]
    assert juriste["noyau_absents"] == ["bloquer", "escalader", "alerter"]
    assert entrees[("poste", "telegram")]["noyau_absents"] == []


def test_c7_7_la_correspondance_du_module(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)

    _, rapport = _outils(capsys, cfg, _releve(tmp_path))

    assert rapport["correspondance"] == CORRESPONDANCE_DU_MODULE


def test_c7_7_deux_valeurs_du_noyau(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "juriste", "telegram", SANS_KANBAN)
    entier = ecrire_config(tmp_path, nom="entier.yaml")
    question = ecrire_config(tmp_path, nom="question.yaml", outils_noyau=["demander"])

    code_entier, rapport_entier = _outils(capsys, entier, releve)
    code_question, rapport_question = _outils(capsys, question, releve)

    assert (
        par_profil_plateforme(rapport_entier)[("juriste", "telegram")]["tient"] is False
    )
    assert code_entier == 1
    juriste = par_profil_plateforme(rapport_question)[("juriste", "telegram")]
    assert juriste["noyau_absents"] == []
    assert juriste["tient"] is True
    assert code_question == 0


def test_c7_8_la_correspondance_remplacee(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", ENSEMBLES_POSTE)
    partielle = ecrire_yaml(
        tmp_path / "partielle.yaml",
        {"demander": ["clarify"], "bloquer": ["kanban"], "escalader": ["kanban"]},
    )
    memoire = ecrire_yaml(
        tmp_path / "memoire.yaml",
        {"demander": ["clarify"], "bloquer": ["kanban"], "escalader": ["kanban"],
         "alerter": ["memory"]},
    )  # fmt: skip
    cfg = ecrire_config(tmp_path)

    code_p, rapport_p = _outils(capsys, cfg, releve, "--correspondance", str(partielle))
    code_m, rapport_m = _outils(capsys, cfg, releve, "--correspondance", str(memoire))

    poste = par_profil_plateforme(rapport_p)[("poste", "telegram")]
    assert poste["noyau_absents"] == ["alerter"]
    assert "noyau : « alerter » sans correspondance" in poste["motifs"]
    assert rapport_p["correspondance"] == {
        "demander": ["clarify"], "bloquer": ["kanban"], "escalader": ["kanban"]
    }  # fmt: skip
    assert code_p == 1
    assert par_profil_plateforme(rapport_m)[("poste", "telegram")]["tient"] is True
    assert rapport_m["correspondance"]["alerter"] == ["memory"]
    assert code_m == 0


@pytest.mark.parametrize(
    "texte",
    ["- clarify\n", "demander: clarify\n", "demander: [1, 2]\n"],
    ids=["liste", "texte-au-lieu-d-une-liste", "liste-de-nombres"],
)
def test_c7_8_une_correspondance_mal_formee_rend_2(tmp_path, capsys, texte):
    fichier = ecrire(tmp_path / "correspondance.yaml", texte)
    cfg = ecrire_config(tmp_path)

    code, _, erreur = lancer_texte(
        capsys, "outils", "--config", str(cfg), "--releve", str(_releve(tmp_path)),
        "--correspondance", str(fichier),
    )  # fmt: skip

    assert code == 2
    assert erreur.strip()


def test_c7_9_un_profil_nomme_sans_releve(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)

    code, rapport = _outils(
        capsys, cfg, _releve(tmp_path), "--profil", "poste", "--profil", "juriste"
    )

    cles = [(e["profil"], e["plateforme"]) for e in rapport["profils"]]
    assert cles == [("juriste", None), ("poste", "cron"), ("poste", "telegram")]
    juriste = par_profil_plateforme(rapport)[("juriste", None)]
    assert juriste["releve"] is None
    assert juriste["ensembles"] == []
    assert any(m.startswith("releve") for m in juriste["motifs"])
    assert juriste["tient"] is False
    assert code == 1


def test_c7_9_tout_tient_rend_0(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", ENSEMBLES_POSTE)
    cfg = ecrire_config(tmp_path)

    code, rapport = _outils(capsys, cfg, releve)

    assert (rapport["tenus"], rapport["non_tenus"]) == (1, 0)
    assert code == 0


@pytest.mark.parametrize("cle", ["outils_permanents_max", "outils_noyau"])
def test_c7_9_les_cles_absentes_rendent_2(tmp_path, capsys, cle):
    cfg = ecrire_config(tmp_path, sans=(cle,))

    code, _, erreur = lancer_texte(
        capsys, "outils", "--config", str(cfg), "--releve", str(_releve(tmp_path))
    )

    assert code == 2
    assert f"organisation.{cle}" in erreur
