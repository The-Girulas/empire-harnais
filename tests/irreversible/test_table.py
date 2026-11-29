"""La table des classes d'action et de leurs approbateurs (EX-089), comme données."""

from __future__ import annotations

import pytest

from empire_harnais import config
from empire_harnais.irreversible.table import Table

from .conftest import ecrire_empire


def test_chaque_outil_declare_tombe_dans_sa_classe(reglages):
    table = Table.depuis_reglages(reglages)
    assert table.classer("soumettre_formulaire").nom == "depot_formulaire"
    assert table.classer("send_application_email").nom == "envoi_courriel"
    assert table.classer("message_agent").approbateur == "monarque"
    assert table.classer("terminal").approbateur == "natif"
    assert table.classer("read_file") is None


def test_un_nom_exact_l_emporte_sur_un_motif_et_le_motif_le_plus_long_gagne(reglages):
    table = Table.depuis_reglages(reglages)
    assert table.classer("mcp__inconnu__ecrire").nom == "mcp"
    assert table.classer("mcp__context7__query-docs").nom == "lecture_mcp"
    assert table.classer("mcp__jurisprudence__recherche").approbateur == "aucun"


def test_a_egalite_l_approbateur_le_plus_strict_gagne(racine):
    plus = {
        "irreversible": {
            "classes_instance": [
                {
                    "nom": "a",
                    "nature": "lire",
                    "approbateur": "aucun",
                    "outils": ["outil_x"],
                },
                {
                    "nom": "b",
                    "nature": "externe",
                    "approbateur": "monarque",
                    "outils": ["outil_x"],
                },
                {
                    "nom": "c",
                    "nature": "lire",
                    "approbateur": "aucun",
                    "motifs": ["plug_*"],
                },
                {
                    "nom": "d",
                    "nature": "externe",
                    "approbateur": "monarque",
                    "motifs": ["plug_?*"],
                },
            ]
        }
    }
    table = Table.depuis_reglages(config.charger(ecrire_empire(racine, plus)))
    assert table.classer("outil_x").nom == "b"
    assert table.classer("plug_envoi").nom == "d"  # plug_?* est plus long que plug_*


def test_une_classe_de_l_instance_remplace_celle_du_module_du_meme_nom(racine):
    plus = {
        "irreversible": {
            "classes_instance": [
                {
                    "nom": "mcp",
                    "nature": "lire",
                    "approbateur": "aucun",
                    "motifs": ["mcp__*"],
                }
            ]
        }
    }
    table = Table.depuis_reglages(config.charger(ecrire_empire(racine, plus)))
    assert table.classer("mcp__inconnu__ecrire").approbateur == "aucun"
    assert [c.nom for c in table.classes].count("mcp") == 1


def test_les_problemes_de_la_table_sont_nommes(racine):
    plus = {
        "generaux": {
            "chasseur": {"actions_sans_porte": ["depot_formulaire", "classe_fantome"]}
        },
        "irreversible": {
            "classes_instance": [
                {"nom": "double", "nature": "lire", "approbateur": "aucun"},
                {"nom": "double", "nature": "lire", "approbateur": "aucun"},
            ]
        },
    }
    table = Table.depuis_reglages(config.charger(ecrire_empire(racine, plus)))
    problemes = table.problemes()
    assert any("classe_fantome" in p and "chasseur" in p for p in problemes)
    assert any("double" in p for p in problemes)


def test_le_bloc_de_l_empire_et_les_defauts_n_ont_aucun_probleme(reglages):
    assert Table.depuis_reglages(reglages).problemes() == []


def test_les_classes_sans_porte_d_un_profil_viennent_de_generaux(reglages):
    table = Table.depuis_reglages(reglages)
    assert table.sans_porte("chasseur") == {
        "depot_formulaire",
        "depot_ats",
        "envoi_courriel",
    }
    assert table.sans_porte("default") == set()
    assert table.sans_porte(None) == set()


@pytest.mark.parametrize("nom", ["depot_formulaire", "depot_ats", "envoi_courriel"])
def test_les_plafonds_d_une_classe_sont_ceux_de_generaux(reglages, nom):
    table = Table.depuis_reglages(reglages)
    plafonds = table.plafonds("chasseur", table.par_nom(nom))
    assert plafonds["candidatures"] is None
    assert ("courriels" in plafonds) == (nom == "envoi_courriel")
    if nom == "envoi_courriel":
        assert plafonds["courriels"] == 10
