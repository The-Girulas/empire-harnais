"""A2-1, les pièces : quatre routines neuves sur default, sans agent, une décision « ajouter » par
fichier de `profils/default/routines/amadeus/`, acceptée par `releve.manifeste.Decision.depuis` ;
les deux relais d'A2-6 en décisions « modifier » ; un script par routine sous
`profils/default/scripts/amadeus/` ; le rendu par une fonction publique du module, identique
octet pour octet sur les mêmes réglages ; les fichiers versés rendus sur l'exemple complété des
valeurs du pilote ; `docs/routines.md`.
"""

from __future__ import annotations

import copy
import re

import yaml

from empire_harnais import config
from empire_harnais.releve.manifeste import Decision

from .conftest import (
    DOC,
    HARNAIS,
    HEURES_PILOTE,
    INTERVALLE_PILOTE,
    NOMS_A2,
    RELAIS,
    ROUTINES,
    SCRIPTS,
    ajout_nomme,
    decisions_de,
)

CHAMPS_EXIGES = {
    "nom",
    "schedule",
    "script",
    "no_agent",
    "deliver",
    "failure_deliver",
    "reprendre",
}
CHAMPS_INTERDITS = {"prompt", "skills", "model"}
SCRIPT_AMADEUS = re.compile(r"^amadeus/[A-Za-z0-9_.-]+\.py$")


def _fichiers() -> list:
    fichiers = sorted(ROUTINES.glob("*.yaml"))
    assert fichiers, f"aucun fichier de routine sous {ROUTINES}"
    return fichiers


def _decisions_versees() -> list[dict]:
    return [yaml.safe_load(f.read_text(encoding="utf-8")) for f in _fichiers()]


def test_a2_1_chaque_fichier_porte_une_seule_decision_acceptee_par_decision_depuis():
    """A2-1 : chaque fichier YAML est une seule décision (une table), que
    `Decision.depuis` accepte (src/empire_harnais/releve/manifeste.py:57-62, 120-132)."""
    for fichier in _fichiers():
        brut = yaml.safe_load(fichier.read_text(encoding="utf-8"))
        assert isinstance(brut, dict), (
            f"{fichier.name} : une décision (une table) attendue"
        )
        Decision.depuis(brut)


def test_a2_1_quatre_routines_neuves_sans_agent_qui_portent_leurs_champs():
    """A2-1 : `amadeus-suivi`, `amadeus-vigie` et un briefing par moment de l'exemple, chacun en
    « ajouter » avec nom, schedule, script, no_agent vrai, deliver, failure_deliver et
    reprendre vrai ; jamais prompt, skills ni model ; aucun skill cité (liste vide pour A7)."""
    ajouts = [d for d in _decisions_versees() if d.get("decision") == "ajouter"]
    assert {d.get("nom") for d in ajouts} == NOMS_A2
    assert len(ajouts) == len(NOMS_A2)
    for d in ajouts:
        assert CHAMPS_EXIGES <= set(d), f"{d.get('nom')} : champs manquants"
        assert not CHAMPS_INTERDITS & set(d), (
            f"{d.get('nom')} : prompt, skills ou model"
        )
        assert d["no_agent"] is True
        assert d["reprendre"] is True
        assert Decision.depuis(d).reprendre is True


def test_a2_1_chaque_script_nomme_existe_sous_scripts_amadeus():
    """A2-1 : le `script` de chaque décision vaut `amadeus/<fichier>.py`, et ce fichier existe
    sous `profils/default/scripts/amadeus/` (cron.md:932 : sous $HERMES_HOME/scripts/)."""
    for d in _decisions_versees():
        script = (
            d.get("script")
            if d.get("decision") == "ajouter"
            else d["changements"]["script"]
        )
        assert SCRIPT_AMADEUS.fullmatch(script), (
            f"script {script!r} hors de amadeus/*.py"
        )
        assert (SCRIPTS / script.split("/", 1)[1]).is_file(), (
            f"{script} absent de {SCRIPTS}"
        )


def test_a2_1_les_deux_relais_sont_des_decisions_modifier_a_la_forme_d_a2_6():
    """A2-1 et A2-6 : les deux routines qui livrent en `all` reçoivent chacune une décision
    « modifier », mot pour mot celle d'A2-6 (cible urgente de l'exemple : discord)."""
    modifs = [d for d in _decisions_versees() if d.get("decision") == "modifier"]
    attendues = [
        {
            "id": ident,
            "decision": "modifier",
            "changements": {
                "script": f"amadeus/{relais}",
                "deliver": "local",
                "failure_deliver": "discord",
            },
        }
        for ident, (relais, _origine) in sorted(RELAIS.items())
    ]
    assert sorted(modifs, key=lambda d: d.get("id", "")) == attendues
    for d in modifs:
        Decision.depuis(d)


def test_a2_1_un_script_de_briefing_par_moment_de_l_enumeration(routines, scene):
    """A2-1 : les briefings ont un script par moment possible du schéma (matin, midi, soir),
    chacun présent sous `profils/default/scripts/amadeus/`, trois scripts distincts."""
    reglages = scene.avec(
        {
            "briefings": {
                "moments": ["matin", "midi", "soir"],
                "heures": ["08:30", "12:30", "21:30"],
            }
        }
    )
    decisions = decisions_de(routines.rendre(reglages))
    scripts = [
        ajout_nomme(decisions, f"amadeus-briefing-{m}")["script"]
        for m in ("matin", "midi", "soir")
    ]
    assert len(set(scripts)) == 3
    for script in scripts:
        assert SCRIPT_AMADEUS.fullmatch(script)
        assert (SCRIPTS / script.split("/", 1)[1]).is_file(), (
            f"{script} absent de {SCRIPTS}"
        )


def test_a2_1_deux_rendus_sur_les_memes_reglages_donnent_les_memes_octets(
    routines, scene
):
    """A2-1 : la fonction publique rend {nom de fichier : octets} ; deux rendus sur les mêmes
    réglages (et sur une copie) donnent les mêmes octets ; chaque rendu passe `Decision.depuis`."""
    premier = routines.rendre(scene.reglages)
    second = routines.rendre(copy.deepcopy(scene.reglages))
    assert premier == second
    assert premier, "un rendu vide"
    for nom, octets in premier.items():
        assert isinstance(octets, bytes)
        assert "/" not in nom and nom.endswith(".yaml"), nom
        Decision.depuis(yaml.safe_load(octets.decode("utf-8")))


def test_a2_1_les_fichiers_verses_sont_le_rendu_de_l_exemple_complete_du_pilote(
    routines, tmp_path
):
    """A2-1 : les fichiers versés sont le rendu sur l'exemple `empire.yaml` complété des valeurs
    du pilote (`briefings.heures` 08:30 et 21:30, `suivi.intervalle` 15 minutes), octet pour
    octet, sans fichier de plus."""
    exemple = yaml.safe_load((HARNAIS / "empire.yaml").read_text(encoding="utf-8"))
    complete = config.fusionner(
        exemple,
        {
            "briefings": {"heures": list(HEURES_PILOTE)},
            "suivi": {"intervalle": INTERVALLE_PILOTE},
        },
    )
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(complete, allow_unicode=True), encoding="utf-8")
    rendu = routines.rendre(config.charger(fichier))
    assert {f.name for f in _fichiers()} == set(rendu)
    for nom, octets in rendu.items():
        assert (ROUTINES / nom).read_bytes() == octets, f"{nom} n'est pas le rendu"
    decisions = decisions_de(rendu)
    assert ajout_nomme(decisions, "amadeus-suivi")["schedule"] == "every 15m"
    assert ajout_nomme(decisions, "amadeus-vigie")["schedule"] == "every 15m"
    assert ajout_nomme(decisions, "amadeus-briefing-matin")["schedule"] == "30 8 * * *"
    assert ajout_nomme(decisions, "amadeus-briefing-soir")["schedule"] == "30 21 * * *"


def test_a2_1_la_doc_dit_les_routines_les_tableaux_et_le_hors_du_bac():
    """A2-1 : `docs/routines.md` dit les routines, les sortes des tableaux d'A2-3 et d'A2-4, et
    les limites « Hors du bac »."""
    texte = DOC.read_text(encoding="utf-8")
    termes = [
        "amadeus-suivi",
        "amadeus-vigie",
        "amadeus-briefing-",
        "relais-cost-watchdog.py",
        "relais-serve-watch.py",
        "block_loop_detected",
        "skipped_nonspawnable",
        "triage",
        "completed",
        "created",
        "kanban_notify_subs",
        "Hors du bac",
    ]
    manquants = [t for t in termes if t not in texte]
    assert not manquants, f"docs/routines.md ne dit pas : {manquants}"
