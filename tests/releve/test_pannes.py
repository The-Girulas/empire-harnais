"""Les pannes en cours de relève : rien ne reste bloqué, et rien n'est marqué défait à tort.

Le premier point d'écriture dans le profil est l'étape 3 ; avant lui, la relève n'écrit que
dans son propre dossier (et `hermes backup` pose son verrou à la racine). Les routines se
relisent, se fusionnent et s'écrivent sous le même verrou que Hermes (cron/jobs.py:290-341).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap

import pytest

from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.procedure import appliquer, defaire, preparer

from .conftest import lire_journal_doublure
from .test_procedure import CIBLES

RECLAMATION = {"at": "2026-10-29T09:00:01+01:00", "by": "hote:4242:0f0f0f0f"}


def _etat(tmp_path) -> dict:
    return json.loads((tmp_path / "releves" / "poste" / "etat.json").read_text())


def _empreinte(poste, reglages):
    return empreinte(poste, reglages["releve"]["secrets_non_lus"])


def _gener(dossier, obstacle: str) -> None:
    """Un obstacle dans le dossier de la relève : un fichier où la sauvegarde attend un dossier,
    ou un dossier où l'empreinte d'avant attend un fichier."""
    if obstacle == "sauvegarde":
        (dossier / "sauvegarde").touch()
    else:
        (dossier / "empreinte-avant.json").mkdir()


@pytest.mark.parametrize("obstacle", ["sauvegarde", "empreinte-avant.json"])
def test_une_panne_avant_le_premier_point_d_ecriture_ne_bloque_pas(
    tmp_path, source, reglages, autoriser, poste, obstacle
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    dossier = tmp_path / "releves" / "poste"
    avant = _empreinte(poste, reglages)
    _gener(dossier, obstacle)
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 1 and _etat(tmp_path)["phase"] == "interrompue"
    texte = "\n".join(r.lignes)
    assert "Rien n'a été écrit dans le profil" in texte
    assert "Pour revenir à l'état d'avant" not in texte

    r = defaire("poste", reglages, executer=True)
    assert r.code == 0, r.lignes
    assert _etat(tmp_path)["phase"] == "defaite"
    assert comparer(avant, _empreinte(poste, reglages), [], ()) == []
    constat = json.loads((dossier / "constat.json").read_text())
    assert constat["fichiers"] == len(avant["fichiers"])
    # Rien à remettre : ni redémarrage, ni écriture des routines.
    assert not any(a[2:3] == ["gateway"] for a in lire_journal_doublure(tmp_path))
    assert not (poste / "cron" / ".jobs.lock").exists()
    assert (
        preparer("poste", source, reglages, executer=True).code == 0
    )  # la relève repart


def test_une_releve_tuee_en_pleine_mise_a_jour_se_defait(
    tmp_path, source, reglages, autoriser, poste
):
    """Tuée net (SIGKILL) au premier `config set` de l'étape 3, après la pose du SOUL : le commit
    d'avant est déjà sur le disque, et le retour remet le profil octet pour octet."""
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    avant = _empreinte(poste, reglages)
    script = (
        "from empire_harnais import config\n"
        "from empire_harnais.releve.procedure import appliquer\n"
        f"appliquer('poste', config.charger({str(tmp_path / 'empire.yaml')!r}), executer=True)\n"
    )
    r = subprocess.run(
        [sys.executable, "-c", script], env={**os.environ, "DOUBLURE_TUER": "config"},
        capture_output=True, text=True, timeout=120, check=False,
    )  # fmt: skip
    assert r.returncode == -9, r.stderr
    assert (poste / "SOUL.md").read_text() == "# Le Messager\nNouveau SOUL.\n"
    etat = _etat(tmp_path)
    assert etat["phase"] == "interrompue" and etat.get("commit_avant")

    r = defaire("poste", reglages, executer=True)
    assert r.code == 0, r.lignes
    assert (poste / "SOUL.md").read_text() == "# Le Messager\nAncien SOUL.\n"
    reecrits = reglages["releve"]["reecrits_par_hermes"]
    assert comparer(avant, _empreinte(poste, reglages), reecrits, ()) == []


def test_les_routines_se_relisent_sous_le_verrou(
    tmp_path, source, reglages, autoriser, poste
):
    """Hermes tient le verrou, tire la première routine (fire_claim, next_run_at avancé), puis le
    rend : le retour arrière doit lire après lui, sinon il effacerait la réclamation et
    remettrait l'ancien next_run_at, déjà passé, et la routine tournerait deux fois."""
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True, redemarrer=False).code == 0
    chemin = poste / "cron" / "jobs.json"
    script = textwrap.dedent(f"""
        import fcntl, json, time
        f = open({str(poste / "cron" / ".jobs.lock")!r}, "a+")
        fcntl.flock(f, fcntl.LOCK_EX)
        print("tenu", flush=True)
        time.sleep(2.5)
        d = json.load(open({str(chemin)!r}, encoding="utf-8"))
        d["jobs"][0].update(fire_claim={RECLAMATION!r}, next_run_at="2026-10-29T15:00:00+01:00")
        open({str(chemin)!r}, "w", encoding="utf-8").write(json.dumps(d, indent=2, ensure_ascii=False))
        fcntl.flock(f, fcntl.LOCK_UN)
    """)
    tiers = subprocess.Popen(
        [sys.executable, "-c", script], stdout=subprocess.PIPE, text=True
    )
    assert tiers.stdout.readline().strip() == "tenu"
    r = defaire("poste", reglages, executer=True, redemarrer=False)
    tiers.wait(timeout=10)
    assert r.code == 0, r.lignes
    j = json.loads(chemin.read_text())["jobs"][0]
    assert j["id"] == "aaaaaaaaaa01"
    assert j["fire_claim"] == RECLAMATION
    assert j["next_run_at"] == "2026-10-29T15:00:00+01:00"
