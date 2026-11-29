"""A2-8, aucune routine ne tourne deux fois : `doublons(decisions, existantes)` rend la liste des
doublons des décisions d'A2 (les tables des fichiers de `profils/default/routines/amadeus/`)
face au relevé des routines existantes (identifiant, nom, script, état), chacun nommé dans son
motif ; vide s'il n'y en a pas. Un nom se compare sans égard à la casse (cron.md:289). Un relais
(`amadeus/relais-<x>.py`) lance le script d'origine `<x>.py` : posé en « ajouter », il double
la routine existante qui porte ce script.
"""

from __future__ import annotations

import copy

import yaml

from .conftest import DONNEES, ROUTINES

EXISTANTES = yaml.safe_load(
    (DONNEES / "routines_default.yaml").read_text(encoding="utf-8")
)["routines"]


def _decisions() -> list[dict]:
    fichiers = sorted(ROUTINES.glob("*.yaml"))
    assert fichiers, f"aucun fichier de routine sous {ROUTINES}"
    return [yaml.safe_load(f.read_text(encoding="utf-8")) for f in fichiers]


def _ajout(decisions: list[dict], nom: str) -> dict:
    return next(
        d for d in decisions if d.get("decision") == "ajouter" and d.get("nom") == nom
    )


def _texte(doublons: list[str]) -> str:
    assert isinstance(doublons, list) and all(isinstance(d, str) for d in doublons)
    return "\n".join(doublons).lower()


def test_a2_8_le_releve_fige_porte_les_quinze_routines_de_default():
    """A2-8 : le relevé figé porte les 15 routines de default, dont 11 actives, avec
    identifiant, nom, script et état seulement."""
    assert len(EXISTANTES) == 15
    assert sum(r["etat"] == "actif" for r in EXISTANTES) == 11
    assert all(set(r) == {"id", "nom", "script", "etat"} for r in EXISTANTES)


def test_a2_8_les_decisions_d_a2_n_ont_aucun_doublon(routines):
    """A2-8 : la fonction rend une liste vide sur les fichiers d'A2."""
    assert routines.doublons(_decisions(), copy.deepcopy(EXISTANTES)) == []


def test_a2_8_un_nom_existant_repris_en_majuscules_est_nomme(routines):
    """A2-8, copie mutée 1 : un nom existant repris en majuscules."""
    decisions = _decisions()
    _ajout(decisions, "amadeus-suivi")["nom"] = "DIGEST MAILS NOTABLES"
    assert "digest mails notables" in _texte(routines.doublons(decisions, EXISTANTES))


def test_a2_8_un_script_existant_repris_est_nomme(routines):
    """A2-8, copie mutée 2 : un script existant repris."""
    decisions = _decisions()
    _ajout(decisions, "amadeus-vigie")["script"] = "mail_digest.py"
    assert "mail_digest.py" in _texte(routines.doublons(decisions, EXISTANTES))


def test_a2_8_un_relais_pose_en_ajouter_au_lieu_de_modifier_est_nomme(routines):
    """A2-8, copie mutée 3 : un relais posé en « ajouter » au lieu de « modifier » : la routine
    d'origine tournerait encore, et son script une seconde fois dans le relais."""
    decisions = [
        d
        for d in _decisions()
        if not (d.get("decision") == "modifier" and d.get("id") == "f723721da313")
    ]
    decisions.append(
        {
            "decision": "ajouter",
            "nom": "amadeus-relais-veille-des-couts",
            "schedule": "15 9 * * *",
            "script": "amadeus/relais-cost-watchdog.py",
            "no_agent": True,
            "deliver": "local",
            "failure_deliver": "discord",
            "reprendre": True,
        }
    )
    texte = _texte(routines.doublons(decisions, EXISTANTES))
    assert "cost-watchdog" in texte or "f723721da313" in texte


def test_a2_8_deux_routines_d_a2_qui_partagent_un_nom_ou_un_script_sont_nommees(
    routines,
):
    """A2-8 : deux routines d'A2 qui partagent un nom, ou un script."""
    decisions = _decisions()
    double = copy.deepcopy(_ajout(decisions, "amadeus-suivi"))
    double["script"] = "amadeus/un-autre-script.py"
    assert "amadeus-suivi" in _texte(
        routines.doublons(decisions + [double], EXISTANTES)
    )
    decisions = _decisions()
    matin = _ajout(decisions, "amadeus-briefing-matin")["script"]
    _ajout(decisions, "amadeus-briefing-soir")["script"] = matin
    assert matin.lower() in _texte(routines.doublons(decisions, EXISTANTES))


def test_a2_8_une_routine_existante_qui_recoit_deux_decisions_est_nommee(routines):
    """A2-8 : une routine existante qui reçoit deux décisions."""
    decisions = _decisions()
    relais = next(d for d in decisions if d.get("id") == "682ae95e647c")
    decisions.append(copy.deepcopy(relais))
    assert "682ae95e647c" in _texte(routines.doublons(decisions, EXISTANTES))
