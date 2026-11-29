"""Paquet HS, critère HS-3 ([source privée]) : le point de retour git n'ouvre jamais un
fichier qui n'est pas ordinaire, même sous un chemin suivi.

`etat_courant` lit les octets de chaque chemin que `git ls-files --others` liste ; git ne liste
que les fichiers ordinaires et les liens. Ce test le vérifie avec une file nommée sous
`skills/`, qui bloquerait son ouverture sans fin : la lecture du chemin spécial est gardée et
fait un rouge immédiat, et le délai de git est borné. Le bac refuse de lier un socket Unix : la
file nommée tient le cas.
"""

from __future__ import annotations

import os
from pathlib import Path

from empire_harnais.releve.depot_git import PointDeRetour

SUIVIS = ("SOUL.md", "config.yaml", "profile.yaml", "skills/", "cron/jobs.json")


def test_une_file_nommee_sous_un_chemin_suivi_n_est_ni_commitee_ni_lue(
    tmp_path, poste, monkeypatch
):
    tube = poste / "skills" / "email" / "tube"
    os.mkfifo(tube)
    vraie = Path.read_bytes

    def lire(self: Path) -> bytes:
        if os.path.realpath(self) == os.path.realpath(tube):
            raise AssertionError(f"fichier spécial lu : {self}")
        return vraie(self)

    monkeypatch.setattr(Path, "read_bytes", lire)
    p = PointDeRetour(tmp_path / "releve" / "depot.git", poste, SUIVIS, delai_s=10)
    p.initialiser()
    sha = p.commit("avant")
    assert "skills/email/tube" not in p.fichiers(sha)
    assert "skills/email/tube" not in p.etat_courant()
    plan = p.plan_restauration(sha, exclus=("cron/jobs.json",))
    assert plan.a_ecrire == {} and plan.a_retirer == ()
