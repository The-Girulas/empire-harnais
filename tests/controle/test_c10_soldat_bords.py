"""C10 · Les bords du soldat : ce que le paquet ajoute au-delà des tests de l'auteur.

Le général `null` en dernier (C10-2) ; une carte déjà écrite par un tirage ne l'est pas deux
fois, même si le curseur se perd (C10-6) ; un identifiant à forme de secret refusé par la
simulation, rien d'écrit (C10-12) ; une intensité inconnue refusée par `tirer` (C10-4) ; un
lot typé sans `resultat` refusé et nommé (C10-7) ; un `--historique` en lien mort refusé
(C10-8).
"""

from __future__ import annotations

import importlib
import json

import pytest

from .aides import GRAINE, a_forme_de_secret, carte, faux_secret, plan, routine_passage
from .test_c10_montage import carte_de, carte_simulee, ecrire_sequence, lignes, simuler


@pytest.fixture
def module_simulation():
    """Le module de la simulation, importé à la demande comme dans les aides de l'auteur."""
    return importlib.import_module("empire_harnais.controle.simulation")


def test_c10_soldat_le_general_null_en_dernier(banc):
    """C10-2 : une carte sans assigné va à la ligne du général `null`, rangée en dernier ; la
    règle d'A3-3 la tire, et la raison le dit."""
    orpheline = carte("o1", routine_passage(), "chasseur")
    orpheline["assignee"] = None
    banc.cartes([orpheline, carte("t1", routine_passage(), "juriste")])
    plan(banc.lancer("--executer"))
    tous = lignes(banc.historique)
    assert [x["general"] for x in tous] == ["juriste", None]
    nulle = tous[-1]
    assert nulle["intensite"] == "normal" and "aucun assigné" in nulle["raison"]
    assert carte_de(nulle, "o1")["tiree"] is True


def test_c10_soldat_une_carte_deja_ecrite_ne_l_est_pas_deux_fois(banc):
    """C10-6 : le curseur perdu, la carte est relue ; sa ligne n'est pas écrite deux fois."""
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    plan(banc.lancer("--executer"))
    avant = banc.historique.read_bytes()
    banc.curseur.unlink()
    second = plan(banc.lancer("--executer"))
    assert second["historique"] == []
    assert banc.historique.read_bytes() == avant


def test_c10_soldat_un_general_a_forme_de_secret_rend_2(
    module_simulation, banc, tmp_path, capsys
):
    """C10-8 et C10-12 : un général à forme de secret est hors de la forme : code 2, rien
    d'écrit, et la valeur n'est ni sur la sortie ni sur l'erreur."""
    sequence = ecrire_sequence(
        tmp_path, {"pas": [{"tirage": [carte_simulee("p1", general=faux_secret())]}]}
    )
    h = tmp_path / "simule.jsonl"
    code, sortie, erreur = simuler(module_simulation, capsys, banc.config, sequence, h)
    assert code == 2 and not h.exists()
    assert "general" in erreur
    assert not a_forme_de_secret(sortie + erreur)


def test_c10_soldat_une_intensite_inconnue_est_refusee(controle, reglages):
    """C10-4 : `etats` ne porte que normal, renforce, reduit ou arret."""
    with pytest.raises(ValueError, match="etats"):
        controle.tirer(
            [carte("c1", routine_passage(), "chasseur")],
            reglages,
            graine=GRAINE,
            etats={"chasseur": "furieux"},
        )


def test_c10_soldat_un_lot_type_sans_resultat_est_refuse(controle, tmp_path):
    """C10-7 : une ligne `type: lot` sans `resultat` est refusée, son numéro nommé."""
    h = tmp_path / "historique.jsonl"
    h.write_text(
        json.dumps({"type": "lot", "general": "chasseur", "carte": "x"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="ligne 1"):
        controle.lire_historique(h)


def test_c10_soldat_un_historique_en_lien_mort_rend_2(
    module_simulation, banc, tmp_path, capsys
):
    """C10-8 : un `--historique` qui est un lien mort existe déjà : code 2, et sa cible n'est
    pas créée."""
    sequence = ecrire_sequence(tmp_path, {"pas": [{"tirage": [carte_simulee("p1")]}]})
    cible = tmp_path / "ailleurs.jsonl"
    h = tmp_path / "simule.jsonl"
    h.symlink_to(cible)
    code, _, erreur = simuler(module_simulation, capsys, banc.config, sequence, h)
    assert code == 2 and "historique" in erreur
    assert not cible.exists()
