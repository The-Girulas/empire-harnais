"""Tests d'acceptation de C3, critères C3-13 à C3-16 : chaque ajout tracé et auditable (R44).

Écrits avant le code par l'auteur neuf des tests ; le soldat ne les récrit pas
(`[source privée]`). Le registre des ajouts suit les registres
du vault (`docs/INTERFACES.md`, § 5 ; `src/empire_harnais/registres/entrees.py`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .arbre import (
    ID_ENTREE,
    arbre_simple,
    avec,
    champs_manquants,
    empire_yaml,
    entree,
    lancer,
    lancer_json,
    modeles,
    recenser,
    registre,
    sans,
    skill,
)


def _config(tmp_path: Path, regle: tuple[str, ...] = ("utiliser", "chercher", "creer"),
            nom: str = "empire.yaml") -> Path:  # fmt: skip
    hermes = tmp_path / "hermes"
    hermes.mkdir(exist_ok=True)
    return empire_yaml(tmp_path, hermes, regle=regle, nom=nom)


def _controle(capsys, config: Path, fichier: Path) -> tuple[int, dict]:
    return lancer_json(
        capsys, "controle-ajouts", "--config", str(config), "--registre", str(fichier)
    )


# ---------------------------------------------------------------- C3-13


def test_c3_13_une_entree_complete_passe(tmp_path, capsys):
    fichier = registre(tmp_path / "armurerie.md", [entree()])
    code, rapport = _controle(capsys, _config(tmp_path), fichier)
    assert rapport == {"entrees": 1, "manques": []}
    assert code == 0


@pytest.mark.parametrize(
    "champ",
    ["date", "arme", "justification.entree", "regle.utiliser", "regle.creer",
     "examen.licence", "essai.preuve", "statut"],
)  # fmt: skip
def test_c3_13_un_champ_manquant_est_nomme(tmp_path, capsys, champ):
    fichier = registre(tmp_path / "armurerie.md", [sans(entree(), champ)])
    code, rapport = _controle(capsys, _config(tmp_path), fichier)
    assert (ID_ENTREE, champ) in champs_manquants(rapport)
    assert code == 1


@pytest.mark.parametrize(
    "champ, valeur",
    [
        ("statut", "adopte"),
        ("essai.mode", "essai-libre"),
        ("arme", "bidule:juriste:x"),
        ("arme", "skill:juriste"),
        ("issue", "voler"),
    ],
)
def test_c3_13_une_valeur_hors_liste_est_refusee(tmp_path, capsys, champ, valeur):
    fichier = registre(tmp_path / "armurerie.md", [avec(entree(), champ, valeur)])
    code, rapport = _controle(capsys, _config(tmp_path), fichier)
    assert (ID_ENTREE, champ) in champs_manquants(rapport)
    assert code == 1


# ---------------------------------------------------------------- C3-14


def test_c3_14_la_sortie_texte_nomme_l_entree_et_le_champ(tmp_path, capsys):
    fichier = registre(tmp_path / "armurerie.md", [sans(entree(), "examen.licence")])
    capsys.readouterr()
    code = lancer("controle-ajouts", "--config", str(_config(tmp_path)),
                  "--registre", str(fichier))  # fmt: skip
    sortie = capsys.readouterr().out
    assert code == 1
    ligne = next(x for x in sortie.splitlines() if "examen.licence" in x)
    assert ID_ENTREE in ligne


def test_c3_14_un_fichier_sans_en_tete_est_refuse(tmp_path):
    fichier = registre(tmp_path / "armurerie.md", [entree()], entete=False)
    code = lancer("controle-ajouts", "--config", str(_config(tmp_path)),
                  "--registre", str(fichier))  # fmt: skip
    assert code == 2


# ---------------------------------------------------------------- C3-15 (R39, `regle`)


def test_c3_15_la_regle_a_deux_valeurs(tmp_path, capsys):
    sans_chercher = entree(
        regle={"utiliser": "Rien chez nous.", "creer": "Écrite ici."}
    )
    fichier = registre(tmp_path / "armurerie.md", [sans_chercher])
    trois = _config(tmp_path, ("utiliser", "chercher", "creer"), nom="trois.yaml")
    deux = _config(tmp_path, ("utiliser", "creer"), nom="deux.yaml")

    code, rapport = _controle(capsys, trois, fichier)
    assert (ID_ENTREE, "regle.chercher") in champs_manquants(rapport)
    assert code == 1

    code, rapport = _controle(capsys, deux, fichier)
    assert rapport["manques"] == []
    assert code == 0


def test_c3_15_une_issue_hors_de_la_regle_est_refusee(tmp_path, capsys):
    trouvee = entree(issue="chercher",
                     regle={"utiliser": "Rien chez nous.", "chercher": "Trouvée au hub."})  # fmt: skip
    fichier = registre(tmp_path / "armurerie.md", [trouvee])
    code, rapport = _controle(capsys, _config(tmp_path, ("utiliser", "creer")), fichier)
    assert (ID_ENTREE, "issue") in champs_manquants(rapport)
    assert code == 1


# ---------------------------------------------------------------- C3-16


def _avant_apres(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Deux catalogues du même arbre : une skill ajoutée au juriste entre les deux."""
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    declaration = str(modeles(tmp_path))
    assert recenser(config, tmp_path / "avant", "--modeles", declaration) == 0
    skill(hermes / "profiles" / "juriste", "juriste", "nouvelle", "nouvelle")
    assert recenser(config, tmp_path / "apres", "--modeles", declaration) == 0
    return (
        config,
        tmp_path / "avant" / "catalogue.json",
        tmp_path / "apres" / "catalogue.json",
    )


def _audit(
    capsys, config: Path, avant: Path, apres: Path, fichier: Path
) -> tuple[int, dict]:
    return lancer_json(
        capsys, "audit", "--config", str(config), "--avant", str(avant),
        "--apres", str(apres), "--registre", str(fichier),
    )  # fmt: skip


def test_c3_16_un_ajout_sans_entree_n_est_pas_trace(tmp_path, capsys):
    config, avant, apres = _avant_apres(tmp_path)
    fichier = registre(tmp_path / "armurerie.md", [])
    code, rapport = _audit(capsys, config, avant, apres, fichier)
    assert rapport["ajouts"] == ["skill:juriste:nouvelle"]
    assert rapport["non_traces"] == ["skill:juriste:nouvelle"]
    assert code == 1

    code = lancer("audit", "--config", str(config), "--avant", str(avant),
                  "--apres", str(apres), "--registre", str(fichier))  # fmt: skip
    texte = capsys.readouterr().out
    assert code == 1
    assert "ajout non tracé : skill:juriste:nouvelle" in texte


def test_c3_16_un_ajout_trace_passe(tmp_path, capsys):
    config, avant, apres = _avant_apres(tmp_path)
    fichier = registre(tmp_path / "armurerie.md", [entree()])
    code, rapport = _audit(capsys, config, avant, apres, fichier)
    assert rapport["ajouts"] == ["skill:juriste:nouvelle"]
    assert rapport["non_traces"] == []
    assert rapport["retraits"] == []
    assert code == 0


def test_c3_16_une_entree_incomplete_ne_trace_pas(tmp_path, capsys):
    config, avant, apres = _avant_apres(tmp_path)
    fichier = registre(tmp_path / "armurerie.md", [sans(entree(), "examen.licence")])
    code, rapport = _audit(capsys, config, avant, apres, fichier)
    assert rapport["non_traces"] == ["skill:juriste:nouvelle"]
    assert (ID_ENTREE, "examen.licence") in champs_manquants(rapport)
    assert code == 1


def test_c3_16_un_retrait_est_liste_sans_refus(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    declaration = str(modeles(tmp_path))
    assert recenser(config, tmp_path / "avant", "--modeles", declaration) == 0
    (hermes / "profiles" / "juriste" / "scripts" / "cerveau-determinisme.sh").unlink()
    assert recenser(config, tmp_path / "apres", "--modeles", declaration) == 0
    fichier = registre(tmp_path / "armurerie.md", [])
    code, rapport = _audit(
        capsys, config, tmp_path / "avant" / "catalogue.json",
        tmp_path / "apres" / "catalogue.json", fichier,
    )  # fmt: skip
    assert rapport["retraits"] == ["script:juriste:cerveau-determinisme.sh"]
    assert rapport["ajouts"] == []
    assert code == 0
