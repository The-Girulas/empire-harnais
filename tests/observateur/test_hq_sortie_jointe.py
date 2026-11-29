"""HQ · La sortie jointe (R28) dans le vrai Hermes : les tests d'acceptation A2, A3 et la part de
l'observateur de A4. Hors du bac : `tests/observateur` est dans
`[source privée]` de la campagne ; ces tests demandent Hermes installé et
`sandbox-exec`, et se sautent sans eux.

Spécification : `[source privée]` de la campagne. Les mêmes mots :

- HQ-2. Pour toute clôture que la porte accepte, l'observateur, sur l'état d'après la clôture
  (espace effacé, pièces jointes copiées par Hermes), rend zéro manque : il lit la copie jointe.
- HQ-3. Une sortie « impossible » valide (champs communs, `raison` et `preuve` non vides) et
  jointe donne l'action « conforme » : aucune fiche au registre, aucune carte fille, aucune
  ligne de flux `sans_artefact`, aucun worker relancé.
- HQ-4. Aucune voie n'est ouverte : une sortie absente, illisible ou non jointe, ou une sortie
  « impossible » à `raison` ou `preuve` vide, reste refusée par la porte ; si une clôture passe
  hors de la porte, l'observateur la reprend (fiche et carte fille). L'observateur n'accepte
  jamais un fichier manquant au motif que Hermes l'aurait effacé : seule la copie jointe vaut
  preuve.

Chaque essai fait écrire son Tableau par le vrai Hermes, sans modèle (`scenarios_hq.py`, montage
de `tests/observateur` : `HERMES_KANBAN_HOME` jetable sous le dossier du test, `sandbox-exec`,
`complete_task` appelé en Python), puis juge sa carte par `traiter_cloture`, comme
`test_cloture.py`. Le Tableau n'est pas copié : les chemins que Hermes écrit (espace de travail,
pièces jointes) restent sous le `chemins.hermes` des réglages de l'essai.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
from pathlib import Path

import pytest

from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.traitement import traiter_cloture

from .conftest import charger, ecrire_reglages, lignes_du_flux, registre_de
from .hermes_reel import (
    BAC_A_SABLE,
    DISPONIBLE,
    ICI,
    PYTHON,
    RACINE_HERMES,
    environnement,
    exige_hermes,
    profil_bac_a_sable,
)

pytestmark = exige_hermes
BOARD = "default"


def lancer_scenario_hq(home: Path, cas: str) -> dict:
    """Lance `scenarios_hq.py` pour un cas, dans le bac à sable ; rend ce qu'il a vu du cas."""
    commande = [
        str(BAC_A_SABLE), "-p", profil_bac_a_sable(),
        str(PYTHON), "-I", "-B", str(ICI / "scenarios_hq.py"), str(RACINE_HERMES), cas,
    ]  # fmt: skip
    resultat = subprocess.run(
        commande,
        env=environnement(home),
        cwd=home.parent,
        capture_output=True,
        text=True,
        timeout=240,
    )
    assert resultat.returncode == 0, resultat.stderr[-4000:]
    return json.loads(resultat.stdout.strip().splitlines()[-1])[cas]


@pytest.fixture
def cloture(tmp_path: Path, harnais: Path):
    """`cloture(cas)` : le Tableau de ce cas écrit par le vrai Hermes sous `tmp_path/home`, et
    les réglages qui le visent ; rend (réglages, ce que le scénario a vu)."""
    if not DISPONIBLE:
        pytest.skip("Hermes installé ou sandbox-exec absent sur cette machine")

    def preparer(cas: str) -> tuple[dict, dict]:
        home = tmp_path / "home"
        home.mkdir(exist_ok=True)
        vu = lancer_scenario_hq(home, cas)
        return charger(ecrire_reglages(tmp_path), harnais), vu

    return preparer


def lire(reglages: dict, sql: str, *params) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{K.chemin_db(reglages, BOARD)}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def filles(reglages: dict, parent: str) -> list[sqlite3.Row]:
    return lire(
        reglages,
        "SELECT t.* FROM tasks t JOIN task_links l ON l.child_id = t.id WHERE l.parent_id = ?",
        parent,
    )


def pieces_jointes(reglages: dict, carte: str) -> list[sqlite3.Row]:
    return lire(reglages, "SELECT * FROM task_attachments WHERE task_id = ?", carte)


def runs(reglages: dict, carte: str) -> list[sqlite3.Row]:
    return lire(
        reglages, "SELECT * FROM task_runs WHERE task_id = ? ORDER BY id", carte
    )


def traiter(reglages: dict, vu: dict):
    return traiter_cloture(reglages, BOARD, vu["carte"], vu["run"], {})


def espace_efface(vu: dict) -> None:
    """La clôture a eu lieu, et Hermes a effacé l'espace de travail de la carte."""
    assert vu["fini"] is True, vu
    assert vu["espace_existe"] is False and not Path(vu["espace"]).exists(), vu


# ------------------------------------------------------------------ A2 (HQ-2, HQ-3)


def test_a2_la_sortie_impossible_jointe_est_conforme(cloture):
    """A2 : carte jetable à l'étape 9, `impossible.md` valide, sortie et `artifacts` déclarés.
    Après la clôture : l'espace effacé, une pièce jointe, `traiter_cloture` rend « conforme »,
    le registre des problèmes inchangé, aucune carte fille, aucune ligne de flux, aucun worker
    relancé (la carte reste close, avec son seul run)."""
    reglages, vu = cloture("jointe")
    espace_efface(vu)
    (piece,) = pieces_jointes(reglages, vu["carte"])
    pieces = (
        Path(reglages["chemins"]["hermes"]) / "kanban" / "attachments" / vu["carte"]
    )
    assert Path(piece["stored_path"]).is_file()
    assert Path(piece["stored_path"]).resolve().parent == pieces.resolve()
    avant = registre_de(reglages)

    res = traiter(reglages, vu)

    assert res.action == "conforme" and res.manques == (), res
    assert res.fiche is None and res.fille is None
    assert registre_de(reglages) == avant
    assert filles(reglages, vu["carte"]) == []
    assert lignes_du_flux(reglages) == []
    (carte,) = lire(reglages, "SELECT status FROM tasks WHERE id = ?", vu["carte"])
    assert carte["status"] == "done"
    assert [r["id"] for r in runs(reglages, vu["carte"])] == [vu["run"]]


# ------------------------------------------------------------------ A3 (HQ-4)


def test_a3_la_sortie_non_jointe_est_reprise(cloture):
    """A3 : le même sans `artifacts`, la porte contournée par l'appel direct. L'espace effacé,
    aucune pièce jointe : `traiter_cloture` rend « reprise », une fiche au registre et une carte
    fille. Le fichier manquant n'est pas accepté au motif que Hermes l'a effacé."""
    reglages, vu = cloture("non_jointe")
    espace_efface(vu)
    assert pieces_jointes(reglages, vu["carte"]) == []

    res = traiter(reglages, vu)

    assert res.action == "reprise" and res.manques, res
    assert res.fiche and res.fille, res
    assert f"## P-OBS-{BOARD}-{vu['carte']} · " in registre_de(reglages)
    (fille,) = filles(reglages, vu["carte"])
    assert fille["id"] == res.fille
    (ligne,) = lignes_du_flux(reglages)
    assert (ligne["type"], ligne["statut"], ligne["carte"]) == (
        "cloture", "sans_artefact", vu["carte"],
    )  # fmt: skip


# ------------------------------------------------------------------ A4 (HQ-4), l'observateur


@pytest.mark.parametrize("cas", ["preuve_vide", "preuve_espaces"])
def test_a4_la_preuve_vide_jointe_est_reprise_par_l_observateur(cloture, cas):
    """A4 : `impossible.md` à `preuve` vide ou faite d'espaces, joint, clos par l'appel direct :
    une pièce jointe, et l'observateur reprend, le manque nommant `preuve` : une fiche et une
    carte fille."""
    reglages, vu = cloture(cas)
    espace_efface(vu)
    assert len(pieces_jointes(reglages, vu["carte"])) == 1

    res = traiter(reglages, vu)

    assert res.action == "reprise", res
    assert any("preuve" in m for m in res.manques), res.manques
    assert res.fiche and res.fille, res
    assert f"## P-OBS-{BOARD}-{vu['carte']} · " in registre_de(reglages)
    assert len(filles(reglages, vu["carte"])) == 1
