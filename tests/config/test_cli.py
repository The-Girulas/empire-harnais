"""`empire config verifier` et `empire config montrer`, par le vrai point d'entrée."""

from __future__ import annotations

import json
import subprocess
import sys

from empire_harnais.cli import main

from .conftest import DONNEES, EXEMPLE, RACINE


def test_verifier_accepte_l_exemple(capsys):
    assert main(["config", "verifier", str(EXEMPLE)]) == 0
    sortie = capsys.readouterr().out.strip().splitlines()
    assert sortie == [f"accepté : {EXEMPLE}"]


def test_verifier_refuse_trois_fautes_en_trois_lignes(capsys):
    assert main(["config", "verifier", str(DONNEES / "fautif.yaml")]) == 1
    lignes = capsys.readouterr().out.strip().splitlines()
    assert len(lignes) == 3
    assert sorted(ligne.split(" : ")[0] for ligne in lignes) == [
        "budget.plafond_secret",
        "controle.intensite_initiale_general",
        "patron.boucle_max_tours",
    ]


def test_verifier_json(capsys):
    assert main(["config", "verifier", str(DONNEES / "fautif.yaml"), "--json"]) == 1
    rapport = json.loads(capsys.readouterr().out)
    assert rapport["accepte"] is False and len(rapport["erreurs"]) == 3
    assert {"chemin", "valeur", "attendu", "origine"} <= set(rapport["erreurs"][0])


def test_verifier_fichier_absent_erreur_d_usage(capsys, tmp_path):
    assert main(["config", "verifier", str(tmp_path / "absent.yaml")]) == 2
    assert "introuvable" in capsys.readouterr().err


def test_montrer_une_cle_deux_valeurs_deux_resultats(capsys, ecrire):
    a = ecrire("a.yaml", "patron:\n  boucle_max_tours: 3\n")
    b = ecrire("b.yaml", "patron:\n  boucle_max_tours: 5\n")
    assert main(["config", "montrer", "patron.boucle_max_tours", "--fichier", str(a)]) == 0
    assert capsys.readouterr().out.strip() == "3"
    assert main(["config", "montrer", "patron.boucle_max_tours", "--fichier", str(b)]) == 0
    assert capsys.readouterr().out.strip() == "5"


def test_montrer_l_origine(capsys, ecrire):
    chemin = ecrire("a.yaml", "patron:\n  boucle_max_tours: 4\n")
    assert (
        main(["config", "montrer", "chemins", "--fichier", str(chemin), "--origine"])
        == 0
    )
    sortie = capsys.readouterr().out
    assert 'chemins.empire = "~/empire/Bibliotheque"  (socle)' in sortie
    assert "(dérivé de chemins.empire)" in sortie
    assert (
        main(
            [
                "config",
                "montrer",
                "patron.boucle_max_tours",
                "--fichier",
                str(chemin),
                "--origine",
            ]
        )
        == 0
    )
    assert (
        capsys.readouterr().out.strip()
        == "patron.boucle_max_tours = 4  (fichier utilisateur)"
    )


def test_montrer_une_section_en_yaml_et_json(capsys):
    assert main(["config", "montrer", "budget", "--fichier", str(EXEMPLE)]) == 0
    assert "avertissement: 0.9" in capsys.readouterr().out
    assert (
        main(["config", "montrer", "budget", "--fichier", str(EXEMPLE), "--json"]) == 0
    )
    assert json.loads(capsys.readouterr().out)["avertissement"] == 0.9


def test_montrer_cle_absente_refusee(capsys):
    assert (
        main(["config", "montrer", "patron.inexistante", "--fichier", str(EXEMPLE)])
        == 1
    )
    assert capsys.readouterr().out.startswith("patron.inexistante : ")


def test_montrer_refuse_un_fichier_fautif(capsys):
    assert main(["config", "montrer", "--fichier", str(DONNEES / "fautif.yaml")]) == 1
    assert len(capsys.readouterr().out.strip().splitlines()) == 3


def test_vrai_processus(tmp_path):
    """La commande tourne dans un processus à part, comme l'appellera le pilote."""
    resultat = subprocess.run(
        [
            sys.executable,
            "-m",
            "empire_harnais.cli",
            "config",
            "verifier",
            str(EXEMPLE),
        ],
        capture_output=True,
        text=True,
        cwd=RACINE,
        check=False,
    )
    assert resultat.returncode == 0, resultat.stdout + resultat.stderr
    assert resultat.stdout.startswith("accepté : ")


# ---------------------------------------------------------------- la ligne de commande entière (I2)


def test_chaque_module_de_la_liste_a_sa_commande():
    """Après la vague 2, plus aucun module « pas encore livré » : chaque nom de MODULES pose sa
    sous-commande, et le plugin seul (portes) n'est pas dans la liste."""
    from empire_harnais import cli

    sous = cli.construire()._subparsers._group_actions[0].choices
    attendus = {"config" if m == "config_cli" else m for m in cli.MODULES}
    assert attendus <= set(sous)
    assert "portes" not in cli.MODULES


def test_une_commande_de_module_absente_est_une_erreur(monkeypatch):
    """Un module de la liste dont `cli.py` manque fait échouer `empire`, au lieu d'être sauté."""
    import pytest

    from empire_harnais import cli

    monkeypatch.setattr(cli, "MODULES", (*cli.MODULES, "module_inexistant"))
    with pytest.raises(ModuleNotFoundError):
        cli.construire()


# ---------------------------------------------------------------- minItems au socle (S1)


def test_verifier_refuse_une_commande_hermes_vide(capsys, ecrire):
    """`minItems: 1` sur `commandes.hermes` : la liste vide est refusée dès le chargement,
    nommée sur une ligne, au format des autres refus (S1, le besoin laissé par B4)."""
    chemin = ecrire("u.yaml", "commandes:\n  hermes: []\n")
    assert main(["config", "verifier", str(chemin)]) == 1
    assert capsys.readouterr().out.strip().splitlines() == [
        "commandes.hermes : [] ; attendu : au moins un élément (fichier utilisateur)"
    ]


def test_verifier_accepte_une_commande_hermes_d_un_element(capsys, ecrire):
    chemin = ecrire("u.yaml", "commandes:\n  hermes: [/opt/hermes]\n")
    assert main(["config", "verifier", str(chemin)]) == 0
    assert capsys.readouterr().out.startswith("accepté : ")


def test_vrai_processus_refuse_une_commande_hermes_vide(ecrire):
    """Le même refus par un processus à part, comme l'appellera le pilote."""
    chemin = ecrire("u.yaml", "commandes:\n  hermes: []\n")
    resultat = subprocess.run(
        [sys.executable, "-m", "empire_harnais.cli", "config", "verifier", str(chemin)],
        capture_output=True,
        text=True,
        cwd=chemin.parent,
        check=False,
    )
    assert resultat.returncode == 1, resultat.stdout + resultat.stderr
    assert "commandes.hermes : [] ; attendu : au moins un élément" in resultat.stdout
