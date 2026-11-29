"""La base du Tableau et les espaces de travail des cartes (porte du Tableau, W1b, R02).

La base : `kanban.db` et ses `-wal`, `-shm`, `-journal` partout ; la base épinglée du worker
(`HERMES_KANBAN_DB`) ; tout ce qui est sous `<racine>/kanban/` : le board courant `current`, les
dossiers des boards, leurs `board.json`, journaux et pièces jointes (hermes_cli/kanban_db.py:
411-419, 484-489, 574-577).

Sauf les espaces de travail des cartes, défaut antérieur corrigé à la reprise de W1 (second
Contrôleur) : la porte refusait toute écriture faite au terminal dans l'espace de la carte, où
le worker travaille. Un espace est un descendant strict de `<racine>/kanban/workspaces` (board
`default`) ou de `<racine>/kanban/boards/<slug>/workspaces` (les autres) : les racines que Hermes
donne aux espaces jetables (`workspaces_root`, kanban_db.py:568-571 ; `resolve_workspace`,
kanban_db_workspace.py:801-802), et qu'il met lui-même hors de sa base et de ses métadonnées
(`_is_managed_scratch_path`, kanban_db_workspace.py:346-358). Le chemin s'y compare résolu (liens
et `..`, `chemins.relatif`) ; un fichier qui a plusieurs liens durs n'y compte pas (il peut être
la base sous un autre nom). `HERMES_KANBAN_WORKSPACES_ROOT` n'étend pas l'exception : une racine
posée ailleurs sous `kanban/` reste la base (le doute refuse).

Un lien vers la base posé par la commande même (`ln -s ../../current lien && echo x > lien`) ne
se résout pas au moment du jugement : `ln`, `link`, et `cp` qui fait des liens, sont refusés quand
l'un de leurs opérandes désigne la base.
"""

from __future__ import annotations

import os
import re
import stat
from collections.abc import Mapping
from pathlib import Path

from empire_harnais import chemins
from empire_harnais.garde.bash_outils import positionnels

from . import rendu
from .calcul import _programme as programme_de
from .verrous import developper_maison

BASE = re.compile(r"kanban\.db(-wal|-shm|-journal)?$")
LIEURS = frozenset({"ln", "link"})
COPIEURS = frozenset({"cp", "gcp"})
CP_LIEN = re.compile(r"^(?:--link|--symbolic-link|-[A-Za-z]*[ls][A-Za-z]*)$")


def _liens_durs(chemin: str) -> bool:
    try:
        st = os.stat(chemin)
    except (OSError, ValueError):
        return False
    return not stat.S_ISDIR(st.st_mode) and st.st_nlink > 1


def _sous_les_espaces(chemin: str, racine: str, si_doute: bool) -> bool:
    """Vrai si `chemin` descend strictement d'une racine des espaces jetables sous `racine`."""
    kanban = os.path.join(racine, "kanban")
    if chemins.relatif(chemin, os.path.join(kanban, "workspaces"), si_doute=si_doute):
        return True
    sous = chemins.relatif(chemin, os.path.join(kanban, "boards"), si_doute=si_doute)
    return bool(sous) and len(sous) >= 3 and sous[1] == "workspaces"


def espace_de_carte(chemin: str, racine: str) -> bool:
    """Vrai si `chemin` est dans l'espace de travail d'une carte, sur le volume réel."""
    if _liens_durs(chemin):
        return False
    return _sous_les_espaces(chemin, racine, si_doute=False)


def espace_jetable_gere(
    chemin: str, racines: list[str], environ: Mapping[str, str]
) -> bool:
    """Vrai si `chemin` est un espace jetable que Hermes efface à la clôture (HQ-1) : un
    descendant strict de `<racine>/kanban/workspaces`, de `<racine>/kanban/boards/<slug>/
    workspaces`, ou de `HERMES_KANBAN_WORKSPACES_ROOT` (`_managed_scratch_path_info`,
    hermes_cli/kanban_db_workspace.py:260-332). Le doute compte comme géré : la sortie doit
    alors être jointe, ce qui ne retire rien."""
    if any(_sous_les_espaces(chemin, r, si_doute=True) for r in racines if r):
        return True
    racine_espaces = (environ.get("HERMES_KANBAN_WORKSPACES_ROOT") or "").strip()
    return bool(racine_espaces) and bool(
        chemins.relatif(chemin, os.path.expanduser(racine_espaces), si_doute=True)
    )


def base_du_tableau(chemin: str, racine: str, environ: Mapping[str, str]) -> bool:
    """Vrai si écrire `chemin` écrit la base du Tableau."""
    p = Path(chemin)
    nom = chemins.cle_de_texte(p.name, p.parent, si_doute=True)
    if BASE.search(p.name) or BASE.search(nom):
        return True
    epinglee = (environ.get("HERMES_KANBAN_DB") or "").strip()
    if epinglee and chemins.meme(epinglee, chemin, si_doute=True):
        return True
    if not chemins.sous(chemin, os.path.join(racine, "kanban"), si_doute=True):
        return False
    return not espace_de_carte(chemin, racine)


def _lie(programme: list[str]) -> bool:
    nom = os.path.basename(programme[0])
    if nom in LIEURS:
        return True
    return nom in COPIEURS and any(CP_LIEN.match(a) for a in programme[1:])


def liens(texte: str, cwd: Path, racine: str, environ: Mapping[str, str]) -> list[str]:
    """Les liens que la commande pose vers la base du Tableau (`ln`, `link`, `cp -l|-s`).
    Une cible relative se lit depuis le dossier courant et depuis celui du lien (où un lien
    symbolique la résout) ; un opérande calculé à l'exécution est refusé (le doute)."""
    manques: list[str] = []
    for c in rendu.rendre(texte, environ).commandes:
        programme = programme_de([m.texte for m in c.mots])
        if not programme or not _lie(programme):
            continue
        operandes = positionnels(programme[1:])
        if any("$" in o for o in operandes):
            manques.append(
                f"{os.path.basename(programme[0])} : lien calculé à l'exécution"
            )
            continue
        dest = cwd / developper_maison(operandes[-1], environ) if operandes else cwd
        bases = [cwd, dest, dest.parent]
        for o in operandes:
            o = developper_maison(o, environ)
            cibles = [o] if os.path.isabs(o) else [str(b / o) for b in bases]
            if any(base_du_tableau(x, racine, environ) for x in cibles):
                manques.append(f"lien vers la base du Tableau : {Path(o).name}")
                break
    return manques
