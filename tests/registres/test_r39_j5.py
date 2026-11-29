"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par `registres`.

Les réglages passent par le dictionnaire que reçoivent les fonctions du module ; seule la valeur
de la clé change entre deux passages.
"""

from __future__ import annotations

import threading
import time

import pytest

from empire_harnais.registres import ancrage, ancre, redacteur
from empire_harnais.registres.probleme import controler

from .conftest import ENTETE_REGISTRE, copie, fiche_close


def test_r39_registres__ecriture_ancree(tmp_path):
    # Lecteur : src/empire_harnais/registres/ancrage.py:55 (`registres.ecriture_ancree.racines`),
    # lu par `racines` pour `refus_hors_ancre`.
    ici, ailleurs = tmp_path / "ici", tmp_path / "ailleurs"
    ici.mkdir()
    ailleurs.mkdir()
    fichier = ici / "essais.md"
    fichier.write_text(ENTETE_REGISTRE, encoding="utf-8")

    def reglages(racine):
        return {
            "registres": {
                "ecriture_ancree": {"racines": [str(racine)], "commande": "empire"}
            }
        }

    refus = ancrage.refus_hors_ancre(fichier, reglages(ici))
    libre = ancrage.refus_hors_ancre(fichier, reglages(ailleurs))
    assert len(refus) == 1
    assert "registre ou livrable déclaré" in refus[0]
    assert "`empire registre lire" in refus[0]
    assert libre == []


def test_r39_registres__probleme(tmp_path):
    # Lecteur : src/empire_harnais/registres/probleme.py:156 (`registres.probleme.fermeurs`).
    fiche = copie(fiche_close())
    fiche["close_par"] = "dupont"
    refusee = controler(fiche, {"registres": {"probleme": {"fermeurs": ["default"]}}})
    acceptee = controler(fiche, {"registres": {"probleme": {"fermeurs": ["dupont"]}}})
    assert refusee and any("close_par" in m for m in refusee)
    assert acceptee == []


def test_r39_registres__relectures():
    # Lecteur : src/empire_harnais/registres/redacteur.py:95 (`registres.relectures`).
    entete = {
        "registre": "essais", "redacteur": "default",
        "relecture": "hebdomadaire", "lecteurs": ["tous"],
    }  # fmt: skip
    permise = {"registres": {"relectures": ["hebdomadaire", "jalon"]}}
    autre = {"registres": {"relectures": ["mensuelle"]}}
    assert redacteur.manques_entete(entete, permise) == []
    assert redacteur.manques_entete(entete, autre) == [
        "relecture : une valeur parmi mensuelle (reçu : 'hebdomadaire')"
    ]


def test_r39_registres__verrou_attente_s(registre):
    # Lecteur : src/empire_harnais/registres/ancre.py:276 (`registres.verrou_attente_s`).
    contenu, empreinte_lue = ancre.lire(registre)
    nouveau = contenu + "\nUne ligne de plus.\n"
    pris, rendre = threading.Event(), threading.Event()

    def tenir():
        with ancre.verrou(registre.parent, 5):
            pris.set()
            rendre.wait(5)

    fil = threading.Thread(target=tenir)
    fil.start()
    assert pris.wait(5)
    try:
        court = {"registres": {"verrou_attente_s": 0.1}}
        with pytest.raises(ancre.VerrouOccupe):
            ancre.ecrire(registre, nouveau, empreinte_lue, "default", reglages=court)
        assert registre.read_text(encoding="utf-8") == contenu
        liberer = threading.Timer(0.4, rendre.set)
        liberer.start()
        long = {"registres": {"verrou_attente_s": 5.0}}
        debut = time.monotonic()
        resultat = ancre.ecrire(
            registre, nouveau, empreinte_lue, "default", reglages=long
        )
        assert time.monotonic() - debut >= 0.3
        assert registre.read_text(encoding="utf-8") == nouveau
        assert resultat.avant == empreinte_lue
    finally:
        rendre.set()
        fil.join()
