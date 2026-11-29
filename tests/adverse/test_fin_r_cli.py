"""R-9, R-10, R-12, R-13 · La commande `empire adverse`, la consigne, l'agnostique, la doc.

Spécification : [source privée]. Aucun modèle.
"""

from __future__ import annotations

import json
import re
import secrets
from pathlib import Path

import pytest

from .fin_r_montage import (
    CONTROLEUR,
    DOC,
    MODULE,
    Carte,
    carte_deux_tours,
    ecrire_config,
    lancer,
    reglages,
)

PREMIERE = (
    "[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 2 (O2, O3)"
)


def _fichiers(racine: Path) -> set[Path]:
    return {p for p in racine.rglob("*")}


# ---------------------------------------------------------------- R-9, la commande


def test_r_9_etat_rend_la_table_en_json(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    show = carte_deux_tours().ecrire_show(tmp_path)
    s = lancer(capsys, "etat", "--show", show, "--config", cfg)
    assert s.code == 0, s.err
    e = s.json()
    assert e["phase"] == "dossier"
    assert e["tours_max"] == 2
    assert e["tours_faits"] == 2
    assert e["non_levees"] == ["O2", "O3"]
    assert e["controleur"] == CONTROLEUR


def test_r_9_essai_a_deux_valeurs_des_tours_par_le_fichier(tmp_path, capsys):
    show = carte_deux_tours().ecrire_show(tmp_path)
    cfg = ecrire_config(tmp_path, {"adverse.tours": 3}, nom="trois.yaml")
    s = lancer(capsys, "etat", "--show", show, "--config", cfg)
    assert s.code == 0, s.err
    assert (s.json()["tours_max"], s.json()["phase"]) == (3, "reponse")


def test_r_9_essai_a_deux_valeurs_des_motifs_par_le_fichier(tmp_path, capsys):
    show = Carte(corps="[sensible:zone_dangereuse]\n").ecrire_show(tmp_path)
    defaut = ecrire_config(tmp_path)
    d3 = ecrire_config(tmp_path, {"adverse.motifs": ["D3"]}, nom="d3.yaml")
    assert (
        lancer(capsys, "etat", "--show", show, "--config", defaut).json()["sensible"]
        is True
    )
    assert (
        lancer(capsys, "etat", "--show", show, "--config", d3).json()["sensible"]
        is False
    )


@pytest.mark.parametrize(
    "cle, valeur",
    [
        ("adverse.tours", 0),
        ("adverse.tours", 11),
        ("adverse.tours", "deux"),
        ("adverse.motifs", ["urgent"]),
        ("adverse.inconnue", 1),
    ],
    ids=["tours-zero", "tours-onze", "tours-texte", "motif-inconnu", "cle-inconnue"],
)
def test_r_9_un_reglage_refuse_rend_2_et_nomme_la_cle(tmp_path, capsys, cle, valeur):
    show = carte_deux_tours().ecrire_show(tmp_path)
    cfg = ecrire_config(tmp_path, {cle: valeur})
    s = lancer(capsys, "etat", "--show", show, "--config", cfg)
    assert s.code == 2
    assert cle in s.out + s.err


def test_r_9_le_schema_porte_le_fragment():
    from empire_harnais import adverse

    assert adverse.schema()["properties"]["adverse"] == adverse.FRAGMENT
    assert adverse.FRAGMENT["properties"]["tours"]["minimum"] == 1
    assert adverse.FRAGMENT["properties"]["tours"]["maximum"] == 10


def test_r_9_dossier_rend_la_carte_et_le_texte(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    show = carte_deux_tours().ecrire_show(tmp_path)
    s = lancer(capsys, "dossier", "--show", show, "--config", cfg)
    assert s.code == 0, s.err
    sortie = s.json()
    assert sortie["carte"] == "t_r36a"
    assert sortie["dossier"].splitlines()[0] == PREMIERE


def test_r_9_dossier_avant_la_fin_des_tours_rend_1(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    show = Carte().revue().ecrire_show(tmp_path)
    s = lancer(capsys, "dossier", "--show", show, "--config", cfg)
    assert s.code == 1
    assert "objection" in s.json()["refus"]


def test_r_9_famille_refusee_rend_1(tmp_path, capsys):
    cfg = ecrire_config(tmp_path, {"modeles.controleur": "xiaomi/autre"})
    show = carte_deux_tours().ecrire_show(tmp_path)
    s = lancer(capsys, "etat", "--show", show, "--config", cfg)
    assert s.code == 1
    assert "modeles.controleur" in s.json()["refus"]


def test_r_9_show_absent_rend_2(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    s = lancer(capsys, "etat", "--show", tmp_path / "absent.json", "--config", cfg)
    assert s.code == 2


def test_r_9_show_illisible_rend_2(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    show = tmp_path / "show.json"
    show.write_text("{pas du json", encoding="utf-8")
    assert lancer(capsys, "etat", "--show", show, "--config", cfg).code == 2


def test_r_9_show_sans_identifiant_rend_2(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    donnees = carte_deux_tours().show()
    del donnees["task"]["id"]
    show = tmp_path / "show.json"
    show.write_text(json.dumps(donnees), encoding="utf-8")
    assert lancer(capsys, "etat", "--show", show, "--config", cfg).code == 2


def test_r_9_les_sorties_sont_masquees(tmp_path, capsys):
    faux = "sk-" + secrets.token_hex(24)
    cfg = ecrire_config(tmp_path)
    carte = Carte().tour(objections=(("O1", f"la clé {faux} traîne"),)).tour()
    show = carte.ecrire_show(tmp_path)
    for action in ("etat", "dossier"):
        s = lancer(capsys, action, "--show", show, "--config", cfg)
        assert s.code == 0, s.err
        assert faux not in s.out + s.err


def test_r_11_la_commande_n_ecrit_aucun_fichier(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    show = carte_deux_tours().ecrire_show(tmp_path)
    avant = _fichiers(tmp_path)
    for argv in (
        ("etat", "--show", show),
        ("dossier", "--show", show),
        ("consigne", "--role", "controleur"),
        ("consigne", "--role", "executant"),
    ):
        assert lancer(capsys, *argv, "--config", cfg).code == 0
    assert _fichiers(tmp_path) == avant


# ---------------------------------------------------------------- R-10, la consigne


def _consigne(tmp_path, role, surcharges=None) -> str:
    from empire_harnais import adverse

    return adverse.consigne(role, reglages(tmp_path, surcharges))


@pytest.mark.parametrize("role", ["controleur", "executant"])
def test_r_10_la_consigne_tient_en_2000_caracteres(tmp_path, role):
    texte = _consigne(tmp_path, role)
    assert 0 < len(texte) <= 2000


@pytest.mark.parametrize("role", ["controleur", "executant"])
def test_r_10_la_consigne_nomme_les_tours_reglables(tmp_path, role):
    defaut = _consigne(tmp_path, role)
    assert re.search(r"\b2\b", defaut)
    assert not re.search(r"\b7\b", defaut)
    sept = _consigne(tmp_path, role, {"adverse.tours": 7})
    assert re.search(r"\b7\b", sept)


def test_r_10_la_consigne_du_controleur(tmp_path):
    texte = _consigne(tmp_path, "controleur")
    for mot in ("[objection:", "[levee:", "kanban_request_changes"):
        assert mot in texte


def test_r_10_la_consigne_de_l_executant(tmp_path):
    texte = _consigne(tmp_path, "executant")
    for mot in (
        "[reponse:",
        "[adverse:dossier]",
        "kanban_request_review",
        f"reviewer={CONTROLEUR}",
        "kanban_comment",
        "needs_input",
        "empire adverse dossier",
    ):
        assert mot in texte


@pytest.mark.parametrize("role", ["controleur", "executant"])
def test_r_10_le_monarque_est_nomme_par_son_appel(tmp_path, role):
    nom = "Zorglub" + secrets.token_hex(3)
    texte = _consigne(tmp_path, role, {"monarque": nom})
    assert "{{appel}}" in texte
    assert nom not in texte


def test_r_10_un_autre_role_leve(tmp_path):
    with pytest.raises(ValueError):
        _consigne(tmp_path, "monarque")


def test_r_9_consigne_par_la_commande(tmp_path, capsys):
    cfg = ecrire_config(tmp_path)
    s = lancer(capsys, "consigne", "--role", "executant", "--config", cfg)
    assert s.code == 0, s.err
    assert s.json()["role"] == "executant"
    assert "[adverse:dossier]" in s.json()["consigne"]
    assert lancer(capsys, "consigne", "--role", "monarque", "--config", cfg).code == 2


# ---------------------------------------------------------------- R-12, l'agnostique


def test_r_12_aucun_choix_d_instance_dans_le_module():
    fichiers = sorted(MODULE.rglob("*.py"))
    assert fichiers, f"module absent : {MODULE}"
    interdits = [
        re.compile(r"dupont", re.IGNORECASE),
        re.compile(r"amadeus", re.IGNORECASE),
        re.compile(r"/Users/"),
        re.compile(r"xiaomi", re.IGNORECASE),
        re.compile(r"mimo", re.IGNORECASE),
    ]
    fautes = []
    for fichier in fichiers:
        texte = fichier.read_text(encoding="utf-8")
        for motif in interdits:
            for m in motif.finditer(texte):
                fautes.append(f"{fichier.name}: {m.group(0)}")
    assert fautes == []


def test_r_12_aucun_defauts_yaml_avant_l_integration():
    """R-14, la part qu'un test voit : un `adverse/defauts.yaml` ferait refuser tout
    chargement tant que le schéma partagé n'a pas la clé `adverse`."""
    from empire_harnais import config

    if "adverse" in config.lire_schema()["properties"]:
        pytest.skip("le schéma partagé porte la clé adverse : l'intégration est faite")
    assert not (MODULE / "defauts.yaml").exists()


# ---------------------------------------------------------------- R-13, la doc


def test_r_13_la_doc_decrit_le_protocole():
    assert DOC.is_file(), f"doc absente : {DOC}"
    texte = DOC.read_text(encoding="utf-8")
    for mot in (
        "[sensible:",
        "[objection:",
        "[levee:",
        "[reponse:",
        "[adverse:dossier]",
        "adverse.tours",
        "adverse.motifs",
        "empire adverse etat",
        "empire adverse dossier",
        "empire adverse consigne",
        "juger_blocage",
        "adverse_refus",
        "adverse_go",
    ):
        assert mot in texte, mot


def test_r_13_la_doc_sans_tiret_long():
    texte = DOC.read_text(encoding="utf-8")
    assert "—" not in texte and "–" not in texte
