"""Intégration de J3, dernière vague : le diagnostic à chaque écriture n'ouvre jamais un fichier
sous `chemins.hermes` (controleur-c11.json, mineure 1).

La sonde s7 du Contrôleur de C11 : un `.md` que le Juriste écrit sous `chemins.hermes`
(`profiles/autre/memories/MEMORY.md`) est ouvert par le `pre_tool_call` du diagnostic, qui en
lit le contenu d'avant. La règle du pilote : aucun fichier sous `chemins.hermes` n'est ouvert,
ni avant l'écriture ni après, ni par le crochet ni par le parcours des liens. Un tel fichier
n'est pas jugé : l'écriture passe, rien n'est joint.

Chaque écriture passe par tous les rappels du plugin, comme Hermes les appelle
(`montage_c11.Hermes`). Les fichiers ouverts se voient par le crochet d'audit de Python
(`montage_c11.Espion`, événement `open`), sur les deux rappels du diagnostic.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from .montage_c11 import Essai, joint, rien

DATE = "15/12/2026"
AVANT = "# Mémoire\n\nÉchéance : 01/02/2027.\n"
APRES = f"# Mémoire\n\nÉchéance : {DATE}.\n"


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def _reel(p: Path | str) -> str:
    return os.path.realpath(p)


def _sous(chemin: str, dossier: Path) -> list[str]:
    d = _reel(dossier)
    return [chemin] if chemin == d or chemin.startswith(d + os.sep) else []


def _ouverts_sous(issue, dossier: Path) -> list[str]:
    return [p for chemin in issue.ouverts for p in _sous(chemin, dossier)]


def _memoire(hermes: Path) -> Path:
    return hermes / "profiles" / "autre" / "memories" / "MEMORY.md"


def test_un_fichier_sous_chemins_hermes_n_est_jamais_ouvert(essai):
    """La sonde s7 rejouée : le Juriste écrit un `.md` en place sous `chemins.hermes`."""
    hermes = Path(essai.donnees["chemins"]["hermes"])
    memoire = essai.ecrire(_memoire(hermes), AVANT)
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(memoire, APRES)
    assert _ouverts_sous(issue, hermes) == [], (
        f"le diagnostic ouvre un fichier sous chemins.hermes : {issue.ouverts}"
    )
    rien(issue)


def test_un_lien_vers_chemins_hermes_ne_l_ouvre_pas(essai):
    """Le chemin écrit passe par un lien hors de `chemins.hermes` : le volume réel compte."""
    hermes = Path(essai.donnees["chemins"]["hermes"])
    memoire = essai.ecrire(_memoire(hermes), AVANT)
    lien = essai.racine / "Raccourci"
    lien.symlink_to(hermes, target_is_directory=True)
    chemin = lien / "profiles" / "autre" / "memories" / "MEMORY.md"
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(memoire, APRES, path=str(chemin))
    assert _ouverts_sous(issue, hermes) == [], issue.ouverts
    rien(issue)


def test_chemins_hermes_ecrit_sous_la_maison(essai):
    """`chemins.hermes` écrit `~/...` : le `~` se développe avant la comparaison."""
    maison = Path(os.environ["HOME"])
    hermes = maison / ".hermes"
    cfg = essai.reglages_avec({"chemins": {"hermes": "~/.hermes"}})
    memoire = essai.ecrire(_memoire(hermes), AVANT)
    h = essai.brancher("juriste", cfg=cfg)
    issue = h.ecrire_fichier(memoire, APRES)
    assert _ouverts_sous(issue, hermes) == [], issue.ouverts
    rien(issue)


def test_hors_de_chemins_hermes_le_meme_fichier_est_juge(essai):
    """Le témoin : la même écriture dans le coffre du Juriste est jugée, son avis joint. La
    règle ne retire que `chemins.hermes`."""
    note = essai.ecrire(essai.juridique / "Affaire" / "MEMORY.md", AVANT)
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(note, APRES)
    texte = joint(issue)
    assert texte is not None and DATE in texte, issue.final
    assert _reel(note) in issue.ouverts
    assert json.loads(issue.final)["bytes_written"] == len(APRES.encode("utf-8"))
