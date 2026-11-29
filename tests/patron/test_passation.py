"""La passation Kanban (préparation de R02 pour la vague 2) : où une carte porte son étape et sa sortie.

Formes tirées du code Hermes installé (v0.22.5) :
- `kanban_complete` : task_id, summary, metadata (dict libre), result, created_cards, artifacts
  (tools/kanban_tools_schemas.py:91-163) ; artifacts est replié dans metadata["artifacts"]
  (tools/kanban_tools.py:383-395).
- `kanban_request_review` : task_id, summary (exigé), reviewer, metadata, artifacts
  (tools/kanban_tools_schemas.py:225-276).
- une carte n'a pas de champ « étape » écrivable : `tasks.current_step_key` existe mais seul un
  filtre de liste le lit (hermes_cli/kanban_db.py:823, 1420-1434) ; `create_task` ne l'accepte pas
  (hermes_cli/kanban_db.py:1156-1170). L'étape vit donc dans le corps de la carte.
"""

from __future__ import annotations

import pytest

from empire_harnais.patron.passation import (
    EnteteInvalide,
    chemin_sortie,
    etape_de_carte,
    verifier_passation,
)

from .exemples import copie, ecrire_md

CORPS = "---\npatron:\n  etape: 2\n  niveau: operation\n---\n\nCadrer la mission.\n"
NIVEAUX_ATTENDUS = "un de eclair, quete, operation, campagne attendu"
SANS_SORTIE_9 = "sortie absente : l'étape 9 exige son artefact (metadata.patron.sortie ou artifacts)"


def test_etape_lue_dans_le_corps_de_carte():
    assert etape_de_carte(CORPS) == 2


def test_carte_sans_etape():
    """Hors patron : pas d'en-tête, ou un en-tête sans clé `patron`."""
    assert etape_de_carte("Une carte ordinaire.") is None
    assert etape_de_carte("---\ntitre: x\n---\n") is None
    assert etape_de_carte("") is None
    assert etape_de_carte(None) is None


# Un en-tête patron malformé est refusé, jamais lu comme « hors patron » (R02).
ENTETES_INVALIDES = [
    (
        '---\npatron: {etape: "1"}\n---',
        "en-tête patron invalide : patron.etape = « 1 » (texte), un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron:\n  etape: 13\n---\n",
        "en-tête patron invalide : patron.etape = « 13 », un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron:\n  etape: 14\n---\n",
        "en-tête patron invalide : patron.etape = « 14 », un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron:\n  etape: 1.0\n---\n",
        "en-tête patron invalide : patron.etape = « 1.0 » (nombre décimal), un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron:\n  etape: true\n---\n",
        "en-tête patron invalide : patron.etape = « True » (booléen), un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron:\n  niveau: operation\n---\n",
        "en-tête patron invalide : patron.etape absent, un entier de 1 à 12 attendu",
    ),
    (
        "---\npatron: 2\n---\n",
        "en-tête patron invalide : patron = « 2 », un objet {etape: N} attendu",
    ),
    (
        "---\npatron: {etape: 2\n---\n",
        (
            "en-tête patron invalide : frontmatter YAML invalide : expected ',' or '}', "
            "but got '<stream end>' (ligne 2, colonne 18)"
        ),
    ),
    (
        "---\npatron:\n  etape: 2\n",
        "en-tête patron invalide : frontmatter non fermé : une ligne `---` manque",
    ),
    (
        "---\npatron:\n  etape: 2\n  niveau: titan\n---\n",
        f"en-tête patron invalide : patron.niveau = « titan », {NIVEAUX_ATTENDUS}",
    ),
    (
        "---\npatron:\n  etape: 2\n---\n",
        f"en-tête patron invalide : patron.niveau absent, {NIVEAUX_ATTENDUS}",
    ),
]


@pytest.mark.parametrize(("corps", "attendu"), ENTETES_INVALIDES)
def test_entete_invalide_refuse_par_etape_de_carte(corps, attendu):
    with pytest.raises(EnteteInvalide) as e:
        etape_de_carte(corps)
    assert str(e.value) == attendu


@pytest.mark.parametrize(("corps", "attendu"), ENTETES_INVALIDES)
def test_entete_invalide_refuse_la_cloture_sans_artefact(corps, attendu):
    assert verifier_passation(corps, {"summary": "fait"}, reglages={}) == [attendu]


def test_entete_invalide_refuse_meme_avec_une_sortie_valide(sorties, dossier):
    """Une sortie bien formée ne rachète pas un en-tête dont l'étape ne se lit pas."""
    chemin = ecrire_md(dossier / "mission.md", sorties[2])
    corps = '---\npatron: {etape: "2"}\n---'
    assert verifier_passation(corps, {"artifacts": [str(chemin)]}, reglages={}) == [
        "en-tête patron invalide : patron.etape = « 2 » (texte), un entier de 1 à 12 attendu"
    ]


def test_chemin_de_sortie_dans_metadata():
    args = {
        "summary": "fait",
        "metadata": {"patron": {"etape": 2, "sortie": "/x/mission.md"}},
    }
    assert chemin_sortie(args) == "/x/mission.md"


def test_chemin_de_sortie_dans_les_artefacts():
    assert (
        chemin_sortie({"artifacts": ["/x/graphique.png", "/x/mission.md"]})
        == "/x/mission.md"
    )
    assert (
        chemin_sortie({"metadata": {"artifacts": ["/x/mission.md"]}}) == "/x/mission.md"
    )
    assert chemin_sortie({"summary": "fait"}) is None


def test_chemin_de_sortie_sans_egard_a_la_casse():
    """Une sortie en `.MD` est la sortie : la clôture ne passe pas pour « sans artefact »."""
    assert (
        chemin_sortie({"artifacts": ["/x/image.PNG", "/x/MISSION.MD"]})
        == "/x/MISSION.MD"
    )
    assert (
        chemin_sortie({"metadata": {"artifacts": ["/x/mission.Md"]}}) == "/x/mission.Md"
    )


def test_passation_sortie_en_majuscules_controlee(sorties, dossier):
    sortie = copie(sorties[2])
    del sortie["destination"]
    chemin = ecrire_md(dossier / "MISSION.MD", sortie)
    assert verifier_passation(CORPS, {"artifacts": [str(chemin)]}, reglages={}) == [
        "champ absent : destination"
    ]


def test_passation_acceptee(sorties, dossier):
    chemin = ecrire_md(dossier / "mission.md", sorties[2])
    args = {"summary": "fait", "artifacts": [str(chemin)]}
    assert verifier_passation(CORPS, args, reglages={}) == []


def test_passation_refusee_sans_sortie():
    assert verifier_passation(CORPS, {"summary": "fait"}, reglages={}) == [
        "sortie absente : l'étape 2 exige son artefact (metadata.patron.sortie ou artifacts)"
    ]


def test_passation_refusee_sortie_incomplete(sorties, dossier):
    sortie = copie(sorties[2])
    del sortie["destination"]
    chemin = ecrire_md(dossier / "mission.md", sortie)
    args = {"summary": "fait", "metadata": {"patron": {"sortie": str(chemin)}}}
    assert verifier_passation(CORPS, args, reglages={}) == [
        "champ absent : destination"
    ]


def test_passation_l_etape_de_la_carte_prime(sorties, dossier):
    """La carte dit l'étape ; une sortie d'une autre étape ne la ferme pas."""
    chemin = ecrire_md(dossier / "classement.md", sorties[1])
    manques = verifier_passation(CORPS, {"artifacts": [str(chemin)]}, reglages={})
    assert "étape attendue 2 : la sortie dit 1" in manques


def test_passation_sortie_illisible(dossier):
    (dossier / "vide.md").write_text("pas de frontmatter\n", encoding="utf-8")
    manques = verifier_passation(
        CORPS, {"artifacts": [str(dossier / "vide.md")]}, reglages={}
    )
    assert manques == ["sortie illisible : aucun frontmatter YAML en tête de vide.md"]


def test_carte_sans_etape_rien_a_controler():
    assert (
        verifier_passation("Une carte ordinaire.", {"summary": "fait"}, reglages={})
        == []
    )


# Le niveau de la carte prime sur celui que déclare l'exécutant (EX-056).


def test_carte_de_l_etape_1_sans_niveau(sorties, dossier):
    """L'étape 1 fixe le niveau : sa carte peut ne pas le porter."""
    corps = "---\npatron:\n  etape: 1\n---\n"
    assert etape_de_carte(corps) == 1
    chemin = ecrire_md(dossier / "classement.md", sorties[1])
    assert verifier_passation(corps, {"artifacts": [str(chemin)]}, reglages={}) == []


def test_niveau_de_la_carte_prime_sur_une_ligne(dossier):
    """Une carte d'opération à l'étape 12 ne se clôt pas en une ligne d'éclair."""
    une_ligne = {
        "etape": 12,
        "niveau": "eclair",
        "sources": ["carte t_1"],
        "une_ligne": "trié, rien à signaler, aucune leçon",
    }
    chemin = ecrire_md(dossier / "clore.md", une_ligne)
    corps = "---\npatron:\n  etape: 12\n  niveau: operation\n---\n"
    assert verifier_passation(corps, {"artifacts": [str(chemin)]}, reglages={}) == [
        "niveau attendu operation : la sortie dit eclair",
        "une ligne non permise : étape 12 au niveau operation",
    ]


def test_niveau_de_la_carte_prime_sur_les_outils(sorties, dossier):
    """Une sortie d'opération qui se dit d'éclair n'échappe pas aux outils de l'opération."""
    sortie = copie(sorties[9])
    sortie["niveau"] = "eclair"
    del sortie["outils"]
    chemin = ecrire_md(dossier / "execution.md", sortie)
    corps = "---\npatron:\n  etape: 9\n  niveau: operation\n---\n"
    assert verifier_passation(corps, {"artifacts": [str(chemin)]}, reglages={}) == [
        "niveau attendu operation : la sortie dit eclair",
        "outil obligatoire absent : tests_avant (seuil : quete)",
        "outil obligatoire absent : gel_critere (seuil : operation)",
        "outil obligatoire absent : carnet_de_marche (seuil : au_dela_eclair)",
        "outil obligatoire absent : enlisement_budgets_releve (seuil : operation)",
        "outil obligatoire absent : socle_vert (seuil : operation)",
        "outil obligatoire absent : assemblage (seuil : operation)",
    ]


# Hermes garde le corps de carte tel quel (hermes_cli/kanban_db.py:1273,
# tools/kanban_tools.py:1134) : l'en-tête peut suivre des lignes blanches.


@pytest.mark.parametrize("tete", ["\n", "\n\n", "  \n\t\n", "\r\n", "\ufeff\n", "\n\ufeff"])
def test_lignes_blanches_de_tete_restent_au_patron(tete):
    corps = tete + "---\npatron:\n  etape: 9\n  niveau: operation\n---\n"
    assert etape_de_carte(corps) == 9
    assert verifier_passation(corps, {"summary": "fait"}, reglages={}) == [
        SANS_SORTIE_9
    ]


def test_exemple_du_controleur_jamais_hors_patron():
    """Le corps du Contrôleur se lit à l'étape 9 ; sans niveau, il est refusé, jamais accepté."""
    corps = "\n---\npatron:\n  etape: 9\n---\n"
    assert verifier_passation(corps, {"summary": "fait"}, reglages={}) == [
        f"en-tête patron invalide : patron.niveau absent, {NIVEAUX_ATTENDUS}"
    ]


@pytest.mark.parametrize(
    ("corps", "ligne"),
    [
        ("Titre de la carte\n---\npatron:\n  etape: 9\n  niveau: operation\n---\n", 3),
        ("---\ntitre: x\n---\n\n---\npatron:\n  etape: 9\n---\n", 6),
        ("Une carte.\npatron: {etape: 9}\n", 2),
        ("Une carte.\n  'patron' : 9\n", 2),
    ],
)
def test_cle_patron_hors_de_l_entete_refusee(corps, ligne):
    """Une clé `patron` ailleurs qu'en tête refuse la clôture : la carte ne sort pas du patron."""
    attendu = (
        f"en-tête patron invalide : clé patron hors de l'en-tête de tête (ligne {ligne}), "
        "l'en-tête doit ouvrir le corps"
    )
    with pytest.raises(EnteteInvalide) as e:
        etape_de_carte(corps)
    assert str(e.value) == attendu
    assert verifier_passation(corps, {"summary": "fait"}, reglages={}) == [attendu]


def test_le_mot_patron_dans_le_texte_reste_hors_patron():
    corps = "Voir le patron : la suite.\npatronage: non\n"
    assert etape_de_carte(corps) is None
    assert verifier_passation(corps, {"summary": "fait"}, reglages={}) == []
