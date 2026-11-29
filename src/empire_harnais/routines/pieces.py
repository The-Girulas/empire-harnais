"""Les pièces des routines d'Amadeus sur default : leurs décisions de relève, et leurs doublons.

`rendre` rend un fichier YAML par décision, à la forme d'une entrée de `routines:` de
`releve.yaml` (docs/releve.md:64), acceptée par `releve.manifeste.Decision.depuis` :
- « ajouter » pour `amadeus-suivi`, `amadeus-vigie` et `amadeus-briefing-<moment>`, sans agent
  (`no_agent: true`), sans prompt, skill ni modèle, `reprendre: true` pour la relève (B2) ;
- « modifier » pour les deux routines qui livraient en `all` : leur script devient leur relais.
Les mêmes réglages donnent les mêmes octets. Les scripts sont sous `profils/default/scripts/
amadeus/` ; Hermes les résout sous `$HERMES_HOME/scripts/`, sous-dossier compris (cron.md:932).

`doublons` nomme ce qui ferait tourner une routine deux fois (A2-8, R14).
"""

from __future__ import annotations

import posixpath
from collections import Counter
from typing import Any

import yaml

from . import reglages as R

ENTETE = (
    "# Rendu par empire_harnais.routines.rendre (docs/routines.md) : ne pas éditer.\n"
)
SUIVI = ("amadeus-suivi", "amadeus/suivi.py")
VIGIE = ("amadeus-vigie", "amadeus/vigie.py")
# Les deux routines de default qui livraient en `all`, et leur relais (A2-6).
RELAIS = (
    ("f723721da313", "relais-cost-watchdog.py"),
    ("682ae95e647c", "relais-serve-watch.py"),
)
PREFIXE_RELAIS = "amadeus/relais-"


def _octets(decision: dict[str, Any]) -> bytes:
    corps = yaml.safe_dump(
        decision, allow_unicode=True, sort_keys=False, default_flow_style=False
    )
    return (ENTETE + corps).encode("utf-8")


def _ajout(nom: str, schedule: str, script: str, deliver: str, echec: str) -> bytes:
    return _octets(
        {
            "decision": "ajouter",
            "nom": nom,
            "schedule": schedule,
            "script": script,
            "no_agent": True,
            "deliver": deliver,
            "failure_deliver": echec,
            "reprendre": True,
        }
    )


def rendre(reglages: dict[str, Any]) -> dict[str, bytes]:
    """{nom de fichier : octets YAML}, une décision par fichier ; ValueError sur un refus."""
    urgent = R.cible(reglages, R.CLE_URGENT)
    quotidien = R.cible(reglages, R.CLE_QUOTIDIEN)
    R.verifier_plateformes(reglages, {urgent, quotidien})
    cadence = R.cadence(reglages)
    moments = R.briefings(reglages)
    fichiers = {
        f"{SUIVI[0]}.yaml": _ajout(SUIVI[0], cadence, SUIVI[1], "local", urgent),
        f"{VIGIE[0]}.yaml": _ajout(VIGIE[0], cadence, VIGIE[1], urgent, urgent),
    }
    for moment, schedule in moments:
        nom = f"amadeus-briefing-{moment}"
        script = f"amadeus/briefing-{moment}.py"
        fichiers[f"{nom}.yaml"] = _ajout(nom, schedule, script, quotidien, urgent)
    for ident, relais in RELAIS:
        changements = {
            "script": f"amadeus/{relais}",
            "deliver": "local",
            "failure_deliver": urgent,
        }
        fichiers[f"{relais.removesuffix('.py')}.yaml"] = _octets(
            {"id": ident, "decision": "modifier", "changements": changements}
        )
    return fichiers


# ---------------------------------------------------------------- les doublons


def _scripts(script: Any) -> set[str]:
    """Les scripts qu'une routine fait tourner : le sien, et l'origine d'un relais."""
    if not isinstance(script, str) or not script.strip():
        return set()
    net = posixpath.normpath(script.strip())
    tournent = {net}
    if net.startswith(PREFIXE_RELAIS):
        tournent.add(net.removeprefix(PREFIXE_RELAIS))
    return tournent


def _final(
    decisions: list[dict], existantes: list[dict]
) -> list[tuple[str, str, set[str], bool]]:
    """(qui, nom, scripts qui tournent, touchée par une décision) de chaque routine, après les
    décisions. Une routine existante modifiée prend le script et le nom de ses changements."""
    routines = {}
    for r in existantes:
        routines[str(r.get("id"))] = {
            "nom": r.get("nom"),
            "script": r.get("script"),
            "touchee": False,
        }
    for d in decisions:
        routine = routines.get(str(d.get("id")))
        if d.get("decision") == "ajouter" or routine is None:
            continue
        routine["touchee"] = True
        changements = d.get("changements")
        if d.get("decision") == "modifier" and isinstance(changements, dict):
            routine["script"] = changements.get("script", routine["script"])
            routine["nom"] = changements.get("name", routine["nom"])
    final = [
        (
            f"la routine existante {ident} « {r['nom']} »",
            str(r["nom"] or ""),
            _scripts(r["script"]),
            r["touchee"],
        )
        for ident, r in routines.items()
    ]
    for d in decisions:
        if d.get("decision") == "ajouter":
            nom = str(d.get("nom") or "")
            qui = f"la routine ajoutée « {nom} »"
            final.append((qui, nom, _scripts(d.get("script")), True))
    return final


def doublons(decisions: list[dict], existantes: list[dict]) -> list[str]:
    """Les doublons des décisions face aux routines existantes {id, nom, script, etat}, chacun
    nommé ; vide sans doublon. Un nom se compare sans égard à la casse (cron.md:289). Seul un
    doublon où entre une routine que touchent les décisions est rendu."""
    motifs = []
    decidees = Counter(
        str(d["id"])
        for d in decisions
        if d.get("decision") != "ajouter" and d.get("id")
    )
    for ident, nombre in sorted(decidees.items()):
        if nombre > 1:
            motifs.append(f"la routine existante {ident} reçoit {nombre} décisions")
    par_nom: dict[str, list[tuple[str, bool]]] = {}
    par_script: dict[str, list[tuple[str, bool]]] = {}
    for qui, nom, scripts, touchee in _final(decisions, existantes):
        if nom.strip():
            par_nom.setdefault(nom.strip().casefold(), []).append((qui, touchee))
        for script in scripts:
            par_script.setdefault(script, []).append((qui, touchee))
    for quoi, table in (("le nom", par_nom), ("le script", par_script)):
        for cle, porteurs in sorted(table.items()):
            if len(porteurs) > 1 and any(t for _, t in porteurs):
                qui = " et ".join(q for q, _ in porteurs)
                motifs.append(
                    f"{quoi} « {cle} » est à {len(porteurs)} routines : {qui}"
                )
    return motifs
