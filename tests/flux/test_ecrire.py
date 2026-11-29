"""L'écrivain unique du flux : champs permis, refus du contenu, lignes entières sous concurrence."""

from __future__ import annotations

import json
import multiprocessing
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import CHAMPS, EvenementRefuse, ecrire, valider

from .conftest import lignes_du_flux, octets_du_flux, reglages_pour

TS = "2026-10-28T14:05:00+01:00"


def evt(**champs) -> dict:
    base = {"ts": TS, "type": "outil", "source": "post_tool_call"}
    base.update(champs)
    return base


def test_les_champs_sont_ceux_du_contrat():
    attendus = (
        "ts profil board carte etape porte type statut duree_ms outil modele "
        "fournisseur tokens_entree tokens_sortie cout_usd source"
    ).split()
    assert list(CHAMPS) == attendus


def test_une_ligne_complete_est_ecrite_dans_le_fichier_du_jour(reglages):
    chemin = ecrire(
        evt(
            profil="default",
            board="chantier",
            carte="t_ab12",
            etape=3,
            porte="P2",
            statut="ok",
            duree_ms=42,
            outil="terminal",
            modele="z-ai/glm-5.3-flash",
            fournisseur="openrouter",
            tokens_entree=1200,
            tokens_sortie=80,
            cout_usd=0.0021,
        ),
        reglages,
    )
    assert chemin == Path(reglages["chemins"]["flux"]) / "2026-10-28.jsonl"
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["outil"] == "terminal" and ligne["cout_usd"] == 0.0021
    assert ligne["fournisseur"] == "openrouter"
    assert list(ligne) == [c for c in CHAMPS if c in ligne]


def test_aucun_fichier_de_verrou_a_cote_du_flux(reglages):
    ecrire(evt(), reglages)
    ecrire(evt(ts="2026-10-29T08:00:00+01:00"), reglages)
    noms = sorted(f.name for f in Path(reglages["chemins"]["flux"]).iterdir())
    assert noms == ["2026-10-28.jsonl", "2026-10-29.jsonl"]


def test_un_champ_hors_liste_est_refuse_et_rien_n_est_ecrit(reglages):
    with pytest.raises(EvenementRefuse) as refus:
        ecrire(evt(args={"command": "rm -rf /"}), reglages)
    assert "args" in str(refus.value)
    assert not Path(reglages["chemins"]["flux"]).exists() or not lignes_du_flux(
        reglages
    )


@pytest.mark.parametrize(
    "champ, valeur",
    [
        ("outil", "terminal --command 'echo secret'"),
        ("statut", "le texte d'un message"),
        ("carte", "a\nb"),
        ("modele", "x" * 400),
        ("profil", ""),
    ],
)
def test_un_contenu_deguise_en_valeur_est_refuse(reglages, champ, valeur):
    with pytest.raises(EvenementRefuse):
        ecrire(evt(**{champ: valeur}), reglages)


@pytest.mark.parametrize(
    "champ, valeur",
    [
        ("duree_ms", -1),
        ("duree_ms", True),
        ("tokens_entree", 1.5),
        ("cout_usd", "0.1"),
        ("cout_usd", float("nan")),
    ],
)
def test_un_nombre_invalide_est_refuse(reglages, champ, valeur):
    with pytest.raises(EvenementRefuse):
        ecrire(evt(**{champ: valeur}), reglages)


def test_un_secret_est_refuse(reglages):
    with pytest.raises(EvenementRefuse) as refus:
        ecrire(evt(carte="sk-or-v1-abcdefghijklmnop"), reglages)
    assert "secret" in str(refus.value)


def test_un_chemin_vers_personnel_est_refuse(reglages):
    personnel = Path(reglages["chemins"]["personnel"])
    with pytest.raises(EvenementRefuse):
        ecrire(evt(modele=f"{personnel}/x"), reglages)
    with pytest.raises(EvenementRefuse):
        ecrire(evt(modele="Empire/Prive/notes"), reglages)


def test_type_et_source_sont_obligatoires_et_ts_se_pose_seul(reglages):
    manques = valider({"ts": TS}, reglages)
    assert any("type" in m for m in manques) and any("source" in m for m in manques)
    ecrire({"type": "essai", "source": "pulse"}, reglages)
    (ligne,) = lignes_du_flux(reglages)
    assert ligne["ts"][:4].isdigit() and (
        "+" in ligne["ts"][19:] or ligne["ts"].endswith("Z")
    )


def test_le_fichier_suit_la_date_de_l_horodatage_meme_en_forme_compacte(reglages):
    chemin = ecrire(evt(ts="20261027T235959+0100"), reglages)
    assert chemin.name == "2026-10-27.jsonl"


def test_un_horodatage_sans_fuseau_est_refuse(reglages):
    with pytest.raises(EvenementRefuse):
        ecrire(evt(ts="2026-10-28T14:05:00"), reglages)


def test_un_flux_place_dans_personnel_est_refuse(reglages):
    reglages["chemins"]["flux"] = str(Path(reglages["chemins"]["personnel"]) / "Flux")
    Path(reglages["chemins"]["personnel"]).mkdir(parents=True)
    with pytest.raises(EvenementRefuse):
        ecrire(evt(), reglages)


def test_le_dossier_parent_du_flux_doit_exister(tmp_path, reglages):
    reglages["chemins"]["flux"] = str(tmp_path / "absent" / "Flux")
    with pytest.raises(FileNotFoundError):
        ecrire(evt(), reglages)


def _ecrivain(dossier: str, numero: int, nombre: int) -> None:
    """Processus réel : écrit `nombre` lignes longues dans le même flux."""
    reglages = reglages_pour(Path(dossier))
    for i in range(nombre):
        ecrire(
            {
                "ts": TS,
                "type": "essai",
                "source": "pulse",
                "profil": f"p{numero}",
                "carte": f"t_{numero}_{i}",
                "modele": "m" * 150,
                "outil": "o" * 120,
            },
            reglages,
        )


def test_quatre_processus_concurrents_donnent_des_lignes_entieres(tmp_path):
    reglages = reglages_pour(tmp_path)
    contexte = multiprocessing.get_context("spawn")
    nombre = 400
    processus = [
        contexte.Process(target=_ecrivain, args=(str(tmp_path), n, nombre))
        for n in range(4)
    ]
    for p in processus:
        p.start()
    for p in processus:
        p.join(60)
        assert p.exitcode == 0
    brut = octets_du_flux(reglages).decode("utf-8").splitlines()
    assert len(brut) == 4 * nombre
    cartes = {json.loads(ligne)["carte"] for ligne in brut}
    assert len(cartes) == 4 * nombre


LIGNE_ADVERSE = (
    '{"ts":"'
    + TS
    + '","type":"essai","carte":"t_adverse","modele":"'
    + "m" * 150
    + '","source":"pulse"}\n'
).encode("utf-8")


def _adversaire(fichier: str, moitie, pause_s: float) -> None:
    """Processus réel : prend le verrou du fichier du jour, écrit la moitié d'une ligne,
    attend, écrit le reste. C'est ce que fait la boucle de `_ajouter` après un write court."""
    import fcntl
    import os
    import time

    fd = os.open(fichier, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        coupe = len(LIGNE_ADVERSE) // 2
        os.write(fd, LIGNE_ADVERSE[:coupe])
        moitie.set()
        time.sleep(pause_s)
        os.write(fd, LIGNE_ADVERSE[coupe:])
    finally:
        os.close(fd)


def test_le_verrou_empeche_d_ecrire_au_milieu_d_une_ligne_en_cours(reglages):
    """Les essais de concurrence ci-dessus passeraient sans flock (un write en O_APPEND
    d'une ligne courte n'est pas coupé). Celui-ci ne passe qu'avec le verrou : sans lui,
    la ligne de `ecrire` tombe au milieu de la ligne adverse. Preuve rouge : retirer
    `fcntl.flock` de `_ajouter` fait échouer cet essai."""
    dossier = Path(reglages["chemins"]["flux"])
    dossier.mkdir()
    contexte = multiprocessing.get_context("spawn")
    moitie = contexte.Event()
    adverse = contexte.Process(
        target=_adversaire, args=(str(dossier / "2026-10-28.jsonl"), moitie, 0.8)
    )
    adverse.start()
    try:
        assert moitie.wait(30), "l'adversaire n'a pas pris le verrou"
        ecrire(evt(carte="t_porte"), reglages)
    finally:
        adverse.join(30)
    assert adverse.exitcode == 0
    lignes = octets_du_flux(reglages).decode("utf-8").splitlines()
    assert [json.loads(ligne)["carte"] for ligne in lignes] == ["t_adverse", "t_porte"]


def test_la_porte_publique_est_empire_harnais_flux_ecrire(reglages):
    import empire_harnais.flux as flux

    assert callable(flux.ecrire)
    flux.ecrire({"type": "garde", "source": "garde", "statut": "refuse"}, reglages)
    assert lignes_du_flux(reglages)[0]["source"] == "garde"


def test_huit_fils_d_un_meme_processus_donnent_des_lignes_entieres(reglages):
    import threading

    def ecrivain(numero: int) -> None:
        for i in range(200):
            ecrire(
                evt(profil=f"p{numero}", carte=f"t_{numero}_{i}", modele="m" * 150),
                reglages,
            )

    fils = [threading.Thread(target=ecrivain, args=(n,)) for n in range(8)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert len({ligne["carte"] for ligne in lignes_du_flux(reglages)}) == 8 * 200


@pytest.mark.parametrize("valeur", ["https://openrouter.ai/api/v1", "deux mots", 3])
def test_un_fournisseur_hors_forme_est_refuse(reglages, valeur):
    """R45 : le fournisseur est un identifiant court, comme l'outil ; ni URL ni texte."""
    with pytest.raises(EvenementRefuse) as e:
        ecrire(evt(fournisseur=valeur), reglages)
    assert any("fournisseur" in r for r in e.value.raisons)
