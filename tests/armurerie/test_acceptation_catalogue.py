"""Tests d'acceptation de C3, critères C3-1 à C3-6 : le catalogue de l'Armurerie (R43).

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`).
"""

from __future__ import annotations

import os
import socket
import subprocess
from collections import Counter
from pathlib import Path

import pytest

from .arbre import (
    ATTENDU_SIMPLE,
    TYPES,
    arbre_simple,
    catalogue,
    ecrire_yaml,
    empire_yaml,
    empreinte_arbre,
    faux_secret,
    ids,
    modeles,
    par_id,
    recenser,
)


def _recense(tmp_path: Path, secret: str | None = None) -> tuple[int, Path, Path]:
    hermes = arbre_simple(tmp_path, secret=secret)
    config = empire_yaml(tmp_path, hermes)
    sortie = tmp_path / "sortie"
    code = recenser(config, sortie, "--modeles", str(modeles(tmp_path)))
    return code, sortie, hermes


# ---------------------------------------------------------------- C3-1


def test_c3_1_les_sept_types_par_profil(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    cat = catalogue(sortie)
    for type_, attendus in ATTENDU_SIMPLE.items():
        assert ids(cat, type_) == attendus, type_
    assert {a["type"] for a in cat["armes"]} == set(TYPES)
    assert not any(":brouillon:" in i for i in ids(cat)), "un dossier sans config.yaml"


def test_c3_1_chaque_arme_porte_ses_champs(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    for arme in catalogue(sortie)["armes"]:
        for champ in ("id", "type", "profil", "nom", "etat", "preuve"):
            assert arme.get(champ) not in (None, ""), (arme, champ)
        assert arme["id"] == f"{arme['type']}:{arme['profil']}:{arme['nom']}"


def test_c3_1_les_etats(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    armes = par_id(catalogue(sortie))
    attendus = {
        "mcp:default:context7": "actif",
        "mcp:default:linear": "desactive",
        "mcp:juriste:jurisprudence": "actif",
        "plugin:default:flux-empire": "actif",
        "plugin:default:company": "desactive",
        "plugin:default:costtrack": "inactif",
        "plugin:juriste:cerveau": "actif",
        "outil:default:hermes-cli": "actif",
        "outil:default:store": "desactive",
        "outil:juriste:cerveau_status": "actif",
        "routine:default:empire-pulse": "actif",
        "routine:default:reflow-solve": "en_pause",
        "routine:juriste:cerveau-determinisme": "actif",
        "skill:default:marechale": "installe",
        "script:default:orion/veilleur.sh": "installe",
    }
    for ident, etat in attendus.items():
        assert armes[ident]["etat"] == etat, ident
    assert armes["mcp:default:context7"]["profil"] == "default"


# ---------------------------------------------------------------- C3-2


def test_c3_2_les_modeles_declares(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    armes = par_id(catalogue(sortie))
    assert armes["modele:commun:chandra"]["etat"] == "present"
    assert armes["modele:commun:docling"]["etat"] == "absent"
    assert armes["modele:commun:apple-vision"]["etat"] == "present"
    assert {a["profil"] for a in armes.values() if a["type"] == "modele"} == {"commun"}


def test_c3_2_la_declaration_du_module_nomme_chandra_docling_et_apple_vision(tmp_path):
    hermes = arbre_simple(tmp_path)
    sortie = tmp_path / "sortie"
    assert recenser(empire_yaml(tmp_path, hermes), sortie) == 0
    armes = par_id(catalogue(sortie))
    for nom in ("chandra", "docling", "apple-vision"):
        arme = armes[f"modele:commun:{nom}"]
        assert arme["etat"] in ("present", "absent")
        assert isinstance(arme["preuve"], str) and arme["preuve"]


def test_c3_2_une_declaration_sans_preuve_est_refusee(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    fichier = ecrire_yaml(
        tmp_path / "modeles.yaml",
        {"modeles": [{"nom": "chandra", "preuve": str(tmp_path)}, {"nom": "orphelin"}]},
    )
    code = recenser(empire_yaml(tmp_path, hermes), tmp_path / "sortie",
                    "--modeles", str(fichier))  # fmt: skip
    sortie = capsys.readouterr()
    assert code == 2
    assert "orphelin" in sortie.out + sortie.err


# ---------------------------------------------------------------- C3-3


def test_c3_3_la_preuve_de_chaque_arme_existe(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    armes = par_id(catalogue(sortie))
    for arme in armes.values():
        if arme["etat"] != "absent":
            assert os.path.exists(os.path.expanduser(arme["preuve"])), arme
    assert armes["skill:default:marechale"]["preuve"].endswith("SKILL.md")
    assert armes["mcp:juriste:jurisprudence"]["preuve"].endswith("config.yaml")
    assert armes["routine:default:empire-pulse"]["preuve"].endswith("jobs.json")
    assert armes["outil:juriste:cerveau_judge"]["preuve"].endswith("plugin.yaml")


# ---------------------------------------------------------------- C3-4


def test_c3_4_les_profils_et_le_resume(tmp_path):
    code, sortie, _ = _recense(tmp_path)
    assert code == 0
    cat = catalogue(sortie)
    assert cat["profils"] == ["default", "juriste", "poste"]
    comptes = Counter((a["type"], a["profil"]) for a in cat["armes"])
    for (type_, profil), n in comptes.items():
        assert cat["resume"][type_][profil] == n, (type_, profil)
    total = sum(n for par_profil in cat["resume"].values() for n in par_profil.values())
    assert total == len(cat["armes"])


# ---------------------------------------------------------------- C3-5


def test_c3_5_deux_passages_ecrivent_le_meme_catalogue(tmp_path):
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    declaration = str(modeles(tmp_path))
    assert recenser(config, tmp_path / "un", "--modeles", declaration) == 0
    assert recenser(config, tmp_path / "deux", "--modeles", declaration) == 0
    premier = (tmp_path / "un" / "catalogue.json").read_bytes()
    assert premier == (tmp_path / "deux" / "catalogue.json").read_bytes()
    rang = [a["id"] for a in catalogue(tmp_path / "un")["armes"]]
    assert rang == sorted(rang)


# ---------------------------------------------------------------- C3-6


def test_c3_6_le_passage_ne_change_rien_et_ne_lance_rien(tmp_path, monkeypatch):
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    declaration = str(modeles(tmp_path))
    avant = empreinte_arbre(hermes)

    def interdit(*args, **kwargs):
        raise AssertionError("C3-6 : ni sous-processus ni connexion")

    monkeypatch.setattr(subprocess, "Popen", interdit)
    monkeypatch.setattr(os, "system", interdit)
    monkeypatch.setattr(socket, "create_connection", interdit)
    monkeypatch.setattr(socket.socket, "connect", interdit)
    assert recenser(config, tmp_path / "sortie", "--modeles", declaration) == 0
    assert empreinte_arbre(hermes) == avant


def test_c3_6_aucun_secret_dans_ce_qui_est_ecrit(tmp_path, capsys):
    secret = faux_secret()
    code, sortie, _ = _recense(tmp_path, secret=secret)
    flux = capsys.readouterr()
    assert code == 0
    assert (sortie / "catalogue.json").is_file()
    ecrits = [p for p in sortie.rglob("*") if p.is_file()]
    assert ecrits
    for fichier in ecrits:
        assert secret not in fichier.read_text(encoding="utf-8", errors="replace"), (
            fichier
        )
    assert secret not in flux.out + flux.err
    armes = par_id(catalogue(sortie))
    assert armes["mcp:default:context7"]["transport"] == "stdio"
    assert armes["mcp:default:linear"]["transport"] == "http"
    for ident in ("mcp:default:context7", "mcp:default:linear"):
        assert not {"env", "headers", "args", "url"} & set(armes[ident]), ident


@pytest.mark.parametrize("onglet", [True, False])
def test_c3_6_le_secret_ne_passe_ni_par_l_onglet_ni_sans_lui(tmp_path, onglet):
    secret = faux_secret()
    hermes = arbre_simple(tmp_path, secret=secret)
    sortie = tmp_path / "sortie"
    config = empire_yaml(tmp_path, hermes, onglet=onglet)
    assert recenser(config, sortie, "--modeles", str(modeles(tmp_path))) == 0
    for fichier in (p for p in sortie.rglob("*") if p.is_file()):
        assert secret not in fichier.read_text(encoding="utf-8", errors="replace"), (
            fichier
        )
