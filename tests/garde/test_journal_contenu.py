"""Le journal ne garde aucun contenu de commande : ni prompt, ni titre, ni argument libre.

Manque du second Contrôleur (reprise A4) : `hermes -p x chat -q "<prompt>"` écrivait le
prompt dans `resume`, et `hermes chat -q "<prompt>"` dans la cible du motif
`cible_implicite`. Le résumé ne garde plus que des mots d'un vocabulaire relevé dans les
aides de la v0.22.5 (`hermes_vocabulaire.py`), `-p <profil>` et `--board <slug>` à la forme
des noms de Hermes ; tout autre mot devient « ? ».

Les entrées du crochet reprennent la forme documentée (fichiers de `donnees/`, voir
`test_crochet.py`), seule la commande change.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest

from empire_harnais.garde.adaptateurs import (
    crochet_claude,
    enrober_hermes,
    verifier_carte,
)
from empire_harnais.garde.reglages import construire

DONNEES = Path(__file__).with_name("donnees")
SECRET = "zorglub"
# Les deux commandes du manque : profil d'essai nommé (accepté), cible implicite (refusé).
COMMANDES_HERMES = [
    f'hermes -p poste-essai chat -q "{SECRET}"',
    f'hermes chat -q "{SECRET}"',
]
RESUMES = ["hermes -p poste-essai chat ?", "hermes chat ?"]
CIBLE_IMPLICITE = {
    "code": "cible_implicite",
    "cible": "hermes chat ? : profil non nommé",
}


def entree_bash(commande: str, cwd: str) -> str:
    """Une entrée PreToolUse réelle (`pretooluse_bash_accepte.json`), commande remplacée."""
    entree = json.loads((DONNEES / "pretooluse_bash_accepte.json").read_text())
    entree["cwd"] = cwd
    entree["tool_input"]["command"] = commande
    return json.dumps(entree)


def journal_brut(reglages: dict) -> str:
    return Path(construire(reglages).journal).read_text(encoding="utf-8")


def lignes(reglages: dict) -> list[dict]:
    return [json.loads(ligne) for ligne in journal_brut(reglages).splitlines()]


def crochet(commande: str, reglages: dict, cwd: Path) -> int:
    texte = entree_bash(commande, str(cwd))
    return crochet_claude(texte, reglages, {"HOME": str(cwd)})[0]


def test_le_crochet_bash_ne_journalise_aucun_prompt(reglages: dict, tmp_path: Path):
    codes = [crochet(c, reglages, tmp_path) for c in COMMANDES_HERMES]
    assert codes == [0, 2]
    assert SECRET not in journal_brut(reglages)
    journal = lignes(reglages)
    assert [ligne["resume"] for ligne in journal] == RESUMES
    assert journal[1]["motifs"] == [CIBLE_IMPLICITE]


def test_l_enrobage_hermes_ne_journalise_aucun_prompt(reglages: dict):
    codes = [
        enrober_hermes(shlex.split(c)[1:], reglages, executer=False, cwd="/tmp")[0]
        for c in COMMANDES_HERMES
    ]
    assert codes == [0, 1]
    assert SECRET not in journal_brut(reglages)
    journal = lignes(reglages)
    assert [ligne["resume"] for ligne in journal] == RESUMES
    assert journal[1]["motifs"] == [CIBLE_IMPLICITE]


@pytest.mark.parametrize(
    "commande, resume",
    [
        # Un mot libre à la place d'une commande ou d'une action connue.
        (f"launchctl {SECRET} x", "launchctl ?"),
        (f"git {SECRET}", "git ?"),
        # Un nom de programme qui n'en a pas la forme (espace) : c'est un contenu.
        (f'"/tmp/{SECRET} dit" .hermes/x', "?"),
        (f"echo /tmp/a | xargs '{SECRET} dit' .hermes", "xargs ?"),
    ],
)
def test_les_mots_libres_des_commandes_bash_ne_passent_pas(
    commande: str, resume: str, reglages: dict, tmp_path: Path
):
    crochet(commande, reglages, tmp_path)
    assert SECRET not in journal_brut(reglages), commande
    assert lignes(reglages)[-1]["resume"] == resume


def test_un_assigne_qui_n_a_pas_la_forme_d_un_nom_ne_passe_pas(reglages: dict):
    # Le plugin `empire` passe `args["assignee"]` tel que l'agent l'a écrit.
    verdict = verifier_carte("default", f"{SECRET} dit-essai", reglages)
    assert [m.code for m in verdict.motifs] == ["carte_profil_essai"]
    argv = ["kanban", "--board", "default", "assign", "t_1", f"{SECRET} dit-essai"]
    assert enrober_hermes(argv, reglages, executer=False, cwd="/tmp")[0] == 1
    verifier_carte(f"{SECRET} board", "poste", reglages)
    assert SECRET not in journal_brut(reglages)
    journal = lignes(reglages)
    assert journal[0]["resume"] == "carte board=default assigne=?"
    assert journal[0]["motifs"][0]["cible"] == "default:?"
    assert journal[2]["resume"] == "carte board=? assigne=poste"
