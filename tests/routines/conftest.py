"""Les montages des tests d'A2, les routines d'Amadeus.

Critères : `[source privée]` de la campagne, et ses arbitrages
(`[source privée]`, A2). Le module est importé à l'appel, par le montage
`routines` : tant qu'il manque, chaque test le dit, un par un. Les réglages passent par un
dictionnaire, jamais par `config.charger()` (règle 4 des règles communes) : le socle, les défauts
des modules, puis les clés d'A2 aux valeurs de l'exemple `empire.yaml`, complétées des valeurs
d'instance que le pilote donne pour `briefings.heures` et `suivi.intervalle`. Tout chemin est
sous `tmp_path` ; un script se lance dans un environnement réduit à PATH et à un HOME
temporaire.
"""

from __future__ import annotations

import copy
import importlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais import config

from .tableau import Tableau

HARNAIS = Path(__file__).resolve().parents[2]
DONNEES = Path(__file__).resolve().parent / "donnees"
ROUTINES = HARNAIS / "profils" / "default" / "routines" / "amadeus"
SCRIPTS = HARNAIS / "profils" / "default" / "scripts" / "amadeus"
MODULE = HARNAIS / "src" / "empire_harnais" / "routines"
DOC = HARNAIS / "docs" / "routines.md"

# Les valeurs d'instance que le pilote donne au soldat (arbitrages, A2).
HEURES_PILOTE = ["08:30", "21:30"]
INTERVALLE_PILOTE = "15min"

# Les clés d'A2 aux valeurs de l'exemple (empire.yaml:263-317 du harnais, commit ea3806f),
# `briefings.heures` et `suivi.intervalle` aux valeurs du pilote.
CLES_A2: dict[str, Any] = {
    "enlisement": {
        "repetitions": 3,
        "echecs_avant_releve": 2,
        "corrections_avant_reconception": 3,
        "refus": {"consecutifs": 3, "total": 20},
        "pilote": {"gestes": 3, "corrections_ratees": 2},
    },
    "tolerances": {
        "dimensions": ["delai", "appetit", "perimetre", "qualite", "risque"],
        "ecart_delai_exception": 0.5,
        "escalade_echelons": 1,
    },
    "canaux": {
        "quotidien": "desktop",
        "urgent": "discord",
        "bots_discord": 1,
        "telegram": False,
    },
    "alertes": {
        "niveaux": {
            "N1": {"delai": "immediat", "regroupe": False},
            "N2": {"delai": "immediat", "regroupe": True},
            "N3": {"delai": "prochain_briefing", "regroupe": False},
            "N4": {"delai": "briefing_matin_ou_soir", "regroupe": False},
            "N5": {"delai": "registre", "regroupe": False},
        },
        "discord": ["N1", "N2"],
        "briefing": ["N3", "N4"],
        "registre": ["N5"],
        "seuil_incident": None,
    },
    "briefings": {"moments": ["matin", "soir"], "heures": list(HEURES_PILOTE)},
    "suivi": {"intervalle": INTERVALLE_PILOTE},
}

NOMS_A2 = {
    "amadeus-suivi",
    "amadeus-vigie",
    "amadeus-briefing-matin",
    "amadeus-briefing-soir",
}
RELAIS = {
    "f723721da313": ("relais-cost-watchdog.py", "cost-watchdog.py"),
    "682ae95e647c": ("relais-serve-watch.py", "serve-watch.py"),
}


def faux_secret() -> str:
    """Un faux secret à la forme du premier motif du socle (`sk-...`), construit à l'exécution :
    le harnais refuse toute liste blanche de gitleaks."""
    return "sk" + "-" + "".join(chr(ord("A") + (i * 7) % 26) for i in range(24))


@pytest.fixture
def routines():
    """Le module d'A2, importé à l'appel."""
    return importlib.import_module("empire_harnais.routines")


def reglages_pour(racine: Path, dessus: dict[str, Any] | None = None) -> dict[str, Any]:
    """Le socle, les défauts des modules, les clés d'A2, des chemins sous `racine`, puis `dessus`
    (fusion profonde, listes remplacées)."""
    for nom in ("vault", "hermes"):
        (racine / nom).mkdir(parents=True, exist_ok=True)
    modules, _ = config.defauts_modules()
    base = copy.deepcopy(config.SOCLE)
    for nom in sorted(modules):
        base = config.fusionner(base, modules[nom])
    base = config.fusionner(base, CLES_A2)
    base = config.fusionner(
        base,
        {
            "chemins": {
                "empire": str(racine / "vault"),
                "personnel": str(racine / "Prive"),
                "flux": str(racine / "flux"),
                "hermes": str(racine / "hermes"),
            },
            "boards": {"production": ["default"], "campagne": None},
        },
    )
    return config.fusionner(base, dessus or {})


class Scene:
    """Un essai en processus : des réglages, un dossier d'état et les bases du Tableau."""

    def __init__(self, racine: Path) -> None:
        self.racine = racine
        self.reglages = reglages_pour(racine)
        self.etat = racine / "etat"
        self.etat.mkdir()
        self._tableaux: dict[str, Tableau] = {}

    @property
    def hermes(self) -> Path:
        return Path(self.reglages["chemins"]["hermes"])

    @property
    def flux(self) -> Path:
        return Path(self.reglages["chemins"]["flux"])

    def tableau(self, board: str = "default") -> Tableau:
        if board not in self._tableaux:
            self._tableaux[board] = Tableau(self.hermes, board)
        return self._tableaux[board]

    def avec(self, dessus: dict[str, Any]) -> dict[str, Any]:
        """Les réglages de la scène, avec `dessus` par-dessus."""
        return config.fusionner(self.reglages, dessus)


@pytest.fixture
def scene(tmp_path: Path) -> Scene:
    return Scene(tmp_path)


def niveaux_de(routines, etat: Path, carte: str) -> list[str]:
    """Les niveaux des alertes de la boîte qui portent cette carte, dans l'ordre de la boîte."""
    return [a["niveau"] for a in routines.boite(etat) if a.get("carte") == carte]


def lignes_du_flux(dossier: Path) -> list[dict[str, Any]]:
    """Toutes les lignes de tous les fichiers du flux."""
    lignes: list[dict[str, Any]] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        for brute in fichier.read_text(encoding="utf-8").splitlines():
            if brute.strip():
                lignes.append(json.loads(brute))
    return lignes


def alertes_du_flux(dossier: Path) -> list[dict[str, Any]]:
    return [x for x in lignes_du_flux(dossier) if x.get("type") == "alerte"]


def octets_sous(dossier: Path) -> bytes:
    """Les octets de tous les fichiers sous `dossier` (vide s'il n'existe pas)."""
    if not dossier.exists():
        return b""
    return b"".join(f.read_bytes() for f in sorted(dossier.rglob("*")) if f.is_file())


def decisions_de(rendu: dict[str, bytes]) -> list[dict[str, Any]]:
    """Les décisions d'un rendu, une par fichier."""
    return [yaml.safe_load(rendu[nom].decode("utf-8")) for nom in sorted(rendu)]


def ajout_nomme(decisions: list[dict[str, Any]], nom: str) -> dict[str, Any]:
    trouvees = [
        d for d in decisions if d.get("decision") == "ajouter" and d.get("nom") == nom
    ]
    assert len(trouvees) == 1, f"une seule décision « ajouter » nommée {nom} attendue"
    return trouvees[0]


def modif_de(decisions: list[dict[str, Any]], ident: str) -> dict[str, Any]:
    trouvees = [
        d for d in decisions if d.get("decision") == "modifier" and d.get("id") == ident
    ]
    assert len(trouvees) == 1, f"une seule décision « modifier » de {ident} attendue"
    return trouvees[0]


def blocs(sortie: str) -> list[str]:
    """Les blocs d'une sortie : ses paragraphes, séparés par une ligne vide."""
    morceaux, courant = [], []
    for ligne in sortie.splitlines():
        if ligne.strip():
            courant.append(ligne)
        elif courant:
            morceaux.append("\n".join(courant))
            courant = []
    if courant:
        morceaux.append("\n".join(courant))
    return morceaux


# ---------------------------------------------------------------- un foyer Hermes temporaire


class Foyer:
    """Un foyer Hermes temporaire (le profil default), ses scripts copiés sous
    `<foyer>/scripts/amadeus/`, et un `empire.yaml` au lieu par défaut du HOME temporaire."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        moments: tuple[str, ...] = ("matin", "soir"),
        heures: tuple[str, ...] = tuple(HEURES_PILOTE),
    ) -> None:
        self.maison = tmp_path.resolve() / "maison"
        self.foyer = self.maison / ".hermes"
        self.scripts = self.foyer / "scripts" / "amadeus"
        self.scripts.mkdir(parents=True)
        self.ailleurs = tmp_path / "ailleurs"
        self.ailleurs.mkdir()
        (tmp_path / "vault").mkdir()
        contenu = config.fusionner(
            CLES_A2,
            {
                "chemins": {
                    "empire": str(tmp_path / "vault"),
                    "personnel": str(tmp_path / "Prive"),
                    "flux": str(tmp_path / "flux"),
                    "hermes": str(self.foyer),
                },
                "boards": {"production": ["default"], "campagne": None},
                "briefings": {"moments": list(moments), "heures": list(heures)},
            },
        )
        self.fichier = self.maison / ".config" / "empire" / "empire.yaml"
        self.fichier.parent.mkdir(parents=True)
        self.fichier.write_text(
            yaml.safe_dump(contenu, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        self.flux = tmp_path / "flux"
        sources = sorted(SCRIPTS.glob("*.py"))
        assert sources, f"aucun script sous {SCRIPTS}"
        for source in sources:
            shutil.copy2(source, self.scripts / source.name)

    def reglages(self) -> dict[str, Any]:
        """Les réglages que voit le script : ce même fichier, chargé."""
        return config.charger(self.fichier)

    def lancer(self, script: str, delai: float = 120) -> subprocess.CompletedProcess:
        """Lance `<foyer>/scripts/<script>` par l'interpréteur des tests, dans un environnement
        réduit à PATH et au HOME temporaire, depuis un dossier sans empire.yaml."""
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.maison),
        }
        return subprocess.run(
            [sys.executable, "-B", str(self.foyer / "scripts" / script)],
            cwd=self.ailleurs,
            env=env,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
        )

    def etat(self, routines, monkeypatch) -> Path:
        """Le dossier d'état que le script a vu : même HOME, sans XDG_STATE_HOME."""
        monkeypatch.setenv("HOME", str(self.maison))
        monkeypatch.delenv("XDG_STATE_HOME", raising=False)
        return routines.dossier_etat(self.reglages(), self.foyer)
