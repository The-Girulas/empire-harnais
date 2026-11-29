"""Les contrats du patron (contrats.yaml) : lecture, accès, et leur propre cohérence."""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import yaml

from . import formes, seuils
from .regles import REGLAGES_LUS, REGLES
from .reglages import lire

ICI = Path(__file__).resolve().parent
ETAPES = tuple(range(1, 13))
PORTES = tuple(f"P{i}" for i in range(10))


@functools.cache
def charger() -> dict[str, Any]:
    """Le contenu de contrats.yaml, lu une fois (ne pas le modifier)."""
    with open(ICI / "contrats.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def etape(n: Any) -> dict[str, Any] | None:
    return next((e for e in charger()["etapes"] if e["numero"] == n), None)


def porte(ident: str) -> dict[str, Any] | None:
    return next((p for p in charger()["portes"] if p["id"] == ident), None)


def champs_de(contrat: dict[str, Any]) -> dict[str, Any]:
    """Les champs d'une sortie : communs, puis ceux de l'étape, puis le contexte facultatif."""
    c = charger()
    champs = {**c["champs_communs"], **contrat["sortie"]["champs"]}
    for nom, spec in c["contexte"].items():
        champs.setdefault(nom, spec)
    return champs


def _tous(valeur: Any, total: tuple) -> list:
    return list(total) if valeur == "all" else list(valeur or [])


def _niveau(niveau: str, reglages: Any) -> dict[str, Any]:
    n = lire(reglages, f"patron.niveaux.{niveau}")
    return n if isinstance(n, dict) else {}


def etapes_jouees(niveau: str, reglages: Any = None) -> list[int]:
    """Les étapes jouées au niveau, en entier ou en une ligne."""
    n = _niveau(niveau, reglages)
    jouees = set(_tous(n.get("etapes"), ETAPES)) | set(n.get("en_une_ligne") or [])
    return sorted(jouees)


def en_une_ligne(niveau: str, reglages: Any = None) -> list[int]:
    return list(_niveau(niveau, reglages).get("en_une_ligne") or [])


def portes_exigees(niveau: str, reglages: Any = None) -> list[str]:
    """Les portes que le niveau exige (le plugin n'exige que celles-là, EX-056)."""
    return _tous(_niveau(niveau, reglages).get("portes"), PORTES)


# Le réglage nomme « code » le gardien que la doctrine appelle « un script ».
JETONS_PAR_ROLE = {"script": "code"}


def jeton(gardien: dict[str, Any]) -> str:
    """Le jeton de réglage (patron.gardiens) d'un gardien de la doctrine."""
    return gardien.get("jeton") or JETONS_PAR_ROLE.get(gardien["role"], gardien["role"])


def gardiens(ident: str, niveau: str | None = None, reglages: Any = None) -> list[str]:
    """Qui ferme une porte à ce niveau, lu dans patron.gardiens.

    Le Monarque « en campagne » ne compte qu'en campagne ; une porte réservée au
    Monarque à ce niveau (portes_monarque) n'a que lui.
    """
    p = porte(ident)
    if p is None:
        return []
    if niveau and ident in (_niveau(niveau, reglages).get("portes_monarque") or []):
        return ["monarque"]
    jetons = lire(reglages, f"patron.gardiens.{ident}") or [
        jeton(gd) for gd in p["gardiens"]
    ]
    resolus = []
    for j in jetons:
        if j == "monarque_en_campagne":
            j = "monarque" if niveau == "campagne" else None
        if j and j not in resolus:
            resolus.append(j)
    return resolus


# Une incohérence : le nom pointé de la clé de réglage en cause (None si elle tient aux contrats
# seuls), et son texte.
Incoherence = tuple[str | None, str]

# Le plancher de P1 à P9 (A6-3) : ni la consigne ni le juge du goal mode, qui laisse passer quand
# il est injoignable, ne tiennent une porte ; `patron.barreau_minimal` ne le baisse jamais.
PLANCHER = "crochet"


def incoherences(reglages: Any = None) -> list[str]:
    """Ce qui cloche dans les contrats ou entre eux et les réglages ; vide si tout tient."""
    return [texte for _, texte in incoherences_par_cle(reglages)]


def incoherences_par_cle(reglages: Any = None) -> list[Incoherence]:
    """Les incohérences, chacune avec la clé de réglage en cause : la commande du patron nomme
    ces clés avant tout contrôle (A6-9)."""
    c = charger()
    return (
        [(None, m) for m in _etapes(c)]
        + _portes(c, reglages)
        + _outils(c, reglages)
        + _niveaux(c, reglages)
        + _gardiens(c, reglages)
        + _comptes(c, reglages)
        + [(None, m) for m in _champs(c)]
    )


def _etapes(c: dict) -> list[str]:
    manques = []
    numeros = [e["numero"] for e in c["etapes"]]
    if tuple(numeros) != ETAPES:
        manques.append(f"étapes : 1 à 12 attendues dans l'ordre, lu {numeros}")
    par_mouvement = [n for m in c["mouvements"] for n in m["etapes"]]
    if sorted(par_mouvement) != list(ETAPES):
        manques.append("mouvements : chaque étape dans un seul mouvement")
    ids = {m["id"] for m in c["mouvements"]}
    for e in c["etapes"]:
        if e["mouvement"] not in ids:
            manques.append(f"étape {e['numero']} : mouvement inconnu {e['mouvement']}")
        if (
            e["porte"] is not None
            and (porte(e["porte"]) or {}).get("etape") != e["numero"]
        ):
            manques.append(
                f"étape {e['numero']} : la porte {e['porte']} ne la nomme pas"
            )
    return manques


def _portes(c: dict, reglages: Any) -> list[Incoherence]:
    manques: list[Incoherence] = []
    if tuple(p["id"] for p in c["portes"]) != PORTES:
        manques.append((None, "portes : P0 à P9 attendues dans l'ordre"))
    minimal = lire(reglages, "patron.barreau_minimal")
    for p in c["portes"]:
        manques += _barreau(p, c["barreaux"], minimal)
        for gd in p["gardiens"]:
            if gd["role"] not in c["roles"]:
                manques.append((None, f"{p['id']} : rôle inconnu {gd['role']}"))
        if p.get("test_butee") != f"test_porte_bute[{p['id']}]":
            manques.append((None, f"{p['id']} : test qui la fait buter non nommé"))
        if p["id"] != "P0":
            manques += [(None, m) for m in _tenue(p, c.get("tenues") or {})]
    return manques


def _barreau(p: dict, echelle: list, minimal: Any) -> list[Incoherence]:
    """EX-325 : P1 à P9 tiennent au moins au crochet, et au moins à `patron.barreau_minimal`."""
    if p["barreau"] not in echelle:
        return [(None, f"{p['id']} : barreau inconnu {p['barreau']}")]
    rang = echelle.index(p["barreau"])
    if p["id"] == "P0":
        return []
    if PLANCHER in echelle and rang < echelle.index(PLANCHER):
        return [
            (
                None,
                f"{p['id']} : tenue au barreau {p['barreau']}, sous le plancher {PLANCHER} : "
                "ni la consigne ni le juge du goal mode ne comptent pour une porte (EX-325)",
            )
        ]
    if minimal in echelle and rang < echelle.index(minimal):
        return [
            (
                "patron.barreau_minimal",
                f"{p['id']} : tenue au barreau {p['barreau']}, sous le minimum {minimal} (EX-325)",
            )
        ]
    return []


def _tenue(p: dict, tenues: dict) -> list[str]:
    """A6-1 : ce qui tient la porte, le crochet au moins, et le test qui la fait buter par lui."""
    tenue = p.get("tenue_par") or []
    manques = [f"{p['id']} : tenue inconnue {t}" for t in tenue if t not in tenues]
    if PLANCHER not in tenue:
        manques.append(f"{p['id']} : tenue_par ne nomme pas le {PLANCHER}")
    if not str(p.get("test_crochet") or "").endswith(f"[{p['id']}]"):
        manques.append(f"{p['id']} : test qui la fait buter par le crochet non nommé")
    return manques


def _outils(c: dict, reglages: Any) -> list[Incoherence]:
    cle = "patron.outils_obligatoires_des"
    manques = []
    table = lire(reglages, cle) or {}
    ids = [o["id"] for o in c["outils"]]
    if len(set(ids)) != len(ids):
        manques.append((None, "outils : identifiant en double"))
    for o in c["outils"]:
        if any(n not in ETAPES for n in o["etapes"]):
            manques.append((None, f"outil {o['id']} : étape hors de 1 à 12"))
        if o["id"] not in table:
            manques.append((cle, f"outil {o['id']} : sans seuil dans {cle}"))
        elif not seuils.connu(table[o["id"]]):
            manques.append((cle, f"outil {o['id']} : seuil inconnu {table[o['id']]}"))
    manques += [(cle, f"seuil sans outil : {k}") for k in table if k not in ids]
    return manques


def _niveaux(c: dict, reglages: Any) -> list[Incoherence]:
    manques = []
    for nom, doctrine in c["niveaux"].items():
        regle = _niveau(nom, reglages)
        for cle in (
            "etapes",
            "portes",
            "en_une_ligne",
            "allegees",
            "portes_monarque",
            "rejouee_a_chaque_jalon",
        ):
            if doctrine.get(cle) != regle.get(cle):
                manques.append(
                    (
                        f"patron.niveaux.{nom}.{cle}",
                        f"niveau {nom} : {cle} diffère entre contrats et réglages",
                    )
                )
    return manques


def _gardiens(c: dict, reglages: Any) -> list[Incoherence]:
    manques = []
    for p in c["portes"]:
        regle = lire(reglages, f"patron.gardiens.{p['id']}")
        if regle is not None and list(regle) != [jeton(gd) for gd in p["gardiens"]]:
            manques.append(
                (
                    f"patron.gardiens.{p['id']}",
                    f"{p['id']} : gardiens différents entre contrats et réglages",
                )
            )
    return manques


def _questions_du_debrief(c: dict) -> int:
    """Les questions du débrief : les champs de `debrief` à l'étape 12."""
    douze = next((e for e in c["etapes"] if e["numero"] == 12), None) or {}
    debrief = (douze.get("sortie") or {}).get("champs", {}).get("debrief") or {}
    return len(debrief.get("champs") or {})


def _comptes(c: dict, reglages: Any) -> list[Incoherence]:
    attendus = {
        "patron.etapes": len(c["etapes"]),
        "patron.mouvements": len(c["mouvements"]),
        "patron.activites_continues": len(c["activites_continues"]),
        "patron.portes": [p["id"] for p in c["portes"]],
        "patron.debrief_questions": _questions_du_debrief(c),
    }
    return [
        (cle, f"{cle} : {lire(reglages, cle)} au réglage, {v} dans les contrats")
        for cle, v in attendus.items()
        if lire(reglages, cle) is not None and lire(reglages, cle) != v
    ]


def _champs(c: dict) -> list[str]:
    manques = []
    for e in c["etapes"]:
        for nom, spec in champs_de(e).items():
            manques += [f"étape {e['numero']} : {m}" for m in _spec(nom, spec)]
        for r in e["sortie"].get("regles", []):
            if r["type"] not in REGLES:
                manques.append(f"étape {e['numero']} : règle inconnue {r['type']}")
            for cle in ("reglage", "reglage_etapes"):
                if cle in r and r[cle] not in REGLAGES_LUS:
                    manques.append(
                        f"étape {e['numero']} : réglage non déclaré {r[cle]} (REGLAGES_LUS)"
                    )
    return (
        manques
        + [
            f"sortie impossible : {m}"
            for m in _spec("impossible", c.get("impossible") or {})
        ]
        + [f"passation : {m}" for m in _spec("passation", c.get("passation") or {})]
    )


def _spec(nom: str, spec: dict) -> list[str]:
    if spec.get("type") not in formes.TYPES:
        return [f"{nom} : type inconnu {spec.get('type')}"]
    manques = []
    if spec["type"] == "choix" and not spec.get("valeurs"):
        manques.append(f"{nom} : choix sans valeurs")
    if spec.get("reglage_valeurs") and spec["reglage_valeurs"] not in REGLAGES_LUS:
        manques.append(
            f"{nom} : réglage non déclaré {spec['reglage_valeurs']} (REGLAGES_LUS)"
        )
    for sous, sspec in (spec.get("champs") or {}).items():
        manques += _spec(f"{nom}.{sous}", sspec)
    if "element" in spec:
        manques += _spec(f"{nom}[]", spec["element"])
    return manques
