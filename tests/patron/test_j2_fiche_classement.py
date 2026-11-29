"""J2, paquet A6 : la fiche de classement de R12 (A6-8).

Critères : `[source privée]` de la campagne. À l'étape 1, `controle-etape`
refuse une fiche de classement à laquelle manque la réponse à l'une des huit questions du
contrat (`contrats.yaml`, étape 1), et le manque nomme le champ. Une fiche complète,
`irreversibles: []` compris, est acceptée. Le contrat de J1 exige déjà ces champs : ces essais
peuvent être verts dès `ea3806f`.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import REGLAGES, copie

# (question du contrat, le champ qui y répond) ; la septième en a deux.
QUESTIONS = [
    (1, "urgence"),
    (2, "playbook"),
    (3, "terrain"),
    (4, "irreversibles"),
    (5, "niveau"),
    (6, "proprietaire"),
    (7, "tolerances"),
    (7, "intensite_controle"),
    (8, "echeance"),
]


@pytest.mark.parametrize(
    "question,champ", QUESTIONS, ids=[f"q{q}-{c}" for q, c in QUESTIONS]
)
def test_fiche_de_classement_refusee_sans_une_reponse(
    question, champ, sorties, dossier
):
    """A6-8 : sans la réponse à une des huit questions, la fiche est refusée ; le manque nomme
    le champ."""
    fiche = copie(sorties[1])
    del fiche[champ]
    manques = verifier_sortie(1, fiche, reglages=REGLAGES, base=dossier)
    assert manques, f"question {question} : fiche acceptée sans {champ}"
    assert any(champ in m for m in manques), manques


def test_fiche_de_classement_complete_acceptee(sorties, dossier):
    """A6-8 : une fiche complète est acceptée, `irreversibles: []` compris (la liste vide
    répond « rien »)."""
    fiche = copie(sorties[1])
    fiche["irreversibles"] = []
    assert verifier_sortie(1, fiche, reglages=REGLAGES, base=dossier) == []
