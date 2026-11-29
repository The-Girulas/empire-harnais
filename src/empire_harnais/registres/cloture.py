"""Les règles de clôture d'une fiche de problème (EX-085, R65 ; architecture XVI).

Une fiche ne se ferme qu'avec la cause traitée, les cas semblables cherchés, l'efficacité
constatée après la correction, et la fermeture par un fermeur déclaré.
"""

from __future__ import annotations

from typing import Any

from .champs import (
    CLES_CAS,
    CLES_CAUSE,
    CLES_EFFICACITE,
    CLES_TROUVE,
    NIVEAU_REGLE,
    avant,
    cles_inconnues,
    liste_de_tables,
    quand,
    requis,
    vide,
)


def _cloture_causes(fiche: dict) -> list[str]:
    causes, manques = liste_de_tables(fiche, "causes")
    if not causes and not manques:
        return ["causes : aucune cause : au moins une, sur preuve"]
    for i, c in enumerate(causes):
        chemin = f"causes.{i}."
        manques += cles_inconnues(c, CLES_CAUSE, chemin)
        manques += requis(c, "id", chemin, "absent (C1, C2…)")
        manques += requis(c, "enonce", chemin, "absent (la cause en une phrase)")
        manques += requis(c, "preuve", chemin, "absente (une cause se prouve)")
    traitees = {
        str(t)
        for k in fiche.get("corrections") or []
        if isinstance(k, dict) and isinstance(k.get("traite"), list)
        for t in k["traite"]
    }
    for i, c in enumerate(causes):
        if not vide(c.get("id")) and str(c["id"]) not in traitees:
            manques.append(
                f"causes.{i} ({c['id']}) : cause non traitée par une correction"
            )
    return manques


def _cloture_corrections(fiche: dict, p: dict) -> list[str]:
    corrections, manques = liste_de_tables(fiche, "corrections")
    if not corrections and not manques:
        return ["corrections : aucune correction : la cause n'est pas traitée"]
    for i, k in enumerate(corrections):
        chemin = f"corrections.{i}."
        manques += requis(k, "preuve", chemin, "absente (commit, essai, relevé)")
        if quand(k.get("date")) is None:
            manques.append(f"{chemin}date : date attendue (AAAA-MM-JJ)")
        if k.get("niveau") == NIVEAU_REGLE and vide(k.get("objet")):
            manques.append(
                f"{chemin}objet : absent : nommer la règle corrigée "
                "(skill, playbook, outil, porte, SOUL, fiche d'arme…)"
            )
    if p["boucle_double"] and not any(
        k.get("niveau") == NIVEAU_REGLE for k in corrections
    ):
        manques.append(
            f"corrections : aucune au niveau « {NIVEAU_REGLE} » : la double boucle corrige "
            "la règle qui a produit l'écart (EX-085)"
        )
    return manques


def _cloture_cas_semblables(fiche: dict) -> list[str]:
    cas = fiche.get("cas_semblables")
    if not isinstance(cas, dict):
        return [
            "cas_semblables : absents : chercher où la même cause a pu produire l'écart"
        ]
    manques = cles_inconnues(cas, CLES_CAS, "cas_semblables.")
    manques += requis(
        cas, "ou", "cas_semblables.", "vide : dire où et comment on a cherché"
    )
    trouves = cas.get("trouves")
    if not isinstance(trouves, list) or not all(isinstance(t, dict) for t in trouves):
        return manques + [
            "cas_semblables.trouves : la liste des cas trouvés, [] si aucun"
        ]
    for i, t in enumerate(trouves):
        chemin = f"cas_semblables.trouves.{i}."
        manques += cles_inconnues(t, CLES_TROUVE, chemin)
        manques += requis(t, "cas", chemin, "absent")
        manques += requis(
            t, "sort", chemin, "absent (corrigé par…, fiche ouverte…, sans objet)"
        )
    return manques


def _derniere_correction(fiche: dict) -> Any:
    """La date brute de la dernière correction datée, ou None."""
    datees = [
        k.get("date")
        for k in fiche.get("corrections") or []
        if isinstance(k, dict) and quand(k.get("date"))
    ]
    return max(datees, key=quand) if datees else None


def _cloture_efficacite(fiche: dict, p: dict) -> list[str]:
    eff = fiche.get("efficacite")
    if not isinstance(eff, dict):
        return [
            "efficacite : absente : on ne ferme qu'après avoir vu l'écart ne plus revenir"
        ]
    manques = cles_inconnues(eff, CLES_EFFICACITE, "efficacite.")
    if eff.get("constatee") is not True:
        manques.append("efficacite.constatee : pas constatée (true attendu)")
    manques += requis(eff, "observation", "efficacite.", "absente (ce qu'on a vu)")
    manques += requis(eff, "preuve", "efficacite.", "absente (journal, relevé, essai)")
    constatee_le = eff.get("constatee_le")
    derniere = _derniere_correction(fiche)
    if quand(constatee_le) is None:
        manques.append("efficacite.constatee_le : date attendue (AAAA-MM-JJ)")
    elif derniere and avant(constatee_le, derniere, p["delai_efficacite_h"]):
        delai = p["delai_efficacite_h"]
        manques.append(
            f"efficacite.constatee_le : avant la dernière correction plus {delai} h : "
            "l'efficacité se constate après la correction"
        )
    return manques


def _cloture_fermeture(fiche: dict, p: dict) -> list[str]:
    manques = []
    close_le = fiche.get("close_le")
    efficacite = fiche.get("efficacite")
    constatee = efficacite.get("constatee_le") if isinstance(efficacite, dict) else None
    if quand(close_le) is None:
        manques.append("close_le : date attendue (AAAA-MM-JJ)")
    elif quand(constatee) and avant(close_le, constatee):
        manques.append("close_le : avant l'efficacité constatée")
    if fiche.get("close_par") not in p["fermeurs"]:
        permis = ", ".join(p["fermeurs"])
        manques.append(
            f"close_par : ferme une fiche : {permis} (reçu : {fiche.get('close_par')!r})"
        )
    return manques


def cloture(fiche: dict, p: dict) -> list[str]:
    return (
        _cloture_causes(fiche)
        + _cloture_corrections(fiche, p)
        + _cloture_cas_semblables(fiche)
        + _cloture_efficacite(fiche, p)
        + _cloture_fermeture(fiche, p)
    )
