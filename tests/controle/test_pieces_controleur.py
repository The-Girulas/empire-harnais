"""A3-11 · Les pièces du profil controleur, lues par un chemin relatif à la racine du harnais.

Interface : la grille est le seul skill sous `profils/controleur/skills/empire/` tant que
`profils.controleur_skills` de l'exemple est vide ; `verifier_skills(dossier_profil, reglages)`
lève `ValueError` qui nomme chaque skill absent (la grille et chaque nom de
`profils.controleur_skills`). Un skill existe sous `<profil>/skills/` par un dossier de son
nom qui porte un `SKILL.md`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
import yaml

from .aides import (
    CLE_REGLAGE,
    PROFIL_CONTROLEUR,
    RACINE,
    a_forme_de_secret,
    avec,
    dossier_de_la_grille,
    entete_yaml,
    nom_de_la_grille,
)

SOMMATION = (
    r"au moins (un|une|deux|trois|[0-9]+) (constat|défaut|defaut|problème|probleme)"
)


def _texte(relatif: str) -> str:
    return (PROFIL_CONTROLEUR / relatif).read_text(encoding="utf-8")


def test_a3_11_la_soul_dit_son_role_ce_qu_il_recoit_et_ses_statuts():
    """A3-11 : `SOUL.md` dit le rôle (il juge et ne produit rien), ce qu'il reçoit et jamais le
    raisonnement, les trois statuts, qu'« aucun constat » est valide, et qu'il n'a pas de
    terminal en J2 ; le test y cherche en littéral."""
    texte = _texte("SOUL.md").lower()
    for mot in (
        "passe",
        "ecarts",
        "humain_requis",
        "aucun constat",
        "raisonnement",
        "terminal",
    ):
        assert mot in texte, mot


def test_a3_11_la_grille_en_skill_et_son_en_tete():
    """A3-11 : la grille en skill, `profils/controleur/skills/empire/<grille>/SKILL.md`, avec un
    en-tête YAML qui porte `name` et `description`."""
    entete = entete_yaml(
        (dossier_de_la_grille() / "SKILL.md").read_text(encoding="utf-8")
    )
    for champ in ("name", "description"):
        assert isinstance(entete.get(champ), str) and entete[champ].strip(), champ


def test_a3_11_la_grille_nomme_severites_statuts_et_qualites(reglages):
    """A3-11 : la grille nomme chaque valeur de `revue.severites` et de `revue.statuts` de
    l'exemple, « aucun constat », et les quatre qualités d'un constat (la spécification)."""
    texte = (dossier_de_la_grille() / "SKILL.md").read_text(encoding="utf-8")
    bas = texte.lower()
    for valeur in reglages["revue"]["severites"] + reglages["revue"]["statuts"]:
        assert valeur in texte, valeur
    for qualite in (
        "aucun constat",
        "précis",
        "prouvable",
        "causé",
        "par ce travail",
        "gradué",
    ):
        assert qualite in bas, qualite


def test_a3_11_aucune_piece_ne_somme_de_trouver_des_defauts():
    """A3-11 (EX-155) : la commande `grep` du critère ne rend rien sur `profils/controleur`."""
    assert PROFIL_CONTROLEUR.is_dir()
    sortie = subprocess.run(
        ["/usr/bin/grep", "-rn", "-i", "-E", SOMMATION, "profils/controleur"],
        cwd=RACINE,
        capture_output=True,
        text=True,
    )
    assert sortie.returncode == 1 and sortie.stdout == "", sortie.stdout + sortie.stderr
    motif = re.compile(SOMMATION, re.IGNORECASE)
    for fichier in PROFIL_CONTROLEUR.rglob("*"):
        if fichier.is_file():
            texte = fichier.read_text(encoding="utf-8", errors="replace")
            assert not motif.search(texte), fichier


def test_a3_11_la_description_est_ecrite():
    """A3-11 : `description.md` porte une description non vide."""
    assert _texte("description.md").strip()


def test_a3_11_les_reglages_du_profil():
    """A3-11 : `reglages.yaml` : une table de clés de Hermes à la forme de `_CLE_REGLAGE` ;
    `agent.disabled_toolsets` coupe `code_execution` et `browser`, et garde `terminal` et `file`
    (décision du principal du 18/11 : le Contrôleur rejoue lui-même en Docker, ses pièces en lecture
    seule ; arbitrage 4 de l'intégration de la vague 2) ; aucune clé `model.*` ni
    `agent.reasoning_effort` ; aucune valeur à forme de secret."""
    reglages = yaml.safe_load(_texte("reglages.yaml"))
    assert isinstance(reglages, dict) and reglages
    for cle in reglages:
        assert isinstance(cle, str) and CLE_REGLAGE.match(cle), cle
        assert cle != "model" and not cle.startswith("model."), cle
        assert cle != "agent.reasoning_effort", cle
    coupes = reglages["agent.disabled_toolsets"]
    assert {"code_execution", "browser"} <= set(coupes)
    assert "terminal" not in coupes and "file" not in coupes
    assert not a_forme_de_secret(json.dumps(reglages, ensure_ascii=False, default=str))


def test_a3_11_les_skills_du_profil_reel_existent(controle, reglages):
    """A3-11 (EX-330) : la grille et chaque nom de `profils.controleur_skills` existent sous
    `profils/controleur/skills/`."""
    controle.verifier_skills(PROFIL_CONTROLEUR, reglages)


@pytest.fixture
def profil_synthetique(tmp_path):
    """Des pièces de profil synthétiques sous `tmp_path`, qui n'ont que la grille."""
    grille = dossier_de_la_grille()
    profil = tmp_path / "controleur"
    shutil.copytree(grille, profil / "skills" / "empire" / grille.name)
    return profil


def test_a3_11_un_skill_absent_est_refuse_nomme(controle, reglages, profil_synthetique):
    """A3-11 : un nom de `profils.controleur_skills` absent est refusé, nommé."""
    r = avec(reglages, "profils.controleur_skills", ["verif-absent"])
    with pytest.raises(ValueError, match="verif-absent"):
        controle.verifier_skills(profil_synthetique, r)


def test_a3_11_un_skill_present_est_accepte(controle, reglages, profil_synthetique):
    """A3-11 : un nom de `profils.controleur_skills` présent sous `skills/` est accepté."""
    dossier = profil_synthetique / "skills" / "empire" / "verif-present"
    dossier.mkdir(parents=True)
    (dossier / "SKILL.md").write_text(
        "---\nname: verif-present\ndescription: un skill d'essai\n---\n\n# Essai\n",
        encoding="utf-8",
    )
    r = avec(reglages, "profils.controleur_skills", ["verif-present"])
    controle.verifier_skills(profil_synthetique, r)


def test_a3_11_la_grille_absente_est_refusee(controle, reglages, tmp_path):
    """A3-11 : sans la grille sous `skills/`, les pièces sont refusées, la grille nommée."""
    profil = tmp_path / "vide"
    (profil / "skills").mkdir(parents=True)
    with pytest.raises(ValueError) as refus:
        controle.verifier_skills(profil, reglages)
    message = str(refus.value)
    assert dossier_de_la_grille().name in message or nom_de_la_grille() in message
