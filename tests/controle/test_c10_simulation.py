"""C10-8 à C10-10 et C10-12 · La simulation des séquences, sans modèle.

Interface (C10-8) : `python -m empire_harnais.controle.simulation --config <empire.yaml>
--sequence <fichier> --historique <fichier> [--graine <n>]`, et `principal(argv) -> int`. La
séquence est un YAML : `pas`, une liste ; chaque pas porte `tirage` (des cartes simulées) ou
`lots` (des lots). La sortie standard est un objet JSON : `historique`, `graine`, `lignes`,
`etats`. Codes : 0 joué ; 1 un refus des règles ; 2 une erreur d'usage.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
from pathlib import Path

import pytest

from .aides import (
    GRAINE,
    a_forme_de_secret,
    avec,
    carte,
    exemple,
    faux_secret,
    fiche,
    instantane,
    plan,
    routine_passage,
)
from .test_c10_montage import (
    CHAMPS_TIRAGE,
    CLE_INITIALE,
    GENERAL_NOUVEAU,
    carte_de,
    carte_simulee,
    ecrire_sequence,
    lignes,
    lots,
    lots_simules,
    sans_horodatage,
    simulation,  # noqa: F401 (la fixture)
    simuler,
    tirages,
)

A, R = "accepte", "refuse"


def _sequence_de_passage() -> dict:
    """Un général nouveau ; cinq acceptations ; A R A A R ; cinq refus ; cinq acceptations.
    Un tirage avant chaque série de lots, et un à la fin."""
    pas = []
    for numero, suite in enumerate(("AAAAA", "ARAAR", "RRRRR", "AAAAA")):
        pas.append({"tirage": [carte_simulee(f"c{numero}")]})
        pas.append({"lots": lots_simules("poste", suite, f"l{numero}_")})
    pas.append({"tirage": [carte_simulee("c4", categorie="eclair_reversible")]})
    return {"pas": pas}


# ---------------------------------------------------------------- C10-8, la commande


def test_c10_8_la_commande_rend_son_resume(simulation, banc, tmp_path, capsys):
    """C10-8 : code 0 ; la sortie standard est un objet JSON qui nomme l'historique, la graine,
    le nombre de lignes écrites et l'état final de chaque général."""
    sequence = ecrire_sequence(
        tmp_path,
        {
            "pas": [
                {"tirage": [carte_simulee("p1"), carte_simulee("p2", "juriste")]},
                {"lots": lots_simules("poste", "AA", "l")},
            ]
        },
    )
    h = tmp_path / "simule.jsonl"
    code, sortie, erreur = simuler(
        simulation, capsys, banc.config, sequence, h, "--graine", str(GRAINE)
    )
    assert code == 0, erreur
    resume = json.loads(sortie)
    assert Path(resume["historique"]).resolve() == h.resolve()
    assert resume["graine"] == GRAINE
    assert resume["lignes"] == len(lignes(h)) == 4
    assert resume["etats"] == {"poste": "renforce", "juriste": "renforce"}
    assert [x["general"] for x in tirages(h)] == ["juriste", "poste"]
    assert all(set(x) == CHAMPS_TIRAGE for x in tirages(h))
    assert [x["type"] for x in lots(h)] == ["lot", "lot"]


FORMES = {
    "cle-inconnue": ({"pas": [], "autre": 1}, "autre"),
    "pas-pas-une-liste": ({"pas": {"tirage": []}}, "pas"),
    "pas-double": (
        {"pas": [{"tirage": [carte_simulee("x")], "lots": []}]},
        "pas",
    ),
    "carte-sans-general": (
        {"pas": [{"tirage": [{"carte": "x", "categorie": "eclair_reversible"}]}]},
        "general",
    ),
    "cle-de-carte-inconnue": (
        {"pas": [{"tirage": [carte_simulee("x", body="---")]}]},
        "body",
    ),
    "carte-en-double": (
        {
            "pas": [
                {"tirage": [carte_simulee("doublon")]},
                {"tirage": [carte_simulee("doublon")]},
            ]
        },
        "doublon",
    ),
    "lot-hors-resultat": (
        {
            "pas": [
                {"tirage": [carte_simulee("x")]},
                {"lots": [{"general": "poste", "carte": "x", "resultat": "peut_etre"}]},
            ]
        },
        "resultat",
    ),
}


@pytest.mark.parametrize("cas", sorted(FORMES))
def test_c10_8_une_sequence_hors_de_sa_forme_rend_2_et_n_ecrit_rien(
    simulation, banc, tmp_path, capsys, cas
):
    """C10-8 : une séquence hors de sa forme rend 2, l'erreur nomme ce qui cloche, et rien
    n'est écrit, même quand la faute suit un pas valide."""
    donnees, nom = FORMES[cas]
    sequence = ecrire_sequence(tmp_path, donnees)
    h = tmp_path / "simule.jsonl"
    code, _, erreur = simuler(simulation, capsys, banc.config, sequence, h)
    assert code == 2
    assert nom in erreur, erreur
    assert not h.exists()


def test_c10_8_une_sequence_illisible_rend_2(simulation, banc, tmp_path, capsys):
    """C10-8 : un YAML illisible, ou une séquence absente, rend 2 sans rien écrire."""
    sequence = tmp_path / "sequence.yaml"
    sequence.write_text("pas: [\n", encoding="utf-8")
    h = tmp_path / "simule.jsonl"
    for chemin in (sequence, tmp_path / "absente.yaml"):
        code, _, erreur = simuler(simulation, capsys, banc.config, chemin, h)
        assert code == 2 and erreur.strip()
        assert not h.exists()


def test_c10_8_un_historique_qui_existe_rend_2_et_reste_tel_quel(
    simulation, banc, tmp_path, capsys
):
    """C10-8 : la simulation n'écrit que dans un historique neuf ; un `--historique` qui existe
    rend 2 et garde ses octets."""
    sequence = ecrire_sequence(tmp_path, _sequence_de_passage())
    h = tmp_path / "historique.jsonl"
    h.write_text('{"general": "poste"}\n', encoding="utf-8")
    avant = h.read_bytes()
    code, _, erreur = simuler(simulation, capsys, banc.config, sequence, h)
    assert code == 2 and "historique" in erreur
    assert h.read_bytes() == avant


def test_c10_8_un_config_nomme_absent_rend_2(simulation, tmp_path, capsys):
    """C10-8 : un `--config` nommé qui n'existe pas rend 2, rien d'écrit."""
    sequence = ecrire_sequence(tmp_path, _sequence_de_passage())
    h = tmp_path / "simule.jsonl"
    code, _, _ = simuler(simulation, capsys, tmp_path / "absent.yaml", sequence, h)
    assert code == 2 and not h.exists()


# ---------------------------------------------------------------- C10-9, le même chemin


def test_c10_9_les_passages_renforce_normal_et_arret(
    simulation, banc, tmp_path, capsys
):
    """C10-9 : un général nouveau part en renforcé ; cinq acceptations donnent normal ;
    A R A A R, renforcé ; cinq refus en renforcé, l'arrêt ; cinq acceptations le laissent à
    l'arrêt. Chaque tirage dit l'intensité du moment."""
    sequence = ecrire_sequence(tmp_path, _sequence_de_passage())
    h = tmp_path / "simule.jsonl"
    code, sortie, erreur = simuler(
        simulation, capsys, banc.config, sequence, h, "--graine", str(GRAINE)
    )
    assert code == 0, erreur
    assert [x["intensite"] for x in tirages(h)] == [
        "renforce", "normal", "renforce", "arret", "arret"]  # fmt: skip
    premiere = tirages(h)[0]
    assert GENERAL_NOUVEAU in premiere["raison"] and CLE_INITIALE in premiere["raison"]
    transitions = [x["regle"] for x in lots(h) if x["etat_avant"] != x["etat_apres"]]
    assert transitions == [
        "controle.passage.vers_normal",
        "controle.passage.vers_renforce",
        "controle.passage.arret",
    ]
    assert [x["etat_apres"] for x in lots(h)][-5:] == ["arret"] * 5
    assert carte_de(tirages(h)[-1], "c4")["tiree"] is True
    assert json.loads(sortie)["etats"] == {"poste": "arret"}


def test_c10_9_deux_valeurs_de_l_intensite_initiale(simulation, banc, tmp_path, capsys):
    """C10-9 (R39) : `controle.intensite_initiale_general` à `normal`, le premier tirage d'un
    général nouveau dit `normal`."""
    normal = banc.ecrire_config(
        avec(exemple(), "controle.intensite_initiale_general", "normal"), "normal.yaml"
    )
    sequence = ecrire_sequence(tmp_path, {"pas": [{"tirage": [carte_simulee("p1")]}]})
    h = tmp_path / "simule.jsonl"
    code, _, erreur = simuler(simulation, capsys, normal, sequence, h)
    assert code == 0, erreur
    assert [x["intensite"] for x in tirages(h)] == ["normal"]


def test_c10_9_la_simulation_et_la_routine_ecrivent_les_memes_lignes(
    simulation, banc, controle, tmp_path, capsys
):
    """C10-9 : mêmes cartes, mêmes lots d'avant, même graine, mêmes réglages : la routine et la
    simulation écrivent les mêmes lignes de tirage, horodatage excepté."""
    echantillon = banc.ecrire_config(
        avec(exemple(), "controle.echantillon", 1), "echantillon.yaml"
    )
    reglages = avec(exemple(), "controle.echantillon", 1)
    for i in range(5):
        controle.ajouter_lot(banc.historique, "chasseur", f"v{i}", A, reglages)
    formes = [
        ("c1", "chasseur", "routine", {}),
        ("c2", "chasseur", "eclair_reversible", {"zone_dangereuse": True}),
        ("c3", "chasseur", "eclair_reversible", {}),
        ("c4", "chasseur", "livrable", {}),
        ("c5", "chasseur", "routine", {}),
        ("c6", "chasseur", "routine", {}),
        ("j1", "juriste", "routine", {}),
        ("j2", "juriste", "routine", {}),
    ]
    banc.cartes(
        [
            carte(
                ident,
                routine_passage(**champs)
                if categorie == "routine"
                else fiche(categorie, **champs),
                general,
            )
            for ident, general, categorie, champs in formes
        ]
    )
    plan(banc.lancer("--executer", config_=echantillon))
    sequence = ecrire_sequence(
        tmp_path,
        {
            "pas": [
                {"lots": lots_simules("chasseur", "AAAAA", "v")},
                {
                    "tirage": [
                        carte_simulee(ident, general, categorie, **champs)
                        for ident, general, categorie, champs in formes
                    ]
                },
            ]
        },
    )
    h = tmp_path / "simule.jsonl"
    code, _, erreur = simuler(
        simulation, capsys, echantillon, sequence, h, "--graine", str(GRAINE)
    )
    assert code == 0, erreur
    routine = [sans_horodatage(x) for x in tirages(banc.historique)]
    simulee = [sans_horodatage(x) for x in tirages(h)]
    assert routine == simulee
    assert [x["intensite"] for x in routine] == ["normal", "renforce"]


# ---------------------------------------------------------------- C10-10, sans modèle


def test_c10_10_sans_modele_ni_processus_ni_reseau(
    simulation, banc, tmp_path, capsys, monkeypatch
):
    """C10-10 : la simulation ne lance aucun processus, n'ouvre aucune connexion, n'appelle pas
    `hermes`, et n'écrit que son historique."""

    def interdit(*_args, **_kwargs):
        raise AssertionError(
            "la simulation a lancé un processus ou ouvert une connexion"
        )

    for cible, nom in (
        (subprocess, "run"),
        (subprocess, "Popen"),
        (subprocess, "call"),
        (subprocess, "check_output"),
        (os, "system"),
        (socket, "create_connection"),
        (socket.socket, "connect"),
    ):
        monkeypatch.setattr(cible, nom, interdit)
    sequence = ecrire_sequence(tmp_path, _sequence_de_passage())
    h = tmp_path / "simule.jsonl"
    avant = instantane(banc.racine)
    code, _, erreur = simuler(simulation, capsys, banc.config, sequence, h)
    assert code == 0, erreur
    apres = instantane(banc.racine)
    ecrits = {k for k in set(avant) | set(apres) if avant.get(k) != apres.get(k)}
    assert ecrits == {"simule.jsonl"}
    assert banc.appels() == []


# ---------------------------------------------------------------- C10-12, rien ne fuit


def test_c10_12_la_simulation_masque_une_valeur_a_forme_de_secret(
    simulation, banc, tmp_path, capsys
):
    """C10-12 : une catégorie à forme de secret rend la fiche nommée ; ni l'historique ni la
    sortie ne portent la valeur."""
    secret = faux_secret()
    sequence = ecrire_sequence(
        tmp_path, {"pas": [{"tirage": [carte_simulee("p1", categorie=secret)]}]}
    )
    h = tmp_path / "simule.jsonl"
    code, sortie, erreur = simuler(simulation, capsys, banc.config, sequence, h)
    assert code == 0, erreur
    assert not a_forme_de_secret(h.read_text(encoding="utf-8"))
    assert not a_forme_de_secret(sortie + erreur)
    (ligne,) = tirages(h)
    p1 = carte_de(ligne, "p1")
    assert p1["niveau"] is None and p1["tiree"] is True
