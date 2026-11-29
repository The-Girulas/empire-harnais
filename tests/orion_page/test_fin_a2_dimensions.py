"""A2, le dimensionnement dans l'hôte simulé : A2-12 (la grille aux quatre largeurs),
A2-13 (le volet, pas la fenêtre), A2-14 (aucune trace globale, le démontage), A2-15 (le thème
de l'app), A2-16 (les réglages), A2-18 (les captures). Spécification :
[source privée]."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import pytest

from .conftest import (
    DEFAUTS,
    LARGEURS,
    TITRE_LONG,
    WIDGETS,
    attr,
    avec_page,
    entier,
    instantane_complet,
    lancer,
    noeuds,
    px,
    racine,
    rendre,
    sans_erreur,
    texte,
    widgets,
)

TOL = 0.5


def vue_a(instantane: dict[str, Any] | None, largeur: int) -> dict[str, Any]:
    return rendre(instantane, largeur)["captures"]["vue"]


def norme(v: Any) -> str:
    return re.sub(r"\s+", "", str(v))


def grille(vue: dict[str, Any]) -> dict[str, Any]:
    """Lit la grille déclarée : colonnes, marge, gouttière, et la place de chaque widget."""
    r = racine(vue)
    c = entier(attr(r, "data-colonnes"))
    m = float(attr(r, "data-marge"))
    g = float(attr(r, "data-gouttiere"))
    largeur = entier(attr(r, "data-largeur"))
    col = (largeur - 2 * m - (c - 1) * g) / c
    places = []
    for w in widgets(vue):
        k = entier(attr(w, "data-colonne"))
        s = entier(attr(w, "data-span"))
        rg = entier(attr(w, "data-rangee"))
        places.append(
            {
                "id": attr(w, "data-widget"),
                "k": k,
                "s": s,
                "r": rg,
                "largeur": s * col + (s - 1) * g,
                "noeud": w,
            }
        )
    return {
        "racine": r,
        "c": c,
        "m": m,
        "g": g,
        "L": largeur,
        "col": col,
        "places": places,
    }


def defauts_de_grille(
    vue: dict[str, Any], L: int, reglages: dict[str, int]
) -> list[str]:
    d: list[str] = []
    G = grille(vue)
    c, m, g, col = G["c"], G["m"], G["g"], G["col"]
    if G["L"] != L:
        d.append(f"data-largeur {G['L']} au lieu du volet {L}")
    if not 8 <= m <= 32:
        d.append(f"marge {m} hors de 8 à 32")
    if not 8 <= g <= 24:
        d.append(f"gouttière {g} hors de 8 à 24")
    if not 1 <= c <= reglages["colonnes_max"]:
        d.append(f"{c} colonnes hors de 1 à {reglages['colonnes_max']}")
    if c > 1 and col + TOL < reglages["largeur_min"]:
        d.append(f"colonne de {col:.1f} sous largeur_min {reglages['largeur_min']}")
    if c < reglages["colonnes_max"]:
        plus = (L - 2 * m - c * g) / (c + 1)
        if plus + TOL >= reglages["largeur_min"]:
            d.append(f"colonne gâchée : {c + 1} colonnes de {plus:.1f} tiendraient")
    style = G["racine"].get("p", {}).get("style") or {}
    if style.get("display") != "grid":
        d.append("la racine n'est pas une grille (style.display)")
    if not norme(style.get("gridTemplateColumns", "")).startswith(f"repeat({c},"):
        d.append(
            f"gridTemplateColumns {style.get('gridTemplateColumns')!r} ne donne pas {c} colonnes"
        )
    rangees: dict[int, list[dict[str, Any]]] = {}
    for p in G["places"]:
        if p["k"] < 0 or p["s"] < 1 or p["k"] + p["s"] > c:
            d.append(
                f"{p['id']} hors de la grille (colonne {p['k']}, span {p['s']}, {c} colonnes)"
            )
        st = p["noeud"].get("p", {}).get("style") or {}
        if norme(st.get("gridColumn", "")) != f"{p['k'] + 1}/span{p['s']}":
            d.append(
                f"{p['id']} : gridColumn {st.get('gridColumn')!r} ne dit pas sa place"
            )
        if norme(st.get("gridRow", "")) != str(p["r"] + 1):
            d.append(f"{p['id']} : gridRow {st.get('gridRow')!r} ne dit pas sa rangée")
        h = px(st.get("height"))
        if h is not None:
            d.append(f"{p['id']} : hauteur gravée en pixels ({h})")
        rangees.setdefault(p["r"], []).append(p)
    nums = sorted(rangees)
    if nums != list(range(len(nums))):
        d.append(f"rangées non contiguës : {nums}")
    if rangees.get(0) and [p["id"] for p in rangees[0]] != ["effet"]:
        d.append("la rangée 0 n'est pas l'effet seul")
    for p in rangees.get(0, []):
        if p["id"] == "effet" and (p["k"], p["s"]) != (0, c):
            d.append("l'effet ne couvre pas toute la largeur")
    for r, ps in rangees.items():
        occupe: set[int] = set()
        for p in ps:
            cases = set(range(p["k"], p["k"] + p["s"]))
            if occupe & cases:
                d.append(f"chevauchement sur la rangée {r} ({p['id']})")
            occupe |= cases
        if 0 < r < nums[-1] and len(occupe) != c:
            d.append(f"trou dans la rangée {r} : {len(occupe)} cases sur {c}")
    ordre = [(p["r"], p["k"]) for p in G["places"]]
    if ordre != sorted(ordre):
        d.append("l'ordre du document n'est pas l'ordre visuel")
    d += largeurs_fixes(G)
    return d


def largeurs_fixes(G: dict[str, Any]) -> list[str]:
    d: list[str] = []
    for p in G["places"]:
        plafond = p["largeur"] + TOL
        for n in noeuds(p["noeud"]):
            st = n.get("p", {}).get("style") or {}
            for cle in ("width", "minWidth", "flexBasis"):
                v = px(st.get(cle))
                if v is not None and v > plafond:
                    d.append(
                        f"{p['id']} : {n['t']} {cle}={v} dépasse le widget ({p['largeur']:.0f})"
                    )
            if n["t"] == "svg":
                v = px(n.get("p", {}).get("width"))
                if v is not None and v > plafond:
                    d.append(
                        f"{p['id']} : svg de {v} dans un widget de {p['largeur']:.0f}"
                    )
            classes = str(n.get("p", {}).get("className") or "")
            for m_ in re.finditer(
                r"(?<![\w-])(?:min-)?(?:w|basis)-\[(\d+(?:\.\d+)?)px\]", classes
            ):
                if float(m_.group(1)) > plafond:
                    d.append(f"{p['id']} : classe {m_.group(0)} dépasse le widget")
            for m_ in re.finditer(r"(?<![\w-])(?:min-)?w-(\d+)(?![\w\[/.-])", classes):
                if int(m_.group(1)) * 4 > plafond:
                    d.append(f"{p['id']} : classe {m_.group(0)} dépasse le widget")
    return d


def tous_les_styles(vue: dict[str, Any]):
    for n in noeuds(vue["arbre"]):
        st = n.get("p", {}).get("style") or {}
        yield n, st, str(n.get("p", {}).get("className") or "")


# A2-12, la grille aux quatre largeurs.


@pytest.mark.parametrize("L", LARGEURS)
def test_a2_12_la_grille_sans_defaut(L: int) -> None:
    d = defauts_de_grille(vue_a(instantane_complet(), L), L, DEFAUTS)
    assert not d, f"largeur {L} : " + " ; ".join(d)


def test_a2_12_une_colonne_a_390() -> None:
    G = grille(vue_a(instantane_complet(), 390))
    assert G["c"] == 1
    assert all(p["s"] == 1 for p in G["places"])


def test_a2_12_les_colonnes_croissent_avec_le_volet() -> None:
    cs = [grille(vue_a(instantane_complet(), L))["c"] for L in sorted(LARGEURS)]
    assert cs == sorted(cs), cs
    assert cs[-1] > cs[0], cs


@pytest.mark.parametrize("L", LARGEURS)
def test_a2_12_aucune_unite_de_fenetre_ni_position_fixe(L: int) -> None:
    v = vue_a(instantane_complet(), L)
    for n, st, classes in tous_les_styles(v):
        assert st.get("position") != "fixed", n["t"]
        for cle, val in st.items():
            assert not re.search(r"\d(vh|vw|dvh|svh|lvh|vmin|vmax)\b", str(val)), (
                n["t"],
                cle,
                val,
            )
        for jeton in ("fixed", "h-screen", "w-screen", "min-h-screen", "max-h-screen"):
            assert jeton not in classes.split(), (n["t"], jeton)


@pytest.mark.parametrize("L", (1024, 390))
def test_a2_12_un_titre_long_se_coupe(L: int) -> None:
    v = vue_a(instantane_complet(), L)
    G = grille(v)
    cartes = next(p["noeud"] for p in G["places"] if p["id"] == "cartes")

    def chemin_vers(n: dict[str, Any], pile: list[dict[str, Any]]):
        if any(isinstance(x, str) and TITRE_LONG in x for x in n.get("e", [])):
            return pile + [n]
        for x in n.get("e", []):
            if isinstance(x, dict):
                r = chemin_vers(x, pile + [n])
                if r:
                    return r
        return None

    pile = chemin_vers(cartes, [])
    assert pile, "le titre long n'est pas rendu comme texte dans le widget des cartes"
    ok = False
    for n in pile:
        st = n.get("p", {}).get("style") or {}
        classes = str(n.get("p", {}).get("className") or "").split()
        if st.get("overflowWrap") in ("anywhere", "break-word") or st.get(
            "wordBreak"
        ) in ("break-word", "break-all"):
            ok = True
        if any(
            c in ("break-words", "break-all", "truncate") or c.startswith("line-clamp-")
            for c in classes
        ):
            ok = True
        if st.get("textOverflow") == "ellipsis" and st.get("overflow") == "hidden":
            ok = True
    assert ok, "le titre long sans espace n'a ni coupure ni ellipse : il déborde"


# A2-13, le volet, pas la fenêtre.


def test_a2_13_la_largeur_mesuree_est_celle_du_volet() -> None:
    for L in LARGEURS:
        G = grille(vue_a(instantane_complet(), L))
        assert G["L"] == L, (L, G["L"])


def test_a2_13_le_volet_qui_change_change_la_grille() -> None:
    sortie = lancer(
        instantane_complet(),
        [
            {"faire": "monter", "largeur": 1440},
            {"faire": "capturer", "nom": "large"},
            {"faire": "largeur", "valeur": 390},
            {"faire": "capturer", "nom": "etroit"},
            {"faire": "largeur", "valeur": 1024},
            {"faire": "capturer", "nom": "moyen"},
        ],
    )
    sans_erreur(sortie)
    for nom, L in (("large", 1440), ("etroit", 390), ("moyen", 1024)):
        d = defauts_de_grille(sortie["captures"][nom], L, DEFAUTS)
        assert not d, f"{nom} ({L}) : " + " ; ".join(d)
    assert grille(sortie["captures"]["etroit"])["c"] == 1


def test_a2_13_un_second_montage_repart_de_zero() -> None:
    sortie = lancer(
        instantane_complet(),
        [
            {"faire": "monter", "largeur": 1440},
            {"faire": "capturer", "nom": "premier"},
            {"faire": "demonter"},
            {"faire": "monter", "largeur": 390},
            {"faire": "capturer", "nom": "second"},
        ],
    )
    sans_erreur(sortie)
    d = defauts_de_grille(sortie["captures"]["second"], 390, DEFAUTS)
    assert not d, "second montage : " + " ; ".join(d)
    seul = vue_a(instantane_complet(), 390)
    place = lambda v: [
        (
            attr(w, "data-widget"),
            attr(w, "data-colonne"),
            attr(w, "data-span"),
            attr(w, "data-rangee"),
        )
        for w in widgets(v)
    ]  # noqa: E731
    assert place(sortie["captures"]["second"]) == place(seul)


# A2-14, aucune trace globale, le démontage.


def test_a2_14_le_demontage_ne_laisse_rien() -> None:
    sortie = lancer(
        instantane_complet(),
        [
            {"faire": "monter", "largeur": 1440},
            {"faire": "largeur", "valeur": 390},
            {"faire": "demonter"},
        ],
    )
    sans_erreur(sortie)
    assert sortie["observateurs"]["observes"] >= 1, (
        "la page ne mesure pas son volet (aucun ResizeObserver)"
    )
    fin = sortie["demontages"][-1]
    assert fin["observations_actives"] == 0, (
        f"ResizeObserver encore actif après le démontage : {fin}"
    )
    assert fin["ecouteurs_fenetre"] == 0 and fin["ecouteurs_document"] == 0, fin
    assert (
        sortie["document"]["ajouts_head"] == 0
        and sortie["document"]["ajouts_body"] == 0
    )
    assert not [
        t
        for t in sortie["document"]["crees"]
        if t.lower() in ("style", "script", "link", "iframe")
    ]


@pytest.mark.parametrize("L", (1440, 390))
def test_a2_14_aucun_element_global_dans_l_arbre(L: int) -> None:
    v = vue_a(instantane_complet(), L)
    for n in noeuds(v["arbre"]):
        assert n["t"] not in (
            "style",
            "script",
            "link",
            "iframe",
            "html",
            "body",
            "head",
        ), n["t"]


# A2-15, le thème de l'app.

COULEUR = re.compile(r"(?<![\w-])#[0-9a-fA-F]{3,8}\b|\b(rgba?|hsla?|oklch|oklab)\s*\(")


@pytest.mark.parametrize("L", (1440, 390))
def test_a2_15_aucune_couleur_en_dur(L: int) -> None:
    v = vue_a(instantane_complet(), L)
    for n in noeuds(v["arbre"]):
        for cle, val in n.get("p", {}).items():
            if cle == "style" and isinstance(val, dict):
                for k, x in val.items():
                    assert not COULEUR.search(str(x)), (n["t"], k, x)
            elif cle in (
                "fill",
                "stroke",
                "stopColor",
                "stop-color",
                "color",
            ) and isinstance(val, str):
                assert not COULEUR.search(val), (n["t"], cle, val)


def test_a2_15_aucune_animation_sans_fin() -> None:
    v = vue_a(instantane_complet(), 1440)
    for n, st, classes in tous_les_styles(v):
        assert "infinite" not in str(st.get("animation", "")), n["t"]
        assert str(st.get("animationIterationCount", "")) != "infinite", n["t"]
        for jeton in (
            "animate-spin",
            "animate-pulse",
            "animate-ping",
            "animate-bounce",
        ):
            assert jeton not in classes.split(), (n["t"], jeton)


# A2-16, les réglages.


def test_a2_16_largeur_min_a_deux_valeurs() -> None:
    a = grille(vue_a(avec_page({"largeur_min": 300}), 1024))
    b = grille(vue_a(avec_page({"largeur_min": 480}), 1024))
    assert b["c"] < a["c"], (a["c"], b["c"])
    for inst, reg in (
        (avec_page({"largeur_min": 480}), {**DEFAUTS, "largeur_min": 480}),
    ):
        d = defauts_de_grille(vue_a(inst, 1024), 1024, reg)
        assert not d, " ; ".join(d)


def test_a2_16_colonnes_max_a_deux_valeurs() -> None:
    a = grille(vue_a(avec_page({}), 1440))
    b = grille(vue_a(avec_page({"colonnes_max": 2}), 1440))
    assert b["c"] == 2 and a["c"] > 2, (a["c"], b["c"])
    d = defauts_de_grille(
        vue_a(avec_page({"colonnes_max": 2}), 1440),
        1440,
        {**DEFAUTS, "colonnes_max": 2},
    )
    assert not d, " ; ".join(d)


def test_a2_16_un_reglage_illisible_vaut_son_defaut() -> None:
    page = {
        "largeur_min": "large",
        "colonnes_max": 0,
        "perimee_apres_s": -5,
        "rafraichir_s": None,
    }
    v = vue_a(avec_page(page), 1440)
    d = defauts_de_grille(v, 1440, DEFAUTS)
    assert not d, " ; ".join(d)
    assert grille(v)["c"] == grille(vue_a(instantane_complet(), 1440))["c"]


# A2-18, les captures dans l'hôte simulé.


def dessiner(vue: dict[str, Any], L: int) -> str:
    G = grille(vue)
    rangs = max(p["r"] for p in G["places"]) + 1
    haut = 40 + rangs * 140
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{L}" height="{haut}" viewBox="0 0 {L} {haut}">',
        f'<rect x="0" y="0" width="{L}" height="{haut}" fill="none" stroke="black"/>',
    ]
    for p in G["places"]:
        x = G["m"] + p["k"] * (G["col"] + G["g"])
        y = 20 + p["r"] * 140
        etiquette = (
            texte(p["noeud"])[:40]
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        parts.append(
            f'<rect x="{x:.1f}" y="{y}" width="{p["largeur"]:.1f}" height="120" fill="none" stroke="black"/>'
        )
        parts.append(
            f'<text x="{x + 6:.1f}" y="{y + 18}" font-size="12">{p["id"]} : {etiquette}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def test_a2_18_les_captures_aux_quatre_largeurs(tmp_path: Path) -> None:
    dossier = Path(os.environ.get("EMPIRE_A2_CAPTURES") or tmp_path)
    dossier.mkdir(parents=True, exist_ok=True)
    for L in LARGEURS:
        v = vue_a(instantane_complet(), L)
        assert not defauts_de_grille(v, L, DEFAUTS)
        (dossier / f"orion-{L}.svg").write_text(dessiner(v, L), encoding="utf-8")
        (dossier / f"orion-{L}.json").write_text(
            json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        G = grille(v)
        for p in G["places"]:
            x = G["m"] + p["k"] * (G["col"] + G["g"])
            assert x >= 0 and x + p["largeur"] <= L + TOL, (L, p["id"])
    assert sorted(f.name for f in dossier.glob("orion-*.svg")) == sorted(
        f"orion-{L}.svg" for L in LARGEURS
    )
    assert set(WIDGETS) == {
        attr(w, "data-widget") for w in widgets(vue_a(instantane_complet(), 1440))
    }
