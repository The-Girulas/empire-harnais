"""Correction A de l'intégration de la vague 2 : la création (bloquant 4, arbitrages 3, 4, 7, 19).

Pièces : le rapport du Contrôleur neuf de l'intégration de la vague 2
(bloquant 4 : la création ne posait aucun terminal) et
les arbitrages du pilote de l'intégration de la vague 2 (3, 4, 7, 19).

- Arbitrage 3 : la création pose `generaux.<g>.terminal` dans le `config.yaml` de la recrue par
  l'opération de `releve/terminal.py` : jamais par `config set` (Hermes recopierait `terminal.*`
  dans le `.env`, hermes_cli/config.py:3510-3513), jamais dans un `.env`. Mêmes refus que la
  relève (les zones, `chemins.hermes` comprise ; la lecture seule du Contrôleur).
- Arbitrage 7 : `approvals.deny` fusionné pour un profil de `gardes_forge.profils`.
- Arbitrage 19 : `generaux.<g>.max_turns` lu pour les recrues.

Un clone d'essai reçoit le terminal et les réglages de sa source (`clone_de`).
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .conftest import creer, fiche_clone, fiche_forge, gestes_hermes, journal
from .doublure_hermes import ENV_VIDE

TERMINAL = {
    "backend": "docker",
    "docker_network": False,
    "container_persistent": False,
    "docker_volumes": ["/srv/atelier:/atelier"],
}


def _config(hermes: Path, profil: str) -> dict:
    return yaml.safe_load((hermes / "profiles" / profil / "config.yaml").read_text())


def _gestes_config(d: dict) -> list[dict]:
    return [g for g in d["donnees"]["gestes"] if g["genre"] == "config"]


def _sans_terminal_par_hermes(d: dict) -> None:
    for argv in gestes_hermes(d):
        assert not any(a.startswith("terminal") for a in argv), argv


# ---------------------------------------------------------------- arbitrage 3 : le terminal


def test_correction_a_3_le_plan_nomme_la_pose_du_terminal(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes
):
    cfg = ecrire_config(generaux={"forge": {"terminal": TERMINAL}})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg)
    assert code == 0, d
    poses = _gestes_config(d)
    assert len(poses) == 1, d["donnees"]["gestes"]
    assert poses[0]["terminal"] == TERMINAL
    assert Path(poses[0]["cible"]) == hermes / "profiles" / "forge" / "config.yaml"
    assert any(
        "generaux.forge.terminal" in x and "config set" in x for x in d["lignes"]
    )
    _sans_terminal_par_hermes(d)
    gestes = d["donnees"]["gestes"]
    rang = gestes.index(poses[0])
    assert gestes[-1]["argv"][2:] == ["status"] and rang < len(gestes) - 1
    sets = [
        i for i, g in enumerate(gestes) if g.get("argv", [])[2:4] == ["config", "set"]
    ]
    assert all(i < rang for i in sets), "la pose suit le dernier config set"


def test_correction_a_3_la_recrue_recoit_son_terminal_sans_env(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes, tmp_path
):
    cfg = ecrire_config(generaux={"forge": {"terminal": TERMINAL}})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 0, d
    reglages = _config(hermes, "forge")
    assert reglages["terminal"] == TERMINAL
    assert reglages["agent"]["max_turns"] == 30  # les config set d'avant restent
    assert (hermes / "profiles" / "forge" / ".env").read_text() == ENV_VIDE
    for appel in journal(tmp_path):
        assert not any(a.startswith("terminal") for a in appel["argv"]), appel


def test_correction_a_3_le_clone_recoit_le_terminal_de_sa_source(
    capsys, ecrire_config, ecrire_fiche, hermes
):
    table = {**TERMINAL, "docker_volumes": []}
    cfg = ecrire_config(generaux={"poste": {"terminal": table}})
    code, d = creer(capsys, ecrire_fiche(fiche_clone()), cfg, "--executer")
    assert code == 0, d
    assert _config(hermes, "poste-essai")["terminal"] == table


def test_correction_a_3_sans_table_aucune_pose(capsys, cfg, ecrire_fiche, source_forge):
    """R39, `generaux.<g>.terminal` : absente, aucune pose de terminal."""
    code, d = creer(
        capsys, ecrire_fiche(fiche_forge(source_forge, profil="veille")), cfg
    )
    assert code == 0, d
    assert not any("terminal" in g for g in _gestes_config(d))


def test_correction_a_b4_la_creation_refuse_un_montage_de_la_racine_de_hermes(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes, tmp_path
):
    table = {**TERMINAL, "docker_volumes": [f"{hermes}:/h:ro"]}
    cfg = ecrire_config(generaux={"forge": {"terminal": table}})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 1, d
    assert any(
        "generaux.forge.terminal" in x and "la racine de Hermes" in x
        for x in d["donnees"]["refus"]
    ), d
    assert journal(tmp_path) == [], "rien n'est lancé"
    assert not (hermes / "profiles" / "forge").exists()


def test_correction_a_3_un_reglage_terminal_de_la_fiche_est_refuse(
    capsys, cfg, ecrire_fiche, source_forge
):
    fiche = fiche_forge(source_forge, reglages={"terminal.backend": "docker"})
    code, d = creer(capsys, ecrire_fiche(fiche), cfg)
    assert code == 1, d
    assert any(
        "terminal.backend" in x and "generaux.<profil>.terminal" in x
        for x in d["donnees"]["refus"]
    ), d


# ---------------------------------------------------------------- arbitrage 4 : le Contrôleur


def test_correction_a_4_le_controleur_ne_monte_rien_en_ecriture(
    capsys, ecrire_config, ecrire_fiche, source_forge
):
    table = {**TERMINAL, "docker_volumes": ["/srv/pieces:/pieces"]}
    cfg = ecrire_config(
        profils={"controleur": "controleur"},
        generaux={"controleur": {"terminal": table}},
    )
    fiche = fiche_forge(source_forge, profil="controleur")
    code, d = creer(capsys, ecrire_fiche(fiche), cfg)
    assert code == 1, d
    assert any("lecture seule" in x for x in d["donnees"]["refus"]), d

    table = {**TERMINAL, "docker_volumes": ["/srv/pieces:/pieces:ro"]}
    cfg = ecrire_config(
        profils={"controleur": "controleur"},
        generaux={"controleur": {"terminal": table}},
    )
    code, d = creer(capsys, ecrire_fiche(fiche), cfg)
    assert code == 0, d


# ---------------------------------------------------------------- arbitrage 7 : deny


def test_correction_a_7_un_profil_garde_recoit_deny_fusionne(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes
):
    cfg = ecrire_config(gardes_forge={"profils": ["forge"]})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 0, d
    poses = _gestes_config(d)
    assert len(poses) == 1 and poses[0]["approvals_deny"], d["donnees"]["gestes"]
    deny = _config(hermes, "forge")["approvals"]["deny"]
    assert "hermes config" in deny and "hermes * profile *" in deny
    _sans_terminal_par_hermes(d)


def test_correction_a_7_un_clone_garde_recoit_deny(
    capsys, ecrire_config, ecrire_fiche, hermes
):
    cfg = ecrire_config(gardes_forge={"profils": ["poste-essai"]})
    code, d = creer(capsys, ecrire_fiche(fiche_clone()), cfg, "--executer")
    assert code == 0, d
    assert "hermes gateway" in _config(hermes, "poste-essai")["approvals"]["deny"]


def test_correction_a_7_un_profil_non_garde_ne_recoit_rien(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes
):
    cfg = ecrire_config(gardes_forge={"profils": ["atelier"]})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 0, d
    assert _gestes_config(d) == []
    assert "approvals" not in _config(hermes, "forge")


# ---------------------------------------------------------------- arbitrage 19 : max_turns


def test_correction_a_19_la_recrue_recoit_max_turns_d_empire_yaml(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes
):
    """R39, `generaux.<g>.max_turns` : 45 puis 25, chacun posé par `config set`."""
    reglages = {"model.default": "meta/muse-ember"}
    for tours in (45, 25):
        cfg = ecrire_config(generaux={"forge": {"max_turns": tours}})
        fiche = fiche_forge(source_forge, reglages=reglages)
        code, d = creer(capsys, ecrire_fiche(fiche), cfg)
        assert code == 0, d
        sets = [a[4:] for a in gestes_hermes(d) if a[2:4] == ["config", "set"]]
        assert ["agent.max_turns", str(tours)] in sets, sets


def test_correction_a_19_une_fiche_qui_le_pose_autrement_est_refusee(
    capsys, ecrire_config, ecrire_fiche, source_forge
):
    cfg = ecrire_config(generaux={"forge": {"max_turns": 45}})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg)
    assert code == 1, d
    assert any(
        "agent.max_turns" in x and "generaux.forge.max_turns" in x
        for x in d["donnees"]["refus"]
    ), d


def test_correction_a_19_une_fiche_qui_le_pose_a_l_identique_passe(
    capsys, ecrire_config, ecrire_fiche, source_forge
):
    cfg = ecrire_config(generaux={"forge": {"max_turns": 30}})
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg)
    assert code == 0, d
    sets = [a[4:] for a in gestes_hermes(d) if a[2:4] == ["config", "set"]]
    assert [s for s in sets if s[0] == "agent.max_turns"] == [["agent.max_turns", "30"]]
