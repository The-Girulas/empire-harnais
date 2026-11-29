"""R39, part de J5 · l'essai à deux valeurs des clés `gardes.*` (lot L2)."""

from __future__ import annotations

import threading

from .montage_v2_2 import GENERAL, MOI, banc, cartes_defaut, corps, permis, refuse

ARGS_SKILL = {"action": "create", "name": "x"}


def _ecrire(tmp_path, gardes):
    espace = tmp_path / "espace"
    espace.mkdir(parents=True)
    dehors = tmp_path / "livrable"
    dehors.mkdir(parents=True)
    cartes = cartes_defaut()
    cartes[MOI] = {"status": "running", "body": corps(5)}
    b = banc(gardes, cartes=cartes, espace=espace)
    return b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"})


def test_r39_gardes__avant_p5(tmp_path):
    # reglages.py:230 : la dernière étape close avant P5. La carte est à l'étape 5.
    refuse(
        _ecrire(tmp_path / "a", {"avant_p5": {"derniere_etape": 8}}),
        "ecriture_avant_p5",
    )
    permis(_ecrire(tmp_path / "b", {"avant_p5": {"derniere_etape": 3}}))


def test_r39_gardes__delai_s():
    # reglages.py:210 : l'échéance d'un appel. La lecture de la carte met 0,5 s.
    fin = threading.Event()

    def lire(ident):
        fin.wait(0.5)
        return {"status": "done", "body": ""}

    try:
        court = banc({"delai_s": 0.1}, lire_carte=lire)
        message_court = refuse(
            court.pre("kanban_unblock", {"task_id": "t9"}), "carte_finie", panne=True
        )
        long = banc({"delai_s": 5}, lire_carte=lire)
        message_long = refuse(
            long.pre("kanban_unblock", {"task_id": "t9"}), "carte_finie"
        )
    finally:
        fin.set()
    assert "carte illisible" in message_court
    assert "carte illisible" not in message_long


def test_r39_gardes__skill_manage():
    # reglages.py:234 : les profils qui ont le droit d'appeler skill_manage.
    ouvert = banc({"skill_manage": {"permis": [GENERAL]}}, profil=GENERAL)
    permis(ouvert.pre("skill_manage", ARGS_SKILL))
    ferme = banc({"skill_manage": {"permis": []}}, profil=GENERAL)
    refuse(ferme.pre("skill_manage", ARGS_SKILL), "skill_manage")
