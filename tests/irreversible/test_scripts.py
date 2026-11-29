"""Les scripts d'envoi du Chasseur, lancés hors de leurs outils (manque 3 de B5).

Fait réfuté de B5 : « deposit_app.py n'est pas un outil mais un script lancé au terminal, tenu
par les approbations natives ». Faux : detect_dangerous_command ne le signale pas
(tools/approval_detection.py:1548), et check_dangerous_command l'approuve alors sans personne
(tools/approval.py:1110-1112 ; prouvé dans le vrai Hermes, test_hermes_reel.py). Un script
(deposit_app.py) ou un module d'outil (soumettre_formulaire, submit_external,
send_application_email) lancé par le terminal, execute_code ou process_manage dépose ou envoie
sans passer par l'outil déclaré, ni par ses plafonds.

La parade : chaque classe de l'instance nomme ses `scripts` ; un appel d'un lanceur
(`irreversible.lanceurs`) dont les arguments nomment l'un d'eux est jugé comme cette classe,
sans l'exception d'un profil (un appel peut déposer N candidatures : le plafond ne se tient
pas). Seul un go explicite le permet (autorisation du garde ou carte débloquée).
"""

from __future__ import annotations

import os

import pytest
import yaml

from empire_harnais.irreversible import crochets

from .conftest import (
    DONNEES,
    autoriser,
    charge,
    ecrire_empire,
    lignes_du_flux,
    octets_du_flux,
    profil,
)

COMMANDE = "cd ~/src/Officine && .venv/bin/python freelance/tools/deposit_app.py app_1"
LOIN = "2099-01-01T00:00:00+01:00"


def _bloque(rendu) -> bool:
    return (
        isinstance(rendu, dict)
        and rendu.get("action") == "block"
        and bool(rendu.get("message"))
    )


def test_default_qui_lance_deposit_app_au_terminal_est_bloque(
    configure, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    rendu = crochets.pre_tool_call(**charge("terminal", {"command": COMMANDE}))
    assert _bloque(rendu)
    assert "depot_formulaire" in rendu["message"] and "deposit_app" in rendu["message"]
    assert "app_1" not in rendu["message"] and ".venv" not in rendu["message"]
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"], ligne["source"], ligne["profil"]) == (
        "bloque",
        "terminal",
        "irreversible",
        "default",
    )
    assert "app_1" not in octets_du_flux(racine) and "deposit" not in octets_du_flux(
        racine
    )


@pytest.mark.parametrize("nom_profil", ["default", "chasseur"])
@pytest.mark.parametrize(
    ("outil", "args", "classe"),
    [
        (
            "terminal",
            {"command": "python freelance/tools/Deposit_App.py app_1"},
            "depot_formulaire",
        ),
        (
            "terminal",
            {"command": "python freelance/tools/DEPOSIT_APP.PY app_1"},
            "depot_formulaire",
        ),
        (
            "execute_code",
            {"code": "import subprocess\nsubprocess.run(['python','DEPOSIT_APP.PY'])"},
            "depot_formulaire",
        ),
        (
            "terminal",
            {"command": "python -m freelance.tools.Send_Application_Email b"},
            "envoi_courriel",
        ),
    ],
)
def test_un_script_d_envoi_nomme_dans_une_autre_casse_est_bloque(
    configure, racine, monkeypatch, nom_profil, outil, args, classe
):
    """Le disque est APFS, insensible à la casse : deposit_app.py, Deposit_App.py et
    DEPOSIT_APP.PY ouvrent le même fichier (même inode 18575193, relevé le 28/10 dans
    Officine/freelance/tools). Un nom de script se reconnaît donc sans tenir à la casse, comme
    les motifs approvals.deny de Hermes (« Case-insensitive fnmatch globs »,
    hermes_cli/config_defaults.py:1704-1707)."""
    profil(monkeypatch, racine, nom_profil)
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert _bloque(rendu) and classe in rendu["message"], rendu
    assert "app_1" not in rendu["message"]
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"], ligne["profil"]) == (
        "bloque",
        outil,
        nom_profil,
    )


@pytest.mark.parametrize(
    ("outil", "args", "classe"),
    [
        (
            "terminal",
            {"command": "python freelance/tools/soumettre_formulaire.py"},
            "depot_formulaire",
        ),
        (
            "terminal",
            {"command": "python -m freelance.tools.submit_external x"},
            "depot_ats",
        ),
        (
            "execute_code",
            {
                "code": "from freelance.tools.send_application_email import handle\nhandle({})"
            },
            "envoi_courriel",
        ),
        (
            "execute_code",
            {
                "code": "import subprocess\nsubprocess.run(['python', 'tools/deposit_app.py', 'a'])"
            },
            "depot_formulaire",
        ),
        (
            "process_manage",
            {"action": "submit", "session_id": "p1", "data": "python deposit_app.py a"},
            "depot_formulaire",
        ),
    ],
)
def test_chaque_script_d_envoi_lance_hors_de_son_outil_est_bloque(
    configure, racine, monkeypatch, outil, args, classe
):
    profil(monkeypatch, racine, "juriste")
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert _bloque(rendu) and classe in rendu["message"], rendu


def test_le_chasseur_lui_meme_ne_lance_pas_ses_scripts_hors_de_ses_outils(
    configure, racine, monkeypatch
):
    """Son exception couvre ses outils déclarés, sous leurs plafonds ; pas le script."""
    profil(monkeypatch, racine, "chasseur")
    rendu = crochets.pre_tool_call(**charge("terminal", {"command": COMMANDE}))
    assert _bloque(rendu) and "soumettre_formulaire" in rendu["message"]
    assert crochets.pre_tool_call(**charge("soumettre_formulaire")) is None


def test_une_autorisation_de_la_classe_permet_le_script(reglages, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    autoriser(racine, "go", ["irreversible:depot_formulaire"], LOIN)
    verdict = crochets.juger(
        "terminal",
        {"command": COMMANDE},
        reglages=reglages,
        uid_agents=os.geteuid() + 1,
    )
    assert (verdict.permis, verdict.statut, verdict.classe) == (
        True,
        "permis_autorisation",
        "depot_formulaire",
    )
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"]) == ("permis_autorisation", "terminal")


def test_deux_scripts_de_deux_classes_demandent_chacun_leur_go(
    reglages, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    autoriser(racine, "go", ["irreversible:depot_formulaire"], LOIN)
    commande = "python deposit_app.py a && python send_application_email.py b"
    verdict = crochets.juger(
        "terminal",
        {"command": commande},
        reglages=reglages,
        uid_agents=os.geteuid() + 1,
    )
    assert (verdict.statut, verdict.classe) == ("bloque", "envoi_courriel")


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("terminal", {"command": "ls -la"}),
        ("terminal", {"command": "ls deposit_apps/ my_deposit_app_test.py"}),
        ("terminal", {"command": "ls DEPOSIT_APPS/ My_Deposit_App_Test.py"}),
        ("execute_code", {"code": "print(1 + 1)"}),
        (
            "write_file",
            {"path": "notes/a.md", "content": "lancer deposit_app.py demain"},
        ),
        ("read_file", {"path": "freelance/tools/deposit_app.py"}),
    ],
)
def test_une_commande_ordinaire_ou_un_outil_qui_ne_lance_rien_passe(
    configure, racine, monkeypatch, outil, args
):
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge(outil, args)) is None
    assert lignes_du_flux(racine) == []


def test_les_lanceurs_se_reglent(racine, monkeypatch):
    crochets.configurer(
        ecrire_empire(racine, {"irreversible": {"lanceurs": ["execute_code"]}})
    )
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge("terminal", {"command": COMMANDE})) is None
    code = {"code": "import subprocess; subprocess.run(['deposit_app.py'])"}
    assert _bloque(crochets.pre_tool_call(**charge("execute_code", code)))


def test_le_bloc_de_l_empire_ne_dit_plus_que_les_approbations_tiennent_deposit_app():
    """Le fait réfuté est retiré du bloc de l'Empire, et chaque script d'envoi y est nommé."""
    texte = (DONNEES / "empire_irreversible.yaml").read_text(encoding="utf-8")
    assert "tenu par les approbations natives" not in texte
    bloc = yaml.safe_load(texte)
    scripts = {
        s
        for c in bloc["irreversible"]["classes_instance"]
        for s in c.get("scripts") or ()
    }
    assert {
        "deposit_app",
        "soumettre_formulaire",
        "submit_external",
        "send_application_email",
    } <= scripts
    assert bloc["irreversible"]["lanceurs"] == [
        "terminal",
        "execute_code",
        "process_manage",
    ]
