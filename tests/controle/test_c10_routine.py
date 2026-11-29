"""C10-2, C10-3, C10-5, C10-6 et C10-12 · La routine écrit chaque tirage à l'historique.

Sur le banc d'A3 (`tests/controle/aides.py`, `Banc`) : une `kanban.db` synthétique, un faux
`hermes`, l'interface du script avec arguments (`--historique <fichier>`). Les lots d'avant un
tirage se posent par `controle.ajouter_lot`, l'interface d'A3-2.
"""

from __future__ import annotations

import datetime as dt
import json
import sys

import yaml

from .aides import (
    GRAINE,
    a_forme_de_secret,
    avec,
    carte,
    corps,
    exemple,
    faux_secret,
    fiche,
    instantane,
    plan,
    routine_passage,
)
from .test_c10_montage import (
    CHAMPS_CARTE,
    CHAMPS_TIRAGE,
    CLE_INITIALE,
    GENERAL_NOUVEAU,
    carte_de,
    lignes,
    lots,
    tirages,
)

A, R = "accepte", "refuse"


def _trois() -> list[dict]:
    """t1 tirée (routine, intensité 1) ; t2 d'intensité 0 ; t4 d'intensité 2 (porte P7)."""
    return [
        carte("t1", routine_passage(), "chasseur"),
        carte("t2", fiche("eclair_reversible"), "chasseur"),
        carte("t4", fiche("livrable"), "juriste"),
    ]


def _poser_lots(controle, banc, general: str, suite: str, prefixe: str) -> None:
    reglages = exemple()
    for i, lettre in enumerate(suite):
        controle.ajouter_lot(
            banc.historique,
            general,
            f"{prefixe}{i}",
            {"A": A, "R": R}[lettre],
            reglages,
        )


def _recreer_base(banc, cartes: list[dict]) -> None:
    """Une base neuve au même chemin ; le curseur reste."""
    banc.base.unlink()
    banc.cartes(cartes)


# ---------------------------------------------------------------- C10-2, la ligne de tirage


def test_c10_2_executer_ecrit_une_ligne_par_general(banc):
    """C10-2 : avec `--executer`, une ligne de tirage par général dont une carte est lue, rangées
    par général, aux champs exacts ; l'horodatage en UTC ; les cartes dans l'ordre de lecture,
    chacune avec son niveau, son sort et sa raison ; le plan porte les lignes écrites."""
    banc.cartes(_trois())
    sortie = plan(banc.lancer("--executer"))
    tous = lignes(banc.historique)
    assert [x["general"] for x in tous] == ["chasseur", "juriste"]
    for ligne in tous:
        assert set(ligne) == CHAMPS_TIRAGE, ligne
        assert ligne["type"] == "tirage"
        assert ligne["graine"] == GRAINE
        assert ligne["intensite"] == "renforce"
        assert ligne["horodatage"].endswith("Z")
        quand = dt.datetime.fromisoformat(ligne["horodatage"].replace("Z", "+00:00"))
        assert quand.utcoffset() == dt.timedelta(0)
        for entree in ligne["cartes"]:
            assert set(entree) == CHAMPS_CARTE, entree
            assert isinstance(entree["raison"], str) and entree["raison"].strip()
    chasseur, juriste = tous
    assert [c["carte"] for c in chasseur["cartes"]] == ["t1", "t2"]
    assert [c["niveau"] for c in chasseur["cartes"]] == [1, 0]
    assert [c["tiree"] for c in chasseur["cartes"]] == [True, False]
    (t4,) = juriste["cartes"]
    assert (t4["carte"], t4["niveau"], t4["tiree"]) == ("t4", 2, False)
    assert "P7" in t4["raison"]
    assert sortie["historique"] == tous


def test_c10_2_une_ligne_s_ajoute_sans_recrire_les_octets_d_avant(banc, controle):
    """C10-2 : l'historique ne fait que grandir ; les octets d'avant restent en tête."""
    _poser_lots(controle, banc, "juriste", "AR", "v")
    avant = banc.historique.read_bytes()
    banc.cartes(_trois())
    plan(banc.lancer("--executer"))
    apres = banc.historique.read_bytes()
    assert apres.startswith(avant) and len(apres) > len(avant)
    assert len(tirages(banc.historique)) == 2 and len(lots(banc.historique)) == 2


# ---------------------------------------------------------------- C10-3, l'intensité du général


def test_c10_3_un_general_nouveau_commence_en_renforce(banc):
    """C10-3 : un général sans ligne à l'historique prend `controle.intensite_initiale_general`
    (renforcé dans l'exemple) ; la raison dit « général nouveau » et nomme la clé."""
    banc.cartes(_trois())
    plan(banc.lancer("--executer"))
    for ligne in tirages(banc.historique):
        assert ligne["intensite"] == "renforce"
        assert GENERAL_NOUVEAU in ligne["raison"] and CLE_INITIALE in ligne["raison"]


def test_c10_3_deux_valeurs_de_l_intensite_initiale_deux_intensites(banc):
    """C10-3 (R39) : `controle.intensite_initiale_general` à `normal` : la première ligne d'un
    général nouveau dit `normal`."""
    normal = banc.ecrire_config(
        avec(exemple(), "controle.intensite_initiale_general", "normal"), "normal.yaml"
    )
    banc.cartes(_trois())
    plan(banc.lancer("--executer", config_=normal))
    assert [x["intensite"] for x in tirages(banc.historique)] == ["normal", "normal"]


def test_c10_3_l_intensite_suit_les_lots_et_nomme_la_derniere_transition(
    banc, controle
):
    """C10-3 : l'intensité est l'état que rendent les lots du général, rejoués ; la raison nomme
    la règle et la carte de la dernière transition, et ne dit plus « général nouveau »."""
    _poser_lots(controle, banc, "chasseur", "AAAAA", "v")
    assert controle.etat(banc.historique, "chasseur", exemple()) == "normal"
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    plan(banc.lancer("--executer"))
    (ligne,) = tirages(banc.historique)
    assert ligne["intensite"] == "normal"
    assert "controle.passage.vers_normal" in ligne["raison"]
    assert "v4" in ligne["raison"]
    assert GENERAL_NOUVEAU not in ligne["raison"]


def test_c10_3_sans_transition_la_raison_nomme_l_intensite_initiale(banc):
    """C10-3 : au second tirage d'un général qui n'a aucune transition, la raison nomme
    `controle.intensite_initiale_general` et ne dit plus « général nouveau »."""
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    plan(banc.lancer("--executer"))
    suivante = carte("t2", routine_passage(), "chasseur")
    suivante["completed_at"] = 1_800_000_100
    _recreer_base(banc, [suivante])
    plan(banc.lancer("--executer"))
    premiere, seconde = tirages(banc.historique, "chasseur")
    assert GENERAL_NOUVEAU in premiere["raison"]
    assert seconde["intensite"] == "renforce"
    assert CLE_INITIALE in seconde["raison"]
    assert GENERAL_NOUVEAU not in seconde["raison"]


def test_c10_3_l_arret_regle_le_tirage_de_la_routine(banc, controle):
    """C10-3 et C10-4 : un général à l'arrêt (cinq refus en renforcé) voit sa carte
    d'intensité 0 tirée et envoyée en revue ; un général nouveau, renforcé, non."""
    _poser_lots(controle, banc, "chasseur", "RRRRR", "v")
    assert controle.etat(banc.historique, "chasseur", exemple()) == "arret"
    banc.cartes(
        [
            carte("e0", fiche("eclair_reversible"), "chasseur"),
            carte("j0", fiche("eclair_reversible"), "juriste"),
        ]
    )
    plan(banc.lancer("--executer"))
    (chasseur,) = tirages(banc.historique, "chasseur")
    assert chasseur["intensite"] == "arret"
    assert "controle.passage.arret" in chasseur["raison"]
    e0 = carte_de(chasseur, "e0")
    assert e0["tiree"] is True and "controle.passage.arret" in e0["raison"]
    (juriste,) = tirages(banc.historique, "juriste")
    assert juriste["intensite"] == "renforce"
    assert carte_de(juriste, "j0")["tiree"] is False
    cles = [a["argv"][a["argv"].index("--idempotency-key") + 1] for a in banc.appels()]
    assert cles == ["revue-e0"]


# ---------------------------------------------------------------- C10-5, la routine


def test_c10_5_la_carte_du_controleur_est_ecartee_et_dite(banc):
    """C10-5 : une carte tenue par `profils.controleur` n'est pas tirée à la ligne, et sa raison
    nomme `profils.controleur`."""
    banc.cartes([carte("auto", routine_passage(zone_dangereuse=True), "controleur")])
    plan(banc.lancer("--executer"))
    (ligne,) = tirages(banc.historique)
    assert ligne["general"] == "controleur"
    auto = carte_de(ligne, "auto")
    assert auto["tiree"] is False and "profils.controleur" in auto["raison"]


# ---------------------------------------------------------------- C10-6, quand la routine écrit


def test_c10_6_a_blanc_rien_d_ecrit_et_le_plan_porte_les_lignes(banc):
    """C10-6 : à blanc, rien n'est écrit ; le plan porte sous `historique` les lignes que
    `--executer` écrirait."""
    banc.cartes(_trois())
    avant = instantane(banc.racine)
    sortie = plan(banc.lancer())
    assert instantane(banc.racine) == avant
    assert [x["general"] for x in sortie["historique"]] == ["chasseur", "juriste"]
    assert all(set(x) == CHAMPS_TIRAGE for x in sortie["historique"])


def test_c10_6_aucune_carte_lue_aucune_ligne(banc):
    """C10-6 : un passage qui ne lit aucune carte n'écrit aucune ligne."""
    banc.cartes([])
    sortie = plan(banc.lancer("--executer"))
    assert sortie["historique"] == []
    assert not banc.historique.exists() or tirages(banc.historique) == []


def test_c10_6_un_second_passage_sans_carte_neuve_n_ajoute_rien(banc):
    """C10-6 : le curseur a avancé ; le second passage n'ajoute aucune ligne."""
    banc.cartes(_trois())
    plan(banc.lancer("--executer"))
    avant = banc.historique.read_bytes()
    second = plan(banc.lancer("--executer"))
    assert second["historique"] == []
    assert banc.historique.read_bytes() == avant


def test_c10_6_une_commande_ratee_n_ecrit_que_les_cartes_passees(banc):
    """C10-6 : `kanban create` rate sur b1 ; la ligne ne porte que a0, la carte que le curseur
    dépasse ; b1, relue au passage suivant, n'y est pas."""
    reglages = yaml.safe_load(banc.config.read_text(encoding="utf-8"))
    reglages["commandes"]["hermes"] = [sys.executable, "-c", "import sys; sys.exit(3)"]
    echec = banc.racine / "echec.yaml"
    echec.write_text(yaml.safe_dump(reglages, allow_unicode=True), encoding="utf-8")
    banc.cartes(
        [
            carte("a0", fiche("eclair_reversible"), "chasseur"),
            carte("b1", routine_passage(), "chasseur"),
        ]
    )
    sortie = banc.lancer("--executer", config_=echec)
    assert sortie.returncode == 1, sortie.stderr
    (ligne,) = tirages(banc.historique)
    assert [c["carte"] for c in ligne["cartes"]] == ["a0"]
    assert json.loads(sortie.stdout)["historique"] == [ligne]


# ---------------------------------------------------------------- C10-12, rien ne fuit


def test_c10_12_rien_ne_fuit_a_l_historique(banc):
    """C10-12 : le corps d'une carte n'entre jamais à l'historique ; une carte dont le paquet
    est refusé pour un secret reste tirée, sa raison nomme `secrets.motifs`, et aucune valeur
    à forme de secret n'est écrite."""
    secret = faux_secret()
    banc.cartes(
        [
            {
                **carte("fuite", routine_passage(), "chasseur"),
                "body": corps(routine_passage(), texte=f"TEMOIN-CORPS-c10 {secret}\n"),
            },
            {
                **carte("propre", routine_passage(), "chasseur"),
                "body": corps(routine_passage(), texte="TEMOIN-CORPS-c10\n"),
            },
        ]
    )
    sortie = banc.lancer("--executer")
    assert sortie.returncode == 0, sortie.stderr
    texte = banc.historique.read_text(encoding="utf-8")
    assert not a_forme_de_secret(texte)
    assert "TEMOIN-CORPS" not in texte
    (ligne,) = tirages(banc.historique)
    fuite = carte_de(ligne, "fuite")
    assert fuite["tiree"] is True and "secrets.motifs" in fuite["raison"]
    assert carte_de(ligne, "propre")["tiree"] is True
