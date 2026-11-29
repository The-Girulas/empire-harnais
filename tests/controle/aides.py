"""Aides des tests du Contrôleur (A3) : réglages de l'exemple, fiches, cartes, banc de la routine.

Les réglages se passent aux fonctions par un dictionnaire, jamais par `charger()` : c'est
l'exemple `empire.yaml` du harnais, lu sans être écrit, avec les motifs de secrets du socle
(`config.SOCLE`, `secrets.motifs`), que l'exemple laisse au socle (`secrets: {}`).
Toute autre donnée vient d'une fixture sous `tmp_path`.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE / "empire.yaml"
MODULE = RACINE / "src" / "empire_harnais" / "controle"
PROFIL_CONTROLEUR = RACINE / "profils" / "controleur"
SCRIPTS_DEFAULT = RACINE / "profils" / "default" / "scripts"
ROUTINES_CONTROLE = RACINE / "profils" / "default" / "routines" / "controle"

# Les champs d'une entrée « ajouter », figés au commit ea3806f
# (src/empire_harnais/releve/manifeste.py:57-63, `_CHAMPS_AJOUT`), écrits ici en littéral.
CHAMPS_AJOUT = {
    "nom", "deliver", "failure_deliver", "repeat", "skills", "script", "workdir", "model",
    "provider", "reasoning_effort", "no_agent", "decision", "schedule", "prompt", "reprendre",
}  # fmt: skip
# La forme d'une clé de réglage (src/empire_harnais/releve/manifeste.py:72, `_CLE_REGLAGE`).
CLE_REGLAGE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_-]+)*$")

CRITERES = {
    "impact": "une erreur se voit et se corrige",
    "reversibilite": "réversible par git",
    "volume": "une page",
    "nouveaute": "déjà faite trois fois",
    "historique_general": "aucun écart au dernier lot",
}
EXECUTANTS = "xiaomi/mimo-v2.6-pro"
CONTROLEUR = "meta/muse-ember"
BOARD = "chantier"
GRAINE = 7


# ---------------------------------------------------------------- réglages


def exemple() -> dict:
    """L'exemple `empire.yaml`, avec les motifs de secrets du socle."""
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    donnees.setdefault("secrets", {})
    donnees["secrets"]["motifs"] = list(config.SOCLE["secrets"]["motifs"])
    return donnees


def avec(reglages: dict, cle: str, valeur: Any) -> dict:
    """Une copie des réglages où la clé pointée vaut `valeur`."""
    copie = copy.deepcopy(reglages)
    noeud = copie
    *tete, fin = cle.split(".")
    for partie in tete:
        noeud = noeud.setdefault(partie, {})
    noeud[fin] = valeur
    return copie


def lire(reglages: dict, cle: str) -> Any:
    noeud: Any = reglages
    for partie in cle.split("."):
        noeud = noeud[partie]
    return noeud


# ---------------------------------------------------------------- secrets


def faux_secret() -> str:
    """Un faux secret construit à l'exécution, à la forme du premier motif du socle."""
    return "-".join(["sk", "temoin", secrets.token_hex(12)])


def a_forme_de_secret(texte: str) -> bool:
    return any(re.search(m, texte) for m in config.SOCLE["secrets"]["motifs"])


# ---------------------------------------------------------------- fiches et cartes


def fiche(categorie: str = "livrable", **champs: Any) -> dict:
    """Une fiche de contrôle complète : chaque critère de l'exemple a son texte."""
    donnees: dict[str, Any] = {
        "categorie": categorie,
        "zone_dangereuse": False,
        "criteres": dict(CRITERES),
    }
    donnees.update(champs)
    return donnees


def corps(
    fiche_controle: dict | None, *, patron: dict | None = None, texte: str = ""
) -> str:
    """Le corps d'une carte : l'en-tête YAML (`controle:` à côté de `patron:`), puis le texte."""
    entete: dict[str, Any] = {}
    if patron is not None:
        entete["patron"] = patron
    if fiche_controle is not None:
        entete["controle"] = fiche_controle
    tete = (
        "---\n" + yaml.safe_dump(entete, allow_unicode=True, sort_keys=False) + "---\n"
    )
    return tete + (texte or "# Le travail\n\nLe texte de la carte.\n")


def carte(
    identifiant: str, fiche_controle: dict | None, assignee: str = "chasseur"
) -> dict:
    """Une carte finie, aux noms de colonnes de la table `tasks` de Hermes."""
    return {
        "id": identifiant,
        "assignee": assignee,
        "status": "done",
        "body": corps(fiche_controle),
        "completed_at": 1_800_000_000,
    }


def routine_passage(**champs: Any) -> dict:
    return fiche("routine", phase="passage", **champs)


# ---------------------------------------------------------------- pièces du harnais


def entete_yaml(texte: str) -> dict:
    """L'en-tête YAML de tête d'un fichier Markdown (entre les deux premières lignes `---`)."""
    lignes = texte.splitlines()
    assert lignes and lignes[0].strip() == "---", "en-tête YAML de tête absent"
    fin = next(i for i, ligne in enumerate(lignes[1:], 1) if ligne.strip() == "---")
    donnees = yaml.safe_load("\n".join(lignes[1:fin]))
    assert isinstance(donnees, dict)
    return donnees


def dossier_de_la_grille() -> Path:
    """Le skill de la grille commune, `profils/controleur/skills/empire/grille-controleur/` ; les
    autres skills de ce dossier (methode-controleur, paquet des manifestes) n'en sont pas."""
    trouves = sorted(PROFIL_CONTROLEUR.glob("skills/empire/grille-controleur/SKILL.md"))
    assert len(trouves) == 1, (
        f"une grille attendue sous skills/empire/, trouvé {trouves}"
    )
    return trouves[0].parent


def nom_de_la_grille() -> str:
    return entete_yaml(
        (dossier_de_la_grille() / "SKILL.md").read_text(encoding="utf-8")
    )["name"]


def entree_de_la_routine() -> tuple[Path, dict]:
    """La seule entrée « ajouter » sous `profils/default/routines/controle/`."""
    fichiers = sorted(ROUTINES_CONTROLE.glob("*.yaml")) + sorted(
        ROUTINES_CONTROLE.glob("*.yml")
    )
    assert len(fichiers) == 1, (
        f"une entrée attendue sous {ROUTINES_CONTROLE}, trouvé {fichiers}"
    )
    donnees = yaml.safe_load(fichiers[0].read_text(encoding="utf-8"))
    assert isinstance(donnees, dict), "l'entrée est une table"
    return fichiers[0], donnees


def script_de_la_routine() -> Path:
    """Le script que nomme l'entrée, relatif à `$HERMES_HOME/scripts/`."""
    _, entree = entree_de_la_routine()
    return SCRIPTS_DEFAULT / entree["script"]


# ---------------------------------------------------------------- le banc de la routine

COLONNES = (
    "id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT, status TEXT NOT NULL, "
    "priority INTEGER DEFAULT 0, created_by TEXT, created_at INTEGER NOT NULL, "
    "started_at INTEGER, completed_at INTEGER, "
    "workspace_kind TEXT NOT NULL DEFAULT 'scratch', workspace_path TEXT, result TEXT, "
    "idempotency_key TEXT"
)

FAUX_HERMES = """\
import json
import sys
from pathlib import Path

JOURNAL = Path({journal!r})
argv = sys.argv[1:]
corps_hex = corps = None
if "--body-file" in argv:
    octets = Path(argv[argv.index("--body-file") + 1]).read_bytes()
    corps_hex = octets.hex()
    corps = octets.decode("utf-8", errors="replace")
with JOURNAL.open("a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": argv, "corps_hex": corps_hex, "corps": corps}}) + "\\n")
print("Created t_revue  (ready, assignee=-)")
"""


def ecrire_kanban(chemin: Path, cartes: list[dict]) -> Path:
    """Une `kanban.db` synthétique, table `tasks` aux colonnes de Hermes v0.22.5
    (hermes_cli/kanban_db.py:776-798). Les champs absents d'une carte prennent un témoin."""
    con = sqlite3.connect(chemin)
    try:
        con.execute(f"CREATE TABLE tasks ({COLONNES})")
        for c in cartes:
            con.execute(
                "INSERT INTO tasks (id, title, body, assignee, status, created_by, created_at, "
                "completed_at, workspace_path, result) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    c["id"],
                    c.get("title", f"TEMOIN-TITRE-{c['id']}"),
                    c["body"],
                    c["assignee"],
                    c.get("status", "done"),
                    c.get("created_by", f"TEMOIN-AUTEUR-{c['id']}"),
                    1_700_000_000,
                    c.get("completed_at", 1_800_000_000),
                    c.get("workspace_path", f"/tmp/TEMOIN-ESPACE-{c['id']}"),
                    c.get("result", f"TEMOIN-RESUME-{c['id']}"),
                ),
            )
        con.commit()
    finally:
        con.close()
    return chemin


def instantane(racine: Path) -> dict:
    """Chaque entrée sous `racine` : type, taille, date et empreinte des fichiers."""
    etat = {}
    for chemin in sorted(racine.rglob("*")):
        cle = str(chemin.relative_to(racine))
        if chemin.is_dir():
            etat[cle] = ("dossier",)
        else:
            st = chemin.stat()
            empreinte = hashlib.sha256(chemin.read_bytes()).hexdigest()
            etat[cle] = ("fichier", st.st_size, st.st_mtime_ns, empreinte)
    return etat


class Banc:
    """Une installation d'essai sous `tmp_path` : un faux `hermes` qui note son argv et le corps
    reçu, une `kanban.db` synthétique, l'exemple `empire.yaml` où `commandes.hermes` vise le faux,
    et les chemins d'état du script (curseur, historique, consignes)."""

    def __init__(self, racine: Path):
        self.racine = racine
        self.journal = racine / "faux-hermes.jsonl"
        self.faux = racine / "faux_hermes.py"
        self.faux.write_text(
            FAUX_HERMES.format(journal=str(self.journal)), encoding="utf-8"
        )
        self.base = racine / "kanban.db"
        self.etat = racine / "etat"
        self.etat.mkdir()
        self.curseur = self.etat / "curseur.json"
        self.historique = self.etat / "historique.jsonl"
        self.consignes = racine / "consignes"
        self.consignes.mkdir()
        self.config = self.ecrire_config(exemple())

    def ecrire_config(self, reglages: dict, nom: str = "empire.yaml") -> Path:
        reglages = avec(reglages, "commandes.hermes", [sys.executable, str(self.faux)])
        # Aucun dossier réel de l'Empire ni de Hermes : chaque chemin vise `tmp_path`.
        for cle in ("empire", "personnel", "banc_cache", "hermes"):
            reglages = avec(
                reglages, f"chemins.{cle}", str(self.racine / "maison" / cle)
            )
        chemin = self.racine / nom
        chemin.write_text(
            yaml.safe_dump(reglages, allow_unicode=True), encoding="utf-8"
        )
        return chemin

    def cartes(self, cartes: list[dict]) -> None:
        ecrire_kanban(self.base, cartes)

    def lancer(
        self, *options: str, config_: Path | None = None
    ) -> subprocess.CompletedProcess:
        argv = [
            sys.executable,
            str(script_de_la_routine()),
            "--config", str(config_ or self.config),
            "--db", str(self.base),
            "--board", BOARD,
            "--curseur", str(self.curseur),
            "--historique", str(self.historique),
            "--consignes", str(self.consignes),
            "--graine", str(GRAINE),
            *options,
        ]  # fmt: skip
        return subprocess.run(
            argv,
            capture_output=True,
            text=True,
            cwd=self.racine,
            timeout=120,
            env={**_env_propre(), "PYTHONDONTWRITEBYTECODE": "1"},
        )

    def appels(self) -> list[dict]:
        if not self.journal.exists():
            return []
        return [
            json.loads(x) for x in self.journal.read_text(encoding="utf-8").splitlines()
        ]


def _env_propre() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith("HERMES_")}


def plan(sortie: subprocess.CompletedProcess) -> dict:
    """Le plan que rend le script : un objet JSON sur sa sortie."""
    assert sortie.returncode == 0, sortie.stderr
    donnees = json.loads(sortie.stdout)
    assert isinstance(donnees, dict)
    return donnees


def argv_attendu(
    argv: list[str], carte_id: str, assignee: str, skills: list[str]
) -> None:
    """L'argv reçu par le faux `hermes` (après `commandes.hermes`), à la forme d'A3-4."""
    assert argv[:4] == ["kanban", "--board", BOARD, "create"], argv
    assert isinstance(argv[4], str) and argv[4].strip(), "un titre non vide"
    assert argv[5] == "--body-file", argv
    attendu = ["--assignee", assignee]
    for nom in skills:
        attendu += ["--skill", nom]
    attendu += ["--idempotency-key", f"revue-{carte_id}"]
    assert argv[7:] == attendu, argv
