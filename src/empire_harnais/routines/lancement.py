"""L'entrée commune des scripts de `profils/default/scripts/amadeus/`.

Hermes lance chaque script sans agent, par son propre interpréteur, dans un environnement
nettoyé de ses secrets (cron.md:932 ; cron/scheduler_script.py:475-489). Le script tire son
foyer de son propre chemin, `<foyer>/scripts/amadeus/<fichier>`, ses réglages de
`config.charger()` (empire.yaml aux lieux par défaut), et son dossier d'état de ce foyer. La
sortie standard est ce que Hermes livre : la Vigie et le briefing y écrivent leur texte, le
suivi et un relais qui réussit n'y écrivent rien. Une panne sort en échec, son motif masqué
sur la sortie d'erreur : Hermes livre l'alerte d'échec à `failure_deliver`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from empire_harnais import config
from empire_harnais.pulse.masque import masquer_texte

from . import reglages as R
from .briefings import briefing
from .etat import dossier_etat
from .relais import DELAI_RELAIS_S, relayer
from .suivi import suivre
from .veille import vigie

ROUTINES = ("suivi", "vigie", "briefing", "relais")


def foyer_du_script(fichier: str | Path) -> Path:
    """`<foyer>/scripts/amadeus/<fichier>` donne `<foyer>`."""
    return Path(fichier).resolve().parents[2]


def _ecrire(texte: str) -> None:
    if texte:
        sys.stdout.write(texte)
        sys.stdout.flush()


def _jouer(routine: str, fichier: str | Path, argument: str | None) -> int:
    foyer = foyer_du_script(fichier)
    reglages = config.charger()
    etat = dossier_etat(reglages, foyer)
    if routine == "suivi":
        # Fin, paquet L3 : la routine de production fait agir l'enlisement (R34, R80).
        suivre(reglages, etat, actes=True)
        return 0
    if routine == "vigie":
        _ecrire(vigie(reglages, etat))
        return 0
    if routine == "briefing":
        _ecrire(briefing(reglages, etat, str(argument)))
        return 0
    origine = foyer / "scripts" / str(argument)
    return relayer(reglages, etat, origine, delai=DELAI_RELAIS_S)


def principal(fichier: str | Path, routine: str, argument: str | None = None) -> int:
    """Joue la routine du script `fichier` ; rend son code de sortie."""
    if routine not in ROUTINES:
        raise ValueError(f"routine {routine!r} inconnue, attendu {', '.join(ROUTINES)}")
    try:
        return _jouer(routine, fichier, argument)
    except Exception as e:  # noqa: BLE001 (tout échec doit sortir en échec, masqué)
        motif = masquer_texte(f"{type(e).__name__} : {e}", R.motifs_secrets({}))
        print(f"amadeus-{routine} : {motif}", file=sys.stderr)
        return 1
