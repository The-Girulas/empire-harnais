"""Le montage des tests du paquet K (le mode crise et ses écrits).

Les réglages arrivent aux fonctions en dictionnaire, à la forme fusionnée d'`empire.yaml`,
jamais par `charger()`. Les clés `crise` de référence recopient celles de l'`empire.yaml` du
harnais (la section « la crise ») ; les clés neuves du paquet en sont absentes, pour que le
code tienne leur défaut. Ce fichier n'importe aucun module du paquet : chaque test l'importe
dans son corps, par `crise(nom)`, pour être rouge à part.
"""

from __future__ import annotations

import copy
import importlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

UTC = timezone.utc
T0 = datetime(2027, 3, 1, 9, 0, 0, tzinfo=UTC)

REFERENCE_CRISE: dict[str, Any] = {
    "modes": ["veille", "vigilance", "alerte", "crise", "crise_majeure"],
    "allume": {
        "vigilance": ["veilleur", "main_courante", "previens_moi_si"],
        "alerte": [
            "cellule_reduite",
            "cheffe_cellule",
            "point_situation",
            "declaration_attente",
            "calculateur_echeances",
        ],
        "crise": ["cellule_complete", "rythme", "journal_decisions", "voix_unique"],
        "crise_majeure": [
            "cellule_reflexion_continue",
            "releves",
            "liaisons_exterieures",
        ],
    },
    "seuils_outils": {"documents": 2, "cycle_huit_temps": 3, "cellule_reflexion": 3},
    "mode2_analyse": "1h",
    "horloges": {"rgpd": ["72h"], "nis2": ["24h", "72h", "1mois"]},
    "periode": {
        "debut": {"min": "1h", "max": "4h"},
        "stable": {"min": "12h", "max": "24h"},
        "max": "24h",
        "juridique_personnel_par_jour": {"min": 1, "max": 2},
    },
    "cycle_temps": 8,
    "documents": [
        "main_courante",
        "tableau_situation",
        "journal_decisions",
        "suivi_actions",
    ],
    "reflexion": {"questions": 4, "explications_alternatives_min": 1},
    "options_min": 2,
    "jesip": {"temps": 5, "controles": 5},
    "pause": {"reflexion": "10s", "pour": "10min"},
    "adjoint_au_dela": 5,
    "releve_chef": "4h",
    "fatigue": {"min": "17h", "max": "19h"},
    "retex": {"chaud": {"min": "24h", "max": "72h"}, "froid": "30j"},
    "exercice": {
        "cadence": "trimestrielle",
        "objectifs": {"min": 3, "max": 4},
        "duree_min": "3h",
        "observateurs_passifs_max": 2,
    },
}

TEMPS = (
    "point_situation",
    "previens_moi_si",
    "objectifs",
    "options",
    "decision",
    "taches",
    "execution",
    "revue",
)

CRITERES_SORTIE = (
    "objectifs_ou_stable",
    "previens_moi_si_clos",
    "reste_confie",
    "communication_close",
    "preuves_conservees",
    "main_courante_close",
    "retex_date",
)


def crise(nom: str):
    """Le module `empire_harnais.crise.<nom>`, importé à l'appel."""
    return importlib.import_module(f"empire_harnais.crise.{nom}")


def poser(reglages: dict, cle: str, valeur: Any) -> dict:
    """Pose une clé pointée dans une copie neuve des réglages."""
    neuf = copy.deepcopy(reglages)
    noeud = neuf
    parts = cle.split(".")
    for part in parts[:-1]:
        noeud = noeud.setdefault(part, {})
    noeud[parts[-1]] = valeur
    return neuf


def reglages_pour(racine: Path, **surcharges: Any) -> dict:
    """Réglages de référence, chemins sous `racine` ; `surcharges` : clé pointée, deux
    soulignés pour un point (`crise__options_min=3`)."""
    (racine / "Empire").mkdir(parents=True, exist_ok=True)
    reglages: dict[str, Any] = {
        "chemins": {
            "empire": str(racine / "Empire"),
            "flux": str(racine / "Empire" / "Flux"),
            "personnel": str(racine / "Prive"),
            "banc_cache": str(racine / "Banc-secret"),
            "hermes": str(racine / "hermes"),
        },
        "crise": copy.deepcopy(REFERENCE_CRISE),
    }
    for cle, valeur in surcharges.items():
        reglages = poser(reglages, cle.replace("__", "."), valeur)
    return reglages


class Horloge:
    """Une horloge fixe qu'on avance à la main."""

    def __init__(self, depart: datetime = T0):
        self.moment = depart

    def __call__(self) -> datetime:
        return self.moment

    def avancer(self, **delta: float) -> "Horloge":
        self.moment = self.moment + timedelta(**delta)
        return self


def z(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def dossier_crise(reglages: dict) -> Path:
    return Path(reglages["chemins"]["empire"]) / "Crise"


def lignes_flux(reglages: dict) -> list[dict]:
    """Chaque événement du flux, fichier par fichier, dans l'ordre des noms."""
    dossier = Path(reglages["chemins"]["flux"])
    lignes: list[dict] = []
    if not dossier.is_dir():
        return lignes
    for fichier in sorted(dossier.glob("*.jsonl")):
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                lignes.append(json.loads(ligne))
    return lignes


def releve(racine: Path) -> dict[str, bytes]:
    """Chaque fichier sous `racine` et son contenu."""
    etat: dict[str, bytes] = {}
    for dossier, _, fichiers in os.walk(racine):
        for nom in fichiers:
            chemin = Path(dossier) / nom
            etat[str(chemin.relative_to(racine))] = chemin.read_bytes()
    return etat


def declarer(
    reglages: dict, horloge: Horloge, mode: str = "alerte", **champs: Any
) -> dict:
    """Une déclaration valide par défaut, que `champs` change."""
    valeurs: dict[str, Any] = {
        "auteur": "orchestrateur",
        "chef_cellule": "orchestrateur",
        "objectifs": ["contenir", "comprendre"],
        "declencheurs": {
            "vigilance": ["signal_faible"],
            "alerte": ["visible_exterieur"],
            "crise": ["enjeux_depassent"],
            "crise_majeure": ["plusieurs_domaines"],
        }.get(mode, ["signal_faible"]),
    }
    valeurs.update(champs)
    return crise("registre").declarer(
        mode, reglages=reglages, horloge=horloge, **valeurs
    )


def temps_complets() -> dict[str, str]:
    return {t: f"le temps {t}, tenu" for t in TEMPS}


def reflexion_complete() -> dict[str, Any]:
    return {
        "questions": [
            "une fuite réelle, limitée",
            "le piège : parler trop tôt",
            "un acteur inhabituel : un journaliste",
            "deux initiatives : isoler, préparer l'attente",
        ],
        "alternatives": ["une fausse alerte d'un tiers"],
        "echec_entier": "la preuve détruite par un nettoyage hâtif",
    }


def decision_complete(**champs: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "decision": "isoler le serveur",
        "raison": "contenir sans effacer",
        "action": "couper le réseau du serveur",
        "heure": "2027-03-01T10:00:00Z",
        "options_ecartees": ["effacer les journaux"],
        "reversibilite": "réversible",
        "rouvrirait": "une preuve d'absence de fuite",
        "revue": "2027-03-01T12:00:00Z",
    }
    d.update(champs)
    return d


# ------------------------------------------------------------------ les écrits modèles

LISTE_OK = """# Liste d'urgence : fuite de données chez un client

## Déclencheurs
- Un client signale des données personnelles exposées.

## Horloges
- rgpd : 72h depuis la prise de connaissance (RGPD, article 33)

## Premiers gestes
1. Isoler sans effacer.
2. Préparer la déclaration d'attente.

## Branches
### Branche A : la fuite est confirmée
Déclencheur : la preuve d'une exposition.
Heure limite : H+48h
Action préparée : notifier l'autorité de contrôle.

### Branche B : fausse alerte
Déclencheur : aucune donnée exposée.
Heure limite : H+24h
Action préparée : clore et consigner.

## Déclaration d'attente
Nous examinons un signalement et reviendrons vers vous sous 24 heures.

## Contacts
- L'autorité de contrôle.

## Rôles
Décideur : le principal
Cheffe de cellule : l'orchestrateur
"""

MARCHE_OK = """# Marche manuelle

## Quand l'appliquer
Hermes ou les comptes du principal sont compromis.

## Sans Hermes
Tout se fait sur papier, depuis la copie hors ligne.

## Contacts hors ligne
La copie imprimée des contacts.

## Étapes
1. Couper les accès.
2. Prévenir par téléphone.
3. Consigner à la main, heure par heure.

## Retour à la normale
Après vérification des accès, par une déclaration écrite.
"""

SCENARIO_OK = """# Exercice : la fuite chez un client

## Objectifs
1. Déclarer l'alerte dans l'heure.
2. Tenir l'horloge de 72 heures.
3. Clore une période en huit temps.

## Durée
Durée : 3h

## Rôles
Décideur : le principal
Observateurs : obs1, obs2

## Injects
- T+0min : le signalement arrive.
- T+30min : un journaliste appelle.
- T+2h : la preuve tombe.

## Liste d'urgence jouée
liste-urgence-fuite-client.md

## Ce que l'exercice éprouve
- La déclaration et la redescente.
- L'horloge et son calculateur.
- Une période et la note de la cellule de réflexion.
- La main courante tirée du flux.
- Le mode dégradé.

## Mesures
- Délai de déclaration : moins d'une heure.
- Échéance affichée : juste à la minute.
- Note de réflexion : une par période.

## Preuves attendues
La main courante, le tableau de situation, le journal des décisions, le retour d'expérience.
"""

RETEX_OK = """# Retour d'expérience

## À chaud
Délai : 48h

## À froid
Délai : 30j

## Sans blâme
On juge le système, jamais les personnes.

## Ce qui a marché
La déclaration, tôt.

## Ce qui a manqué
La relève du chef de cellule.

## Changements datés
- 2027-04-01 : ajouter une branche à la liste (responsable : orchestrateur)

## Pièces
La main courante, le tableau de situation, le journal des décisions.
"""

SECOND_CANAL_OK = """# Second canal

Décision : aucun second canal ; la marche manuelle et la copie hors ligne le remplacent.
Source : décision du principal, datée.
"""

CONTACTS_OK = """# Contacts

- L'autorité de contrôle : son site.
"""

# Les titres de section que chaque contrôle exige (K-11), repris par les gabarits (K-10).
TITRES = {
    "liste_urgence": (
        "Déclencheurs",
        "Horloges",
        "Premiers gestes",
        "Branches",
        "Déclaration d'attente",
        "Contacts",
        "Rôles",
    ),
    "marche_manuelle": (
        "Quand l'appliquer",
        "Sans Hermes",
        "Contacts hors ligne",
        "Étapes",
        "Retour à la normale",
    ),
    "scenario_exercice": (
        "Objectifs",
        "Durée",
        "Rôles",
        "Injects",
        "Liste d'urgence jouée",
        "Ce que l'exercice éprouve",
        "Mesures",
        "Preuves attendues",
    ),
    "retex": (
        "À chaud",
        "À froid",
        "Sans blâme",
        "Ce qui a marché",
        "Ce qui a manqué",
        "Changements datés",
        "Pièces",
    ),
}


def sans_section(texte: str, titre: str) -> str:
    """Le texte sans la section `## titre` (son titre et son corps)."""
    sortie: list[str] = []
    saute = False
    for ligne in texte.splitlines(keepends=True):
        if ligne.startswith("## "):
            saute = ligne[3:].strip() == titre
        if not saute:
            sortie.append(ligne)
    return "".join(sortie)


def dossier_ecrits(racine: Path, horloge: Horloge) -> Path:
    """Un dossier d'écrits d'instance qui tient (K-11), copie hors ligne comprise."""
    dossier = racine / "ecrits"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "liste-urgence-fuite-client.md").write_text(LISTE_OK, encoding="utf-8")
    (dossier / "marche-manuelle.md").write_text(MARCHE_OK, encoding="utf-8")
    (dossier / "scenario-exercice.md").write_text(SCENARIO_OK, encoding="utf-8")
    (dossier / "grille-retex.md").write_text(RETEX_OK, encoding="utf-8")
    (dossier / "second-canal.md").write_text(SECOND_CANAL_OK, encoding="utf-8")
    (dossier / "contacts.md").write_text(CONTACTS_OK, encoding="utf-8")
    sources = [
        dossier / "liste-urgence-fuite-client.md",
        dossier / "marche-manuelle.md",
        dossier / "contacts.md",
    ]
    crise("ecrits").faire_copie(sources, dossier / "copie-hors-ligne", horloge=horloge)
    return dossier
