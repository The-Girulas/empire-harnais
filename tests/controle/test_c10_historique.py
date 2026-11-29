"""C10-7 · L'historique mêlé : des lignes de tirage et des lignes de lot dans le même fichier.

Interfaces d'A3-2, inchangées : `lire_historique(chemin)`, `etat(chemin, general, reglages)`,
`ajouter_lot(chemin, general, carte, resultat, reglages)`. Une ligne de tirage ne compte jamais
comme un lot. Le départ d'un général est sa première ligne : l'état d'avant d'un lot, ou
l'intensité d'un tirage. Une ligne sans `type` qui porte `resultat` est un lot (les historiques
d'avant C10).
"""

from __future__ import annotations

import json

import pytest

from .aides import avec, carte, plan, routine_passage
from .test_c10_montage import lots, tirages

A, R = "accepte", "refuse"


def _tirage(general: str, intensite: str) -> dict:
    """Une ligne de tirage à la forme de C10-2."""
    return {
        "horodatage": "2026-11-16T22:00:00Z",
        "type": "tirage",
        "general": general,
        "intensite": intensite,
        "raison": "général nouveau : controle.intensite_initiale_general",
        "graine": 7,
        "cartes": [{"carte": "x", "niveau": 1, "tiree": True, "raison": "r"}],
    }


def _ecrire(chemin, *lignes: dict) -> None:
    with chemin.open("a", encoding="utf-8") as f:
        for ligne in lignes:
            f.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def test_c10_7_un_tirage_ne_compte_pas_comme_un_lot(controle, reglages, tmp_path):
    """C10-7 : entre des lignes de tirage, cinq acceptations depuis renforcé donnent normal au
    cinquième lot, ni avant ni après ; chaque lot ajouté porte `type: lot`."""
    h = tmp_path / "historique.jsonl"
    _ecrire(h, _tirage("chasseur", "renforce"))
    assert len(controle.lire_historique(h)) == 1
    assert controle.etat(h, "chasseur", reglages) == "renforce"
    etats = []
    for i in range(5):
        _ecrire(h, _tirage("chasseur", "renforce"))
        ligne = controle.ajouter_lot(h, "chasseur", f"t{i}", A, reglages)
        assert ligne["type"] == "lot"
        etats.append(ligne["etat_apres"])
    assert etats == ["renforce"] * 4 + ["normal"]
    assert controle.etat(h, "chasseur", reglages) == "normal"


def test_c10_7_le_depart_vient_de_la_premiere_ligne(controle, reglages, tmp_path):
    """C10-7 : la première ligne d'un général, un tirage en renforcé, fixe son départ, même si
    `controle.intensite_initiale_general` vaut ensuite `normal` ; un général sans ligne part
    de la valeur du réglage."""
    h = tmp_path / "historique.jsonl"
    _ecrire(h, _tirage("chasseur", "renforce"))
    normal = avec(reglages, "controle.intensite_initiale_general", "normal")
    assert controle.etat(h, "chasseur", normal) == "renforce"
    assert controle.etat(h, "juriste", normal) == "normal"
    ligne = controle.ajouter_lot(h, "chasseur", "t1", A, normal)
    assert ligne["etat_avant"] == "renforce"


def test_c10_7_une_ligne_sans_type_reste_un_lot(controle, reglages, tmp_path):
    """C10-7 : une ligne d'avant C10, sans `type`, qui porte `resultat`, compte comme un lot :
    un second refus depuis normal donne renforcé."""
    h = tmp_path / "historique.jsonl"
    _ecrire(
        h,
        {
            "horodatage": "2026-11-13T22:00:00Z",
            "general": "chasseur",
            "carte": "ancienne",
            "resultat": R,
            "etat_avant": "normal",
            "etat_apres": "normal",
            "regle": "aucune transition",
        },
    )
    ligne = controle.ajouter_lot(h, "chasseur", "t1", R, reglages)
    assert (ligne["etat_avant"], ligne["etat_apres"]) == ("normal", "renforce")


@pytest.mark.parametrize(
    "mauvaise",
    [
        {"type": "tirage", "general": "chasseur", "cartes": []},
        {"type": "tirage", "intensite": "normal", "cartes": []},
        {"general": "chasseur", "carte": "x"},
    ],
    ids=["tirage-sans-intensite", "tirage-sans-general", "ni-tirage-ni-lot"],
)
def test_c10_7_une_ligne_mal_formee_est_refusee_et_nommee(controle, tmp_path, mauvaise):
    """C10-7 : une ligne de tirage sans `general` ou sans `intensite`, une ligne qui n'est ni un
    tirage ni un lot : un refus (`ValueError`) qui nomme son numéro de ligne."""
    h = tmp_path / "historique.jsonl"
    _ecrire(h, _tirage("chasseur", "renforce"), mauvaise)
    with pytest.raises(ValueError, match="ligne 2"):
        controle.lire_historique(h)


def test_c10_7_le_verdict_apres_un_tirage_ajoute_un_seul_lot(banc):
    """C10-7 : après un tirage, `--verdict` ajoute son lot une seule fois ; le lot part de
    l'intensité du tirage (renforcé) et porte `type: lot`."""
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    plan(banc.lancer("--executer"))
    verdict = banc.racine / "verdict.json"
    verdict.write_text(
        json.dumps(
            {
                "revue": "revue-t1",
                "carte": "t1",
                "general": "chasseur",
                "statut": "passe",
                "constats": [],
            }
        ),
        encoding="utf-8",
    )
    for _ in range(2):
        plan(banc.lancer("--executer", "--verdict", str(verdict)))
    (lot,) = lots(banc.historique)
    assert lot["type"] == "lot"
    assert (lot["carte"], lot["resultat"], lot["etat_avant"]) == ("t1", A, "renforce")
    assert len(tirages(banc.historique)) == 1
