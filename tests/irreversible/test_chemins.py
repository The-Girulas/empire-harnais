"""Aucun test de l'irréversible n'écrit aux chemins réels de l'Empire (B5b).

Pendant la vague 2, des tests ont écrit 14 lignes au vrai flux (~/empire/Bibliotheque/Flux) : réglages
illisibles ou absents, donc chemins par défaut, sous la vraie maison. Le montage automatique de
conftest.py pose, pour chaque test du dossier, une maison temporaire, un dossier d'état
temporaire, un dossier courant temporaire (sans l'empire.yaml d'exemple du dépôt) et
EMPIRE_CONFIG retiré : un test qui oublie `racine` ne vise plus jamais un chemin réel.
La garde de toute la suite (tests/conftest.py) est posée par S1.
"""

from __future__ import annotations

import os
import pwd
from pathlib import Path

from empire_harnais import config
from empire_harnais.flux import reglages as rg
from empire_harnais.irreversible import autorisations, crochets, plafonds

from .conftest import charge

MAISON_REELLE = Path(pwd.getpwuid(os.getuid()).pw_dir)


def _sous(chemin: Path, dossier: Path) -> bool:
    return Path(os.path.realpath(chemin)).is_relative_to(os.path.realpath(dossier))


def test_sans_montage_les_chemins_par_defaut_sont_temporaires(tmp_path):
    """Un test sans `racine` : le crochet, réglé sur la résolution du harnais (None), lit des
    réglages dont chaque chemin d'écriture est sous le dossier temporaire du test."""
    crochets.configurer(None)
    reglages, _table, _panne = crochets._reglages()
    for chemin in (
        rg.dossier_flux(reglages),
        plafonds.chemin_verrou(reglages),
        autorisations.dossier(reglages),
        config.chemin_par_defaut(),
    ):
        assert _sous(chemin, tmp_path), chemin
        assert not _sous(chemin, MAISON_REELLE / "Carnet"), chemin
        assert not _sous(chemin, MAISON_REELLE / ".config" / "empire"), chemin


def test_un_refus_sans_montage_va_au_flux_temporaire(tmp_path, monkeypatch):
    """Le crochet sans réglage nommé bloque message_agent et écrit sa ligne sous la maison
    temporaire, jamais sous la vraie (l'écrivain du flux ne crée pas le dossier de l'Empire :
    il existe ici comme il existe sous la vraie maison).

    La maison et le flux sont vérifiés temporaires AVANT l'appel : sans le montage automatique,
    le test échoue là, sans rien écrire. Sa première forme rouge (B5b, 28/10 à 21:07:20), lancée
    avant le montage, a écrit une ligne au vrai flux ([source privée])."""
    assert _sous(Path.home(), tmp_path), "maison réelle : arrêt avant tout appel"
    (tmp_path / "Empire" / "Bibliotheque").mkdir(parents=True)
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "hermes"))
    crochets.configurer(None)
    reglages, _table, _panne = crochets._reglages()
    assert _sous(rg.dossier_flux(reglages), tmp_path), (
        "flux réel : arrêt avant tout appel"
    )
    rendu = crochets.pre_tool_call(**charge("message_agent"))
    assert isinstance(rendu, dict) and rendu.get("action") == "block"
    fichiers = list((tmp_path / "Empire" / "Bibliotheque" / "Flux").glob("*.jsonl"))
    assert len(fichiers) == 1
