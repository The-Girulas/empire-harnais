"""Les parades du soldat de C8, au delà des tests de l'auteur (qui restent tels quels).

Chacune borne un cas que les critères laissent ouvert : une fiche au nom de secret, une valeur
à forme de secret hors de la description, des réglages et des routines, un texte que
l'argparse de Hermes lirait comme une option, une clé en double, un K28 déjà présent, un lien
posé sous le profil créé entre le plan et la copie.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.creation import execution
from empire_harnais.creation.plan import Plan

from .conftest import (
    creer,
    etat,
    fausse_cle,
    fiche_forge,
    gestes_hermes,
    journal,
    lancer,
    secret,
)


def _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path, code_attendu=1) -> dict:
    avant = etat(hermes)
    code, d = creer(capsys, fiche, cfg, "--executer")
    assert code == code_attendu, d
    assert d["donnees"]["refus"]
    assert journal(tmp_path) == [] and etat(hermes) == avant
    return d


def test_une_fiche_au_nom_de_secret_n_est_pas_ouverte(capsys, cfg, hermes, tmp_path):
    fiche = secret(tmp_path / "fiches" / ".env", "profil: forge\ndescription: x\n")
    d = _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)
    assert "nom de secret" in " ".join(d["donnees"]["refus"])


@pytest.mark.parametrize("cle", ["source", "fichiers"])
def test_une_valeur_secrete_hors_des_trois_champs_est_masquee(
    cle, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    valeur = fausse_cle()
    donnees = fiche_forge(source_forge)
    donnees[cle] = f"/tmp/{valeur}" if cle == "source" else [f"skills/{valeur}"]
    fiche = ecrire_fiche(donnees)
    for options in (("--json", "--executer"), ()):
        code, sortie = lancer(capsys, fiche, cfg, *options)
        assert code == 1 and valeur not in sortie
    assert journal(tmp_path) == []


@pytest.mark.parametrize(
    "routine",
    [
        {"nom": "r", "horaire": "every 1h", "prompt": "--script=evasion.py"},
        {"nom": "r", "horaire": "--deliver=telegram"},
        {"nom": "r", "horaire": "every 1h", "skills": ["--no-agent"]},
    ],
)
def test_un_texte_de_routine_lu_comme_une_option_est_refuse(
    routine, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = ecrire_fiche(fiche_forge(source_forge, routines=[routine]))
    _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)


def test_un_nombre_negatif_reste_une_valeur(capsys, cfg, ecrire_fiche, source_forge):
    fiche = ecrire_fiche(fiche_forge(source_forge, reglages={"agent.x": -1, "agent.y": "a\nb"}))  # fmt: skip
    code, d = creer(capsys, fiche, cfg)
    assert code == 0, d
    sets = [a[4:] for a in gestes_hermes(d) if a[2:4] == ["config", "set"]]
    assert sets == [["agent.x", "-1"], ["agent.y", "a\nb"]]


def test_une_liste_sur_plusieurs_lignes_est_refusee(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = ecrire_fiche(fiche_forge(source_forge, reglages={"agent.l": ["a\nb"]}))
    _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)


def test_une_cle_en_double_sort_de_la_forme(
    capsys, cfg, ecrire_fiche, hermes, tmp_path
):
    fiche = ecrire_fiche("profil: forge\ndescription: a\ndescription: b\n")
    _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path, code_attendu=2)


def test_un_k28_deja_present_refuse_avant_tout_geste(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    (hermes / "profiles" / "chasseur" / "profiles").mkdir()
    fiche = ecrire_fiche(fiche_forge(source_forge))
    d = _refus_sans_geste(capsys, cfg, fiche, hermes, tmp_path)
    assert "K28" in " ".join(d["donnees"]["refus"])


def test_un_lien_sous_le_profil_cree_arrete_la_copie(tmp_path: Path):
    """Un `skills` devenu lien entre le plan et la copie : rien n'est écrit au bout du lien."""
    racine = tmp_path / "hermes"
    foyer = racine / "profiles" / "forge"
    foyer.mkdir(parents=True)
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    os.symlink(ailleurs, foyer / "skills")
    source = tmp_path / "source" / "skills" / "a" / "SKILL.md"
    source.parent.mkdir(parents=True)
    source.write_text("x\n")
    cible = foyer / "skills" / "a" / "SKILL.md"
    geste = {"genre": "copie", "source": str(source), "cible": str(cible)}
    plan = Plan("forge", racine, foyer, (geste,))
    with pytest.raises(execution.Echec, match="lien"):
        execution.jouer(plan, {"commandes": {"hermes": ["inutile"]}})
    assert list(ailleurs.iterdir()) == []


def test_une_source_devenue_lien_n_est_pas_suivie(tmp_path: Path):
    racine = tmp_path / "hermes"
    foyer = racine / "profiles" / "forge"
    foyer.mkdir(parents=True)
    secret_hors = secret(tmp_path / "poste" / ".env", "x\n")
    source = tmp_path / "source" / "SOUL.md"
    source.parent.mkdir(parents=True)
    os.symlink(secret_hors, source)
    geste = {"genre": "copie", "source": str(source), "cible": str(foyer / "SOUL.md")}
    plan = Plan("forge", racine, foyer, (geste,))
    with pytest.raises(execution.Echec, match="ordinaire"):
        execution.jouer(plan, {"commandes": {"hermes": ["inutile"]}})
    assert not (foyer / "SOUL.md").exists()
