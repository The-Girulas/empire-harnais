"""Les gestes de l'observateur sur le Tableau, par la ligne de commande native de Hermes.

- Carte fille : `hermes kanban --board <b> create <titre> --assignee <p> --parent <c>
  --idempotency-key <k> --body-file - --created-by empire-observateur [--max-runtime S
  --max-retries N --model M --provider P] --json` (les bornes de la mère, W2)
  (hermes_cli/kanban_parser.py:160-221 ; kanban.py:335-392). La clé d'idempotence rend la
  carte existante au lieu d'un doublon (kanban_db.py:1175-1176, 1224-1232). Jamais `--triage` :
  le décomposeur automatique ne prend que le triage. Le corps passe par l'entrée standard :
  il commence par `---`, qu'argparse prendrait pour une option.
- Blocage : `hermes kanban --board <b> block [--kind K] <c> <raison>` (kanban_parser.py:315-325 ;
  kanban.py:982-1006), qui ajoute la raison en commentaire et appelle `block_task` avec ce type
  (`kind`, kanban.py:1004-1005). Sans `--kind`, le blocage est sans type.
Le processus `hermes` lancé hérite de l'environnement sans aucune variable HERMES_* (M10,
garde/profil_hermes.py), donc sans les épingles d'un worker : dans un worker,
HERMES_KANBAN_TASK et HERMES_KANBAN_DB font passer le board épinglé avant `--board`
(kanban_db.py:539-559 ; agent/delegation_context.py:76-93) et `create` y rattacherait la carte
au worker (kanban.py:378-379). HERMES_KANBAN_HOME vaut `chemins.hermes` : l'observateur écrit
dans le Tableau qu'il lit (kanban_db.py:400-408).
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Mapping
from typing import Any

from empire_harnais.garde import profil_hermes
from empire_harnais.observateur import reglages as R

CREATEUR = "empire-observateur"


class ErreurHermes(RuntimeError):
    """Une commande `hermes kanban` a échoué ; le message dit laquelle et pourquoi."""


def environnement(
    reglages: dict[str, Any],
    base: Mapping[str, str] | None = None,
    commande: list[str] | None = None,
) -> dict[str, str]:
    """M10 (garde/profil_hermes.py) : aucune variable HERMES_* héritée, les épingles comprises,
    HERMES_HOME sur le foyer du profil que nomme la commande, sous `chemins.hermes`."""
    racine = R.dossier_hermes(reglages)
    env = profil_hermes.environnement(
        commande or [], racine, os.environ if base is None else base
    )
    env["HERMES_KANBAN_HOME"] = str(racine)
    return env


def _court(texte: str, limite: int = 300) -> str:
    texte = " ".join((texte or "").split())
    return texte if len(texte) <= limite else texte[:limite] + "…"


def lancer(
    reglages: dict[str, Any], argv: list[str], entree: str | None = None
) -> subprocess.CompletedProcess:
    commande = [*R.commande_hermes(reglages), "kanban", *argv]
    try:
        r = subprocess.run(
            commande,
            input=entree,
            capture_output=True,
            text=True,
            timeout=R.delai_commande_s(reglages),
            env=environnement(reglages, commande=commande),
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErreurHermes(
            f"hermes kanban {argv[2]} : lancement impossible ({e})"
        ) from e
    try:  # M10 : les deux flux, quel que soit le code de retour
        profil_hermes.verifier(profil_hermes.profil_nomme(commande), r.stdout, r.stderr)
    except profil_hermes.ProfilIncertain as e:
        raise ErreurHermes(f"hermes kanban {argv[2]} : {e}") from None
    if r.returncode != 0:
        raise ErreurHermes(
            f"hermes kanban {argv[2]} : code {r.returncode} : {_court(r.stderr or r.stdout)}"
        )
    return r


def cle_fille(board: str, parent: str) -> str:
    return f"{CREATEUR}:reprise:{board}:{parent}"


def options_de_bornes(bornes: Any) -> list[str]:
    """Les options de `hermes kanban create` qui bornent la fille : --max-runtime (secondes),
    --max-retries, --model et --provider, celui-ci seulement avec un modèle
    (hermes_cli/kanban_parser.py:181-206 ; hermes_cli/kanban.py:356-373)."""
    if bornes is None:
        return []
    options: list[str] = []
    if bornes.max_runtime:
        options += ["--max-runtime", str(int(bornes.max_runtime))]
    if bornes.max_retries:
        options += ["--max-retries", str(int(bornes.max_retries))]
    # Une valeur qui commence par « - » serait lue comme une option par argparse : laissée.
    if bornes.modele and not str(bornes.modele).startswith("-"):
        options += ["--model", str(bornes.modele)]
        if bornes.fournisseur and not str(bornes.fournisseur).startswith("-"):
            options += ["--provider", str(bornes.fournisseur)]
    return options


def creer_fille(
    reglages: dict[str, Any],
    board: str,
    *,
    titre: str,
    corps: str,
    assigne: str,
    parent: str,
    bornes: Any = None,
) -> str:
    """Crée (ou retrouve, par sa clé) la carte fille, bornée comme sa mère ; rend son
    identifiant. Une fille déjà créée par sa clé garde les bornes qu'elle avait."""
    argv = ["--board", board, "create", titre, "--assignee", assigne, "--parent", parent,
            "--idempotency-key", cle_fille(board, parent), "--body-file", "-",
            "--created-by", CREATEUR, *options_de_bornes(bornes), "--json"]  # fmt: skip
    r = lancer(reglages, argv, entree=corps)
    try:
        debut = r.stdout.index("{")
        identifiant = json.JSONDecoder().raw_decode(r.stdout[debut:])[0]["id"]
    except (ValueError, KeyError, TypeError) as e:
        raise ErreurHermes(
            f"hermes kanban create : sortie illisible : {_court(r.stdout)}"
        ) from e
    if not isinstance(identifiant, str) or not identifiant:
        raise ErreurHermes("hermes kanban create : identifiant absent de la sortie")
    return identifiant


def bloquer(
    reglages: dict[str, Any],
    board: str,
    carte: str,
    raison: str,
    kind: str | None = None,
) -> None:
    """`hermes kanban block`, avec `--kind <kind>` quand un type est donné."""
    typage = ["--kind", kind] if kind else []
    lancer(reglages, ["--board", board, "block", *typage, carte, raison])
