"""La Vigie d'Amadeus (`amadeus-vigie`) : elle lit les alertes de la boîte après son curseur et
les range par niveau (A2-5).

- Un niveau de `alertes.discord` sort sur la sortie standard, que Hermes livre à la cible
  `deliver` de la routine (cron.md:926) ; sortie vide, rien n'est livré (cron.md:927).
- Un niveau de `alertes.briefing` attend le briefing (`briefings.briefing`).
- Un niveau de `alertes.registre` ne garde que sa ligne au flux.
Chaque alerte, de tout niveau, laisse une ligne au flux par `flux.ecrire`, sans texte : type
`alerte`, statut son niveau, sa carte et son board s'il y en a, sa source.

Un bloc de la sortie est un paragraphe, séparé des autres par une ligne vide. Un niveau à
`regroupe: true` sort en un seul bloc par passage, avec son compte ; à `false`, une alerte par
bloc. En crise, sous le canal silencieux (V25-8, `silence.actif`), chaque alerte qui sortirait
passe `silence.router` : `ordinaire` et `immediat` sortent ; `point_situation` et `coupe` ne
sortent pas, elles attendent le briefing, qui cède jusqu'à la fin de la crise. Leur ligne au
flux est écrite comme toute autre : la cellule la lit pour son point de situation. Avec
`alertes.seuil_incident`, des alertes N1 ou N2 en nombre au moins égal au seuil
depuis le dernier briefing donnent une alerte d'incident, N1, une seule fois jusqu'au briefing
suivant.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from empire_harnais.flux.ecrire import ecrire
from empire_harnais.pulse.masque import masquer_texte

from . import etat as E
from . import reglages as R
from . import silence as S

SOURCE_VIGIE = "amadeus_vigie"
TYPE_ALERTE = "alerte"
SORTE_INCIDENT = "incident"
RAFALE = ("N1", "N2")


def une_ligne(alerte: dict[str, Any], motifs: list[str]) -> str:
    """Le texte d'une alerte, masqué, sans ligne vide (un bloc reste un paragraphe)."""
    lignes = [x.strip() for x in str(alerte.get("texte", "")).splitlines()]
    return masquer_texte(" ".join(x for x in lignes if x), motifs)


def _incident(
    alertes: list[dict[str, Any]], memoire: dict[str, Any], seuil: int | None
) -> dict[str, Any] | None:
    if seuil is None:
        return None
    periode = int(memoire.get("briefings", 0))
    if memoire.get("incident") == periode:
        return None
    debut = int(memoire.get("dernier_briefing", 0))
    rafale = [
        a
        for a in alertes[debut:]
        if a.get("niveau") in RAFALE and a.get("sorte") != SORTE_INCIDENT
    ]
    if len(rafale) < seuil:
        return None
    memoire["incident"] = periode
    texte = (
        f"Incident d'alertes : {len(rafale)} alertes N1 ou N2 depuis le dernier briefing "
        f"(seuil {seuil})."
    )
    return {
        "niveau": "N1",
        "texte": texte,
        "source": SOURCE_VIGIE,
        "sorte": SORTE_INCIDENT,
    }


def _ligne_du_flux(alerte: dict[str, Any]) -> dict[str, Any]:
    ligne = {
        "type": TYPE_ALERTE,
        "statut": alerte["niveau"],
        "source": alerte["source"],
    }
    for champ in ("carte", "board"):
        if alerte.get(champ):
            ligne[champ] = alerte[champ]
    return ligne


def _blocs(
    reglages: dict[str, Any], sortantes: list[dict[str, Any]], motifs: list[str]
) -> list[str]:
    blocs = []
    for niveau in R.NIVEAUX:
        lot = [a for a in sortantes if a["niveau"] == niveau]
        if not lot:
            continue
        if R.regroupe(reglages, niveau):
            entete = f"[{niveau}] {len(lot)} alerte{'s' if len(lot) > 1 else ''}"
            blocs.append(
                "\n".join([entete] + [f"- {une_ligne(a, motifs)}" for a in lot])
            )
        else:
            blocs += [f"[{niveau}] {une_ligne(a, motifs)}" for a in lot]
    return blocs


def vigie(reglages: dict[str, Any], etat: Path) -> str:
    """Un passage de la Vigie ; rend le texte à écrire sur la sortie (vide : rien à livrer)."""
    routage = R.routage(reglages)
    seuil = R.seuil_incident(reglages)
    motifs = R.motifs_secrets(reglages)
    silencieux = S.actif(reglages)
    with E.tenu(etat):
        memoire = E.lire_memoire(etat)
        alertes = E.lire_boite(etat)
        debut = int(memoire.get("vigie", 0))
        incident = _incident(alertes, memoire, seuil)
        if incident is not None:
            incident = E.alerte_valide(incident)
            E.ajouter(etat, [incident])
            E.sauver_memoire(etat, memoire)  # l'incident n'est déposé qu'une fois
            alertes.append(incident)
        attente = list(memoire.get("attente", []))
        sortantes = []
        for position in range(debut, len(alertes)):
            alerte = alertes[position]
            ecrire(_ligne_du_flux(alerte), reglages)
            liste = routage[alerte["niveau"]]
            if (
                liste == R.CLE_DISCORD
                and silencieux
                and S.route(alerte, reglages)
                not in (
                    S.ORDINAIRE,
                    S.IMMEDIAT,
                )
            ):
                attente.append(position)  # retenue par le canal silencieux (V25-8)
            elif liste == R.CLE_DISCORD:
                sortantes.append(alerte)
            elif liste == R.CLE_BRIEFING:
                attente.append(position)
        memoire["vigie"] = len(alertes)
        memoire["attente"] = attente
        E.sauver_memoire(etat, memoire)
    blocs = _blocs(reglages, sortantes, motifs)
    return "\n\n".join(blocs) + "\n" if blocs else ""
