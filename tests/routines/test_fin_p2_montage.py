"""P2, le montage commun des tests du briefing par l'effet (R83, R84).

Spécification : `[source privée]` de la campagne. Ce fichier ne porte aucun
test : il sert les fichiers `test_fin_p2_*.py`. Le module `empire_harnais.routines.effet` est
importé à l'appel, par le montage `effet` : tant qu'il manque, chaque test le dit, un par un.
Le fuseau est fixé à Europe/Paris pour la durée d'un test, puis rendu : les dates locales des
essais en dépendent. Tout chemin est sous `tmp_path`.
"""

from __future__ import annotations

import calendar
import datetime as dt
import importlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import pytest

from empire_harnais import config

from .conftest import Scene

# Le 1er novembre 2026 à 12 h UTC, 13 h à Paris.
T0 = calendar.timegm((2026, 11, 1, 12, 0, 0))
JOUR = 86400
HEURE = 3600
FUSEAU = "Europe/Paris"
DEBUT = "2026-11-01"
ECHEANCE = "2026-11-11"

ENTETE = (
    "| ID | Exigence | Preuve attendue | Jalon | Statut |\n"
    "| --- | --- | --- | --- | --- |\n"
)
VERT = "au vert (preuve : la preuve, vérifié par le Contrôleur, 01/11/2026)"
VERT_PARTIEL = "au vert pour J1 (preuve : la preuve ; reste : la part de J2)"
ECHEC = "en échec"


@pytest.fixture
def fuseau():
    """Europe/Paris pendant le test, puis le fuseau d'avant."""
    avant = os.environ.get("TZ")
    os.environ["TZ"] = FUSEAU
    time.tzset()
    yield
    if avant is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = avant
    time.tzset()


@pytest.fixture
def effet(fuseau):
    """Le module de l'effet, importé à l'appel."""
    return importlib.import_module("empire_harnais.routines.effet")


def ts_iso(secondes: float) -> str:
    return dt.datetime.fromtimestamp(secondes).astimezone().isoformat()


def ligne_flux(scene: Scene, secondes: float, **champs: Any) -> None:
    """Une ligne au flux de la scène, au fichier du jour local de `secondes`."""
    jour = dt.datetime.fromtimestamp(secondes).date().isoformat()
    scene.flux.mkdir(parents=True, exist_ok=True)
    ligne = {"ts": ts_iso(secondes), "source": "essai", **champs}
    with open(scene.flux / f"{jour}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def gestes(scene: Scene, secondes: float, closes: int, outils: int) -> None:
    for _ in range(closes):
        ligne_flux(scene, secondes, type="carte", statut="terminee")
    for _ in range(outils):
        ligne_flux(scene, secondes, type="outil", statut="ok", outil="terminal")


def statuts(verifies: int, total: int) -> list[str]:
    return [VERT] * verifies + [ECHEC] * (total - verifies)


def ecrire_registre(chemin: Path, liste: list[str]) -> Path:
    """Un registre de recette au format de la campagne, une rangée par statut."""
    rangees = [
        f"| E{i:02d} | exigence {i} | preuve {i} | J1 | {s} |"
        for i, s in enumerate(liste, start=1)
    ]
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        "# Registre de recette\n\n## Le socle\n\n" + ENTETE + "\n".join(rangees) + "\n",
        encoding="utf-8",
    )
    return chemin


def scene_effet(
    racine: Path,
    *,
    verifies: int | None = 0,
    total: int = 10,
    campagne: bool = False,
    dessus: dict[str, Any] | None = None,
) -> tuple[Scene, dict[str, Any], Path]:
    """Une scène, ses réglages et son registre (`verifies` nul : registre non réglé)."""
    racine.mkdir(parents=True, exist_ok=True)
    scene = Scene(racine)
    registre = racine / "vault" / "recette.md"
    effet: dict[str, Any] = {"recette": None}
    if verifies is not None:
        ecrire_registre(registre, statuts(verifies, total))
        effet["recette"] = str(registre)
    if campagne:
        effet["campagne"] = {"debut": DEBUT, "echeance": ECHEANCE}
    reglages = scene.avec({"effet": effet})
    if dessus:
        reglages = sur(reglages, dessus)
    return scene, reglages, registre


def sur(reglages: dict[str, Any], dessus: dict[str, Any]) -> dict[str, Any]:
    """Les réglages avec `dessus` par-dessus (fusion profonde, listes remplacées)."""
    return config.fusionner(reglages, dessus)


def briefer(
    routines,
    reglages: dict[str, Any],
    scene: Scene,
    maintenant: float,
    moment: str = "matin",
) -> str:
    return routines.briefing(reglages, scene.etat, moment, maintenant=maintenant)


def bloc(sortie: str, titre: str) -> list[str]:
    """Les lignes du paragraphe qui commence par la ligne `titre` (titre exclu)."""
    lignes = sortie.splitlines()
    assert titre in lignes, f"le bloc « {titre} » manque :\n{sortie}"
    rendu = []
    for ligne in lignes[lignes.index(titre) + 1 :]:
        if not ligne.strip():
            break
        rendu.append(ligne)
    return rendu


def ligne_de(lignes: list[str], prefixe: str) -> str:
    trouvees = [x for x in lignes if x.startswith(prefixe)]
    assert len(trouvees) == 1, f"une ligne « {prefixe} » attendue, vu : {lignes}"
    return trouvees[0]


def nombres(ligne: str) -> list[str]:
    return re.findall(r"[+-]?\d+(?:\.\d+)?", ligne)


def fiche_champs(chemin: Path) -> dict[str, str]:
    """Les champs `Nom : valeur` d'une fiche d'exception (première occurrence)."""
    champs: dict[str, str] = {}
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        forme = re.match(r"([A-ZÉ][^:]{1,40}?) : (.*)$", ligne)
        if forme and forme.group(1) not in champs:
            champs[forme.group(1)] = forme.group(2).strip()
    return champs
