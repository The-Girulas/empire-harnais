"""A2, la source de la page : A2-1 (le fichier et ses imports), A2-2 (les interdits),
A2-17 (agnostique et propre). Spécification :
[source privée]."""

from __future__ import annotations

import re

import pytest

from .conftest import PLUGIN, exiger_plugin

PERMIS = {"@hermes/plugin-sdk", "react", "react/jsx-runtime"}


def source() -> str:
    exiger_plugin()
    return PLUGIN.read_text(encoding="utf-8")


def sans_commentaires(s: str) -> str:
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    return re.sub(r"(?m)(^|[^:\\])//.*$", r"\1", s)


def test_a2_1_le_fichier_existe() -> None:
    assert PLUGIN.is_file(), f"page absente : {PLUGIN}"


def test_a2_1_seuls_les_trois_modules_permis() -> None:
    s = sans_commentaires(source())
    statiques = re.findall(
        r"""\bimport\s+(?:[\w*{}\s,$]+?\s+from\s+)?['"]([^'"]+)['"]""", s
    )
    exports = re.findall(r"""\bexport\s+[\w*{}\s,$]+?\s+from\s+['"]([^'"]+)['"]""", s)
    assert statiques, "aucun import : la page doit importer la SDK"
    hors = sorted(set(statiques + exports) - PERMIS)
    assert not hors, f"imports hors des trois permis : {hors}"
    assert not re.search(r"\bimport\s*\(", s), "import dynamique interdit"
    assert not re.search(r"\brequire\s*\(", s), (
        "require interdit dans un module ESM du Desktop"
    )


def test_a2_1_export_par_defaut() -> None:
    s = sans_commentaires(source())
    assert re.search(r"\bexport\s+default\b", s), "aucun export par défaut"


INTERDITS = [
    (r"\binnerHTML\b", "innerHTML"),
    (r"\bouterHTML\b", "outerHTML"),
    (r"\binsertAdjacentHTML\b", "insertAdjacentHTML"),
    (r"\bdangerouslySetInnerHTML\b", "dangerouslySetInnerHTML"),
    (r"\bdocument\s*\.\s*write", "document.write"),
    (r"\bdocument\s*\.\s*(head|body)\b", "document.head ou document.body"),
    (r"\badoptedStyleSheets\b", "adoptedStyleSheets"),
    (
        r"""createElement\s*\(\s*['"](style|script|link|iframe)['"]""",
        "élément style, script, link ou iframe",
    ),
    (
        r"""\bjsxs?\s*\(\s*['"](style|script|link|iframe)['"]""",
        "élément style, script, link ou iframe",
    ),
    (r"@media\b", "@media"),
    (r"@container\b", "@container"),
    (r"\bmatchMedia\b", "matchMedia"),
    (r"\b(inner|outer)(Width|Height)\b", "taille de la fenêtre"),
    (r"\bstate\s*\.\s*viewport\b", "host.state.viewport"),
    (r"\bscreen\s*\.\s*(width|height|availWidth)\b", "taille de l'écran"),
    (r"""position\s*:\s*['"]?fixed""", "position fixed"),
    (r"\b\d+(\.\d+)?(vh|vw|dvh|svh|lvh|vmin|vmax)\b", "unité de fenêtre (vh, vw)"),
    (r"\b(localStorage|sessionStorage|indexedDB)\b", "stockage du navigateur"),
    (r"\bfetch\s*\(", "fetch"),
    (r"\bXMLHttpRequest\b", "XMLHttpRequest"),
    (r"\bnew\s+(WebSocket|EventSource|Worker)\b", "connexion hors de ctx"),
    (
        r"(?<![\w.])(window\s*\.\s*)?set(Interval|Timeout)\s*\(",
        "minuteur global hors de ctx",
    ),
    (r"\bwindow\s*\.\s*set(Interval|Timeout)\b", "minuteur global hors de ctx"),
    (r"\beval\s*\(", "eval"),
    (r"\bnew\s+Function\b", "new Function"),
    (r"\bhermesDesktop\b", "pont natif window.hermesDesktop"),
]


@pytest.mark.parametrize("motif,nom", INTERDITS, ids=[n for _, n in INTERDITS])
def test_a2_2_les_interdits_de_la_source(motif: str, nom: str) -> None:
    s = sans_commentaires(source())
    trouve = re.search(motif, s)
    assert not trouve, f"interdit dans la page : {nom} ({trouve.group(0)!r})"


def test_a2_17_agnostique() -> None:
    s = source()
    for mot in (
        "Le Monarque",
        "Amadeus",
        "/Users/",
        "~/Carnet",
        "~/empire",
        "pegase",
        "pegase",
        "100.72.",
    ):
        assert mot.lower() not in s.lower(), f"la page nomme {mot!r}"


def test_a2_17_aucun_tiret_long() -> None:
    s = source()
    for tiret in (chr(0x2014), chr(0x2013)):
        assert tiret not in s, f"tiret interdit U+{ord(tiret):04X} dans la page"


def test_a2_17_aucune_couleur_en_dur_dans_la_source() -> None:
    s = sans_commentaires(source())
    trouve = re.search(
        r"""['"`][^'"`\n]*(#[0-9a-fA-F]{3,8}\b|\b(rgba?|hsla?|oklch|oklab)\s*\()""", s
    )
    assert not trouve, (
        f"couleur écrite en dur : {trouve.group(0)!r} ; les variables --ui-* seules"
    )
