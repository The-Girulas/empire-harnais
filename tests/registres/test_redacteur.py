"""Le rédacteur unique : l'en-tête des registres (INTERFACES § 5) et l'auteur (EX-032)."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.registres.redacteur import (
    EnteteIllisible,
    extraire_entete,
    manques_auteur,
    manques_entete,
    profil_courant,
    verifier_chemins,
)

from .conftest import ENTETE_REGISTRE

RACINE = Path("/home/exemple-essai/.hermes")


def _entete(**champs) -> dict:
    base = {
        "registre": "decisions",
        "redacteur": "default",
        "relecture": "hebdomadaire",
        "lecteurs": ["tous"],
    }
    base.update(champs)
    return {k: v for k, v in base.items() if v is not None}


def test_extraire_l_en_tete_d_un_registre():
    assert extraire_entete(ENTETE_REGISTRE) == _entete(registre="essais")


def test_pas_d_en_tete_rend_none():
    assert extraire_entete("# Titre\n\n---\nregistre: x\n---\n") is None


def test_en_tete_yaml_illisible_leve():
    with pytest.raises(EnteteIllisible):
        extraire_entete("---\nregistre: [ouvert\n---\n")


def test_en_tete_non_table_leve():
    with pytest.raises(EnteteIllisible):
        extraire_entete("---\n- une liste\n---\n")


def test_un_en_tete_complet_est_accepte():
    assert manques_entete(_entete(), {}) == []


def test_un_livrable_n_exige_que_le_redacteur():
    assert manques_entete({"titre": "x", "redacteur": "chasseur"}, {}) == []


@pytest.mark.parametrize(
    ("entete", "attendu"),
    [
        (None, "aucun en-tête"),
        (_entete(redacteur=None), "redacteur"),
        (_entete(redacteur=["default", "chasseur"]), "un seul rédacteur"),
        (_entete(redacteur="Default Profil"), "nom de profil"),
        (_entete(registre=""), "registre"),
        (_entete(registre="Mes Décisions"), "registre"),
        (_entete(relecture="mensuelle"), "relecture"),
        (_entete(relecture=None), "relecture"),
        (_entete(lecteurs="tous"), "lecteurs"),
        (_entete(lecteurs=[]), "lecteurs"),
        (_entete(lecteurs=None), "lecteurs"),
    ],
    ids=[
        "sans-en-tete",
        "sans-redacteur",
        "deux-redacteurs",
        "redacteur-hors-format",
        "registre-vide",
        "registre-hors-format",
        "relecture-hors-liste",
        "relecture-absente",
        "lecteurs-pas-une-liste",
        "lecteurs-vide",
        "lecteurs-absents",
    ],
)
def test_en_tete_refuse(entete, attendu):
    manques = manques_entete(entete, {})
    assert manques and any(attendu in m for m in manques), manques


def test_la_liste_des_relectures_est_un_reglage():
    reglages = {"registres": {"relectures": ["mensuelle"]}}
    assert manques_entete(_entete(relecture="mensuelle"), reglages) == []
    assert manques_entete(_entete(relecture="hebdomadaire"), reglages)


def test_auteur_egal_au_redacteur_accepte():
    assert manques_auteur(_entete(), "default") == []


def test_auteur_autre_refuse():
    manques = manques_auteur(_entete(), "juriste")
    assert manques and "juriste" in manques[0] and "default" in manques[0]


@pytest.mark.parametrize(
    ("environ", "attendu"),
    [
        ({"HERMES_HOME": str(RACINE)}, "default"),
        ({"HERMES_HOME": str(RACINE / "profiles" / "chasseur")}, "chasseur"),
        ({"HERMES_PROFILE": "poste"}, "poste"),
        ({"HERMES_PROFILE_NAME": "juriste"}, "juriste"),
        (
            {
                "HERMES_HOME": str(RACINE / "profiles" / "juriste"),
                "HERMES_PROFILE": "chasseur",
            },
            "juriste",
        ),
        ({"HERMES_HOME": "/ailleurs/maison", "HERMES_PROFILE": "poste"}, "poste"),
        ({}, None),
    ],
    ids=[
        "racine-default",
        "profil-servi",
        "epingle-profile",
        "epingle-profile-name",
        "home-prime-sur-epingle",
        "home-inconnu-epingle",
        "aucun",
    ],
)
def test_profil_courant(environ, attendu):
    assert profil_courant(environ, RACINE) == attendu


def test_verifier_un_dossier_de_registres(tmp_path):
    (tmp_path / "a.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    (tmp_path / "LISEZMOI.md").write_text("# Pas un registre\n", encoding="utf-8")
    assert verifier_chemins([tmp_path], {}) == []


def test_verifier_refuse_deux_registres_du_meme_nom(tmp_path):
    (tmp_path / "a.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    (tmp_path / "b.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    manques = verifier_chemins([tmp_path], {})
    assert len(manques) == 1 and "essais" in manques[0] and "a.md" in manques[0]


def test_verifier_refuse_un_registre_a_l_en_tete_invalide(tmp_path):
    texte = ENTETE_REGISTRE.replace("relecture: hebdomadaire", "relecture: jamais")
    (tmp_path / "a.md").write_text(texte, encoding="utf-8")
    manques = verifier_chemins([tmp_path], {})
    assert manques and "relecture" in manques[0] and "a.md" in manques[0]


# ------------------------------------------------ pour le crochet pre_tool_call de la vague 2


def test_refus_du_redacteur_d_un_registre(tmp_path):
    from empire_harnais.registres.redacteur import refus_du_redacteur

    chemin = tmp_path / "a.md"
    chemin.write_text(ENTETE_REGISTRE, encoding="utf-8")
    assert refus_du_redacteur(chemin, "default") == []
    refus = refus_du_redacteur(chemin, "chasseur")
    assert refus and "default" in refus[0] and "chasseur" in refus[0]


def test_refus_du_redacteur_ignore_un_fichier_sans_redacteur(tmp_path):
    from empire_harnais.registres.redacteur import refus_du_redacteur

    libre = tmp_path / "libre.md"
    libre.write_text("# Note libre\n", encoding="utf-8")
    assert refus_du_redacteur(libre, "chasseur") == []
    assert refus_du_redacteur(tmp_path / "absent.md", "chasseur") == []


def test_refus_du_redacteur_en_tete_illisible_refuse(tmp_path):
    from empire_harnais.registres.redacteur import refus_du_redacteur

    casse = tmp_path / "casse.md"
    casse.write_text("---\nredacteur: [ouvert\n---\n", encoding="utf-8")
    assert refus_du_redacteur(casse, "default")


@pytest.mark.parametrize(
    "detour",
    ["absent/../a.md", "a.md/../a.md", "./x/./../a.md"],
    ids=["absent", "fichier", "points"],
)
def test_refus_du_redacteur_sur_le_chemin_que_hermes_resout(tmp_path, detour):
    """W3b, R63 : Hermes écrit le chemin résolu (Path.resolve, tools/file_tools_paths.py:
    170-173) ; le chemin brut ne s'ouvre pas (dossier absent, fichier pris pour un dossier)."""
    from empire_harnais.registres.redacteur import refus_du_redacteur

    (tmp_path / "a.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    refus = refus_du_redacteur(f"{tmp_path}/{detour}", "chasseur")
    assert refus and "« default »" in refus[0]
