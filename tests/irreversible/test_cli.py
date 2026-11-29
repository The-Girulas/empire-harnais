"""La commande `empire irreversible` : la table, et le jugement d'un appel, sans rien exécuter."""

from __future__ import annotations

import json
import subprocess
import sys

from .conftest import autoriser, ecrire_empire


def _empire(racine, *args, env_plus=None):
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(racine),
        "XDG_STATE_HOME": str(racine / "etat"),
        **(env_plus or {}),
    }
    return subprocess.run(
        [sys.executable, "-m", "empire_harnais.cli", "irreversible", *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=racine,
        timeout=60,
    )


def test_la_table_se_montre(racine):
    fichier = ecrire_empire(racine)
    r = _empire(racine, "table", "--config", str(fichier), "--json")
    assert r.returncode == 0, r.stderr
    table = json.loads(r.stdout)
    noms = {c["nom"]: c for c in table["classes"]}
    assert noms["depot_formulaire"]["outils"] == ["soumettre_formulaire"]
    assert noms["mcp"]["approbateur"] == "monarque"
    assert table["sans_porte"]["chasseur"] == [
        "depot_ats",
        "depot_formulaire",
        "envoi_courriel",
    ]
    assert table["problemes"] == []


def test_juger_un_appel_du_chasseur_et_d_un_autre(racine):
    fichier = ecrire_empire(racine)
    permis = _empire(
        racine,
        "juger",
        "soumettre_formulaire",
        "--profil",
        "chasseur",
        "--config",
        str(fichier),
    )
    refuse = _empire(
        racine,
        "juger",
        "soumettre_formulaire",
        "--profil",
        "default",
        "--config",
        str(fichier),
    )
    assert permis.returncode == 0 and "permis_exception" in permis.stdout
    assert refuse.returncode == 1 and "depot_formulaire" in refuse.stdout
    # juger n'écrit rien au flux.
    assert not (racine / "Empire" / "Flux").exists() or not list(
        (racine / "Empire" / "Flux").glob("*")
    )


def test_juger_ecarte_une_autorisation_de_l_utilisateur_des_agents(racine):
    """`juger` dit ce que le crochet rendrait : un go déposé par l'utilisateur des agents (ici,
    celui de la commande) ne vaut rien, et la raison est donnée."""
    fichier = ecrire_empire(racine)
    autoriser(racine, "go", ["irreversible:message_agent"], "2099-01-01T00:00:00+01:00")
    r = _empire(racine, "juger", "message_agent", "--profil", "default",
                "--config", str(fichier), "--json")  # fmt: skip
    assert r.returncode == 1
    verdict = json.loads(r.stdout)
    assert verdict["statut"] == "bloque" and "utilisateur des agents" in verdict["message"]


def test_juger_voit_une_autorisation_valide_sans_la_preuve_du_proprietaire(racine):
    fichier = ecrire_empire(racine, {"irreversible": {"autorisation_hors_agents": False}})
    autoriser(racine, "go", ["irreversible:message_agent"], "2099-01-01T00:00:00+01:00")
    r = _empire(racine, "juger", "message_agent", "--profil", "default",
                "--config", str(fichier), "--json")  # fmt: skip
    assert r.returncode == 0
    assert json.loads(r.stdout)["statut"] == "permis_autorisation"


def test_un_fichier_nomme_absent_rend_2(racine):
    r = _empire(racine, "table", "--config", str(racine / "absent.yaml"))
    assert r.returncode == 2
