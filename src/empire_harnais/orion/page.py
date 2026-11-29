"""L'adaptateur de la page : l'instantané d'A1 à la forme que lit la page d'A2.

La page (`plugins/orion/desktop/plugin.js`, `instantaneValide`) lit `version`, `genere_a`,
`principal`, `page`, `sources` et `sections` (spécification d'A2, « Le document lu »). Ce module
les tire de l'instantané d'A1 (`sources.instantane`), sans rien relire ni inventer :

- `sources` garde les entrées d'A1 sous leurs clés (`flux`, `tableau:<board>`, `couts`, `pulse`,
  `armurerie`, `personnel`) et leur ajoute `libelle` et `erreur` (la `raison` d'A1) ;
- `sections` donne pour chaque widget les clés de ses sources et ses `donnees`, nulles quand
  une de ses sources est coupée ; un chiffre qu'A1 ne porte pas vaut nul (la page écrit n/d) ;
- `page` recopie `orion.page`.

Les clés `format` et `genere_le` d'A1 restent : la route de A1 les sert toujours.
"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any

from empire_harnais import config

from . import sources

LIBELLES = {
    "flux": "Flux",
    "couts": "Coûts",
    "pulse": "Pulse",
    "armurerie": "Armurerie",
    "personnel": "Registre personnel",
    "routines": "Routines",
    "effet": "Effet",
    "projets": "Projets",
}
PREFIXE_TABLEAU = "tableau:"


def _libelle(cle: str) -> str:
    if cle.startswith(PREFIXE_TABLEAU):
        return "Tableau " + cle[len(PREFIXE_TABLEAU) :]
    return LIBELLES.get(cle, cle)


def _sources(brutes: dict[str, Any]) -> dict[str, Any]:
    """Les entrées d'A1, chacune avec son libellé et son erreur ; une copie neuve."""
    return {
        cle: {**copy.deepcopy(e), "libelle": _libelle(cle), "erreur": e.get("raison")}
        for cle, e in brutes.items()
    }


def _valeurs(srcs: dict[str, Any], cles: list[str]) -> list[Any] | None:
    """Les valeurs des sources nommées, ou None si l'une manque ou est coupée."""
    if not cles:
        return None
    vals = []
    for cle in cles:
        e = srcs.get(cle)
        if (
            not isinstance(e, dict)
            or e.get("statut") == "coupee"
            or e.get("valeur") is None
        ):
            return None
        vals.append(e["valeur"])
    return vals


def _section(cles: list[str], donnees: Any) -> dict[str, Any]:
    return {"sources": list(cles), "donnees": donnees}


def _effet_complet(flux: dict[str, Any], effet: dict[str, Any]) -> dict[str, Any]:
    cles = ("parcours_verifies", "elements_verifies", "cout_par_element_usd", "burnup")
    return {
        **{k: effet.get(k) for k in cles},
        "verdicts": int(flux.get("par_type", {}).get("verdict", 0)),
    }


def _quetes(tableaux: list[dict[str, Any]], projets: dict[str, Any]) -> dict[str, Any]:
    """Les quêtes de chaque board, puis chaque projet aux comptes sommés sur les boards."""
    cles = ("id", "nature", "titre", "cartes_ouvertes", "cartes_finies")
    elements = [{k: q[k] for k in cles} for t in tableaux for q in t.get("quetes", [])]
    for p in projets.get("liste", []):
        comptes = [t.get("par_projet", {}).get(p["id"], {}) for t in tableaux]
        elements.append(
            {
                "id": p["id"],
                "nature": "projet",
                "titre": p["titre"],
                "cartes_ouvertes": sum(c.get("ouvertes", 0) for c in comptes),
                "cartes_finies": sum(c.get("finies", 0) for c in comptes),
            }
        )
    return {"elements": elements}


def _effet(flux: dict[str, Any]) -> dict[str, Any]:
    # Seuls les verdicts sont au flux lu par A1 ; le registre de recette n'y est pas.
    return {
        "parcours_verifies": None,
        "verdicts": int(flux.get("par_type", {}).get("verdict", 0)),
        "elements_verifies": None,
        "cout_par_element_usd": None,
        "burnup": [],
    }


def _attente(tableaux: list[dict[str, Any]]) -> dict[str, Any]:
    elements = [
        {
            "id": a["id"],
            "nature": a["raison"],
            "titre": a["titre"],
            "limite": a.get("limite"),
        }
        for t in tableaux
        for a in t.get("attente", [])
    ]
    return {"total": len(elements), "elements": elements}


def _cartes(tableaux: list[dict[str, Any]]) -> dict[str, Any]:
    elements = [
        {
            "id": c["id"],
            "titre": c["titre"],
            "statut": c["statut"],
            "porte": {"nom": c["porte"], "manque": c.get("manque")}
            if c.get("porte")
            else None,
        }
        for t in tableaux
        for c in t.get("liste", [])
    ]
    return {
        "total": sum(int(t.get("ouvertes", 0)) for t in tableaux),
        "elements": elements,
    }


def _travail(flux: dict[str, Any], tableaux: list[dict[str, Any]]) -> dict[str, Any]:
    def cartes(profil: str) -> int:
        return sum(int(t.get("par_assigne", {}).get(profil, 0)) for t in tableaux)

    agents = [
        {
            "profil": profil,
            "cartes": cartes(profil),
            "tokens_entree": p.get("tokens_entree", 0),
            "tokens_sortie": p.get("tokens_sortie", 0),
            "cout_usd": p.get("cout_usd", 0.0),
        }
        for profil, p in flux.get("par_profil", {}).items()
    ]
    total = {k: flux.get(k, 0) for k in ("tokens_entree", "tokens_sortie", "cout_usd")}
    return {"agents": agents, "total": total}


def _sections(srcs: dict[str, Any], complet: bool) -> dict[str, Any]:
    tab = [cle for cle in srcs if cle.startswith(PREFIXE_TABLEAU)]
    flux = _valeurs(srcs, ["flux"])
    tableaux = _valeurs(srcs, tab)
    travail = _valeurs(srcs, ["flux", *tab])
    pulse = _valeurs(srcs, ["pulse"])
    armurerie = _valeurs(srcs, ["armurerie"])
    personnel = _valeurs(srcs, ["personnel"])
    effet = pulse_c = quetes = None
    sources_effet, sources_quetes, sources_pulse = ["flux"], tab, ["pulse"]
    donnees_pulse = (
        {"routines": pulse[0].get("total"), "actives": None, "en_echec": None}
        if pulse
        else None
    )
    donnees_effet = _effet(flux[0]) if flux else None
    if complet:
        sources_effet, sources_quetes = ["flux", "effet"], [*tab, "projets"]
        sources_pulse = ["pulse", "routines"]
        effet = _valeurs(srcs, sources_effet)
        quetes = _valeurs(srcs, sources_quetes)
        pulse_c = _valeurs(srcs, sources_pulse)
        donnees_effet = _effet_complet(*effet) if effet else None
        donnees_pulse = (
            {
                "routines": pulse_c[0].get("total"),
                "actives": pulse_c[0].get("actives"),
                "en_echec": pulse_c[1].get("en_echec"),
            }
            if pulse_c
            else None
        )
    return {
        "effet": _section(sources_effet, donnees_effet),
        "attente": _section(tab, _attente(tableaux) if tableaux else None),
        # Sans l'instantané complet, ni les quêtes ni les projets ne sont connus : sans données.
        "quetes": _section(
            sources_quetes, _quetes(quetes[:-1], quetes[-1]) if quetes else None
        ),
        "cartes": _section(tab, _cartes(tableaux) if tableaux else None),
        "travail": _section(
            ["flux", *tab], _travail(travail[0], travail[1:]) if travail else None
        ),
        "pulse": _section(sources_pulse, donnees_pulse),
        "armurerie": _section(
            ["armurerie"],
            {
                "outils": armurerie[0].get("par_type", {}).get("outil"),
                "skills": armurerie[0].get("par_type", {}).get("skill"),
            }
            if armurerie
            else None,
        ),
        # Du registre personnel, le compte seul.
        "personnel": _section(
            ["personnel"], {"compte": personnel[0].get("fiches")} if personnel else None
        ),
    }


def _principal(reg: dict[str, Any]) -> str | None:
    for cle in ("principal.titre", "principal.nom"):
        v = config.valeur(reg, cle, None)
        if isinstance(v, str) and v.strip():
            return v
    return None


def _page(reg: dict[str, Any]) -> dict[str, Any]:
    v = config.valeur(reg, "orion.page", None)
    return copy.deepcopy(v) if isinstance(v, dict) else {}


def document(reg: dict[str, Any], maintenant: datetime | None = None) -> dict[str, Any]:
    """Le document de `GET /instantane` : l'instantané d'A1 et la forme de la page d'A2."""
    brut = sources.instantane(reg, maintenant=maintenant)
    srcs = _sources(brut["sources"])
    return {
        "format": brut["format"],
        "genere_le": brut["genere_le"],
        "version": 1,
        "genere_a": brut["genere_le"],
        "principal": _principal(reg),
        "page": _page(reg),
        "sources": srcs,
        "sections": _sections(srcs, brut["format"] == 2),
    }
