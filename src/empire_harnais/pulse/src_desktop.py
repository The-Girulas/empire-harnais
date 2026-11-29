"""Le Ticker du Desktop : l'ordonnanceur des routines dans les backends `hermes serve --isolated`.

Hermes v0.22.5 : un backend lancé par le Desktop (`is_desktop_owned_backend()`) démarre le fil
`desktop-cron-ticker` (hermes_cli/web_server_app.py:108-131), qui tique les routines de tous
les profils servis toutes les 60 s (hermes_cli/web_server.py:91, 117-133, 172). À chaque tic,
un profil dont une passerelle vivante tient déjà le cron est sauté (`_gateway_owns_cron`,
hermes_cli/web_server.py:81-88, 115). Les appels de modèle sont donc ceux des routines
(catégorie cron_hermes), seulement quand la passerelle ne tourne pas.

Les backends ouverts se lisent dans `<racine>/desktop-ssh/*/backend.lock.json` (passerelle.md,
§ 7), dont seules les clés `profile`, `pid` et `startedAt` sont lues : jamais les jetons.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from empire_harnais.pulse.code_passerelle import ligne, lire
from empire_harnais.pulse.reglages import abreger

MOTIF_LANCEMENT = "target=_start_desktop_cron_ticker"
MOTIF_DEFINITION = "def _start_desktop_cron_ticker("
MOTIF_GARDE = "def _gateway_owns_cron("


def vivant(pid: Any) -> bool:
    """Le processus existe-t-il ? (signal 0 : rien n'est envoyé)."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def backends(racine: Path) -> list[dict[str, Any]]:
    """Les backends du Desktop déclarés sur cette machine : profil, pid, démarrage, vivant."""
    sortie = []
    for fiche in sorted((racine / "desktop-ssh").glob("*/backend.lock.json")):
        try:
            donnees = json.loads(fiche.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(donnees, dict):
            continue
        pid = donnees.get("pid")
        sortie.append(
            {
                "profil": str(donnees.get("profile") or "default"),
                "pid": pid,
                "demarre_le": donnees.get("startedAt"),
                "vivant": vivant(pid),
            }
        )
    return sortie


def _lieu(code: Path, relatif: str, motif: str) -> str | None:
    texte = lire(code / relatif)
    i = texte.find(motif)
    return f"{relatif}:{ligne(texte, i)}" if i >= 0 else None


def recenser_desktop(racine: Path, code: Path) -> list[dict[str, Any]]:
    """Le Ticker du Desktop, s'il existe dans le code installé."""
    lancement = _lieu(code, "hermes_cli/web_server_app.py", MOTIF_LANCEMENT)
    if lancement is None:
        return []
    autres = [
        _lieu(code, "hermes_cli/web_server.py", MOTIF_GARDE),
        _lieu(code, "hermes_cli/web_server.py", MOTIF_DEFINITION),
    ]
    liste = backends(racine)
    ouverts = [b for b in liste if b["vivant"]]
    noms = ", ".join(sorted({b["profil"] for b in ouverts})) or "aucun"
    return [
        {
            "id": "passerelle:desktop_cron_ticker",
            "categorie": "passerelle",
            "profil": None,
            "nom": "Ticker du Desktop",
            "cadence": "toutes les 60 s, dans chaque backend `hermes serve --isolated` du Desktop",
            "lance": "les routines de tous les profils (voir cron_hermes), seulement pour un "
            "profil dont aucune passerelle vivante ne tient le cron ; backends ouverts : "
            + noms,
            "appel_modele": "non",
            "modele": None,
            "garde": "_gateway_owns_cron, à chaque tic",
            "etat": "actif" if ouverts else "inactif",
            "backends": [
                {k: b[k] for k in ("profil", "demarre_le", "vivant")} for b in liste
            ],
            "preuve": " ; ".join(
                [
                    lancement,
                    *[a for a in autres if a],
                    f"{abreger(racine)}/desktop-ssh/*/backend.lock.json",
                ]
            ),
            "au_releve": False,
        }
    ]
