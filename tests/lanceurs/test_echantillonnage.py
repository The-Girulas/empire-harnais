"""M2-1 et M2-4 (part échantillonnage) : `echantillonner.py` lancé sans argument joue la routine.

Lancé sans argument, comme Hermes le lance, le script tire son foyer de son propre chemin
(`<foyer>/scripts/controle/echantillonner.py`), ses réglages de `config.charger()`, son board
de `boards.campagne`, sa base de `<chemins.hermes>/kanban/boards/<board>/kanban.db` ; son
curseur et ses consignes vivent sous `<dossier d'état>/controle/` ; il agit comme avec
`--executer`, et chaque commande commence par `<commandes.hermes> -p <profil du foyer> kanban
--board <board> create`. Sous un foyer hors de `garde.profils_en_service`, aucune commande
n'assigne un profil en service (code 1) ; un board nul ou de production est refusé (code 2).
Source : criteres.md, M2-1 et M2-4 ; arbitrage AB3.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .aides import (
    CARTE_FINIE,
    ECHANTILLONNER,
    FIN_CARTE,
    Instance,
    ecarts,
    instantane,
    sha256,
    sortie,
)


def _plan(proc) -> dict:
    assert proc.returncode == 0, sortie(proc)
    plan = json.loads(proc.stdout)
    assert isinstance(plan, dict), proc.stdout
    return plan


def _sous(chemin: Path, dossier: Path) -> bool:
    return Path(chemin).resolve().is_relative_to(Path(dossier).resolve())


def _pret(tmp_path, profil="default-essai", reglages=None, board="chantier"):
    instance = Instance(tmp_path, profil, reglages)
    instance.copier(ECHANTILLONNER)
    instance.carte_finie(board)
    return instance


# ---------------------------------------------------------------- M2-1


def test_m2_1_sans_argument_la_commande_part_du_profil_du_foyer(tmp_path, monkeypatch):
    """M2-1 : sous le foyer `default-essai`, lancé sans argument : code 0, le plan JSON d'A3
    (`executer` vrai, une carte lue) ; l'argv noté commence par `<faux> -p default-essai kanban
    --board chantier create`, et le reste est celui d'A3 (titre, `--body-file`, `--assignee
    <profils.controleur>`, les `--skill`, `--idempotency-key revue-<id>`)."""
    instance = _pret(tmp_path)
    etat = instance.etat(monkeypatch)
    proc = instance.lancer(ECHANTILLONNER)
    plan = _plan(proc)
    assert plan.get("executer") is True
    assert plan.get("lues") == 1
    appels = instance.appels()
    assert len(appels) == 1, appels
    argv = appels[0]["argv"]
    assert argv[:6] == ["-p", "default-essai", "kanban", "--board", "chantier", "create"]
    assert isinstance(argv[6], str) and argv[6].strip(), "un titre non vide"
    assert argv[7] == "--body-file"
    assert _sous(argv[8], etat / "controle"), argv[8]
    assert argv[9:11] == ["--assignee", "controleur"]
    assert argv[-2:] == ["--idempotency-key", f"revue-{CARTE_FINIE}"]
    milieu = argv[11:-2]
    assert len(milieu) % 2 == 0 and all(x == "--skill" for x in milieu[::2]), argv
    commandes = plan.get("commandes")
    assert isinstance(commandes, list) and len(commandes) == 1
    assert commandes[0][:2] == [sys.executable, str(instance.faux)]
    assert commandes[0][2:] == argv


def test_m2_1_la_base_est_lue_sans_etre_changee(tmp_path, monkeypatch):
    """M2-1 : la base du board est lue en lecture seule : son SHA-256 est le même après."""
    instance = _pret(tmp_path)
    avant = sha256(instance.base())
    _plan(instance.lancer(ECHANTILLONNER))
    assert sha256(instance.base()) == avant


def test_m2_1_curseur_et_consignes_au_dossier_d_etat_du_foyer(tmp_path, monkeypatch):
    """M2-1 : le passage n'écrit que sous le dossier d'état du foyer (`dossier_etat`, sous le
    même HOME) ; ses consignes et son curseur (forme d'A3 : `completed_at`, `id`) sont sous
    `<dossier d'état>/controle/`. Rien sous le foyer, sous `chemins.hermes` ni ailleurs."""
    instance = _pret(tmp_path)
    etat = instance.etat(monkeypatch)
    avant = instantane(instance.racine)
    plan = _plan(instance.lancer(ECHANTILLONNER))
    apres = instantane(instance.racine)
    journal = str(instance.journal.relative_to(instance.racine))
    relatif_etat = etat.resolve().relative_to(instance.racine)
    ancetres = {str(p) for p in relatif_etat.parents if str(p) != "."}
    hors = sorted(
        cle
        for cle in ecarts(avant, apres)
        if cle != journal
        and cle not in ancetres
        and not Path(cle).is_relative_to(relatif_etat)
    )
    assert hors == [], f"écrit hors du dossier d'état {etat} : {hors}"
    paquets = plan.get("paquets") or []
    assert len(paquets) == 1, plan
    for paquet in paquets:
        assert _sous(paquet["chemin"], etat / "controle"), paquet
        assert Path(paquet["chemin"]).is_file()
    curseurs = []
    for fichier in sorted((etat / "controle").rglob("*")):
        if not fichier.is_file():
            continue
        try:
            donnees = json.loads(fichier.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if donnees == {"completed_at": FIN_CARTE, "id": CARTE_FINIE}:
            curseurs.append(fichier)
    assert curseurs, f"aucun curseur sous {etat / 'controle'}"


def test_m2_1_un_second_passage_ne_lance_rien(tmp_path):
    """M2-1 : le curseur a avancé ; un second passage sans argument rend 0 et ne lance rien."""
    instance = _pret(tmp_path)
    _plan(instance.lancer(ECHANTILLONNER))
    assert len(instance.appels()) == 1
    second = instance.lancer(ECHANTILLONNER)
    assert second.returncode == 0, sortie(second)
    assert len(instance.appels()) == 1, instance.appels()


def test_m2_1_une_base_absente_rend_zero_et_n_ecrit_rien(tmp_path):
    """M2-1 : sans `kanban.db` au board : code 0, un plan à `lues: 0`, aucun argv, et l'arbre
    de `tmp_path` est le même avant et après."""
    instance = Instance(tmp_path)
    instance.copier(ECHANTILLONNER)
    assert not instance.base().exists()
    avant = instantane(instance.racine)
    plan = _plan(instance.lancer(ECHANTILLONNER))
    assert plan.get("lues") == 0
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


# ---------------------------------------------------------------- M2-4, part échantillonnage


def test_m2_4_echantillonnage_d_un_essai_vers_un_controleur_en_service_refuse(tmp_path):
    """M2-4 : foyer `default-essai`, `profils.controleur: juriste` (en service) : code 1 avant
    toute commande ; la ligne nomme `default-essai`, `juriste` et `garde.profils_en_service` ;
    aucun argv, aucun curseur ni consigne : l'arbre est le même."""
    instance = _pret(tmp_path, reglages={"profils.controleur": "juriste"})
    avant = instantane(instance.racine)
    proc = instance.lancer(ECHANTILLONNER)
    assert proc.returncode == 1, sortie(proc)
    texte = sortie(proc)
    for mot in ("default-essai", "juriste", "garde.profils_en_service"):
        assert mot in texte, f"{mot!r} absent du refus : {texte}"
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


def test_m2_4_echantillonnage_du_foyer_default_vers_un_controleur_en_service_permis(
    tmp_path,
):
    """M2-4 : foyer `default` (en service), `profils.controleur: juriste` : permis, code 0,
    la commande part de `-p default` et assigne `juriste`."""
    instance = _pret(
        tmp_path, profil="default", reglages={"profils.controleur": "juriste"}
    )
    _plan(instance.lancer(ECHANTILLONNER))
    appels = instance.appels()
    assert len(appels) == 1, appels
    argv = appels[0]["argv"]
    assert argv[:2] == ["-p", "default"]
    assert argv[9:11] == ["--assignee", "juriste"]


def test_m2_4_echantillonnage_sur_un_board_de_production_code_2(tmp_path):
    """M2-4 : `boards.campagne: default` avec `boards.production: [default]` : code 2, le board
    nommé, aucun argv, rien d'écrit (une base y porte pourtant une carte finie)."""
    instance = _pret(
        tmp_path,
        reglages={"boards.campagne": "default", "boards.production": ["default"]},
        board="default",
    )
    avant = instantane(instance.racine)
    proc = instance.lancer(ECHANTILLONNER)
    assert proc.returncode == 2, sortie(proc)
    for mot in ("boards.campagne", "boards.production"):
        assert mot in sortie(proc), f"{mot!r} absent du refus : {sortie(proc)}"
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


def test_m2_4_echantillonnage_sur_un_board_nul_code_2(tmp_path):
    """M2-4 : `boards.campagne` nul : code 2, `boards.campagne` nommé, rien d'écrit."""
    instance = _pret(tmp_path, reglages={"boards.campagne": None})
    avant = instantane(instance.racine)
    proc = instance.lancer(ECHANTILLONNER)
    assert proc.returncode == 2, sortie(proc)
    assert "boards.campagne" in sortie(proc), sortie(proc)
    assert instance.appels() == []
    assert instantane(instance.racine) == avant
