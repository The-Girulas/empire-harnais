"""Tests du soldat de C3 : le relevé des sources, l'écriture et l'onglet, au-delà des critères.

Ce que les tests d'acceptation de l'auteur ne jugent pas : le parcours des skills comme Hermes,
les liens, les doublons, `enabled` d'un serveur MCP, les alias d'un plugin, une source
illisible, une sortie sous `chemins.hermes`, l'onglet coupé sur une sortie déjà servie.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from empire_harnais.armurerie import onglet

from .arbre import (
    arbre_simple,
    catalogue,
    ecrire,
    ecrire_yaml,
    empire_yaml,
    empreinte_arbre,
    lancer_json,
    modeles,
    par_id,
    plugin,
    recenser,
    script,
    skill,
)


def _passer(tmp_path: Path, hermes: Path, **reglages) -> tuple[int, dict]:
    sortie = tmp_path / "sortie"
    code = recenser(empire_yaml(tmp_path, hermes, **reglages), sortie,
                    "--modeles", str(modeles(tmp_path)))  # fmt: skip
    return code, catalogue(sortie)


def _profil_vide(tmp_path: Path) -> Path:
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {})
    return hermes


def test_le_parcours_des_skills_est_celui_de_hermes(tmp_path):
    hermes = _profil_vide(tmp_path)
    racine = skill(hermes, "lot", "lecture", "lecture").parent
    ecrire(racine / "references" / "annexe" / "SKILL.md", "---\nname: annexe\n---\n")
    skill(hermes, ".git", "objet", "objet")
    skill(hermes, "node_modules", "paquet", "paquet")
    skill(hermes, "scripts", "outil-libre", "outil-libre")
    code, cat = _passer(tmp_path, hermes)
    assert code == 0
    noms = {a["nom"] for a in cat["armes"] if a["type"] == "skill"}
    assert noms == {"lecture", "outil-libre"}


def test_un_lien_de_skills_est_suivi_sans_boucle(tmp_path):
    hermes = _profil_vide(tmp_path)
    ailleurs = skill(tmp_path / "ailleurs", "lot", "liee", "liee").parent
    (hermes / "skills" / "lot").mkdir(parents=True)
    os.symlink(ailleurs, hermes / "skills" / "lot" / "liee")
    os.symlink(hermes / "skills", hermes / "skills" / "lot" / "boucle")
    code, cat = _passer(tmp_path, hermes)
    assert code == 0
    assert "skill:default:liee" in par_id(cat)


def test_un_script_lien_casse_est_absent(tmp_path):
    hermes = _profil_vide(tmp_path)
    script(hermes, "vivant.sh")
    os.symlink(tmp_path / "disparu.sh", hermes / "scripts" / "casse.sh")
    code, cat = _passer(tmp_path, hermes)
    armes = par_id(cat)
    assert code == 0
    assert armes["script:default:casse.sh"]["etat"] == "absent"
    assert armes["script:default:vivant.sh"]["etat"] == "installe"


def test_deux_skills_du_meme_nom_font_une_arme_et_un_doublon(tmp_path):
    hermes = _profil_vide(tmp_path)
    premiere = skill(hermes, "a", "lecture", "lecture")
    seconde = skill(hermes, "b", "lecture", "lecture")
    code, cat = _passer(tmp_path, hermes)
    arme = par_id(cat)["skill:default:lecture"]
    assert code == 0
    assert arme["preuve"] == str(premiere)
    assert arme["doublons"] == [str(seconde)]
    assert cat["resume"]["skill"]["default"] == 1


def test_enabled_et_transport_d_un_serveur_mcp_lus_comme_hermes(tmp_path):
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {"mcp_servers": {
        "coupe": {"command": "npx", "enabled": "off"},
        "ouvert": {"command": "npx", "enabled": "yes"},
        "nul": {"command": "npx", "enabled": None},
        "zero": {"command": "npx", "enabled": 0},
        "double": {"command": "npx", "url": "https://x.invalid"},
        "vide": {},
    }})  # fmt: skip
    code, cat = _passer(tmp_path, hermes)
    armes = par_id(cat)
    assert code == 0
    etats = {
        n: armes[f"mcp:default:{n}"]["etat"] for n in ("coupe", "ouvert", "nul", "zero")
    }
    assert etats == {"coupe": "desactive", "ouvert": "actif", "nul": "actif",
                     "zero": "desactive"}  # fmt: skip
    assert armes["mcp:default:double"]["transport"] == "http"
    assert armes["mcp:default:vide"]["transport"] == "inconnu"


def test_un_plugin_s_active_aussi_par_le_nom_de_son_dossier(tmp_path):
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {
        "plugins": {"enabled": ["dossier-a"]}, "memory": {"provider": "souvenir"}})  # fmt: skip
    plugin(hermes, "dossier-a", nom="nom-a", outils=["outil_a"])
    racine = plugin(hermes, "souvenir")
    ecrire_yaml(racine / "plugin.yaml", {"name": "souvenir", "kind": "exclusive"})
    code, cat = _passer(tmp_path, hermes)
    armes = par_id(cat)
    assert code == 0
    assert armes["plugin:default:nom-a"]["etat"] == "actif"
    assert armes["outil:default:outil_a"]["declare"] is True
    assert armes["outil:default:outil_a"]["etat"] == "actif"
    memoire = armes["plugin:default:souvenir"]
    assert memoire["etat"] == "inactif" and memoire["fournisseur_memoire"] is True


def test_une_source_illisible_rend_1_et_se_nomme_sans_son_contenu(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    fichier = hermes / "profiles" / "juriste" / "config.yaml"
    fichier.write_text("mcp_servers: [\n  valeur_privee: x\n", encoding="utf-8")
    capsys.readouterr()
    code, cat = _passer(tmp_path, hermes)
    erreur = capsys.readouterr().err
    assert code == 1
    assert any("profiles/juriste/config.yaml" in x for x in cat["anomalies"])
    assert "valeur_privee" not in json.dumps(cat) + erreur
    assert "YAML illisible" in erreur
    assert "skill:juriste:ingestion-pieces" in par_id(cat)


def test_une_sortie_sous_hermes_est_refusee(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    avant = empreinte_arbre(hermes)
    code = recenser(empire_yaml(tmp_path, hermes), hermes / "catalogue")
    assert code == 2
    assert "lecture seule" in capsys.readouterr().err
    assert empreinte_arbre(hermes) == avant


def test_un_modele_relatif_se_lit_depuis_sa_declaration(tmp_path):
    hermes = _profil_vide(tmp_path)
    (tmp_path / "decl" / "poids").mkdir(parents=True)
    fichier = ecrire_yaml(tmp_path / "decl" / "modeles.yaml",
                          {"modeles": [{"nom": "local", "preuve": "poids"}]})  # fmt: skip
    sortie = tmp_path / "sortie"
    assert (
        recenser(empire_yaml(tmp_path, hermes), sortie, "--modeles", str(fichier)) == 0
    )
    assert par_id(catalogue(sortie))["modele:commun:local"]["etat"] == "present"


def test_un_modele_en_double_est_refuse(tmp_path, capsys):
    hermes = _profil_vide(tmp_path)
    fichier = ecrire_yaml(tmp_path / "modeles.yaml", {"modeles": [
        {"nom": "x", "preuve": "/a"}, {"nom": "x", "preuve": "/b"}]})  # fmt: skip
    code = recenser(
        empire_yaml(tmp_path, hermes), tmp_path / "s", "--modeles", str(fichier)
    )
    assert code == 2
    assert "en double" in capsys.readouterr().err
    assert not (tmp_path / "s").exists()


def test_l_onglet_coupe_retire_l_onglet_d_un_passage_precedent(tmp_path):
    hermes = arbre_simple(tmp_path)
    sortie = tmp_path / "sortie"
    declaration = str(modeles(tmp_path))
    assert (
        recenser(empire_yaml(tmp_path, hermes), sortie, "--modeles", declaration) == 0
    )
    assert (sortie / "onglet" / "dashboard" / "dist" / "index.js").is_file()
    sans = empire_yaml(tmp_path, hermes, onglet=False, nom="sans.yaml")
    assert recenser(sans, sortie, "--modeles", declaration) == 0
    assert not (sortie / "onglet").exists()


def test_un_onglet_etranger_reste_et_se_dit(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    sortie = tmp_path / "sortie"
    ecrire(sortie / "onglet" / "dashboard" / "manifest.json", '{"name": "autre"}\n')
    sans = empire_yaml(tmp_path, hermes, onglet=False)
    capsys.readouterr()
    assert recenser(sans, sortie, "--modeles", str(modeles(tmp_path))) == 0
    assert (sortie / "onglet" / "dashboard" / "manifest.json").is_file()
    assert "n'est pas un onglet de l'Armurerie" in capsys.readouterr().err


def test_le_paquet_relit_le_catalogue_a_l_identique():
    texte = "Appelle fetch(url), import(x), WebSocket, XMLHttpRequest ; fin"
    cat = {"armes": [{"id": "skill:default:piege", "description": texte}]}
    donnees = onglet.donnees_js(cat)
    assert json.loads(donnees) == cat
    for appel in onglet.APPELS_RESEAU + (" ",):
        assert appel not in donnees
    assert "skill:default:piege" in onglet.paquet(cat, [])


def test_recenser_rend_un_document_json(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    code, document = lancer_json(capsys, "recenser", "--config", str(config),
                                 "--sortie", str(tmp_path / "s"),
                                 "--modeles", str(modeles(tmp_path)))  # fmt: skip
    assert code == 0
    assert document["armes"] == len(catalogue(tmp_path / "s")["armes"])
    assert document["profils"] == ["default", "juriste", "poste"]
    assert document["anomalies"] == []
