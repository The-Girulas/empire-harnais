"""V2-12 : `flux.sessions.usage_session` lit la `state.db` par copie privée, jamais en place.

Spécification : `[source privée]` de la campagne, critères V212-1 à V212-7.
La table `sessions` reprend les colonnes que lit le module (hermes_state_common.py:461-499).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.flux.sessions import usage_session

from .test_v2_12_montage import (
    CAS_WAL,
    PLAFOND_DEFAUT,
    Espion,
    avec_copie,
    base_simple,
    base_wal,
    clonage_possible,
    dossier_prive,
    empreintes,
    taille_totale,
    verifier_ouvertures,
)

SCHEMA = (
    "CREATE TABLE sessions (id TEXT PRIMARY KEY, source TEXT, model TEXT, "
    "input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER, "
    "cache_write_tokens INTEGER, estimated_cost_usd REAL, actual_cost_usd REAL);"
)
INSERER = "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
SID = "s_au_wal"
LIGNES = [
    (INSERER, ("s_autre", "cli", "modele-a", 1, 1, 0, 0, 0.01, None)),
    (INSERER, (SID, "cli", "modele-x", 100, 20, 30, 5, 0.5, 0.25)),
]
ATTENDU = {
    "modele": "modele-x",
    "tokens_entree": 135,
    "tokens_sortie": 20,
    "cout_usd": 0.25,
}


@pytest.fixture
def lieu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reglages: dict):
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True, exist_ok=True)
    prive = dossier_prive(tmp_path, monkeypatch)
    return hermes, prive


def _wal(tmp_path: Path, state_db: Path, cas: str = "sans_shm"):
    return base_wal(state_db, tmp_path / "atelier", cas, SCHEMA, LIGNES)


@pytest.mark.parametrize("cas", CAS_WAL)
def test_v212_1_2_4_lue_par_copie_et_rien_ne_change_a_cote(
    cas, tmp_path, monkeypatch, lieu
):
    hermes, prive = lieu
    state_db = hermes / "state.db"
    ecrivain = _wal(tmp_path, state_db, cas)
    try:
        avant = empreintes(hermes)
        espion = Espion(monkeypatch)
        assert usage_session(state_db, SID, 200) == ATTENDU
        verifier_ouvertures(espion, hermes, prive)
        assert empreintes(hermes) == avant
        assert list(prive.iterdir()) == []
    finally:
        if ecrivain is not None:
            ecrivain.close()


def test_v212_1_avec_les_reglages_la_copie_est_hors_de_chemins_hermes(
    tmp_path, monkeypatch, lieu, reglages
):
    hermes, prive = lieu
    state_db = hermes / "profiles" / "juriste" / "state.db"
    _wal(tmp_path, state_db)
    avant = empreintes(state_db.parent)
    espion = Espion(monkeypatch)
    assert usage_session(state_db, SID, 200, reglages=reglages) == ATTENDU
    verifier_ouvertures(espion, hermes, prive)
    assert empreintes(state_db.parent) == avant
    assert list(prive.iterdir()) == []


def test_v212_3_dossier_temporaire_sous_le_dossier_de_la_base_sans_reglages(
    tmp_path, monkeypatch, lieu
):
    hermes, _ = lieu
    state_db = hermes / "state.db"
    _wal(tmp_path, state_db)
    dessous = hermes / "tmp"
    dessous.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(dessous))
    espion = Espion(monkeypatch)
    assert usage_session(state_db, SID, 200) == {}
    assert espion.ouvertures == []


def test_v212_3_dossier_temporaire_sous_chemins_hermes_avec_reglages(
    tmp_path, monkeypatch, lieu, reglages
):
    hermes, _ = lieu
    state_db = hermes / "profiles" / "poste" / "state.db"
    _wal(tmp_path, state_db)
    dessous = hermes / "tmp"
    dessous.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(dessous))
    espion = Espion(monkeypatch)
    assert usage_session(state_db, SID, 200, reglages=reglages) == {}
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
    state_db = hermes / "state.db"
    _wal(tmp_path, state_db)
    avant = empreintes(hermes)
    dessus = config.fusionner(reglages, avec_copie(plafond, clonage))
    espion = Espion(monkeypatch)
    rendu = usage_session(state_db, SID, 200, reglages=dessus)
    if lue:
        assert rendu == ATTENDU
        verifier_ouvertures(espion, hermes, prive)
    else:
        assert rendu == {}
        assert espion.ouvertures == []
    assert empreintes(hermes) == avant
    assert list(prive.iterdir()) == []


def test_v212_5_le_plafond_compte_le_wal_et_l_egalite_est_permise(
    tmp_path, monkeypatch, lieu, reglages
):
    hermes, prive = lieu
    state_db = hermes / "state.db"
    _wal(tmp_path, state_db)
    total = taille_totale(state_db)
    assert total > state_db.stat().st_size
    espion = Espion(monkeypatch)
    juste = config.fusionner(reglages, avec_copie(total, False))
    assert usage_session(state_db, SID, 200, reglages=juste) == ATTENDU
    verifier_ouvertures(espion, hermes, prive)
    espion.ouvertures.clear()
    sous = config.fusionner(reglages, avec_copie(total - 1, False))
    assert usage_session(state_db, SID, 200, reglages=sous) == {}
    assert espion.ouvertures == []


def test_v212_6_le_plafond_par_defaut_est_64_mio(tmp_path, monkeypatch, lieu, reglages):
    hermes, prive = lieu
    petite = hermes / "profiles" / "controleur" / "state.db"
    _wal(tmp_path, petite)
    grosse = hermes / "state.db"
    base_simple(
        grosse,
        SCHEMA + "CREATE TABLE lest (b BLOB);",
        [*LIGNES, ("INSERT INTO lest VALUES (zeroblob(?))", (PLAFOND_DEFAUT + 1,))],
    )
    assert taille_totale(grosse) > PLAFOND_DEFAUT
    sans_clonage = config.fusionner(reglages, avec_copie(None, False))
    espion = Espion(monkeypatch)
    assert usage_session(grosse, SID, 200, reglages=sans_clonage) == {}
    assert espion.ouvertures == []
    assert usage_session(petite, SID, 200, reglages=sans_clonage) == ATTENDU
    verifier_ouvertures(espion, hermes, prive)


@pytest.mark.parametrize(
    "dessus",
    [
        avec_copie("64", False),
        avec_copie(-1, False),
        avec_copie(True, False),
        avec_copie(1.5, False),
        avec_copie(1073741824, "oui"),
        avec_copie(1073741824, 1),
    ],
    ids=["plafond_texte", "plafond_negatif", "plafond_booleen", "plafond_reel",
         "clonage_texte", "clonage_entier"],
)  # fmt: skip
def test_v212_7_une_valeur_refusee_ne_lit_rien(
    dessus, tmp_path, monkeypatch, lieu, reglages
):
    hermes, _ = lieu
    state_db = hermes / "state.db"
    _wal(tmp_path, state_db)
    espion = Espion(monkeypatch)
    rendu = usage_session(
        state_db, SID, 200, reglages=config.fusionner(reglages, dessus)
    )
    assert rendu == {}
    assert espion.ouvertures == []
