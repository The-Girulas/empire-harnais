"""V2-12 : `routines.tableau.lire_board` lit la base du board par copie privée, jamais en place.

Spécification : `[source privée]` de la campagne, critères V212-1 à V212-7.
Le schéma est `donnees/tableau.sql` (hermes_cli/kanban_db.py:776-971). Les montages sont ceux
de `tests/flux/test_v2_12_montage.py`, chargés par leur chemin.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.routines.tableau import lire_board

from .tableau import DONNEES, T0


def _montage():
    chemin = Path(__file__).resolve().parents[1] / "flux" / "test_v2_12_montage.py"
    spec = importlib.util.spec_from_file_location("montage_v2_12_routines", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = _montage()

SCHEMA = (DONNEES / "tableau.sql").read_text(encoding="utf-8")
CARTE = (
    "INSERT INTO tasks (id, title, assignee, status, created_by, created_at) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)
ABONNE = (
    "INSERT INTO kanban_notify_subs (task_id, platform, chat_id, thread_id, chat_type, "
    "delivery_mode, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
)
EVENEMENT = (
    "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
    "VALUES (?, ?, ?, ?, ?)"
)
LIGNES = [
    (CARTE, ("w1", "Carte d'essai", "default", "blocked", "default", T0)),
    (CARTE, ("w2", "Carte d'essai", "default", "done", "default", T0 + 1)),
    (ABONNE, ("w1", "discord", "salon-essai", "", "dm", "notify+wake", T0)),
    (EVENEMENT, ("w1", None, "created", None, T0)),
    (EVENEMENT, ("w1", None, "blocked", json.dumps({"kind": "x"}), T0 + 60)),
]


@pytest.fixture
def lieu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scene):
    prive = M.dossier_prive(tmp_path, monkeypatch)
    return scene.hermes, prive


def _wal(tmp_path: Path, hermes: Path, cas: str = "sans_shm"):
    return M.base_wal(hermes / "kanban.db", tmp_path / "atelier", cas, SCHEMA, LIGNES)


def _verifier_board(board) -> None:
    assert board is not None
    assert set(board.cartes) == {"w1", "w2"}
    assert [c.ident for c in board.ouvertes()] == ["w1"]
    assert board.abonnees == {"w1"}
    assert board.comptes[("w1", "blocked")] == 1
    assert board.evenements == [(1, "w1", "created"), (2, "w1", "blocked")]


@pytest.mark.parametrize("cas", M.CAS_WAL)
def test_v212_1_2_4_lue_par_copie_et_rien_ne_change_a_cote(
    cas, tmp_path, monkeypatch, lieu, scene
):
    hermes, prive = lieu
    ecrivain = _wal(tmp_path, hermes, cas)
    try:
        avant = M.empreintes(hermes)
        espion = M.Espion(monkeypatch)
        _verifier_board(lire_board(scene.reglages, "default", depuis=0))
        M.verifier_ouvertures(espion, hermes, prive)
        assert M.empreintes(hermes) == avant
        assert list(prive.iterdir()) == []
    finally:
        if ecrivain is not None:
            ecrivain.close()


def test_v212_1_un_board_nomme_est_lu_par_copie(tmp_path, monkeypatch, lieu, scene):
    hermes, prive = lieu
    base = hermes / "kanban" / "boards" / "campagne" / "kanban.db"
    M.base_wal(base, tmp_path / "atelier", "sans_shm", SCHEMA, LIGNES)
    avant = M.empreintes(base.parent)
    espion = M.Espion(monkeypatch)
    _verifier_board(lire_board(scene.reglages, "campagne", depuis=0))
    M.verifier_ouvertures(espion, hermes, prive)
    assert M.empreintes(base.parent) == avant
    assert list(prive.iterdir()) == []


def test_v212_3_dossier_temporaire_sous_chemins_hermes(
    tmp_path, monkeypatch, lieu, scene
):
    hermes, _ = lieu
    _wal(tmp_path, hermes)
    dessous = hermes / "tmp"
    dessous.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(dessous))
    espion = M.Espion(monkeypatch)
    with pytest.raises(OSError):
        lire_board(scene.reglages, "default", depuis=0)
    assert espion.ouvertures == []


@pytest.mark.parametrize(
    ("plafond", "clonage", "lue"),
    [
        (1, False, False),
        (1073741824, False, True),
        (1, True, True),
    ],
    ids=["plafond_1_sans_clonage", "plafond_1Gio_sans_clonage", "plafond_1_clonage"],
)
def test_v212_5_6_les_deux_valeurs_de_chaque_cle(
    plafond, clonage, lue, tmp_path, monkeypatch, lieu, scene
):
    hermes, prive = lieu
    if clonage and not M.clonage_possible(tmp_path, prive):
        pytest.skip("le système de fichiers de l'essai ne clone pas")
    _wal(tmp_path, hermes)
    avant = M.empreintes(hermes)
    reglages = config.fusionner(scene.reglages, M.avec_copie(plafond, clonage))
    espion = M.Espion(monkeypatch)
    if lue:
        _verifier_board(lire_board(reglages, "default", depuis=0))
        M.verifier_ouvertures(espion, hermes, prive)
    else:
        with pytest.raises(OSError, match=M.CLE_PLAFOND.replace(".", r"\.")):
            lire_board(reglages, "default", depuis=0)
        assert espion.ouvertures == []
    assert M.empreintes(hermes) == avant
    assert list(prive.iterdir()) == []


@pytest.mark.parametrize(
    ("dessus", "cle"),
    [
        (M.avec_copie("64", False), M.CLE_PLAFOND),
        (M.avec_copie(-1, False), M.CLE_PLAFOND),
        (M.avec_copie(True, False), M.CLE_PLAFOND),
        (M.avec_copie(1.5, False), M.CLE_PLAFOND),
        (M.avec_copie(1073741824, "oui"), M.CLE_CLONAGE),
        (M.avec_copie(1073741824, 1), M.CLE_CLONAGE),
    ],
    ids=["plafond_texte", "plafond_negatif", "plafond_booleen", "plafond_reel",
         "clonage_texte", "clonage_entier"],
)  # fmt: skip
def test_v212_7_une_valeur_refusee_leve_et_nomme_la_cle(
    dessus, cle, tmp_path, monkeypatch, lieu, scene
):
    hermes, _ = lieu
    _wal(tmp_path, hermes)
    espion = M.Espion(monkeypatch)
    with pytest.raises(OSError, match=cle.replace(".", r"\.")):
        lire_board(config.fusionner(scene.reglages, dessus), "default", depuis=0)
    assert espion.ouvertures == []
