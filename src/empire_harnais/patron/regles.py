"""Les règles transverses d'une sortie : références, unicité, cycles, seuils, accords.

Chaque règle est une donnée de contrats.yaml (`regles:`) ; ce module en est l'interprète.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from pathlib import Path
from typing import Any

from empire_harnais.decision import generateurs

from . import graphe, jointes, seuils
from .formes import est_vide, g
from .reglages import lire

PALIERS = ("D0", "D1", "D2", "D3")

# Les réglages que nomment les règles et les champs de contrats.yaml (`reglage`,
# `reglage_valeurs`), chacun par son nom pointé entier. Une règle ne lit que ceux-là :
# `contrats.incoherences` refuse un contrat qui en nomme un autre (R39).
REGLAGES_LUS = (
    "monarque",
    "decision.options_min",
    "decision.archetypes",
    "modeles.generateurs_familles",
    "patron.classement.seuil_confiance",
    "patron.classement.terrains",
    "patron.bloc_intention_lignes",
    "patron.premortem_soldats",
    "patron.fin.etapes",
    "patron.fin.niveaux",
    "patron.questions_manquantes_portes",
    "profils.controleur",
    "profils.orchestrateur",
)


def reglage(reglages: Any, nom: str) -> Any:
    """La valeur d'un réglage que nomme le contrat ; un nom absent de REGLAGES_LUS lève."""
    if nom not in REGLAGES_LUS:
        raise KeyError(f"réglage non déclaré par les règles du patron : {nom}")
    return lire(reglages, nom)


def outil_exige(oid: str | None, sortie: dict, reglages: Any) -> bool:
    """L'outil `oid` est-il obligatoire dans le contexte de la sortie ? Sans outil nommé : oui.

    Le seuil vient de `patron.outils_obligatoires_des`, le régime de l'outil des contrats, comme
    `controle_etape.outils_exiges` les lit."""
    if not oid:
        return True
    from . import contrats  # contrats importe ce module : la lecture est différée

    outil = next((o for o in contrats.charger()["outils"] if o["id"] == oid), None)
    seuil = (lire(reglages, "patron.outils_obligatoires_des") or {}).get(oid)
    if outil is None or seuil is None:
        return False
    ctx = seuils.contexte(sortie)
    return seuils.regime_actif(outil.get("regime"), ctx) and seuils.atteint(seuil, ctx)


def extraire(donnees: Any, selecteur: str) -> list[tuple[str, Any]]:
    """Les (chemin, valeur) désignés par un sélecteur comme `cartes[].depend_de[]`."""
    resultats: list[tuple[str, Any]] = [("", donnees)]
    for jeton in selecteur.split("."):
        iterer = jeton.endswith("[]")
        cle = jeton[:-2] if iterer else jeton
        suivants: list[tuple[str, Any]] = []
        for chemin, valeur in resultats:
            if not isinstance(valeur, dict) or cle not in valeur:
                continue
            base = f"{chemin}.{cle}" if chemin else cle
            v = valeur[cle]
            if not iterer:
                suivants.append((base, v))
            elif isinstance(v, list):
                suivants += [(f"{base}[{i}]", e) for i, e in enumerate(v)]
        resultats = suivants
    return [(c, v) for c, v in resultats if not est_vide(v)]


def _norme(v: Any) -> str:
    return str(v).strip()


def _reference(r: dict, sortie: dict, reglages) -> list[str]:
    aussi = [str(a) for a in r.get("aussi", [])]
    cibles = {_norme(v) for _, v in extraire(sortie, r["cible"])} | set(aussi)
    attendu = f"un de {r['cible']}" + (f", ou {', '.join(aussi)}" if aussi else "")
    return [
        f"référence dans le vide : {c} = {g(v)} (attendu : {attendu})"
        for c, v in extraire(sortie, r["champ"])
        if _norme(v) not in cibles
    ]


def _uniques(r: dict, sortie: dict, reglages) -> list[str]:
    vus, doublons = set(), []
    for _, v in extraire(sortie, r["champ"]):
        cle = _norme(v)
        if cle in vus and cle not in doublons:
            doublons.append(cle)
        vus.add(cle)
    return [f"doublon : {r['champ']} = {g(d)}" for d in doublons]


def _chaque_cible_servie(r: dict, sortie: dict, reglages) -> list[str]:
    servies = {_norme(v) for _, v in extraire(sortie, r["champ"])}
    return [
        f"cible non servie : {r['cible']} = {g(v)} n'a aucun {r['champ']}"
        for _, v in extraire(sortie, r["cible"])
        if _norme(v) not in servies
    ]


def _sans_cycle(r: dict, sortie: dict, reglages) -> list[str]:
    noeuds = sortie.get(r["noeuds"])
    if not isinstance(noeuds, list):
        return []
    aretes: dict[str, list[str]] = {}
    for n in noeuds:
        if isinstance(n, dict) and not est_vide(n.get(r["cle"])):
            deps = n.get(r["aretes"]) or []
            aretes[_norme(n[r["cle"]])] = (
                [_norme(d) for d in deps] if isinstance(deps, list) else []
            )
    return [f"cycle : {' → '.join(c)} ({r['noeuds']})" for c in graphe.cycles(aretes)]


def _couvre(r: dict, sortie: dict, reglages) -> list[str]:
    presentes = {_norme(v) for _, v in extraire(sortie, r["champ"])}
    return [
        f"non couvert : aucune {r['champ']} = {g(v)}"
        for v in r["valeurs"]
        if str(v) not in presentes
    ]


def _different(r: dict, sortie: dict, reglages) -> list[str]:
    a, b = r["champs"]
    va, vb = sortie.get(a), sortie.get(b)
    if est_vide(va) or est_vide(vb) or _norme(va).lower() != _norme(vb).lower():
        return []
    return [f"même valeur : {a} et {b} ({g(vb)})"]


def _nombre(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _au_moins(r: dict, sortie: dict, reglages) -> list[str]:
    v, ref = sortie.get(r["champ"]), sortie.get(r["reference"])
    if _nombre(v) and _nombre(ref) and v < ref:
        return [f"trop bas : {r['champ']} = {v}, au moins {r['reference']} = {ref}"]
    return []


def _condition_tenue(si: dict, sortie: dict) -> bool:
    return all(sortie.get(k) == v for k, v in si.items())


def _interdit_si(r: dict, sortie: dict, reglages) -> list[str]:
    if not _condition_tenue(r["si"], sortie):
        return []
    raison = ", ".join(f"{k} = {v}" for k, v in r["si"].items())
    return [
        f"interdit : {c} = {g(v)} quand {raison}"
        for c, v in extraire(sortie, r["champ"])
        if v == r["interdit"]
    ]


def _minimum_regle(reglage: Any, palier: str, cle: str | None) -> Any:
    """Le minimum réglé pour un palier : un nombre, ou la clé `cle` d'une table (decision.options_min.D1.options)."""
    v = reglage.get(palier) if isinstance(reglage, dict) else None
    if isinstance(v, dict) and cle:
        v = v.get(cle)
    return v if _nombre(v) else None


def _exige_au_palier(r: dict, palier: str, reglages) -> int | None:
    """Le minimum exigé « dès » un palier : le plus fort des paliers inférieurs ou égaux."""
    table = reglage(reglages, r["reglage"]) or {}
    defauts = r.get("defauts", {})
    exige = None
    for p in PALIERS[: PALIERS.index(palier) + 1]:
        v = _minimum_regle(table, p, r.get("cle"))
        if v is None:
            v = defauts.get(p)
        if v is not None:
            exige = v if exige is None else max(exige, v)
    return exige


def _min_selon_palier(r: dict, sortie: dict, reglages) -> list[str]:
    liste, palier = sortie.get(r["champ"]), sortie.get("palier")
    if not isinstance(liste, list) or palier not in PALIERS:
        return []
    exige = _exige_au_palier(r, palier, reglages)
    if exige is None or len(liste) >= exige:
        return []
    mot = "élément" if len(liste) == 1 else "éléments"
    return [
        f"trop peu : {r['champ']} a {len(liste)} {mot}, {exige} exigés au palier {palier}"
    ]


def _sous_seuil_exige(r: dict, sortie: dict, reglages) -> list[str]:
    """Sous le seuil, `exige` est rempli ; `sans_seuil: exige` : sans seuil réglé, toujours."""
    seuil, v = reglage(reglages, r["reglage"]), sortie.get(r["champ"])
    if not _nombre(v) or not est_vide(sortie.get(r["exige"])):
        return []
    if not _nombre(seuil):
        if r.get("sans_seuil") != "exige":
            return []
        return [
            (
                f"arbitrage absent : {r['champ']} = {v}, seuil non mesuré "
                f"({r['reglage']}), {r['exige']} exigé"
            )
        ]
    if v >= seuil:
        return []
    return [
        f"arbitrage absent : {r['champ']} = {v} sous le seuil {seuil}, {r['exige']} exigé"
    ]


def _egal_reglage(r: dict, sortie: dict, reglages) -> list[str]:
    """La porte n'est tenue que contre un réglage posé : sans lui, elle reste fermée."""
    attendu = reglage(reglages, r["reglage"])
    if est_vide(attendu):
        return [
            f"porte non tenue : réglage {r['reglage']} absent, {r['champ']} ne se vérifie pas"
        ]
    return [
        f"porte mal tenue : {c} = {g(v)}, attendu {g(attendu)} (réglage {r['reglage']})"
        for c, v in extraire(sortie, r["champ"])
        if _norme(v).lower() != _norme(attendu).lower()
    ]


def _si_vide_exige(r: dict, sortie: dict, reglages) -> list[str]:
    v = sortie.get(r["champ"])
    if isinstance(v, list) and est_vide(v) and est_vide(sortie.get(r["exige"])):
        return [f"champ exigé : {r['exige']} ({r['champ']} est vide)"]
    return []


def _familles_selon_palier(r: dict, sortie: dict, reglages) -> list[str]:
    """Les valeurs distinctes de `champ` (les familles des générateurs), au minimum du palier."""
    liste, palier = sortie.get(r["champ"].split("[]")[0]), sortie.get("palier")
    if not isinstance(liste, list) or palier not in PALIERS:
        return []
    exige = _exige_au_palier(r, palier, reglages)
    familles = {_norme(v) for _, v in extraire(sortie, r["champ"])}
    if exige is None or len(familles) >= exige:
        return []
    return [
        f"trop peu de familles : {len(familles)} distincte(s) dans {r['champ']}, "
        f"{exige} exigée(s) au palier {palier} ({r['reglage']})"
    ]


def _couvre_reglage(r: dict, sortie: dict, reglages) -> list[str]:
    """Chaque valeur du réglage est un `champ`, ou un élément de `ecartes` avec sa raison, quand
    l'outil `si_outil` est exigé ; un `champ` hors du réglage est nommé."""
    attendus = reglage(reglages, r["reglage"])
    if not isinstance(attendus, list) or not attendus:
        return []
    permis = {_norme(a) for a in attendus}
    portes = extraire(sortie, r["champ"])
    manques = [
        f"valeur hors du réglage : {c} = {g(v)} ({r['reglage']})"
        for c, v in portes
        if _norme(v) not in permis
    ]
    if not outil_exige(r.get("si_outil"), sortie, reglages):
        return manques
    ecartes = sortie.get(r["ecartes"])
    couverts = {_norme(v) for _, v in portes} | {
        _norme(e.get(r["cle"]))
        for e in (ecartes if isinstance(ecartes, list) else [])
        if isinstance(e, dict) and not est_vide(e.get(r["raison"]))
    }
    return manques + [
        f"non couvert : {g(a)} ({r['reglage']}) n'est ni un {r['champ']} ni écarté "
        f"dans {r['ecartes']} avec sa {r['raison']}"
        for a in attendus
        if _norme(a) not in couverts
    ]


def _jamais(r: dict, sortie: dict, reglages) -> list[str]:
    return [
        f"interdit : {c} = {g(v)}, {r['texte']}"
        for c, v in extraire(sortie, r["champ"])
        if _norme(v) == str(r["valeur"])
    ]


def _liste_min_reglage(r: dict, sortie: dict, reglages) -> list[str]:
    """Quand l'outil `si_outil` est exigé, la liste `champ` compte au moins le réglage."""
    if not outil_exige(r.get("si_outil"), sortie, reglages):
        return []
    minimum = reglage(reglages, r["reglage"])
    if not _nombre(minimum):
        return []
    trouve = extraire(sortie, r["champ"])
    liste = trouve[0][1] if trouve and isinstance(trouve[0][1], list) else []
    n = len([x for x in liste if not est_vide(x)])
    if n >= minimum:
        return []
    return [
        f"trop peu : {r['champ']} a {n} élément(s), {minimum} exigés ({r['reglage']}, "
        f"outil {r['si_outil']} exigé)"
    ]


def _lignes_max(r: dict, sortie: dict, reglages) -> list[str]:
    """Les textes de `champ` (un texte, ou les textes d'un objet) tiennent en au plus le réglage
    de lignes non vides."""
    maximum = reglage(reglages, r["reglage"])
    bloc = sortie.get(r["champ"])
    textes = list(bloc.values()) if isinstance(bloc, dict) else [bloc]
    lignes = [
        ligne
        for t in textes
        if isinstance(t, str)
        for ligne in t.splitlines()
        if ligne.strip()
    ]
    if not _nombre(maximum) or len(lignes) <= maximum:
        return []
    return [
        f"trop long : {r['nom']} ({r['champ']}) a {len(lignes)} lignes non vides, "
        f"{maximum} au plus ({r['reglage']})"
    ]


def _generateurs_relies(
    r: dict, sortie: dict, reglages, base: Path | None = None
) -> list[str]:
    """HQ-6, HQ-7 : dès qu'un palier exige un minimum de générateurs, chaque option, finaliste et
    passe se relie à la sortie de son générateur (`decision.generateurs`) ; `base`, le dossier de
    la sortie, d'où partent les chemins relatifs. Chaque sortie citée se lit par `jointes.cite`
    (HQ-11, HQ-12)."""
    palier = sortie.get("palier")
    if palier not in PALIERS:
        return []
    exige = _exige_au_palier(r, palier, reglages)
    if not exige or exige < 1:
        return []
    return generateurs.verifier(sortie, base, lire=jointes.cite)


def _niveau_de(sortie: dict) -> str | None:
    niveau = sortie.get("niveau")
    return niveau if niveau in seuils.NIVEAUX else None


def _portes_du_niveau(r: dict, sortie: dict, reglages) -> list[str]:
    """V21-7 : la liste des portes contient chaque porte que le niveau de la fiche exige."""
    from . import contrats  # contrats importe ce module : la lecture est différée

    niveau, portes = _niveau_de(sortie), sortie.get(r["champ"])
    if niveau is None or not isinstance(portes, list):
        return []
    presentes = {_norme(p) for p in portes}
    return [
        f"porte exigée absente : {r['champ']} ne contient pas {p} (niveau {niveau})"
        for p in contrats.portes_exigees(niveau, reglages)
        if p not in presentes
    ]


def _exige_en_fin(r: dict, sortie: dict, reglages) -> list[str]:
    """V21-2, V21-12 : `champ` est exigé quand le niveau est dans `reglage` et, si `reglage_etapes`
    est nommé, quand l'étape `etape` y est."""
    niveaux = reglage(reglages, r["reglage"])
    if _niveau_de(sortie) not in (niveaux or []):
        return []
    if "reglage_etapes" in r and r["etape"] not in (
        reglage(reglages, r["reglage_etapes"]) or []
    ):
        return []
    return (
        [] if not est_vide(sortie.get(r["champ"])) else [f"champ absent : {r['champ']}"]
    )


def _exige_si_porte_reglee(r: dict, sortie: dict, reglages) -> list[str]:
    """V21-11 : `champ` est exigé quand le niveau exige une porte de `reglage`."""
    from . import contrats

    niveau = _niveau_de(sortie)
    if niveau is None or not est_vide(sortie.get(r["champ"])):
        return []
    exigees = set(contrats.portes_exigees(niveau, reglages))
    portes = [p for p in (reglage(reglages, r["reglage"]) or []) if p in exigees]
    if not portes:
        return []
    return [
        f"champ absent : {r['champ']} (porte {', '.join(portes)} exigée au niveau {niveau})"
    ]


def _egal_reglage_si_pose(r: dict, sortie: dict, reglages) -> list[str]:
    """Comme `egal_reglage`, mais sans réglage posé la règle se tait (la valeur ne se juge pas)."""
    attendu = reglage(reglages, r["reglage"])
    if est_vide(attendu):
        return []
    return [
        f"valeur inattendue : {c} = {g(v)}, attendu {g(attendu)} (réglage {r['reglage']})"
        for c, v in extraire(sortie, r["champ"])
        if _norme(v).lower() != _norme(attendu).lower()
    ]


def _different_reglage(r: dict, sortie: dict, reglages) -> list[str]:
    """`champ` diffère du réglage ; sans réglage posé la règle se tait."""
    interdit = reglage(reglages, r["reglage"])
    v = sortie.get(r["champ"])
    if (
        est_vide(interdit)
        or est_vide(v)
        or _norme(v).lower() != _norme(interdit).lower()
    ):
        return []
    return [f"même valeur : {r['champ']} et le réglage {r['reglage']} ({g(v)})"]


def _jour(v: Any) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, str):
        for lecteur in (dt.date.fromisoformat, dt.datetime.fromisoformat):
            try:
                lu = lecteur(v.strip())
            except ValueError:
                continue
            return lu.date() if isinstance(lu, dt.datetime) else lu
    return None


def _hypotheses_non_expirees(r: dict, sortie: dict, reglages) -> list[str]:
    """V21-12 : une hypothèse dont `expire_le` précède `mise_a_jour.le` est refusée."""
    estimation = sortie.get("estimation")
    if not isinstance(estimation, dict):
        return []
    mise = estimation.get("mise_a_jour")
    le = _jour(mise.get("le")) if isinstance(mise, dict) else None
    hypotheses = estimation.get("hypotheses")
    if le is None or not isinstance(hypotheses, list):
        return []
    manques = []
    for i, h in enumerate(hypotheses):
        expire = _jour(h.get("expire_le")) if isinstance(h, dict) else None
        if expire is not None and expire < le:
            manques.append(
                f"hypothèse expirée : estimation.hypotheses[{i}] expire le {expire}, "
                f"avant la mise à jour du {le}"
            )
    return manques


def _descente_reversible(r: dict, sortie: dict, reglages) -> list[str]:
    """V21-9 : une version réversible retenue descend le palier d'un cran (D0 reste D0)."""
    bloc, palier = sortie.get("version_reversible"), sortie.get("palier")
    if not isinstance(bloc, dict) or bloc.get("retenue") is not True:
        return []
    initial = bloc.get("palier_initial")
    if initial not in PALIERS or palier not in PALIERS:
        return []
    attendu = PALIERS[max(PALIERS.index(initial) - 1, 0)]
    if palier == attendu:
        return []
    return [
        f"descente fausse : version_reversible.palier_initial = {g(initial)}, "
        f"palier attendu {g(attendu)} un cran dessous, lu {g(palier)}"
    ]


REGLES: dict[str, Callable[[dict, dict, Any], list[str]]] = {
    "reference": _reference,
    "uniques": _uniques,
    "chaque_cible_servie": _chaque_cible_servie,
    "sans_cycle": _sans_cycle,
    "couvre": _couvre,
    "different": _different,
    "au_moins": _au_moins,
    "interdit_si": _interdit_si,
    "min_selon_palier": _min_selon_palier,
    "sous_seuil_exige": _sous_seuil_exige,
    "egal_reglage": _egal_reglage,
    "si_vide_exige": _si_vide_exige,
    "familles_selon_palier": _familles_selon_palier,
    "couvre_reglage": _couvre_reglage,
    "jamais": _jamais,
    "liste_min_reglage": _liste_min_reglage,
    "lignes_max": _lignes_max,
    "generateurs_relies": _generateurs_relies,
    "portes_du_niveau": _portes_du_niveau,
    "exige_en_fin": _exige_en_fin,
    "exige_si_porte_reglee": _exige_si_porte_reglee,
    "egal_reglage_si_pose": _egal_reglage_si_pose,
    "different_reglage": _different_reglage,
    "hypotheses_non_expirees": _hypotheses_non_expirees,
    "descente_reversible": _descente_reversible,
}
# Les règles qui lisent les fichiers que cite la sortie : elles reçoivent aussi son dossier.
SUR_FICHIERS: dict[str, Callable[[dict, dict, Any, Path | None], list[str]]] = {
    "generateurs_relies": _generateurs_relies,
}


def appliquer(
    regles: list[dict], sortie: dict, reglages: Any, base: Path | None = None
) -> list[str]:
    """Les manques de toutes les règles d'une étape, dans l'ordre du contrat."""
    manques: list[str] = []
    for r in regles:
        if r["type"] in SUR_FICHIERS:
            manques += SUR_FICHIERS[r["type"]](r, sortie, reglages, base)
        else:
            manques += REGLES[r["type"]](r, sortie, reglages)
    return manques
