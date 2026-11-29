"""L1-6 à L1-8 : l'écriture ancrée et réécrite, les journaux en ajout seul, le flux (R05, R33 ;
EX-234 : un statut en JSON réécrit plutôt qu'empilé).

Spécification : [source privée].
Chaque écriture reçoit des réglages pointés vers `tmp_path` : rien ne va au vrai flux.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os

import pytest

from .conftest import CARTE, JOURNAUX, OBJECTIF, PREUVE_RELATIVE, TS, ENONCE_VERIFIE
from .conftest import lignes_du_flux, reglages_pour


@pytest.fixture
def chemin(dossier):
    return dossier / f"{CARTE}.json"


def _raisons(erreur) -> str:
    return " ; ".join(erreur.value.raisons)


# ------------------------------------------------------- L1-6, l'écriture ancrée et réécrite


def test_l1_6_creer_puis_lire_rend_la_meme_empreinte(C, carnet, chemin, reglages):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)
    assert empreinte == hashlib.sha256(chemin.read_bytes()).hexdigest()
    lu, empreinte_lue = C.lire(chemin)
    assert lu == carnet
    assert empreinte_lue == empreinte


def test_l1_6_le_statut_se_reecrit_d_un_seul_tenant(
    C, carnet, chemin, reglages, dossier
):
    premiere = C.ecrire(chemin, carnet, None, reglages=reglages)
    inode = os.stat(chemin).st_ino
    suite = copy.deepcopy(carnet)
    suite["statut"].update(
        etape=10, resume="Cinq incréments sur cinq", prochaine_action="Faire relire"
    )
    suite["progression"].append({"ts": TS, "texte": "Incrément 2 : la lecture du vide"})
    seconde = C.ecrire(chemin, suite, premiere, reglages=reglages)
    objet = json.loads(chemin.read_text(encoding="utf-8"))
    assert objet == suite
    assert objet["statut"]["resume"] == "Cinq incréments sur cinq"
    assert seconde == hashlib.sha256(chemin.read_bytes()).hexdigest() != premiere
    assert os.stat(chemin).st_ino != inode, (
        "le fichier est remplacé, pas réécrit en place"
    )
    restes = sorted(p.name for p in dossier.iterdir())
    assert restes == sorted([chemin.name, PREUVE_RELATIVE.split("/")[0]]), restes


def test_l1_6_creer_un_fichier_qui_existe_leve_version_perimee(
    C, carnet, chemin, reglages
):
    C.ecrire(chemin, carnet, None, reglages=reglages)
    avant = chemin.read_bytes()
    with pytest.raises(C.VersionPerimee):
        C.ecrire(chemin, carnet, None, reglages=reglages)
    assert chemin.read_bytes() == avant


def test_l1_6_une_empreinte_perimee_leve_et_ne_change_rien(C, carnet, chemin, reglages):
    C.ecrire(chemin, carnet, None, reglages=reglages)
    avant = chemin.read_bytes()
    suite = copy.deepcopy(carnet)
    suite["statut"]["resume"] = "Un autre résumé"
    with pytest.raises(C.VersionPerimee):
        C.ecrire(chemin, suite, "0" * 64, reglages=reglages)
    assert chemin.read_bytes() == avant


def test_l1_6_une_empreinte_pour_un_fichier_absent_leve(C, carnet, chemin, reglages):
    with pytest.raises(C.VersionPerimee):
        C.ecrire(chemin, carnet, "0" * 64, reglages=reglages)
    assert not chemin.exists()


def test_l1_6_un_carnet_refuse_n_est_pas_ecrit(C, carnet, chemin, reglages):
    carnet["objectif"] = ""
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(chemin, carnet, None, reglages=reglages)
    assert not isinstance(erreur.value, C.VersionPerimee)
    assert "objectif" in _raisons(erreur)
    assert not chemin.exists()


def test_l1_6_un_carnet_refuse_laisse_la_version_en_place(C, carnet, chemin, reglages):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)
    avant = chemin.read_bytes()
    suite = copy.deepcopy(carnet)
    suite["faits"][0].pop("preuve")
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(chemin, suite, empreinte, reglages=reglages)
    assert "f1" in _raisons(erreur)
    assert chemin.read_bytes() == avant


def test_l1_6_la_carte_doit_etre_le_nom_du_fichier(C, carnet, dossier, reglages):
    autre = dossier / "t_autre.json"
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(autre, carnet, None, reglages=reglages)
    assert "carte" in _raisons(erreur)
    assert not autre.exists()


def test_l1_6_la_base_des_preuves_est_le_dossier_du_fichier(
    C, carnet, tmp_path, reglages
):
    ailleurs = tmp_path / "Ailleurs"
    ailleurs.mkdir()
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(ailleurs / f"{CARTE}.json", carnet, None, reglages=reglages)
    assert "resultats" in _raisons(erreur)


def test_l1_6_le_dossier_manquant_est_cree(C, carnet, dossier, tmp_path, reglages):
    carnet["resultats"][0]["preuve"]["chemin"] = str(dossier / PREUVE_RELATIVE)
    neuf = tmp_path / "Empire" / "Neuf" / f"{CARTE}.json"
    C.ecrire(neuf, carnet, None, reglages=reglages)
    assert C.lire(neuf)[0] == carnet


# ---------------------------------------------------------- L1-7, les journaux en ajout seul


def _entree(nom: str, n: int) -> dict:
    if nom == "decisions":
        return {"ts": TS, "decision": f"Décision {n}", "raison": f"Raison {n}"}
    if nom == "resultats":
        return {
            "ts": TS,
            "texte": f"Résultat {n}",
            "preuve": {"nature": "commande", "commande": "ls", "sortie": f"sortie {n}"},
        }
    return {"ts": TS, "texte": f"Entrée {n}"}


def _changer(entree: dict) -> dict:
    autre = copy.deepcopy(entree)
    cle = "decision" if "decision" in autre else "texte"
    autre[cle] = autre[cle] + " (retouché)"
    return autre


@pytest.fixture
def en_place(C, carnet, chemin, reglages):
    """Un carnet écrit, chaque journal à deux entrées ; rend (carnet, empreinte)."""
    for nom in JOURNAUX:
        carnet[nom] = [_entree(nom, 1), _entree(nom, 2)]
    return carnet, C.ecrire(chemin, carnet, None, reglages=reglages)


ALTERATIONS = {
    "retirer": lambda liste: liste[1:],
    "changer": lambda liste: [_changer(liste[0]), *liste[1:]],
    "reordonner": lambda liste: list(reversed(liste)),
    "vider": lambda liste: [],
}


@pytest.mark.parametrize("nom", JOURNAUX)
@pytest.mark.parametrize("alteration", sorted(ALTERATIONS))
def test_l1_7_un_journal_ne_perd_ni_ne_change_une_entree(
    C, en_place, chemin, reglages, nom, alteration
):
    carnet, empreinte = en_place
    suite = copy.deepcopy(carnet)
    suite[nom] = ALTERATIONS[alteration](suite[nom])
    avant = chemin.read_bytes()
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(chemin, suite, empreinte, reglages=reglages)
    assert not isinstance(erreur.value, C.VersionPerimee)
    assert nom in _raisons(erreur)
    assert chemin.read_bytes() == avant


@pytest.mark.parametrize("nom", JOURNAUX)
def test_l1_7_un_journal_s_allonge(C, en_place, chemin, reglages, nom):
    carnet, empreinte = en_place
    suite = copy.deepcopy(carnet)
    suite[nom].append(_entree(nom, 3))
    C.ecrire(chemin, suite, empreinte, reglages=reglages)
    assert C.lire(chemin)[0][nom][-1] == _entree(nom, 3)


def _refus_fait(C, carnet, empreinte, chemin, reglages, changer, ident):
    suite = copy.deepcopy(carnet)
    changer(suite)
    with pytest.raises(C.CarnetRefuse) as erreur:
        C.ecrire(chemin, suite, empreinte, reglages=reglages)
    assert ident in _raisons(erreur)


def test_l1_7_un_fait_ne_disparait_pas(C, carnet, chemin, reglages):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)
    _refus_fait(
        C, carnet, empreinte, chemin, reglages, lambda c: c["faits"].pop(1), "f2"
    )


def test_l1_7_l_enonce_d_un_fait_ne_change_pas(C, carnet, chemin, reglages):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)

    def changer(c):
        c["faits"][0]["enonce"] = ENONCE_VERIFIE + ", dont deux lents"

    _refus_fait(C, carnet, empreinte, chemin, reglages, changer, "f1")


def test_l1_7_un_fait_verifie_ne_redevient_pas_rapporte(C, carnet, chemin, reglages):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)

    def changer(c):
        c["faits"][0] = {
            "id": "f1",
            "enonce": ENONCE_VERIFIE,
            "marque": "rapporte",
            "origine": "memoire",
        }

    _refus_fait(C, carnet, empreinte, chemin, reglages, changer, "f1")


def test_l1_7_le_fait_rapporte_passe_verifie_avec_sa_preuve(
    C, carnet, chemin, reglages
):
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)
    suite = copy.deepcopy(carnet)
    f2 = suite["faits"][1]
    f2.pop("origine")
    f2.update(
        marque="verifie",
        preuve={
            "nature": "commande",
            "commande": "grep -c json voisin/",
            "sortie": "4",
        },
    )
    C.ecrire(chemin, suite, empreinte, reglages=reglages)
    assert C.lire(chemin)[0]["faits"][1]["marque"] == "verifie"


# --------------------------------------------------------------------------- L1-8, le flux


def test_l1_8_une_ecriture_acceptee_va_au_flux_sans_texte(C, carnet, chemin, reglages):
    C.ecrire(chemin, carnet, None, reglages=reglages)
    lignes = [
        ligne for ligne in lignes_du_flux(reglages) if ligne.get("source") == "carnet"
    ]
    assert len(lignes) == 1, lignes
    ligne = lignes[0]
    assert ligne["type"] == "carnet_ecrit"
    assert (ligne["carte"], ligne["statut"], ligne["etape"]) == (CARTE, "en_cours", 9)
    brut = json.dumps(lignes_du_flux(reglages), ensure_ascii=False)
    for texte in (OBJECTIF, ENONCE_VERIFIE, carnet["statut"]["resume"]):
        assert texte not in brut


def test_l1_8_un_refus_va_au_flux(C, carnet, chemin, reglages):
    carnet["objectif"] = ""
    with pytest.raises(C.CarnetRefuse):
        C.ecrire(chemin, carnet, None, reglages=reglages)
    lignes = lignes_du_flux(reglages)
    assert [
        (ligne["type"], ligne["source"], ligne.get("carte")) for ligne in lignes
    ] == [("carnet_refuse", "carnet", CARTE)]


def test_l1_8_un_refus_sans_carte_lisible_va_au_flux_sans_carte(
    C, carnet, chemin, reglages
):
    carnet["carte"] = "carte illisible/../x"
    with pytest.raises(C.CarnetRefuse):
        C.ecrire(chemin, carnet, None, reglages=reglages)
    lignes = lignes_du_flux(reglages)
    assert [ligne["type"] for ligne in lignes] == ["carnet_refuse"]
    assert "carte" not in lignes[0]


def test_l1_8_sans_flux_aucune_ligne(C, carnet, chemin, tmp_path):
    reglages = reglages_pour(tmp_path, carnet={"flux": False})
    C.ecrire(chemin, carnet, None, reglages=reglages)
    assert lignes_du_flux(reglages) == []
    assert C.lire(chemin)[0] == carnet


def test_l1_8_une_panne_du_flux_ne_change_pas_l_ecriture(C, carnet, chemin, tmp_path):
    panne = str(tmp_path / "absent" / "encore" / "Flux")
    reglages = reglages_pour(tmp_path, flux=panne)
    empreinte = C.ecrire(chemin, carnet, None, reglages=reglages)
    assert empreinte == hashlib.sha256(chemin.read_bytes()).hexdigest()
    assert C.lire(chemin)[0] == carnet
