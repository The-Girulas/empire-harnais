"""Ce qui a changé depuis J0 (extrait réel de [source privée])."""

from __future__ import annotations

import json
import os
from datetime import datetime

from empire_harnais.pulse import base
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse.recenser import recenser

from .conftest import MACHINE, reglages_pour

J0 = MACHINE / "j0-extrait.md"


def test_lecture_de_l_inventaire_j0():
    b = base.lire_inventaire_j0(J0)
    e = b["entrees"]
    assert b["hermes"] == "0.22.1+683"
    assert b["date"].startswith("2026-10-28T10:55")
    assert len([k for k in e if k.startswith("cron_hermes:")]) == 18
    assert e["cron_hermes:default:a0c744c3f4c9"]["etat"] == "en_pause"
    assert e["cron_hermes:default:8dcf5749bfc7"]["etat"] == "actif"
    assert e["crontab:mail_digest.py"]["etat"] == "actif"
    assert e["crontab:tetris.solver.agenda"]["etat"] == "commente"
    assert e["launchagents:ai.amadeus.boot"]["etat"] == "desactive"
    assert e["launchagents:com.officine.iogpu-wired-limit"]["etat"] == "installe"
    assert (
        e["launchagents:com.amadeus.officine@.amadeus-disabled-20260616"]["etat"]
        == "range"
    )


def _changements(catalogue):
    notes = rg.lire_explications(
        reglages_pour(MACHINE), str(MACHINE / "explications.yaml")
    )["changements"]
    return base.comparer(base.lire_inventaire_j0(J0), catalogue, notes)


def test_pauses_de_midi_et_doublon_retire(catalogue):
    ch = _changements(catalogue)
    etats = {
        (c["cle"], c["avant"], c["apres"])
        for c in ch["changements"]
        if c["type"] == "etat_change"
    }
    assert etats == {
        ("cron_hermes:default:8a1799f6634f", "actif", "en_pause"),
        ("cron_hermes:default:8dcf5749bfc7", "actif", "en_pause"),
        ("cron_hermes:default:c8906722d3e0", "actif", "en_pause"),
        ("crontab:mail_digest.py", "actif", "commente"),
    }
    assert ch["hermes"] == {"avant": "0.22.1+683", "apres": "0.22.5", "change": True}


def test_chaque_changement_a_sa_raison(catalogue):
    ch = _changements(catalogue)
    sans = [
        c["cle"] for c in ch["changements"] if not (c.get("note") or {}).get("raison")
    ]
    assert sans == []
    assert not [c for c in ch["changements"] if c["type"] == "disparu"]


def test_un_fichier_plus_ancien_que_la_base_est_note_automatiquement(machine, crontab):
    """git ne garde pas les dates : on pose celle du fichier (14 octobre) avant de recenser."""
    plist = machine / "launchd" / "LaunchDaemons" / "com.docker.socket.plist"
    quatorze = datetime(2026, 10, 14, 21, 38).timestamp()
    os.utime(plist, (quatorze, quatorze))
    neuf = machine / "launchd" / "LaunchDaemons" / "com.docker.vmnetd.plist"
    os.utime(neuf, (datetime(2026, 10, 29).timestamp(),) * 2)
    cat = recenser(reglages_pour(machine), crontab_texte=crontab)
    ch = {
        c["cle"]: c
        for c in base.comparer(base.lire_inventaire_j0(J0), cat, [])["changements"]
    }
    assert ch["launchagents:com.docker.socket"]["type"] == "apparu"
    assert (
        "antérieur à la base" in ch["launchagents:com.docker.socket"]["note"]["raison"]
    )
    assert (
        ch["launchagents:com.docker.vmnetd"]["note"] is None
    )  # plus récent que la base


def test_base_catalogue_json(catalogue, tmp_path):
    ancien = json.loads(json.dumps(catalogue))
    for d in ancien["declencheurs"]:
        if d["id"] == "cron_hermes:default:3712ddc75394":
            d["etat"] = "en_pause"
    ancien["declencheurs"] = [
        d for d in ancien["declencheurs"] if d["id"] != "crontab:watchdog.sh"
    ]
    fichier = tmp_path / "ancien.json"
    fichier.write_text(json.dumps(ancien), encoding="utf-8")
    ch = base.comparer(base.lire_base(fichier), catalogue, [])
    types = {(c["cle"], c["type"]) for c in ch["changements"]}
    assert types == {
        ("cron_hermes:default:3712ddc75394", "etat_change"),
        ("crontab:watchdog.sh", "apparu"),
    }
    assert ch["categories_non_comparees"] == []
