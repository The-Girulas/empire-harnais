"""Le rattrapage par task_events : chaque clôture et chaque « stale », quelle que soit la voie.

Le crochet `kanban_task_completed` ne part que dans un processus où le plugin est activé, et
jamais dans un worker géré en mode sûr (`safe_worker_enabled()` coupe tous les crochets,
hermes_cli/lifecycle.py:30-35, plugins_dispatch.py:265-268) ; une clôture faite ailleurs (Desktop
servi par un autre profil, terminal d'un autre HERMES_HOME, worker en mode sûr), et tout
« stale » (aucun crochet ne le porte), ne se voient que dans la table `task_events`.
Le lecteur reprend celui du flux (A3) : mêmes boards (`flux.kanban.boards_trouves`), même
ouverture en lecture seule, même verrou, même curseur à témoin (`flux.kanban.lire_curseur`,
`sauver_curseur`, `temoin`, `ecart_de_base`), avec un curseur à lui dans `observateur.etat`.
Sortes lues : `completed` (kanban_db.py:2733-2737) et `stale` (kanban_db_dispatch.py:849).
Le contenu des charges utiles n'est jamais lu.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais.flux.kanban import (
    boards_trouves,
    ecart_de_base,
    lire_curseur,
    sauver_curseur,
    temoin,
    verrou,
)
from empire_harnais.observateur import kanban
from empire_harnais.observateur import reglages as R
from empire_harnais.observateur.traitement import (
    CarteIntrouvable,
    traiter_cloture,
    traiter_stale,
)

REQUETE = (
    "SELECT id, task_id, run_id, kind FROM task_events "
    "WHERE id > ? AND kind IN ('completed', 'stale') ORDER BY id LIMIT ?"
)


@dataclass
class Rapport:
    """Ce qu'une relecture a fait pour un board."""

    board: str
    db: str
    lus: int = 0
    actions: dict[str, int] = field(default_factory=dict)
    curseur: int = 0
    anomalie: str | None = None
    erreurs: list[str] = field(default_factory=list)


def _traiter(reglages: dict, board: str, ligne: sqlite3.Row) -> str:
    if ligne["kind"] == "completed":
        run_id = ligne["run_id"]
        res = traiter_cloture(reglages, board, ligne["task_id"], run_id, {})
    else:
        res = traiter_stale(reglages, board, ligne["task_id"])
    return res.action


def _sauver(fichier: Path, con: sqlite3.Connection, rapport: Rapport) -> None:
    sauver_curseur(
        fichier,
        {
            "board": rapport.board,
            "db": rapport.db,
            "dernier_id": rapport.curseur,
            "temoin": temoin(con, rapport.curseur),
        },
    )


def _lire_les_lots(
    con: sqlite3.Connection, reglages: dict, rapport: Rapport, fichier: Path
) -> None:
    """Traite les événements dans l'ordre ; s'arrête à la première panne (le curseur reste
    avant elle : la prochaine relecture la reprend). Une carte effacée ne bloque rien."""
    vus: Counter = Counter(rapport.actions)
    try:
        while lignes := con.execute(
            REQUETE, (rapport.curseur, R.lot(reglages))
        ).fetchall():
            for ligne in lignes:
                try:
                    vus[_traiter(reglages, rapport.board, ligne)] += 1
                except CarteIntrouvable:
                    vus["carte_absente"] += 1
                except Exception as e:  # noqa: BLE001 : toute panne est rapportée, nommée
                    rapport.erreurs.append(f"{ligne['kind']} {ligne['task_id']} : {e}")
                    return
                rapport.lus += 1
                rapport.curseur = int(ligne["id"])
            _sauver(fichier, con, rapport)
    finally:
        rapport.actions = dict(vus)
        _sauver(fichier, con, rapport)


def _anomalie(
    con: sqlite3.Connection, curseur: dict[str, Any], dernier: int
) -> str | None:
    maximum = con.execute("SELECT coalesce(max(id), 0) FROM task_events").fetchone()[0]
    if dernier > maximum:
        return f"curseur {dernier} au-delà de la table ({maximum}) : base recréée ?"
    return ecart_de_base(con, curseur)


def _relire_board(
    reglages: dict, board: str, db: Path, dossier: Path, initialiser: bool
) -> Rapport:
    rapport = Rapport(board=board, db=str(db))
    fichier = dossier / f"curseur-{board}.json"
    with verrou(dossier / f"curseur-{board}.verrou"):
        curseur = lire_curseur(fichier)
        if curseur.get("db") not in (None, str(db)):
            rapport.anomalie = f"curseur tenu pour une autre base : {curseur['db']}"
            return rapport
        rapport.curseur = int(curseur.get("dernier_id", 0))
        try:
            con = kanban.ouvrir(db, reglages)
        except (OSError, sqlite3.Error) as e:
            rapport.erreurs.append(str(e))
            return rapport
        try:
            rapport.anomalie = _anomalie(con, curseur, rapport.curseur)
            if rapport.anomalie is None and initialiser:
                rapport.curseur = int(
                    con.execute(
                        "SELECT coalesce(max(id), 0) FROM task_events"
                    ).fetchone()[0]
                )
                _sauver(fichier, con, rapport)
            elif rapport.anomalie is None:
                _lire_les_lots(con, reglages, rapport, fichier)
        except sqlite3.Error as e:
            rapport.erreurs.append(f"base illisible : {e}")
        finally:
            con.close()
    return rapport


def curseur_present(reglages: dict, board: str) -> bool:
    """Vrai si l'observateur a déjà un curseur pour ce board (tic : mise en service, W2)."""
    return (R.dossier_etat(reglages) / f"curseur-{board}.json").is_file()


def relire(
    reglages: dict,
    *,
    board: str | None = None,
    db: str | Path | None = None,
    initialiser: bool = False,
) -> list[Rapport]:
    """Traite les clôtures et les « stale » nouveaux de chaque board ; `initialiser` place le
    curseur en fin de table sans rien traiter (première mise en service)."""
    if db is not None:
        cibles = [(board or "default", Path(db).expanduser())]
    elif board is not None:
        cibles = [(board, kanban.chemin_db(reglages, board))]
    else:
        cibles = boards_trouves(reglages)
    dossier = R.dossier_etat(reglages)
    dossier.mkdir(parents=True, exist_ok=True)
    return [
        _relire_board(reglages, nom, chemin, dossier, initialiser)
        for nom, chemin in cibles
    ]
