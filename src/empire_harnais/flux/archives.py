"""La fin d'un board archivé : les événements écrits entre le dernier passage et l'archivage.

Ce que fait Hermes v0.22.5 :
- `hermes kanban boards rm <slug>` (archive par défaut) renomme le dossier du board en
  `<racine>/kanban/boards/_archived/<slug>-<horodatage>/` (`-<n>` de plus pour un second archivage
  dans la même seconde), base comprise, puis laisse au chemin d'origine une pierre tombale
  `board.json` (`archived: true`), sans base (hermes_cli/kanban_db_boards.py:146-192, nom 169-177) ;
- le dispatcher ne tique plus un board archivé : il n'énumère que les boards vivants
  (`list_boards(include_archived=False)`, gateway/kanban_watchers_common.py:38-46 ;
  hermes_cli/kanban_db_boards.py:122-143) ;
- l'archivage d'une carte n'émet aucun crochet (`archive_task`, hermes_cli/kanban_db.py:3792-3836).
Le 29/10, la carte t_d7039dec fut archivée à 11 h 11 min 51 s et son board retiré deux secondes
après : sans cette fin, son dernier état n'arrive jamais au flux (verdict R23 de la recette).

Deux chemins, dans cet ordre :
1. Le témoin. Un curseur dont la base a disparu (ou n'est plus celle qu'il a lue) cherche, parmi
   les archives de son board, celle qui porte son témoin (le dernier événement lu : carte, sorte,
   date), la lit jusqu'au bout, puis repart de zéro pour le chemin d'origine (un board recréé au
   même nom est lu en entier). Le témoin départage deux boards au préfixe commun.
2. Les archives jamais lues (limite (a) vue au contrôle de W2, corrigée). Un board archivé avant
   que son curseur ait un témoin (jamais tiqué, ou tiqué seulement vide : le lecteur ne pose aucun
   curseur sur une table vide) n'avait aucun témoin à chercher. Un registre des archives connues
   (`archives-connues.json`, dans le dossier des curseurs) les distingue : une archive qui n'y est
   pas, ni dans la liste `archives` d'un curseur, et que le témoin du curseur de son board ne
   désigne pas, n'a jamais été lue ; elle est lue en entier, une fois, avec un curseur à elle
   (`archive-<dossier>.json`, une lecture coupée reprend). Le registre absent est posé avec les
   archives présentes : la mise en service (`empire flux kanban --initialiser`, ou le premier
   passage) ne rejoue rien d'ancien. `flux.kanban.boards`, s'il est réglé, borne aussi ce chemin.
   Reste : un board créé et archivé avant la pose du registre n'est pas lu.

Limite (b), vue au même contrôle : l'observateur ne relit pas les archives. Une clôture sans
artefact faite juste avant l'archivage du board n'est pas reprise. Impossible pour la reprise
entière, voici pourquoi :
- la carte fille ne peut pas naître : Hermes refuse d'ouvrir la base d'un board archivé
  (« refusing to recreate its database », hermes_cli/kanban_db_connect.py:668-713, appelé par
  `connect`, 735) ; rouvrir le board n'est pas le rôle de l'observateur ;
- le jugement lui-même devient faux : les pièces jointes d'une carte vivent sous le dossier du
  board (`attachments_root`, hermes_cli/kanban_db.py:574-582), qui part dans l'archive. La sortie
  conservée dans `metadata.artifacts` pointe alors un chemin disparu, et une clôture conforme
  serait déclarée sans artefact.
Une fiche seule resterait possible, au prix d'une traduction des chemins vers l'archive et d'un
témoin pour le curseur de l'observateur (il n'avance que sur `completed` et `stale`) : non fait.
La parade est en amont : relire avant d'archiver (`empire observateur relire --board <b>`, puis
`hermes kanban boards rm <b>`), écrite dans la fiche C2 de W2. Le flux, lui, garde la trace de la
clôture (ligne `terminee`), par l'un des deux chemins ci-dessus.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.sessions import ouvrir_lecture_seule

DOSSIER_ARCHIVES = "_archived"
REGISTRE = "archives-connues.json"
VERROU_REGISTRE = "archives-connues.verrou"
# `<slug>-<horodatage>` ou `<slug>-<horodatage>-<n>` (hermes_cli/kanban_db_boards.py:171-176).
NOM_ARCHIVE = re.compile(r"(?P<board>.+)-(?P<ts>\d{9,})(?:-(?P<n>\d+))?")


def board_de(nom: str) -> str | None:
    """Le board d'un dossier d'archive, lu dans son nom ; None si le nom n'est pas de Hermes."""
    trouve = NOM_ARCHIVE.fullmatch(nom)
    return trouve.group("board") if trouve else None


def _ordre(base: Path) -> tuple[int, int, str]:
    trouve = NOM_ARCHIVE.fullmatch(base.parent.name)
    assert trouve is not None  # filtré par board_de
    return int(trouve.group("ts")), int(trouve.group("n") or 0), base.parent.name


def archives_presentes(racine: Path) -> list[Path]:
    """Les bases archivées, des plus anciennes aux plus récentes."""
    dossier = racine / "kanban" / "boards" / DOSSIER_ARCHIVES
    if not dossier.is_dir():
        return []
    bases = [
        d / "kanban.db"
        for d in dossier.iterdir()
        if board_de(d.name) and (d / "kanban.db").is_file()
    ]
    return sorted(bases, key=_ordre)


def _archives_du_board(racine: Path, board: str) -> list[Path]:
    """Les bases archivées de `board`, les plus récentes d'abord."""
    return [b for b in archives_presentes(racine) if board_de(b.parent.name) == board][
        ::-1
    ]


def _porte(base: Path, temoin_attendu: Any, delai_ms: int) -> bool:
    """Vrai si la base porte le témoin du curseur (même id, même carte, sorte et date)."""
    from empire_harnais.flux.kanban import temoin

    if not isinstance(temoin_attendu, dict) or "id" not in temoin_attendu:
        return False
    try:
        con = ouvrir_lecture_seule(base, delai_ms)
    except (OSError, sqlite3.Error):
        return False
    try:
        return temoin(con, int(temoin_attendu["id"])) == temoin_attendu
    except sqlite3.Error:
        return False
    finally:
        con.close()


def trouver(
    racine: Path, board: str, temoin_attendu: Any, delai_ms: int
) -> Path | None:
    """L'archive du board qui porte le témoin du curseur ; None si aucune."""
    for base in _archives_du_board(racine, board):
        if _porte(base, temoin_attendu, delai_ms):
            return base
    return None


def boards_a_finir(dossier_curseurs: Path, chemin_de) -> list[tuple[str, Path]]:
    """Les boards dont le curseur porte un témoin et dont la base a disparu de son chemin
    (board archivé ou retiré depuis le dernier passage). `chemin_de(board)` donne ce chemin."""
    from empire_harnais.flux.kanban import lire_curseur

    if not dossier_curseurs.is_dir():
        return []
    sortie = []
    for fichier in sorted(dossier_curseurs.glob("kanban-*.json")):
        board = fichier.stem.removeprefix("kanban-")
        try:
            curseur = lire_curseur(fichier)
        except (OSError, ValueError):
            continue
        chemin = chemin_de(board)
        if (
            isinstance(curseur.get("temoin"), dict)
            and curseur.get("db") == str(chemin)
            and not chemin.is_file()
        ):
            sortie.append((board, chemin))
    return sortie


# ------------------------------------------------- le registre des archives connues


def _connues(dossier: Path, racine: Path) -> set[str]:
    """Le registre ; absent, il est posé avec les archives présentes (rien d'ancien rejoué).
    À appeler sous le verrou du registre."""
    from empire_harnais.flux.kanban import lire_curseur, sauver_curseur

    fichier = dossier / REGISTRE
    if fichier.is_file():
        return set(lire_curseur(fichier).get("connues", []))
    connues = {b.parent.name for b in archives_presentes(racine)}
    sauver_curseur(fichier, {"connues": sorted(connues)})
    return connues


def _ajouter(dossier: Path, racine: Path, nom: str) -> None:
    """Ajoute une archive au registre (sous le verrou du registre)."""
    from empire_harnais.flux.kanban import sauver_curseur

    connues = _connues(dossier, racine)
    if nom not in connues:
        sauver_curseur(dossier / REGISTRE, {"connues": sorted(connues | {nom})})


def retenir(dossier: Path, racine: Path, archive: Path) -> None:
    """Note comme lue une archive finie par le chemin du témoin."""
    from empire_harnais.flux.kanban import verrou

    dossier.mkdir(parents=True, exist_ok=True)
    with verrou(dossier / VERROU_REGISTRE):
        _ajouter(dossier, racine, archive.parent.name)


def _lues_par_les_curseurs(dossier: Path) -> set[str]:
    """Les archives que le chemin du témoin a finies (liste `archives` des curseurs)."""
    from empire_harnais.flux.kanban import lire_curseur

    noms: set[str] = set()
    for fichier in dossier.glob("kanban-*.json"):
        try:
            lues = lire_curseur(fichier).get("archives", [])
        except (OSError, ValueError):
            continue
        noms |= {Path(p).parent.name for p in lues if isinstance(p, str)}
    return noms


def inconnues(
    dossier: Path, racine: Path, voulus: list[str] | None, delai_ms: int
) -> list[tuple[str, Path]]:
    """Les archives jamais lues : ni au registre, ni finies par un curseur, ni désignées par le
    témoin du curseur de leur board (celles-là, le chemin du témoin les finit). Sous le verrou."""
    from empire_harnais.flux.kanban import lire_curseur

    deja = _connues(dossier, racine) | _lues_par_les_curseurs(dossier)
    sortie = []
    for base in archives_presentes(racine):
        board = board_de(base.parent.name)
        if (
            base.parent.name in deja
            or board is None
            or (voulus and board not in voulus)
        ):
            continue
        try:
            curseur = lire_curseur(dossier / f"kanban-{board}.json")
        except (OSError, ValueError):
            curseur = {}
        if not _porte(base, curseur.get("temoin"), delai_ms):
            sortie.append((board, base))
    return sortie


def _lire_inconnue(reglages: dict[str, Any], dossier: Path, board: str, base: Path):
    """Lit une archive jamais lue jusqu'au bout, avec un curseur à elle ; rend le rapport."""
    from empire_harnais.flux import kanban as k  # ses lots et son ouvreur (même module)

    rapport = k.Rapport(board=board, db=str(base), archive=str(base))
    fichier = dossier / f"archive-{base.parent.name}.json"
    try:
        rapport.curseur = int(k.lire_curseur(fichier).get("dernier_id", 0))
        con = k._ouvrir(base, reglages)
        try:
            k._lire_les_lots(con, rapport, reglages, fichier)
        finally:
            con.close()
    except (OSError, ValueError, sqlite3.Error) as exc:
        rapport.anomalie = f"archive illisible : {base} ({exc})"
        return rapport
    _ajouter(dossier, rg.dossier_hermes(reglages), base.parent.name)
    fichier.unlink(missing_ok=True)  # le registre fait foi désormais
    return rapport


def finir_les_inconnues(reglages: dict[str, Any], initialiser: bool = False) -> list:
    """Lit les archives jamais lues ; `initialiser` pose seulement le registre (mise en service)."""
    from empire_harnais.flux.kanban import verrou

    racine, dossier = rg.dossier_hermes(reglages), rg.dossier_curseurs(reglages)
    dossier.mkdir(parents=True, exist_ok=True)
    with verrou(dossier / VERROU_REGISTRE):
        if initialiser:
            _connues(dossier, racine)
            return []
        voulus = config.valeur(reglages, "flux.kanban.boards", None)
        a_lire = inconnues(dossier, racine, voulus, rg.attente_verrou_ms(reglages))
        return [_lire_inconnue(reglages, dossier, b, base) for b, base in a_lire]


def finir_les_archives(reglages: dict[str, Any]) -> list:
    """Finit chaque board dont la base a disparu depuis le dernier passage (chemin du témoin),
    puis lit les archives jamais lues."""
    from empire_harnais.flux.kanban import _synchroniser_board, chemin_board

    racine, dossier = rg.dossier_hermes(reglages), rg.dossier_curseurs(reglages)
    a_finir = boards_a_finir(dossier, lambda b: chemin_board(racine, b))
    rapports = [
        _synchroniser_board(nom, chemin, reglages, dossier) for nom, chemin in a_finir
    ]
    return rapports + finir_les_inconnues(reglages)
