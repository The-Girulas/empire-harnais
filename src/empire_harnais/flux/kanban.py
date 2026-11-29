"""Lecture des changements d'état de carte dans la table `task_events` du Kanban de Hermes.

La base est ouverte en mode `ro` (jamais en écriture). Un curseur par board, sous verrou,
retient le dernier `task_events.id` traité : une relecture n'écrit rien deux fois. Il garde
aussi un témoin de cet événement (carte, sorte, date) : un board recréé ou réimporté au même
chemin, dont les ids rattrapent le curseur, est signalé en anomalie au lieu d'être lu à
partir du curseur (ecart_de_base).

Sources (Hermes v0.22.5) :
- schéma : hermes_cli/kanban_db.py:776-781 (tasks), 893-900 (task_events), 909-917 (task_runs) ;
- emplacement : `<racine>/kanban.db` pour `default`, `<racine>/kanban/boards/<slug>/kanban.db`
  pour les autres (hermes_cli/kanban_db.py:400-414, 562-565) ;
- sortes d'événements : website/docs/user-guide/features/kanban.md:1427-1465, et toutes
  les écritures du code installé, relevées par AST (tests/flux/sortes_hermes.py).
Le contenu des charges utiles (`summary`, `reason`, `error`, `worker_output`) n'est jamais lu.

Ajouts de W2 : un board archivé depuis le dernier passage est fini dans son archive
(flux/archives.py) ; `initialiser` place le curseur d'un board jamais lu en fin de table (mise en
service) ; le passage est lancé seul, au tic du dispatcher (flux/tic.py).

Limite connue du profil : il vient de `task_runs.profile` quand l'événement a un run, sinon
de `tasks.assignee` tel qu'il est au moment de la lecture, pas au moment de l'événement.
Après une réassignation (`assigned`, kanban_db.py:1470-1480), les anciens événements sans
run encore non lus (dont `created`) portent le nouvel assigné. La reconstruction exacte
lirait la clé `assignee` des charges de `created` et `assigned` (kanban_db.py:1284-1290,
1478-1480 ; absente du `created` d'une décomposition, kanban_db_graph.py:210) et `from`
de la réassignation suivante.
"""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from empire_harnais import config
from empire_harnais.cartes.commun import CopieRefusee, lire_copie
from empire_harnais.flux import archives
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.sessions import ouvrir_lecture_seule
from empire_harnais.flux.ecrire import IDENTIFIANT, EvenementRefuse, ecrire

# Recul d'horloge toléré par le contrôle des dates du témoin (ecart_de_base), en secondes.
MARGE_HORLOGE_S = 300

REQUETE = """
SELECT e.id, e.task_id, e.run_id, e.kind, e.created_at,
       r.profile, r.started_at, r.ended_at, t.assignee
  FROM task_events e
  LEFT JOIN task_runs r ON r.id = e.run_id
  LEFT JOIN tasks t ON t.id = e.task_id
 WHERE e.id > ?
 ORDER BY e.id
 LIMIT ?
"""


@dataclass
class Rapport:
    """Ce qu'une synchronisation a fait pour un board."""

    board: str
    db: str
    ecrits: int = 0
    ignores: dict[str, int] = field(default_factory=dict)
    inconnus: dict[str, int] = field(default_factory=dict)
    curseur: int = 0
    refuses: int = 0
    anomalie: str | None = None
    # La base archivée lue jusqu'au bout pour finir ce board (flux/archives.py), s'il y en a une.
    archive: str | None = None


def chemin_board(racine: Path, board: str) -> Path:
    if board == "default":
        return racine / "kanban.db"
    return racine / "kanban" / "boards" / board / "kanban.db"


def boards_trouves(reglages: dict[str, Any]) -> list[tuple[str, Path]]:
    """Les boards à lire : la liste réglée, sinon `default` et chaque board nommé présent."""
    racine = rg.dossier_hermes(reglages)
    voulus = config.valeur(reglages, "flux.kanban.boards", None)
    if voulus:
        return [(b, chemin_board(racine, b)) for b in voulus]
    trouves = (
        [("default", racine / "kanban.db")] if (racine / "kanban.db").is_file() else []
    )
    dossier = racine / "kanban" / "boards"
    if dossier.is_dir():
        for sous in sorted(dossier.iterdir()):
            if not sous.name.startswith("_") and (sous / "kanban.db").is_file():
                trouves.append((sous.name, sous / "kanban.db"))
    return trouves


@contextmanager
def verrou(chemin: Path) -> Iterator[None]:
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def lire_curseur(chemin: Path) -> dict[str, Any]:
    if not chemin.is_file():
        return {}
    return json.loads(chemin.read_text(encoding="utf-8"))


def sauver_curseur(chemin: Path, contenu: dict[str, Any]) -> None:
    """Remplacement atomique : le curseur est entier ou ancien, jamais tronqué."""
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
    os.replace(temporaire, chemin)


def _iso(secondes: int) -> str:
    return datetime.fromtimestamp(secondes).astimezone().isoformat(timespec="seconds")


def evenement_depuis(ligne: sqlite3.Row, board: str, statut: str) -> dict[str, Any]:
    """Une ligne du flux depuis une ligne de task_events (noms et nombres seulement)."""
    evenement: dict[str, Any] = {
        "ts": _iso(int(ligne["created_at"])),
        "board": board,
        "carte": ligne["task_id"],
        "type": "carte",
        "statut": statut,
        "source": "task_events",
    }
    profil = ligne["profile"] or ligne["assignee"]
    if isinstance(profil, str) and IDENTIFIANT.fullmatch(profil):
        evenement["profil"] = profil
    debut, fin = ligne["started_at"], ligne["ended_at"]
    if (
        debut is not None
        and fin is not None
        and int(ligne["created_at"]) >= int(fin) >= int(debut)
    ):
        evenement["duree_ms"] = (int(fin) - int(debut)) * 1000
    return {cle: evenement[cle] for cle in evenement if evenement[cle] is not None}


def _statut(sorte: str, etats: dict[str, str]) -> str:
    if sorte in etats:
        return etats[sorte]
    return sorte if IDENTIFIANT.fullmatch(sorte) else "inconnu"


def _ecrire_ou_compter(
    ligne: sqlite3.Row, rapport: Rapport, statut: str, reglages: dict[str, Any]
) -> None:
    """Écrit la ligne ; un refus de l'écrivain (une valeur qui porterait du contenu) est
    compté et la lecture continue : une ligne fautive ne bloque jamais les suivantes."""
    try:
        ecrire(evenement_depuis(ligne, rapport.board, statut), reglages)
    except EvenementRefuse:
        rapport.refuses += 1
        return
    rapport.ecrits += 1


def _traiter_lot(
    lignes: list[sqlite3.Row], rapport: Rapport, reglages: dict[str, Any]
) -> None:
    etats = config.valeur(reglages, "flux.kanban.etats", {})
    ignores = set(config.valeur(reglages, "flux.kanban.ignores", []))
    vus_ignores, vus_inconnus = Counter(rapport.ignores), Counter(rapport.inconnus)
    try:
        for ligne in lignes:
            sorte = ligne["kind"]
            if sorte in ignores and sorte not in etats:
                vus_ignores[sorte] += 1
            else:
                if sorte not in etats:
                    vus_inconnus[sorte] += 1
                _ecrire_ou_compter(ligne, rapport, _statut(sorte, etats), reglages)
            rapport.curseur = int(ligne["id"])
    finally:
        rapport.ignores, rapport.inconnus = dict(vus_ignores), dict(vus_inconnus)


def temoin(con: sqlite3.Connection, identifiant: int) -> dict[str, Any] | None:
    """L'empreinte de l'événement `identifiant` (carte, sorte, date) ; None s'il n'existe pas."""
    if identifiant <= 0:
        return None
    ligne = con.execute(
        "SELECT task_id, kind, created_at FROM task_events WHERE id = ?", (identifiant,)
    ).fetchone()
    if ligne is None:
        return None
    return {
        "id": identifiant,
        "carte": ligne[0],
        "sorte": ligne[1],
        "ts": int(ligne[2]),
    }


def ecart_de_base(con: sqlite3.Connection, curseur: dict[str, Any]) -> str | None:
    """Une anomalie si la base n'est plus celle que le curseur a lue (board recréé ou
    réimporté au même chemin), sinon None.

    Le témoin est le dernier événement lu. Présent mais différent : autre base. Absent : Hermes
    a pu l'effacer (delete_task, gc_events : kanban_db.py:3839-3862, 4016-4028) ; on regarde
    alors les dates, car Hermes date chaque événement à l'insertion, sous le verrou d'écriture
    (kanban_db.py:1845-1853) : aucun événement d'id inférieur n'est plus récent que le témoin,
    à un recul d'horloge près. Un curseur ancien, sans témoin, n'est pas contrôlé."""
    attendu = curseur.get("temoin")
    if not isinstance(attendu, dict):
        return None
    present = temoin(con, int(attendu["id"]))
    if present is not None:
        if present == attendu:
            return None
        return f"l'événement {attendu['id']} n'est plus celui déjà lu : board recréé ou réimporté ?"
    plus_recent = con.execute(
        "SELECT max(created_at) FROM task_events WHERE id <= ?", (attendu["id"],)
    ).fetchone()[0]
    if plus_recent is not None and int(plus_recent) > attendu["ts"] + MARGE_HORLOGE_S:
        return f"des événements d'id au plus {attendu['id']} sont plus récents que le dernier lu : board recréé ?"
    return None


def _controler(
    con: sqlite3.Connection, curseur: dict[str, Any], rapport: Rapport
) -> str | None:
    maximum = con.execute("SELECT coalesce(max(id), 0) FROM task_events").fetchone()[0]
    if rapport.curseur > maximum:
        return f"curseur {rapport.curseur} au-delà de la table ({maximum}) : base recréée ?"
    return ecart_de_base(con, curseur)


def _lire_les_lots(
    con: sqlite3.Connection, rapport: Rapport, reglages: dict[str, Any], fichier: Path
) -> None:
    """Lit par lots ; après chaque lot, même interrompu, le curseur et son témoin sont sauvés."""
    lot = int(config.valeur(reglages, "flux.kanban.lot", 500))
    while lignes := con.execute(REQUETE, (rapport.curseur, lot)).fetchall():
        try:
            _traiter_lot(lignes, rapport, reglages)
        finally:
            sauver_curseur(
                fichier,
                {
                    "board": rapport.board,
                    "db": rapport.db,
                    "dernier_id": rapport.curseur,
                    "temoin": temoin(con, rapport.curseur),
                },
            )


def _ouvrir(db: Path, reglages: dict[str, Any]) -> sqlite3.Connection:
    """Ouverture en place, gardée pour la recherche d'archive (flux/archives.py:233, hors du
    paquet V2-12) ; la lecture de `synchroniser` passe par `_ouvrir_copie`."""
    con = ouvrir_lecture_seule(db, rg.attente_verrou_ms(reglages))
    con.row_factory = sqlite3.Row
    return con


@contextmanager
def _ouvrir_copie(db: Path, reglages: dict[str, Any]) -> Iterator[sqlite3.Connection]:
    """La base lue par copie privée (cartes/commun.py), jamais en place."""
    with lire_copie(
        db,
        rg.attente_verrou_ms(reglages),
        reglages,
        prefixe="empire-kanban-",
        garde=rg.dossier_hermes(reglages),
    ) as con:
        con.row_factory = sqlite3.Row
        yield con


def _initialiser(con: sqlite3.Connection, rapport: Rapport, fichier: Path) -> None:
    """Le curseur en fin de table, avec son témoin, sans rien écrire au flux."""
    rapport.curseur = int(
        con.execute("SELECT coalesce(max(id), 0) FROM task_events").fetchone()[0]
    )
    sauver_curseur(fichier, {"board": rapport.board, "db": rapport.db,
                             "dernier_id": rapport.curseur,
                             "temoin": temoin(con, rapport.curseur)})  # fmt: skip


def _lire_base(
    db: Path, curseur: dict[str, Any], rapport: Rapport, reglages: dict[str, Any],
    fichier: Path, initialiser: bool,
) -> str | None:  # fmt: skip
    """Lit `db` depuis le curseur ; rend l'anomalie (et rien n'est lu), ou None."""
    with _ouvrir_copie(db, reglages) as con:
        anomalie = _controler(con, curseur, rapport)
        if anomalie is None and initialiser:
            _initialiser(con, rapport, fichier)
        elif anomalie is None:
            _lire_les_lots(con, rapport, reglages, fichier)
        return anomalie


def _finir_archive(
    archive: Path, curseur: dict[str, Any], rapport: Rapport,
    reglages: dict[str, Any], fichier: Path,
) -> None:  # fmt: skip
    """Lit l'archive jusqu'au bout (curseur sauvé après chaque lot, témoin de l'archive), puis
    remet le curseur à zéro pour le chemin d'origine (flux/archives.py)."""
    rapport.archive = str(archive)
    with _ouvrir_copie(archive, reglages) as con:
        _lire_les_lots(con, rapport, reglages, fichier)
    archives.retenir(fichier.parent, rg.dossier_hermes(reglages), archive)
    lues = [*curseur.get("archives", []), str(archive)]
    sauver_curseur(fichier, {"board": rapport.board, "db": rapport.db, "dernier_id": 0,
                             "temoin": None, "archives": lues})  # fmt: skip
    rapport.curseur = 0


def _synchroniser_board(
    board: str, db: Path, reglages: dict[str, Any], dossier: Path,
    initialiser: bool = False,
) -> Rapport:  # fmt: skip
    rapport = Rapport(board=board, db=str(db))
    fichier = dossier / f"kanban-{board}.json"
    with verrou(dossier / f"kanban-{board}.verrou"):
        try:
            _synchroniser_sous_verrou(rapport, db, reglages, fichier, initialiser)
        except CopieRefusee as e:  # rien n'est lu : ni flux, ni curseur, ni archive
            rapport.anomalie = f"copie refusée : {e}"
    return rapport


def _synchroniser_sous_verrou(
    rapport: Rapport, db: Path, reglages: dict[str, Any], fichier: Path,
    initialiser: bool,
) -> Rapport:  # fmt: skip
    board = rapport.board
    curseur = lire_curseur(fichier)
    if curseur.get("db") not in (None, str(db)):
        rapport.anomalie = f"curseur tenu pour une autre base : {curseur['db']}"
        return rapport
    rapport.curseur = int(curseur.get("dernier_id", 0))
    initialiser = initialiser and not curseur  # jamais par-dessus un curseur tenu
    present = db.is_file()
    if present:
        rapport.anomalie = _lire_base(
            db, curseur, rapport, reglages, fichier, initialiser
        )
        if rapport.anomalie is None:
            return rapport
    elif not isinstance(curseur.get("temoin"), dict):
        return rapport  # board jamais lu, ou retiré et déjà fini : rien à lire
    racine, delai = rg.dossier_hermes(reglages), rg.attente_verrou_ms(reglages)
    archive = archives.trouver(racine, board, curseur.get("temoin"), delai)
    if archive is None:
        rapport.anomalie = rapport.anomalie or (
            f"base absente : {db}, et aucune archive du board ne porte le dernier "
            "événement lu"
        )
        return rapport
    rapport.anomalie = None
    _finir_archive(archive, curseur, rapport, reglages, fichier)
    if present:  # board recréé au même nom : lu depuis le début
        rapport.anomalie = _lire_base(db, {}, rapport, reglages, fichier, initialiser)
    return rapport


def synchroniser(
    reglages: dict[str, Any],
    *,
    db: str | os.PathLike | None = None,
    board: str | None = None,
    initialiser: bool = False,
) -> list[Rapport]:
    """Écrit au flux les changements d'état nouveaux de chaque board ; rend un rapport par board.
    Sans board nommé, finit aussi les boards archivés depuis le dernier passage et les archives
    jamais lues. `initialiser` : première mise en service, le curseur va en fin de table sans
    rien écrire, et le registre des archives connues est posé (flux/archives.py)."""
    racine = rg.dossier_hermes(reglages)
    dossier = rg.dossier_curseurs(reglages)
    if db is not None:
        cibles = [(board or "default", Path(db).expanduser())]
    elif board is not None:
        cibles = [(board, chemin_board(racine, board))]
    else:
        cibles = boards_trouves(reglages)
        if not config.valeur(reglages, "flux.kanban.boards", None):
            connus = {nom for nom, _ in cibles}
            cibles += [
                (nom, chemin)
                for nom, chemin in archives.boards_a_finir(
                    dossier, lambda b: chemin_board(racine, b)
                )
                if nom not in connus
            ]
    dossier.mkdir(parents=True, exist_ok=True)
    rapports = [
        _synchroniser_board(nom, chemin, reglages, dossier, initialiser)
        for nom, chemin in cibles
    ]
    if db is None and board is None:  # les archives jamais lues, ou le registre à poser
        rapports += archives.finir_les_inconnues(reglages, initialiser)
    return rapports


# Le passage du tic finit les boards archivés (flux/archives.py) ; nom gardé ici pour l'API.
finir_les_archives = archives.finir_les_archives
