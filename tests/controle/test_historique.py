"""A3-2 · L'historique d'intensité : un fichier JSONL, dont le chemin est un argument.

Interface : `ajouter_lot(chemin, general, carte, resultat, reglages) -> dict` ajoute une ligne et
la rend ; `etat(chemin, general, reglages) -> str` relit l'état d'un général. Une ligne porte
`horodatage` (ISO 8601, UTC), `general`, `carte`, `resultat` ("accepte" ou "refuse"),
`etat_avant`, `etat_apres` et `regle` (texte ; une transition nomme sa règle, par exemple
`vers_normal`). Chaque lot ajoute une ligne, et une seule.
"""

from __future__ import annotations

import datetime as dt
import json

from .aides import avec

A, R = "accepte", "refuse"
CHAMPS = {
    "horodatage",
    "general",
    "carte",
    "resultat",
    "etat_avant",
    "etat_apres",
    "regle",
}


def _lignes(chemin) -> list[dict]:
    return [
        json.loads(x)
        for x in chemin.read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]


def test_a3_2_historique_chaque_lot_ajoute_une_ligne_complete(
    controle, reglages, tmp_path
):
    """A3-2 : chaque lot ajoute une ligne : horodatage UTC, général, carte, résultat, état
    d'avant, état d'après, règle appliquée."""
    chemin = tmp_path / "historique.jsonl"
    rendue = controle.ajouter_lot(chemin, "chasseur", "t1", A, reglages)
    (ligne,) = _lignes(chemin)
    assert rendue == ligne
    assert CHAMPS <= set(ligne)
    assert (ligne["general"], ligne["carte"], ligne["resultat"]) == (
        "chasseur",
        "t1",
        A,
    )
    quand = dt.datetime.fromisoformat(ligne["horodatage"].replace("Z", "+00:00"))
    assert quand.utcoffset() == dt.timedelta(0)
    assert isinstance(ligne["regle"], str)


def test_a3_2_historique_la_premiere_ligne_dit_l_etat_initial(
    controle, reglages, tmp_path
):
    """A3-2 : un général sans historique part de `controle.intensite_initiale_general` ; la
    première ligne de son historique le dit."""
    chemin = tmp_path / "historique.jsonl"
    controle.ajouter_lot(chemin, "chasseur", "t1", A, reglages)
    assert _lignes(chemin)[0]["etat_avant"] == "renforce"
    autre = tmp_path / "autre.jsonl"
    controle.ajouter_lot(
        autre,
        "chasseur",
        "t1",
        A,
        avec(reglages, "controle.intensite_initiale_general", "normal"),
    )
    assert _lignes(autre)[0]["etat_avant"] == "normal"


def test_a3_2_historique_une_ligne_ecrite_n_est_jamais_recrite(
    controle, reglages, tmp_path
):
    """A3-2 : après un ajout, les octets d'avant restent le début du fichier."""
    chemin = tmp_path / "historique.jsonl"
    for i, lot in enumerate([A, R, A, R, R, A]):
        avant = chemin.read_bytes() if chemin.exists() else b""
        controle.ajouter_lot(chemin, "chasseur", f"t{i}", lot, reglages)
        apres = chemin.read_bytes()
        assert apres.startswith(avant) and len(apres) > len(avant)
    assert len(_lignes(chemin)) == 6


def test_a3_2_historique_l_etat_se_relit_et_se_rejoue(controle, reglages, tmp_path):
    """A3-2 : l'état d'un général se relit de l'historique, et rejouer ses lots depuis le début
    rend le même état ; une transition nomme sa règle."""
    chemin = tmp_path / "historique.jsonl"
    for i in range(5):
        controle.ajouter_lot(chemin, "chasseur", f"t{i}", A, reglages)
    lignes = _lignes(chemin)
    assert [x["etat_apres"] for x in lignes] == ["renforce"] * 4 + ["normal"]
    assert "vers_normal" in lignes[4]["regle"]
    assert controle.etat(chemin, "chasseur", reglages) == "normal"
    rejoue = controle.passer([x["resultat"] for x in lignes], reglages)
    assert rejoue[-1] == controle.etat(chemin, "chasseur", reglages)


def test_a3_2_historique_chaque_general_a_son_etat(controle, reglages, tmp_path):
    """A3-2 : les lots d'un général ne comptent que pour lui."""
    chemin = tmp_path / "historique.jsonl"
    for i in range(5):
        controle.ajouter_lot(chemin, "chasseur", f"c{i}", A, reglages)
        controle.ajouter_lot(chemin, "juriste", f"j{i}", R, reglages)
    assert controle.etat(chemin, "chasseur", reglages) == "normal"
    assert controle.etat(chemin, "juriste", reglages) == "arret"
    assert controle.etat(chemin, "poste", reglages) == "renforce"
    for general in ("chasseur", "juriste"):
        lots = [x["resultat"] for x in _lignes(chemin) if x["general"] == general]
        assert controle.passer(lots, reglages)[-1] == controle.etat(
            chemin, general, reglages
        )
