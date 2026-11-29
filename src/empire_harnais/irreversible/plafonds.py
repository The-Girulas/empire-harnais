"""Les plafonds du jour d'une action sans porte (C1 : le Chasseur), comptés dans le flux.

Chaque acte permis par l'exception laisse au flux une ligne `source: irreversible`,
`statut: permis_exception`, avec le profil et l'outil. Le compte d'un plafond est le nombre de
ces lignes du jour (fichier `AAAA-MM-JJ.jsonl`, date locale) pour ce profil et les outils des
classes qui partagent ce plafond. Compter puis écrire se fait sous un verrou de fichier, hors
du vault : deux workers du même profil ne dépassent pas le plafond à eux deux.

Le compte porte sur les actes permis, pas sur leur issue : un essai à blanc (dry_run de la
capsule) compte aussi. C'est le sens prudent.
"""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

STATUT = "permis_exception"
SOURCE = "irreversible"


def chemin_verrou(reglages: dict[str, Any]) -> Path:
    brut = config.valeur(reglages, "irreversible.verrou_plafonds", None)
    if brut:
        return Path(os.path.expanduser(str(brut)))
    etat = os.environ.get("XDG_STATE_HOME") or "~/.local/state"
    return (
        Path(os.path.expanduser(etat))
        / "empire-harnais"
        / "irreversible"
        / "plafonds.lock"
    )


@contextmanager
def verrou(reglages: dict[str, Any]) -> Iterator[None]:
    chemin = chemin_verrou(reglages)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def compter(reglages: dict[str, Any], profil: str, outils: set[str]) -> int:
    """Les actes permis par l'exception aujourd'hui, pour ce profil et ces outils."""
    fichier = (
        rg.dossier_flux(reglages)
        / f"{datetime.now().astimezone().date().isoformat()}.jsonl"
    )
    if not fichier.is_file():
        return 0
    total = 0
    with open(fichier, encoding="utf-8") as f:
        for brute in f:
            try:
                ligne = json.loads(brute)
            except ValueError:
                continue
            if (
                isinstance(ligne, dict)
                and ligne.get("source") == SOURCE
                and ligne.get("statut") == STATUT
                and ligne.get("profil") == profil
                and ligne.get("outil") in outils
            ):
                total += 1
    return total


def depasse(
    reglages: dict[str, Any],
    profil: str,
    plafonds: dict[str, int | None],
    outils_de: Any,
) -> str | None:
    """Le premier plafond atteint (« nom n/plafond »), ou None. `outils_de(nom)` rend les outils
    qui comptent pour ce plafond. À appeler sous `verrou`."""
    for nom, plafond in sorted(plafonds.items()):
        if plafond is None:
            continue
        deja = compter(reglages, profil, outils_de(nom))
        if deja >= int(plafond):
            return f"{nom} {deja}/{plafond}"
    return None
