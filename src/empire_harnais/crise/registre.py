"""Le registre des modes : déclaration, redescente, état (K-3, K-4, K-5, K-9)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from empire_harnais import config
from empire_harnais.crise import _journal, _temps, horloges, modes
from empire_harnais.crise.modes import ActeRefuse
from empire_harnais.flux.ecrire import IDENTIFIANT

SEUIL_CALCULATEUR = 2
SEUIL_DOCUMENTS = 2
DOCUMENTS_PAR_DEFAUT = (
    "main_courante",
    "tableau_situation",
    "journal_decisions",
    "suivi_actions",
)
ADJOINT_AU_DELA = 5
RELEVE_CHEF = "4h"
FATIGUE_MIN = "17h"
SAUT_MAX = 2
CRITERES_SORTIE = (
    "objectifs_ou_stable",
    "previens_moi_si_clos",
    "reste_confie",
    "communication_close",
    "preuves_conservees",
    "main_courante_close",
    "retex_date",
)


def dossier(reglages: dict[str, Any] | None) -> Path:
    return _journal.dossier(reglages)


def fichier(reglages: dict[str, Any] | None, exercice: bool = False) -> Path:
    nom = "registre-exercice.jsonl" if exercice else "registre-modes.jsonl"
    return dossier(reglages) / nom


def lire(
    reglages: dict[str, Any] | None, exercice: bool = False
) -> list[dict[str, Any]]:
    return _journal.lire(fichier(reglages, exercice))


def seuil(reglages: dict[str, Any] | None, nom: str, defaut: int) -> int:
    """Un seuil de `crise.seuils_outils`, un numéro de mode."""
    valeur = config.valeur(reglages or {}, f"crise.seuils_outils.{nom}", None)
    return defaut if valeur is None else int(valeur)


def _declarations(entrees: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e for e in entrees if e.get("acte") == "declaration"]


def etat(reglages: dict[str, Any] | None, exercice: bool = False) -> dict[str, Any]:
    """Le mode en cours, son rang, depuis quand, le chef, ce qui s'allume, les documents."""
    entrees = lire(reglages, exercice)
    liste = modes.modes(reglages)
    if entrees:
        dernier = entrees[-1]
        mode = dernier["mode"]
        depuis = dernier.get("ts")
    else:
        mode, depuis = liste[0], None
    n = modes.rang(mode, reglages)
    declarations = _declarations(entrees)
    chef = declarations[-1].get("chef_cellule") if declarations else None
    suppleant = declarations[-1].get("suppleant") if declarations else None
    documents: list[str] = []
    if n >= seuil(reglages, "documents", SEUIL_DOCUMENTS):
        brut = config.valeur(reglages or {}, "crise.documents", None)
        documents = list(DOCUMENTS_PAR_DEFAUT if brut is None else brut)
    return {
        "mode": mode,
        "rang": n,
        "depuis": depuis,
        "chef_cellule": chef,
        "suppleant": suppleant,
        "allume": modes.allume(mode, reglages),
        "documents": documents,
    }


def _identifiant(champ: str, valeur: Any) -> list[str]:
    if not isinstance(valeur, str) or not valeur:
        return [f"{champ} : vide"]
    if not IDENTIFIANT.fullmatch(valeur):
        return [f"{champ} : {valeur!r} n'est pas un identifiant court sans espace"]
    return []


def _textes_non_vides(champ: str, valeur: Any) -> list[str]:
    if not isinstance(valeur, (list, tuple)) or not valeur:
        return [f"{champ} : au moins un texte est exigé"]
    if any(not isinstance(t, str) or not t.strip() for t in valeur):
        return [f"{champ} : un texte est vide"]
    return []


def _rang_de_declencheur(d: str, jusqu_a: int, reglages, scenario) -> int | None:
    """Le plus haut rang, de 1 au mode déclaré, où `d` est fixé d'avance ; None s'il ne l'est pas."""
    liste = modes.modes(reglages)
    trouve = None
    for n in range(1, jusqu_a + 1):
        if d in modes.declencheurs(liste[n], reglages, scenario):
            trouve = n
    return trouve


def _raisons_suppleant(suppleant, chef_cellule, n, reglages) -> list[str]:
    """Le suppléant du décideur : de forme, distinct du chef et de celui qui sort la crise,
    exigé dès `crise.suppleant.des_rang` (V25-7)."""
    if suppleant is None:
        des_rang = config.valeur(reglages or {}, "crise.suppleant.des_rang", None)
        if des_rang is not None and n is not None and n >= int(des_rang):
            return [f"suppleant : exigé dès le mode de rang {int(des_rang)}"]
        return []
    raisons = _identifiant("suppleant", suppleant)
    if suppleant == chef_cellule:
        raisons.append("suppleant : égal au chef de cellule")
    accord_de = config.valeur(reglages or {}, "crise.sortie.accord_de", None)
    if accord_de is not None and suppleant == accord_de:
        raisons.append(
            f"suppleant : égal à {accord_de!r}, qui donne l'accord de sortie"
        )
    return raisons


def _raisons_declaration(mode, auteur, chef_cellule, objectifs, declencheurs, reglages,
                         scenario, departs, generaux_actifs, adjoint, courant,
                         suppleant=None) -> list[str]:  # fmt: skip
    raisons: list[str] = []
    liste = modes.modes(reglages)
    n = liste.index(mode) if mode in liste else None
    if n is None:
        raisons.append(f"mode inconnu : {mode!r} (modes : {', '.join(liste)})")
    elif n <= courant:
        raisons.append(
            f"mode {mode} (rang {n}) pas au-dessus du mode en cours (rang {courant}) : "
            "une baisse s'écrit par une redescente"
        )
    raisons += _identifiant("auteur", auteur) + _identifiant(
        "chef_cellule", chef_cellule
    )
    raisons += _textes_non_vides("objectifs", objectifs)
    if not declencheurs or not isinstance(declencheurs, (list, tuple)):
        raisons.append("declencheurs : au moins un déclencheur fixé d'avance est exigé")
    elif n is not None:
        rangs = [_rang_de_declencheur(d, n, reglages, scenario) for d in declencheurs]
        for d, r in zip(declencheurs, rangs):
            if r is None:
                raisons.append(
                    f"déclencheur {d!r} fixé d'avance pour aucun mode de rang 1 à {n}"
                )
        connus = [r for r in rangs if r is not None]
        if connus and max(connus) < n - 1:
            raisons.append(
                f"déclencheurs de rang {max(connus)} au plus pour un mode de rang {n} : "
                "dans le doute, un niveau au-dessus, pas deux"
            )
    raisons += _raisons_departs(n, departs, reglages, scenario)
    limite = int(
        config.valeur(reglages or {}, "crise.adjoint_au_dela", ADJOINT_AU_DELA)
    )
    if generaux_actifs is not None and generaux_actifs > limite and not adjoint:
        raisons.append(
            f"generaux_actifs : {generaux_actifs} au-delà de {limite}, un adjoint est exigé"
        )
    raisons += _raisons_suppleant(suppleant, chef_cellule, n, reglages)
    return raisons


def _raisons_departs(n, departs, reglages, scenario) -> list[str]:
    raisons: list[str] = []
    table = horloges.regimes(reglages)
    if (
        departs
        and n is not None
        and n < seuil(reglages, "calculateur_echeances", SEUIL_CALCULATEUR)
    ):
        raisons.append("departs : sous le seuil du calculateur d'échéances")
    for regime, depart in (departs or {}).items():
        if regime not in table:
            raisons.append(f"departs : régime {regime!r} absent de crise.horloges")
        if not isinstance(depart, datetime) or depart.tzinfo is None:
            raisons.append(f"departs : l'heure du régime {regime!r} n'a pas de fuseau")
    try:
        for regime in modes.horloges_du_scenario(reglages, scenario):
            if regime not in table:
                raisons.append(f"scénario : régime {regime!r} absent de crise.horloges")
    except ActeRefuse as e:
        raisons += e.raisons
    return raisons


def _echeances(n, ts, departs, scenario, reglages) -> list[dict[str, str]]:
    if n < seuil(reglages, "calculateur_echeances", SEUIL_CALCULATEUR):
        return []
    departs = dict(departs or {})
    regimes = list(departs) + [
        r for r in modes.horloges_du_scenario(reglages, scenario) if r not in departs
    ]
    rendu: list[dict[str, str]] = []
    for regime in regimes:
        depart = departs.get(regime, ts)
        for jalon, echeance in horloges.echeances(regime, depart, reglages):
            rendu.append({
                "regime": regime,
                "jalon": jalon,
                "depart": _temps.iso(depart),
                "echeance": _temps.iso(echeance),
            })  # fmt: skip
    return rendu


def declarer(
    mode: str,
    *,
    auteur: str,
    chef_cellule: str,
    objectifs: list[str],
    declencheurs: list[str],
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    scenario: str | None = None,
    departs: dict[str, datetime] | None = None,
    generaux_actifs: int | None = None,
    adjoint: str | None = None,
    suppleant: str | None = None,
    exercice: bool = False,
) -> dict[str, Any]:
    """Déclare un mode : refuse avec toutes ses raisons sans rien écrire, sinon ajoute au
    registre et au flux, et rend l'entrée."""
    courant = etat(reglages, exercice)
    raisons: list[str] = []
    if suppleant is None:
        suppleant = config.valeur(reglages or {}, "crise.suppleant.designe", None)
    if scenario is not None:
        try:
            modes.horloges_du_scenario(reglages, scenario)
        except ActeRefuse as e:
            raisons += e.raisons
            scenario_ok = None
        else:
            scenario_ok = scenario
    else:
        scenario_ok = None
    raisons += _raisons_declaration(
        mode, auteur, chef_cellule, objectifs, declencheurs, reglages, scenario_ok,
        departs, generaux_actifs, adjoint, courant["rang"], suppleant,
    )  # fmt: skip
    if raisons:
        raise ActeRefuse(raisons)
    ts = _temps.maintenant(horloge)
    n = modes.rang(mode, reglages)
    echeances = _echeances(n, ts, departs, scenario, reglages)
    entree = {
        "acte": "declaration",
        "ts": _temps.iso(ts),
        "mode": mode,
        "rang": n,
        "depuis": courant["mode"],
        "auteur": auteur,
        "chef_cellule": chef_cellule,
        "suppleant": suppleant,
        "objectifs": list(objectifs),
        "declencheurs": list(declencheurs),
        "scenario": scenario,
        "allume": modes.allume(mode, reglages),
        "echeances": echeances,
        "exercice": exercice,
    }
    src = _journal.source(exercice)
    evenements = [
        {"ts": entree["ts"], "type": "crise.declaration", "statut": mode,
         "profil": auteur, "source": src},
    ]  # fmt: skip
    for regime in dict.fromkeys(e["regime"] for e in echeances):
        evenements.append({
            "ts": entree["ts"], "type": "crise.calculateur", "statut": regime,
            "profil": auteur, "source": src,
        })  # fmt: skip
    _journal.ecrire_acte(fichier(reglages, exercice), entree, evenements, reglages)
    return entree


def _scenarios_depuis_le_dernier_zero(entrees: list[dict[str, Any]]) -> list[str]:
    """Les scénarios nommés par une déclaration depuis le dernier retour au rang 0."""
    dernier_zero = -1
    for i, e in enumerate(entrees):
        if e.get("rang") == 0:
            dernier_zero = i
    vus: list[str] = []
    for e in _declarations(entrees[dernier_zero + 1 :]):
        s = e.get("scenario")
        if s is not None and s not in vus:
            vus.append(s)
    return vus


def _raisons_sortie_v2_5(reglages, exercice, donnes, accord) -> list[str]:
    """La porte de la sortie, les critères du scénario, les « préviens-moi si » (V25-3, V25-6)."""
    from empire_harnais.crise import previens

    raisons: list[str] = []
    accord_de = config.valeur(reglages or {}, "crise.sortie.accord_de", None)
    if accord_de is not None and accord != accord_de:
        raisons.append(f"sortie : l'accord de {accord_de!r} est exigé")
    for scenario in _scenarios_depuis_le_dernier_zero(lire(reglages, exercice)):
        propres = config.valeur(
            reglages or {}, f"crise.scenarios.{scenario}.sortie.criteres", None
        )
        raisons += [
            f"sortie : critère {c} du scénario {scenario} non tenu"
            for c in propres or []
            if donnes.get(c) is not True
        ]
    raisons += [
        f"sortie : « préviens-moi si » {o['identifiant']} reste ouvert"
        for o in previens.ouverts(reglages, exercice)
    ]
    return raisons


def redescendre(
    vers: str,
    *,
    auteur: str,
    raison: str,
    reglages: dict[str, Any],
    horloge: Callable[[], datetime],
    criteres_sortie: dict[str, bool] | None = None,
    accord: str | None = None,
    exercice: bool = False,
) -> dict[str, Any]:
    """Redescend d'un mode : par paliers, derrière ses critères quand c'est la sortie."""
    courant = etat(reglages, exercice)
    raisons: list[str] = []
    liste = modes.modes(reglages)
    n = liste.index(vers) if vers in liste else None
    if n is None:
        raisons.append(f"mode inconnu : {vers!r} (modes : {', '.join(liste)})")
    else:
        if n >= courant["rang"]:
            raisons.append(
                f"mode {vers} (rang {n}) pas sous le mode en cours (rang {courant['rang']}) : "
                "une hausse s'écrit par une déclaration"
            )
        saut = int(config.valeur(reglages or {}, "crise.redescente.saut_max", SAUT_MAX))
        if courant["rang"] - n > saut:
            raisons.append(
                f"descente de {courant['rang'] - n} rangs en un acte, au plus {saut} (par paliers)"
            )
    if not isinstance(raison, str) or not raison.strip():
        raisons.append("raison : vide")
    raisons += _identifiant("auteur", auteur)
    if n == 0:
        attendus = config.valeur(reglages or {}, "crise.sortie.criteres", None)
        attendus = list(CRITERES_SORTIE if attendus is None else attendus)
        donnes = criteres_sortie or {}
        raisons += [
            f"sortie : critère {c} non tenu"
            for c in attendus
            if donnes.get(c) is not True
        ]
        raisons += _raisons_sortie_v2_5(reglages, exercice, donnes, accord)
    if raisons:
        raise ActeRefuse(raisons)
    ts = _temps.maintenant(horloge)
    entree = {
        "acte": "redescente",
        "ts": _temps.iso(ts),
        "mode": vers,
        "rang": n,
        "depuis": courant["mode"],
        "auteur": auteur,
        "raison": raison,
        "accord": accord,
        "criteres_sortie": dict(criteres_sortie)
        if criteres_sortie is not None
        else None,
        "exercice": exercice,
    }
    evenements = [
        {"ts": entree["ts"], "type": "crise.redescente", "statut": vers,
         "profil": auteur, "source": _journal.source(exercice)},
    ]  # fmt: skip
    _journal.ecrire_acte(fichier(reglages, exercice), entree, evenements, reglages)
    return entree


def veille_du_chef(
    reglages: dict[str, Any] | None, maintenant: datetime, exercice: bool = False
) -> dict[str, bool]:
    """Relève due et fatigue du chef de cellule de la dernière déclaration ; faux hors crise."""
    faux = {"releve_due": False, "fatigue": False}
    if etat(reglages, exercice)["rang"] == 0:
        return faux
    declarations = _declarations(lire(reglages, exercice))
    depuis = _temps.lire_iso(declarations[-1].get("ts")) if declarations else None
    if depuis is None:
        return faux
    tenu = maintenant - depuis
    releve = _temps.duree(
        config.valeur(reglages or {}, "crise.releve_chef", RELEVE_CHEF)
    )
    fatigue = config.valeur(reglages or {}, "crise.fatigue", None) or {}
    seuil_fatigue = _temps.duree(fatigue.get("min", FATIGUE_MIN))
    return {"releve_due": tenu >= releve, "fatigue": tenu >= seuil_fatigue}
