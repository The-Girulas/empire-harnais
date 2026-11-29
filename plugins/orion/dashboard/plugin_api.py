"""Le dos d'orion, monté par Hermes sous /api/plugins/orion/ (A1-14).

Trois routes : l'instantané, une source, la demande. Rien d'autre.
"""

from __future__ import annotations

import asyncio
import os
import sys

from fastapi import APIRouter, HTTPException

try:
    import empire_harnais  # noqa: F401
except ImportError:
    sys.path.append(os.path.expanduser(os.environ.get("EMPIRE_HARNAIS_SRC", "")))

from empire_harnais.orion import api
from empire_harnais.config import ReglagesInvalides

router = APIRouter()


def _panne(exc: Exception) -> HTTPException:
    """503 : le détail nomme le type de l'erreur, jamais son texte (la demande n'y est pas)."""
    return HTTPException(503, type(exc).__name__)


@router.get("/instantane")
async def instantane():
    try:
        return await asyncio.to_thread(api.instantane)
    except Exception as exc:
        raise _panne(exc) from None


@router.get("/source/{nom}")
async def source(nom: str):
    try:
        rendu = await asyncio.to_thread(api.source, nom)
    except Exception as exc:
        raise _panne(exc) from None
    if rendu is None:
        raise HTTPException(404, "source inconnue")
    return rendu


@router.post("/demande")
async def demande(corps: dict):
    try:
        return await asyncio.to_thread(api.demande, corps)
    except ReglagesInvalides as exc:
        raise _panne(exc) from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception as exc:
        raise _panne(exc) from None
