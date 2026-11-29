"""Montage des tests du paquet R (la revue adverse, R36) : une carte synthétique du Tableau.

Tout est synthétique, sous `tmp_path`. Les réglages sont l'exemple `empire.yaml` du harnais, relu
sans être écrit, chaque chemin sous le dossier du test, `profils.controleur` et le modèle du
Contrôleur posés à des valeurs d'essai pour que le code les lise au lieu de les supposer.

Une `Carte` tient ses commentaires et ses événements, chacun daté, dans l'ordre où Hermes les
range. Elle rend :
- le fichier `show`, à la forme de `hermes kanban show <id> --json` (Hermes v0.22.5,
  hermes_cli/kanban.py:480-500) : `task`, `latest_summary`, `parents`, `children`, `comments`
  (`author`, `body`, `created_at`), `events` (`kind`, `payload` en table, `created_at`,
  `run_id`), `runs` ;
- une `kanban.db` aux colonnes de Hermes (hermes_cli/kanban_db.py:776-784, 885-900), la charge
  des événements en texte JSON.

Les charges suivent le code installé : `review_requested` porte `summary`, `implementer`,
`reviewer` (kanban_db.py:3376-3383) ; `changes_requested` porte `reason`, `implementer`,
`reviewer`, `status` (kanban_db.py:3466-3476) ; `blocked` porte `reason`, `kind`,
`recurrences`, `source_status` ; `unblocked` n'a pas de charge.

Ce fichier n'importe pas `empire_harnais.adverse` : chaque test l'importe, pour être rouge à part
tant que le module manque.
"""

from __future__ import annotations

import argparse
import copy
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE / "empire.yaml"
MODULE = RACINE / "src" / "empire_harnais" / "adverse"
DOC = RACINE / "docs" / "adverse.md"

CONTROLEUR = "relecteur-x"
EXECUTANT = "juriste-x"
TIERS = "eclaireur-x"
MODELE_CONTROLEUR = "meta/muse-x"
CARTE = "t_r36a"
T0 = 1_800_000_000
CORPS_SENSIBLE = (
    "[sensible:D3]\n"
    "But : déposer la réponse au greffe.\n"
    "Critères : la pièce est signée, le délai tient.\n"
)
GO = "[go:depot_formulaire] déposer la candidature"


# ---------------------------------------------------------------- réglages


def avec(donnees: dict, cle: str, valeur: Any) -> dict:
    """Une copie des réglages où la clé pointée vaut `valeur`."""
    copie = copy.deepcopy(donnees)
    noeud = copie
    *tete, fin = cle.split(".")
    for partie in tete:
        noeud = noeud.setdefault(partie, {})
    noeud[fin] = valeur
    return copie


def reglages(racine: Path, surcharges: dict[str, Any] | None = None) -> dict:
    """L'exemple `empire.yaml`, chaque chemin sous `racine`, les motifs de secrets du socle."""
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    donnees.setdefault("secrets", {})
    donnees["secrets"]["motifs"] = list(config.SOCLE["secrets"]["motifs"])
    for cle in ("empire", "personnel", "banc_cache"):
        donnees = avec(donnees, f"chemins.{cle}", str(racine / "maison" / cle))
    donnees = avec(donnees, "chemins.hermes", str(racine / "maison" / "hermes"))
    donnees = avec(donnees, "chemins.flux", str(racine / "flux"))
    donnees = avec(donnees, "profils.controleur", CONTROLEUR)
    donnees = avec(donnees, "modeles.controleur", MODELE_CONTROLEUR)
    for cle, valeur in (surcharges or {}).items():
        donnees = avec(donnees, cle, valeur)
    return donnees


def ecrire_config(
    racine: Path, surcharges: dict[str, Any] | None = None, nom: str = "empire.yaml"
) -> Path:
    chemin = racine / nom
    chemin.write_text(
        yaml.safe_dump(reglages(racine, surcharges), allow_unicode=True),
        encoding="utf-8",
    )
    return chemin


def lignes_flux(racine: Path) -> list[dict]:
    dossier = racine / "flux"
    if not dossier.is_dir():
        return []
    sortie = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                sortie.append(json.loads(ligne))
    return sortie


# ---------------------------------------------------------------- la carte


class Carte:
    """Une carte, ses commentaires et ses événements, datés de dix secondes en dix secondes."""

    def __init__(
        self,
        ident: str = CARTE,
        corps: str = CORPS_SENSIBLE,
        executant: str = EXECUTANT,
        controleur: str = CONTROLEUR,
    ):
        self.ident = ident
        self.corps = corps
        self.executant = executant
        self.controleur = controleur
        self.assignee = executant
        self.t = T0
        self.commentaires: list[dict] = []
        self.evenements: list[dict] = []

    # -- le temps et les briques

    def _tic(self, meme_seconde: bool) -> int:
        if not meme_seconde:
            self.t += 10
        return self.t

    def commenter(self, auteur: str, corps: str, meme_seconde: bool = False) -> "Carte":
        self.commentaires.append(
            {"author": auteur, "body": corps, "created_at": self._tic(meme_seconde)}
        )
        return self

    def evenement(
        self, sorte: str, charge: dict | None, meme_seconde: bool = False
    ) -> "Carte":
        self.evenements.append(
            {
                "kind": sorte,
                "payload": charge,
                "created_at": self._tic(meme_seconde),
                "run_id": None,
            }
        )
        return self

    # -- la revue native

    def revue(
        self, reviewer: str | None = None, implementer: str | None = None
    ) -> "Carte":
        relecteur = self.controleur if reviewer is None else reviewer
        self.assignee = relecteur or self.assignee
        return self.evenement(
            "review_requested",
            {
                "summary": "prêt pour la revue",
                "implementer": implementer or self.executant,
                "reviewer": relecteur,
            },
        )

    def changements(
        self, reviewer: str | None = None, meme_seconde: bool = False
    ) -> "Carte":
        relecteur = self.controleur if reviewer is None else reviewer
        self.assignee = self.executant
        return self.evenement(
            "changes_requested",
            {
                "reason": "objections en commentaires",
                "implementer": self.executant,
                "reviewer": relecteur,
                "status": "ready",
            },
            meme_seconde=meme_seconde,
        )

    # -- les marqueurs

    def objecter(self, *paires: tuple[str, str], auteur: str | None = None) -> "Carte":
        corps = "\n".join(f"[objection:{i}] {texte}" for i, texte in paires)
        return self.commenter(auteur or self.controleur, corps)

    def lever(self, *ids: str, auteur: str | None = None) -> "Carte":
        corps = "\n".join(f"[levee:{i}]" for i in ids)
        return self.commenter(auteur or self.controleur, corps)

    def repondre(self, *paires: tuple[str, str], auteur: str | None = None) -> "Carte":
        corps = "\n".join(f"[reponse:{i}] {texte}" for i, texte in paires)
        return self.commenter(auteur or self.executant, corps)

    def tour(
        self,
        objections: tuple = (),
        levees: tuple = (),
        reponses: tuple = (),
    ) -> "Carte":
        """Un tour entier : revue vers le Contrôleur, ses levées et objections, son retour,
        puis les réponses de l'exécutant."""
        self.revue()
        if levees:
            self.lever(*levees)
        if objections:
            self.objecter(*objections)
        self.changements()
        if reponses:
            self.repondre(*reponses)
        return self

    def bloquer(self, raison: str = GO, sorte: str | None = "needs_input") -> "Carte":
        charge = {"reason": raison, "recurrences": 1, "source_status": "running"}
        if sorte is not None:
            charge["kind"] = sorte
        return self.evenement("blocked", charge)

    def debloquer(self) -> "Carte":
        return self.evenement("unblocked", None)

    def poster(self, texte: str, auteur: str | None = None) -> "Carte":
        return self.commenter(auteur or self.executant, texte)

    # -- les rendus

    def show(self) -> dict:
        return {
            "task": {
                "id": self.ident,
                "title": "une carte sensible",
                "body": self.corps,
                "assignee": self.assignee,
                "status": "ready",
                "created_at": T0,
            },
            "latest_summary": None,
            "parents": [],
            "children": [],
            "comments": copy.deepcopy(self.commentaires),
            "events": copy.deepcopy(self.evenements),
            "runs": [],
        }

    def ecrire_show(self, dossier: Path, nom: str = "show.json") -> Path:
        chemin = dossier / nom
        chemin.write_text(json.dumps(self.show(), ensure_ascii=False), encoding="utf-8")
        return chemin

    def ecrire_base(self, chemin: Path) -> Path:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(chemin)
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT,
                status TEXT NOT NULL, priority INTEGER DEFAULT 0, created_by TEXT,
                created_at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS task_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                author TEXT NOT NULL, body TEXT NOT NULL, created_at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, run_id INTEGER,
                kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL);
            """
        )
        con.execute(
            "INSERT OR REPLACE INTO tasks (id, title, body, assignee, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                self.ident,
                "une carte sensible",
                self.corps,
                self.assignee,
                "running",
                T0,
            ),
        )
        con.executemany(
            "INSERT INTO task_comments (task_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            [
                (self.ident, c["author"], c["body"], c["created_at"])
                for c in self.commentaires
            ],
        )
        con.executemany(
            "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
            "VALUES (?, NULL, ?, ?, ?)",
            [
                (
                    self.ident,
                    e["kind"],
                    None if e["payload"] is None else json.dumps(e["payload"]),
                    e["created_at"],
                )
                for e in self.evenements
            ],
        )
        con.commit()
        con.close()
        return chemin


def carte_deux_tours(corps: str = CORPS_SENSIBLE) -> Carte:
    """Deux tours faits : O1 levée au second tour, O2 répondue mais non levée, O3 neuve."""
    return (
        Carte(corps=corps)
        .tour(
            objections=(
                ("O1", "la pièce 3 n'est pas signée"),
                ("O2", "le délai court du 2"),
            ),
            reponses=(
                ("O1", "signée, voir pièce 3 bis"),
                ("O2", "le délai court du 5"),
            ),
        )
        .tour(
            levees=("O1",),
            objections=(("O3", "le bordereau manque"),),
            reponses=(("O3", "bordereau ajouté"),),
        )
    )


# ---------------------------------------------------------------- la commande


@dataclass(frozen=True)
class Sortie:
    code: int
    out: str
    err: str

    def json(self) -> Any:
        return json.loads(self.out)


def lancer(capsys, *argv: Any) -> Sortie:
    """Mène `empire adverse <argv>` par un analyseur neuf où `adverse.cli.register` pose
    `adverse`. Le code est celui que rend `func`, ou celui d'une sortie d'argparse."""
    from empire_harnais.adverse import cli as adverse_cli

    analyseur = argparse.ArgumentParser(prog="empire")
    sous = analyseur.add_subparsers(dest="commande", required=True)
    adverse_cli.register(sous)
    capsys.readouterr()
    try:
        args = analyseur.parse_args(["adverse", *(str(a) for a in argv)])
        code = int(args.func(args) or 0)
    except SystemExit as sortie:
        code = sortie.code if isinstance(sortie.code, int) else 2
    lu = capsys.readouterr()
    return Sortie(code, lu.out, lu.err)
