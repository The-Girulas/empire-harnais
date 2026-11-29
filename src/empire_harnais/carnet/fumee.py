"""Le test de fumée de la prise de poste (EX-235) : avant d'agir, la reprise vérifie que ce
qu'elle lit existe et que ce qu'elle lance tourne.

Chaque chemin de `prise_de_poste.lire` doit exister ; chaque commande de `prise_de_poste.verifier`
est découpée sans shell (`shlex`), son outil doit être trouvé, puis elle est lancée sous un délai.
Aucune ligne rendue ne porte la sortie d'une commande. Un carnet que `controler` refuse ne lance
rien.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.ecrire import ecrire as ecrire_flux

from . import reglages as R
from .forme import controler

Executer = Callable[[list[str], Path, int], int]
CODE_DELAI, CODE_OUTIL, CODE_FORME = 124, 127, 2


@dataclass(frozen=True)
class Fumee:
    ok: bool
    lignes: tuple[str, ...]


def _lancer(argv: list[str], cwd: Path, delai: int) -> int:
    """L'exécutant par défaut : sans shell, sortie jetée ; un délai dépassé ou un binaire
    introuvable est un échec."""
    try:
        fini = subprocess.run(
            argv, cwd=cwd, capture_output=True, timeout=delai, check=False
        )
    except subprocess.TimeoutExpired:
        return CODE_DELAI
    except OSError:
        return CODE_OUTIL
    return fini.returncode


def _present(outil: str, base: Path) -> bool:
    if shutil.which(outil):
        return True
    return "/" in outil and (base / outil).exists()


def _verifier(commande: str, base: Path, delai: int, executer: Executer) -> str:
    try:
        argv = shlex.split(commande)
    except ValueError:
        argv = []
    if not argv:
        return f"échec (code {CODE_FORME}) : {commande}"
    if not _present(argv[0], base):
        return f"outil absent : {argv[0]}"
    code = executer(argv, base, delai)
    return f"ok : {commande}" if code == 0 else f"échec (code {code}) : {commande}"


def _flux(reglages: dict[str, Any] | None, carnet: Any, ok: bool) -> None:
    if reglages is None or not R.lire(reglages, "carnet.flux"):
        return
    carte = carnet.get("carte") if isinstance(carnet, dict) else None
    if not isinstance(carte, str) or not IDENTIFIANT.fullmatch(carte):
        return
    ligne = {"type": "carnet_fumee", "source": "carnet", "carte": carte}
    try:
        ecrire_flux(ligne | {"statut": "ok" if ok else "echec"}, reglages)
    except Exception:  # frontière : le flux ne doit jamais défaire la fumée
        pass


def fumer(
    carnet: Any,
    *,
    base: str | Path,
    reglages: dict[str, Any] | None = None,
    executer: Executer | None = None,
) -> Fumee:
    """Les lignes de la fumée et son verdict ; `ok` vaut vrai si aucune ligne n'est un manque."""
    delai = R.entier(reglages, "carnet.fumee_delai_s")
    base = Path(base)
    raisons = controler(carnet, base=base, reglages=reglages)
    if raisons:
        lignes = [f"refusé : {r}" for r in raisons]
    else:
        a_lire, a_verifier = (
            carnet["prise_de_poste"]["lire"],
            carnet["prise_de_poste"]["verifier"],
        )
        lignes = [f"absent : {c}" for c in a_lire if not (base / c).exists()]
        lignes += [_verifier(c, base, delai, executer or _lancer) for c in a_verifier]
    ok = not any(not x.startswith("ok : ") for x in lignes)
    prise = carnet.get("prise_de_poste") if isinstance(carnet, dict) else None
    etat = prise.get("etat_connu") if isinstance(prise, dict) else None
    if not ok and isinstance(etat, str):
        lignes.append(f"état connu : {etat}")
    _flux(reglages, carnet, ok)
    return Fumee(ok, tuple(lignes))
