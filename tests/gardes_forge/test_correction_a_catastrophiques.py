"""Correction A de l'intégration de la vague 2, arbitrage 6 : les commandes catastrophiques
refusées à l'orchestratrice, portées par une clé neuve de l'instance, `gardes_forge.catastrophiques`.

Arbitrages du pilote : les arbitrages du pilote de l'intégration de la vague 2
(6) ; décision du principal du 18/11, « Amadeus maîtresse du Mac » (« les commandes catastrophiques
sont bloquées »).

Hermes v0.22.5, relu : un motif `approvals.deny` se compare sans casse, par `fnmatch`, à la
commande entière et à chaque commande qu'elle porte (tools/approval_floors.py:23-43) ; il bloque
avant tout mode d'approbation, yolo compris.
"""

from __future__ import annotations

import pytest

from .montage_v2_10 import (
    bloque,
    bloque_texte_entier,
    charger_detection,
    hermes_present,
    module,
)


def test_correction_a_6_le_defaut_est_une_liste_prudente():
    m = module()
    defaut = m.DEFAUTS["catastrophiques"]
    assert isinstance(defaut, list) and defaut
    assert all(isinstance(x, str) and x.strip() for x in defaut)
    assert m.lire({})["catastrophiques"] == defaut


@pytest.mark.parametrize(
    "commande",
    [
        "diskutil eraseDisk APFS Vide disk2",
        "diskutil eraseVolume APFS Vide disk2s1",
        "diskutil partitionDisk disk2 GPT APFS Vide 100%",
        "diskutil apfs deleteContainer disk3",
        "csrutil disable",
        "rm -rf /Users",
        "rm -rf /System",
        "rm -rf /Applications",
        "tmutil delete /Volumes/Sauvegarde/2026-11-01-000000",
        "sudo diskutil eraseDisk APFS Vide disk2",
        "cd /tmp && /usr/sbin/diskutil eraseVolume APFS Vide disk2s1",
    ],
)
def test_correction_a_6_le_defaut_bloque_une_commande_catastrophique(
    commande, monkeypatch
):
    if not hermes_present():
        pytest.skip("le Hermes installé est absent : son filtre ne se charge pas")
    detection = charger_detection(monkeypatch)
    assert bloque(detection, commande, module().DEFAUTS["catastrophiques"]), commande


@pytest.mark.parametrize(
    "commande",
    [
        "diskutil list",
        "diskutil info disk0",
        "rm -rf /Users/exemple/tmp/essai",
        "rm -rf ./build",
        "ls /Users",
        "tmutil listbackups",
        "git status",
    ],
)
def test_correction_a_6_le_defaut_laisse_une_commande_ordinaire(commande, monkeypatch):
    motifs = module().DEFAUTS["catastrophiques"]
    assert bloque_texte_entier(commande, motifs) is None, commande
    if hermes_present():
        assert bloque(charger_detection(monkeypatch), commande, motifs) is None, (
            commande
        )


def test_correction_a_6_la_cle_se_lit_dans_les_reglages():
    m = module()
    lu = m.lire({"gardes_forge": {"catastrophiques": ["shred *"]}})
    assert lu["catastrophiques"] == ["shred *"]
    assert m.motifs_catastrophiques(
        {"gardes_forge": {"catastrophiques": ["shred *"]}}
    ) == ["shred *"]


def test_correction_a_6_une_liste_vide_est_permise():
    """Vide : aucun motif catastrophique posé (le choix de l'instance)."""
    m = module()
    assert m.lire({"gardes_forge": {"catastrophiques": []}})["catastrophiques"] == []


@pytest.mark.parametrize("valeur", ["rm *", [""], ["  "], [3], None, {"a": "b"}])
def test_correction_a_6_une_valeur_hors_forme_est_refusee(valeur):
    m = module()
    with pytest.raises(m.ReglageRefuse, match=r"gardes_forge\.catastrophiques"):
        m.lire({"gardes_forge": {"catastrophiques": valeur}})


def test_correction_a_6_le_fragment_porte_la_cle():
    from empire_harnais import config_schema

    m = module()
    assert "catastrophiques" in m.FRAGMENT["properties"]
    assert config_schema.valider({"catastrophiques": ["shred *"]}, m.FRAGMENT) == []
    assert config_schema.valider({"catastrophiques": "shred *"}, m.FRAGMENT) != []
    assert config_schema.valider({"catastrophiques": [""]}, m.FRAGMENT) != []


def test_correction_a_6_la_fusion_garde_l_ordre_et_dedoublonne_sans_casse():
    m = module()
    sortie = m.fusionner(
        ["git push --force*", "Shred *"], ["shred *", "csrutil disable*"]
    )
    assert sortie == ["git push --force*", "Shred *", "csrutil disable*"]
    with pytest.raises(ValueError):
        m.fusionner("git push", ["x"])
    assert m.fusionner(None, ["x"]) == ["x"]
