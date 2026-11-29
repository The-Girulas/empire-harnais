"""Le journal tient sous écritures concurrentes : une ligne entière par verdict."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from empire_harnais.garde.journal import empreinte, entree
from empire_harnais.garde.regles import Motif, Verdict

ECRIVAIN = """
import sys
from empire_harnais.garde import journal
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import Verdict
reg = construire({"garde": {"journal": sys.argv[1]}})
for i in range(int(sys.argv[2])):
    journal.consigner(reg, journal.entree("essai", Verdict(True), "Bash", sys.argv[3] * 400))
"""


def test_deux_processus_ecrivent_des_lignes_entieres(tmp_path: Path):
    chemin = tmp_path / "journal.jsonl"
    procs = [
        subprocess.Popen([sys.executable, "-c", ECRIVAIN, str(chemin), "300", lettre])
        for lettre in ("a", "b")
    ]
    assert [p.wait(timeout=120) for p in procs] == [0, 0]
    lignes = chemin.read_text().splitlines()
    assert len(lignes) == 600
    resumes = [json.loads(ligne)["resume"] for ligne in lignes]
    assert sorted(set(resumes)) == ["a" * 400, "b" * 400]


def test_une_entree_n_a_que_des_champs_sans_contenu():
    verdict = Verdict(
        False, (Motif("crontab", "crontab", "Écriture refusée.", None),), ("c2",)
    )
    ligne = entree("claude", verdict, "Bash", "crontab", "crontab -e # secret")
    assert set(ligne) == {"ts", "source", "adaptateur", "verdict", "outil", "resume", "motifs",
                          "autorisations", "empreinte"}  # fmt: skip
    assert ligne["empreinte"] == empreinte("crontab -e # secret")
    assert "secret" not in json.dumps(ligne)
