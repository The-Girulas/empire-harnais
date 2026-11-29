"""C2, la correction du bloquant de C2-17 : un lien qui reste dans la zone passe.

Spécification : [source privée] du dépôt de la campagne, C2-17 (« un `..` ou un
lien qui reste dans la zone passe »), avec C2-23 et C2-25 pour ce qui reste refusé. Bloquant du
Contrôleur neuf : [source privée], clé bloquants. Un lien en dernier nom,
dans la zone, vers une note de la zone plus profonde que lui, est refusé avec une raison fausse
(« dépôt de projet », le vault lui-même), ou par une IndexError que le Crochet rattrape en refus.
Cause lue par le Contrôleur : pour l'entrée (le dernier nom gardé), les noms sous la zone se
prennent dans le chemin résolu, et les parents dans l'entrée non résolue
(irreversible/ecriture.py, `manque_sous_la_zone`).

La correction ne doit rien ouvrir d'autre : le même lien, vers le dehors, un dossier interdit, un
nom caché ou un dépôt imbriqué sous la zone, reste refusé. Le montage reprend celui de
test_c2_ecriture.py, réduit à ce qu'il faut ici : le vault d'essai est un dépôt git, comme celui
de l'instance ; chaque cible est plus profonde que le lien qui y mène.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path

import pytest

from empire_harnais import config

from .conftest import charge, ecrire_empire


def _ecriture():
    return importlib.import_module("empire_harnais.irreversible.ecriture")


def _fichier(chemin: Path, contenu: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


@pytest.fixture
def maison(racine) -> Path:
    """La maison d'essai (déjà `~` par le montage automatique) : le vault ~/Carnet, dépôt git, avec
    un dossier caché et un dépôt imbriqué ; le registre personnel et la racine de Hermes ; un
    dossier hors de tout. Chaque cible est sous deux dossiers au moins."""
    vie = racine / "Carnet"
    (vie / ".git").mkdir(parents=True)  # le vault est un dépôt git
    (vie / "Notes").mkdir()
    _fichier(vie / "Projets" / "2026" / "plan.md", "# Le plan\n")
    _fichier(vie / ".obsidian" / "plugins" / "outil" / "main.js", "// un plugin\n")
    (vie / "Projets" / "site" / ".git").mkdir(parents=True)  # un dépôt imbriqué
    _fichier(vie / "Projets" / "site" / "src" / "app.py", "print('site')\n")
    _fichier(racine / "Empire" / "Prive" / "fiches" / "fiche.md", "# Restreint\n")
    _fichier(racine / "hermes" / "profiles" / "chasseur" / "SOUL.md", "# Le Chasseur\n")
    _fichier(racine / "dehors" / "rapports" / "rapport.md", "# Un rapport\n")
    (racine / "libre").mkdir()
    return racine


def charger(maison: Path, plus: dict | None = None) -> dict:
    """Les réglages d'essai, chargés et validés : les chemins de l'instance sous `maison`."""
    chemins = {
        "chemins": {
            "empire": str(maison / "Carnet" / "Empire"),
            "flux": str(maison / "Carnet" / "Empire" / "Flux"),
            "personnel": str(maison / "Empire" / "Prive"),
            "banc_cache": str(maison / "Empire" / "Banc-secret"),
        }
    }
    return config.charger(ecrire_empire(maison, config.fusionner(chemins, plus or {})))


def juger(reglages: dict, outil: str, args: dict):
    return _ecriture().juger(outil, args, profil="default", reglages=reglages)


def ecrire(chemin: Path) -> dict:
    return {"path": str(chemin), "content": "# Un texte\n"}


def message(verdict) -> str | None:
    return verdict.get("message") if isinstance(verdict, dict) else None


def bloque(verdict) -> bool:
    texte = message(verdict)
    return (
        isinstance(verdict, dict)
        and verdict.get("action") == "block"
        and isinstance(texte, str)
        and bool(texte.strip())
    )


def lier(lien: Path, cible: Path) -> Path:
    os.symlink(cible, lien)
    return lien


# ---------------------------------------------------------------- un lien qui reste dans la zone


def test_c2_17_lien_vers_une_note_plus_profonde_passe(maison):
    """La preuve du Contrôleur : Notes/lien.md mène à Projets/2026/plan.md, plus profonde que
    lui, dans le vault (zone par défaut). La cible passe en direct ; le lien aussi, par
    write_file, par un remplacement et par un Update de V4A."""
    reglages = charger(maison)
    vie = maison / "Carnet"
    plan = vie / "Projets" / "2026" / "plan.md"
    lien = lier(vie / "Notes" / "lien.md", plan)
    assert juger(reglages, "write_file", ecrire(plan)) is None
    remplacement = {"path": str(lien), "old_string": "# Le plan",
                    "new_string": "# Le plan revu"}  # fmt: skip
    mise_a_jour = {
        "mode": "patch",
        "patch": "\n".join(["*** Begin Patch", f"*** Update File: {lien}", "@@",
                            "-# Le plan", "+# Le plan revu", "*** End Patch"]),
    }  # fmt: skip
    for outil, args in (
        ("write_file", ecrire(lien)),
        ("patch", remplacement),
        ("patch", mise_a_jour),
    ):
        verdict = juger(reglages, outil, args)
        assert verdict is None, f"{outil} : {message(verdict)}"


# ---------------------------------------------------------------- ce que la correction n'ouvre pas


def test_c2_17_le_meme_lien_hors_du_permis_reste_refuse(maison):
    """Le même lien, en dernier nom, vers une cible plus profonde que lui : hors de la zone, sous
    un nom caché, dans un dépôt imbriqué (zone par défaut), dans un dossier interdit (zone `~`,
    comme C2-23). Chacun reste refusé, et le refus nomme le lien. La raison ne donne jamais le
    vault, dossier de la zone, pour un dépôt de projet : il en est un, permis (C2-25)."""
    defaut = charger(maison)
    toute = charger(maison, {"irreversible": {"zone_ecriture": ["~"]}})
    vie = maison / "Carnet"
    notes = vie / "Notes"
    libre = maison / "libre"
    cas = [
        (defaut, notes / "vers-dehors.md", maison / "dehors" / "rapports" / "rapport.md"),
        (defaut, notes / "vers-obsidian.js", vie / ".obsidian" / "plugins" / "outil" / "main.js"),
        (defaut, notes / "vers-site.py", vie / "Projets" / "site" / "src" / "app.py"),
        (toute, libre / "vers-perso.md", maison / "Empire" / "Prive" / "fiches" / "fiche.md"),
        (toute, libre / "vers-hermes.md", maison / "hermes" / "profiles" / "chasseur" / "SOUL.md"),
    ]  # fmt: skip
    fausses = {f"dépôt de projet ({forme})" for forme in (vie, os.path.realpath(vie))}
    for reglages, lien, cible in cas:
        lier(lien, cible)
        verdict = juger(reglages, "write_file", ecrire(lien))
        assert bloque(verdict), f"{lien.name} : {message(verdict)}"
        texte = verdict["message"]
        assert lien.name in texte, texte
        assert not any(f in texte for f in fausses), texte


# ---------------------------------------------------------------- aucune erreur rattrapée en refus


def test_c2_17_lien_plus_profond_encore_sans_erreur_rattrapee(maison, monkeypatch):
    """La variante du Contrôleur : ~/empire/Brouillons/r.md mène à une note placée sous plus de
    dossiers que le lien n'a de parents. Le jugement ne lève pas ; par le Crochet du plugin,
    comme Hermes l'appelle, aucune erreur n'est rattrapée en refus : le lien passe."""
    reglages = charger(maison)
    brouillons = maison / "Empire" / "Brouillons"
    brouillons.mkdir(parents=True)
    lien = brouillons / "r.md"
    profond = brouillons.joinpath(*(f"d{i}" for i in range(len(lien.parents) + 2)))
    cible = _fichier(profond / "note.md", "# Une note profonde\n")
    lier(lien, cible)
    # le profil de l'appel, tel que Hermes le pose : l'orchestrateur
    monkeypatch.setenv("HERMES_PROFILE", "default")
    crochet = _ecriture().Crochet(str(maison / "empire.yaml"))
    for chemin in (cible, lien):
        directive = crochet.pre_tool_call(**charge("write_file", ecrire(chemin)))
        assert directive is None, f"{chemin.name} : {message(directive)}"
    assert juger(reglages, "write_file", ecrire(lien)) is None
