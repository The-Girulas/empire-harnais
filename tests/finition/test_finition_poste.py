"""Paquet de finition, FIN-7 et FIN-8 : `generaux.<g>.intervalle_releve` reçoit son lecteur, le
jeton de domaine de la SOUL ; la SOUL de la Poste ne nomme aucune clé absente.

Spécification : [source privée]. Les jetons de
domaine se rendent depuis `generaux.<général>.<jeton>` (src/empire_harnais/marechale/instance.py,
`JETONS_DE_DOMAINE`, `_valeur_de_domaine`).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
PROFILS = RACINE / "profils"
SOUL_POSTE = PROFILS / "poste" / "SOUL.md"
JETON = "{{intervalle_releve}}"
INSTANCE = {"principal": {"nom": "Le Monarque", "titre": "le Monarque"}}
CLE_CITEE = re.compile(r"`([a-z_][a-z0-9_]*(?:\.[a-z0-9_]+)+)`")


def _reglages(intervalle=None) -> dict:
    reglages = config.fusionner(config.charger(EMPIRE), INSTANCE)
    if intervalle is not None:
        reglages = config.fusionner(
            reglages, {"generaux": {"poste": {"intervalle_releve": intervalle}}}
        )
    return reglages


def _rendre(texte: str, reglages: dict, general: str = "poste"):
    from empire_harnais.marechale import instance

    return instance.rendre(texte, reglages, general)


# ---------------------------------------------------------------- FIN-7, le lecteur


@pytest.mark.parametrize("valeur", ["5min", "15min"])
def test_fin_7_le_jeton_rend_l_intervalle_deux_valeurs(valeur):
    rendu = _rendre(f"Une relève toutes les {JETON}.", _reglages(valeur))
    assert rendu.motifs == ()
    assert rendu.texte == f"Une relève toutes les {valeur}."


def test_fin_7_un_intervalle_nul_fait_refuser_le_rendu_la_cle_nommee():
    reglages = config.fusionner(
        _reglages(), {"generaux": {"poste": {"intervalle_releve": None}}}
    )
    rendu = _rendre(f"Une relève toutes les {JETON}.", reglages)
    assert rendu.texte is None
    assert "clé absente des réglages : generaux.poste.intervalle_releve" in rendu.motifs


@pytest.mark.parametrize("valeur", ["5min", "15min"])
def test_fin_7_la_soul_de_la_poste_lit_la_cle(valeur):
    texte = SOUL_POSTE.read_text(encoding="utf-8")
    assert JETON in texte, "la SOUL de la Poste n'emploie pas le jeton"
    rendu = _rendre(texte, _reglages(valeur))
    assert rendu.texte is not None, rendu.motifs
    assert re.search(rf"(?<![0-9]){re.escape(valeur)}\b", rendu.texte)


def test_fin_7_chaque_declaration_a_son_lecteur():
    brut = yaml.safe_load(EMPIRE.read_text(encoding="utf-8"))
    sans_lecteur = []
    for general, table in (brut.get("generaux") or {}).items():
        if not isinstance(table, dict) or "intervalle_releve" not in table:
            continue
        soul = PROFILS / general / "SOUL.md"
        if not soul.is_file() or JETON not in soul.read_text(encoding="utf-8"):
            sans_lecteur.append(f"generaux.{general}.intervalle_releve")
    assert sans_lecteur == [], f"déclarées sans lecteur : {sans_lecteur}"


# ---------------------------------------------------------------- FIN-8, la SOUL de la Poste


def test_fin_8_la_soul_de_la_poste_ne_nomme_aucune_cle_absente():
    reglages = config.charger(EMPIRE)
    texte = SOUL_POSTE.read_text(encoding="utf-8")
    absentes = []
    for cle in dict.fromkeys(CLE_CITEE.findall(texte)):
        if cle.split(".")[0] not in reglages:
            continue
        try:
            config.valeur(reglages, cle)
        except KeyError:
            absentes.append(cle)
    assert absentes == [], f"clés nommées, absentes d'empire.yaml : {absentes}"


def test_fin_8_la_poste_dit_toujours_son_compte_rendu():
    texte = SOUL_POSTE.read_text(encoding="utf-8")
    assert "compte rendu" in texte
    assert "[SILENT]" in texte


def test_fin_8_rendue_aux_valeurs_de_l_instance_elle_tient_sa_page():
    from empire_harnais.marechale import contraintes
    from empire_harnais.marechale.soul import MOTS_PAR_PAGE, mots

    reglages = _reglages()
    rendu = _rendre(SOUL_POSTE.read_text(encoding="utf-8"), reglages)
    assert rendu.texte is not None, rendu.motifs
    pages = config.valeur(reglages, "organisation.contexte_soul_pages")
    assert mots(rendu.texte) <= MOTS_PAR_PAGE * pages
    assert contraintes.ecarts(rendu.texte, reglages, "poste") == []
