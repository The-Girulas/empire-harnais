"""Le canal silencieux et les briefings qui cèdent au point de situation (V25-8, EX-224,
EX-574, EX-221).

Hermes ne pose aucun drapeau de message silencieux sur Discord : le silence se bâtit par le
routage du harnais, qui retient ce qui n'est pas la crise, et par la pause native des
routines hors crise. Ce module rend la route et la liste des gestes ; il ne lance rien.
"""

from __future__ import annotations

from typing import Any

from empire_harnais.crise import _actes, registre
from empire_harnais.crise.modes import ActeRefuse

NIVEAUX = ("N1", "N2", "N3", "N4", "N5")
SEUIL_SILENCE = 3
SEUIL_CYCLE = 3
PASSE_PAR_DEFAUT = ("N1",)


def actif(reglages: dict[str, Any] | None, exercice: bool = False) -> bool:
    """Vrai quand le rang atteint `crise.seuils_outils.silence`."""
    courant = registre.etat(reglages, exercice)
    return courant["rang"] >= registre.seuil(reglages, "silence", SEUIL_SILENCE)


def briefing_cede(reglages: dict[str, Any] | None, exercice: bool = False) -> bool:
    """Vrai dès le rang du cycle en huit temps : la période remplace le jour."""
    courant = registre.etat(reglages, exercice)
    return courant["rang"] >= registre.seuil(reglages, "cycle_huit_temps", SEUIL_CYCLE)


def router(
    alerte: dict[str, Any], reglages: dict[str, Any] | None, exercice: bool = False
) -> str:
    """`ordinaire`, `immediat`, `point_situation` ou `coupe`."""
    niveau = alerte.get("niveau") if isinstance(alerte, dict) else None
    if niveau not in NIVEAUX:
        raise ActeRefuse([f"niveau : {niveau!r} hors de {', '.join(NIVEAUX)}"])
    if not actif(reglages, exercice):
        return "ordinaire"
    from empire_harnais.crise import previens

    ouverts = {o["identifiant"] for o in previens.ouverts(reglages, exercice)}
    passe = [
        str(n) for n in _actes.cle(reglages, "crise.silence.passe", PASSE_PAR_DEFAUT)
    ]
    if alerte.get("previens") in ouverts or niveau in passe:
        return "immediat"
    if alerte.get("crise"):
        return "point_situation"
    return "coupe"


def routines(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, str]]:
    """Le geste de chaque routine de `crise.silence.routines` : `pause` ou `resume`.

    Un exercice ne suspend aucune routine réelle : liste vide."""
    if exercice:
        return []
    geste = "pause" if actif(reglages) else "resume"
    return [
        {"profil": str(r["profil"]), "routine": str(r["routine"]), "geste": geste}
        for r in _actes.cle(reglages, "crise.silence.routines", [])
    ]
