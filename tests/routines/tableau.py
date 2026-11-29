"""Le Tableau de Hermes v0.22.5 pour les essais d'A2, bâti à l'exécution sous tmp_path.

Le schéma est `donnees/tableau.sql` (colonnes de hermes_cli/kanban_db.py:776-971). Les bases
sont aux lieux que Hermes leur donne : `<chemins.hermes>/kanban.db` pour le board default,
`<chemins.hermes>/kanban/boards/<slug>/kanban.db` sinon (src/empire_harnais/flux/defauts.yaml:80-82).
Les charges et les métadonnées sont écrites en JSON, comme Hermes les écrit.
"""

from __future__ import annotations

import calendar
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import yaml

DONNEES = Path(__file__).resolve().parent / "donnees"
# La naissance des cartes d'essai : le 1er novembre 2026 à midi, UTC (secondes, comme Hermes).
T0 = calendar.timegm((2026, 11, 1, 12, 0, 0))
JOUR = 86400


def base_du_board(hermes: Path, board: str) -> Path:
    """Le fichier de la base d'un board, au lieu que Hermes lui donne."""
    if board == "default":
        return hermes / "kanban.db"
    return hermes / "kanban" / "boards" / board / "kanban.db"


class Tableau:
    """Une base de board, créée vide au schéma réduit, que l'essai remplit."""

    def __init__(self, hermes: Path, board: str = "default") -> None:
        self.board = board
        self.chemin = base_du_board(hermes, board)
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        schema = (DONNEES / "tableau.sql").read_text(encoding="utf-8")
        with closing(sqlite3.connect(self.chemin)) as con:
            con.executescript(schema)
            con.commit()
        self._horloge = T0

    def _ecrire(self, sql: str, valeurs: tuple) -> int:
        with closing(sqlite3.connect(self.chemin)) as con:
            curseur = con.execute(sql, valeurs)
            con.commit()
            return int(curseur.lastrowid or 0)

    def carte(
        self,
        ident: str,
        *,
        statut: str = "running",
        cree_par: str = "default",
        assigne: str = "default",
        cree_a: int = T0,
        abonnee: bool = True,
    ) -> str:
        """Une carte ; abonnée, elle a sa ligne dans kanban_notify_subs."""
        self._ecrire(
            "INSERT INTO tasks (id, title, assignee, status, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ident, "Carte d'essai", assigne, statut, cree_par, cree_a),
        )
        if abonnee:
            self.abonner(ident, cree_a)
        return ident

    def abonner(self, carte: str, a: int = T0) -> None:
        """L'abonnement né d'une session de passerelle (kanban.md:1251)."""
        self._ecrire(
            "INSERT INTO kanban_notify_subs (task_id, platform, chat_id, thread_id, "
            "chat_type, delivery_mode, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (carte, "discord", "salon-essai", "", "dm", "notify+wake", a),
        )

    def evenement(
        self,
        carte: str,
        sorte: str,
        charge: dict[str, Any] | None = None,
        *,
        a: int | None = None,
        run: int | None = None,
    ) -> int:
        """Un événement de task_events ; sans date, une minute après le précédent."""
        if a is None:
            self._horloge += 60
            a = self._horloge
        else:
            self._horloge = max(self._horloge, a)
        texte = None if charge is None else json.dumps(charge, ensure_ascii=False)
        return self._ecrire(
            "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (carte, run, sorte, texte, a),
        )

    def run(
        self,
        carte: str,
        *,
        statut: str,
        issue: str | None,
        debut: int,
        fin: int | None,
        metadata: dict[str, Any] | None = None,
        profil: str = "default",
    ) -> int:
        """Un run de task_runs ; les métadonnées en JSON, comme `_end_run` les écrit."""
        texte = None if metadata is None else json.dumps(metadata, ensure_ascii=False)
        return self._ecrire(
            "INSERT INTO task_runs (task_id, profile, status, started_at, ended_at, outcome, "
            "metadata) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (carte, profil, statut, debut, fin, issue, texte),
        )


def charger_releve(tableau: Tableau, scenario: str) -> None:
    """Remplit la base avec un scénario de `donnees/releve_suivi.yaml`."""
    donnees = yaml.safe_load(
        (DONNEES / "releve_suivi.yaml").read_text(encoding="utf-8")
    )[scenario]
    for c in donnees["cartes"]:
        tableau.carte(
            c["id"], statut=c["statut"], cree_par=c["cree_par"], abonnee=c["abonnee"]
        )
    for e in donnees["evenements"]:
        tableau.evenement(e["carte"], e["sorte"], e.get("charge"), a=T0 + e["decalage"])
