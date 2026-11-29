"""Paquet I, I-11 à I-13 : le terminal par général, posé par la relève dans config.yaml, sans
`config set` et sans `.env` (fait 22 et sa déduction fausse, audit de la la spécification ; décision 1 de
le Monarque du 18/11), et ses refus (R20).

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Le montage est celui de
`conftest.py` : de vrais dossiers, un vrai git, le vrai garde, la doublure de Hermes. Le `.env`
de chaque profil y est illisible (mode 0) : la relève ne doit jamais l'ouvrir. Les réglages
chargés reçoivent `generaux.poste.terminal` dans une copie du dictionnaire, car le schéma ne
connaît pas encore la clé (intégration).

Hermes v0.22.5, relu : la politique du terminal d'un profil se bâtit du défaut, du `.env`, puis
de `config.yaml`, qui l'emporte (tools/terminal_scope.py:114-179) ; seul `config set` recopie
`terminal.*` dans le `.env` (hermes_cli/config.py:3510-3513).
"""

from __future__ import annotations

import copy
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.procedure import appliquer, defaire, preparer

from .conftest import lire_journal_doublure

CIBLES = ["profil:default", "profil:poste", "services_demarrage"]
TERMINAL = {
    "backend": "docker",
    "docker_image": "image-essai:1",
    "container_persistent": False,
    "docker_volumes": [
        "/srv/essai:/workspace/essai:ro",
        "~/src:/workspace/projets",
    ],
}


def avec_terminal(reglages: dict, table, profil: str = "poste") -> dict:
    copie = copy.deepcopy(reglages)
    generaux = copie.get("generaux") or {}
    copie["generaux"] = generaux
    generaux.setdefault(profil, {})
    generaux[profil] = {**(generaux[profil] or {}), "terminal": table}
    return copie


def faux_secret() -> str:
    """Bâti à l'exécution (le harnais refuse toute liste blanche de gitleaks) ; il répond au
    premier motif du socle `secrets.motifs`."""
    return "sk-" + "".join(("Z9y8", "X7w6", "V5u4", "T3s2"))


def _config_set_terminal(tmp_path: Path) -> list[list[str]]:
    return [
        argv
        for argv in lire_journal_doublure(tmp_path)
        if "config" in argv
        and "set" in argv
        and any(a.startswith("terminal.") for a in argv)
    ]


def _lignes_terminal(lignes: list[str]) -> list[str]:
    return [x for x in lignes if "config.yaml" in x and "terminal" in x]


def _stat(chemin: Path) -> tuple[int, int, int]:
    s = os.stat(chemin)
    return s.st_size, s.st_mtime_ns, s.st_mode


# ---------------------------------------------------------------- I-11 : le refus de config set


def test_i_11_terminal_dans_les_reglages_du_manifeste_reste_refuse(
    tmp_path, source, reglages
):
    manifeste = yaml.safe_load((source / "releve.yaml").read_text(encoding="utf-8"))
    manifeste["reglages"]["terminal.backend"] = "docker"
    (source / "releve.yaml").write_text(
        yaml.safe_dump(manifeste, allow_unicode=True), encoding="utf-8"
    )
    r = preparer("poste", source, reglages)
    assert r.code == 1
    lignes = [x for x in r.lignes if "terminal.backend" in x]
    assert lignes, r.lignes
    assert any("empire.yaml" in x and "config.yaml" in x for x in lignes), lignes
    assert not (tmp_path / "releves").exists()


# ---------------------------------------------------------------- I-12 : le terminal posé


def test_i_12_le_plan_nomme_la_pose_dans_config_yaml(tmp_path, source, reglages):
    r = preparer("poste", source, avec_terminal(reglages, TERMINAL))
    assert r.code == 0, r.lignes
    lignes = _lignes_terminal(r.lignes)
    assert lignes, r.lignes
    texte = "\n".join(lignes)
    for cle in TERMINAL:
        assert cle in texte, cle
    assert not any("config set terminal" in x for x in r.lignes), r.lignes
    assert not (tmp_path / "releves").exists()


def test_i_12_sans_la_cle_rien_au_plan(source, reglages):
    """R39, `generaux.<profil>.terminal`, seconde valeur : absente, aucune pose."""
    r = preparer("poste", source, reglages)
    assert r.code == 0, r.lignes
    assert _lignes_terminal(r.lignes) == []


def test_i_12_appliquer_pose_le_terminal_puis_defaire_le_retire(
    tmp_path, source, reglages, autoriser, poste
):
    (poste / "config.yaml").write_text(
        "model:\n  provider: openrouter\nterminal:\n  timeout: 60\n", encoding="utf-8"
    )
    regl = avec_terminal(reglages, TERMINAL)
    env_avant = _stat(poste / ".env")
    avant = empreinte(poste, regl["releve"]["secrets_non_lus"])

    assert preparer("poste", source, regl, executer=True).code == 0
    autoriser(CIBLES)
    r = appliquer("poste", regl, executer=True)
    assert r.code == 0, r.lignes

    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["terminal"] == {"timeout": 60, **TERMINAL}
    assert cfg["model"] == {"provider": "openrouter"}
    assert cfg["agent"]["max_turns"] == 60
    assert cfg["plugins"]["enabled"] == ["empire"]
    assert _stat(poste / ".env") == env_avant
    assert _config_set_terminal(tmp_path) == []

    r = defaire("poste", regl, executer=True)
    assert r.code == 0, r.lignes
    apres = empreinte(poste, regl["releve"]["secrets_non_lus"])
    assert comparer(avant, apres, regl["releve"]["reecrits_par_hermes"], ()) == []
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["terminal"] == {"timeout": 60}
    assert _stat(poste / ".env") == env_avant


def test_i_12_sans_la_cle_appliquer_ne_pose_aucun_terminal(
    tmp_path, source, reglages, autoriser, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True).code == 0
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert "terminal" not in cfg


def test_i_12_un_profil_sans_env_n_en_recoit_pas(
    tmp_path, source, reglages, autoriser, poste
):
    (poste / ".env").chmod(0o600)
    (poste / ".env").unlink()
    regl = avec_terminal(reglages, {"backend": "docker"})
    assert preparer("poste", source, regl, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", regl, executer=True).code == 0
    assert not (poste / ".env").exists()
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["terminal"] == {"backend": "docker"}


# ---------------------------------------------------------------- I-13 : les refus


def _refus(tmp_path, source, reglages, table) -> list[str]:
    r = preparer("poste", source, avec_terminal(reglages, table))
    assert r.code == 1, r.lignes
    assert not (tmp_path / "releves").exists()
    return [x for x in r.lignes if "generaux.poste.terminal" in x]


def test_i_13_une_cle_inconnue_de_hermes(tmp_path, source, reglages):
    lignes = _refus(tmp_path, source, reglages, {"backend": "docker", "imagee": "x"})
    assert any("imagee" in x for x in lignes), lignes


def test_i_13_une_valeur_a_forme_de_secret(tmp_path, source, reglages):
    secret = faux_secret()
    r = preparer(
        "poste",
        source,
        avec_terminal(reglages, {"backend": "docker", "docker_env": {"CLE": secret}}),
    )
    assert r.code == 1, r.lignes
    lignes = [x for x in r.lignes if "generaux.poste.terminal" in x]
    assert any("docker_env" in x for x in lignes), r.lignes
    assert not any(secret in x for x in r.lignes)
    assert not (tmp_path / "releves").exists()


@pytest.mark.parametrize(
    ("volume", "zone"),
    [
        ("~/empire/Prive:/data", "le registre personnel"),
        ("~/empire/Prive/affaires:/affaires:ro", "le registre personnel"),
        ("{maison}/Empire/Prive:/data", "le registre personnel"),
        ("~/empire/Banc-secret:/banc", "la partie cachée du banc"),
        ("~/empire/Banc-secret/lot/:/lot:ro", "la partie cachée du banc"),
        ("~/empire:/empire", "le registre personnel"),
        ("~:/maison", "le registre personnel"),
        ("/:/racine", "le registre personnel"),
    ],
    ids=["personnel", "personnel-dessous-ro", "personnel-absolu", "banc", "banc-dessous",
         "ancetre", "maison", "racine"],
)  # fmt: skip
def test_i_13_un_volume_qui_monte_une_zone(tmp_path, source, reglages, volume, zone):
    maison = Path(os.environ["HOME"])
    assert reglages["chemins"]["personnel"] == "~/empire/Prive"
    assert reglages["chemins"]["banc_cache"] == "~/empire/Banc-secret"
    table = {"backend": "docker", "docker_volumes": [volume.format(maison=maison)]}
    lignes = _refus(tmp_path, source, reglages, table)
    assert any("docker_volumes" in x and zone in x for x in lignes), lignes


def test_i_13_les_zones_viennent_des_reglages(tmp_path, source, reglages):
    """Les zones se lisent dans `chemins.personnel` et `chemins.banc_cache` : déplacées, le
    même volume passe, le nouveau est refusé."""
    regl = copy.deepcopy(reglages)
    regl["chemins"]["personnel"] = str(tmp_path / "ailleurs" / "Registre")
    regl["chemins"]["banc_cache"] = str(tmp_path / "ailleurs" / "Cache")
    ancien = preparer(
        "poste",
        source,
        avec_terminal(
            regl, {"backend": "docker", "docker_volumes": ["~/empire/Prive:/d"]}
        ),
    )
    assert ancien.code == 0, ancien.lignes
    neuf = _refus(
        tmp_path,
        source,
        regl,
        {"backend": "docker", "docker_volumes": [f"{tmp_path / 'ailleurs'}/Cache:/c"]},
    )
    assert any("la partie cachée du banc" in x for x in neuf), neuf


@pytest.mark.parametrize("valeur", ["docker", ["backend", "docker"], 3])
def test_i_13_une_valeur_qui_n_est_pas_une_table(tmp_path, source, reglages, valeur):
    assert _refus(tmp_path, source, reglages, valeur)
