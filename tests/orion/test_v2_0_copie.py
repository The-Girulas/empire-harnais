"""V20-1 : orion lit chaque base de Hermes sur une copie (EX-463, fait 20).

Spécification : `[source privée]` de la campagne. La base est une vraie base
SQLite en WAL, ses cartes au `-wal` seul ; elle vit sous `chemins.hermes` (sous `tmp_path`).
Lire orion (instantané, comparateur, document de la page) ne doit rien changer dans le
dossier de la base, ni y ouvrir aucune connexion.
"""

from __future__ import annotations

import tempfile

import pytest

from . import montage_fin_a1 as M
from . import test_v2_0_montage as V

CAS = ("sans_shm", "shm_perime", "ecrivain_ouvert")


def lire_tout(reg: dict) -> dict:
    """Ce qui lit le Tableau : l'instantané, le comparateur, le document de la page."""
    inst = M.instant(reg)
    M.module("comparer").comparer(inst, reg)
    M.module("page").document(reg, maintenant=M.MAINTENANT)
    return inst


def montrer(avant: dict, apres: dict) -> str:
    noms = sorted(set(avant) | set(apres))
    return "; ".join(
        f"{n} : {'absent' if n not in avant else 'présent'} avant, "
        f"{'absent' if n not in apres else 'présent'} après"
        + ("" if avant.get(n) == apres.get(n) else " (changé)")
        for n in noms
        if avant.get(n) != apres.get(n)
    )


@pytest.mark.parametrize("complet", [False, True], ids=["a1", "complet"])
@pytest.mark.parametrize("cas", CAS)
def test_v20_1_le_dossier_de_la_base_ne_bouge_pas(tmp_path, monkeypatch, cas, complet):
    V.poser_etat(monkeypatch, tmp_path)
    cible, ecrivain = V.board_wal(tmp_path, cas)
    reg = V.reglages(tmp_path, complet=complet)
    try:
        assert V.cartes_du_seul_fichier_principal(cible, tmp_path / "temoin") == 0, (
            "la scène : les cartes ne sont qu'au -wal"
        )
        avant = V.empreintes(cible.parent)
        assert "kanban.db-wal" in avant
        inst = lire_tout(reg)
        apres = V.empreintes(cible.parent)
    finally:
        if ecrivain is not None:
            ecrivain.close()
    assert apres == avant, (
        f"le dossier de la base a changé pendant la lecture : {montrer(avant, apres)}"
    )
    tab = inst["sources"]["tableau:default"]
    assert tab["statut"] != "coupee", tab["raison"]
    assert tab["valeur"]["cartes"] == V.CARTES_WAL, "les cartes du -wal sont lues"


@pytest.mark.parametrize("complet", [False, True], ids=["a1", "complet"])
def test_v20_1_aucune_connexion_sous_chemins_hermes(tmp_path, monkeypatch, complet):
    V.poser_etat(monkeypatch, tmp_path)
    V.board_wal(tmp_path, "sans_shm")
    reg = V.reglages(tmp_path, complet=complet)
    vues = V.espion_connexions(monkeypatch)
    inst = lire_tout(reg)
    assert inst["sources"]["tableau:default"]["statut"] != "coupee"
    assert vues, "aucune connexion SQLite : le Tableau n'a pas été lu"
    hermes = tmp_path / "hermes"
    dedans = sorted({str(v) for v in vues if V.sous(v, hermes)})
    assert dedans == [], f"connexions ouvertes sous chemins.hermes : {dedans}"


def test_v20_1_le_comparateur_voit_les_cartes_du_wal(tmp_path, monkeypatch):
    V.poser_etat(monkeypatch, tmp_path)
    V.board_wal(tmp_path, "sans_shm")
    reg = V.reglages(tmp_path, complet=False)
    vues = V.espion_connexions(monkeypatch)
    inst = M.instant(reg)
    assert M.module("comparer").comparer(inst, reg) == []
    hermes = tmp_path / "hermes"
    assert [str(v) for v in vues if V.sous(v, hermes)] == [], (
        "le comparateur (comparer.py:91) ouvre la base vivante"
    )


def test_v20_1_rien_de_la_copie_ne_reste(tmp_path, monkeypatch):
    V.poser_etat(monkeypatch, tmp_path)
    provisoire = tmp_path / "provisoire"
    provisoire.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(provisoire))
    V.board_wal(tmp_path, "shm_perime")
    inst = lire_tout(V.reglages(tmp_path, complet=True))
    assert inst["sources"]["tableau:default"]["statut"] != "coupee"
    assert sorted(p.name for p in provisoire.iterdir()) == []
