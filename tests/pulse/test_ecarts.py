"""Écarts entre le catalogue et le relevé brut, sur les relevés réels du 28 octobre."""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.pulse import ecarts, releve
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse.recenser import recenser

from .conftest import MACHINE, reglages_pour


def _rapport(
    catalogue,
    dossier: Path = MACHINE,
    reglages=None,
    explications: Path | None = MACHINE / "explications.yaml",
):
    reglages = reglages or reglages_pour(MACHINE)
    regles = rg.lire_explications(
        reglages, str(explications) if explications else None
    )["regles"]
    return ecarts.comparer(
        catalogue, releve.analyser(releve.lire(dossier / "releve")), regles
    )


def _non_expliques(rapport):
    return [
        (e["categorie"], e["cle"], e["type"])
        for e in rapport["ecarts"]
        if not e["explique"]
    ]


def test_zero_ecart_non_explique_sur_le_releve_reel(catalogue):
    rapport = _rapport(catalogue)
    assert _non_expliques(rapport) == []
    assert (
        rapport["resume"]["total"] > 400
    )  # services Apple et applications, expliqués par règle


def test_sans_explications_de_la_machine_les_agents_smappservice_sont_expliques(
    catalogue,
):
    """Docker Desktop et Ollama : règles génériques de defauts.yaml (« submitted by smd »)."""
    rapport = _rapport(catalogue, explications=None)
    assert _non_expliques(rapport) == []
    tiers = {
        e["cle"]: e
        for e in rapport["ecarts"]
        if e["cle"] in ("com.docker.helper", "com.ollama.ollama")
    }
    assert set(tiers) == {"com.docker.helper", "com.ollama.ollama"}
    assert all("SMAppService" in e["raison"] for e in tiers.values())


def test_le_domaine_systeme_est_hors_releve_et_explique(catalogue):
    rapport = _rapport(catalogue)
    hors = {e["cle"] for e in rapport["ecarts"] if e["type"] == "hors_releve"}
    assert hors == {"com.fanvendor.fancontrol.smcwrite", "com.docker.socket", "com.docker.vmnetd",
                    "com.officine.iogpu-wired-limit", "homebrew.mxcl.meshvpn"}  # fmt: skip
    assert all(e["explique"] for e in rapport["ecarts"] if e["type"] == "hors_releve")


def _modifier(machine: Path, nom: str, avant: str, apres: str) -> None:
    fichier = machine / "releve" / nom
    texte = fichier.read_text(encoding="utf-8")
    assert avant in texte
    fichier.write_text(texte.replace(avant, apres, 1), encoding="utf-8")


def test_une_routine_mise_en_pause_apres_le_catalogue_est_un_ecart(catalogue, machine):
    _modifier(
        machine, "cron-default.txt", "3712ddc75394 [active]", "3712ddc75394 [paused]"
    )
    assert ("cron_hermes", "default:3712ddc75394", "etat_different") in _non_expliques(
        _rapport(catalogue, machine)
    )


def test_une_routine_nouvelle_dans_hermes_est_un_ecart(catalogue, machine):
    _modifier(
        machine,
        "cron-juriste.txt",
        "  199b0e83a208 [active]",
        "  aaaaaaaaaaaa [active]\n    Name:      nouvelle\n\n  199b0e83a208 [active]",
    )
    assert (
        "cron_hermes",
        "juriste:aaaaaaaaaaaa",
        "absent_du_catalogue",
    ) in _non_expliques(_rapport(catalogue, machine))


def test_une_routine_disparue_est_un_ecart(catalogue, machine):
    fichier = machine / "releve" / "cron-juriste.txt"
    fichier.write_text("No scheduled jobs in profile 'juriste'.\n", encoding="utf-8")
    assert (
        "cron_hermes",
        "juriste:199b0e83a208",
        "absent_du_releve",
    ) in _non_expliques(_rapport(catalogue, machine))


def test_un_monitor_retire_est_un_ecart(catalogue, machine):
    _modifier(
        machine,
        "cron-chasseur.txt",
        "    Monitor:   veille_gate.sh (agent runs only on output change)\n",
        "",
    )
    assert (
        "cron_hermes",
        "chasseur:5585eb74d3fa",
        "garde_differente",
    ) in _non_expliques(_rapport(catalogue, machine))


def test_une_ligne_de_crontab_ajoutee_ou_decommentee(catalogue, machine):
    _modifier(
        machine,
        "crontab.txt",
        "# [RETIRÉ 2026-10-28, fiche C2 : doublon de la routine Hermes 76ae44ee7a4b « Digest courriels notables »] ",
        "",
    )
    _modifier(
        machine,
        "crontab.txt",
        "*/5 * * * * /Users/exemple/src/watchdog.sh",
        "0 3 * * * /bin/echo nouveau\n*/5 * * * * /Users/exemple/src/watchdog.sh",
    )
    non = _non_expliques(_rapport(catalogue, machine))
    assert ("crontab", "mail_digest.py", "etat_different") in non
    assert ("crontab", "/bin/echo", "absent_du_catalogue") in non or (
        "crontab",
        "echo",
        "absent_du_catalogue",
    ) in non


def test_un_service_dechargé_ou_un_desactive_charge(catalogue, machine):
    lignes = (
        (machine / "releve" / "launchctl.txt").read_text(encoding="utf-8").splitlines()
    )
    garde = [lg for lg in lignes if not lg.endswith("\tai.hermes.gateway")] + [
        "-\t0\tai.hermes.dashboard"
    ]
    (machine / "releve" / "launchctl.txt").write_text(
        "\n".join(garde) + "\n", encoding="utf-8"
    )
    non = _non_expliques(_rapport(catalogue, machine))
    assert ("launchagents", "ai.hermes.gateway", "absent_du_releve") in non
    assert ("launchagents", "ai.hermes.dashboard", "etat_different") in non


def test_un_profil_nouveau_et_un_webhook_active(catalogue, machine):
    _modifier(
        machine,
        "profils.txt",
        "  poste ",
        "  essai           x  stopped  -  -\n  poste ",
    )
    (machine / "releve" / "webhook-poste.txt").write_text(
        "  No dynamic webhook subscriptions.\n", encoding="utf-8"
    )
    non = _non_expliques(_rapport(catalogue, machine))
    assert ("cron_hermes", "essai", "profil_absent_du_catalogue") in non
    assert ("webhooks", "poste", "etat_different") in non


def test_un_board_nouveau_est_un_ecart(catalogue, machine):
    _modifier(
        machine,
        "kanban-boards.txt",
        "Current board",
        "    chantier   Refonte   todo=1\n\nCurrent board",
    )
    assert ("kanban", "chantier", "absent_du_catalogue") in _non_expliques(
        _rapport(catalogue, machine)
    )


def test_un_recensement_sur_la_copie_derivee_retrouve_zero_ecart(machine, crontab):
    """Le catalogue refait sur la machine modifiée suit la réalité : plus d'écart."""
    jobs = machine / "hermes" / "profiles" / "juriste" / "cron" / "jobs.json"
    jobs.write_text('{"jobs": []}\n', encoding="utf-8")
    (machine / "releve" / "cron-juriste.txt").write_text(
        "No scheduled jobs in profile 'juriste'.\n", encoding="utf-8"
    )
    cat = recenser(reglages_pour(machine), crontab_texte=crontab)
    assert _non_expliques(_rapport(cat, machine)) == []


# ---------------------------------------------------------------- relevé incomplet


@pytest.mark.parametrize("profil", ["juriste", "poste"])
def test_un_profil_du_catalogue_absent_du_cron_releve_est_un_ecart(catalogue, profil):
    """Profil à routines (juriste) ou sans routine (poste) : sans sa liste, rien n'est comparé."""
    cron = releve.analyser(releve.lire(MACHINE / "releve"))["cron"]
    sans = {p: r for p, r in cron.items() if p != profil}
    trouves = [(e["categorie"], e["cle"], e["type"]) for e in ecarts.ecarts_routines(catalogue, sans)]
    assert trouves == [("cron_hermes", profil, "releve_incomplet")]


def test_aucune_regle_n_explique_un_releve_incomplet():
    ecart = {"categorie": "releve", "cle": "crontab.txt", "type": "releve_incomplet", "detail": "x"}
    tout = [{"cle": "*", "raison": "tout est permis", "source": "essai"}]
    assert ecarts.expliquer(ecart, tout)["explique"] is False


# ---------------------------------------------------------------- cadences et routes


def test_une_cadence_de_crontab_changee_est_un_ecart(catalogue, machine):
    """Même commande, autre cadence au relevé : cadence_differente (ecarts.ecarts_crontab)."""
    _modifier(machine, "crontab.txt", "30 8,17 * * * /Users", "45 8,17 * * * /Users")
    rapport = _rapport(catalogue, machine)
    assert _non_expliques(rapport) == [("crontab", "empire_digest.py", "cadence_differente")]
    (ecart,) = [e for e in rapport["ecarts"] if e["type"] == "cadence_differente"]
    assert ecart["detail"] == "30 8,17 * * * au catalogue, 45 8,17 * * * au relevé"


def test_un_webhook_actif_dont_les_routes_different_est_un_ecart():
    """Données construites : un profil essai, webhook actif, une route au catalogue, deux au relevé."""
    catalogue = {"declencheurs": [
        {"id": "webhooks:essai", "categorie": "webhooks", "profil": "essai", "etat": "actif",
         "abonnements": ["github"]},
        {"id": "webhooks:essai:github", "categorie": "webhooks", "profil": "essai", "etat": "actif"},
    ]}  # fmt: skip
    sortie = "\n  2 webhook subscription(s):\n\n  ◆ github\n    URL: x\n  ◆ stripe\n    URL: y\n"
    webhooks = releve.analyser({"webhook-essai.txt": sortie})["webhooks"]
    trouves = ecarts.ecarts_webhooks(catalogue, webhooks)
    assert [(e["categorie"], e["cle"], e["type"]) for e in trouves] == [
        ("webhooks", "essai", "routes_differentes")
    ]
    assert trouves[0]["detail"] == "['github'] au catalogue, ['github', 'stripe'] au relevé"
    memes = releve.analyser({"webhook-essai.txt": "\n  ◆ github\n    URL: x\n"})["webhooks"]
    assert ecarts.ecarts_webhooks(catalogue, memes) == []
