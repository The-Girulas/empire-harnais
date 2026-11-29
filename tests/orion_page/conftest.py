"""A2, orion, la page : le montage des tests d'acceptation.

Spécification : [source privée].
La page du soldat est `plugins/orion/desktop/plugin.js`. Elle se juge dans l'hôte simulé
(`hote_simule.mjs`, lancé par node) : SDK, React et react/jsx-runtime simulés, fenêtre de
2560 de large, volet de la largeur demandée, temps figé. Le soldat ne récrit ni ce fichier
ni les modules `*_simule.mjs`.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
PLUGIN = RACINE / "plugins" / "orion" / "desktop" / "plugin.js"
HOTE = ICI / "hote_simule.mjs"

LARGEURS = (1440, 1280, 1024, 390)
WIDGETS = (
    "effet",
    "attente",
    "quetes",
    "cartes",
    "travail",
    "pulse",
    "armurerie",
    "personnel",
)
DEFAUTS = {
    "largeur_min": 300,
    "colonnes_max": 4,
    "perimee_apres_s": 900,
    "rafraichir_s": 60,
}
RANG = {"ok": 0, "perimee": 1, "coupee": 2}
MAINTENANT = datetime(2026, 11, 18, 10, 0, 0, tzinfo=timezone.utc)
PRINCIPAL = "Octavia"
SENTINELLE = "SENTINELLE-PERSO"
TITRE_PIEGE = '<img src=x onerror="alert(1)">'
TITRE_LONG = "Ultra" + "a" * 280


def iso(dt: datetime) -> str:
    return dt.isoformat()


def il_y_a(secondes: int) -> str:
    return iso(MAINTENANT - timedelta(seconds=secondes))


def instantane_complet() -> dict[str, Any]:
    """L'instantané de référence : huit sections, six sources, des chiffres distincts,
    une fuite simulée du registre personnel, un titre piège et un titre long sans espace."""
    sources = {
        "flux": {"libelle": "Flux", "statut": "ok", "lu_a": il_y_a(30), "erreur": None},
        "tableau": {
            "libelle": "Tableau",
            "statut": "ok",
            "lu_a": il_y_a(120),
            "erreur": None,
        },
        "costtrack": {
            "libelle": "Coûts",
            "statut": "ok",
            "lu_a": il_y_a(300),
            "erreur": None,
        },
        "pulse": {
            "libelle": "Pulse",
            "statut": "ok",
            "lu_a": il_y_a(420),
            "erreur": None,
        },
        "armurerie": {
            "libelle": "Armurerie",
            "statut": "perimee",
            "lu_a": il_y_a(7200),
            "erreur": None,
        },
        "personnel": {
            "libelle": "Registre personnel",
            "statut": "ok",
            "lu_a": il_y_a(60),
            "erreur": None,
        },
    }
    agents = [
        {
            "profil": "poste",
            "cartes": 6,
            "tokens_entree": 1234567,
            "tokens_sortie": 89012,
            "cout_usd": 12.5,
        },
        {
            "profil": "juriste",
            "cartes": 3,
            "tokens_entree": 456789,
            "tokens_sortie": 23456,
            "cout_usd": 3.07,
        },
    ]
    sections = {
        "effet": {
            "sources": ["flux"],
            "donnees": {
                "parcours_verifies": 7,
                "verdicts": 4,
                "elements_verifies": 13,
                "cout_par_element_usd": 0.37,
                "burnup": [
                    {"jour": "2026-11-14", "verifies": 2, "prevus": 9},
                    {"jour": "2026-11-15", "verifies": 5, "prevus": 9},
                    {"jour": "2026-11-16", "verifies": 8, "prevus": 10},
                    {"jour": "2026-11-17", "verifies": 13, "prevus": 10},
                ],
            },
        },
        "attente": {
            "sources": ["tableau"],
            "donnees": {
                "total": 3,
                "elements": [
                    {
                        "id": "a1",
                        "nature": "fiche",
                        "titre": "Fiche C2 du relais",
                        "limite": il_y_a(-7200),
                    },
                    {
                        "id": "a2",
                        "nature": "needs_input",
                        "titre": "Carte en attente de choix",
                        "limite": None,
                    },
                    {
                        "id": "a3",
                        "nature": "porte",
                        "titre": "Porte P3 de la campagne",
                        "limite": None,
                    },
                ],
            },
        },
        "quetes": {
            "sources": ["tableau"],
            "donnees": {
                "elements": [
                    {
                        "id": "q1",
                        "nature": "quete",
                        "titre": "Quête du relevé",
                        "cartes_ouvertes": 5,
                        "cartes_finies": 11,
                    },
                    {
                        "id": "c1",
                        "nature": "campagne",
                        "titre": TITRE_PIEGE,
                        "cartes_ouvertes": 2,
                        "cartes_finies": 19,
                    },
                    {
                        "id": "p1",
                        "nature": "projet",
                        "titre": "Projet du verger",
                        "cartes_ouvertes": 8,
                        "cartes_finies": 0,
                    },
                ]
            },
        },
        "cartes": {
            "sources": ["tableau"],
            "donnees": {
                "total": 3,
                "elements": [
                    {
                        "id": "t_1",
                        "titre": "Carte de la balance",
                        "statut": "running",
                        "porte": {
                            "nom": "porte-recette",
                            "manque": "deux lignes de recette",
                        },
                    },
                    {
                        "id": "t_2",
                        "titre": TITRE_LONG,
                        "statut": "blocked",
                        "porte": {"nom": "porte-socle", "manque": "socle rouge"},
                    },
                    {
                        "id": "t_3",
                        "titre": "Carte sans porte",
                        "statut": "todo",
                        "porte": None,
                    },
                ],
            },
        },
        "travail": {
            "sources": ["flux", "costtrack"],
            "donnees": {
                "agents": agents,
                "total": {
                    "tokens_entree": 1691356,
                    "tokens_sortie": 112468,
                    "cout_usd": 15.57,
                },
            },
        },
        "pulse": {
            "sources": ["pulse"],
            "donnees": {"routines": 21, "actives": 17, "en_echec": 2},
        },
        "armurerie": {
            "sources": ["armurerie"],
            "donnees": {"outils": 48, "skills": 36},
        },
        "personnel": {
            "sources": ["personnel"],
            "donnees": {
                "compte": 2,
                "fiches": [
                    {"titre": SENTINELLE + "-TITRE", "texte": SENTINELLE + "-TEXTE"}
                ],
                "detail": SENTINELLE + "-DETAIL",
            },
        },
    }
    return {
        "version": 1,
        "genere_a": il_y_a(10),
        "principal": PRINCIPAL,
        "page": {},
        "sources": sources,
        "sections": sections,
    }


CHIFFRES_ATTENDUS = (
    "effet.parcours_verifies",
    "effet.verdicts",
    "effet.elements_verifies",
    "effet.cout_par_element_usd",
    "attente.total",
    "quetes.elements.0.cartes_ouvertes",
    "quetes.elements.0.cartes_finies",
    "quetes.elements.1.cartes_ouvertes",
    "quetes.elements.1.cartes_finies",
    "quetes.elements.2.cartes_ouvertes",
    "quetes.elements.2.cartes_finies",
    "cartes.total",
    "travail.agents.0.tokens_entree",
    "travail.agents.0.tokens_sortie",
    "travail.agents.0.cout_usd",
    "travail.agents.1.tokens_entree",
    "travail.agents.1.tokens_sortie",
    "travail.agents.1.cout_usd",
    "travail.total.tokens_entree",
    "travail.total.tokens_sortie",
    "travail.total.cout_usd",
    "pulse.routines",
    "pulse.actives",
    "pulse.en_echec",
    "armurerie.outils",
    "armurerie.skills",
    "personnel.compte",
)


# Le lancement de l'hôte.


def node_bin() -> str:
    chemin = os.environ.get("EMPIRE_NODE") or shutil.which("node")
    if not chemin:
        pytest.skip(
            "node not on PATH (or EMPIRE_NODE): the simulated host cannot run"
        )
    return chemin


def exiger_plugin() -> None:
    if not PLUGIN.is_file():
        pytest.fail(f"page absente : {PLUGIN} (A2 n'est pas encore construit)")


_CACHE: dict[str, dict[str, Any]] = {}


def lancer(
    instantane: dict[str, Any] | None,
    actions: list[dict[str, Any]],
    echec_rest: bool = False,
) -> dict[str, Any]:
    """Lance l'hôte simulé sur un scénario et rend sa sortie (mise en cache par scénario)."""
    exiger_plugin()
    scenario = {
        "plugin": str(PLUGIN),
        "maintenant": iso(MAINTENANT),
        "instantane": instantane,
        "echec_rest": echec_rest,
        "actions": actions,
    }
    cle = json.dumps(scenario, sort_keys=True, ensure_ascii=False)
    if cle in _CACHE:
        return _CACHE[cle]
    fini = subprocess.run(
        [node_bin(), str(HOTE)],
        input=cle,
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(ICI),
    )
    if fini.returncode != 0:
        pytest.fail(
            f"l'hôte simulé a échoué (code {fini.returncode}) : {fini.stderr[-3000:]}"
        )
    try:
        sortie = json.loads(fini.stdout)
    except json.JSONDecodeError:
        pytest.fail(
            f"sortie illisible de l'hôte simulé : {fini.stdout[-2000:]} {fini.stderr[-2000:]}"
        )
    _CACHE[cle] = sortie
    return sortie


def rendre(
    instantane: dict[str, Any] | None, largeur: int, echec_rest: bool = False
) -> dict[str, Any]:
    """Monte la page à `largeur`, la capture sous le nom « vue » ; échoue sur une erreur."""
    sortie = lancer(
        instantane,
        [{"faire": "monter", "largeur": largeur}, {"faire": "capturer", "nom": "vue"}],
        echec_rest,
    )
    sans_erreur(sortie)
    vue = sortie["captures"].get("vue")
    assert vue is not None, "aucune page montée"
    return sortie


def sans_erreur(sortie: dict[str, Any]) -> None:
    assert sortie.get("plugin"), f"le plugin ne se charge pas : {sortie.get('erreurs')}"
    assert not sortie["erreurs"], (
        "erreurs dans l'hôte simulé : " + " | ".join(sortie["erreurs"])[:3000]
    )


def avec_page(page: dict[str, Any]) -> dict[str, Any]:
    inst = instantane_complet()
    inst["page"] = page
    return inst


# La lecture de l'arbre rendu.


def noeuds(arbre: Any) -> Iterator[dict[str, Any]]:
    """Chaque élément natif, en ordre de document, y compris les sous-arbres de props."""
    if isinstance(arbre, list):
        for x in arbre:
            yield from noeuds(x)
    elif isinstance(arbre, dict) and "t" in arbre:
        yield arbre
        for v in arbre.get("p", {}).values():
            if isinstance(v, dict) and "$arbre" in v:
                yield from noeuds(v["$arbre"])
        yield from noeuds(arbre.get("e", []))


PROPS_TEXTE = ("title", "description", "label", "placeholder", "value", "message")


def texte(arbre: Any) -> str:
    """Le texte visible : les enfants texte, et les props de texte des composants du kit."""
    parts: list[str] = []

    def aller(x: Any) -> None:
        if isinstance(x, str):
            parts.append(x)
        elif isinstance(x, list):
            for y in x:
                aller(y)
        elif isinstance(x, dict) and "t" in x:
            for k, v in x.get("p", {}).items():
                if isinstance(v, dict) and "$arbre" in v:
                    aller(v["$arbre"])
                elif (
                    str(x["t"]).startswith("ui:")
                    and k in PROPS_TEXTE
                    and isinstance(v, (str, int, float))
                ):
                    parts.append(str(v))
            aller(x.get("e", []))

    aller(arbre)
    return " ".join(" ".join(parts).replace(" ", " ").replace(" ", " ").split())


def attr(n: dict[str, Any], cle: str) -> Any:
    return n.get("p", {}).get(cle)


def racine(vue: dict[str, Any]) -> dict[str, Any]:
    trouves = [n for n in noeuds(vue["arbre"]) if attr(n, "data-orion") == "page"]
    assert len(trouves) == 1, (
        f"il faut un seul élément data-orion=page, trouvés : {len(trouves)}"
    )
    return trouves[0]


def widgets(vue: dict[str, Any]) -> list[dict[str, Any]]:
    return [n for n in noeuds(vue["arbre"]) if attr(n, "data-widget") is not None]


def widget(vue: dict[str, Any], ident: str) -> dict[str, Any]:
    trouves = [n for n in widgets(vue) if attr(n, "data-widget") == ident]
    assert len(trouves) == 1, f"widget {ident} : {len(trouves)} trouvés"
    return trouves[0]


def bandeaux(vue: dict[str, Any]) -> list[dict[str, Any]]:
    return [n for n in noeuds(vue["arbre"]) if attr(n, "data-bandeau") is not None]


def chiffres(arbre: Any) -> list[dict[str, Any]]:
    return [n for n in noeuds(arbre) if attr(n, "data-chiffre") is not None]


def fraicheur(w: dict[str, Any]) -> dict[str, Any]:
    trouves = [n for n in noeuds(w) if attr(n, "data-fraicheur") is not None]
    assert trouves, f"widget {attr(w, 'data-widget')} sans data-fraicheur"
    return trouves[0]


def entier(v: Any) -> int:
    return int(str(v).strip())


def px(v: Any) -> float | None:
    """La valeur en pixels d'un style (nombre, « 12px »), sinon None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*px\s*", v)
        if m:
            return float(m.group(1))
    return None


def resoudre(instantane: dict[str, Any], chemin: str) -> Any:
    parts = chemin.split(".")
    v: Any = instantane["sections"][parts[0]]["donnees"]
    for p in parts[1:]:
        v = v[int(p)] if isinstance(v, list) else v[p]
    return v


def chiffres_attendus(v: Any, chemin: str) -> str:
    if chemin.endswith("_usd") or (isinstance(v, float) and not float(v).is_integer()):
        return re.sub(r"\D", "", f"{float(v):.2f}")
    return re.sub(r"\D", "", str(int(v)))


def age_texte(secondes: int) -> list[str]:
    """Les formes admises du texte de fraîcheur pour un âge."""
    if secondes < 60:
        return ["à l'instant", "à l’instant"]
    if secondes < 3600:
        return [f"{secondes // 60} min"]
    if secondes < 86400:
        return [f"{secondes // 3600} h"]
    return [f"{secondes // 86400} j"]


def statut_attendu(
    inst: dict[str, Any], ident: str, perimee_apres: int
) -> tuple[str, int | None]:
    srcs = [inst["sources"][s] for s in inst["sections"][ident]["sources"]]
    pire = max(srcs, key=lambda s: RANG[s["statut"]])["statut"]
    lus = [s["lu_a"] for s in srcs if s["lu_a"]]
    age = None
    if lus and len(lus) == len(srcs):
        plus_vieux = min(datetime.fromisoformat(x) for x in lus)
        age = int((MAINTENANT - plus_vieux).total_seconds())
    if pire == "ok" and age is not None and age > perimee_apres:
        pire = "perimee"
    return pire, age


@pytest.fixture
def complet() -> dict[str, Any]:
    return copy.deepcopy(instantane_complet())
