"""V25-9 : le lieu d'une crise personnelle, ses documents sous Prive/ et sa main courante
hors du flux (spec du paquet V2-5, [source privée])."""

from __future__ import annotations

import copy
import json
from datetime import timedelta

import pytest

from .montage_k import (
    T0,
    Horloge,
    crise,
    declarer,
    reglages_pour,
    releve,
)


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def reglages(tmp_path):
    return reglages_pour(tmp_path, personnel__actif=True)


def contexte(reglages):
    return crise("personnelle").contexte(reglages)


def dossier_personnel(tmp_path):
    return tmp_path / "Prive" / "Crise"


def declarer_personnelle(ctx, horloge, mode="crise"):
    declencheur = {"alerte": "visible_exterieur", "crise": "enjeux_depassent"}[mode]
    return declarer(
        ctx, horloge, mode, auteur="principal", chef_cellule="proche",
        declencheurs=[declencheur],
    )  # fmt: skip


def lire_journal(dossier):
    lignes = []
    for f in sorted((dossier / "journal").glob("*.jsonl")):
        lignes += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    return lignes


@pytest.mark.parametrize("actif", [False, None])
def test_v25_9_refuse_sans_le_module_personnel(tmp_path, actif):
    r = reglages_pour(tmp_path, personnel__actif=actif)
    with pytest.raises(crise("modes").ActeRefuse):
        contexte(r)


def test_v25_9_les_reglages_recus_ne_changent_pas(reglages):
    avant = copy.deepcopy(reglages)
    ctx = contexte(reglages)
    assert reglages == avant
    assert ctx is not reglages


def test_v25_9_le_registre_sous_personnel(tmp_path, reglages, horloge):
    ctx = contexte(reglages)
    avant_empire = releve(tmp_path / "Empire")
    entree = declarer_personnelle(ctx, horloge)
    assert entree["chef_cellule"] == "proche"
    registre = dossier_personnel(tmp_path) / "registre-modes.jsonl"
    assert [
        json.loads(x) for x in registre.read_text(encoding="utf-8").splitlines()
    ] == [entree]
    assert releve(tmp_path / "Empire") == avant_empire
    assert not (tmp_path / "Empire" / "Flux").exists()


def test_v25_9_le_journal_personnel_au_format_du_flux(tmp_path, reglages, horloge):
    from empire_harnais.flux.ecrire import CHAMPS

    declarer_personnelle(contexte(reglages), horloge)
    journal = dossier_personnel(tmp_path) / "journal" / "2027-03-01.jsonl"
    assert journal.is_file()
    evenements = lire_journal(dossier_personnel(tmp_path))
    assert [e["type"] for e in evenements] == ["crise.declaration"]
    assert all(e["source"] == "crise-personnelle" for e in evenements)
    assert all(set(e) <= set(CHAMPS) for e in evenements)
    assert evenements[0]["profil"] == "principal"


def test_v25_9_dossier_de_reglage(tmp_path, horloge):
    ailleurs = tmp_path / "Prive" / "Ailleurs"
    r = reglages_pour(
        tmp_path, personnel__actif=True, crise__personnelle__dossier=str(ailleurs)
    )
    declarer_personnelle(contexte(r), horloge)
    assert (ailleurs / "registre-modes.jsonl").is_file()
    assert not dossier_personnel(tmp_path).exists()


def test_v25_9_l_etat_reel_ne_bouge_pas(reglages, horloge):
    ctx = contexte(reglages)
    declarer_personnelle(ctx, horloge)
    reg = crise("registre")
    assert reg.etat(reglages)["mode"] == "veille"
    assert reg.etat(ctx)["mode"] == "crise"


def test_v25_9_la_main_courante_personnelle(tmp_path, reglages, horloge):
    ctx = contexte(reglages)
    declarer_personnelle(ctx, horloge)
    mc = crise("main_courante")
    fin = T0 + timedelta(days=1)
    lignes = mc.produire(debut=T0, fin=fin, reglages=ctx)
    assert lignes == [
        "2027-03-01T09:00:00Z | principal | crise.declaration | crise | - | - | -"
    ]
    assert mc.produire(debut=T0, fin=fin, reglages=reglages) == []
    chemin = mc.ecrire(nom="personnelle", debut=T0, fin=fin, reglages=ctx)
    assert chemin == dossier_personnel(tmp_path) / "main-courante" / "personnelle.md"
    assert lignes[0] in chemin.read_text(encoding="utf-8")


def test_v25_9_le_rythme_juridique_ou_personnel(tmp_path, reglages, horloge):
    ctx = contexte(reglages)
    declarer_personnelle(ctx, horloge)
    p = crise("periodes")
    with pytest.raises(crise("modes").ActeRefuse):
        p.ouvrir(tempo="debut", duree="2h", reglages=ctx, horloge=horloge)
    entree = p.ouvrir(
        tempo="juridique_personnel", duree="12h", reglages=ctx, horloge=horloge
    )
    assert entree["numero"] == 1
    assert (dossier_personnel(tmp_path) / "periodes.jsonl").is_file()
    assert not (tmp_path / "Empire" / "Flux").exists()


def test_v25_9_les_actes_de_v2_5_aussi(tmp_path, reglages, horloge):
    ctx = contexte(reglages)
    declarer_personnelle(ctx, horloge)
    crise("attente").poser(
        "d1", decision="accepter l'offre", reversibilite="irreversible",
        delai_dommage="72h", demi_vie="24h", heure_limite=T0 + timedelta(days=3),
        auteur="principal", reglages=ctx, horloge=horloge,
    )  # fmt: skip
    assert (dossier_personnel(tmp_path) / "attente.jsonl").is_file()
    assert crise("attente").en_attente(reglages) == []
    assert [e["type"] for e in lire_journal(dossier_personnel(tmp_path))][-1] == (
        "crise.attente"
    )
    assert not (tmp_path / "Empire" / "Flux").exists()
