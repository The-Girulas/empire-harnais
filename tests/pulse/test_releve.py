"""Analyse du relevé brut réel (sorties de launchctl, crontab et Hermes v0.22.5)."""

from __future__ import annotations

import re

from empire_harnais.pulse import releve

from .conftest import MACHINE

TEXTES = releve.lire(MACHINE / "releve")


def test_profils_de_hermes_profile_list():
    assert releve.profils_du_releve(TEXTES["profils.txt"]) == [
        "default",
        "chasseur",
        "juriste",
        "poste",
    ]


def test_cron_list_etats_modes_et_monitors():
    default = releve.analyser_cron_list(TEXTES["cron-default.txt"])
    assert len(default) == 15
    assert default["3712ddc75394"]["etat"] == "actif"
    assert default["3712ddc75394"]["sans_agent"] is True
    assert default["8dcf5749bfc7"]["etat"] == "en_pause"
    assert default["8a1799f6634f"]["monitor"] == "veille_gate.sh"
    assert default["5746af08dbf3"]["schedule"] == "every day at 08:15"
    assert releve.analyser_cron_list(TEXTES["cron-poste.txt"]) == {}


def test_launchctl_list_par_libelle():
    charges = releve.analyser_launchctl(TEXTES["launchctl.txt"])
    assert "ai.hermes.gateway" in charges
    assert "com.empire.archive-server" in charges
    assert "homebrew.mxcl.meshvpn" not in charges  # domaine système


def test_webhooks_et_boards():
    assert releve.analyser_webhook_list(TEXTES["webhook-default.txt"]) == {
        "actif": False,
        "routes": [],
    }
    assert releve.analyser_webhook_list(
        "\n  1 webhook subscription(s):\n\n  ◆ github\n    URL: x\n"
    ) == {"actif": True, "routes": ["github"]}
    assert releve.analyser_boards(TEXTES["kanban-boards.txt"]) == ["default"]


def test_crontab_du_releve():
    lignes = releve.analyser(TEXTES)["crontab"]
    assert [(lg["etat"], lg["cadence"]) for lg in lignes] == [
        ("actif", "*/5 * * * *"),
        ("commente", "*/5 * * * *"),
        ("actif", "*/5 * * * *"),
        ("commente", "*/30 * * * *"),
        ("actif", "30 8,17 * * *"),
    ]


def test_un_commentaire_en_prose_n_est_pas_un_tir():
    from empire_harnais.pulse.src_cron import analyser_ligne

    assert (
        analyser_ligne(
            "# Sentinelle mails Messager - couche 1 muette (0 token si rien)"
        )
        is None
    )
    assert analyser_ligne("PATH=/usr/bin:/bin") is None
    assert analyser_ligne("@reboot /x/y.sh")["cadence"] == "@reboot"


def test_le_releve_enregistre_est_masque():
    assert "telegram:<masqué>" in TEXTES["cron-juriste.txt"]
    assert not re.search(r"(telegram|discord):\d", "".join(TEXTES.values()))


def test_masquage_par_fichier():
    assert (
        releve.masquer_fichier("crontab.txt", "* * * * * TOKEN=abc /x.sh", [])
        == "* * * * * TOKEN=<masqué> /x.sh"
    )
    assert "archived=6" in releve.masquer_fichier(
        "kanban-boards.txt", "default  archived=6", []
    )
    assert (
        releve.masquer_fichier("cron-x.txt", "Deliver: telegram:123456", [])
        == "Deliver: telegram:<masqué>"
    )


# ---------------------------------------------------------------- captures illisibles


def test_les_captures_reelles_sont_toutes_lisibles():
    """poste n'a aucune routine : sa phrase (hermes_cli/cron.py:191) suffit à la rendre lisible."""
    assert {n: releve.defaut_de_capture(n, t) for n, t in TEXTES.items()} == {
        n: None for n in TEXTES
    }
    assert releve.analyser(TEXTES)["illisibles"] == {}


def test_une_capture_en_echec_ou_vide_est_illisible_et_hors_analyse():
    textes = {
        **TEXTES,
        "cron-juriste.txt": "# commande en échec : hermes -p juriste cron list --all (OSError)\n",
        "launchctl.txt": "",
    }
    analyse = releve.analyser(textes)
    assert sorted(analyse["illisibles"]) == ["cron-juriste.txt", "launchctl.txt"]
    assert "commande en échec" in analyse["illisibles"]["cron-juriste.txt"]
    assert analyse["illisibles"]["launchctl.txt"] == "sortie vide"
    # une capture illisible ne prouve rien : elle n'entre pas dans la comparaison
    assert "juriste" not in analyse["cron"] and "launchctl" not in analyse
    assert analyse["fichiers"] == sorted(textes)


def test_une_liste_de_routines_sans_bloc_ni_phrase_est_illisible():
    texte = (
        "⚠ Cron store /x is NOT writable (EACCES) — scheduled jobs are being skipped\n"
    )
    assert "No scheduled jobs in profile" in releve.defaut_de_capture(
        "cron-poste.txt", texte
    )
    # le même texte n'est pas jugé ainsi hors d'une liste de routines
    assert releve.defaut_de_capture("webhook-poste.txt", texte) is None


def test_le_texte_d_echec_est_celui_de_executer():
    sortie = releve._executer(["/chemin/qui/n/existe/pas"], 5)
    assert sortie.startswith(releve.ECHEC)
    assert "commande en échec" in releve.defaut_de_capture("crontab.txt", sortie)
