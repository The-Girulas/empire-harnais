"""AB4 · L'historique d'intensité de R68 : `empire cartes historique-revues`.

`historique-revues --db <copie> --sortie <fichier>` tire de la copie les verdicts des cartes de
revue closes du Contrôleur et les écrit au format qu'attend l'option `--verdict` d'A3
(`controle/routine.py`, `compter_verdict`). Mêmes règles que M3-1 (copie en lecture seule, refus
d'un chemin sous `chemins.hermes`, codes 0, 1, 2, masque) : elles sont jouées pour cette action
dans `test_commandes.py`. Ici, la preuve du format : le fichier rendu, passé à la fonction même
de `--verdict`, ajoute son lot à l'historique. La carte de revue a le corps qu'A3-4 lui pose (le
paquet de revue consigné) ; une carte de revue ouverte et une carte de revue d'un autre profil
sont dans la même copie.
Source : `[source privée]`, AB4 ; `[source privée]`, b13.
"""

from __future__ import annotations

import pytest

from empire_harnais import config

from .aides import GENERAL, base_de_revue, ecrire_config, lancer, reglages_exemple


@pytest.mark.parametrize("statut, lot", [("passe", "accepte"), ("ecarts", "refuse")])
def test_ab4_le_verdict_de_la_revue_close_entre_a_l_historique(
    statut, lot, tmp_path, capsys
):
    """AB4 : le fichier rendu est lu par `compter_verdict` (l'option `--verdict` d'A3) : le lot de
    la carte de revue close du Contrôleur entre à l'historique, une fois, au nom du général de
    la carte jugée ; ni la revue ouverte ni celle d'un autre profil n'y entrent."""
    from empire_harnais.controle.passage import lire_historique
    from empire_harnais.controle.routine import compter_verdict

    cfg = ecrire_config(tmp_path)
    base = base_de_revue(
        tmp_path / "copies" / "chantier.db", reglages_exemple(tmp_path), statut
    )
    sortie = tmp_path / "r68" / "verdicts-revues.json"
    sortie.parent.mkdir()
    resultat = lancer(
        capsys, "historique-revues", "--db", base, "--sortie", sortie, "--config", cfg
    )
    assert resultat.code == 0, resultat.texte
    resultat.json()
    historique = tmp_path / "etat" / "historique.jsonl"
    rendu = compter_verdict(sortie, historique, config.charger(cfg), True)
    assert rendu["revue"] == "revue-t_origine"
    assert rendu["carte"] == "t_origine"
    assert rendu["general"] == GENERAL
    assert rendu["lot"] == lot
    assert rendu["ajout"] == "ajouté"
    lignes = lire_historique(historique)
    assert len(lignes) == 1
    assert lignes[0]["general"] == GENERAL
    assert lignes[0]["carte"] == "t_origine"
    assert lignes[0]["revue"] == "revue-t_origine"
    assert lignes[0]["resultat"] == lot
