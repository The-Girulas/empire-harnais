"""V25-1 : les gabarits M/ETHANE et JESIP, et leurs contrôles (spec du paquet V2-5,
[source privée])."""

from __future__ import annotations

import pytest

from .montage_k import crise, sans_section

NOMS_K = (
    "tableau_situation",
    "journal_decisions",
    "suivi_actions",
    "note_reflexion",
    "retex",
    "liste_urgence",
    "marche_manuelle",
    "scenario_exercice",
)
NOMS_K2 = ("premier_compte_rendu", "point_situation")

TITRES_METHANE = (
    "Incident majeur",
    "Lieu",
    "Type",
    "Dangers",
    "Accès",
    "Victimes",
    "Secours",
)
TITRES_JESIP = (
    "Que se passe-t-il",
    "Quels impacts",
    "Quels risques",
    "Que peut-il arriver, et que fait-on",
    "Risques de l'inaction",
)
ENTETES_JESIP = ("État : ", "Décision attendue : ", "Prochaine échéance : ")

PCR_OK = """# Premier compte rendu : fuite chez un client

## Incident majeur
Déclaré : oui

## Lieu
Le serveur de fichiers du client.

## Type
Une fuite de données personnelles.

## Dangers
Une diffusion publique des données.

## Accès
Par le portail du client seulement.

## Victimes
Environ deux cents personnes dont les données sont exposées.

## Secours
L'autorité de contrôle, prévenue dans le délai légal.
"""

POINT_OK = """# Point de situation : fuite chez un client

État : alerte, depuis le début de la matinée
Décision attendue : notifier ou non l'autorité de contrôle
Prochaine échéance : 2027-03-04T09:00:00Z

## Que se passe-t-il
Un client signale des données exposées.

## Quels impacts
Deux cents personnes, une relation client.

## Quels risques
Une diffusion publique ; une sanction.

## Que peut-il arriver, et que fait-on
La preuve tombe ou non ; on isole et on prépare l'attente.

## Risques de l'inaction
L'échéance légale passe sans notification.
"""


def _manques_pcr(texte):
    return crise("ecrits").verifier_premier_compte_rendu(texte)


def _manques_point(texte):
    return crise("ecrits").verifier_point_situation(texte)


def _positions(texte, marques):
    return [texte.index(m) for m in marques]


# ------------------------------------------------------------------ les noms


def test_v25_1_noms_k2_et_noms_de_k_inchanges():
    g = crise("gabarits")
    assert tuple(g.NOMS_K2) == NOMS_K2
    assert tuple(g.NOMS) == NOMS_K


@pytest.mark.parametrize("nom", NOMS_K2)
def test_v25_1_gabarit_se_lit(nom):
    texte = crise("gabarits").gabarit(nom)
    assert texte.strip()
    assert "{{appel}}" in texte


def test_v25_1_gabarit_methane():
    texte = crise("gabarits").gabarit("premier_compte_rendu")
    assert texte.splitlines()[0].startswith("# Premier compte rendu")
    marques = [f"\n## {t}\n" for t in TITRES_METHANE]
    positions = _positions(texte, marques)
    assert positions == sorted(positions)
    assert "Déclaré : " in texte


def test_v25_1_gabarit_point_jesip():
    texte = crise("gabarits").gabarit("point_situation")
    assert texte.splitlines()[0].startswith("# Point de situation")
    premier_titre = texte.index("\n## ")
    for entete in ENTETES_JESIP:
        assert texte.index(entete) < premier_titre
    positions = _positions(texte, [f"\n## {t}\n" for t in TITRES_JESIP])
    assert positions == sorted(positions)


# ------------------------------------------------------------------ M/ETHANE, le contrôle


def test_v25_1_premier_compte_rendu_qui_tient():
    assert _manques_pcr(PCR_OK) == []


def test_v25_1_premier_compte_rendu_declare_non():
    assert _manques_pcr(PCR_OK.replace("Déclaré : oui", "Déclaré : non")) == []


@pytest.mark.parametrize("titre", TITRES_METHANE)
def test_v25_1_premier_compte_rendu_sans_une_section(titre):
    manques = _manques_pcr(sans_section(PCR_OK, titre))
    assert manques
    assert titre in " ".join(manques)


def test_v25_1_premier_compte_rendu_section_vide():
    texte = PCR_OK.replace("Le serveur de fichiers du client.\n", "")
    manques = _manques_pcr(texte)
    assert manques and "Lieu" in " ".join(manques)


PCR_FAUTIFS = {
    "sans titre": PCR_OK.replace(
        "# Premier compte rendu : fuite chez un client", "# Compte rendu"
    ),
    "titre vide": PCR_OK.replace(
        "# Premier compte rendu : fuite chez un client", "# Premier compte rendu : "
    ),
    "declare absent": PCR_OK.replace("Déclaré : oui\n", "Oui, déclaré.\n"),
    "declare hors forme": PCR_OK.replace("Déclaré : oui", "Déclaré : peut-être"),
    "ordre": PCR_OK.replace("## Type\n", "## TEMP\n")
    .replace("## Dangers\n", "## Type\n")
    .replace("## TEMP\n", "## Dangers\n"),
}


@pytest.mark.parametrize("cas", sorted(PCR_FAUTIFS))
def test_v25_1_premier_compte_rendu_fautif(cas):
    assert _manques_pcr(PCR_FAUTIFS[cas])


def test_v25_1_premier_compte_rendu_declare_nomme():
    manques = _manques_pcr(PCR_FAUTIFS["declare absent"])
    assert "Déclaré" in " ".join(manques)


# ------------------------------------------------------------------ JESIP, le contrôle


def test_v25_1_point_qui_tient():
    assert _manques_point(POINT_OK) == []


def test_v25_1_point_echeance_a_fuseau_hors_utc():
    texte = POINT_OK.replace("2027-03-04T09:00:00Z", "2027-03-04T10:00:00+01:00")
    assert _manques_point(texte) == []


@pytest.mark.parametrize("titre", TITRES_JESIP)
def test_v25_1_point_sans_une_section(titre):
    manques = _manques_point(sans_section(POINT_OK, titre))
    assert manques
    assert titre in " ".join(manques)


def test_v25_1_point_section_vide():
    texte = POINT_OK.replace("L'échéance légale passe sans notification.\n", "")
    manques = _manques_point(texte)
    assert manques and "Risques de l'inaction" in " ".join(manques)


POINT_FAUTIFS = {
    "sans titre": (
        POINT_OK.replace("# Point de situation : fuite chez un client", "# Point"),
        "Point de situation",
    ),
    "titre vide": (
        POINT_OK.replace(
            "# Point de situation : fuite chez un client", "# Point de situation : "
        ),
        "Point de situation",
    ),
    "etat absent": (
        POINT_OK.replace("État : alerte, depuis le début de la matinée\n", ""),
        "État",
    ),
    "decision attendue vide": (
        POINT_OK.replace(
            "Décision attendue : notifier ou non l'autorité de contrôle",
            "Décision attendue : ",
        ),
        "Décision attendue",
    ),
    "echeance absente": (
        POINT_OK.replace("Prochaine échéance : 2027-03-04T09:00:00Z\n", ""),
        "Prochaine échéance",
    ),
    "echeance illisible": (
        POINT_OK.replace("2027-03-04T09:00:00Z", "demain matin"),
        "Prochaine échéance",
    ),
    "echeance sans fuseau": (
        POINT_OK.replace("2027-03-04T09:00:00Z", "2027-03-04T09:00:00"),
        "Prochaine échéance",
    ),
    "entete sous un titre": (
        POINT_OK.replace("État : alerte, depuis le début de la matinée\n", "").replace(
            "## Que se passe-t-il\n",
            "## Que se passe-t-il\nÉtat : alerte, depuis le début de la matinée\n",
        ),
        "État",
    ),
}


@pytest.mark.parametrize("cas", sorted(POINT_FAUTIFS))
def test_v25_1_point_fautif(cas):
    texte, nomme = POINT_FAUTIFS[cas]
    manques = _manques_point(texte)
    assert manques
    assert nomme in " ".join(manques)


def test_v25_1_point_ordre():
    texte = (
        POINT_OK.replace("## Quels impacts\n", "## TEMP\n")
        .replace("## Quels risques\n", "## Quels impacts\n")
        .replace("## TEMP\n", "## Quels risques\n")
    )
    assert _manques_point(texte)
