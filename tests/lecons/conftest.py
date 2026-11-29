"""Données d'essai des leçons (A8, part 1) : un registre des leçons, des réglages complets.

Critères : [source privée] de la campagne, A8-1 à A8-5. Les réglages passent
par un dictionnaire (règle 4 des règles communes de la vague A), ou, pour la commande, par un
fichier `--config` écrit dans `tmp_path`. Chaque essai tourne dans un dossier vide, sans
empire.yaml ni profil Hermes hérité. Aucun simulacre : les fichiers sont réels.

Le module `empire_harnais.lecons` s'importe à l'appel (`lecons()`) : tant qu'il manque, chaque
essai échoue seul, sans bloquer la collecte des autres dossiers.
"""

from __future__ import annotations

import copy
import hashlib
import importlib
from pathlib import Path
from typing import Any

import pytest
import yaml

RACINE = Path(__file__).resolve().parents[2]
MODULE = RACINE / "src" / "empire_harnais" / "lecons"
GABARIT = (
    RACINE / "src" / "empire_harnais" / "registres" / "gabarits" / "entree-lecon.md"
)
DOC = RACINE / "docs" / "lecons.md"

# Les verdicts de l'exemple du harnais (empire.yaml:380), repris par A8-5.
VERDICTS = ["aide", "nui", "sans_effet", "confondu"]
PAS_DE_LECON = "pas de leçon"
CHAMPS = ("id", "mission", "lecon", "verdict", "preuve")

VARIABLES_NEUTRALISEES = (
    "HERMES_HOME",
    "HERMES_PROFILE",
    "HERMES_PROFILE_NAME",
    "EMPIRE_CONFIG",
)


@pytest.fixture(autouse=True)
def _isoler(tmp_path, monkeypatch):
    """Chaque essai tourne dans un dossier vide, sans réglages ni profil Hermes hérités."""
    for nom in VARIABLES_NEUTRALISEES:
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.chdir(tmp_path)


def lecons():
    """Le module sous essai, importé à l'appel."""
    return importlib.import_module("empire_harnais.lecons")


def reglages(max_par_mission: int = 1, verdicts: list[str] | None = None) -> dict:
    """Des réglages complets pour les deux clés de R39 d'A8."""
    return {
        "lecons": {
            "max_par_mission": max_par_mission,
            "verdicts": list(VERDICTS if verdicts is None else verdicts),
        }
    }


def manques(texte: str, r: dict) -> list[str]:
    """Les manques que rend la fonction, chacun en texte."""
    return [str(m) for m in lecons().verifier_texte(texte, r)]


def lecon(ident: str, mission: str = "mission-alpha", **champs: Any) -> dict:
    """Une leçon conforme : les cinq champs d'A8-1, remplis."""
    entree = {
        "id": ident,
        "mission": mission,
        "lecon": "Écrire les tests avant le code.",
        "verdict": "aide",
        "preuve": "le rapport du soldat et la commande rejouée",
    }
    entree.update(champs)
    return entree


def sans_lecon(ident: str, mission: str = "mission-alpha") -> dict:
    """L'entrée « pas de leçon » d'une mission : ni verdict ni preuve."""
    return {"id": ident, "mission": mission, "lecon": PAS_DE_LECON}


def fautive(champ: str, genre: str, ident: str = "L-faute") -> dict:
    """Une leçon conforme dont un seul champ manque, est vide, ou sort de la liste."""
    entree = lecon(ident)
    if genre == "absent":
        del entree[champ]
    elif genre == "vide":
        entree[champ] = ""
    elif genre == "hors_liste":
        entree[champ] = "utile"
    elif genre == "casse":
        entree[champ] = "Aide"  # comparaison exacte : « aide » seul est dans la liste
    else:
        raise ValueError(genre)
    return entree


# A8-2 : chaque manque d'une leçon, (champ, genre).
MANQUES = [
    ("verdict", "absent"),
    ("verdict", "vide"),
    ("verdict", "hors_liste"),
    ("verdict", "casse"),
    ("preuve", "absent"),
    ("preuve", "vide"),
    ("mission", "absent"),
    ("mission", "vide"),
    ("lecon", "absent"),
    ("lecon", "vide"),
]
IDS_MANQUES = [f"{c}-{g}" for c, g in MANQUES]


def registre_lecons(entrees: list[dict], nom: str = "lecons") -> str:
    """Le texte d'un registre des leçons : en-tête de INTERFACES § 5, une entrée par leçon."""
    morceaux = [
        "---",
        f"registre: {nom}",
        "redacteur: default",
        "relecture: hebdomadaire",
        "lecteurs: [tous]",
        "---",
        "",
        "# Le registre des leçons",
        "",
    ]
    for entree in entrees:
        bloc = yaml.safe_dump(entree, allow_unicode=True, sort_keys=False)
        morceaux += [
            f"## {entree.get('id', 'sans-id')} · Une leçon",
            "",
            "```yaml",
            bloc + "```",
            "",
        ]
    return "\n".join(morceaux)


def fichier_reglages(dossier: Path, valeurs: dict | None) -> Path:
    """Un empire.yaml d'essai pour `--config` : la seule table `lecons`, ou rien."""
    chemin = dossier / "reglages.yaml"
    donnees = {} if valeurs is None else {"lecons": valeurs}
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


def empreinte(chemin: Path) -> str | None:
    """SHA-256 des octets du fichier (celui de `shasum -a 256`) ; None s'il est absent."""
    return hashlib.sha256(chemin.read_bytes()).hexdigest() if chemin.exists() else None


def copie(entree: dict) -> dict:
    return copy.deepcopy(entree)
