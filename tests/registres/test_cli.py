"""`empire registre …` : codes de sortie (0 accepté, 1 refusé, 2 usage), une ligne par manque."""

from __future__ import annotations

import json

import pytest
import yaml

from empire_harnais.cli import main
from empire_harnais.registres import lire

from .conftest import (
    ENTETE_REGISTRE,
    copie,
    ecrire_fiche,
    fiche_close,
    fiche_ouverte,
    registre_problemes,
)
from .test_probleme import REFUS_ATTENUATION, REFUS_CLOTURE


def _source(tmp_path, texte: str):
    chemin = tmp_path / "source.md"
    chemin.write_text(texte, encoding="utf-8")
    return chemin


# ------------------------------------------------ lire et écrire


def test_lire_donne_l_empreinte_puis_le_contenu(registre, capsys):
    assert main(["registre", "lire", str(registre)]) == 0
    sortie = capsys.readouterr().out
    assert sortie.splitlines()[0] == f"empreinte: {lire(registre)[1]}"
    assert sortie.endswith(ENTETE_REGISTRE)


def test_lire_en_json(registre, capsys):
    assert main(["registre", "lire", str(registre), "--json"]) == 0
    donnees = json.loads(capsys.readouterr().out)
    assert donnees["empreinte"] == lire(registre)[1]
    assert donnees["contenu"] == ENTETE_REGISTRE
    assert donnees["redacteur"] == "default" and donnees["registre"] == "essais"


def test_lire_un_fichier_absent_est_une_erreur_d_usage(tmp_path, capsys):
    assert main(["registre", "lire", str(tmp_path / "absent.md")]) == 2


def test_ecrire_par_la_commande(registre, tmp_path, capsys):
    lue = lire(registre)[1]
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", lue]
        + ["--auteur", "default", "--depuis", str(source)]
    )
    assert code == 0
    assert capsys.readouterr().out.strip() == f"écrit : empreinte {lire(registre)[1]}"


def test_ecrire_version_perimee_code_1_et_invitation_a_relire(
    registre, tmp_path, capsys
):
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", "0" * 64]
        + ["--auteur", "default", "--depuis", str(source)]
    )
    sortie = capsys.readouterr().out
    assert code == 1
    assert (
        "version périmée" in sortie
        and lire(registre)[1] in sortie
        and "relis" in sortie
    )


def test_ecrire_auteur_refuse_code_1(registre, tmp_path, capsys):
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", lire(registre)[1]]
        + ["--auteur", "juriste", "--depuis", str(source), "--json"]
    )
    donnees = json.loads(capsys.readouterr().out)
    assert code == 1
    assert donnees["accepte"] is False and donnees["refus"] == "auteur"


def test_l_auteur_se_deduit_du_profil_hermes(registre, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(
        "HERMES_HOME", str(tmp_path / ".hermes" / "profiles" / "chasseur")
    )
    monkeypatch.setenv("EMPIRE_CONFIG", str(_reglages_hermes(tmp_path)))
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", lire(registre)[1]]
        + ["--depuis", str(source)]
    )
    assert code == 1
    assert "chasseur" in capsys.readouterr().out


def test_un_auteur_declare_contraire_au_profil_hermes_est_refuse(
    registre, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv(
        "HERMES_HOME", str(tmp_path / ".hermes" / "profiles" / "chasseur")
    )
    monkeypatch.setenv("EMPIRE_CONFIG", str(_reglages_hermes(tmp_path)))
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", lire(registre)[1]]
        + ["--auteur", "default", "--depuis", str(source)]
    )
    assert code == 1
    sortie = capsys.readouterr().out
    assert "default" in sortie and "chasseur" in sortie
    assert registre.read_text(encoding="utf-8") == ENTETE_REGISTRE


def _reglages_hermes(tmp_path):
    chemin = tmp_path / "empire.yaml"
    chemin.write_text(f"chemins:\n  hermes: {tmp_path / '.hermes'}\n", encoding="utf-8")
    return chemin


def test_ecrire_sans_auteur_ni_profil_est_une_erreur_d_usage(registre, tmp_path):
    source = _source(tmp_path, ENTETE_REGISTRE + "ajout\n")
    code = main(
        ["registre", "ecrire", str(registre), "--empreinte", lire(registre)[1]]
        + ["--depuis", str(source)]
    )
    assert code == 2


def test_ecrire_exige_empreinte_ou_nouveau(registre, tmp_path):
    source = _source(tmp_path, ENTETE_REGISTRE)
    with pytest.raises(SystemExit) as sortie:
        main(
            [
                "registre",
                "ecrire",
                str(registre),
                "--auteur",
                "default",
                "--depuis",
                str(source),
            ]
        )
    assert sortie.value.code == 2


def test_creer_un_registre_neuf(tmp_path):
    source = _source(tmp_path, ENTETE_REGISTRE)
    cible = tmp_path / "neuf.md"
    code = main(
        ["registre", "ecrire", str(cible), "--nouveau", "--auteur", "default"]
        + ["--depuis", str(source)]
    )
    assert code == 0 and cible.read_text(encoding="utf-8") == ENTETE_REGISTRE


# ------------------------------------------------ vérifier et gabarits


def test_verifier_un_dossier(tmp_path, capsys):
    (tmp_path / "a.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    assert main(["registre", "verifier", str(tmp_path)]) == 0
    (tmp_path / "b.md").write_text(ENTETE_REGISTRE, encoding="utf-8")
    assert main(["registre", "verifier", str(tmp_path)]) == 1


@pytest.mark.parametrize(
    "nom", ["fiche-probleme", "entree-probleme", "entree", "entree-dette"]
)
def test_chaque_gabarit_s_affiche(nom, capsys):
    assert main(["registre", "gabarit", nom]) == 0
    assert capsys.readouterr().out.strip()


# ------------------------------------------------ controle-probleme : un essai par refus


def test_controle_probleme_accepte_une_fiche_close_complete(tmp_path, capsys):
    chemin = ecrire_fiche(tmp_path, fiche_close())
    assert main(["registre", "controle-probleme", str(chemin)]) == 0
    assert "accepté" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("mutation", "champ"),
    [(m, c) for _, m, c in REFUS_CLOTURE + REFUS_ATTENUATION],
    ids=[i for i, _, _ in REFUS_CLOTURE + REFUS_ATTENUATION],
)
def test_controle_probleme_refuse(mutation, champ, tmp_path, capsys):
    fiche = copie(fiche_close())
    mutation(fiche)
    chemin = ecrire_fiche(tmp_path, fiche)
    assert main(["registre", "controle-probleme", str(chemin)]) == 1
    sortie = capsys.readouterr().out
    assert sortie.startswith("refusé")
    assert any(champ in ligne for ligne in sortie.splitlines()[1:]), sortie


def test_controle_probleme_sur_le_registre_entier_en_json(tmp_path, capsys):
    mauvaise = copie(fiche_close())
    mauvaise["id"] = "P-2026-10-29-03"
    mauvaise["efficacite"]["constatee"] = False
    chemin = tmp_path / "problemes.md"
    chemin.write_text(registre_problemes([fiche_ouverte(), mauvaise]), encoding="utf-8")
    assert main(["registre", "controle-probleme", str(chemin), "--json"]) == 1
    donnees = json.loads(capsys.readouterr().out)
    assert donnees["accepte"] is False
    assert [f["id"] for f in donnees["fiches"]] == [
        "P-2026-10-28-02",
        "P-2026-10-29-03",
    ]
    assert donnees["fiches"][0]["manques"] == []
    assert donnees["fiches"][1]["manques"]


def test_controle_probleme_une_seule_fiche_du_registre(tmp_path):
    mauvaise = copie(fiche_close())
    mauvaise["id"] = "P-2026-10-29-03"
    del mauvaise["causes"]
    chemin = tmp_path / "problemes.md"
    chemin.write_text(registre_problemes([fiche_ouverte(), mauvaise]), encoding="utf-8")
    assert (
        main(["registre", "controle-probleme", str(chemin), "--id", "P-2026-10-28-02"])
        == 0
    )
    assert (
        main(["registre", "controle-probleme", str(chemin), "--id", "P-2026-10-29-03"])
        == 1
    )
    assert (
        main(["registre", "controle-probleme", str(chemin), "--id", "P-inconnue"]) == 2
    )


def test_controle_probleme_fichier_absent_erreur_d_usage(tmp_path):
    assert main(["registre", "controle-probleme", str(tmp_path / "absente.md")]) == 2


def test_controle_probleme_suit_empire_yaml(tmp_path, capsys):
    """Changer la valeur dans empire.yaml change le comportement (INTERFACES § 2)."""
    fiche = copie(fiche_close())
    fiche["close_par"] = "dupont"
    chemin = ecrire_fiche(tmp_path, fiche)
    assert main(["registre", "controle-probleme", str(chemin)]) == 1
    reglages = tmp_path / "empire.yaml"
    reglages.write_text(
        yaml.safe_dump({"registres": {"probleme": {"fermeurs": ["dupont"]}}}),
        encoding="utf-8",
    )
    assert (
        main(["registre", "controle-probleme", str(chemin), "--config", str(reglages)])
        == 0
    )


# ------------------------------------------------ l'écriture ancrée tient la règle des fiches


def test_ecrire_le_registre_des_problemes_refuse_une_cloture_sans_cause(
    tmp_path, capsys
):
    chemin = tmp_path / "problemes.md"
    chemin.write_text(registre_problemes([fiche_ouverte()]), encoding="utf-8")
    close = copie(fiche_close())
    del close["causes"]
    source = _source(tmp_path, registre_problemes([fiche_ouverte(), close]))
    code = main(
        ["registre", "ecrire", str(chemin), "--empreinte", lire(chemin)[1]]
        + ["--auteur", "default", "--depuis", str(source)]
    )
    assert code == 1
    assert "causes" in capsys.readouterr().out
