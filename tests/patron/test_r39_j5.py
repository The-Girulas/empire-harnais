"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés `patron.*` que J1 n'a pas jouées.

Chaque essai joue le même cas avec deux valeurs de la clé ; seule la clé change. Les réglages
passent par un dictionnaire (fusionné sur les défauts du module), sauf pour `patron.journal`,
que la commande lit dans l'instance nommée par `--config`. Les sorties valides, les blocs de
V2-1 et la commande viennent des montages existants du dossier.
"""

from __future__ import annotations

import json

from empire_harnais.patron.controle_carte import verifier_carte
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import carte_valide, copie, ecrire_md
from .test_cli import _config, lancer
from .test_v2_1_blocs import REGLAGES_V21, c, complete, nomme


def _patron(base: dict | None = None, **patron) -> dict:
    return {**c(base or {}), "patron": patron}


def test_r39_patron__boucle_max_tours(sorties, dossier):
    # Lecteur : src/empire_harnais/patron/controle_etape.py:270 (`patron.boucle_max_tours`).
    sortie = copie(sorties[2])
    sortie["tour"] = 4
    refuse = verifier_sortie(
        2, sortie, reglages=_patron(boucle_max_tours=3), base=dossier
    )
    accepte = verifier_sortie(
        2, sortie, reglages=_patron(boucle_max_tours=5), base=dossier
    )
    assert refuse == ["boucle bornée : tour 4 au-delà de 3, remonter à l'orchestrateur"]
    assert accepte == []


def test_r39_patron__p4_tours_max(sorties, dossier):
    # Lecteur : src/empire_harnais/patron/controle_etape.py:268 (`patron.p4_tours_max`).
    sortie = copie(sorties[7])
    sortie["tour"] = 4
    refuse = verifier_sortie(7, sortie, reglages=_patron(p4_tours_max=3), base=dossier)
    accepte = verifier_sortie(7, sortie, reglages=_patron(p4_tours_max=4), base=dossier)
    assert refuse == ["boucle bornée : tour 4 au-delà de 3, remonter à l'orchestrateur"]
    assert accepte == []


def test_r39_patron__controle_carte_portes(sorties, dossier):
    # Lecteur : src/empire_harnais/patron/controle_etape.py:388 (`patron.controle_carte_portes`).
    sortie = copie(sorties[7])
    del sortie["carte_brouillard"]
    refuse = verifier_sortie(
        7, sortie, reglages=_patron(controle_carte_portes=["P2", "P4"]), base=dossier
    )
    accepte = verifier_sortie(
        7, sortie, reglages=_patron(controle_carte_portes=["P2"]), base=dossier
    )
    assert any("carte_brouillard" in m for m in refuse), refuse
    assert accepte == []


def test_r39_patron__exploration():
    # Lecteurs : src/empire_harnais/patron/controle_carte.py:105, :154 et :201.
    carte = copie(carte_valide())
    carte["passes"] = [{"questions_nouvelles": 2}, {"questions_nouvelles": 0}]
    exige_deux = {"patron": {"exploration": {"passes_steriles_arret": 2}}}
    exige_une = {"patron": {"exploration": {"passes_steriles_arret": 1}}}
    assert verifier_carte(carte, reglages=exige_deux) == [
        "arrêt non prouvé : les 2 dernières passes doivent être stériles"
    ]
    assert verifier_carte(carte, reglages=exige_une) == []


def test_r39_patron__fin(sorties, dossier):
    # Lecteurs : src/empire_harnais/patron/controle_etape.py:180, :181 et :190 (`patron.fin.etapes`).
    sortie = complete(12, sorties)
    del sortie["passation"]
    refuse = verifier_sortie(
        12,
        sortie,
        reglages=_patron(REGLAGES_V21, fin={"etapes": [9, 12]}),
        base=dossier,
    )
    accepte = verifier_sortie(
        12, sortie, reglages=_patron(REGLAGES_V21, fin={"etapes": [9]}), base=dossier
    )
    assert "champ absent : passation" in refuse, refuse
    assert not nomme(accepte, "passation"), accepte


def test_r39_patron__journal(sorties, dossier, tmp_path):
    # Lecteur : src/empire_harnais/patron/cli.py:104 (`patron.journal`, sans `--journal`).
    fichier = ecrire_md(dossier / "classement.md", sorties[1])

    def journal_ecrit(nom: str):
        cible = tmp_path / nom
        config = _config(tmp_path, f"patron:\n  journal: {cible}\n")
        assert lancer("patron", "controle-etape", str(fichier), "--config", config) == 0
        return cible

    un, deux = journal_ecrit("un.jsonl"), journal_ecrit("deux.jsonl")
    for cible in (un, deux):
        (ligne,) = cible.read_text(encoding="utf-8").splitlines()
        assert json.loads(ligne)["accepte"] is True


def test_r39_patron__mentions_interdites(sorties, dossier):
    # Lecteur : src/empire_harnais/patron/controle_etape.py:369 (`patron.mentions_interdites`).
    sortie = copie(sorties[7])
    sortie["jalons"] = ["TBD"]
    refuse = verifier_sortie(
        7, sortie, reglages=_patron(mentions_interdites=["TBD"]), base=dossier
    )
    accepte = verifier_sortie(
        7, sortie, reglages=_patron(mentions_interdites=["A_FAIRE"]), base=dossier
    )
    assert refuse == ["mention interdite : « TBD » (jalons[0])"]
    assert accepte == []


def test_r39_patron__niveaux(dossier):
    # Lecteurs : src/empire_harnais/patron/contrats.py:238 et :49 (`patron.niveaux`).
    sortie = {
        "etape": 6,
        "niveau": "quete",
        "sources": ["carte t_1"],
        "une_ligne": "option B",
    }
    refuse = verifier_sortie(
        6,
        sortie,
        reglages=_patron(niveaux={"quete": {"en_une_ligne": [3, 5]}}),
        base=dossier,
    )
    accepte = verifier_sortie(
        6,
        sortie,
        reglages=_patron(niveaux={"quete": {"en_une_ligne": [3, 5, 6]}}),
        base=dossier,
    )
    assert refuse == ["une ligne non permise : étape 6 au niveau quete"]
    assert accepte == []


def test_r39_patron__outils_obligatoires_des(sorties, dossier):
    # Lecteurs : src/empire_harnais/patron/contrats.py:206, controle_etape.py:120 et regles.py:58.
    sortie = copie(sorties[6])
    del sortie["outils"]["premortem"]
    exige = _patron(outils_obligatoires_des={"premortem": "eclair"})
    dispense = _patron(outils_obligatoires_des={"premortem": "campagne"})
    refuse = verifier_sortie(6, sortie, reglages=exige, base=dossier)
    accepte = verifier_sortie(6, sortie, reglages=dispense, base=dossier)
    assert any("outil obligatoire absent : premortem" in m for m in refuse), refuse
    assert not nomme(accepte, "premortem"), accepte


def test_r39_patron__questions_manquantes_portes(sorties, dossier):
    # Lecteur : src/empire_harnais/patron/regles.py:35 (`patron.questions_manquantes_portes`).
    sortie = complete(4, sorties)
    del sortie["questions_manquantes"]
    refuse = verifier_sortie(
        4,
        sortie,
        reglages=_patron(REGLAGES_V21, questions_manquantes_portes=["P2"]),
        base=dossier,
    )
    accepte = verifier_sortie(
        4,
        sortie,
        reglages=_patron(REGLAGES_V21, questions_manquantes_portes=[]),
        base=dossier,
    )
    assert nomme(refuse, "champ absent : questions_manquantes"), refuse
    assert not nomme(accepte, "questions_manquantes"), accepte


def test_r39_patron__sortie_lignes_max(sorties, dossier, tmp_path, capsys):
    # Lecteur : src/empire_harnais/patron/cli.py:146 (`patron.sortie_lignes_max`).
    sortie = copie(sorties[2])
    for cle in ("destination", "appetit", "echeance", "enonce", "hors_perimetre"):
        del sortie[cle]
    fichier = ecrire_md(dossier / "mission.md", sortie)
    journal = tmp_path / "journal.jsonl"

    def lignes(maximum: int) -> list[str]:
        config = _config(tmp_path, f"patron:\n  sortie_lignes_max: {maximum}\n")
        args = ("controle-etape", str(fichier), "--journal", str(journal))
        assert lancer("patron", *args, "--config", config) == 1
        return capsys.readouterr().out.splitlines()

    assert len(lignes(3)) == 3
    assert len(lignes(10)) == 6
