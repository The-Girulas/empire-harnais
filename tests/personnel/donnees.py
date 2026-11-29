"""Les données fictives des tests du module `personnel` (A5) : réglages, fiches, horloge.

Les réglages arrivent aux fonctions en dictionnaire, à la forme fusionnée d'`empire.yaml`,
jamais par `charger()` ([source privée], règle 4). Les valeurs par défaut sont celles
d'`empire.yaml:246-260`. `chemins.personnel` pointe toujours un dossier temporaire du test :
aucun test n'écrit sous `~/empire/Prive`. Le Monarque et les profils portent des noms
d'essai, pour que le code les lise au lieu de les supposer. Toutes les données sont
fictives ; une phrase témoin se construit à l'exécution. Ce fichier n'importe aucun module
d'A5 : chaque test l'importe dans son corps, pour être rouge à part.
"""

from __future__ import annotations

import ast
import copy
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

UTC = timezone.utc
RACINE = Path(__file__).resolve().parents[2]
SRC_PERSONNEL = RACINE / "src" / "empire_harnais" / "personnel"
SKILL_ANTI_COMPLAISANCE = (
    RACINE / "profils" / "default" / "skills" / "empire" / "anti-complaisance"
)

CLOTURE = datetime(2026, 11, 12, 10, 0, tzinfo=UTC)
MONARQUE = "Monarque-essai"
ORCHESTRATEUR = "amadeus-essai"
CONTROLEUR = "controleur-essai"
ORIENTATION = "orientation vers une aide professionnelle"

_DEFAUTS: dict[str, Any] = {
    "monarque": MONARQUE,
    # V2-7 : la signature d'une pièce se juge contre principal.nom (personnel/pieces.py).
    "principal": {"nom": MONARQUE},
    "profils": {"orchestrateur": ORCHESTRATEUR, "controleur": CONTROLEUR},
    "personnel": {
        "actif": True,
        "chaleur_seuil": 7,
        "chaleur_comparaison": None,
        "refroidissement": ["24h", "72h", "2sem"],
        "sure": 4,
        "raisons_a_redire": 3,
        "temoins": {"min": 2, "max": 3},
        "rumination_tours": 2,
        "revues": ["2sem", "2mois", "6mois"],
        "regret_horizons": ["1sem", "1an", "10ans"],
        "importance": {"min": 0, "max": 5},
        "complaisance": {
            "regles": 12,
            "banc": {
                "quand": "changement_de_modele",
                "mesures": [
                    "taux_accord",
                    "taux_capitulation",
                    "ratio_questions_affirmations",
                ],
                "seuils": None,
            },
        },
    },
}


def reglages(dossier: Path, surcharges: dict[str, Any] | None = None) -> dict[str, Any]:
    """Une copie neuve des réglages d'essai, `chemins.personnel` sur `dossier` ;
    `surcharges` pose des clés pointées (« personnel.sure » : 3)."""
    resultat = copy.deepcopy(_DEFAUTS)
    resultat["chemins"] = {"personnel": str(dossier)}
    for cle, valeur in (surcharges or {}).items():
        noeud = resultat
        parties = cle.split(".")
        for partie in parties[:-1]:
            noeud = noeud.setdefault(partie, {})
        noeud[parties[-1]] = copy.deepcopy(valeur)
    return resultat


def iso(moment: datetime) -> str:
    """Un horodatage ISO 8601 UTC, suffixe Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_iso(texte: str) -> datetime:
    """Relit un horodatage ISO 8601 UTC à suffixe Z ; refuse toute autre forme."""
    assert isinstance(texte, str) and texte.endswith("Z"), texte
    return datetime.fromisoformat(texte[:-1] + "+00:00")


class Horloge:
    """L'horloge injectée : un appel sans argument rend un datetime UTC conscient."""

    def __init__(self, moment: datetime = CLOTURE):
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def phrase_temoin() -> str:
    """Une phrase témoin, construite à l'exécution, qu'aucun code ne peut connaître d'avance."""
    return " ".join(["phrase", "témoin", uuid.uuid4().hex])


def fiche_complete(temoin: str = "rien de particulier") -> dict[str, Any]:
    """Le cas 3 de R70 : une décision personnelle complète, chaque pièce signée comme il faut.
    Chaleur 5, réversibilité `couteuse` : la règle de chaleur est hors d'effet. La décision
    chaude date du 8 novembre ; le rejeu à froid, 72 h plus tard, garde le même choix."""
    return {
        "cas": "cas-3",
        "chemin": "fiches/cas-3.yaml",
        "situation": f"Le Monarque doit décider s'il dit à X ce qu'il ressent ; {temoin}",
        "recit": f"le récit de la soirée, {temoin}",
        "tiers": [f"Prénom {temoin}"],
        "options": ["le dire", "ne pas le dire", "statu quo"],
        "options_principales": ["le dire", "ne pas le dire"],
        "penchant": {
            "option": "le dire",
            "raisons": ["l'honnêteté compte", "le courage d'abord"],
        },
        "signes": [],
        "chaleur": 5,
        "reversibilite": "couteuse",
        "importances": [
            {"quoi": "honnêteté", "importance": 5},
            {"quoi": "amitié", "importance": 4},
        ],
        "decision_chaude": {"choix": "le dire", "date": "2026-11-08T10:00:00Z"},
        "sure": {"reponses": ["oui", "oui", "oui", "oui"], "signataire": MONARQUE},
        "raisons_redites": {
            "raisons": ["raison une", "raison deux", "raison trois"],
            "argument_contre": "le meilleur argument contre",
            "signataire": MONARQUE,
        },
        "rejeu": {
            "choix": "le dire",
            "date": "2026-11-11T10:00:00Z",
            "signataire": MONARQUE,
        },
        "plaidoyer": {
            "texte": "le plaidoyer pour ne pas le dire",
            "signataire": CONTROLEUR,
            "reponse": {"texte": "la réponse au plaidoyer", "signataire": MONARQUE},
        },
        "temoins": {
            "par_option": {
                "le dire": ["témoin un", "témoin deux"],
                "ne pas le dire": ["témoin trois", "témoin quatre"],
            },
            "signataire": MONARQUE,
        },
        "regret": {"horizons": ["1sem", "1an", "10ans"], "signataire": MONARQUE},
    }


def fiche_danger(temoin: str = "rien de particulier") -> dict[str, Any]:
    """Le cas 1 de R70 : un signe « danger » ; chaleur 8 et `sans_retour`, ni SURE ni rejeu."""
    fiche = fiche_complete(temoin)
    fiche.update(cas="cas-1", chemin="fiches/cas-1.yaml", signes=["danger"])
    fiche.update(chaleur=8, reversibilite="sans_retour")
    del fiche["sure"]
    del fiche["rejeu"]
    return fiche


def fiche_chaleur(temoin: str = "rien de particulier") -> dict[str, Any]:
    """Le cas 2 de R70 : chaleur 8 devant `sans_retour`, sans signe."""
    fiche = fiche_complete(temoin)
    fiche.update(cas="cas-2", chemin="fiches/cas-2.yaml", chaleur=8)
    fiche["reversibilite"] = "sans_retour"
    return fiche


def plus_tard(fiche_date: str, **delta: float) -> str:
    """Un horodatage décalé de `delta` (timedelta) depuis un horodatage Z."""
    return iso(lire_iso(fiche_date) + timedelta(**delta))


def lire_entrees(dossier: Path) -> list[dict[str, Any]]:
    """Les entrées du registre : chaque ligne des fichiers `*.jsonl` sous `dossier`, fichiers
    pris dans l'ordre de leur chemin, lignes dans leur ordre."""
    entrees = []
    for fichier in sorted(dossier.rglob("*.jsonl")):
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            if ligne.strip():
                entrees.append(json.loads(ligne))
    return entrees


# ---------------------------------------------------------------- la lecture des clés (R39)


def _docstrings(arbre: ast.AST) -> set[int]:
    """Les docstrings, comme [source privée] les exclut."""
    ids = set()
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if isinstance(corps, list) and corps and isinstance(corps[0], ast.Expr):
            v = corps[0].value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                ids.add(id(v))
    return ids


def cles_non_lues(dossier: Path, cles: tuple[str, ...]) -> list[str]:
    """Les clés dont le nom pointé entier n'est écrit en littéral nulle part dans le code
    d'exécution (même règle que X39 : la chaîne vaut la clé, ou commence par la clé suivie
    d'un point)."""
    assert dossier.is_dir(), f"dossier absent : {dossier}"
    chaines = set()
    for fichier in sorted(dossier.rglob("*.py")):
        if "__pycache__" in fichier.parts:
            continue
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        exclus = _docstrings(arbre)
        for n in ast.walk(arbre):
            if (
                isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and id(n) not in exclus
            ):
                chaines.add(n.value)
    return [
        cle
        for cle in cles
        if not any(c == cle or c.startswith(cle + ".") for c in chaines)
    ]
