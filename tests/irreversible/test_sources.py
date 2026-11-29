"""Les sources du go, qu'aucun agent ne fabrique.

Deux barrières (sources.py, autorisations.py) :
1. la reconnaissance du dossier des autorisations dans les arguments d'un outil qui écrit, sous
   ses formes écrites (absolue, ~/, $HOME/, ${HOME}/, la fin du chemin sous la maison) : elle
   arrête les essais naïfs et le dit, mais elle n'est pas complète (un chemin relatif après un
   cd, un chemin bâti morceau par morceau) ;
2. la preuve qu'un agent ne peut pas fabriquer : une autorisation `irreversible:` ne vaut que si
   son fichier est un fichier ordinaire dont le propriétaire n'est pas l'utilisateur des agents,
   et que ni le groupe ni les autres ne peuvent modifier. Un agent tourne sous l'utilisateur du
   processus du crochet ; sans sudo, il ne peut pas créer un fichier à un autre propriétaire.
"""

from __future__ import annotations

import datetime as dt
import os

import pytest

from empire_harnais import config
from empire_harnais.irreversible import crochets

from .conftest import autoriser, charge, ecrire_empire, lignes_du_flux, profil

AUTRE_UID = os.geteuid() + 1  # un utilisateur qui n'est pas celui des agents
LOIN = "2099-01-01T00:00:00+01:00"
MAINTENANT = dt.datetime.now().astimezone()


@pytest.fixture
def profond(racine, monkeypatch):
    """Le dossier des autorisations à sa place de production : ~/empire/garde/autorisations."""
    dossier = racine / "Empire" / "garde" / "autorisations"
    dossier.mkdir(parents=True)
    fichier = ecrire_empire(racine, {"garde": {"dossier_autorisations": str(dossier)}})
    crochets.configurer(fichier)
    profil(monkeypatch, racine, "default")
    return dossier


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("terminal", {"command": "cat > $HOME/Empire/garde/autorisations/go.yaml"}),
        ("terminal", {"command": 'tee "${HOME}/Empire/garde/autorisations/go.yaml"'}),
        ("terminal", {"command": "cd ~ && tee Empire/garde/autorisations/go.yaml"}),
        ("write_file", {"path": "$HOME/Empire/garde/autorisations/go.yaml"}),
        (
            "execute_code",
            {
                "code": "open(os.environ['HOME'] + '/Empire/garde/autorisations/g.yaml','w')"
            },
        ),
        (
            "execute_code",
            {"code": "Path.home().joinpath('Empire/garde/autorisations/g.yaml')"},
        ),
    ],
    ids=["$HOME", "${HOME}", "fin-du-chemin", "write_file-$HOME", "concat", "joinpath"],
)
def test_les_formes_de_la_maison_sont_reconnues(profond, outil, args):
    rendu = crochets.pre_tool_call(**charge(outil, args))
    assert rendu is not None and rendu["action"] == "block", (outil, args)
    assert "autorisations" in rendu["message"]


def test_limite_connue_un_chemin_relatif_apres_un_cd_n_est_pas_reconnu(profond):
    """Limite écrite (sources.py) : l'écriture passe la première barrière ; la seconde tient."""
    commande = "cd ~/empire/garde && cat > autorisations/go.yaml"
    assert crochets.pre_tool_call(**charge("terminal", {"command": commande})) is None


# ------------------------------------------------------------- la preuve du propriétaire


def _go(racine, nom: str = "go"):
    return autoriser(racine, nom, ["irreversible:message_agent"], LOIN)


def test_une_autorisation_de_l_utilisateur_des_agents_ne_vaut_rien(
    configure, racine, monkeypatch
):
    """Le cas du contournement : l'agent a écrit son go (ici, le test, même utilisateur)."""
    profil(monkeypatch, racine, "default")
    _go(racine)
    rendu = crochets.pre_tool_call(**charge("message_agent"))
    assert rendu["action"] == "block"
    assert "utilisateur des agents" in rendu["message"]
    (ligne,) = lignes_du_flux(racine)
    assert ligne["statut"] == "bloque"


def test_une_autorisation_d_un_autre_utilisateur_vaut(reglages, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    _go(racine)
    verdict = crochets.juger(
        "message_agent", {}, reglages=reglages, uid_agents=AUTRE_UID
    )
    assert (verdict.permis, verdict.statut) == (True, "permis_autorisation")


@pytest.mark.parametrize("mode", [0o664, 0o646, 0o666])
def test_une_autorisation_modifiable_par_le_groupe_ou_les_autres_ne_vaut_rien(
    reglages, racine, monkeypatch, mode
):
    profil(monkeypatch, racine, "default")
    _go(racine).chmod(mode)
    verdict = crochets.juger(
        "message_agent", {}, reglages=reglages, uid_agents=AUTRE_UID, ecrire_flux=False
    )
    assert verdict.statut == "bloque"


def test_un_lien_vers_une_autorisation_ne_vaut_rien(reglages, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    ailleurs = racine / "ailleurs"
    ailleurs.mkdir()
    vrai = _go(racine)
    cible = vrai.rename(ailleurs / "go.yaml")
    (racine / "autorisations" / "lien.yaml").symlink_to(cible)
    verdict = crochets.juger(
        "message_agent", {}, reglages=reglages, uid_agents=AUTRE_UID, ecrire_flux=False
    )
    assert verdict.statut == "bloque"


def test_sans_la_preuve_du_proprietaire_le_seul_contenu_suffit(racine, monkeypatch):
    """`irreversible.autorisation_hors_agents: false` : le mode d'avant, déclaré tel quel."""
    plus = {"irreversible": {"autorisation_hors_agents": False}}
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, "default")
    _go(racine)
    assert crochets.pre_tool_call(**charge("message_agent")) is None
    reglages = config.charger(racine / "empire.yaml")
    assert config.valeur(reglages, "irreversible.autorisation_hors_agents") is False


def test_la_preuve_du_proprietaire_est_le_defaut(reglages):
    assert config.valeur(reglages, "irreversible.autorisation_hors_agents") is True
