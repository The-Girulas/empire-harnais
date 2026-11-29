"""Le registre de recette d'une campagne, en JSON (EX-233, P15, R79, R81).

Tout part en échec. L'exécutant ne fait que proposer, avec une preuve ; seul le Contrôleur
(`profils.controleur`) valide, ou rejette. La fin se calcule sur le registre : P6 (chaque élément
a une preuve), P7 (tout est tenu), P8 (P7 et l'acceptation du principal). Un budget épuisé n'est
pas une fin : il ne change ni `fini` ni `lacunes`. Aucune fonction ne change le registre reçu.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux.ecrire import IDENTIFIANT

from .ancre import CarnetRefuse, _remplacer
from .forme import _horodatage, _preuve

VERSION = 1
STATUTS = ("en_echec", "propose", "tenu")
CLES = ("version", "campagne", "elements", "acceptation")
CLES_ELEMENT = (
    "id", "exigence", "verification", "statut", "preuve", "propose_par", "verificateur",
)  # fmt: skip
CLE_CONTROLEUR = "profils.controleur"


def _identifiant(valeur: Any) -> bool:
    return isinstance(valeur, str) and IDENTIFIANT.fullmatch(valeur) is not None


def _texte(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _controleur(reglages: dict[str, Any] | None) -> str | None:
    lu = config.valeur(reglages or {}, CLE_CONTROLEUR, None)
    return lu if _identifiant(lu) else None


def nouveau(campagne: str, elements: list[dict[str, Any]]) -> dict[str, Any]:
    """Un registre où tout est en échec ; `CarnetRefuse` sur une liste vide, un doublon ou un
    champ vide."""
    raisons = (
        []
        if _identifiant(campagne)
        else ["campagne : un identifiant court est attendu"]
    )
    if not isinstance(elements, list) or not elements:
        raisons.append("elements : une liste non vide est attendue")
        raise CarnetRefuse(raisons)
    vus: set[str] = set()
    rendus = []
    for i, e in enumerate(elements):
        e = e if isinstance(e, dict) else {}
        ident = e.get("id")
        lieu = ident if _identifiant(ident) else f"elements[{i}]"
        if set(e) != {"id", "exigence", "verification"}:
            raisons.append(
                f"{lieu} : les clés id, exigence et verification sont attendues"
            )
        if not _identifiant(ident) or ident in vus:
            raisons.append(f"{lieu} : un identifiant court, unique")
        vus.add(str(ident))
        raisons += [
            f"{lieu}.{c} : texte vide"
            for c in ("exigence", "verification")
            if not _texte(e.get(c))
        ]
        rendus.append(
            {
                "id": ident, "exigence": e.get("exigence"), "verification": e.get("verification"),
                "statut": "en_echec", "preuve": None, "propose_par": None, "verificateur": None,
            }
        )  # fmt: skip
    if raisons:
        raise CarnetRefuse(raisons)
    return {
        "version": VERSION,
        "campagne": campagne,
        "elements": rendus,
        "acceptation": None,
    }


def _preuve_valide(preuve: Any, base: Path, nom: str) -> list[str]:
    raisons = _preuve(preuve, base, nom)
    chemin = preuve.get("chemin") if isinstance(preuve, dict) else None
    if (
        isinstance(preuve, dict)
        and preuve.get("nature") == "fichier"
        and _texte(chemin)
    ):
        if Path(chemin).is_absolute() or ".." in Path(chemin).parts:
            raisons.append(f"{nom}.chemin : un chemin relatif sous la base est attendu")
    return raisons


def _element(e: Any, i: int, base: Path, controleur: str | None) -> list[str]:
    if not isinstance(e, dict):
        return [f"elements[{i}] : un objet est attendu"]
    ident = e.get("id")
    nom = ident if _identifiant(ident) else f"elements[{i}]"
    raisons = [
        f"{nom} : {c} : clé hors de la forme" for c in e if c not in CLES_ELEMENT
    ]
    raisons += [f"{nom} : {c} : clé absente" for c in CLES_ELEMENT if c not in e]
    raisons += [
        f"{nom}.{c} : texte vide"
        for c in ("exigence", "verification")
        if not _texte(e.get(c))
    ]
    statut = e.get("statut")
    if statut not in STATUTS:
        return [*raisons, f"{nom}.statut : {', '.join(STATUTS)} attendus"]
    if statut == "en_echec":
        vides = all(e.get(c) is None for c in ("preuve", "propose_par", "verificateur"))
        return raisons + (
            []
            if vides
            else [f"{nom} : en_echec sans preuve, proposant ni vérificateur"]
        )
    raisons += _preuve_valide(e.get("preuve"), base, f"{nom}.preuve")
    if not _identifiant(e.get("propose_par")):
        raisons.append(f"{nom}.propose_par : un identifiant est attendu")
    if statut == "propose" and e.get("verificateur") is not None:
        raisons.append(f"{nom}.verificateur : nul tant que l'élément n'est que proposé")
    if statut == "tenu" and controleur is None:
        raisons.append(f"{nom} : tenu refusé, {CLE_CONTROLEUR} n'est pas posé")
    elif statut == "tenu" and e.get("verificateur") != controleur:
        raisons.append(f"{nom}.verificateur : autre que {CLE_CONTROLEUR}")
    return raisons


def controler_registre(
    registre: Any, *, base: str | Path, reglages: dict[str, Any] | None = None
) -> list[str]:
    """Les raisons du refus, chacune nommée par l'`id` de l'élément ; vide si accepté."""
    if not isinstance(registre, dict):
        return ["registre : un objet est attendu"]
    raisons = [f"{c} : clé hors de la forme" for c in registre if c not in CLES]
    raisons += [f"{c} : clé absente" for c in CLES if c not in registre]
    if registre.get("version") != VERSION or isinstance(registre.get("version"), bool):
        raisons.append(f"version : {VERSION} attendu")
    if "campagne" in registre and not _identifiant(registre["campagne"]):
        raisons.append("campagne : un identifiant court est attendu")
    elements = registre.get("elements")
    if not isinstance(elements, list) or not elements:
        return [*raisons, "elements : une liste non vide est attendue"]
    controleur, vus = _controleur(reglages), set()
    for i, e in enumerate(elements):
        raisons += _element(e, i, Path(base), controleur)
        ident = e.get("id") if isinstance(e, dict) else None
        if ident in vus:
            raisons.append(f"{ident} : identifiant en double")
        vus.add(ident)
    return raisons + _acceptation(registre.get("acceptation"), elements)


def _acceptation(acceptation: Any, elements: list[Any]) -> list[str]:
    if acceptation is None:
        return []
    if not isinstance(acceptation, dict) or set(acceptation) != {"ts", "par"}:
        return ["acceptation : null, ou un objet {ts, par}"]
    raisons = []
    if faute := _horodatage(acceptation["ts"]):
        raisons.append(f"acceptation.ts : {faute}")
    if not _identifiant(acceptation["par"]):
        raisons.append("acceptation.par : un identifiant est attendu")
    if any(not isinstance(e, dict) or e.get("statut") != "tenu" for e in elements):
        raisons.append("acceptation : posée alors que des éléments ne sont pas tenus")
    return raisons


def _trouver(registre: dict[str, Any], ident: str) -> dict[str, Any]:
    for e in registre.get("elements", []):
        if isinstance(e, dict) and e.get("id") == ident:
            return e
    raise CarnetRefuse([f"{ident} : aucun élément de ce nom"])


def proposer(
    registre: dict[str, Any],
    ident: str,
    *,
    preuve: dict[str, Any],
    par: str,
    base: str | Path,
) -> dict[str, Any]:
    """Le registre où l'élément est proposé, avec sa preuve ; jamais tenu."""
    neuf = copy.deepcopy(registre)
    element = _trouver(neuf, ident)
    raisons = (
        [f"{ident} : tenu, il ne se propose plus"]
        if element["statut"] == "tenu"
        else []
    )
    raisons += _preuve_valide(preuve, Path(base), f"{ident}.preuve")
    if not _identifiant(par):
        raisons.append(f"{ident}.propose_par : un identifiant est attendu")
    if raisons:
        raise CarnetRefuse(raisons)
    element |= {
        "statut": "propose",
        "preuve": copy.deepcopy(preuve),
        "propose_par": par,
    }
    element["verificateur"] = None
    return neuf


def _juger(
    registre: dict[str, Any], ident: str, par: str, reglages: dict[str, Any] | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Une copie du registre et son élément, si `par` est le Contrôleur et l'élément proposé."""
    controleur = _controleur(reglages)
    if controleur is None:
        raise CarnetRefuse(
            [f"{ident} : {CLE_CONTROLEUR} n'est pas posé, personne ne juge"]
        )
    if par != controleur:
        raise CarnetRefuse([f"{ident} : seul {CLE_CONTROLEUR} juge un élément proposé"])
    neuf = copy.deepcopy(registre)
    element = _trouver(neuf, ident)
    if element["statut"] != "propose":
        raise CarnetRefuse(
            [f"{ident} : seul un élément proposé se juge ({element['statut']})"]
        )
    return neuf, element


def valider(
    registre: dict[str, Any], ident: str, *, par: str, reglages: dict[str, Any] | None
) -> dict[str, Any]:
    """Le Contrôleur tient l'élément proposé."""
    neuf, element = _juger(registre, ident, par, reglages)
    element["statut"], element["verificateur"] = "tenu", par
    return neuf


def rejeter(
    registre: dict[str, Any], ident: str, *, par: str, reglages: dict[str, Any] | None
) -> dict[str, Any]:
    """Le Contrôleur ramène l'élément proposé en échec, sa preuve effacée."""
    neuf, element = _juger(registre, ident, par, reglages)
    element |= {"statut": "en_echec", "preuve": None, "propose_par": None}
    return neuf


def accepter(registre: dict[str, Any], *, par: str, ts: str) -> dict[str, Any]:
    """L'acceptation du principal, seulement si tout est tenu."""
    raisons = [
        f"{e['id']} : pas tenu ({e['statut']})"
        for e in registre["elements"]
        if e["statut"] != "tenu"
    ]
    if not _identifiant(par):
        raisons.append("acceptation.par : un identifiant est attendu")
    if faute := _horodatage(ts):
        raisons.append(f"acceptation.ts : {faute}")
    if raisons:
        raise CarnetRefuse(raisons)
    return copy.deepcopy(registre) | {"acceptation": {"ts": ts, "par": par}}


def bilan(registre: dict[str, Any], *, budget_epuise: bool = False) -> dict[str, Any]:
    """Les comptes et les portes P6, P7, P8 ; `budget_epuise` ne change rien : un budget épuisé
    n'est pas une fin."""
    elements = registre["elements"]
    comptes = {s: sum(e["statut"] == s for e in elements) for s in STATUTS}
    p7 = bool(elements) and comptes["tenu"] == len(elements)
    p8 = p7 and registre.get("acceptation") is not None
    return {
        "total": len(elements),
        **comptes,
        "P6": bool(elements) and all(e["preuve"] is not None for e in elements),
        "P7": p7,
        "P8": p8,
        "fini": p8,
        "lacunes": [e["id"] for e in elements if e["statut"] != "tenu"],
    }


def lire_registre(chemin: str | Path) -> dict[str, Any]:
    """Le registre du fichier ; `CarnetRefuse` si le JSON est illisible."""
    octets = Path(chemin).read_bytes()
    try:
        registre = json.loads(octets.decode("utf-8"))
    except ValueError as e:
        raise CarnetRefuse([f"{Path(chemin).name} : JSON illisible ({e})"]) from e
    if not isinstance(registre, dict):
        raise CarnetRefuse([f"{Path(chemin).name} : un objet est attendu"])
    return registre


def ecrire_registre(chemin: str | Path, registre: dict[str, Any]) -> None:
    """Écrit le registre d'un seul tenant (temporaire du même dossier, puis remplacement)."""
    texte = json.dumps(registre, ensure_ascii=False, indent=2) + "\n"
    _remplacer(Path(chemin), texte.encode("utf-8"))
