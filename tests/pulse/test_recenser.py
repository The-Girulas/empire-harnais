"""Le catalogue tiré des relevés réels du 28 octobre (R49)."""

from __future__ import annotations

import json
import os
import re

from empire_harnais.pulse.recenser import ecrire_catalogue, recenser
from empire_harnais.pulse.reglages import abreger

from .conftest import MACHINE, par_id, reglages_pour

CHAMPS = (
    "id",
    "categorie",
    "profil",
    "cadence",
    "lance",
    "appel_modele",
    "etat",
    "preuve",
)


def test_chaque_declencheur_porte_les_champs_du_contrat(catalogue):
    for d in catalogue["declencheurs"]:
        manquants = [c for c in CHAMPS if c not in d]
        assert not manquants, (d["id"], manquants)
        assert d["preuve"], d["id"]


def test_toutes_les_categories_du_contrat_sont_presentes(catalogue):
    cats = {d["categorie"] for d in catalogue["declencheurs"]}
    assert cats == {
        "launchagents",
        "crontab",
        "cron_hermes",
        "scripts",
        "webhooks",
        "kanban",
        "passerelle",
    }


def test_routines_de_chaque_profil_actives_et_en_pause(catalogue):
    d = par_id(catalogue)
    routines = [x for x in catalogue["declencheurs"] if x["categorie"] == "cron_hermes"]
    assert {x["profil"] for x in routines} == {"default", "chasseur", "juriste"}
    assert len([x for x in routines if x["profil"] == "default"]) == 15
    assert d["cron_hermes:default:3712ddc75394"]["etat"] == "actif"
    assert d["cron_hermes:default:8dcf5749bfc7"]["etat"] == "en_pause"
    assert d["cron_hermes:chasseur:a5ef62c00e23"]["etat"] == "en_pause"
    assert d["cron_hermes:juriste:199b0e83a208"]["livraison"] == "telegram"


def test_appel_de_modele_selon_le_mode_de_la_routine(catalogue):
    d = par_id(catalogue)
    assert d["cron_hermes:default:f723721da313"]["appel_modele"] == "non"  # no_agent
    veille = d["cron_hermes:chasseur:5585eb74d3fa"]
    assert veille["appel_modele"] == "si_garde"
    assert veille["garde"] == "monitor veille_gate.sh"
    assert veille["modele"] == "xiaomi/mimo-v2.6-pro"
    relances = d["cron_hermes:default:5746af08dbf3"]
    assert (relances["appel_modele"], relances["modele"]) == (
        "oui",
        "z-ai/glm-5.3-flash",
    )
    qualif = d["cron_hermes:default:8dcf5749bfc7"]
    assert qualif["modele"] == "xiaomi/mimo-v2.6-pro (défaut du profil)"


def test_crontab_actives_et_commentees(catalogue):
    d = par_id(catalogue)
    assert d["crontab:watchdog.sh"]["etat"] == "actif"
    assert d["crontab:mail_digest.py"]["etat"] == "commente"
    assert d["crontab:tetris.solver.agenda"]["etat"] == "commente"
    assert d["crontab:mail_watch.py"]["cadence"] == "*/5 * * * *"


def test_launchd_installe_desactive_range_et_systeme(catalogue):
    d = par_id(catalogue)
    assert d["launchagents:ai.hermes.gateway"]["etat"] == "installe"
    assert d["launchagents:ai.hermes.gateway"]["appel_modele"] == "a_la_demande"
    assert d["launchagents:ai.hermes.dashboard"]["etat"] == "desactive"
    boot = d["launchagents:ai.amadeus.boot"]
    assert (boot["etat"], boot["lisible"], boot["lecteur"]) == (
        "desactive",
        True,
        "plutil",
    )
    assert (
        d["launchagents:ai.hermes.gateway@.amadeus-disabled-20260616"]["etat"]
        == "range"
    )
    meshvpn = d["launchagents:homebrew.mxcl.meshvpn"]
    assert (meshvpn["domaine"], meshvpn["au_releve"]) == ("systeme", False)


def test_variables_par_leur_nom_seulement(catalogue):
    gw = par_id(catalogue)["launchagents:ai.hermes.gateway"]
    assert gw["variables"] == ["HERMES_HOME", "HERMES_SUPERVISED_CHILD", "PATH"]
    texte = json.dumps(catalogue, ensure_ascii=False)
    assert not re.search(r"(telegram|discord):\d", texte)


def test_webhooks_kanban_et_passerelle(catalogue):
    d = par_id(catalogue)
    assert all(
        d[f"webhooks:{p}"]["etat"] == "desactive"
        for p in ("default", "chasseur", "juriste", "poste")
    )
    assert d["kanban:decomposeur"]["etat"] == "actif"
    assert d["kanban:decomposeur"]["appel_modele"] == "a_la_demande"
    assert d["kanban:dispatcher"]["cadence"] == "toutes les 60 s"
    assert d["kanban:dispatcher"]["boards"] == ["default"]  # essai-j0 est archivé
    curateur = d["passerelle:Curator tick"]
    assert curateur["cadence"] == "tous les 60 tic(s) de 60 s"
    assert (
        curateur["appel_modele"] == "non"
    )  # curator.consolidate absent : défaut false
    assert d["passerelle:heartbeat_poller"]["appel_modele"] == "a_la_demande"
    assert d["passerelle:adaptateur:default:discord"]["etat"] == "actif"
    assert d["passerelle:adaptateur:default:telegram"]["etat"] == "deconnecte"
    assert catalogue["resume"]["a_qualifier"] == []


def test_scripts_des_routines_resolus_dans_le_profil(catalogue):
    d = par_id(catalogue)
    gate = [
        x
        for k, x in d.items()
        if k.startswith("scripts:") and k.endswith("chasseur/scripts/veille_gate.sh")
    ]
    assert len(gate) == 1 and gate[0]["appele_par"] == [
        "cron_hermes:chasseur:5585eb74d3fa"
    ]
    inactif = [
        x
        for k, x in d.items()
        if k.startswith("scripts:") and k.endswith("hermes/scripts/veille_gate.sh")
    ]
    assert inactif[0]["etat"] == "inactif"  # sa seule routine est en pause


def test_hermes_version_lue_dans_le_tampon(catalogue):
    assert catalogue["hermes"]["version"] == "0.22.5"
    assert catalogue["hermes"]["commit"] == "bf0203a794"


def test_le_reglage_sources_change_le_catalogue(crontab):
    seul = recenser(reglages_pour(MACHINE, sources=["crontab"]), crontab_texte=crontab)
    assert {d["categorie"] for d in seul["declencheurs"]} == {"crontab"}


def test_une_tache_du_code_non_annotee_est_a_qualifier(machine, crontab):
    run = machine / "hermes-agent" / "gateway" / "run.py.txt"  # extrait enregistré
    texte = run.read_text(encoding="utf-8").replace(
        '(1, "Checkpoint prune tick"',
        '(1, "Nouvelle corvee", None),\n        (1, "Checkpoint prune tick"',
    )
    run.write_text(texte, encoding="utf-8")
    cat = recenser(reglages_pour(machine), crontab_texte=crontab)
    assert cat["resume"]["a_qualifier"] == ["passerelle:Nouvelle corvee"]


def test_ecrire_catalogue_json_et_markdown(catalogue, tmp_path):
    json_, md = ecrire_catalogue(catalogue, tmp_path / "sortie")
    relu = json.loads(json_.read_text(encoding="utf-8"))
    assert relu["resume"]["total"] == len(catalogue["declencheurs"])
    texte = md.read_text(encoding="utf-8")
    assert (
        "## Les routines Hermes" in texte
        and "cron_hermes:default:3712ddc75394" in texte
    )
    assert "—" not in texte.replace("Empire Pulse —", "") and "–" not in texte


def test_un_plist_refuse_par_expat_est_relu_par_plutil(catalogue):
    d = par_id(catalogue)
    boot = d["launchagents:ai.amadeus.boot"]
    assert boot["cadence"] == "au chargement"
    assert boot["lance"] == "/bin/bash /Users/exemple/src/start-amadeus.sh"
    assert boot["variables"] == ["HOME", "LANG", "PATH"]
    agenda = d["launchagents:com.amadeus.officine@.amadeus-disabled-20260616"]
    assert (agenda["cadence"], agenda["lecteur"]) == (
        "au chargement ; toutes les 300 s",
        "plutil",
    )
    assert agenda["lance"].endswith("Officine/scripts/run_agenda.sh")


def test_un_plist_que_plutil_ne_lit_pas_reste_illisible(machine, crontab):
    agents = machine / "launchd" / "LaunchAgents"
    (agents / "com.essai.casse.plist").write_text(
        "<plist><dict><key>Label</key>", encoding="utf-8"
    )
    d = par_id(recenser(reglages_pour(machine), crontab_texte=crontab))
    casse = d["launchagents:com.essai.casse"]
    assert (casse["etat"], casse["lisible"], casse["cadence"]) == (
        "illisible",
        False,
        "?",
    )


def test_les_declencheurs_de_la_passerelle_hors_corvees(catalogue):
    d = par_id(catalogue)
    reprise = d["passerelle:schedule_resume_pending_sessions"]
    assert reprise["appel_modele"] == "a_la_demande"
    assert reprise["cadence"].startswith("à chaque démarrage de la passerelle")
    assert reprise["preuve"].startswith("gateway/run_startup.py:646")
    assert "_run_startup_resume_event" in reprise["preuve"]
    assert d["passerelle:process_watcher"]["appel_modele"] == "a_la_demande"
    assert d["passerelle:process_watcher"]["preuve"].startswith(
        "gateway/run_startup.py:1574"
    )
    reconnexion = d["passerelle:platform_reconnect_watcher"]
    assert reconnexion["preuve"].startswith("gateway/run_adapters.py:683")
    assert reconnexion["appel_modele"] == "a_la_demande"
    assert d["passerelle:loop_heartbeat_task"]["preuve"].startswith(
        "gateway/run_startup.py:873"
    )
    assert d["passerelle:delivery_queue_watch"]["preuve"] == "gateway/run.py:4556"
    sortie = d["passerelle:unmanaged_idle_exit_watcher"]
    assert (sortie["etat"], sortie["preuve"][:28]) == (
        "sur_option",
        "gateway/run_idle_exit.py:224",
    )
    assert d["passerelle:cron_ticker"]["preuve"].startswith(
        "gateway/run_bootstrap.py:426"
    )


def test_le_ticker_du_desktop_et_ses_backends(catalogue):
    ticker = par_id(catalogue)["passerelle:desktop_cron_ticker"]
    assert ticker["nom"] == "Ticker du Desktop"
    assert ticker["preuve"].startswith("hermes_cli/web_server_app.py:126")
    assert {b["profil"] for b in ticker["backends"]} == {"default", "juriste"}
    assert ticker["garde"].startswith("_gateway_owns_cron")


def test_le_ticker_du_desktop_est_actif_si_un_backend_vit(machine, crontab):
    verrous = sorted((machine / "hermes" / "desktop-ssh").glob("*/backend.lock.json"))
    for verrou, pid in zip(verrous, (os.getpid(), -1)):
        donnees = json.loads(verrou.read_text(encoding="utf-8"))
        verrou.write_text(json.dumps({**donnees, "pid": pid}), encoding="utf-8")
    ticker = par_id(recenser(reglages_pour(machine), crontab_texte=crontab))[
        "passerelle:desktop_cron_ticker"
    ]
    assert ticker["etat"] == "actif"
    assert [b["vivant"] for b in ticker["backends"]] == [True, False]
    for verrou in verrous:
        verrou.unlink()
    sans = par_id(recenser(reglages_pour(machine), crontab_texte=crontab))
    assert sans["passerelle:desktop_cron_ticker"]["etat"] == "inactif"


def test_une_carte_creee_par_un_script_reveille_le_dispatcher(catalogue, tmp_path):
    d = par_id(catalogue)
    veilleur = d["cron_hermes:default:3712ddc75394"]
    assert (veilleur["appel_modele"], veilleur["chaine"]) == (
        "par_chaine",
        ["kanban:dispatcher"],
    )
    script = next(
        x
        for k, x in d.items()
        if k.startswith("scripts:") and k.endswith("/orion-watcher.py")
    )
    assert (script["appel_modele"], script["chaine"]) == (
        "par_chaine",
        ["kanban:dispatcher"],
    )
    assert "hermes kanban create" in script["lance"]
    _, md = ecrire_catalogue(catalogue, tmp_path)
    assert "par la chaîne (kanban:dispatcher)" in md.read_text(encoding="utf-8")


def test_le_profil_reveille_par_une_ligne_de_crontab(crontab):
    externes = MACHINE / "scripts-externes"
    texte = (
        f"*/5 * * * * /usr/bin/python3 {externes / 'mail_watch.py'} >> /tmp/x.log 2>&1\n"
        f"30 8,17 * * * /usr/bin/python3 {externes / 'empire_digest.py'}\n"
        f"*/5 * * * * {externes / 'watchdog.sh'}\n"
    )
    d = par_id(
        recenser(
            reglages_pour(MACHINE, sources=["crontab", "scripts"]), crontab_texte=texte
        )
    )
    mail = d["crontab:mail_watch.py"]
    assert (mail["profil"], mail["appel_modele"], mail["modele"]) == (
        "poste",
        "induit",
        "par mail_watch.py",
    )
    # empire_digest.py:37-43 (table ROUTE) et 200-203 (notify_bot pour chasseur et juriste)
    assert d["crontab:empire_digest.py"]["profil"] == "chasseur, juriste"
    digest = d[f"scripts:{abreger(externes / 'empire_digest.py')}"]
    assert (digest["profil"], digest["profils_reveilles"]) == (
        "chasseur, juriste",
        ["chasseur", "juriste"],
    )
    assert "empire_digest.py:37-43" in digest["preuve"]
    assert d["crontab:watchdog.sh"]["profil"] is None
    script = d[f"scripts:{abreger(externes / 'mail_watch.py')}"]
    assert script["lance"].startswith("appel de modèle : hermes -p poste chat")
    assert "cité dans un texte, non lancé : hermes -p juriste chat" in script["lance"]
    assert script["profils_reveilles"] == ["poste"]


def test_l_annotation_des_profils_se_regle_dans_empire_yaml():
    """Sans annotation (pulse.profils_scripts vide), le profil reste une variable de l'argv."""
    externes = MACHINE / "scripts-externes"
    texte = f"30 8,17 * * * /usr/bin/python3 {externes / 'empire_digest.py'}\n"
    reglages = reglages_pour(MACHINE, sources=["crontab", "scripts"], profils_scripts=[])
    d = par_id(recenser(reglages, crontab_texte=texte))
    assert d["crontab:empire_digest.py"]["profil"] == "variable profile"
    autre = [{"script": "*/scripts-externes/empire_digest.py", "profils": ["poste"], "source": "essai"}]
    reglages = reglages_pour(MACHINE, sources=["crontab", "scripts"], profils_scripts=autre)
    d = par_id(recenser(reglages, crontab_texte=texte))
    assert d["crontab:empire_digest.py"]["profil"] == "poste"


def test_l_annotation_ne_touche_pas_un_profil_fixe(crontab):
    """mail_watch.py nomme poste en clair : une annotation qui le viserait est sans effet."""
    externes = MACHINE / "scripts-externes"
    texte = f"*/5 * * * * /usr/bin/python3 {externes / 'mail_watch.py'}\n"
    autre = [{"script": "mail_watch.py", "profils": ["juriste"], "source": "essai"}]
    reglages = reglages_pour(MACHINE, sources=["crontab", "scripts"], profils_scripts=autre)
    assert par_id(recenser(reglages, crontab_texte=texte))["crontab:mail_watch.py"]["profil"] == "poste"
