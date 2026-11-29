"""V2-12 : `flux.kanban.synchroniser` lit la `kanban.db` par copie privée, jamais en place.

Spécification : `[source privée]` de la campagne, critères V212-1 à V212-6.
Le schéma est celui du Kanban synthétique (hermes_cli/kanban_db.py:776-781, 893-900, 909-917).
La recherche d'archive (`flux/archives.py:106`) est hors du paquet : aucun essai ne la fait partir.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.flux.kanban import synchroniser

from .kanban_synthetique import SCHEMA_KANBAN, T0
from .test_v2_12_montage import (
    CAS_WAL,
    CLE_PLAFOND,
    Espion,
    avec_copie,
    base_wal,
    clonage_possible,
    dossier_prive,
    empreintes,
    verifier_ouvertures,
)

EVENEMENT = (
    "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
    "VALUES (?, ?, ?, ?, ?)"
)
LIGNES = [
    ("INSERT INTO tasks VALUES ('t_w1', 'titre', 'juriste', 'done', ?)", (T0,)),
    (EVENEMENT, ("t_w1", None, "created", None, T0)),
    (EVENEMENT, ("t_w1", None, "promoted", None, T0 + 5)),
    (EVENEMENT, ("t_w1", None, "claimed", None, T0 + 10)),
    (EVENEMENT, ("t_w1", None, "completed", None, T0 + 70)),
]
DERNIER_ID = 4


@pytest.fixture
def lieu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reglages: dict):
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True, exist_ok=True)
    prive = dossier_prive(tmp_path, monkeypatch)
    return hermes, prive


def _wal(tmp_path: Path, hermes: Path, cas: str = "sans_shm"):
    return base_wal(
        hermes / "kanban.db", tmp_path / "atelier", cas, SCHEMA_KANBAN, LIGNES
    )


def _flux(reglages: dict) -> list[str]:
    dossier = Path(reglages["chemins"]["flux"])
    if not dossier.is_dir():
        return []
    return [
        ligne
        for f in sorted(dossier.glob("*.jsonl"))
        for ligne in f.read_text(encoding="utf-8").splitlines()
    ]


def _curseur(reglages: dict) -> Path:
    return Path(reglages["flux"]["kanban"]["curseurs"]) / "kanban-default.json"


@pytest.mark.parametrize("initialiser", [False, True], ids=["lots", "initialiser"])
@pytest.mark.parametrize("cas", CAS_WAL)
def test_v212_1_2_4_lue_par_copie_et_rien_ne_change_a_cote(
    cas, initialiser, tmp_path, monkeypatch, lieu, reglages
):
    hermes, prive = lieu
    ecrivain = _wal(tmp_path, hermes, cas)
    try:
        avant = empreintes(hermes)
        espion = Espion(monkeypatch)
        (rapport,) = synchroniser(reglages, board="default", initialiser=initialiser)
        assert rapport.anomalie is None
        assert rapport.curseur == DERNIER_ID
        assert json.loads(_curseur(reglages).read_text())["dernier_id"] == DERNIER_ID
        assert (_flux(reglages) == []) is initialiser
        verifier_ouvertures(espion, hermes, prive)
        assert empreintes(hermes) == avant
        assert list(prive.iterdir()) == []
    finally:
        if ecrivain is not None:
            ecrivain.close()


def test_v212_3_dossier_temporaire_sous_chemins_hermes(
    tmp_path, monkeypatch, lieu, reglages
):
    hermes, _ = lieu
    _wal(tmp_path, hermes)
    dessous = hermes / "tmp"
    dessous.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(dessous))
    espion = Espion(monkeypatch)
    (rapport,) = synchroniser(reglages, board="default")
    assert rapport.anomalie
    assert _flux(reglages) == []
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
    plafond, clonage, lue, tmp_path, monkeypatch, lieu, reglages
):
    hermes, prive = lieu
    if clonage and not clonage_possible(tmp_path, prive):
        pytest.skip("le système de fichiers de l'essai ne clone pas")
    _wal(tmp_path, hermes)
    avant = empreintes(hermes)
    dessus = config.fusionner(reglages, avec_copie(plafond, clonage))
    espion = Espion(monkeypatch)
    (rapport,) = synchroniser(dessus, board="default")
    if lue:
        assert rapport.anomalie is None
        assert rapport.curseur == DERNIER_ID
        verifier_ouvertures(espion, hermes, prive)
    else:
        assert rapport.anomalie and CLE_PLAFOND in rapport.anomalie
        assert _flux(reglages) == []
        assert not _curseur(reglages).exists()
        assert espion.ouvertures == []
    assert empreintes(hermes) == avant
    assert list(prive.iterdir()) == []


def test_v212_5_une_copie_refusee_ne_touche_pas_au_curseur_tenu(
    tmp_path, monkeypatch, lieu, reglages
):
    hermes, _ = lieu
    _wal(tmp_path, hermes)
    fichier = _curseur(reglages)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    tenu = {
        "board": "default",
        "db": str(hermes / "kanban.db"),
        "dernier_id": 2,
        "temoin": {"id": 2, "carte": "t_w1", "sorte": "promoted", "ts": T0 + 5},
    }
    fichier.write_text(json.dumps(tenu, ensure_ascii=False), encoding="utf-8")
    octets = fichier.read_bytes()
    dessus = config.fusionner(reglages, avec_copie(1, False))
    espion = Espion(monkeypatch)
    (rapport,) = synchroniser(dessus, board="default")
    assert rapport.anomalie and CLE_PLAFOND in rapport.anomalie
    assert rapport.archive is None
    assert fichier.read_bytes() == octets
    assert _flux(reglages) == []
    assert espion.ouvertures == []
