"""A7-1, second tour borné : le bloquant A7-1 du Contrôleur (controleur-A7.json, `bloquants`).

Le bloquant : `relever` (src/empire_harnais/releve/releve_neuf.py) rend dans `reglages` la config
entière à plat, moins les clés à forme de secret, prompts compris. A7-1 n'y admet que la valeur
de chaque clé sans forme de secret que la relève pose ou compare (A7-6, A7-10, A7-11), et exclut
tout prompt.

Critères : [source privée], A7-1. Rapport du
Contrôleur : [source privée]. Rien au-delà
de ce bloquant.
"""

from __future__ import annotations

import json

import pytest
import yaml

from .donnees_j2 import fabrique as f

# Les trois prompts de la preuve du Contrôleur, sous des clés sans forme de secret
# (hermes_cli/config_defaults.py:209, :1552, :1767 du code installé, cités par le Contrôleur).
CONFIG_DU_CONTROLEUR = (
    "personalities:\n"
    '  temoin: "PROMPT-TEMOIN-A7"\n'
    "discord:\n"
    "  channel_prompts:\n"
    '    "42": "PROMPT-CANAL-A7"\n'
    "agent:\n"
    '  coding_instructions: "PROMPT-CODE-A7"\n'
)
MARQUES = ("PROMPT-TEMOIN-A7", "PROMPT-CANAL-A7", "PROMPT-CODE-A7")
CLES_DES_PROMPTS = (
    "personalities.temoin",
    "discord.channel_prompts.42",
    "agent.coding_instructions",
)
# Des clés de Hermes que la relève ne pose ni ne compare : la doublure les range déjà parmi
# « des clés qu'aucun relevé ne compare » (donnees_j2/fabrique.py, config_default), et A7-6 (h)
# exclut toute clé `model.*` du manifeste de default.
HORS_RELEVE = {
    "memory": {"provider": "TEMOIN-HORS-RELEVE-A7"},
    "model": {"default": "modele-temoin-a7"},
}
CLES_HORS_RELEVE = ("memory.provider", "model.default")


def _relever(dossier, profil):
    from empire_harnais.releve.releve_neuf import relever

    return relever(dossier, profil)


def _profil(tmp_path, texte_config: str):
    """Un profil sur disque, à la forme de la preuve du Contrôleur : `cron/jobs.json` vide et un
    `config.yaml` donné."""
    p = tmp_path / "profil"
    (p / "cron").mkdir(parents=True)
    (p / "cron" / "jobs.json").write_text(json.dumps({"jobs": []}))
    (p / "config.yaml").write_text(texte_config)
    return p


@pytest.mark.parametrize("profil", ["essai", "default"])
def test_a7_1_borne_relever_ne_rend_aucun_prompt_de_config(tmp_path, profil):
    """Bloquant A7-1, la preuve du Contrôleur rejouée : un config.yaml qui porte
    `personalities`, `discord.channel_prompts` et `agent.coding_instructions` ne fait sortir
    aucun des trois prompts de `relever`, ni en valeur ni en clé de `reglages`."""
    p = _profil(tmp_path, CONFIG_DU_CONTROLEUR)
    r = _relever(p, profil)
    texte = json.dumps(r, ensure_ascii=False)
    assert [m for m in MARQUES if m in texte] == []
    assert isinstance(r["reglages"], dict)
    assert [c for c in CLES_DES_PROMPTS if c in r["reglages"]] == []


def test_a7_1_borne_reglages_ne_garde_que_les_cles_posees_ou_comparees(tmp_path):
    """Bloquant A7-1, la forme : `reglages` garde la valeur de chaque clé que la relève pose ou
    compare (les réglages du relevé figé), et rien d'autre de la config : ni les prompts, ni une
    clé que la relève ne pose ni ne compare."""
    fige = f.lire_fige()
    cfg = f.fusion(f.deplier(fige["reglages"]), yaml.safe_load(CONFIG_DU_CONTROLEUR))
    cfg = f.fusion(cfg, HORS_RELEVE)
    p = _profil(tmp_path, yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True))
    r = _relever(p, "default")
    for cle, valeur in fige["reglages"].items():
        assert cle in r["reglages"] and r["reglages"][cle] == valeur, cle
    assert [c for c in CLES_DES_PROMPTS + CLES_HORS_RELEVE if c in r["reglages"]] == []
    texte = json.dumps(r, ensure_ascii=False)
    assert [m for m in MARQUES if m in texte] == []
    assert "TEMOIN-HORS-RELEVE-A7" not in texte
