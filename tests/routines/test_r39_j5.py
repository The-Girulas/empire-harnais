"""R39, part de J5 · l'essai à deux valeurs des clés du lot L2 lues par les routines."""

from __future__ import annotations

import calendar
import subprocess

import pytest

from empire_harnais.routines import enlisement
from empire_harnais.routines.tableau import lire_board

from .test_fin_p2_montage import (
    DEBUT,
    ECHEANCE,
    JOUR,
    T0,
    bloc,
    briefer,
    ecrire_registre,
    fuseau,  # noqa: F401 (montage)
    gestes,
    scene_effet,
    statuts,
    sur,
)
from .test_v2_6_montage import (
    Doublure,
    actes_de,
    avec,
    charger,
    compactions,
    interdit,
    lus_de,
)

EFFET = "Effet :"


def _ligne(lignes: list[str], prefixe: str) -> str:
    (ligne,) = [x for x in lignes if x.startswith(prefixe)]
    return ligne


@pytest.mark.usefixtures("fuseau")
def test_r39_effet__campagne(routines, tmp_path):
    # effet.py:137 : l'échéance de la campagne donne la limite de la prévision de délai.
    scene, reglages, _ = scene_effet(tmp_path, verifies=3, campagne=True)
    gestes(scene, T0 - JOUR, 4, 9)
    courte = sur(
        reglages, {"effet": {"campagne": {"debut": DEBUT, "echeance": ECHEANCE}}}
    )
    longue = sur(
        reglages, {"effet": {"campagne": {"debut": DEBUT, "echeance": "2026-12-31"}}}
    )
    prefixe = "- Prévision de délai : "
    premiere = _ligne(bloc(briefer(routines, courte, scene, T0 + JOUR), EFFET), prefixe)
    seconde = _ligne(bloc(briefer(routines, longue, scene, T0 + JOUR), EFFET), prefixe)
    assert premiere.endswith("limite le 2026-11-16 : dans la tolérance")
    assert seconde.endswith("limite le 2027-01-30 : dans la tolérance")


@pytest.mark.usefixtures("fuseau")
def test_r39_effet__recette(routines, tmp_path):
    # effet.py:111 : le registre de recette compté. Deux registres, 3 puis 4 vérifiés sur 6.
    scene, reglages, premier = scene_effet(tmp_path, verifies=3, total=6)
    second = ecrire_registre(tmp_path / "vault" / "autre.md", statuts(4, 6))
    autre = sur(reglages, {"effet": {"recette": str(second)}})
    prefixe = "- Parcours vérifiés : "
    un = _ligne(bloc(briefer(routines, reglages, scene, T0 + JOUR), EFFET), prefixe)
    deux = _ligne(bloc(briefer(routines, autre, scene, T0 + 2 * JOUR), EFFET), prefixe)
    assert un == "- Parcours vérifiés : 3 sur 6 (premier relevé)"
    assert deux == "- Parcours vérifiés : 4 sur 6 (+1 depuis le dernier briefing)"
    assert premier != second


def test_r39_enlisement__delai_commande_s(scene, monkeypatch):
    # enlisement.py:35 : le délai de chaque commande. Une commande qui met 3 s (simulée).
    def lent(argv, **nommes):
        if nommes.get("timeout", 0) < 3:
            raise subprocess.TimeoutExpired(argv, nommes["timeout"])
        return subprocess.CompletedProcess(argv, 0, stdout="ok", stderr="")

    t = scene.tableau()
    t.carte("t_a", statut="running")
    for _ in range(3):
        t.evenement("t_a", "blocked", {"reason": "essai"})
    monkeypatch.setattr(enlisement.subprocess, "run", lent)
    faits = []
    for delai in (1, 60):
        reglages = scene.avec({"enlisement": {"delai_commande_s": delai}})
        board = lire_board(reglages, "default", depuis=None)
        passage = enlisement.agir(reglages, [(board, False)], {}, {}, None)
        faits.append([a.fait for a in passage.actes])
    assert faits == [[False], [True]]


def test_r39_long_cours__contexte(scene):
    # cles.py:16 : le seuil de compactions de la relève de contexte (long_cours.contexte).
    ctx = charger("empire_harnais.routines.contexte")
    t = scene.tableau()
    t.carte("t_a", statut="running")
    compactions(scene, "t_a", 2)
    trois = avec(scene, {"long_cours": {"contexte": {"compactions_avant_releve": 3}}})
    assert actes_de(ctx.agir(trois, lus_de(trois), {}, executer=interdit)) == []
    deux = avec(scene, {"long_cours": {"contexte": {"compactions_avant_releve": 2}}})
    passage = ctx.agir(deux, lus_de(deux), {}, executer=Doublure())
    assert [a.sorte for a in actes_de(passage)] == ["releve_contexte"]


def test_r39_suivi__cartes_datees(scene, monkeypatch):
    # cles.py:22 : l'heure d'une carte datée. 09:00 est échue à 09:05, 10:00 ne l'est pas.
    monkeypatch.setenv("TZ", "UTC")
    cd = charger("empire_harnais.routines.cartes_datees")
    entree = {
        "nom": "revue",
        "board": "default",
        "titre": "Revue du matin",
        "corps": "But : relire les cartes ouvertes.",
        "assigne": "veilleur",
    }
    depuis = float(calendar.timegm((2026, 11, 20, 8, 0, 0)))
    maintenant = float(calendar.timegm((2026, 11, 20, 9, 5, 0)))
    tot = avec(scene, {"suivi": {"cartes_datees": [{**entree, "heure": "10:00"}]}})
    assert actes_de(cd.creer(tot, {"depuis": depuis}, maintenant, interdit)) == []
    tard = avec(scene, {"suivi": {"cartes_datees": [{**entree, "heure": "09:00"}]}})
    passage = cd.creer(tard, {"depuis": depuis}, maintenant, Doublure())
    assert [a.sorte for a in actes_de(passage)] == ["carte_datee"]


def test_r39_suivi__coordination_min(scene):
    # cles.py:23 : le seuil d'alerte de la coordination entre généraux.
    coo = charger("empire_harnais.routines.coordination")
    t = scene.tableau()
    for i in range(4):
        t.carte(f"t_{i}", cree_par="veilleur", assigne="scribe", statut="running")
    base = {"generaux": {"veilleur": {}, "scribe": {}}}
    haut = avec(scene, {**base, "suivi": {"coordination_min": 5}})
    bas = avec(scene, {**base, "suivi": {"coordination_min": 2}})
    assert coo.alertes(haut, coo.compter(haut, lus_de(haut))) == []
    rendues = coo.alertes(bas, coo.compter(bas, lus_de(bas)))
    assert [cle for cle, _ in rendues] == ["coordination:veilleur"]
