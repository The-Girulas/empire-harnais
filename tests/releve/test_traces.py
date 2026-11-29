"""Ce que la relève laisse derrière elle : le journal du garde, le journal chronométré, le dépôt.

Chaque refus du garde est consigné à son journal (R13), sans contenu ; le journal de la relève
porte la commande réellement jouée ; le commit d'avant ne porte aucun secret.
"""

from __future__ import annotations

import json
import subprocess

from empire_harnais.releve.procedure import appliquer, defaire, preparer

from .conftest import SECRET, lire_journal_doublure
from .test_procedure import CIBLES


def _garde(tmp_path) -> list[dict]:
    chemin = tmp_path / "garde" / "journal.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(x) for x in chemin.read_text().splitlines() if x.strip()]


def _refus(tmp_path) -> list[dict]:
    return [
        x for x in _garde(tmp_path)
        if x.get("adaptateur") == "releve" and x["verdict"] == "refuse"
    ]  # fmt: skip


def test_chaque_refus_du_plan_est_consigne_au_journal_du_garde(
    tmp_path, source, reglages
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    for executer in (False, True):
        assert appliquer("poste", reglages, executer=executer).code == 1
    refus = _refus(tmp_path)
    assert refus, "aucun refus consigné"
    assert "profil:poste" in {m["cible"] for x in refus for m in x["motifs"]}
    texte = (tmp_path / "garde" / "journal.jsonl").read_text()
    assert SECRET not in texte and "Nouveau SOUL" not in texte


def test_le_refus_du_dossier_de_releve_est_consigne(tmp_path, source, ecrire_config):
    agents = tmp_path / "maison" / "Library" / "LaunchAgents"
    agents.mkdir(parents=True)
    reglages = ecrire_config(releve={"dossier": str(agents / "releves")})
    assert preparer("poste", source, reglages, executer=True).code == 1
    codes = {m["code"] for x in _refus(tmp_path) for m in x["motifs"]}
    assert "services_demarrage" in codes


def test_la_reprise_d_une_routine_ajoutee_journalise_sa_vraie_commande(
    tmp_path, source, reglages, autoriser
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True, redemarrer=False).code == 0
    etat = json.loads((tmp_path / "releves" / "poste" / "etat.json").read_text())
    ident = etat["ajoutees"][0]["id"]
    journal = [
        json.loads(x)
        for x in (tmp_path / "releves" / "poste" / "journal.jsonl")
        .read_text()
        .splitlines()
    ]
    reprises = [
        x
        for x in journal
        if x["point"] == "routines_reprises" and "resume" in x["titre"]
    ]
    assert len(reprises) == 1
    assert f"hermes -p poste cron resume {ident}" in reprises[0]["detail"]
    assert "'<" not in reprises[0]["titre"]
    assert ["-p", "poste", "cron", "resume", ident] in lire_journal_doublure(tmp_path)


def test_le_commit_d_avant_ne_porte_aucun_secret_des_skills(
    tmp_path, source, reglages, autoriser, poste
):
    skill = poste / "skills" / "email" / "courriel-imap"
    (skill / ".envrc").write_text("export JETON=x\n")
    (skill / ".ssh").mkdir()
    (skill / ".ssh" / "id_ed25519").write_text("clé\n")
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True, redemarrer=False).code == 0
    etat = json.loads((tmp_path / "releves" / "poste" / "etat.json").read_text())
    depot = tmp_path / "releves" / "poste" / "depot.git"
    suivis = subprocess.run(
        ["git", "--git-dir", str(depot), "ls-tree", "-r", "--name-only", etat["commit_avant"]],
        capture_output=True, text=True, check=True,
    ).stdout.split()  # fmt: skip
    assert "skills/email/courriel-imap/SKILL.md" in suivis
    assert not [x for x in suivis if ".envrc" in x or ".ssh" in x]
    assert defaire("poste", reglages, executer=True, redemarrer=False).code == 0
    assert (skill / ".envrc").read_text() == "export JETON=x\n"
    assert (skill / ".ssh" / "id_ed25519").read_text() == "clé\n"
