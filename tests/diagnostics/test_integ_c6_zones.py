"""Intégration de J3, vague 2 : le parcours de la racine des liens n'entre pas dans les zones
interdites des réglages, même pour lister des noms (controleur-c6.json, mineure 3).

Les zones : `chemins.personnel` et `chemins.banc_cache`. La commande les prend dans ses
réglages (`--config`) ; les fonctions, à défaut, dans le socle (`~/empire/Prive`,
`~/empire/Banc-secret`, sous la maison d'essai du montage). Une zone se reconnaît comme le
volume la voit : par l'identité du dossier, quelle que soit la casse écrite dans les réglages.

Le parcours se voit par le crochet d'audit de Python (`sys.addaudithook`, événements
`os.scandir` et `os.listdir`, que `os.walk` lève à chaque dossier).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
import yaml

from .montage import diag, ecrire, module

_VUS: list[list[str]] = []


def _audit(evenement: str, args: tuple) -> None:
    if _VUS and evenement in ("os.scandir", "os.listdir") and args:
        chemin = args[0]
        if isinstance(chemin, (str, bytes, os.PathLike)):
            _VUS[-1].append(os.path.realpath(os.fsdecode(os.fspath(chemin))))


sys.addaudithook(_audit)


class Parcours:
    """Les dossiers listés pendant le bloc `with`, chemins réels."""

    def __enter__(self) -> list[str]:
        _VUS.append([])
        return _VUS[-1]

    def __exit__(self, *exc) -> None:
        _VUS.pop()


def _entres(vus: list[str], zones: list[Path]) -> list[str]:
    reelles = [os.path.realpath(z) for z in zones]
    return [v for v in vus for z in reelles if v == z or v.startswith(z + os.sep)]


def _arbre(racine: Path, personnel: Path, cache: Path) -> Path:
    ecrire(personnel / "note-perso.md", "intime\n")
    ecrire(personnel / "sous" / "profond.md", "intime\n")
    ecrire(cache / "cache.md", "caché\n")
    ecrire(racine / "Carnet" / "autre.md", "visible\n")
    return ecrire(
        racine / "Carnet" / "note.md",
        "# Note\n\n[[note-perso]] [[profond]] [[cache]] [[autre]]\n",
    )


def _morts(resultat: dict) -> set[str]:
    return {a["objet"] for a in resultat["avis"] if a["code"] == "lien_mort"}


@pytest.mark.parametrize("domaine", ["juriste", "eclaireur"])
def test_les_fonctions_evitent_les_zones_du_socle(domaine):
    maison = Path(os.environ["HOME"])
    personnel = maison / "Empire" / "Prive"
    cache = maison / "Empire" / "Banc-secret"
    note = _arbre(maison, personnel, cache)

    with Parcours() as vus:
        resultat = diag().apres_ecriture(domaine, note, None, racine=maison)

    assert _entres(vus, [personnel, cache]) == []
    assert os.path.realpath(maison) in vus
    assert _morts(resultat) == {"note-perso", "profond", "cache"}


def _config(tmp_path: Path, personnel: str, cache: str) -> Path:
    chemin = tmp_path / "empire.yaml"
    donnees = {"chemins": {"personnel": personnel, "banc_cache": cache}}
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return chemin


def _lancer(capsys, *argv: str) -> tuple[int, dict]:
    import argparse

    cli = module("empire_harnais.diagnostics.cli")
    parser = argparse.ArgumentParser(prog="empire")
    cli.register(parser.add_subparsers(dest="commande", required=True))
    args = parser.parse_args(["diagnostics", "verifier", *argv, "--json"])
    code = args.func(args)
    return code, json.loads(capsys.readouterr().out)


def test_la_commande_evite_les_zones_de_ses_reglages(tmp_path, capsys):
    racine = tmp_path / "arbre"
    personnel = racine / "Coffre"
    cache = racine / "Reserve"
    note = _arbre(racine, personnel, cache)
    cfg = _config(tmp_path, str(personnel), str(cache))

    with Parcours() as vus:
        code, sortie = _lancer(
            capsys, str(note), "--domaine", "juriste", "--racine", str(racine),
            "--config", str(cfg),
        )  # fmt: skip

    assert _entres(vus, [personnel, cache]) == []
    assert code == 1
    assert _morts(sortie) == {"note-perso", "profond", "cache"}


def test_une_zone_ecrite_dans_une_autre_casse_est_evitee(tmp_path, capsys):
    racine = tmp_path / "arbre"
    personnel = racine / "Coffre"
    cache = racine / "Reserve"
    note = _arbre(racine, personnel, cache)
    if not (racine / "coffre").exists():
        pytest.skip("volume sensible à la casse : deux casses, deux dossiers")
    cfg = _config(tmp_path, str(racine / "coffre"), str(racine / "RESERVE"))

    with Parcours() as vus:
        code, sortie = _lancer(
            capsys, str(note), "--domaine", "eclaireur", "--racine", str(racine),
            "--sans-reseau", "--config", str(cfg),
        )  # fmt: skip

    assert _entres(vus, [personnel, cache]) == []
    assert _morts(sortie) == {"note-perso", "profond", "cache"}


def test_une_racine_dans_une_zone_ne_liste_rien(tmp_path):
    maison = Path(os.environ["HOME"])
    personnel = maison / "Empire" / "Prive"
    note = ecrire(personnel / "dossier" / "note.md", "[[voisine]]\n")
    ecrire(personnel / "dossier" / "voisine.md", "intime\n")

    with Parcours() as vus:
        resultat = diag().apres_ecriture("juriste", note, None)

    assert _entres(vus, [personnel]) == []
    assert _morts(resultat) == {"voisine"}


def test_sans_zone_le_parcours_reste_entier(tmp_path):
    """`interdits=()` : l'appelant ne veut aucune zone, le parcours entre partout."""
    maison = Path(os.environ["HOME"])
    personnel = maison / "Empire" / "Prive"
    cache = maison / "Empire" / "Banc-secret"
    note = _arbre(maison, personnel, cache)
    resultat = diag().apres_ecriture("juriste", note, None, racine=maison, interdits=())
    assert _morts(resultat) == set()
