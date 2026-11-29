"""Pulse lit `kanban diagnostics` à chaque relevé et le note (W2, R62).

`hermes kanban --board <b> diagnostics --json` (hermes_cli/kanban_parser.py:268-273 ;
hermes_cli/kanban.py:629-689) rend une ligne par carte signalée, `{task_id, title, status,
assignee, diagnostics: [Diagnostic.to_dict()]}`, puis une ligne de queue sans carte
(`task_id` null, `dispatch_profiles`). Un diagnostic porte `kind`, `severity`, `title`,
`detail`, `actions`, `count`, `data`… (hermes_cli/kanban_diagnostics.py:48-64). Pulse n'en garde
que la carte, son statut, le type, la gravité et le compte : le titre de la carte et le texte
des diagnostics sont du contenu, jamais gardés. Le vrai Hermes écrit le Tableau et rend la sortie
dans test_le_releve_reel_note_les_diagnostics_du_tableau.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from empire_harnais.pulse import diagnostics as D
from empire_harnais.pulse import ecarts, releve
from empire_harnais.pulse.rendu import rendre_ecarts

from .conftest import MACHINE

SORTIE = json.dumps(
    [
        {
            "task_id": "t_0a1b2c3d",
            "title": "CONTENU-TITRE",
            "status": "blocked",
            "assignee": "juriste",
            "diagnostics": [
                {
                    "kind": "repeated_failures",
                    "severity": "error",
                    "title": "Agent spawn failed x2: CONTENU-ERREUR",
                    "detail": "CONTENU-DETAIL",
                    "actions": [
                        {
                            "kind": "cli_hint",
                            "label": "x",
                            "payload": {"command": "CONTENU"},
                        }
                    ],
                    "first_seen_at": 1,
                    "last_seen_at": 2,
                    "count": 2,
                    "run_id": None,
                    "data": {"error": "CONTENU"},
                }
            ],
        },
        {"task_id": None, "dispatch_profiles": ["CONTENU-PROFILS"], "diagnostics": []},
    ]
)


def test_la_reduction_ne_garde_ni_titre_ni_texte():
    reduit = D.reduire(SORTIE)
    assert json.loads(reduit) == [
        {"carte": "t_0a1b2c3d", "statut": "blocked", "kind": "repeated_failures",
         "severite": "error", "nombre": 2}
    ]  # fmt: skip
    assert "CONTENU" not in reduit


@pytest.mark.parametrize(
    "brut", ["", "pas du json", "{}", "[1, 2]", '[{"task_id": "x y"}]']
)
def test_une_sortie_illisible_est_dite(brut):
    with pytest.raises(D.SortieIllisible):
        D.reduire(brut)


def test_le_releve_analyse_porte_les_diagnostics():
    textes = {
        "kanban-boards.txt": "default\n",
        "diagnostics-default.txt": D.reduire(SORTIE),
        "diagnostics-chantier.txt": "# commande en échec : hermes (TimeoutExpired)\n",
    }
    analyse = releve.analyser(textes)
    assert analyse["diagnostics"] == {"default": json.loads(D.reduire(SORTIE))}
    assert "diagnostics-chantier.txt" in analyse["illisibles"]


def test_les_diagnostics_sont_notes_au_rapport_sans_compter_comme_ecarts(catalogue):
    analyse = releve.analyser({**releve.lire(MACHINE / "releve"),
                               "diagnostics-default.txt": D.reduire(SORTIE)})  # fmt: skip
    rapport = ecarts.comparer(catalogue, analyse, [], ["kanban"])
    assert rapport["diagnostics"] == {
        "lus": ["default"],
        "signalements": 1,
        "par_board": {"default": json.loads(D.reduire(SORTIE))},
    }
    assert rapport["resume"]["total"] == len(rapport["ecarts"])
    md = rendre_ecarts({**rapport, "releve_du": "x"})
    assert "## Diagnostics du Tableau" in md and "repeated_failures" in md
    assert "t_0a1b2c3d" in md and "CONTENU" not in md


def test_un_releve_sans_diagnostics_le_dit(catalogue):
    rapport = ecarts.comparer(
        catalogue, releve.analyser(releve.lire(MACHINE / "releve")), [], ["kanban"]
    )
    assert rapport["diagnostics"] == {"lus": [], "signalements": 0, "par_board": {}}
    assert "non relevés" in rendre_ecarts({**rapport, "releve_du": "x"})


def test_la_ligne_de_la_commande_dit_les_diagnostics():
    assert D.ligne({"lus": [], "signalements": 0, "par_board": {}}) == (
        "diagnostics du Tableau : non relevés"
    )
    assert D.ligne(
        {"lus": ["default"], "signalements": 0, "par_board": {"default": []}}
    ) == ("diagnostics du Tableau : aucun signalement (1 board lu)")
    resume = {"lus": ["default", "chantier"], "signalements": 1,
              "par_board": {"default": json.loads(D.reduire(SORTIE)), "chantier": []}}  # fmt: skip
    assert D.ligne(resume) == (
        "diagnostics du Tableau : 1 signalement sur 2 boards lus (default : repeated_failures t_0a1b2c3d)"
    )


# ---------------------------------------------------------------- le vrai Hermes

DEPOT = Path(__file__).resolve().parents[2]
OBSERVATEUR = DEPOT / "tests" / "observateur"
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
INTERDITS = [
    MAISON / n for n in (".hermes", "Carnet", "Empire", "Projets", "Library/LaunchAgents")
]


def interprete_passerelle() -> Path | None:
    """L'interpréteur de la passerelle (environnement le plus récent sous ~/.hermes/installs)."""
    envs = sorted((MAISON / ".hermes" / "installs").glob("*/environments/*/"),
                  key=lambda d: d.stat().st_mtime, reverse=True)  # fmt: skip
    return next(
        (e / "venv/bin/python" for e in envs if (e / "venv/bin/python").is_file()), None
    )


PYTHON = interprete_passerelle()


def bac() -> list[str]:
    profil = "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{c.resolve()}"))' for c in INTERDITS if c.exists()
    )
    return [str(BAC_A_SABLE), "-p", profil, str(PYTHON), "-I", "-B"]


@pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)
def test_le_releve_reel_note_les_diagnostics_du_tableau(
    tmp_path, monkeypatch, reglages
):
    """Un Tableau jetable écrit par le vrai Hermes (une carte bloquée après deux lancements
    ratés), puis le relevé de Pulse, avec pour commande hermes le vrai gestionnaire de
    `hermes kanban` (lanceur des essais de l'observateur), dans le bac à sable."""
    home = tmp_path / "home"
    home.mkdir()
    env = {"HOME": str(MAISON), "PATH": "/usr/bin:/bin", "LANG": "fr_FR.UTF-8",
           "HERMES_HOME": str(home), "HERMES_KANBAN_HOME": str(home),
           "PYTHONDONTWRITEBYTECODE": "1"}  # fmt: skip
    fini = subprocess.run(
        [*bac(), str(OBSERVATEUR / "scenarios.py"), str(RACINE_HERMES), "diagnostics"],
        env=env, cwd=tmp_path, capture_output=True, text=True, timeout=240,
    )  # fmt: skip
    assert fini.returncode == 0, fini.stderr[-3000:]
    carte = json.loads(fini.stdout.strip().splitlines()[-1])["carte"]
    for cle, valeur in env.items():
        monkeypatch.setenv(cle, valeur)
    # Depuis M10 (fca780f, [source privée], M10-1 et M10-2), l'appel de
    # hermes du relevé n'hérite d'aucune variable HERMES_* : HERMES_HOME y vient de
    # `chemins.hermes` (garde/profil_hermes.py, `environnement`). Le Tableau jetable y est donc
    # nommé, et non plus seulement dans l'environnement.
    reglages = {**reglages, "pulse": {**reglages["pulse"], "sources": ["kanban"]},
                "chemins": {**reglages["chemins"], "hermes": str(home)},
                "commandes": {"hermes": [*bac(), str(OBSERVATEUR / "lanceur_hermes.py"),
                                         str(RACINE_HERMES)]}}  # fmt: skip
    textes = releve.capturer(reglages)
    assert sorted(textes) == ["diagnostics-default.txt", "kanban-boards.txt"]
    (signal,) = json.loads(textes["diagnostics-default.txt"])
    assert (signal["carte"], signal["kind"], signal["statut"]) == (
        carte, "repeated_failures", "blocked",
    )  # fmt: skip
    assert "échoue" not in textes["diagnostics-default.txt"]
    assert "lancement refusé" not in textes["diagnostics-default.txt"]
    assert os.environ["HERMES_HOME"] == str(home)
