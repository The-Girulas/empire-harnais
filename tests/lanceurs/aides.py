"""Les aides des tests de M2 : une instance d'essai sous `tmp_path`, lancée comme Hermes lance.

Hermes lance un script de routine par `[interpréteur, chemin]`, sans argument
(cron/scheduler_script.py:400-429 de Hermes installé), depuis son dossier de travail. Ici :
`[sys.executable, "-B", <script>]` (`-B` : aucun `__pycache__` écrit), dans un environnement
réduit à `PATH` et à un `HOME` temporaire, sans `EMPIRE_CONFIG` ni `XDG_STATE_HOME` (M2-5).

L'instance porte :
- un foyer de Hermes : `<tmp>/hermes` pour `default`, `<tmp>/hermes/profiles/<nom>` sinon, avec
  son `config.yaml` et le lanceur copié sous `<foyer>/scripts/<sous-dossier>/` ;
- un dossier de travail avec son `empire.yaml` : l'exemple du harnais, `chemins.*` sous
  `tmp_path`, `commandes.hermes` vers un faux `hermes` ;
- un faux `hermes` qui note son argv, le corps reçu par `--body-file` et le mode de ce fichier,
  rend `{"id": …}` pour `--json`, et échoue (code 1) tant que le fichier `faux-echoue` existe.

Le dossier d'état se calcule par `routines.etat.dossier_etat` sous le même `HOME`
(criteres.md, M2, « Les tests à écrire d'abord »). Aucun test ne lance Hermes ni `sandbox-exec`.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

HARNAIS = Path(__file__).resolve().parents[2]
EXEMPLE = HARNAIS / "empire.yaml"
SCRIPTS = HARNAIS / "profils" / "default" / "scripts"
ROUTINES = HARNAIS / "profils" / "default" / "routines"
MODULE = HARNAIS / "src" / "empire_harnais" / "lanceurs"
DOC = HARNAIS / "docs" / "lanceurs.md"

ECHANTILLONNER = "controle/echantillonner.py"
SIGNAUX = "decision/suivre-signaux.py"
ENTREE_SIGNAUX = ROUTINES / "decision" / "decision-signaux.yaml"

EN_SERVICE = ["default", "chasseur", "juriste", "poste"]
CARTE_FINIE = "t_m2_fini"
FIN_CARTE = 1_800_000_000

FAUX_HERMES = """\
import json
import sys
from pathlib import Path

JOURNAL = Path({journal!r})
ECHEC = Path({echec!r})
argv = sys.argv[1:]
corps = mode = None
if "--body-file" in argv:
    fichier = Path(argv[argv.index("--body-file") + 1])
    corps = fichier.read_text(encoding="utf-8")
    mode = fichier.stat().st_mode & 0o777
with JOURNAL.open("a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": argv, "corps": corps, "mode": mode}}) + "\\n")
if ECHEC.exists():
    print("faux hermes : échec voulu", file=sys.stderr)
    sys.exit(1)
if "--json" in argv:
    print(json.dumps({{"id": "t_m2_carte"}}))
else:
    print("Created t_m2_carte  (ready, assignee=-)")
"""

# Les colonnes de la table `tasks` de Hermes v0.22.5 (hermes_cli/kanban_db.py:776-798), celles
# que lit déjà A3 (tests/controle/aides.py, COLONNES).
COLONNES_TASKS = (
    "id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT, status TEXT NOT NULL, "
    "priority INTEGER DEFAULT 0, created_by TEXT, created_at INTEGER NOT NULL, "
    "started_at INTEGER, completed_at INTEGER, "
    "workspace_kind TEXT NOT NULL DEFAULT 'scratch', workspace_path TEXT, result TEXT, "
    "idempotency_key TEXT"
)


def avec(donnees: dict, cle: str, valeur: Any) -> dict:
    """Une copie où la clé pointée vaut `valeur`."""
    copie = copy.deepcopy(donnees)
    noeud = copie
    *tete, fin = cle.split(".")
    for partie in tete:
        if not isinstance(noeud.get(partie), dict):
            noeud[partie] = {}
        noeud = noeud[partie]
    noeud[fin] = copy.deepcopy(valeur)
    return copie


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def instantane(racine: Path) -> dict[str, tuple]:
    """Chaque entrée sous `racine` (hors `__pycache__`) : dossier, ou fichier avec sa taille,
    sa date et son empreinte."""
    etat: dict[str, tuple] = {}
    racine = Path(racine)
    if not racine.exists():
        return etat
    for chemin in sorted(racine.rglob("*")):
        if "__pycache__" in chemin.parts:
            continue
        cle = str(chemin.relative_to(racine))
        if chemin.is_dir():
            etat[cle] = ("dossier",)
        else:
            st = chemin.stat()
            etat[cle] = ("fichier", st.st_size, st.st_mtime_ns, sha256(chemin))
    return etat


def ecarts(avant: dict[str, tuple], apres: dict[str, tuple]) -> set[str]:
    """Les entrées créées, changées ou retirées entre deux instantanés."""
    return {cle for cle in set(avant) | set(apres) if avant.get(cle) != apres.get(cle)}


def sortie(proc: subprocess.CompletedProcess) -> str:
    return (proc.stdout or "") + (proc.stderr or "")


class Instance:
    """Une installation d'essai sous `tmp_path`, pour un profil de foyer donné."""

    def __init__(
        self,
        tmp_path: Path,
        profil: str = "default-essai",
        reglages: dict[str, Any] | None = None,
    ) -> None:
        self.racine = Path(tmp_path).resolve()
        self.profil = profil
        self.maison = self.racine / "maison"
        self.maison.mkdir(parents=True, exist_ok=True)
        self.hermes = self.racine / "hermes"
        self.foyer = (
            self.hermes if profil == "default" else self.hermes / "profiles" / profil
        )
        self.foyer.mkdir(parents=True, exist_ok=True)
        (self.foyer / "config.yaml").write_text(
            "# le config.yaml d'un foyer d'essai (aucune valeur)\n", encoding="utf-8"
        )
        self.travail = self.racine / "instance"
        self.travail.mkdir(parents=True, exist_ok=True)
        self.journal = self.racine / "faux-hermes.jsonl"
        self.echec = self.racine / "faux-echoue"
        self.faux = self.racine / "faux_hermes.py"
        self.faux.write_text(
            FAUX_HERMES.format(journal=str(self.journal), echec=str(self.echec)),
            encoding="utf-8",
        )
        self.config = self.travail / "empire.yaml"
        self.ecrire_config(reglages or {})

    # ------------------------------------------------------------ les réglages

    def ecrire_config(self, surcharges: dict[str, Any]) -> None:
        """L'exemple du harnais, chaque chemin sous `tmp_path`, puis les surcharges pointées."""
        donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
        base = {
            "commandes.hermes": [sys.executable, str(self.faux)],
            "chemins.empire": str(self.racine / "vault"),
            "chemins.personnel": str(self.racine / "personnel"),
            "chemins.banc_cache": str(self.racine / "banc-secret"),
            "chemins.hermes": str(self.hermes),
            "boards.campagne": "chantier",
            "boards.production": ["default"],
            "garde.profils_en_service": list(EN_SERVICE),
            "profils.orchestrateur": "default",
            "profils.suffixe_essai": "-essai",
            "profils.controleur": "controleur",
        }
        for cle, valeur in {**base, **surcharges}.items():
            donnees = avec(donnees, cle, valeur)
        self.config.write_text(
            yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def reglages(self) -> dict[str, Any]:
        return config.charger(self.config)

    def etat(self, monkeypatch) -> Path:
        """Le dossier d'état que voit le lanceur : même HOME, sans XDG_STATE_HOME."""
        from empire_harnais.routines.etat import dossier_etat

        monkeypatch.setenv("HOME", str(self.maison))
        monkeypatch.delenv("XDG_STATE_HOME", raising=False)
        return Path(dossier_etat(self.reglages(), self.foyer))

    # ------------------------------------------------------------ le lanceur

    def copier(self, relatif: str) -> Path:
        """Copie le lanceur du harnais sous `<foyer>/scripts/<relatif>`."""
        source = SCRIPTS / relatif
        assert source.is_file(), f"lanceur absent du harnais : {source}"
        cible = self.foyer / "scripts" / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, cible)
        return cible

    def lancer(
        self,
        relatif: str,
        *arguments: str,
        options: tuple[str, ...] = (),
        script: Path | None = None,
        delai: float = 120,
    ) -> subprocess.CompletedProcess:
        """`[interpréteur, script]` depuis le dossier de travail, PATH et HOME seuls."""
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.maison),
        }
        chemin = script if script is not None else self.foyer / "scripts" / relatif
        return subprocess.run(
            [sys.executable, "-B", *options, str(chemin), *arguments],
            cwd=self.travail,
            env=env,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
        )

    def appels(self) -> list[dict[str, Any]]:
        if not self.journal.exists():
            return []
        return [
            json.loads(x)
            for x in self.journal.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]

    # ------------------------------------------------------------ la base du board

    def base(self, board: str = "chantier") -> Path:
        """`<chemins.hermes>/kanban/boards/<board>/kanban.db` (flux/defauts.yaml:79-81)."""
        return self.hermes / "kanban" / "boards" / board / "kanban.db"

    def carte_finie(self, board: str = "chantier", ident: str = CARTE_FINIE) -> Path:
        """Une `kanban.db` synthétique qui porte une carte finie sans fiche de contrôle : le
        tirage d'A3 la tire toujours, quelle que soit la graine (controle/echantillon.py:7)."""
        chemin = self.base(board)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(chemin)
        try:
            con.execute(f"CREATE TABLE tasks ({COLONNES_TASKS})")
            con.execute(
                "INSERT INTO tasks (id, title, body, assignee, status, created_by, "
                "created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ident,
                    f"Carte {ident}",
                    "# Le travail\n\nUne carte finie, sans fiche de contrôle.\n",
                    "chasseur",
                    "done",
                    "chasseur",
                    1_700_000_000,
                    FIN_CARTE,
                ),
            )
            con.commit()
        finally:
            con.close()
        return chemin
