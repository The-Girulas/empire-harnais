"""Le Hermes isolé de la suite sous la règle 11 corrigée (vague 4 bis ; seconde reprise de W1b,
manque 4).

La règle : un `HERMES_HOME` isolé emprunte le magasin d'exécution de son propriétaire,
`~/.hermes/tools`, et peut y republier le Python de la production (pm/environments.py:211-250,
`store_root` puis `_unstamped_store`). Hermes laisse un processus pointer son magasin ailleurs par
`HERMES_RUNTIME_DIR` (pm/environments.py:214-223). Donc : `HERMES_RUNTIME_DIR` sur un clone APFS
du magasin dans le dossier de l'essai, et un bac à sable qui refuse toute écriture sous
`~/.hermes`, `~/Carnet`, `~/empire`, `~/src`, `~/.config/empire`, `~/.local` et
`~/Library/LaunchAgents` (`[source privée]`).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from . import hermes_isole as hi

ATTENDUS = (".hermes", "Carnet", "Empire", "Projets", ".config/empire", ".local",
            "Library/LaunchAgents")  # fmt: skip


def test_le_bac_a_sable_nomme_chaque_dossier_de_la_regle():
    noms = {str(c.relative_to(hi.MAISON_REELLE)) for c in hi.INTERDITS}
    assert noms == set(ATTENDUS)
    profil = hi.profil_bac_a_sable()
    for chemin in hi.INTERDITS:
        if chemin.exists():
            assert f'(deny file-write* (subpath "{chemin.resolve()}"))' in profil, (
                chemin
            )


@pytest.mark.skipif(not hi.BAC_A_SABLE.is_file(), reason="sandbox-exec absent")
def test_le_bac_a_sable_refuse_vraiment_l_ecriture(tmp_path):
    """Le même profil, sur un dossier d'essai : l'écriture y est refusée, à côté elle passe.
    (Jamais d'essai d'écriture sous `~/.local` lui-même : un échec y écrirait.)"""
    interdit, permis = tmp_path / "interdit", tmp_path / "permis"
    interdit.mkdir()
    profil = hi.profil_bac_a_sable((interdit,))
    refuse = subprocess.run(
        [str(hi.BAC_A_SABLE), "-p", profil, "/bin/mkdir", str(interdit / "x")],
        capture_output=True,
        text=True,
    )
    assert refuse.returncode != 0 and "Operation not permitted" in refuse.stderr
    assert not (interdit / "x").exists()
    accepte = subprocess.run(
        [str(hi.BAC_A_SABLE), "-p", profil, "/bin/mkdir", str(permis)],
        capture_output=True,
        text=True,
    )
    assert accepte.returncode == 0 and permis.is_dir()


@hi.exige_hermes
def test_le_magasin_est_un_clone_dans_le_dossier_de_l_essai(tmp_path):
    clone = hi.cloner_magasin(tmp_path)
    assert clone == (tmp_path / "tools").resolve()
    assert (clone / "facts.json").read_bytes() == (
        hi.MAGASIN / "facts.json"
    ).read_bytes()
    assert hi.cloner_magasin(tmp_path) == clone  # une seule copie par essai


@hi.exige_hermes
def test_lancer_pose_hermes_runtime_dir_sur_le_clone(tmp_path):
    """Le script lancé par `lancer` lit son environnement : `HERMES_RUNTIME_DIR` est le clone de
    l'essai, et Hermes y résout son magasin (`pm.paths.store_root`)."""
    script = tmp_path / "magasin.py"
    script.write_text(
        "import json, os, sys\nsys.path.insert(0, sys.argv[1])\n"
        "from pm.paths import store_root\n"
        "print(json.dumps({'runtime': os.environ.get('HERMES_RUNTIME_DIR'), "
        "'magasin': str(store_root())}))\n",
        encoding="utf-8",
    )
    racine = hi.preparer_racine(tmp_path)
    rendu = hi.lancer(script, racine=racine, maison=tmp_path / "maison", cwd=tmp_path)
    clone = str((tmp_path / "tools").resolve())
    assert rendu == {"runtime": clone, "magasin": clone}
    assert Path(clone, "facts.json").is_file()
