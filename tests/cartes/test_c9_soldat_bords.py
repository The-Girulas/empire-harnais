"""C9 · Les bords que le soldat a choisis, hors des tests de l'auteur (C9-1 à C9-4).

Spécification : `[source privée]` de la campagne. Ces tests ne récrivent aucun test
de l'auteur ; ils fixent ce que la spécification laisse au soldat : un bloc non fermé, un `NOM`
vide, une sortie qui n'est pas de l'UTF-8, deux générateurs fautifs nommés ensemble, le même
squelette écrit deux fois, une fiche reliée en JSON, une sortie de `relier` qui viserait la fiche.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cartes.aides import ecrire_config, lancer

from .test_c9_pieces import (
    G1,
    G2,
    MODELE_1,
    MODELE_2,
    PASSES_G1,
    PASSES_G2,
    deux_generateurs,
    ecrire_generateur,
    ecrire_yaml,
    lire_yaml,
    relier,
    remplir,
    squelette,
)


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


@pytest.fixture
def cfg(tmp_path: Path) -> Path:
    return ecrire_config(tmp_path)


def test_c9_1_un_bloc_yaml_non_ferme_est_refuse(tmp_path, cfg, capsys):
    """C9-1 et C9-3 : une ligne `` ```yaml `` sans ligne `` ``` `` après elle n'ouvre aucun
    bloc ; code 1, le générateur nommé, rien d'écrit."""
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    texte = "Les options.\n\n```yaml\npasses:\n  - origine: objectif_par_objectif\n"
    s2, r2 = ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 1 and G2 in vu.texte, vu.texte
    assert not chemin.exists()


def test_c9_3_une_sortie_hors_utf8_est_refusee_et_nommee(tmp_path, cfg, capsys):
    """C9-1 et C9-3 : une sortie brute qui n'est pas de l'UTF-8 n'a pas la forme ; code 1, le
    générateur nommé, rien d'écrit."""
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2)
    s2.write_bytes(b"\xff\xfe" + s2.read_bytes())
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 1 and G2 in vu.texte, vu.texte
    assert not chemin.exists()


def test_c9_3_deux_generateurs_fautifs_sont_nommes_ensemble(tmp_path, cfg, capsys):
    """C9-3 : chaque générateur fautif est nommé dans le même refus, pas seulement le premier."""
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1, failed=True)
    s2, r2 = ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2, completed=False)
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 1, vu.texte
    assert G1 in vu.texte and G2 in vu.texte, vu.texte
    assert not chemin.exists()


@pytest.mark.parametrize("nom", ["", "   "])
def test_c9_3_un_nom_de_generateur_vide_rend_2(nom, tmp_path, cfg, capsys):
    """C9-3 : un `NOM` vide ne nomme aucun générateur ; erreur d'usage, rien d'écrit."""
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2)
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (nom, s2, r2)])
    assert vu.code == 2, vu.texte
    assert not chemin.exists()


def test_c9_2_le_meme_squelette_ecrit_deux_fois_rend_0(tmp_path, cfg, capsys):
    """C9-2 : un fichier déjà identique n'est pas récrit ; la seconde commande rend 0 et le
    même SHA-256."""
    dossier = tmp_path / "r03"
    gens = deux_generateurs(dossier)
    chemin = dossier / "squelette.yaml"
    premier = squelette(capsys, cfg, chemin, gens)
    second = squelette(capsys, cfg, chemin, gens)
    assert (premier.code, second.code) == (0, 0), second.texte
    assert premier.json()["sha256"] == second.json()["sha256"] == sha256(chemin)


def test_c9_4_une_fiche_reliee_en_json(tmp_path, cfg, capsys):
    """C9-4 : une `--sortie` en `.json` reçoit un JSON, que `p3` lit ; une date de la fiche
    YAML y devient son texte ISO."""
    dossier = tmp_path / "r03"
    chemin_sq = dossier / "squelette.yaml"
    assert squelette(capsys, cfg, chemin_sq, deux_generateurs(dossier)).code == 0
    sq = lire_yaml(chemin_sq)
    fiche = ecrire_yaml(dossier / "fiche-proposante.yaml", remplir(sq))
    sortie = dossier / "fiche.json"
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 0, vu.texte
    lue = json.loads(sortie.read_text(encoding="utf-8"))
    assert lue["generateurs"] == sq["generateurs"]
    assert lue["echeance"] == str(lire_yaml(fiche)["echeance"])
    assert vu.json()["sha256"] == sha256(sortie)
    vu3 = lancer(
        capsys, "p3", "--fiche", sortie, "--config", cfg,
        "--maintenant", "2026-11-12T10:00:00Z",
    )  # fmt: skip
    assert vu3.code == 0, vu3.texte


@pytest.mark.parametrize("cible", ["fiche", "squelette"])
def test_c9_4_relier_ne_vise_jamais_ses_entrees(cible, tmp_path, cfg, capsys):
    """C9-4 : une `--sortie` qui serait `--fiche` ou `--squelette` est une erreur d'usage ; ni
    l'une ni l'autre ne change."""
    dossier = tmp_path / "r03"
    chemin_sq = dossier / "squelette.yaml"
    assert squelette(capsys, cfg, chemin_sq, deux_generateurs(dossier)).code == 0
    fiche = ecrire_yaml(
        dossier / "fiche-proposante.yaml", remplir(lire_yaml(chemin_sq))
    )
    avant = (sha256(fiche), sha256(chemin_sq))
    sortie = fiche if cible == "fiche" else chemin_sq
    vu = relier(capsys, cfg, fiche, chemin_sq, sortie)
    assert vu.code == 2, vu.texte
    assert (sha256(fiche), sha256(chemin_sq)) == avant
