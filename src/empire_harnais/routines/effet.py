"""L'effet du briefing et la prévision de dépassement (R83, R84 ; EX-244 à EX-246).

Le briefing d'Amadeus commence par l'effet : les parcours vérifiés du registre de recette, les
verdicts et les défauts du flux, le burn-up des vérifiés, le coût par élément vérifié, puis la
prévision de dépassement. La prévision compare, sur les rythmes moyens depuis le début de la
campagne (`effet.campagne`), la fin projetée des vérifiés à la limite de délai et la dépense
projetée au plafond de budget. Un dépassement prévu, avant qu'il n'arrive, pose une fiche
d'exception datée et une alerte N2 dans la boîte de la Vigie, une seule fois tant que la
prévision reste au delà.

Le module n'écrit qu'au flux (`noter`), au dossier d'état et sous `effet.fiches` ; jamais sous
`chemins.hermes`. Il ne lance aucun sous-processus et ne touche pas au réseau. Chaque clé de
réglage se lit par son nom pointé entier, en littéral ; une valeur hors de sa forme lève
`config.ReglagesInvalides`, dont le motif nomme la clé. Les dates locales suivent le fuseau du
processus.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import time
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.evaluateur.budget import depense
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import ecrire, maintenant_iso

from . import etat as E
from . import reglages as R

CLE_RECETTE = "effet.recette"
CLE_STATUTS = "effet.statuts_verifies"
CLE_BURNUP = "effet.burnup_points"
CLE_ACTIVITE_MIN = "effet.brassage.activite_min"
CLE_EFFET_MAX = "effet.brassage.effet_max"
CLE_CAMPAGNE = "effet.campagne"
CLE_FICHES = "effet.fiches"
CLE_PLAFOND = "budget.campagne"

SOURCE_RECETTE = "recette"
SOURCE_EFFET = "amadeus_effet"
# Les sortes que `noter` écrit au flux, et le statut admis de chacune.
SORTES: dict[str, tuple[str, ...]] = {
    "verdict": ("accepte", "refuse"),
    "defaut": ("trouve",),
}
NOMS = {"delai": "délai", "budget": "budget"}
DIMENSIONS = ("delai", "budget")

JOUR = 86400.0
PREVU = "dépassement prévu"
CONSTATE = "dépassement constaté"
DANS = "dans la tolérance"
# La mémoire de l'effet dans `memoire.json` : le dernier briefing, les vérifiés au dernier relevé
# de chaque jour, et, par dimension, la fiche déjà posée tant que la prévision reste au delà.
MEMOIRE = "effet"
JOURS_GARDES = 366

CELLULES = re.compile(r"(?<!\\)\|")
SEPARATEUR = re.compile(r"[-: ]*")


# ---------------------------------------------------------------- les réglages


def _entier(cle: str, valeur: Any, minimum: int) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < minimum:
        R.refuser(cle, valeur, f"un entier, au moins {minimum}")
    return valeur


def _date(cle: str, valeur: Any) -> dt.date:
    if isinstance(valeur, dt.datetime):
        return valeur.date()
    if isinstance(valeur, dt.date):
        return valeur
    try:
        return dt.date.fromisoformat(valeur)
    except (TypeError, ValueError):
        R.refuser(cle, valeur, "une date AAAA-MM-JJ")


def _campagne(brut: Any) -> tuple[dt.date, dt.date] | None:
    if brut is None:
        return None
    if not isinstance(brut, dict):
        R.refuser(CLE_CAMPAGNE, brut, "une table {debut, echeance}, ou nul")
    debut = _date(CLE_CAMPAGNE, brut.get("debut"))
    fin = _date(CLE_CAMPAGNE, brut.get("echeance"))
    if fin <= debut:
        R.refuser(CLE_CAMPAGNE, brut, "une échéance après le début")
    return debut, fin


def _chemin_texte(cle: str, valeur: Any, attendu: str) -> Path:
    if not isinstance(valeur, str) or not valeur.strip():
        R.refuser(cle, valeur, attendu)
    return Path(valeur).expanduser()


def lire_reglages(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les clés de l'effet, lues et vérifiées ; refusées, la clé nommée, sans rien écrire."""

    def lu(cle: str, defaut: Any) -> Any:
        return config.valeur(reglages, cle, defaut)

    recette = lu("effet.recette", None)
    if recette is not None:
        recette = _chemin_texte("effet.recette", recette, "un chemin, ou nul")
        if not recette.is_absolute():
            recette = rg.dossier_empire(reglages) / recette
    statuts = lu("effet.statuts_verifies", ["au vert"])
    if (
        not isinstance(statuts, list)
        or not statuts
        or any(not isinstance(s, str) or not s.strip() for s in statuts)
    ):
        R.refuser(
            "effet.statuts_verifies", statuts, "une liste non vide de chaînes non vides"
        )
    fiches = lu("effet.fiches", None)
    if fiches is not None:
        fiches = _chemin_texte("effet.fiches", fiches, "un dossier, ou nul")
        if fiches.resolve().is_relative_to(rg.dossier_hermes(reglages).resolve()):
            R.refuser("effet.fiches", str(fiches), "un dossier hors de chemins.hermes")
    plafond = lu("budget.campagne", None)
    if plafond is not None and (
        isinstance(plafond, bool)
        or not isinstance(plafond, (int, float))
        or plafond < 0
    ):
        R.refuser("budget.campagne", plafond, "un nombre, au moins 0, ou nul")
    campagne = _campagne(lu("effet.campagne", None))
    return {
        "recette": recette,
        "statuts": statuts,
        "points": _entier("effet.burnup_points", lu("effet.burnup_points", 7), 1),
        "activite_min": _entier(
            "effet.brassage.activite_min", lu("effet.brassage.activite_min", 20), 1
        ),
        "effet_max": _entier(
            "effet.brassage.effet_max", lu("effet.brassage.effet_max", 0), 0
        ),
        "campagne": campagne,
        "ecart": R.ecart_delai(reglages) if campagne else 0.0,
        "fiches": fiches,
        "plafond": None if not plafond else float(plafond),
    }


# ---------------------------------------------------------------- le registre de recette


def _cellules(ligne: str) -> list[str]:
    return [c.strip() for c in CELLULES.split(ligne.strip().strip("|"))]


def compter_recette(chemin: str | Path, prefixes: list[str]) -> tuple[int, int]:
    """(vérifiés, total) des tableaux du registre dont l'en-tête va de `ID` à `Statut`.

    Un identifiant vu deux fois compte une fois, par sa première rangée. Un élément est vérifié
    si son statut, sans espaces autour et en minuscules, commence par un des préfixes.
    """
    debuts = [p.lower() for p in prefixes]
    statuts: dict[str, str] = {}
    entete: list[str] | None = None
    retenu = False
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        if not ligne.strip().startswith("|"):
            entete, retenu = None, False
            continue
        cellules = _cellules(ligne)
        if entete is None:
            entete = cellules
            retenu = (
                len(cellules) >= 2
                and cellules[0].lower() == "id"
                and cellules[-1].lower() == "statut"
            )
            continue
        if not retenu or all(SEPARATEUR.fullmatch(c) for c in cellules):
            continue
        if len(cellules) >= 2 and cellules[0] and cellules[0] not in statuts:
            statuts[cellules[0]] = cellules[-1].lower()
    verifies = sum(1 for s in statuts.values() if any(s.startswith(d) for d in debuts))
    return verifies, len(statuts)


def _comptes(regl: dict[str, Any]) -> tuple[int, int] | None:
    chemin = regl["recette"]
    if chemin is None or not chemin.is_file():
        return None
    return compter_recette(chemin, regl["statuts"])


# ---------------------------------------------------------------- le temps et le flux


def _jour(secondes: float) -> dt.date:
    return dt.datetime.fromtimestamp(secondes).date()


def _minuit(jour: dt.date) -> float:
    return dt.datetime.combine(jour, dt.time()).timestamp()


def _instant(maintenant: float | None) -> float:
    return time.time() if maintenant is None else float(maintenant)


def _fichiers(
    reglages: dict[str, Any], depuis: dt.date | None, jusqu: dt.date | None
) -> list[Path]:
    """Les fichiers du flux datés de `depuis` à `jusqu` inclus (nuls : sans borne)."""
    dossier = rg.dossier_flux(reglages)
    if not dossier.is_dir():
        return []
    rendus = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        try:
            jour = dt.date.fromisoformat(fichier.stem)
        except ValueError:
            continue
        if (depuis is None or jour >= depuis) and (jusqu is None or jour <= jusqu):
            rendus.append(fichier)
    return rendus


def _lignes(
    reglages: dict[str, Any], apres: float | None, maintenant: float
) -> list[dict[str, Any]]:
    """Les lignes du flux de `ts` après `apres` (nul : depuis toujours) et au plus `maintenant`.

    Le fichier d'un jour est daté du jour local de son `ts` : un jour de marge de chaque côté
    suffit à ne rien manquer au changement d'heure.
    """
    marge = dt.timedelta(days=1)
    depuis = None if apres is None else _jour(apres) - marge
    lignes = []
    for fichier in _fichiers(reglages, depuis, _jour(maintenant) + marge):
        for brute in fichier.read_text(encoding="utf-8").splitlines():
            try:
                ligne = json.loads(brute)
                quand = dt.datetime.fromisoformat(ligne["ts"]).timestamp()
            except (ValueError, KeyError, TypeError):
                continue
            if (apres is None or quand > apres) and quand <= maintenant:
                lignes.append(ligne)
    return lignes


def _compte(lignes: list[dict[str, Any]], sorte: str, statut: str) -> int:
    return sum(
        1 for x in lignes if x.get("type") == sorte and x.get("statut") == statut
    )


def _depense(
    reglages: dict[str, Any], regl: dict[str, Any], maintenant: float
) -> tuple[float, int]:
    """(dépense en USD, appels sans coût) du début de la campagne à la date de `maintenant`."""
    if regl["campagne"] is None:
        fichiers = _fichiers(reglages, None, None)
    else:
        fichiers = _fichiers(reglages, regl["campagne"][0], _jour(maintenant))
    rendu = depense(fichiers=fichiers)
    return rendu["depense_usd"], rendu["appels_sans_cout"]


def noter(
    reglages: dict[str, Any],
    sorte: str,
    statut: str,
    *,
    carte: str | None = None,
    maintenant: float | None = None,
) -> Path:
    """Écrit au flux un verdict (`accepte`, `refuse`) ou un défaut (`trouve`), source `recette`.

    Toute autre sorte ou tout autre statut lève `ValueError`, sans rien écrire. Rend le fichier
    du flux écrit.
    """
    if sorte not in SORTES or statut not in SORTES[sorte]:
        admis = ", ".join(f"{s} ({'/'.join(v)})" for s, v in SORTES.items())
        raise ValueError(f"noter : {sorte!r} {statut!r} refusé, attendu {admis}")
    ts = (
        maintenant_iso()
        if maintenant is None
        else dt.datetime.fromtimestamp(float(maintenant)).astimezone().isoformat()
    )
    evenement = {"type": sorte, "statut": statut, "source": SOURCE_RECETTE, "ts": ts}
    if carte is not None:
        evenement["carte"] = carte
    return ecrire(evenement, reglages)


# ---------------------------------------------------------------- la prévision


def _verdict(projete_au_dela: bool, deja: bool) -> str:
    return CONSTATE if deja else PREVU if projete_au_dela else DANS


def _prevision_delai(
    regl: dict[str, Any], comptes: tuple[int, int] | None, maintenant: float
) -> dict[str, Any] | None:
    """La prévision de délai, ou rien sans campagne, sans registre ou sans vérifié."""
    if regl["campagne"] is None or comptes is None or comptes[0] < 1:
        return None
    debut, echeance = regl["campagne"]
    zero = _minuit(debut)
    prevu = max((echeance - debut).days, 1)
    ecoule = (maintenant - zero) / JOUR
    if ecoule <= 0:
        return None
    verifies, total = comptes
    limite = zero + prevu * (1 + regl["ecart"]) * JOUR
    fin = zero + ecoule * total / verifies * JOUR
    return {
        "verdict": _verdict(fin > limite, maintenant >= limite),
        "fin": _jour(fin).isoformat(),
        "limite": _jour(limite).isoformat(),
        "texte": (
            f"fin projetée le {_jour(fin).isoformat()} pour une limite le "
            f"{_jour(limite).isoformat()} (échéance {echeance.isoformat()}, écart toléré "
            f"{regl['ecart']:g}), au rythme de {verifies} vérifiés sur {total} en "
            f"{ecoule:.1f} jours."
        ),
    }


def _prevision_budget(
    reglages: dict[str, Any], regl: dict[str, Any], maintenant: float
) -> dict[str, Any] | None:
    """La prévision de budget, ou rien sans campagne ou sans plafond."""
    if regl["campagne"] is None or regl["plafond"] is None:
        return None
    debut, echeance = regl["campagne"]
    zero = _minuit(debut)
    prevu = max((echeance - debut).days, 1)
    ecoule = (maintenant - zero) / JOUR
    if ecoule <= 0:
        return None
    plafond = regl["plafond"]
    somme, _ = _depense(reglages, regl, maintenant)
    projete = somme / ecoule * prevu
    atteint = None if somme <= 0 else _jour(zero + plafond / somme * ecoule * JOUR)
    return {
        "verdict": _verdict(projete > plafond, somme > plafond),
        "projete": projete,
        "plafond": plafond,
        "limite": None if atteint is None else atteint.isoformat(),
        "texte": (
            f"{projete:.2f} USD projetés à l'échéance du {echeance.isoformat()} pour un "
            f"plafond de {plafond:.2f} USD, au rythme de {somme:.2f} USD en {ecoule:.1f} jours."
        ),
    }


def _previsions(
    reglages: dict[str, Any],
    regl: dict[str, Any],
    comptes: tuple[int, int] | None,
    maintenant: float,
) -> dict[str, dict[str, Any]]:
    rendu = {
        "delai": _prevision_delai(regl, comptes, maintenant),
        "budget": _prevision_budget(reglages, regl, maintenant),
    }
    return {dimension: p for dimension, p in rendu.items() if p is not None}


# ---------------------------------------------------------------- la fiche d'exception


def _fiche(
    dimension: str, jour: dt.date, limite: dt.date, prevision: dict[str, Any]
) -> str:
    nom = NOMS[dimension]
    lignes = [
        f"# Fiche d'exception : {nom}",
        f"Date : {jour.isoformat()}",
        f"Décision attendue : tenir la campagne malgré le dépassement prévu du {nom}, ou "
        "trancher avant la limite.",
        f"Prévision : {prevision['texte']}",
        "Options :",
        "- Réduire le périmètre aux éléments qui comptent le plus.",
        "- Repousser l'échéance ou relever le plafond, par une décision écrite.",
        "- Renforcer l'exécution sur les éléments les plus proches du vert.",
        "Recommandation : réduire le périmètre, puis revoir le rythme au briefing suivant.",
        "Choix par défaut : réduire le périmètre si aucune réponse n'arrive avant l'heure "
        "limite (réversible).",
        f"Heure limite : {limite.isoformat()}",
        "Incertain : le rythme moyen depuis le début de la campagne peut ne pas durer.",
        "",
    ]
    return "\n".join(lignes)


def _poser(
    regl: dict[str, Any],
    etat: Path,
    memoire: dict[str, Any],
    previsions: dict[str, dict[str, Any]],
    maintenant: float,
) -> list[dict[str, str]]:
    """Pose la fiche et l'alerte de chaque dépassement prévu pas encore posé.

    À appeler sous le verrou de l'état. Une dimension revenue dans la tolérance se réarme ; une
    dimension sans prévision ne change pas.
    """
    armees = memoire.setdefault(MEMOIRE, {}).setdefault("armees", {})
    jour = _jour(maintenant)
    posees = []
    for dimension in DIMENSIONS:
        prevision = previsions.get(dimension)
        if prevision is None:
            continue
        if prevision["verdict"] != PREVU:
            armees[dimension] = False
            continue
        if armees.get(dimension):
            continue
        limite = max(
            dt.date.fromisoformat(prevision["limite"]), jour + dt.timedelta(days=1)
        )
        dossier = regl["fiches"] or (Path(etat) / "fiches")
        dossier.mkdir(parents=True, exist_ok=True)
        chemin = dossier / f"exception-{dimension}-{jour.isoformat()}.md"
        chemin.write_text(_fiche(dimension, jour, limite, prevision), encoding="utf-8")
        alerte = {
            "niveau": "N2",
            "texte": (
                f"Fiche d'exception ({NOMS[dimension]}) : dépassement prévu, limite le "
                f"{limite.isoformat()}. Fiche : {chemin.name}."
            ),
            "source": SOURCE_EFFET,
            "sorte": f"exception_{dimension}",
        }
        E.ajouter(etat, [E.alerte_valide(alerte)])
        armees[dimension] = True
        posees.append(
            {
                "dimension": dimension,
                "fiche": str(chemin),
                "date": jour.isoformat(),
                "limite": limite.isoformat(),
            }
        )
    return posees


def prevoir(
    reglages: dict[str, Any], etat: Path, maintenant: float | None = None
) -> list[dict[str, str]]:
    """Pose les fiches d'exception des dépassements prévus ; rend celles posées à cet appel.

    Chaque fiche est `{"dimension", "fiche", "date", "limite"}`. Dans la tolérance, sans
    vérifié, sans campagne ou sans plafond : rien n'est posé ni écrit.
    """
    regl = lire_reglages(reglages)
    if regl["campagne"] is None:
        return []
    instant = _instant(maintenant)
    previsions = _previsions(reglages, regl, _comptes(regl), instant)
    with E.tenu(etat):
        memoire = E.lire_memoire(etat)
        posees = _poser(regl, etat, memoire, previsions, instant)
        E.sauver_memoire(etat, memoire)
    return posees


# ---------------------------------------------------------------- le bloc du briefing


def _lignes_registre(
    regl: dict[str, Any],
    comptes: tuple[int, int] | None,
    connu: int | None,
    gestes: int,
) -> list[str]:
    """Le brassage éventuel, puis la ligne des parcours vérifiés ou l'avis de registre."""
    if regl["recette"] is None:
        return ["- Registre de recette non réglé (effet.recette)"]
    if comptes is None:
        return ["- Registre de recette introuvable (effet.recette)"]
    verifies, total = comptes
    if connu is None:
        return [f"- Parcours vérifiés : {verifies} sur {total} (premier relevé)"]
    gain = verifies - connu
    lignes = [
        f"- Parcours vérifiés : {verifies} sur {total} ({gain:+d} depuis le dernier briefing)"
    ]
    if gestes >= regl["activite_min"] and gain <= regl["effet_max"]:
        lignes.insert(
            0,
            f"- Brassage : activité forte ({gestes} gestes), effet plat ({gain:+d} "
            "vérifiés) depuis le dernier briefing",
        )
    return lignes


def _ligne_cout(somme: float, sans: int, verifies: int) -> str:
    if verifies < 1:
        return f"- Coût par élément vérifié : sans élément vérifié ({somme:.2f} USD dépensés)"
    ligne = (
        f"- Coût par élément vérifié : {somme / verifies:.2f} USD "
        f"({somme:.2f} USD pour {verifies} vérifiés)"
    )
    return ligne + (f" ; {sans} appels sans coût" if sans else "")


def _lignes_previsions(
    regl: dict[str, Any],
    comptes: tuple[int, int] | None,
    previsions: dict[str, dict[str, Any]],
) -> list[str]:
    if regl["campagne"] is None:
        return ["- Prévision : campagne non réglée (effet.campagne)"]
    lignes = []
    delai = previsions.get("delai")
    if delai is not None:
        lignes.append(
            f"- Prévision de délai : fin projetée le {delai['fin']}, limite le "
            f"{delai['limite']} : {delai['verdict']}"
        )
    elif comptes is not None:
        lignes.append("- Prévision de délai : sans élément vérifié, pas de rythme")
    budget = previsions.get("budget")
    if budget is not None:
        lignes.append(
            f"- Prévision de budget : {budget['projete']:.2f} USD projetés, plafond "
            f"{budget['plafond']:.2f} USD : {budget['verdict']}"
        )
    return lignes


def _burnup(jours: dict[str, int], points: int) -> str:
    gardes = sorted(jours)[-points:]
    return "- Burn-up des vérifiés : " + ", ".join(f"{j} {jours[j]}" for j in gardes)


def bloc_effet(
    reglages: dict[str, Any], etat: Path, memoire: dict[str, Any], maintenant: float
) -> tuple[list[str], list[str]]:
    """(lignes de l'effet, lignes de l'activité) du briefing de `maintenant`.

    À appeler sous le verrou de l'état : met à jour `memoire` (le relevé du briefing, les
    fiches posées), que l'appelant sauve. Pose la fiche et l'alerte d'un dépassement prévu.
    """
    regl = lire_reglages(reglages)
    effet = memoire.setdefault(MEMOIRE, {})
    dernier = effet.get("ts")
    if dernier is not None:
        debut = float(dernier)
    elif regl["campagne"] is not None:
        debut = _minuit(regl["campagne"][0])
    else:
        debut = None
    lignes = _lignes(reglages, debut, maintenant)
    closes = _compte(lignes, "carte", "terminee")
    outils = _compte(lignes, "outil", "ok")
    comptes = _comptes(regl)
    sortie = _lignes_registre(regl, comptes, effet.get("verifies"), closes + outils)
    sortie += [
        f"- Verdicts depuis le dernier briefing : {_compte(lignes, 'verdict', 'accepte')} "
        f"acceptés, {_compte(lignes, 'verdict', 'refuse')} refusés",
        "- Défauts trouvés à la recette depuis le dernier briefing : "
        f"{_compte(lignes, 'defaut', 'trouve')}",
    ]
    effet["ts"] = maintenant
    if comptes is not None:
        jours = effet.setdefault("jours", {})
        jours[_jour(maintenant).isoformat()] = comptes[0]
        effet["jours"] = dict(sorted(jours.items())[-JOURS_GARDES:])
        effet["verifies"] = comptes[0]
        somme, sans = _depense(reglages, regl, maintenant)
        sortie += [
            _burnup(effet["jours"], regl["points"]),
            _ligne_cout(somme, sans, comptes[0]),
        ]
    previsions = _previsions(reglages, regl, comptes, maintenant)
    sortie += _lignes_previsions(regl, comptes, previsions)
    _poser(regl, etat, memoire, previsions, maintenant)
    activite = [f"- Cartes closes : {closes}", f"- Appels d'outil : {outils}"]
    return sortie, activite
