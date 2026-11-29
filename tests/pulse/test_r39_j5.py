"""R39, part de J5 · l'essai à deux valeurs des clés `pulse.*` et de leurs voisines (lot L2).

Le catalogue se tire de l'arbre enregistré (conftest.py) ; le coût et les retours, de l'arbre
et des données synthétiques de V2-3.
"""

from __future__ import annotations

import copy
import importlib
from pathlib import Path

import pytest

from empire_harnais.pulse import ecarts, releve
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse.recenser import recenser

from . import montage_v2_3 as m
from .conftest import MACHINE, par_id, reglages_pour
from .test_v2_3_suivi import MAINTENANT, RETOURS

MAIL_WATCH = "scripts:~/src/Officine/messager/mail_watch.py"
WATCHER = (
    "scripts:~/src/empire-harnais/tests/pulse/donnees/machine/hermes/scripts/"
    "orion-watcher.py"
)
TAILSCALE = "launchagents:homebrew.mxcl.meshvpn"


@pytest.fixture
def texte() -> str:
    return (MACHINE / "crontab.txt").read_text(encoding="utf-8")


def _de(catalogue: dict, categorie: str) -> list[dict]:
    return [d for d in catalogue["declencheurs"] if d["categorie"] == categorie]


def test_r39_chemins__services_demarrage(texte):
    # reglages.py:39 : les dossiers de plists que le recensement parcourt.
    complet = reglages_pour(MACHINE)
    reduit = copy.deepcopy(complet)
    reduit["chemins"]["services_demarrage"] = complet["chemins"]["services_demarrage"][
        :1
    ]
    tous = recenser(complet, crontab_texte=texte)
    un = recenser(reduit, crontab_texte=texte)
    assert TAILSCALE in par_id(tous)
    assert TAILSCALE not in par_id(un)
    assert len(_de(tous, "launchagents")) == 17
    assert len(_de(un, "launchagents")) == 12


def test_r39_pulse__hermes_code(texte):
    # reglages.py:65 : le code installé de Hermes, d'où viennent sa version et la passerelle.
    present = recenser(reglages_pour(MACHINE), crontab_texte=texte)
    absent_reglages = reglages_pour(MACHINE, hermes_code=str(MACHINE / "nulle-part"))
    absent = recenser(absent_reglages, crontab_texte=texte)
    assert present["hermes"]["version"] == "0.22.5"
    assert absent["hermes"]["version"] is None
    assert len(_de(present, "passerelle")) == 45
    assert len(_de(absent, "passerelle")) == 7


def test_r39_pulse__launchd(texte):
    # reglages.py:45 : les dossiers du domaine système. Dans la liste, un plist est « systeme ».
    systeme = reglages_pour(MACHINE)
    utilisateur = copy.deepcopy(systeme)
    utilisateur["pulse"]["launchd"]["domaine_systeme"] = []
    a = par_id(recenser(systeme, crontab_texte=texte))
    b = par_id(recenser(utilisateur, crontab_texte=texte))
    assert a[TAILSCALE]["domaine"] == "systeme"
    assert b[TAILSCALE]["domaine"] == "utilisateur"


@pytest.mark.skip(reason="needs HOME to be the home folder of the recorded machine")
def test_r39_pulse__motifs_chaines(texte):
    # recenser.py:111 : un script qui crée une carte du Tableau réveille un modèle par la chaîne.
    avec = recenser(reglages_pour(MACHINE), crontab_texte=texte)
    sans = recenser(reglages_pour(MACHINE, motifs_chaines=[]), crontab_texte=texte)
    assert par_id(avec)[WATCHER]["appel_modele"] == "par_chaine"
    assert par_id(sans)[WATCHER]["appel_modele"] == "non"


@pytest.mark.skip(reason="needs HOME to be the home folder of the recorded machine")
def test_r39_pulse__motifs_modele(texte):
    # recenser.py:110 : un script qui lance « hermes chat » appelle un modèle.
    avec = recenser(reglages_pour(MACHINE), crontab_texte=texte)
    sans = recenser(reglages_pour(MACHINE, motifs_modele=[]), crontab_texte=texte)
    assert par_id(avec)[MAIL_WATCH]["appel_modele"] == "induit"
    assert par_id(sans)[MAIL_WATCH]["appel_modele"] == "non"


def test_r39_pulse__profils(texte):
    # reglages.py:76 : les profils dont les routines sont recensées.
    un = reglages_pour(MACHINE, sources=["cron_hermes"], profils=["default"])
    deux = reglages_pour(MACHINE, sources=["cron_hermes"], profils=["chasseur"])
    premier = recenser(un, crontab_texte=texte)
    second = recenser(deux, crontab_texte=texte)
    assert sorted({d["profil"] for d in premier["declencheurs"]}) == ["default"]
    assert sorted({d["profil"] for d in second["declencheurs"]}) == ["chasseur"]
    assert (len(premier["declencheurs"]), len(second["declencheurs"])) == (15, 2)


def test_r39_pulse__regles(texte):
    # reglages.py:106 : les règles d'explication des écarts. Sans règle, un agent tiers reste
    # inexpliqué.
    catalogue = recenser(reglages_pour(MACHINE), crontab_texte=texte)
    brut = releve.analyser(releve.lire(MACHINE / "releve"))
    verdicts = []
    for reglages in (reglages_pour(MACHINE), reglages_pour(MACHINE, regles=[])):
        regles = rg.lire_explications(reglages, None)["regles"]
        rapport = ecarts.comparer(catalogue, brut, regles)
        (docker,) = [e for e in rapport["ecarts"] if e["cle"] == "com.docker.helper"]
        verdicts.append(docker["explique"])
    assert verdicts == [True, False]


def test_r39_pulse__sources(texte):
    # reglages.py:70 : les sources recensées.
    seul = recenser(reglages_pour(MACHINE, sources=["crontab"]), crontab_texte=texte)
    autre = recenser(
        reglages_pour(MACHINE, sources=["launchagents"]), crontab_texte=texte
    )
    assert {d["categorie"] for d in seul["declencheurs"]} == {"crontab"}
    assert {d["categorie"] for d in autre["declencheurs"]} == {"launchagents"}


def test_r39_pulse__cout(tmp_path: Path):
    # couts.py:48 : les plafonds de coût. 0,77 dépensés par juriste le jour : 0,5 est dépassé.
    couts = importlib.import_module("empire_harnais.pulse.couts")
    hermes = m.arbre(tmp_path)
    comptes = []
    for plafond in (0.5, 1.0):
        reglages = m.reglages(
            tmp_path, hermes, cout={"plafonds": {"juriste": {"jour_usd": plafond}}}
        )
        collecte = couts.collecter(reglages, depuis=m.SEMAINE, jusqu_a=m.JUSQU_A)
        comptes.append(
            couts.depassements(collecte, m.EVENEMENTS, reglages, jusqu_a=m.JUSQU_A)
        )
    assert [len(c) for c in comptes] == [1, 0]
    assert comptes[0][0]["depense_usd"] == pytest.approx(0.77)


def test_r39_pulse__retours():
    # suivi.py:119 : le nombre minimal de retours avant la conversion en notification
    # (cinq retours « fiche »).
    suivi = importlib.import_module("empire_harnais.pulse.suivi")
    notif = {"retours_conversion_notification": 0.8}
    cinq = {"long_cours": notif, "pulse": {"retours": {"minimum": 5}}}
    six = {"long_cours": notif, "pulse": {"retours": {"minimum": 6}}}
    atteint = suivi.mesurer_retours(RETOURS, cinq, maintenant=MAINTENANT)
    manque = suivi.mesurer_retours(RETOURS, six, maintenant=MAINTENANT)
    assert atteint["fiche"]["vers_notification"] is True
    assert manque["fiche"]["vers_notification"] is False


def test_r39_long_cours__retours_conversion_notification():
    # suivi.py:118 : le taux d'approbation au-delà duquel un type passe en notification.
    suivi = importlib.import_module("empire_harnais.pulse.suivi")
    pulse = {"retours": {"minimum": 5, "hausse_semaines": 3}}
    verdicts = []
    for seuil in (0.8, 0.9, None):
        reglages = {
            "long_cours": {"retours_conversion_notification": seuil},
            "pulse": pulse,
        }
        mesures = suivi.mesurer_retours(RETOURS, reglages, maintenant=MAINTENANT)
        verdicts.append(mesures["fiche"]["vers_notification"])
    assert verdicts == [True, False, False]
