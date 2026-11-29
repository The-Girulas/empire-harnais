"""C8-7, C8-10, C8-11, C8-12 : l'exécution par la doublure de Hermes, et ses arrêts.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
import yaml

from .conftest import (
    MARQUE_CONFIG_SOURCE,
    MARQUE_SECRET,
    creer,
    etat,
    fausse_cle,
    faux_jeton,
    fiche_clone,
    fiche_forge,
    gestes_hermes,
    journal,
)

from .doublure_hermes import ENV_VIDE


def _env_vide() -> str:
    """Le `.env` que sème la doublure, comme Hermes (profiles_initialization.py:21)."""
    return ENV_VIDE


def _fiche(genre: str, source: Path) -> dict:
    return fiche_forge(source) if genre == "recrue" else fiche_clone()


def _reel(chemin) -> str:
    return os.path.realpath(chemin)


@pytest.mark.parametrize("genre", ["recrue", "clone"])
def test_c8_11_ce_qui_est_joue_est_ce_qui_est_rendu(
    genre, capsys, cfg, ecrire_fiche, source_forge, tmp_path
):
    fiche = ecrire_fiche(_fiche(genre, source_forge))
    code, plan = creer(capsys, fiche, cfg)
    assert code == 0, plan
    code, fait = creer(capsys, fiche, cfg, "--executer")
    assert code == 0, fait
    assert fait["donnees"]["echec"] == ""
    joues = [x["argv"] for x in journal(tmp_path)]
    assert joues == gestes_hermes(plan), (
        "les gestes joués sont exactement ceux rendus à blanc"
    )
    assert gestes_hermes(fait) == gestes_hermes(plan)


def test_c8_11_l_environnement_de_chaque_appel(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path, monkeypatch
):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "ailleurs"))
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "campagne")
    monkeypatch.setenv("HERMES_KANBAN_DB", str(tmp_path / "kanban.db"))
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 0, d
    appels = journal(tmp_path)
    assert appels
    for appel in appels:
        env = appel["env"]
        assert set(env) == {"HERMES_HOME", "HERMES_DISABLE_LAZY_INSTALLS"}, appel
        assert env["HERMES_DISABLE_LAZY_INSTALLS"] == "1"
        nom = appel["argv"][1]
        foyer = hermes if nom == "default" else hermes / "profiles" / nom
        assert _reel(env["HERMES_HOME"]) == _reel(foyer), appel


def test_c8_11_la_recrue_nait_sans_jeton_ni_routine_active(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    code, d = creer(capsys, ecrire_fiche(fiche_forge(source_forge)), cfg, "--executer")
    assert code == 0, d
    forge = hermes / "profiles" / "forge"
    assert (forge / "SOUL.md").read_text() == (source_forge / "SOUL.md").read_text()
    for rel in ("SKILL.md", "references/notes.md"):
        arme = Path("skills/empire/fiche-arme-forge") / rel
        assert (forge / arme).read_text() == (source_forge / arme).read_text()
    reglages = yaml.safe_load((forge / "config.yaml").read_text())
    assert reglages["agent"]["max_turns"] == 30
    assert reglages["agent"]["disabled_toolsets"] == ["terminal", "browser"]
    assert reglages["model"]["default"] == "meta/muse-ember"
    jobs = json.loads((forge / "cron" / "jobs.json").read_text())["jobs"]
    assert len(jobs) == 1
    assert jobs[0]["enabled"] is False and jobs[0]["state"] == "paused"
    assert jobs[0]["deliver"] == "local"
    assert (forge / ".env").read_text() == _env_vide(), (
        "le module n'écrit jamais le .env"
    )
    assert not (tmp_path / "alias").exists(), "aucun alias (--no-alias)"
    assert journal(tmp_path)[-1]["argv"] == ["-p", "forge", "status"]


def _fichiers(racine: Path):
    for dossier, _, noms in os.walk(racine):
        for nom in noms:
            yield Path(dossier) / nom


@pytest.mark.parametrize("lisibles", [False, True])
def test_c8_7_le_clone_ne_porte_aucun_secret(
    lisibles, capsys, cfg, ecrire_fiche, hermes, poste, tmp_path
):
    """Secrets illisibles : un module qui les ouvrirait échouerait. Lisibles : aucun n'est
    copié pour autant."""
    secrets_source = [
        poste / ".env", poste / ".env.bak-20261016T170203Z", poste / "auth.json",
        poste / "mcp-tokens" / "serveur.json",
    ]  # fmt: skip
    if lisibles:
        for s in secrets_source:
            s.chmod(0o600)
    avant = etat(poste)
    code, d = creer(capsys, ecrire_fiche(fiche_clone()), cfg, "--executer")
    assert code == 0, d
    clone = hermes / "profiles" / "poste-essai"
    for rel in ("SOUL.md", "memories/MEMORY.md", "memories/USER.md",
                "skills/email/courriel-imap/SKILL.md", "skills/.archive/ancien/SKILL.md"):  # fmt: skip
        assert (clone / rel).read_text() == (poste / rel).read_text(), rel
    assert not (clone / "skills" / "productivity" / "notes" / "__pycache__").exists()
    assert not (clone / "cron" / "jobs.json").exists(), "aucune routine de la source"
    assert not (clone / "plugins" / "freelance").exists(), "aucun plugin de la source"
    assert not (clone / "auth.json").exists() and not (clone / "mcp-tokens").exists()
    assert not list(clone.glob(".env.*"))
    assert MARQUE_CONFIG_SOURCE not in (clone / "config.yaml").read_text()
    assert (clone / ".env").read_text() == _env_vide()
    interdits = (MARQUE_SECRET, faux_jeton(), fausse_cle())
    for chemin in _fichiers(clone):
        texte = chemin.read_text(errors="replace")
        assert not any(s in texte for s in interdits), f"un secret dans {chemin}"
    assert etat(poste) == avant, "la source reste telle quelle"
    assert (
        yaml.safe_load((clone / "config.yaml").read_text())["agent"]["max_turns"] == 20
    )


def _arret(
    capsys, cfg, fiche, tmp_path, monkeypatch, **pannes
) -> tuple[dict, list[list[str]]]:
    for nom, valeur in pannes.items():
        monkeypatch.setenv(nom, valeur)
    code, d = creer(capsys, fiche, cfg, "--executer")
    assert code == 3, d
    assert d["donnees"]["echec"].strip(), "l'échec nomme le geste et sa raison"
    return d, [x["argv"] for x in journal(tmp_path)]


def test_c8_12_un_profil_cree_hors_de_sa_place(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path, monkeypatch
):
    """K28 : le profil né sous `profiles/chasseur/profiles/` arrête tout, juste après lui."""
    fiche = ecrire_fiche(fiche_forge(source_forge))
    _, joues = _arret(capsys, cfg, fiche, tmp_path, monkeypatch, DOUBLURE_DERIVE="1")
    assert len(joues) == 1 and joues[0][2:4] == ["profile", "create"]
    assert (hermes / "profiles" / "chasseur" / "profiles" / "forge").is_dir(), (
        "rien défait"
    )


def test_c8_12_un_config_path_autre(
    capsys, cfg, ecrire_fiche, source_forge, tmp_path, monkeypatch
):
    fiche = ecrire_fiche(fiche_forge(source_forge))
    _, joues = _arret(
        capsys, cfg, fiche, tmp_path, monkeypatch, DOUBLURE_CHEMIN_AUTRE="1"
    )
    assert joues[-1] == ["-p", "forge", "config", "path"] and len(joues) == 2


def test_c8_12_la_marque_du_repli_de_p(
    capsys, cfg, ecrire_fiche, source_forge, tmp_path, monkeypatch
):
    fiche = ecrire_fiche(fiche_forge(source_forge))
    _, joues = _arret(
        capsys, cfg, fiche, tmp_path, monkeypatch, DOUBLURE_REPLI="memory"
    )
    assert joues[-1][2:4] == ["memory", "off"], "plus aucun geste après la marque"


def test_c8_12_un_geste_qui_echoue(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path, monkeypatch
):
    fiche = ecrire_fiche(fiche_forge(source_forge))
    d, joues = _arret(
        capsys, cfg, fiche, tmp_path, monkeypatch, DOUBLURE_ECHEC="agent.max_turns"
    )
    assert joues[-1][2:5] == ["config", "set", "agent.max_turns"]
    assert "config set" in d["donnees"]["echec"]
    assert (hermes / "profiles" / "forge").is_dir(), "rien n'est défait"


@pytest.mark.parametrize(
    "panne", [{"DOUBLURE_PLATEFORME": "Telegram"}, {"DOUBLURE_JOB_ACTIF": "1"}]
)
def test_c8_12_le_status_d_apres(
    panne, capsys, cfg, ecrire_fiche, source_forge, tmp_path, monkeypatch
):
    fiche = ecrire_fiche(fiche_forge(source_forge))
    _, joues = _arret(capsys, cfg, fiche, tmp_path, monkeypatch, **panne)
    assert joues[-1] == ["-p", "forge", "status"]
