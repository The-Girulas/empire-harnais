"""Données d'essai des registres : un registre, un livrable, une fiche de problème close valide.

Les essais partent d'une copie valide et en retirent ou faussent un seul élément. Aucun
simulacre : les fichiers sont réels (dans `tmp_path`), les processus aussi.
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

ENTETE_REGISTRE = """---
registre: essais
redacteur: default
relecture: hebdomadaire
lecteurs: [tous]
---

# Le registre des essais

Aucune entrée.
"""

ENTETE_LIVRABLE = """---
titre: Un livrable d'essai
redacteur: chasseur
---

Version 1.
"""

# Variables qu'un processus enfant ne doit pas hériter : elles changeraient l'auteur détecté
# ou le fichier de réglages lu.
VARIABLES_NEUTRALISEES = (
    "HERMES_HOME",
    "HERMES_PROFILE",
    "HERMES_PROFILE_NAME",
    "EMPIRE_CONFIG",
)


@pytest.fixture(autouse=True)
def _isoler(tmp_path, monkeypatch):
    """Chaque essai tourne dans un dossier vide, sans empire.yaml ni profil Hermes hérité."""
    for nom in VARIABLES_NEUTRALISEES:
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def registre(tmp_path) -> Path:
    chemin = tmp_path / "Registres" / "essais.md"
    chemin.parent.mkdir()
    chemin.write_text(ENTETE_REGISTRE, encoding="utf-8")
    return chemin


@pytest.fixture
def livrable(tmp_path) -> Path:
    chemin = tmp_path / "livrable.md"
    chemin.write_text(ENTETE_LIVRABLE, encoding="utf-8")
    return chemin


def env_enfant() -> dict[str, str]:
    """L'environnement d'un processus enfant réel, sans profil Hermes ni réglages hérités."""
    env = {k: v for k, v in os.environ.items() if k not in VARIABLES_NEUTRALISEES}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def lancer(args: list[str], cwd: Path, **kw) -> subprocess.Popen:
    """Lance un vrai processus Python de l'environnement des tests."""
    return subprocess.Popen(
        [sys.executable, *args],
        cwd=cwd,
        env=env_enfant(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **kw,
    )


def fiche_close() -> dict:
    """Une fiche de problème close et complète : cause traitée, cas semblables, efficacité."""
    return {
        "id": "P-2026-10-28-01",
        "titre": "Un module ne chargeait plus après la mise à jour",
        "statut": "close",
        "ouverte_le": date(2026, 10, 28),
        "ouverte_par": "default",
        "ecart": "La routine de midi a tourné sans ses outils.",
        "attenuation": [
            {
                "action": "Réinstaller les paquets perdus aux mêmes versions.",
                "date": date(2026, 10, 28),
            }
        ],
        "causes": [
            {
                "id": "C1",
                "enonce": "Les paquets du module ne sont déclarés nulle part.",
                "preuve": "journal de la mise à jour, 11 h 48",
            }
        ],
        "cas_semblables": {
            "ou": "chaque module maison de chaque profil",
            "trouves": [
                {"cas": "un second module sans déclaration", "sort": "corrigé par K1"}
            ],
        },
        "corrections": [
            {
                "id": "K1",
                "traite": ["C1"],
                "niveau": "regle",
                "objet": "le manifeste versionné du module",
                "description": "Déclarer les paquets dans le manifeste du module.",
                "preuve": "commit abc1234",
                "date": date(2026, 10, 29),
            }
        ],
        "efficacite": {
            "constatee": True,
            "constatee_le": date(2026, 11, 2),
            "observation": "Deux reconstructions de l'environnement sans perte.",
            "preuve": "relevé du 2 novembre",
        },
        "close_le": date(2026, 11, 2),
        "close_par": "default",
    }


def fiche_ouverte() -> dict:
    """Une fiche ouverte : l'écart et la contention, rien d'autre d'exigé."""
    return {
        "id": "P-2026-10-28-02",
        "titre": "Un relevé manquait au briefing",
        "statut": "ouverte",
        "ouverte_le": date(2026, 10, 28),
        "ouverte_par": "default",
        "ecart": "Le briefing du soir est parti sans le relevé.",
    }


def copie(fiche: dict) -> dict:
    return copy.deepcopy(fiche)


def ecrire_fiche(dossier: Path, fiche: dict, nom: str = "fiche.md") -> Path:
    """Écrit une fiche autonome : Markdown à frontmatter YAML."""
    tete = {"fiche": "probleme", **fiche}
    texte = "---\n" + yaml.safe_dump(tete, allow_unicode=True, sort_keys=False)
    chemin = dossier / nom
    chemin.write_text(texte + "---\n\nNotes libres.\n", encoding="utf-8")
    return chemin


def registre_problemes(fiches: list[dict], nom: str = "problemes") -> str:
    """Le texte d'un registre des problèmes : une entrée par fiche (titre ## et bloc YAML)."""
    morceaux = [
        "---",
        f"registre: {nom}",
        "redacteur: default",
        "relecture: hebdomadaire",
        "lecteurs: [tous]",
        "---",
        "",
        "# Le registre des problèmes",
        "",
    ]
    for fiche in fiches:
        bloc = yaml.safe_dump(fiche, allow_unicode=True, sort_keys=False)
        morceaux += [
            f"## {fiche['id']} · {fiche['titre']}",
            "",
            "```yaml",
            bloc + "```",
            "",
        ]
    return "\n".join(morceaux)
