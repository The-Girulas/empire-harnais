"""Tests d'acceptation de C5, critères C5-7 et C5-8 : la commande `empire citations verifier`,
ses codes, son rapport, et ce qui n'en sort pas.

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). Chaque essai charge un `empire.yaml`
d'essai par le vrai chargeur.
"""

from __future__ import annotations

import os
import socket
import subprocess

import pytest

from .montage import (
    CHAUDIERE,
    CITATION_ABSENTE,
    CITATION_ENTRETIEN,
    empire_yaml,
    empreinte_arbre,
    ecrire,
    fait,
    lancer,
    lancer_json,
    lot_vert,
    module,
    registre,
)


def _verifier(reg, config, *extra):
    return lancer("verifier", str(reg), "--config", str(config), *extra)


# ---------------------------------------------------------------- C5-7


def test_c5_7_le_lot_vert_rend_0(tmp_path, capsys):
    reg = lot_vert(tmp_path / "vault")
    assert _verifier(reg, empire_yaml(tmp_path)) == 0
    assert capsys.readouterr().out.strip()


def test_c5_7_un_refus_rend_1_et_se_nomme(tmp_path, capsys):
    vault = tmp_path / "vault"
    ecrire(vault / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        vault / "faits.md",
        [
            fait("present", "sources/chaudiere.md", CITATION_ENTRETIEN),
            fait("invente", "sources/chaudiere.md", CITATION_ABSENTE),
        ],
    )
    capsys.readouterr()
    assert _verifier(reg, empire_yaml(tmp_path)) == 1
    lignes = capsys.readouterr().out.strip().splitlines()
    assert any("invente" in x and "citation_absente" in x for x in lignes), lignes
    assert not any("present" in x and "citation_absente" in x for x in lignes), lignes
    assert len(lignes) >= 2, "une ligne par refus, puis une ligne de bilan"


def test_c5_7_un_registre_sans_fait_rend_1(tmp_path, capsys):
    reg = registre(tmp_path / "vault" / "faits.md", [])
    config = empire_yaml(tmp_path)
    assert _verifier(reg, config) == 1
    code, rapport = lancer_json(capsys, "verifier", str(reg), "--config", str(config))
    assert code == 1
    assert rapport == {"registre": str(reg), "faits": 0, "verifies": [], "refuses": []}


def test_c5_7_le_rapport_json(tmp_path, capsys):
    vault = tmp_path / "vault"
    reg = lot_vert(vault)
    texte = reg.read_text(encoding="utf-8")
    reg.write_text(
        texte
        + "## sans-source · Un fait sans source\n\n```yaml\n"
        + "id: sans-source\nfait: La chaudière est neuve.\n"
        + f"citation: {CITATION_ENTRETIEN}\n```\n",
        encoding="utf-8",
    )
    config = empire_yaml(tmp_path)
    code, rapport = lancer_json(capsys, "verifier", str(reg), "--config", str(config))
    assert code == 1
    zones = [str(tmp_path / z) for z in ("hermes", "Prive", "Banc-secret")]
    assert rapport == module().verifier(str(reg), interdits=zones)
    assert rapport["verifies"] == ["chaudiere", "entretien", "loyer"]
    assert rapport["refuses"] == [
        {"fait": "sans-source", "raisons": ["sans_source"], "source": None}
    ]


USAGES = (
    "registre introuvable",
    "registre sans en-tête",
    "registre illisible",
    "racine qui est un fichier",
    "config nommé introuvable",
    "réglages refusés",
)


@pytest.mark.parametrize("cas", USAGES)
def test_c5_7_les_erreurs_d_usage_rendent_2(tmp_path, capsys, cas):
    vault = tmp_path / "vault"
    reg = lot_vert(vault)
    config = empire_yaml(tmp_path)
    extra: list[str] = []
    if cas == "registre introuvable":
        reg = vault / "absent.md"
    elif cas == "registre sans en-tête":
        reg = registre(
            vault / "nu.md",
            [fait("f", "sources/chaudiere.md", CITATION_ENTRETIEN)],
            entete=False,
        )
    elif cas == "registre illisible":
        reg = vault / "latin1.md"
        reg.write_bytes(
            "---\nregistre: faits\nredacteur: default\n---\n\n## f · Un fait étrange\n".encode(
                "latin-1"
            )
        )
    elif cas == "racine qui est un fichier":
        extra = ["--racine", str(vault / "sources" / "chaudiere.md")]
    elif cas == "config nommé introuvable":
        config = tmp_path / "absent.yaml"
    else:
        config = empire_yaml(tmp_path, nom="refuse.yaml", autres={"cle_inconnue": 1})
    capsys.readouterr()
    assert _verifier(reg, config, *extra) == 2
    assert capsys.readouterr().err.strip(), "la cause se nomme sur la sortie d'erreur"


def test_c5_7_les_zones_viennent_des_reglages(tmp_path, capsys):
    vault = tmp_path / "vault"
    ecrire(vault / "Perso" / "note.md", CHAUDIERE)
    reg = registre(
        vault / "faits.md", [fait("perso", "Perso/note.md", CITATION_ENTRETIEN)]
    )
    fermee = empire_yaml(tmp_path, nom="fermee.yaml", personnel=vault / "Perso")
    ouverte = empire_yaml(tmp_path, nom="ouverte.yaml", personnel=tmp_path / "Perso")
    code, rapport = lancer_json(capsys, "verifier", str(reg), "--config", str(fermee))
    assert code == 1
    assert rapport["refuses"] == [
        {"fait": "perso", "raisons": ["source_interdite"], "source": "Perso/note.md"}
    ]
    code, rapport = lancer_json(capsys, "verifier", str(reg), "--config", str(ouverte))
    assert (code, rapport["verifies"], rapport["refuses"]) == (0, ["perso"], [])


# ---------------------------------------------------------------- C5-8

MARQUE_SOURCE = "MARQUE-SOURCE-7Q2"
MARQUE_FAIT = "MARQUE-FAIT-3K9"
MARQUE_CITATION = "MARQUE-CITATION-5X1"
MARQUE_ABSENTE = "MARQUE-ABSENTE-8W4"


def _registre_marque(vault):
    ecrire(
        vault / "sources" / "note.md",
        f"Début {MARQUE_SOURCE} de la note. Le passage {MARQUE_CITATION} est cité ici.\n",
    )
    return registre(
        vault / "faits.md",
        [
            fait(
                "cite",
                "sources/note.md",
                f"Le passage {MARQUE_CITATION} est cité",
                f"Un fait {MARQUE_FAIT} bien appuyé.",
            ),
            fait(
                "faux",
                "sources/note.md",
                f"Le passage {MARQUE_ABSENTE} est cité",
                f"Un fait {MARQUE_FAIT} sans appui.",
            ),
            fait("loin", "sources/absente.md", f"Le passage {MARQUE_ABSENTE} manque"),
        ],
    )


@pytest.mark.parametrize("en_json", [False, True])
def test_c5_8_aucun_texte_ne_sort(tmp_path, capsys, en_json):
    reg = _registre_marque(tmp_path / "vault")
    capsys.readouterr()
    extra = ["--json"] if en_json else []
    assert _verifier(reg, empire_yaml(tmp_path), *extra) == 1
    flux = capsys.readouterr()
    sortie = flux.out + flux.err
    for marque in (MARQUE_SOURCE, MARQUE_FAIT, MARQUE_CITATION, MARQUE_ABSENTE):
        assert marque not in sortie, marque
    assert "faux" in sortie and "loin" in sortie


def test_c5_8_rien_ne_bouge_rien_ne_part(tmp_path, capsys, monkeypatch):
    reg = _registre_marque(tmp_path / "vault")
    config = empire_yaml(tmp_path)
    avant = empreinte_arbre(tmp_path)

    def interdit(*args, **kwargs):
        raise AssertionError("C5-8 : ni sous-processus ni connexion")

    monkeypatch.setattr(subprocess, "Popen", interdit)
    monkeypatch.setattr(os, "system", interdit)
    monkeypatch.setattr(socket, "create_connection", interdit)
    monkeypatch.setattr(socket.socket, "connect", interdit)
    assert _verifier(reg, config) == 1
    assert _verifier(reg, config, "--json") == 1
    assert module().verifier(str(reg))["faits"] == 3
    assert empreinte_arbre(tmp_path) == avant
