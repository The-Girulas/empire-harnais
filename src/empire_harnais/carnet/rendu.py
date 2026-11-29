"""La fiche de reprise : la tête d'abord, puis les journaux et les faits.

La tête porte tout ce qu'un exécutant neuf lit avant d'agir (R05) : la carte, l'objectif, les
critères, le statut, la prise de poste. Elle tient dans `carnet.tete_max` caractères, pour que
le juge du goal mode, qui lit le début d'une carte, la voie entière. Un fait vérifié s'écrit tel
quel ; un fait rapporté porte la marque d'hypothèse, puis son énoncé, puis son origine (R33).
"""

from __future__ import annotations

from typing import Any

from . import reglages as R


def _puces(valeurs: list[Any]) -> list[str]:
    return [f"- {v}" for v in valeurs]


def tete(carnet: dict[str, Any], *, reglages: dict[str, Any] | None = None) -> str:
    """La tête de la fiche : de quoi reprendre la carte sans poser de question."""
    statut = carnet["statut"]
    prise = carnet["prise_de_poste"]
    lignes = [f"# Carnet de marche : {carnet['carte']}", ""]
    lignes += ["## Objectif", str(carnet["objectif"]), ""]
    lignes += ["## Critères de fin", *_puces(carnet["criteres"]), ""]
    lignes += ["## Statut"]
    lignes += [f"- état : {statut['etat']}", f"- étape : {statut['etape']} sur 12"]
    lignes += [f"- résumé : {statut['resume']}"]
    lignes += [f"- prochaine action : {statut['prochaine_action']}"]
    if statut.get("attend"):
        lignes += [f"- on attend : {statut['attend']}"]
    lignes += [f"- mis à jour : {statut['maj']}", ""]
    lignes += ["## Prise de poste", "À lire :", *_puces(prise["lire"])]
    lignes += ["À vérifier :", *_puces(prise["verifier"])]
    lignes += [f"Revenir à un état connu : {prise['etat_connu']}"]
    return "\n".join(lignes)


def _preuve(preuve: dict[str, Any]) -> str:
    nature = preuve.get("nature")
    if nature == "fichier":
        return f"fichier {preuve.get('chemin')}"
    if nature == "commande":
        return f"commande {preuve.get('commande')}"
    return f"url {preuve.get('url')}"


def _ligne_fait(fait: dict[str, Any], marque: str) -> str:
    if fait["marque"] == "rapporte":
        return (
            f"- [{fait['id']}] {marque} {fait['enonce']} (origine : {fait['origine']})"
        )
    return f"- [{fait['id']}] {fait['enonce']} (preuve : {_preuve(fait['preuve'])})"


def _journal(
    titre: str, entrees: list[dict[str, Any]], champs: tuple[str, ...]
) -> list[str]:
    lignes = [f"## {titre}"]
    for e in entrees:
        lignes.append(f"- {e['ts']} " + " | ".join(str(e[c]) for c in champs))
    return lignes + [""]


def rendre(carnet: dict[str, Any], *, reglages: dict[str, Any] | None = None) -> str:
    """La fiche de reprise entière : `tete`, puis les journaux et les faits."""
    marque = str(R.lire(reglages, "carnet.marque_hypothese"))
    corps: list[str] = []
    corps += _journal("Progression", carnet["progression"], ("texte",))
    corps += _journal("Surprises", carnet["surprises"], ("texte",))
    corps += _journal("Décisions", carnet["decisions"], ("decision", "raison"))
    resultats = [{**e, "preuve": _preuve(e["preuve"])} for e in carnet["resultats"]]
    corps += _journal("Résultats", resultats, ("texte", "preuve"))
    corps += ["## Faits"] + [_ligne_fait(f, marque) for f in carnet["faits"]]
    return tete(carnet, reglages=reglages) + "\n\n" + "\n".join(corps) + "\n"
