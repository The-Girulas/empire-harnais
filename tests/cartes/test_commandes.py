"""M3-1 · Le module `empire_harnais.cartes` et ses commandes.

`empire cartes <action>`, posé par `register(subparsers)` dans `src/empire_harnais/cartes/cli.py`,
avec les cinq actions de M3-1 et la sixième de l'arbitrage AB4. Chacune prend `--config` (sinon
l'ordre de `config.charger`), écrit du JSON sur sa sortie, et rend 0 accepté, 1 refusé, 2 erreur
d'usage. Toute sortie et toute erreur passent le masque de `secrets.motifs`. Rien n'est lancé :
aucun sous-processus, aucun accès réseau, aucun import de `hermes_cli`. Une base kanban donnée
doit être une copie : un chemin sous `chemins.hermes` (volume réel, `chemins.sous`) est refusé,
code 2 ; la copie s'ouvre en `mode=ro`, et son SHA-256 est le même avant et après.
Source : `[source privée]`, M3-1 ; `arbitrages.md`, AB4.
"""

from __future__ import annotations

import ast
import importlib
import json
import socket
import sqlite3
import subprocess
from pathlib import Path

import pytest

from .aides import (
    ACTIONS,
    CONTROLEUR,
    MODULE,
    T0,
    ajouter_carte,
    base_de_revue,
    commentaire,
    creer_base,
    ecrire_config,
    ecrire_show,
    execution,
    faux_secret,
    hermes_de,
    instantane,
    iso_z,
    lancer,
    reglages_exemple,
    sha256,
    verdict,
)
from .conftest import LancementInterdit

ACTIONS_A_BASE = ("verdicts-banc", "historique-revues")


def _doctrine(racine: Path) -> Path:
    dossier = racine / "doctrine" / "v2"
    dossier.mkdir(parents=True)
    (dossier / "SOUL.md").write_text("la doctrine d'essai\n", encoding="utf-8")
    return dossier


def _base_nominale(base: Path, action: str, doctrine: Path) -> None:
    """Une carte close que l'action lit : un cas du banc, ou une carte de revue du Contrôleur."""
    from empire_harnais.banc.cas import empreinte_dossier

    if action == "historique-revues":
        base_de_revue(base, reglages_exemple(doctrine.parent))
        return
    creer_base(base)
    ajouter_carte(
        base,
        "t_banc",
        cle=f"casunique:{empreinte_dossier(doctrine)}",
        executions=[execution(metadata=verdict("passe"))],
    )


def _argv(action: str, base: Path, sortie: Path, doctrine: Path) -> list:
    if action == "verdicts-banc":
        return ["--db", base, "--version", doctrine, "--sortie", sortie]
    return ["--db", base, "--sortie", sortie]


# ---------------------------------------------------------------- les actions et les codes


def test_m3_1_les_six_actions_sont_posees_par_register(capsys):
    """M3-1 et AB4 : `register` pose `cartes` et ses six actions ; `--help` de chacune rend 0."""
    for action in ACTIONS:
        assert lancer(capsys, action, "--help").code == 0, action


def test_m3_1_chaque_action_prend_config(capsys):
    """M3-1 : chaque action prend `--config`."""
    for action in ACTIONS:
        sortie = lancer(capsys, action, "--help")
        assert "--config" in sortie.out, action


def test_m3_1_sans_ses_options_chaque_action_rend_2(capsys):
    """M3-1 : 2, erreur d'usage, pour une action lancée sans ses options."""
    for action in ACTIONS:
        assert lancer(capsys, action).code == 2, action


def test_m3_1_sans_config_les_reglages_suivent_l_ordre_de_charger(
    tmp_path, monkeypatch, capsys
):
    """M3-1 : sans `--config`, l'ordre de `config.charger` ($EMPIRE_CONFIG d'abord). L'ordre de
    départage posé dans ce fichier, et non celui de l'exemple, fait gagner B."""
    cfg = ecrire_config(
        tmp_path,
        {"controle.selection_aveugle": ["finition", "livraison", "conformite"]},
    )
    monkeypatch.setenv("EMPIRE_CONFIG", str(cfg))
    correspondance = tmp_path / "correspondance.json"
    correspondance.write_text(
        '{"A": "/essai/version-a.yaml", "B": "/essai/version-b.yaml", "graine": 7}\n',
        encoding="utf-8",
    )
    show = ecrire_show(
        tmp_path / "show.json",
        executions=[
            execution(
                metadata={
                    "jugements": {
                        "livraison": "A",
                        "finition": "B",
                        "conformite": "égal",
                    }
                }
            )
        ],
    )
    sortie = lancer(
        capsys, "aveugle-departage", "--show", show, "--correspondance", correspondance
    )
    assert sortie.code == 0, sortie.texte
    assert sortie.json()["gagnant"] == "B"


# ---------------------------------------------------------------- la copie de la base


@pytest.mark.parametrize("action", ACTIONS_A_BASE)
def test_m3_1_une_base_sous_chemins_hermes_est_refusee_code_2(action, tmp_path, capsys):
    """M3-1 et AB4 : une base sous `chemins.hermes` n'est pas une copie : code 2, rien d'écrit,
    la base intacte."""
    cfg = ecrire_config(tmp_path)
    doctrine = _doctrine(tmp_path)
    base = hermes_de(tmp_path) / "kanban" / "boards" / "chantier" / "kanban.db"
    _base_nominale(base, action, doctrine)
    avant = sha256(base)
    sortie = tmp_path / "sorties" / "sortie.json"
    sortie.parent.mkdir()
    resultat = lancer(
        capsys, action, *_argv(action, base, sortie, doctrine), "--config", cfg
    )
    assert resultat.code == 2, resultat.texte
    assert not sortie.exists()
    assert sha256(base) == avant


@pytest.mark.parametrize("action", ACTIONS_A_BASE)
def test_m3_1_une_base_sous_chemins_hermes_par_un_lien_est_refusee(
    action, tmp_path, capsys
):
    """M3-1 : `chemins.hermes` se juge sur le volume réel (`chemins.sous`) : un chemin qui y
    entre par un lien symbolique est refusé, code 2."""
    cfg = ecrire_config(tmp_path)
    doctrine = _doctrine(tmp_path)
    vraie = hermes_de(tmp_path) / "kanban" / "boards" / "chantier" / "kanban.db"
    _base_nominale(vraie, action, doctrine)
    lien = tmp_path / "lien-vers-la-maison"
    lien.symlink_to(hermes_de(tmp_path), target_is_directory=True)
    base = lien / "kanban" / "boards" / "chantier" / "kanban.db"
    sortie = tmp_path / "sorties" / "sortie.json"
    sortie.parent.mkdir()
    resultat = lancer(
        capsys, action, *_argv(action, base, sortie, doctrine), "--config", cfg
    )
    assert resultat.code == 2, resultat.texte
    assert not sortie.exists()


@pytest.mark.parametrize("action", ACTIONS_A_BASE)
def test_m3_1_la_copie_garde_son_empreinte(action, tmp_path, capsys):
    """M3-1 et AB4 : sur une copie hors de `chemins.hermes`, l'action rend 0 ; le SHA-256 de la
    copie est le même avant et après, et rien n'est écrit à côté d'elle."""
    cfg = ecrire_config(tmp_path)
    doctrine = _doctrine(tmp_path)
    base = tmp_path / "copies" / "chantier.db"
    _base_nominale(base, action, doctrine)
    avant, etat = sha256(base), instantane(base.parent)
    sortie = tmp_path / "sorties" / "sortie.json"
    sortie.parent.mkdir()
    resultat = lancer(
        capsys, action, *_argv(action, base, sortie, doctrine), "--config", cfg
    )
    assert resultat.code == 0, resultat.texte
    assert sha256(base) == avant
    assert instantane(base.parent) == etat
    resultat.json()


@pytest.mark.parametrize("action", ACTIONS_A_BASE)
def test_m3_1_la_copie_s_ouvre_en_mode_ro(action, tmp_path, capsys, monkeypatch):
    """M3-1 : la copie s'ouvre en `mode=ro`. Chaque ouverture de la base par `sqlite3.connect`
    est une URI `file:` qui porte `mode=ro`."""
    cfg = ecrire_config(tmp_path)
    doctrine = _doctrine(tmp_path)
    base = tmp_path / "copies" / "chantier.db"
    _base_nominale(base, action, doctrine)
    ouvertures: list[str] = []
    vrai = sqlite3.connect

    def espion(cible, *args, **kwargs):
        ouvertures.append(str(cible))
        return vrai(cible, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", espion)
    sortie = tmp_path / "sorties" / "sortie.json"
    sortie.parent.mkdir()
    resultat = lancer(
        capsys, action, *_argv(action, base, sortie, doctrine), "--config", cfg
    )
    assert resultat.code == 0, resultat.texte
    de_la_base = [o for o in ouvertures if base.name in o]
    assert de_la_base, "aucune ouverture de la copie par sqlite3.connect"
    for ouverture in de_la_base:
        assert ouverture.startswith("file:") and "mode=ro" in ouverture, ouverture


# ---------------------------------------------------------------- le masque


def test_m3_1_une_erreur_passe_le_masque(tmp_path, capsys):
    """M3-1 : toute erreur passe le masque de `secrets.motifs`. Chaque action reçoit un fichier
    absent dont le nom a la forme d'un secret : elle échoue, et le secret n'est ni sur sa
    sortie ni sur son erreur."""
    cfg = ecrire_config(tmp_path)
    secret = faux_secret()
    absent = tmp_path / f"{secret}.json"
    autre = tmp_path / "absent.json"
    doctrine = _doctrine(tmp_path)
    cas = {
        "verdicts-banc": [
            "--db", tmp_path / f"{secret}.db", "--version", doctrine,
            "--sortie", tmp_path / "s1.json",
        ],
        "aveugle-corps": [
            "--demande", absent, "--version", autre, "--version", autre,
            "--graine", "7", "--corps", tmp_path / "c.json",
            "--correspondance", tmp_path / "m.json",
        ],
        "aveugle-departage": ["--show", absent, "--correspondance", autre],
        "plaidoyer-corps": ["--fiche", absent, "--corps", tmp_path / "p.json"],
        "continuation": ["--fiche", absent, "--p3", autre, "--show", autre],
        "historique-revues": [
            "--db", tmp_path / f"{secret}.db", "--sortie", tmp_path / "s2.json",
        ],
    }  # fmt: skip
    for action, argv in cas.items():
        resultat = lancer(capsys, action, *argv, "--config", cfg)
        assert resultat.code != 0, action
        assert secret not in resultat.texte, action


# ---------------------------------------------------------------- rien n'est lancé


def test_m3_1_la_garde_des_tests_est_posee():
    """M3-1 : pendant chaque test du dossier, `subprocess.Popen` et `socket.socket` lèvent, et
    `hermes_cli` ne s'importe pas (conftest.py) : chaque cas des critères passe sous cette garde."""
    with pytest.raises(LancementInterdit):
        subprocess.Popen(["/usr/bin/true"])
    with pytest.raises(LancementInterdit):
        socket.socket()
    with pytest.raises(ImportError):
        importlib.import_module("hermes_cli")


IMPORTS_INTERDITS = (
    "subprocess", "socket", "urllib", "http", "hermes_cli", "requests", "httpx",
    "multiprocessing", "ssl", "ftplib", "smtplib",
)  # fmt: skip
APPELS_OS_INTERDITS = {"system", "popen", "fork", "forkpty", "startfile"}


def test_m3_1_le_module_n_importe_ni_processus_ni_reseau_ni_hermes():
    """M3-1 : aucun module de `src/empire_harnais/cartes/` n'importe un module de processus, de
    réseau ou `hermes_cli`, ni n'appelle `os.system`, `os.popen`, `os.exec*`, `os.spawn*`,
    `os.posix_spawn*` ou `os.fork`."""
    fichiers = sorted(MODULE.rglob("*.py"))
    assert fichiers, f"{MODULE} : aucun module"
    fautes = []
    for fichier in fichiers:
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        for noeud in ast.walk(arbre):
            noms: list[str] = []
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif isinstance(noeud, ast.ImportFrom) and noeud.level == 0:
                noms = [noeud.module or ""]
            for nom in noms:
                if nom.split(".")[0] in IMPORTS_INTERDITS:
                    fautes.append(f"{fichier.name}:{noeud.lineno} import {nom}")
            if (
                isinstance(noeud, ast.Attribute)
                and isinstance(noeud.value, ast.Name)
                and noeud.value.id == "os"
                and (
                    noeud.attr in APPELS_OS_INTERDITS
                    or noeud.attr.startswith(("exec", "spawn", "posix_spawn"))
                )
            ):
                fautes.append(f"{fichier.name}:{noeud.lineno} os.{noeud.attr}")
    assert fautes == []


def test_m3_1_chaque_action_tourne_sans_rien_lancer(tmp_path, capsys):
    """M3-1 : un cas accepté de chaque action à fichiers simples, sous la garde : code 0, une
    sortie JSON. (`verdicts-banc` et `historique-revues` : voir la copie, plus haut.)"""
    cfg = ecrire_config(
        tmp_path,
        {"controle.selection_aveugle": ["livraison", "finition", "conformite"]},
    )
    v1, v2 = tmp_path / "v1.yaml", tmp_path / "v2.yaml"
    v1.write_text("version une\n", encoding="utf-8")
    v2.write_text("version deux\n", encoding="utf-8")
    demande = tmp_path / "demande.md"
    demande.write_text("la demande\n", encoding="utf-8")
    corps, corr = tmp_path / "corps.json", tmp_path / "correspondance.json"
    resultat = lancer(
        capsys, "aveugle-corps", "--demande", demande, "--version", v1, "--version", v2,
        "--graine", "7", "--corps", corps, "--correspondance", corr, "--config", cfg,
    )  # fmt: skip
    assert resultat.code == 0, resultat.texte
    resultat.json()
    show = ecrire_show(
        tmp_path / "show.json",
        executions=[
            execution(
                metadata={
                    "jugements": {
                        "livraison": "A",
                        "finition": "B",
                        "conformite": "égal",
                    }
                }
            )
        ],
    )
    resultat = lancer(
        capsys,
        "aveugle-departage",
        "--show",
        show,
        "--correspondance",
        corr,
        "--config",
        cfg,
    )
    assert resultat.code == 0, resultat.texte
    resultat.json()
    fiche = tmp_path / "fiche.json"
    fiche.write_text(
        '{"situation": "Le Monarque hésite.", "options": ["partir", "rester"], '
        '"penchant": {"option": "partir", "raisons": ["le calme"]}, "signes": []}\n',
        encoding="utf-8",
    )
    resultat = lancer(
        capsys, "plaidoyer-corps", "--fiche", fiche, "--corps", tmp_path / "plaidoyer.json",
        "--config", cfg,
    )  # fmt: skip
    assert resultat.code == 0, resultat.texte
    resultat.json()
    from empire_harnais.decision.p3 import empreinte

    suivie = {
        "id": "fiche-essai",
        "proposant": "default-essai",
        "criteres_arret": ["un"],
    }
    fiche_suivie = tmp_path / "fiche-suivie.json"
    fiche_suivie.write_text(json.dumps(suivie) + "\n", encoding="utf-8")
    p3 = tmp_path / "p3.json"
    p3.write_text(
        json.dumps({"empreinte": empreinte(suivie), "heure": iso_z(T0 - 3600)}) + "\n",
        encoding="utf-8",
    )
    signature = json.dumps(
        {"choix": "continuer", "criteres": [{"critere": "un", "verdict": "tenu"}]}
    )
    show = ecrire_show(
        tmp_path / "show-signal.json",
        statut="blocked",
        commentaires=[commentaire(CONTROLEUR, signature, T0)],
    )
    resultat = lancer(
        capsys, "continuation", "--fiche", fiche_suivie, "--p3", p3, "--show", show,
        "--config", cfg,
    )  # fmt: skip
    assert resultat.code == 0, resultat.texte
    resultat.json()
