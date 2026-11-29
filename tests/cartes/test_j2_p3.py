"""M9 · La porte P3 en commande : `empire cartes p3`.

`empire cartes p3 --fiche <fichier> [--config <empire.yaml>] [--maintenant <date ISO>]` lit une
fiche de décision (YAML ou JSON), appelle `decision.juger_p3(fiche, reglages, horloge=...)` avec
les réglages chargés et une horloge fixée à `--maintenant`, ou à l'heure courante sans elle, et
écrit sur la sortie un JSON égal au retour de `juger_p3`. Codes : 0 « ouverte », 1 « fermée »,
3 « non jugée sous D2 », 2 erreur d'usage ou fiche illisible (nommée). Les règles de M3-1 :
rien n'est lancé, sortie et erreur passent le masque de `secrets.motifs`, la fiche n'est jamais
écrite. La doc la dit.

Les fiches viennent de `tests/decision/donnees.py`, chargé par son chemin, sans être écrit. Le
montage de `tests/cartes/conftest.py` vaut ici : `subprocess.Popen` et `socket.socket` lèvent,
`hermes_cli` ne s'importe pas, `EMPIRE_CONFIG` vise un fichier absent.
Source : `[source privée]`, M9-1 à M9-5 (campagne).
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import json
import os
import re
import socket
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais import config

from .aides import (
    ACTIONS,
    DOC,
    INTERFACES,
    MODULE,
    RACINE,
    ecrire_config,
    faux_secret,
    instantane,
    lancer,
    sha256,
)
from .conftest import LancementInterdit

UTC = timezone.utc


def _charger_donnees():
    """`tests/decision/donnees.py`, chargé par son chemin : il n'importe aucun module d'A5."""
    chemin = RACINE / "tests" / "decision" / "donnees.py"
    spec = importlib.util.spec_from_file_location("m9_donnees_decision", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DONNEES = _charger_donnees()
MAINTENANT = DONNEES.MAINTENANT
ISO_MAINTENANT = "2026-11-12T10:00:00Z"
assert MAINTENANT == datetime(2026, 11, 12, 10, 0, tzinfo=UTC)

VERDICT_D2 = "non jugée sous D2"


# ---------------------------------------------------------------- les fiches


def _fiche(cas: str) -> dict[str, Any]:
    """Une fiche de `donnees.py` : ouverte, fermée, ou sous D2."""
    if cas == "d2":
        return DONNEES.fiche_d2()
    if cas == "d2_sans_audit":
        fiche = DONNEES.fiche_d2()
        fiche["audit"] = []
        return fiche
    if cas == "d3":
        return DONNEES.fiche_d3()
    if cas in ("d0", "d1"):
        fiche = DONNEES.fiche_d1()
        fiche["palier"] = cas.upper()
        return fiche
    raise AssertionError(cas)


def _ecrire_fiche(dossier: Path, fiche: Any, nom: str = "fiche.json") -> Path:
    """La fiche dans un dossier à elle, en JSON ou en YAML selon son suffixe."""
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / nom
    if chemin.suffix == ".json":
        texte = json.dumps(fiche, ensure_ascii=False, indent=2) + "\n"
    else:
        texte = yaml.safe_dump(fiche, allow_unicode=True, sort_keys=False)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def _relue(chemin: Path) -> dict[str, Any]:
    texte = chemin.read_text(encoding="utf-8")
    return json.loads(texte) if chemin.suffix == ".json" else yaml.safe_load(texte)


def _direct(fiche: Path, cfg: Path, moment: datetime) -> dict[str, Any]:
    """L'appel direct de `juger_p3`, sur la fiche relue et les réglages de `cfg`."""
    from empire_harnais import decision

    return decision.juger_p3(_relue(fiche), config.charger(cfg), horloge=lambda: moment)


def _p3(capsys, fiche: Path, cfg: Path | None, maintenant: str | None = ISO_MAINTENANT):
    argv: list[Any] = ["p3", "--fiche", fiche]
    if cfg is not None:
        argv += ["--config", cfg]
    if maintenant is not None:
        argv += ["--maintenant", maintenant]
    return lancer(capsys, *argv)


def _action_posee(capsys) -> None:
    """L'action existe : un code 2 d'argparse sur une action inconnue ne compte pas."""
    aide = lancer(capsys, "p3", "--help")
    assert aide.code == 0, aide.texte


def _nomme(texte: str, chemin: Path) -> bool:
    return any(
        forme in texte
        for forme in ("--fiche", str(chemin), os.path.realpath(chemin), chemin.name)
    )


# ---------------------------------------------------------------- M9-1 · L'action


def test_m9_1_empire_cartes_p3_est_posee(capsys):
    """M9-1 : `empire cartes p3` existe, par `cartes.cli.register` et par `empire`, avec
    `--fiche`, `--config` et `--maintenant`."""
    aide = lancer(capsys, "p3", "--help")
    assert aide.code == 0, aide.texte
    for option in ("--fiche", "--config", "--maintenant"):
        assert option in aide.out, option
    from empire_harnais import cli

    with pytest.raises(SystemExit) as fin:
        cli.main(["cartes", "p3", "--help"])
    assert fin.value.code == 0


@pytest.mark.parametrize("nom", ["fiche.json", "fiche.yaml"])
@pytest.mark.parametrize("cas", ["d2", "d2_sans_audit", "d3", "d1"])
def test_m9_1_la_sortie_egale_l_appel_direct(cas, nom, tmp_path, capsys):
    """M9-1 : sur une fiche de `donnees.py`, en JSON ou en YAML, la sortie de la commande égale
    l'appel direct de `juger_p3` avec la même horloge et les réglages de `--config`."""
    cfg = ecrire_config(tmp_path)
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche(cas), nom)
    assert _relue(fiche) == _fiche(cas)
    sortie = _p3(capsys, fiche, cfg)
    assert sortie.json() == _direct(fiche, cfg, MAINTENANT), sortie.texte


def test_m9_1_l_horloge_est_celle_de_maintenant(tmp_path, capsys):
    """M9-1 : l'horloge est fixée à `--maintenant`. D2 a un temps imparti d'une heure, la
    génération a commencé à 4 h, sans saturation. À 10 h, le temps est écoulé : « ouverte ».
    À 4 h 30, il ne l'est pas : la couverture manque, « fermée ». La saturation se rompt par
    l'origine des deux dernières passes, qui garde chaque passe reliée à ses options (HQ-7)."""
    cfg = ecrire_config(tmp_path, {"decision.temps.D2.max": "1h"})
    contenu = DONNEES.fiche_d2()
    contenu["passes"][-1]["origine"] = contenu["passes"][-2]["origine"]
    fiche = _ecrire_fiche(tmp_path / "fiches", contenu)
    tot = MAINTENANT - timedelta(hours=5, minutes=30)

    tard = _p3(capsys, fiche, cfg, ISO_MAINTENANT)
    assert tard.json() == _direct(fiche, cfg, MAINTENANT), tard.texte
    assert tard.json()["verdict"] == "ouverte"
    assert tard.json()["heure"] == ISO_MAINTENANT

    avant = _p3(capsys, fiche, cfg, "2026-11-12T04:30:00Z")
    assert avant.json() == _direct(fiche, cfg, tot), avant.texte
    assert avant.json()["verdict"] == "fermée"
    assert avant.json()["manquants"] == ["couverture"]


def test_m9_1_sans_maintenant_l_heure_courante(tmp_path, capsys):
    """M9-1 : sans `--maintenant`, l'horloge est l'heure courante. L'heure relevée d'une porte
    ouverte tombe entre l'avant et l'après de l'appel ; le reste égale l'appel direct à cette
    heure."""
    cfg = ecrire_config(tmp_path)
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche("d2"))
    debut = datetime.now(UTC).replace(microsecond=0)
    sortie = _p3(capsys, fiche, cfg, maintenant=None)
    fin = datetime.now(UTC)
    assert sortie.code == 0, sortie.texte
    lu = sortie.json()
    heure = datetime.fromisoformat(lu["heure"].replace("Z", "+00:00"))
    assert debut <= heure <= fin
    assert lu == _direct(fiche, cfg, heure)


def test_m9_1_les_reglages_viennent_de_config(tmp_path, capsys):
    """M9-1 : les réglages sont ceux que charge `--config`. Une fiche où l'audit manque : avec
    `decision.p3_controles` à 9, « fermée » ; à 8, « ouverte »."""
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche("d2_sans_audit"))
    neuf = ecrire_config(tmp_path, {"decision.p3_controles": 9}, nom="neuf.yaml")
    huit = ecrire_config(tmp_path, {"decision.p3_controles": 8}, nom="huit.yaml")

    ferme = _p3(capsys, fiche, neuf)
    assert ferme.json() == _direct(fiche, neuf, MAINTENANT), ferme.texte
    assert ferme.json()["verdict"] == "fermée"

    ouvert = _p3(capsys, fiche, huit)
    assert ouvert.json() == _direct(fiche, huit, MAINTENANT), ouvert.texte
    assert ouvert.json()["verdict"] == "ouverte"
    assert ouvert.json()["manquants"] == ["audit"]


def test_m9_1_sans_config_l_ordre_de_charger(tmp_path, monkeypatch, capsys):
    """M9-1 : sans `--config`, les réglages suivent l'ordre de `config.charger`
    (`$EMPIRE_CONFIG` d'abord). Celui-ci met `decision.p3_controles` à 8 : la porte s'ouvre."""
    huit = ecrire_config(tmp_path, {"decision.p3_controles": 8}, nom="huit.yaml")
    monkeypatch.setenv("EMPIRE_CONFIG", str(huit))
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche("d2_sans_audit"))
    sortie = _p3(capsys, fiche, None)
    assert sortie.json() == _direct(fiche, huit, MAINTENANT), sortie.texte
    assert sortie.json()["verdict"] == "ouverte"


# ---------------------------------------------------------------- M9-2 · Les codes


def test_m9_2_ouverte_rend_0(tmp_path, capsys):
    """M9-2 : 0 pour « ouverte »."""
    cfg = ecrire_config(tmp_path)
    sortie = _p3(capsys, _ecrire_fiche(tmp_path / "fiches", _fiche("d2")), cfg)
    assert sortie.code == 0, sortie.texte
    assert sortie.json()["verdict"] == "ouverte"


def test_m9_2_fermee_rend_1(tmp_path, capsys):
    """M9-2 : 1 pour « fermée »."""
    cfg = ecrire_config(tmp_path)
    sortie = _p3(
        capsys, _ecrire_fiche(tmp_path / "fiches", _fiche("d2_sans_audit")), cfg
    )
    assert sortie.code == 1, sortie.texte
    assert sortie.json()["verdict"] == "fermée"
    assert sortie.json()["manquants"] == ["audit"]


@pytest.mark.parametrize("cas", ["d0", "d1"])
def test_m9_2_non_jugee_sous_d2_rend_3(cas, tmp_path, capsys):
    """M9-2 : 3 pour « non jugée sous D2 »."""
    cfg = ecrire_config(tmp_path)
    sortie = _p3(capsys, _ecrire_fiche(tmp_path / "fiches", _fiche(cas)), cfg)
    assert sortie.code == 3, sortie.texte
    assert sortie.json() == {"verdict": VERDICT_D2, "manquants": [], "motifs": []}


def test_m9_2_une_erreur_d_usage_rend_2(tmp_path, capsys):
    """M9-2 : 2 pour une erreur d'usage : sans `--fiche`, ou un `--maintenant` qui n'est pas
    une date ISO."""
    _action_posee(capsys)
    cfg = ecrire_config(tmp_path)
    assert lancer(capsys, "p3", "--config", cfg).code == 2
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche("d2"))
    sortie = _p3(capsys, fiche, cfg, maintenant="hier-soir")
    assert sortie.code == 2, sortie.texte


@pytest.mark.parametrize(
    "cas", ["absente", "yaml_illisible", "json_illisible", "liste"]
)
def test_m9_2_une_fiche_illisible_rend_2_nommee(cas, tmp_path, capsys):
    """M9-2 : 2 pour une fiche illisible, nommée : absente, YAML ou JSON illisible, ou qui
    n'est pas une table."""
    _action_posee(capsys)
    cfg = ecrire_config(tmp_path)
    dossier = tmp_path / "fiches"
    dossier.mkdir()
    if cas == "absente":
        fiche = dossier / "absente.yaml"
    elif cas == "yaml_illisible":
        fiche = dossier / "fiche.yaml"
        fiche.write_text("id: [fiche-essai\npalier: D2\n", encoding="utf-8")
    elif cas == "json_illisible":
        fiche = dossier / "fiche.json"
        fiche.write_text('{"id": "fiche-essai", "palier": \n', encoding="utf-8")
    else:
        fiche = _ecrire_fiche(dossier, ["D2", "D3"], "fiche.yaml")
    sortie = _p3(capsys, fiche, cfg)
    assert sortie.code == 2, sortie.texte
    assert _nomme(sortie.texte, fiche), sortie.texte


# ---------------------------------------------------------------- M9-3 · Les règles de M3-1


def test_m9_3_la_garde_des_tests_est_posee():
    """M9-3, sonde de M3-1 : pendant chaque test de ce fichier, `subprocess.Popen` et
    `socket.socket` lèvent, et `hermes_cli` ne s'importe pas (conftest.py). Chaque passage de
    `p3` de ce fichier tourne sous cette garde."""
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


def test_m9_3_le_module_n_importe_ni_processus_ni_reseau_ni_hermes():
    """M9-3, sonde de M3-1 : aucun module de `src/empire_harnais/cartes/`, `p3` compris,
    n'importe un module de processus, de réseau ou `hermes_cli`, ni n'appelle `os.system`,
    `os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*` ou `os.fork`."""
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


@pytest.mark.parametrize(
    ("cas", "nom", "code"),
    [
        ("d2", "fiche.json", 0),
        ("d2", "fiche.yaml", 0),
        ("d2_sans_audit", "fiche.yaml", 1),
        ("d1", "fiche.json", 3),
    ],
)
def test_m9_3_la_fiche_n_est_jamais_ecrite(cas, nom, code, tmp_path, capsys):
    """M9-3 : l'empreinte de la fiche est la même avant et après, à chaque code, et rien
    n'apparaît à côté d'elle."""
    cfg = ecrire_config(tmp_path)
    fiche = _ecrire_fiche(tmp_path / "fiches", _fiche(cas), nom)
    avant, etat = sha256(fiche), instantane(fiche.parent)
    sortie = _p3(capsys, fiche, cfg)
    assert sortie.code == code, sortie.texte
    assert sha256(fiche) == avant
    assert instantane(fiche.parent) == etat


def test_m9_3_la_sortie_passe_le_masque(tmp_path, capsys):
    """M9-3 : la sortie passe le masque de `secrets.motifs`. Un palier à forme de secret,
    construit à l'exécution : `juger_p3` le cite dans ses motifs ; la commande rend « fermée »,
    code 1, et le secret n'est ni sur sa sortie ni sur son erreur."""
    from empire_harnais import decision

    cfg = ecrire_config(tmp_path)
    secret = faux_secret()
    contenu = _fiche("d2")
    contenu["palier"] = secret
    brut = decision.juger_p3(contenu, config.charger(cfg), horloge=lambda: MAINTENANT)
    assert secret in json.dumps(brut, ensure_ascii=False)
    fiche = _ecrire_fiche(tmp_path / "fiches", contenu)
    sortie = _p3(capsys, fiche, cfg)
    assert sortie.code == 1, sortie.texte
    assert sortie.json()["verdict"] == "fermée"
    assert secret not in sortie.texte


def test_m9_3_l_erreur_passe_le_masque(tmp_path, capsys):
    """M9-3 : l'erreur passe le masque de `secrets.motifs`. Une fiche absente dont le nom a la
    forme d'un secret : code 2, et le secret n'est ni sur la sortie ni sur l'erreur."""
    _action_posee(capsys)
    cfg = ecrire_config(tmp_path)
    secret = faux_secret()
    sortie = _p3(capsys, tmp_path / f"{secret}.yaml", cfg)
    assert sortie.code == 2, sortie.texte
    assert secret not in sortie.texte


# ---------------------------------------------------------------- M9-4 · La doc


def _une_ligne_lie(texte: str, code: int, mots: tuple[str, ...]) -> bool:
    """Une ligne du texte porte le code, seul, et l'un des mots qui le disent."""
    motif = re.compile(rf"(?<!\w){code}(?!\w)")
    return any(
        motif.search(ligne) and any(m in ligne for m in mots)
        for ligne in texte.splitlines()
    )


def test_m9_4_la_doc_dit_l_action_ses_options_et_ses_codes():
    """M9-4 : `docs/cartes.md` dit l'action (`empire cartes p3`), ses options (`--fiche`,
    `--config`, `--maintenant`) et ses codes, chacun sur une ligne avec ce qu'il veut dire."""
    texte = DOC.read_text(encoding="utf-8")
    manquants = [
        m
        for m in ("cartes p3", "--fiche", "--config", "--maintenant", VERDICT_D2)
        if m not in texte
    ]
    codes = {
        0: ("ouverte",),
        1: ("fermée",),
        3: (VERDICT_D2,),
        2: ("usage", "illisible"),
    }
    manquants += [
        f"code {code}"
        for code, mots in codes.items()
        if not _une_ligne_lie(texte, code, mots)
    ]
    assert manquants == []


def test_m9_4_la_ligne_d_empire_cartes_au_paragraphe_3_nomme_p3():
    """M9-4 : la ligne d'`empire cartes` au § 3 de `docs/INTERFACES.md` nomme l'action `p3`."""
    texte = INTERFACES.read_text(encoding="utf-8")
    debut = texte.index("\n## 3. ")
    fin = texte.find("\n## ", debut + 1)
    section = texte[debut : fin if fin > 0 else None]
    lignes = [x for x in section.splitlines() if "`empire cartes" in x]
    assert lignes, "§ 3 : aucune ligne d'empire cartes"
    assert any(re.search(r"`p3`|cartes p3\b", x) for x in lignes), lignes


# ---------------------------------------------------------------- M9-5 · Le reste ne bouge pas


def test_m9_5_les_six_actions_de_m3_restent_a_cote_de_p3(capsys):
    """M9-5 : le reste ne bouge pas. Les six actions de M3 répondent toujours, et `p3` à côté
    d'elles. La commande de tests entière rend 0 et aucun test existant n'est modifié : le
    rapport du soldat et le Contrôleur le rejouent, avec gitleaks."""
    for action in (*ACTIONS, "p3"):
        assert lancer(capsys, action, "--help").code == 0, action
