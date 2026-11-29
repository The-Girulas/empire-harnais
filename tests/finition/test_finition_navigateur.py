"""Paquet de finition, FIN-1 et FIN-2 : le navigateur d'Amadeus à la demande, l'exécution de code
coupée (décision du Monarque du 19/11, « Navigateur à la demande (Recommandé) »).

Spécification : [source privée].

Faits du code installé de Hermes (/home/exemple/.hermes/hermes-agent), relus le 19/11 :
- toolsets.py:17-22 et :112-116 : l'ensemble `browser` est fait des quatorze outils `browser_*` ;
- tools/tool_search.py:150-162 : un outil du noyau ne se diffère que nommé dans
  `tools.tool_search.defer` ; il passe alors par le pont `tool_search`, `tool_describe`, `tool_call` ;
- hermes_cli/config_defaults.py:2029-2039 : une liste `defer` posée remplace la liste curée ;
- website/docs/user-guide/features/tool-search.md:315-319 : un ensemble coupé ne se charge pas.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
SOUL = RACINE / "profils" / "default" / "SOUL.md"
SKILL = RACINE / "profils" / "default" / "skills" / "empire" / "marechale" / "SKILL.md"

# toolsets.py:17-22 de Hermes installé : les outils de l'ensemble `browser`.
OUTILS_NAVIGATEUR = (
    "browser_navigate", "browser_snapshot", "browser_click", "browser_type",
    "browser_scroll", "browser_back", "browser_press", "browser_get_images",
    "browser_vision", "browser_console", "browser_cdp", "browser_dialog",
    "browser_vault", "browser_exec",
)  # fmt: skip
# hermes_cli/config_defaults.py:2032-2039 : la liste curée, qu'une liste posée remplace.
DIFFERES_PAR_HERMES = (
    "computer_use", "session_search", "image_generate", "todo_list", "process_manage",
    "cronjob_manage", "browser_vault", "drive_preview", "gui_tour", "desktop_preview",
    "annotate_preview", "manage_catalog", "show_tip", "desktop_project", "close_terminal",
    "set_theme", "read_terminal", "read_window_below", "focus_pane",
)  # fmt: skip
INSTANCE = {"principal": {"nom": "Le Monarque", "titre": "le Monarque"}}
NEGATION = re.compile(
    r"\b(pas|ni|jamais|aucune?|sans)\b[^.\n]*exécution de code"
    r"|exécution de code[^.\n]*\bcoupée\b",
    re.IGNORECASE,
)
NAVIGATEUR = re.compile(r"navigateur|browser", re.IGNORECASE)


def _reglages() -> dict:
    return config.charger(EMPIRE)


def _orchestrateur(reglages: dict) -> str:
    return str(
        config.valeur(
            reglages, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
        )
    )


def _poussees() -> dict:
    from empire_harnais.releve.cles_hermes import poussees

    reglages = _reglages()
    return poussees(reglages, _orchestrateur(reglages))


# ---------------------------------------------------------------- FIN-1, la relève


def test_fin_1_l_execution_de_code_reste_coupee_le_navigateur_ne_l_est_plus():
    valeur, _ = _poussees()["agent.disabled_toolsets"]
    assert "code_execution" in valeur
    assert "browser" not in valeur, (
        "un ensemble coupé ne se charge pas à la demande (tool-search.md:315-319)"
    )


def test_fin_1_chaque_outil_du_navigateur_est_differe():
    valeur, source = _poussees().get("tools.tool_search.defer", (None, None))
    assert isinstance(valeur, list), "tools.tool_search.defer n'est pas poussée"
    manquants = [o for o in OUTILS_NAVIGATEUR if o not in valeur]
    assert manquants == [], f"outils du navigateur chargés en permanence : {manquants}"
    assert str(source).startswith("hermes."), "le choix vit dans empire.yaml"


def test_fin_1_la_liste_curee_de_hermes_reste_differee():
    valeur, _ = _poussees().get("tools.tool_search.defer", (None, None))
    assert isinstance(valeur, list), "tools.tool_search.defer n'est pas poussée"
    perdus = [o for o in DIFFERES_PAR_HERMES if o not in valeur]
    assert perdus == [], f"une liste posée remplace la liste curée ; perdus : {perdus}"


def test_fin_1_l_execution_de_code_n_est_pas_differee():
    valeur, _ = _poussees().get("tools.tool_search.defer", (None, None))
    assert isinstance(valeur, list), "tools.tool_search.defer n'est pas poussée"
    assert "execute_code" not in valeur


def test_fin_1_le_pont_n_est_pas_eteint():
    poussees = _poussees()
    if "tools.tool_search.enabled" in poussees:
        valeur, _ = poussees["tools.tool_search.enabled"]
        assert valeur not in ("off", False)


# ---------------------------------------------------------------- FIN-2, la SOUL et la règle


def _bornes(reglages: dict):
    from empire_harnais.marechale import cles, rendu

    valeurs, manques = cles.lire(reglages, cles.CLES_DE_LA_VERIFICATION)
    assert manques == []
    return rendu.bornes(valeurs)


def _rendu() -> str:
    from empire_harnais.marechale import rendu

    resultat = rendu.rendre(_reglages())
    assert resultat.texte is not None, resultat.motifs
    return resultat.texte


def _section_outils(texte: str) -> str:
    from empire_harnais.marechale import soul

    corps = soul.sections(texte).get(soul.OUTILS)
    assert corps is not None, "section « Mes outils » absente"
    return corps


def _textes() -> dict[str, str]:
    return {"livree": SOUL.read_text(encoding="utf-8"), "rendue": _rendu()}


@pytest.mark.parametrize("source", ["livree", "rendue"])
def test_fin_2_aucun_element_permanent_ne_nomme_le_navigateur(source):
    corps = _section_outils(_textes()[source])
    elements = [x for x in corps.splitlines() if x.startswith("- ")]
    assert elements, "aucun ensemble permanent"
    assert [x for x in elements if NAVIGATEUR.search(x)] == []


@pytest.mark.parametrize("source", ["livree", "rendue"])
def test_fin_2_le_navigateur_a_la_demande_est_dit_hors_liste(source):
    corps = _section_outils(_textes()[source])
    lignes = [
        x
        for x in corps.splitlines()
        if not x.startswith("- ")
        and "navigateur" in x.lower()
        and "à la demande" in x.lower()
    ]
    assert lignes, "« Mes outils » ne dit pas le navigateur à la demande, hors liste"


@pytest.mark.parametrize("source", ["livree", "rendue"])
def test_fin_2_l_execution_de_code_est_dite_coupee(source):
    corps = _section_outils(_textes()[source])
    assert NEGATION.search(corps), (
        "« Mes outils » ne dit pas l'exécution de code coupée"
    )


def _sans(texte: str, motif: re.Pattern) -> str:
    return "\n".join(x for x in texte.split("\n") if not motif.search(x))


def test_fin_2_la_regle_refuse_une_soul_muette_sur_le_navigateur():
    from empire_harnais.marechale.soul import motifs_de_refus

    texte, bornes = _rendu(), _bornes(_reglages())
    assert motifs_de_refus(texte, bornes) == []
    motifs = motifs_de_refus(_sans(texte, re.compile("navigateur", re.I)), bornes)
    assert [m for m in motifs if "navigateur" in m.lower()], motifs


def test_fin_2_la_regle_refuse_une_soul_muette_sur_l_execution_de_code():
    from empire_harnais.marechale.soul import motifs_de_refus

    texte, bornes = _rendu(), _bornes(_reglages())
    motifs = motifs_de_refus(
        _sans(texte, re.compile("exécution de code", re.I)), bornes
    )
    assert [m for m in motifs if "exécution de code" in m.lower()], motifs


@pytest.mark.parametrize(
    "element", ["- Le navigateur.", "- Le navigateur, à la demande."]
)
def test_fin_2_la_regle_refuse_le_navigateur_en_ensemble_permanent(element):
    from empire_harnais.marechale.soul import PHRASE_OUTILS, motifs_de_refus

    texte, bornes = _rendu(), _bornes(_reglages())
    ligne = f"- {PHRASE_OUTILS}"
    assert ligne in texte.split("\n")
    avec = texte.replace(ligne, f"{ligne}\n{element}", 1)
    motifs = motifs_de_refus(avec, bornes)
    assert [m for m in motifs if "navigateur" in m.lower()], motifs


def test_fin_2_rendue_aux_valeurs_de_l_instance_elle_tient_sa_page():
    from empire_harnais.marechale import contraintes, instance
    from empire_harnais.marechale.soul import MOTS_PAR_PAGE, motifs_de_refus, mots

    reglages = config.fusionner(_reglages(), INSTANCE)
    orchestrateur = _orchestrateur(reglages)
    rendu = instance.rendre(SOUL.read_text(encoding="utf-8"), reglages, orchestrateur)
    assert rendu.texte is not None, rendu.motifs
    pages = config.valeur(reglages, "organisation.contexte_soul_pages")
    assert mots(rendu.texte) <= MOTS_PAR_PAGE * pages
    assert motifs_de_refus(rendu.texte, _bornes(reglages)) == []
    assert contraintes.ecarts(rendu.texte, reglages, orchestrateur) == []


def test_fin_2_le_skill_de_la_marechale_le_dit():
    texte = SKILL.read_text(encoding="utf-8")
    phrases = re.split(r"(?<=[.;:])\s+|\n", texte)
    assert [
        p for p in phrases if "navigateur" in p.lower() and "à la demande" in p.lower()
    ], "le skill ne dit pas le navigateur à la demande"
    assert NEGATION.search(texte), "le skill ne dit pas l'exécution de code coupée"
