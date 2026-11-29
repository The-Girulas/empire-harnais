"""C13-12 · R19 pour la Poste : aucun des deux scripts n'écrit directement à un bot ; une
recherche reproductible le prouve sur profils/ et src/ ; seul `watchdog.sh` reste l'exception.

La recherche est celle de R19 du harnais, `controle.generaux_scripts` (`empire generaux scripts`) :
ses voies d'écriture sont `hermes … chat`, `hermes … -z`, `hermes send`, les API de Discord et de
Telegram, `bot_mode_dm` et `bot_relay` ; une carte par `hermes … kanban … create` est la voie
conforme. S'y ajoutent ici la session (Bot Chat, reprise, base des sessions) et le comportement :
chaque appel du faux `hermes`, sur un passage de chaque script, est une commande de carte.

Spécification : [source privée], C13-12 ; [source privée].
"""

from __future__ import annotations

import re

from empire_harnais.controle import generaux_scripts as R19

from .aides_c13 import COMPTE_RENDU, HARNAIS, PIECES, RELEVE, SCRIPTS, SRC_POSTE

ORDINAIRE = "syndic@immeuble.invalid"
SURVEILLE = "avocate@cabinet.invalid"
SESSION = (
    r"bot[-_]chat",
    r"bot_mode_dm",
    r"\bSessionDB\b",
    r"state\.db",
    r"--resume",
    r"""["']chat["']""",
    r"""["']send["']""",
    r"""["']-z["']""",
)
VERBES_CARTE = {"create", "attach", "attachments", "show", "list"}


def _fichiers_de_la_poste() -> list:
    for script in (RELEVE, COMPTE_RENDU):
        assert (SCRIPTS / script).is_file(), f"script absent : {SCRIPTS / script}"
    assert SRC_POSTE.is_dir(), f"module absent : {SRC_POSTE}"
    return [*R19.parcourir(SCRIPTS), *R19.parcourir(SRC_POSTE)]


def test_c13_12_la_recherche_de_r19_lit_la_poste_et_n_y_trouve_aucune_ecriture(
    tmp_path,
):
    fichiers = _fichiers_de_la_poste()
    vide = tmp_path / "hermes"
    vide.mkdir()
    rapport = R19.chercher(vide, {"racines": [str(SCRIPTS), str(SRC_POSTE)]}, [])
    resume = rapport["resume"]
    assert resume["fichiers_lus"] == len(fichiers) >= 3
    assert resume["non_lus"] == 0
    assert resume["directs"] == 0
    for chemin in fichiers:
        assert R19.examiner(chemin, [])["ecritures"] == [], chemin.relative_to(HARNAIS)


def test_c13_12_aucun_fichier_de_la_poste_parmi_les_ecritures_directes(tmp_path):
    _fichiers_de_la_poste()
    vide = tmp_path / "hermes"
    vide.mkdir()
    racines = [str(HARNAIS / "profils"), str(HARNAIS / "src")]
    rapport = R19.chercher(vide, {"racines": racines}, [])
    directs = [str(f["chemin"]) for f in rapport["fichiers"] if f["statut"] == "direct"]
    de_la_poste = [
        c for c in directs if "profils/poste/" in c or "empire_harnais/poste/" in c
    ]
    assert de_la_poste == []


def test_c13_12_ni_session_ni_bot_chat_dans_le_code_de_la_poste():
    trouves = [
        (str(c.relative_to(HARNAIS)), motif)
        for c in _fichiers_de_la_poste()
        for motif in SESSION
        if re.search(motif, c.read_text(encoding="utf-8", errors="replace"))
    ]
    assert trouves == []


def test_c13_12_les_scripts_n_appellent_hermes_que_pour_les_cartes(
    poste, monkeypatch, capsys
):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Pli au juriste", pieces=PIECES)
    poste.deposer(serveur, ORDINAIRE, "Pli à trier")
    for p in (
        poste.releve(monkeypatch, capsys),
        poste.compte_rendu(monkeypatch, capsys),
    ):
        assert p.code == 0, p.tout()
    appels = poste.appels()
    assert appels, "aucune carte demandée"
    for appel in appels:
        argv = appel["argv"]
        assert "kanban" in argv and appel["verbe"] in VERBES_CARTE, argv
        assert not {"chat", "send", "-z", "sessions"} & set(argv), argv
