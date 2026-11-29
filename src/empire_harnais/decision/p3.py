"""Le classement d'une décision et la porte P3 de ses neuf contrôles (A5-1, A5-11).

La porte juge le dossier P3 d'une fiche D2 ou D3 et rend « ouverte » ou « fermée », avec le nom
de chaque contrôle manquant, dans l'ordre de `CONTROLES_P3`. Sous D2, elle rend « non jugée
sous D2 », sans refus. Ouverte, elle relève l'empreinte SHA-256 de la fiche et son heure : la
fiche est écrite avant le résultat (A5-2). Source : [source privée] de la
campagne ; [source privée]. Chaque réglage se lit par son nom pointé entier.

HQ-7 (R03, R67) : dès que le palier exige un minimum de générateurs (`decision.options_min`, clé
`generateurs`), la fiche se relie aux sorties de ses générateurs (`decision.generateurs`) ; un
lien rompu ferme la porte, chaque fautif nommé dans `motifs`, à côté des neuf contrôles. Les
chemins relatifs partent de `base`, le dossier de la fiche.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from empire_harnais import config

from . import generateurs
from .durees import duree, iso, lire_iso, maintenant

Horloge = Callable[[], datetime]

# Les neuf contrôles, dans l'ordre d'A5-1 : ce sont les noms que rend la porte.
CONTROLES_P3 = (
    "couverture",
    "table",
    "vue de l'extérieur",
    "pré-mortem",
    "mémoire de dissidence",
    "considérer l'inverse",
    "audit",
    "critères d'arrêt",
    "refroidissement D3",
)

# Les champs de premier niveau de la fiche que lit le module ; chacun figure au gabarit du skill
# `decision` (A5-10). L'empreinte, elle, couvre la fiche entière.
CHAMPS_FICHE = frozenset(
    {
        "id",
        "palier",
        "proposant",
        "generateurs",
        "options",
        "option_en_tete",
        "objectifs_passes",
        "stimuli",
        "passes",
        "generation_debut",
        "archetypes_examines",
        "finalistes",
        "table",
        "probabilites_credibles",
        "scenarios",
        "estimation",
        "vue_exterieure",
        "premortem",
        "dissidence",
        "raisons_contraires",
        "audit",
        "criteres_arret",
        "signaux",
        "p3_le",
        "decision_le",
    }
)

SORTS = ("traitée", "surveillée", "acceptée")
PALIERS_JUGES = ("D2", "D3")
PALIERS_SOUS_D2 = ("D0", "D1")


# ---------------------------------------------------------------- lectures prudentes


def texte(x: Any) -> str:
    """Un texte sans blancs de bord ; vide pour tout ce qui n'est pas un texte."""
    return x.strip() if isinstance(x, str) else ""


def nom(x: Any) -> str:
    """Un nom comparé sans casse ni blancs de bord."""
    return texte(x).casefold()


def liste(x: Any) -> list:
    return x if isinstance(x, list) else []


def table(x: Any) -> dict:
    return x if isinstance(x, dict) else {}


def nombre(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def rempli(x: Any) -> bool:
    """Un élément écrit : un texte non vide, une table ou une liste non vides."""
    if isinstance(x, str):
        return bool(x.strip())
    if isinstance(x, (dict, list)):
        return bool(x)
    return x is not None


def dans(n: Any, intervalle: dict) -> bool:
    """`n` dans un `$defs` `intervalle` ; une borne nulle ne borne pas."""
    if not nombre(n):
        return False
    bas, haut = intervalle.get("min"), intervalle.get("max")
    return (bas is None or n >= bas) and (haut is None or n <= haut)


def empreinte(fiche: dict[str, Any]) -> str:
    """Le SHA-256 de la fiche entière, en JSON canonique (clés triées), hexadécimal minuscule."""
    canonique = json.dumps(
        fiche, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str
    )
    return hashlib.sha256(canonique.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- classement et cadrage


def classer(enjeu: str, reversibilite: str, reglages: dict[str, Any]) -> str:
    """Le palier de `decision.grille` pour un enjeu et une réversibilité."""
    grille = config.valeur(reglages, "decision.grille")
    try:
        return grille[enjeu][reversibilite]
    except (KeyError, TypeError):
        raise ValueError(
            f"decision.grille : aucune case pour l'enjeu {enjeu!r} "
            f"et la réversibilité {reversibilite!r}"
        ) from None


def juger_palier(fiche: dict[str, Any], reglages: dict[str, Any]) -> dict[str, Any]:
    """« admis » si le palier de la fiche est dans `decision.paliers`, « refusé » sinon."""
    paliers = liste(config.valeur(reglages, "decision.paliers"))
    palier = fiche.get("palier")
    if isinstance(palier, str) and palier in paliers:
        return {"verdict": "admis", "motifs": []}
    return {
        "verdict": "refusé",
        "motifs": [f"palier inconnu : {palier!r} n'est pas dans decision.paliers"],
    }


def juger_objectifs(fiche: dict[str, Any], reglages: dict[str, Any]) -> dict[str, Any]:
    """Les objectifs listés en au moins `decision.objectifs.passes` passes."""
    exigees = config.valeur(reglages, "decision.objectifs.passes")
    faites = fiche.get("objectifs_passes")
    faites = faites if nombre(faites) else 0
    if faites >= exigees:
        return {"verdict": "acceptés", "motifs": []}
    return {"verdict": "refusés", "motifs": [f"{faites} passes, {exigees} exigées"]}


def arret_generation(
    fiche: dict[str, Any], reglages: dict[str, Any], *, horloge: Horloge
) -> list[str]:
    """Les règles d'arrêt de la génération atteintes : « saturation », « temps imparti »."""
    motifs = []
    n = config.valeur(reglages, "decision.saturation_passes")
    dernieres = liste(fiche.get("passes"))[-n:] if nombre(n) and n > 0 else []
    if (
        dernieres
        and len(dernieres) == n
        and all(isinstance(p, dict) for p in dernieres)
        and all(texte(p.get("origine")) for p in dernieres)
        and len({texte(p.get("origine")) for p in dernieres}) == n
        and all(nombre(p.get("apport")) and p["apport"] == 0 for p in dernieres)
    ):
        motifs.append("saturation")
    temps = table(config.valeur(reglages, "decision.temps"))
    palier = fiche.get("palier")
    borne = table(temps.get(palier)).get("max") if isinstance(palier, str) else None
    debut = lire_iso(fiche.get("generation_debut"))
    if borne is not None and debut is not None:
        if maintenant(horloge) >= debut + duree(borne):
            motifs.append("temps imparti")
    return motifs


# ---------------------------------------------------------------- les neuf contrôles


def _finalistes(fiche: dict[str, Any]) -> list[dict]:
    return [f for f in liste(fiche.get("finalistes")) if isinstance(f, dict)]


def _couverture(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    finalistes = _finalistes(fiche)
    tete = fiche.get("option_en_tete")
    du_tete = {nom(f.get("generateur")) for f in finalistes if f.get("nom") == tete}
    autres = [
        f
        for f in finalistes
        if nom(f.get("generateur")) and nom(f.get("generateur")) not in du_tete
    ]
    mini = config.valeur(reglages, "decision.diversite_finalistes_min")
    diversite = mini <= 0 or (bool(du_tete - {""}) and len(autres) >= mini)
    return (
        any(rempli(s) for s in liste(fiche.get("stimuli")))
        and bool(arret_generation(fiche, reglages, horloge=horloge))
        and dans(len(finalistes), table(config.valeur(reglages, "decision.finalistes")))
        and diversite
        and any(rempli(a) for a in liste(fiche.get("archetypes_examines")))
    )


def _table(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    tableau = table(fiche.get("table"))
    criteres = liste(tableau.get("criteres"))
    parallele = table(config.valeur(reglages, "decision.options_en_parallele"))
    bas = parallele.get("min")
    nb_options = len([o for o in liste(tableau.get("options")) if rempli(o)])
    finalistes = _finalistes(fiche)
    coups = config.valeur(reglages, "decision.second_ordre")
    estimation = table(fiche.get("estimation"))
    agents = estimation.get("agents")
    delphi = not (nombre(agents) and agents > 1) or dans(
        estimation.get("tours_delphi"),
        table(config.valeur(reglages, "decision.delphi_tours")),
    )
    scenarios = fiche.get("probabilites_credibles") is True or dans(
        len(liste(fiche.get("scenarios"))),
        table(config.valeur(reglages, "decision.scenarios")),
    )
    return (
        bool(criteres)
        and all(isinstance(c, dict) and texte(c.get("evaluateur")) for c in criteres)
        and (bas is None or nb_options >= bas)
        and any(rempli(b) for b in liste(tableau.get("bascule")))
        and scenarios
        and bool(finalistes)
        and all(len(liste(f.get("consequences"))) >= coups for f in finalistes)
        and delphi
    )


def _vue_exterieure(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    ecarts = liste(fiche.get("vue_exterieure"))
    return bool(ecarts) and all(
        isinstance(e, dict)
        and "taux_base" in e
        and "estimation" in e
        and (e["estimation"] == e["taux_base"] or bool(texte(e.get("raison"))))
        for e in ecarts
    )


def _premortem(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    premortem = table(fiche.get("premortem"))
    causes = liste(premortem.get("causes"))
    quoi = {texte(table(s).get("quoi")) for s in liste(fiche.get("signaux"))} - {""}

    def tenue(cause: Any) -> bool:
        if not isinstance(cause, dict) or cause.get("sort") not in SORTS:
            return False
        return cause["sort"] != "surveillée" or texte(cause.get("signal")) in quoi

    tete = fiche.get("option_en_tete")
    return (
        rempli(tete)
        and premortem.get("option") == tete
        and bool(causes)
        and all(tenue(c) for c in causes)
    )


def _dissidence(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    memoire = table(fiche.get("dissidence"))
    auteur, proposant = nom(memoire.get("auteur")), nom(fiche.get("proposant"))
    return (
        bool(auteur)
        and bool(proposant)
        and auteur != proposant
        and bool(texte(memoire.get("memoire")))
        and bool(texte(memoire.get("reponse")))
    )


def _inverse(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    raisons = [r for r in liste(fiche.get("raisons_contraires")) if rempli(r)]
    return dans(
        len(raisons), table(config.valeur(reglages, "decision.raisons_contraires"))
    )


def _audit(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    reponses = [q for q in liste(fiche.get("audit")) if texte(table(q).get("reponse"))]
    return len(reponses) >= config.valeur(reglages, "decision.audit_questions")


def _criteres_arret(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    criteres = liste(fiche.get("criteres_arret"))
    return bool(criteres) and all(texte(c) for c in criteres)


def _refroidissement_d3(fiche: dict, reglages: dict, horloge: Horloge) -> bool:
    """Hors D3, compte passé. En D3, une valeur nulle (« à chiffrer ») ne laisse pas passer."""
    if fiche.get("palier") != "D3":
        return True
    delai = config.valeur(reglages, "decision.refroidissement_d3")
    p3_le = lire_iso(fiche.get("p3_le"))
    decision_le = lire_iso(fiche.get("decision_le"))
    lu_le = lire_iso(table(fiche.get("dissidence")).get("lu_le"))
    if delai is None or p3_le is None or decision_le is None or lu_le is None:
        return False
    return decision_le - p3_le >= duree(delai) and lu_le < decision_le


_CONTROLES = dict(
    zip(
        CONTROLES_P3,
        (
            _couverture,
            _table,
            _vue_exterieure,
            _premortem,
            _dissidence,
            _inverse,
            _audit,
            _criteres_arret,
            _refroidissement_d3,
        ),
    )
)


def liens_aux_generateurs(
    fiche: dict[str, Any], reglages: dict[str, Any], base: Path | None = None
) -> list[str]:
    """HQ-7 : les liens rompus entre la fiche et les sorties de ses générateurs, quand son palier
    exige un minimum de générateurs ; vide sinon."""
    options_min = config.valeur(reglages, "decision.options_min", None)
    exige = generateurs.minimum(options_min, fiche.get("palier"))
    return generateurs.verifier(fiche, base) if exige and exige >= 1 else []


def juger_p3(
    fiche: dict[str, Any],
    reglages: dict[str, Any],
    *,
    horloge: Horloge,
    base: Path | None = None,
) -> dict[str, Any]:
    """La porte P3 : « ouverte », « fermée » ou « non jugée sous D2 », et les manquants. `base` :
    le dossier de la fiche, d'où partent les chemins relatifs des sorties (HQ-7)."""
    palier = fiche.get("palier")
    if palier in PALIERS_SOUS_D2:
        return {"verdict": "non jugée sous D2", "manquants": [], "motifs": []}
    admis = juger_palier(fiche, reglages)
    if palier not in PALIERS_JUGES or admis["verdict"] != "admis":
        motifs = admis["motifs"] or [f"palier inconnu : {palier!r}"]
        return {"verdict": "fermée", "manquants": [], "motifs": motifs}
    manquants = [
        nom_controle
        for nom_controle, controle in _CONTROLES.items()
        if not controle(fiche, reglages, horloge)
    ]
    passes = len(CONTROLES_P3) - len(manquants)
    liens = liens_aux_generateurs(fiche, reglages, base)
    if passes < config.valeur(reglages, "decision.p3_controles") or liens:
        return {"verdict": "fermée", "manquants": manquants, "motifs": liens}
    return {
        "verdict": "ouverte",
        "manquants": manquants,
        "motifs": [],
        "empreinte": empreinte(fiche),
        "heure": iso(maintenant(horloge)),
    }
