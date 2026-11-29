"""K-8 et K-9 : la main courante produite depuis le flux, sans effacement ; l'exercice à part
(spec du paquet K)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import ecrire as ecrire_flux

from .montage_k import T0, UTC, Horloge, crise, declarer, dossier_crise, reglages_pour


@pytest.fixture
def reglages(tmp_path):
    return reglages_pour(tmp_path)


def iso(moment: datetime) -> str:
    return moment.isoformat(timespec="milliseconds")


def evenement(reglages, moment, **champs):
    ev = {"ts": iso(moment), "type": "outil", "source": "test"} | champs
    ecrire_flux(ev, reglages)


def produire(reglages, debut=T0 - timedelta(days=1), fin=T0 + timedelta(days=3), **k):
    return crise("main_courante").produire(debut=debut, fin=fin, reglages=reglages, **k)


def test_k_8_une_ligne_par_evenement_triee(reglages):
    evenement(
        reglages, T0 + timedelta(hours=2), profil="poste", type="message", statut="ok"
    )
    evenement(
        reglages, T0, profil="eclaireur", type="outil", outil="web_search", carte="t_1"
    )
    evenement(
        reglages, T0 + timedelta(days=1), profil="juriste", type="carte", statut="fini"
    )
    assert produire(reglages) == [
        "2027-03-01T09:00:00Z | eclaireur | outil | - | t_1 | web_search | -",
        "2027-03-01T11:00:00Z | poste | message | ok | - | - | -",
        "2027-03-02T09:00:00Z | juriste | carte | fini | - | - | -",
    ]


def test_k_8_fenetre_debut_inclus_fin_exclue(reglages):
    for h in (0, 1, 2):
        evenement(reglages, T0 + timedelta(hours=h), profil=f"p{h}")
    lignes = produire(
        reglages, debut=T0 + timedelta(hours=1), fin=T0 + timedelta(hours=2)
    )
    assert lignes == ["2027-03-01T10:00:00Z | p1 | outil | - | - | - | -"]


def test_k_8_heure_locale_rendue_en_z(reglages):
    paris = timezone(timedelta(hours=1))
    evenement(reglages, datetime(2027, 3, 1, 10, 0, tzinfo=paris), profil="poste")
    assert produire(reglages) == [
        "2027-03-01T09:00:00Z | poste | outil | - | - | - | -"
    ]


def test_k_8_ligne_illisible_jamais_tue(reglages):
    evenement(reglages, T0, profil="poste")
    fichier = Path(reglages["chemins"]["flux"]) / "2027-03-01.jsonl"
    with fichier.open("a", encoding="utf-8") as f:
        f.write("{pas du json\n")
    evenement(reglages, T0 + timedelta(minutes=1), profil="juriste")
    lignes = produire(reglages)
    assert "2027-03-01.jsonl:2 | ligne illisible" in lignes
    assert len(lignes) == 3


def test_k_8_seuls_les_fichiers_du_flux(reglages):
    evenement(reglages, T0, profil="poste")
    dossier = Path(reglages["chemins"]["flux"])
    (dossier / "notes.txt").write_text("rien\n", encoding="utf-8")
    (dossier / "brouillon.jsonl").write_text(
        json.dumps({"ts": iso(T0), "type": "faux", "source": "x"}) + "\n",
        encoding="utf-8",
    )
    assert produire(reglages) == [
        "2027-03-01T09:00:00Z | poste | outil | - | - | - | -"
    ]


def test_k_8_la_declaration_y_parait(reglages):
    declarer(reglages, Horloge(), "alerte", auteur="orchestrateur")
    assert produire(reglages) == [
        "2027-03-01T09:00:00Z | orchestrateur | crise.declaration | alerte | - | - | -"
    ]


def test_k_8_le_flux_seule_source(reglages):
    evenement(reglages, T0, profil="poste")
    registre = dossier_crise(reglages) / "registre-modes.jsonl"
    registre.parent.mkdir(parents=True, exist_ok=True)
    acte = {
        "acte": "declaration",
        "ts": "2027-03-01T09:30:00Z",
        "mode": "crise",
        "auteur": "x",
    }
    registre.write_text(json.dumps(acte) + "\n", encoding="utf-8")
    assert produire(reglages) == [
        "2027-03-01T09:00:00Z | poste | outil | - | - | - | -"
    ]


def test_k_8_ecrire_puis_ajouter_sans_effacer(reglages):
    mc = crise("main_courante")
    evenement(reglages, T0, profil="poste")
    fichier = mc.ecrire(
        nom="essai", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages
    )
    assert fichier == dossier_crise(reglages) / "main-courante" / "essai.md"
    un = fichier.read_bytes()
    texte = un.decode("utf-8")
    assert texte.splitlines()[0] == "# Main courante"
    assert "2027-03-01T09:00:00Z | poste | outil | - | - | - | -" in texte
    evenement(reglages, T0 + timedelta(hours=1), profil="juriste")
    mc.ecrire(nom="essai", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages)
    deux = fichier.read_bytes()
    assert deux.startswith(un)
    texte = deux.decode("utf-8")
    assert texte.count("| poste |") == 1
    assert texte.count("| juriste |") == 1
    assert texte.index("| poste |") < texte.index("| juriste |")
    mc.ecrire(nom="essai", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages)
    assert fichier.read_bytes() == deux


def test_k_8_ajout_garde_un_contenu_d_avant(reglages):
    mc = crise("main_courante")
    evenement(reglages, T0, profil="poste")
    fichier = mc.ecrire(
        nom="garde", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages
    )
    with fichier.open("a", encoding="utf-8") as f:
        f.write("note manuscrite du greffe\n")
    avant = fichier.read_bytes()
    evenement(reglages, T0 + timedelta(hours=1), profil="juriste")
    mc.ecrire(nom="garde", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages)
    assert fichier.read_bytes().startswith(avant)


# ------------------------------------------------------------------ K-9


def test_k_9_main_courante_reelle_sans_l_exercice(reglages):
    h = Horloge()
    declarer(reglages, h, "alerte", exercice=True)
    evenement(reglages, T0 + timedelta(minutes=1), profil="poste")
    reel = produire(reglages)
    jeu = produire(reglages, exercice=True)
    assert reel == ["2027-03-01T09:01:00Z | poste | outil | - | - | - | -"]
    assert jeu == [
        "2027-03-01T09:00:00Z | orchestrateur | crise.declaration | alerte | - | - | -",
        "2027-03-01T09:01:00Z | poste | outil | - | - | - | -",
    ]


def test_k_9_en_tete_d_exercice(reglages):
    evenement(reglages, T0, profil="poste")
    fichier = crise("main_courante").ecrire(
        nom="jeu",
        debut=T0,
        fin=T0 + timedelta(hours=3),
        reglages=reglages,
        exercice=True,
    )
    assert (
        fichier.read_text(encoding="utf-8").splitlines()[0]
        == "# Main courante · EXERCICE"
    )


def test_k_8_utc_partout(reglages):
    evenement(reglages, datetime(2027, 3, 1, 23, 30, tzinfo=UTC), profil="poste")
    assert produire(reglages)[0].startswith("2027-03-01T23:30:00Z | ")
