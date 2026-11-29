"""Chaque outil natif de Hermes v0.22.5 a une classe, ou figure parmi les outils sûrs (manque 2).

Avant B5b, juger() rendait « libre », sans un mot, les outils natifs qui agissent dehors sans
être dans une classe : le navigateur qui clique ou tape (et peut soumettre un formulaire),
cronjob_manage (une routine qui agira seule), image_generate et text_to_speech (des appels de
service). La liste des outils natifs est lue dans Hermes installé : `BUILTIN_TOOL_NAMES`
(toolsets.py:251, tous les outils de TOOLSETS), par `runpy` sur le fichier, sans rien écrire ;
plus les outils natifs enregistrés hors de TOOLSETS : message_agent (tools/bot_mode_dm.py:39)
et les outils du plugin livré a2a (plugins/platforms/a2a/tools.py:300-318).
"""

from __future__ import annotations

import os
import pwd
import re
import runpy
from pathlib import Path

import pytest

from empire_harnais.irreversible import crochets
from empire_harnais.irreversible.table import Table

from .conftest import charge, lignes_du_flux, profil

MAISON_REELLE = Path(pwd.getpwuid(os.getuid()).pw_dir)
TOOLSETS = MAISON_REELLE / ".hermes" / "hermes-agent" / "toolsets.py"
HORS_TOOLSETS = {
    "message_agent",
    "a2a_call",
    "a2a_orchestrate",
    "a2a_list",
    "a2a_history",
}
SOURCE = re.compile(r"[\w/]+\.py:\d+")

# Les outils natifs qui agissent dehors, nommés par le second Contrôleur de B5 : leur classe et
# leur approbateur. Figé ici, lisible même sans Hermes installé.
ATTENDUS = {
    "browser_click": ("navigateur", "monarque"),
    "browser_type": ("navigateur", "monarque"),
    "browser_press": ("navigateur", "monarque"),
    "browser_cdp": ("navigateur", "monarque"),
    "browser_exec": ("navigateur", "monarque"),
    "browser_dialog": ("navigateur", "monarque"),
    "browser_console": ("script_navigateur", "monarque"),
    "cronjob_manage": ("routine", "monarque"),
    "manage_connections": ("connexions", "monarque"),
    "discord": ("discord", "monarque"),
    "image_generate": ("generation", "aucun"),
    "text_to_speech": ("generation", "aucun"),
    "video_generate": ("generation", "aucun"),
}


def _natifs() -> set[str] | None:
    if not TOOLSETS.is_file():
        return None
    return set(runpy.run_path(str(TOOLSETS))["BUILTIN_TOOL_NAMES"]) | HORS_TOOLSETS


@pytest.mark.skipif(_natifs() is None, reason="Hermes absent de cette machine")
def test_chaque_outil_natif_de_hermes_a_une_classe_ou_est_sur(reglages):
    natifs = _natifs()
    table = Table.depuis_reglages(reglages)
    sans_statut = sorted(
        o for o in natifs if table.classer(o) is None and not table.est_sur(o)
    )
    assert sans_statut == []
    assert set(ATTENDUS) <= natifs


@pytest.mark.parametrize("outil", sorted(ATTENDUS))
def test_chaque_outil_natif_qui_agit_dehors_a_sa_classe(reglages, outil):
    classe = Table.depuis_reglages(reglages).classer(outil)
    assert classe is not None, outil
    assert (classe.nom, classe.approbateur) == ATTENDUS[outil]


def test_chaque_classe_du_module_dit_ce_qu_elle_recouvre_et_sa_source(reglages):
    """La raison de chaque classe est écrite, avec sa source dans le code de Hermes : un
    approbateur « aucun » dit pourquoi l'acte s'audite après coup."""
    from empire_harnais import config

    for brut in config.valeur(reglages, "irreversible.classes", []):
        description = brut.get("description") or ""
        assert SOURCE.search(description), brut["nom"]


@pytest.mark.parametrize(
    "outil", ["browser_click", "browser_type", "browser_exec", "cronjob_manage"]
)
def test_un_outil_qui_agit_dehors_est_bloque_sans_go(
    configure, racine, monkeypatch, outil
):
    profil(monkeypatch, racine, "default")
    args = {
        "ref": "@e5",
        "text": "CONTENU-z1",
        "action": "create",
        "prompt": "CONTENU-z1",
    }
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert isinstance(rendu, dict) and rendu["action"] == "block"
    assert ATTENDUS[outil][0] in rendu["message"] and "CONTENU" not in rendu["message"]
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"]) == ("bloque", outil)


@pytest.mark.parametrize("outil", ["image_generate", "text_to_speech"])
def test_un_appel_de_service_passe_et_se_nomme(
    configure, reglages, racine, monkeypatch, outil
):
    """Approbateur « aucun » : l'appel passe, sans ligne de l'irréversible (post_tool_call le
    garde au flux), et le verdict nomme sa classe au lieu de « libre » sans un mot."""
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge(outil, {"prompt": "CONTENU"})) is None
    assert lignes_du_flux(racine) == []
    verdict = crochets.juger(outil, {}, reglages=reglages, ecrire_flux=False)
    assert (verdict.statut, verdict.classe) == ("libre", "generation")


# ------------------------------------------------- les lectures d'un outil qui agit aussi


@pytest.mark.parametrize(
    ("outil", "lecture", "action"),
    [
        ("cronjob_manage", {"action": "list"}, {"action": "create"}),
        ("browser_console", {}, {"expression": "document.forms[0].submit()"}),
        ("browser_console", {"clear": True}, {"expression": "1", "clear": True}),
        ("discord", {"action": "fetch_messages"}, {"action": "create_thread"}),
        ("discord_admin", {"action": "list_roles"}, {"action": "delete_message"}),
        ("manage_connections", {}, {"action": "install"}),
        ("manage_connections", {"action": "status"}, {"action": "connect"}),
    ],
)
def test_une_lecture_passe_et_l_acte_est_bloque(
    configure, reglages, racine, monkeypatch, outil, lecture, action
):
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge(outil, lecture)) is None
    assert lignes_du_flux(racine) == []
    verdict = crochets.juger(outil, lecture, reglages=reglages, ecrire_flux=False)
    assert verdict.statut == "lecture" and verdict.classe
    rendu = crochets.pre_tool_call(**charge(outil, action))
    assert isinstance(rendu, dict) and rendu["action"] == "block"


@pytest.mark.parametrize("valeur", [["list"], "LIST", " list", 3])
def test_une_lecture_ne_se_reconnait_qu_a_sa_valeur_exacte(
    configure, racine, monkeypatch, valeur
):
    """Une valeur d'une autre forme reste dans la classe : le doute bloque."""
    profil(monkeypatch, racine, "default")
    rendu = crochets.pre_tool_call(**charge("cronjob_manage", {"action": valeur}))
    assert isinstance(rendu, dict) and rendu["action"] == "block"
