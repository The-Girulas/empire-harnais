"""Les montages des tests d'acceptation de la voie légère des citations (J3, C5 ; R48).

Écrits par l'auteur neuf des tests, avant le code. Le soldat ne les récrit pas : la
spécification est `[source privée]`, critères C5-1 à C5-11.

Chaque registre, chaque source et chaque `empire.yaml` est bâti dans un dossier temporaire.
Rien n'est lu sur la machine. Le module s'importe dans chaque test : tant qu'il manque, chaque
test échoue pour sa vraie cause. La commande se lance par `register(subparsers)` du module,
comme `empire citations verifier` le fera après l'intégration (`src/empire_harnais/cli.py`).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
from typing import Any

import yaml

RACINE_DEPOT = Path(__file__).resolve().parents[2]
MODULE = RACINE_DEPOT / "src" / "empire_harnais" / "citations"
DOC = RACINE_DEPOT / "docs" / "citations.md"
TESTS = Path(__file__).resolve().parent

RAISONS = (
    "entree_illisible",
    "sans_fait",
    "sans_source",
    "sans_citation",
    "citation_courte",
    "source_distante",
    "source_interdite",
    "source_hors_racine",
    "source_cachee",
    "source_registre",
    "source_introuvable",
    "source_illisible",
    "citation_absente",
)

# ---------------------------------------------------------------- les sources

CHAUDIERE = (
    "# La chaudière\n\n"
    "La chaudière de l’appartement a été révisée le 3 octobre 2026 par\n"
    "l’entreprise Durand Chauffage.\n\n"
    "Le prochain entretien est prévu en octobre 2027.\n"
)
NBSP = chr(0x00A0)  # l'espace insécable
NNBSP = chr(0x202F)  # l'espace fine insécable
LOYER = f"Le loyer passe à 812{NBSP}euros au 1er{NBSP}janvier 2027.\n"

CITATION_CHAUDIERE = "a été révisée le 3 octobre 2026 par l’entreprise Durand Chauffage"
CITATION_ENTRETIEN = "Le prochain entretien est prévu en octobre 2027."
CITATION_LOYER = "Le loyer passe à 812 euros au 1er janvier 2027."
CITATION_ABSENTE = "La chaudière a été remplacée le 3 octobre 2026"


# ---------------------------------------------------------------- le module et la commande


def module() -> Any:
    """Le paquet `empire_harnais.citations` ; l'importer ici fait échouer chaque test pour sa
    vraie cause tant qu'il manque."""
    return importlib.import_module("empire_harnais.citations")


def module_cli() -> Any:
    return importlib.import_module("empire_harnais.citations.cli")


def analyseur() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    module_cli().register(sub)
    return parser


def lancer(*argv: str) -> int:
    """`empire citations <argv>` : le code de sortie."""
    args = analyseur().parse_args(["citations", *argv])
    return int(args.func(args) or 0)


def lancer_json(capsys: Any, *argv: str) -> tuple[int, Any]:
    """La commande avec `--json` : le code et le seul document JSON de la sortie standard."""
    capsys.readouterr()
    code = lancer(*argv, "--json")
    return code, json.loads(capsys.readouterr().out)


def verifier(registre: Path, **options: Any) -> dict[str, Any]:
    """`citations.verifier(registre, ...)`, le chemin passé en texte."""
    return module().verifier(str(registre), **options)


# ---------------------------------------------------------------- l'écriture des montages


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


ENTETE = (
    "---\n"
    "registre: faits\n"
    "redacteur: default\n"
    "relecture: hebdomadaire\n"
    "lecteurs: [tous]\n"
    "---\n\n"
    "# Les faits de la vie courante\n\n"
)


def fait(ident: str, source: Any, citation: Any, texte: Any = None) -> dict[str, Any]:
    """Un fait complet : `id`, `fait`, `source`, `citation`."""
    return {
        "id": ident,
        "fait": texte if texte is not None else f"Le fait {ident}.",
        "source": source,
        "citation": citation,
    }


def sans(donnees: dict[str, Any], *champs: str) -> dict[str, Any]:
    return {k: v for k, v in donnees.items() if k not in champs}


def registre(
    chemin: Path,
    entrees: list[Any],
    *,
    entete: bool = True,
) -> Path:
    """Un registre de faits. Chaque entrée est une table (titre tiré de son `id`), ou un couple
    `(titre, table ou texte brut du bloc YAML)`."""
    morceaux = [ENTETE if entete else "# Des faits sans en-tête\n\n"]
    for entree in entrees:
        if isinstance(entree, tuple):
            titre, corps = entree
        else:
            titre, corps = f"{entree['id']} · Un fait de la vie courante", entree
        bloc = (
            corps
            if isinstance(corps, str)
            else yaml.safe_dump(corps, allow_unicode=True, sort_keys=False)
        )
        morceaux.append(f"## {titre}\n\n```yaml\n{bloc}```\n\nTexte libre.\n\n")
    return ecrire(chemin, "".join(morceaux))


def sources(dossier: Path) -> None:
    """Les deux sources du lot, sous `<dossier>/sources/`."""
    ecrire(dossier / "sources" / "chaudiere.md", CHAUDIERE)
    ecrire(dossier / "sources" / "loyer.md", LOYER)


def lot_vert(dossier: Path) -> Path:
    """Un registre de trois faits sourcés, chacun vérifiable : `<dossier>/faits.md`."""
    sources(dossier)
    return registre(
        dossier / "faits.md",
        [
            fait("chaudiere", "sources/chaudiere.md", CITATION_CHAUDIERE),
            fait("entretien", "sources/chaudiere.md", CITATION_ENTRETIEN),
            fait("loyer", "sources/loyer.md", CITATION_LOYER),
        ],
    )


def empire_yaml(
    base: Path,
    *,
    nom: str = "empire.yaml",
    hermes: Path | None = None,
    personnel: Path | None = None,
    banc_cache: Path | None = None,
    autres: dict[str, Any] | None = None,
) -> Path:
    """Un empire.yaml d'essai, lu par le vrai chargeur ; ses trois zones sous `base`."""
    donnees: dict[str, Any] = {
        "chemins": {
            "empire": str(base / "Empire"),
            "hermes": str(hermes or base / "hermes"),
            "personnel": str(personnel or base / "Prive"),
            "banc_cache": str(banc_cache or base / "Banc-secret"),
        },
        **(autres or {}),
    }
    return ecrire(
        base / nom, yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False)
    )


# ---------------------------------------------------------------- la lecture des rapports


def raisons(rapport: dict[str, Any]) -> dict[str, list[str]]:
    """Chaque fait du rapport et ses raisons ; une liste vide pour un fait vérifié."""
    resultat = {nom: [] for nom in rapport["verifies"]}
    for refus in rapport["refuses"]:
        resultat[refus["fait"]] = list(refus["raisons"])
    return resultat


def refus_de(rapport: dict[str, Any], nom: str) -> dict[str, Any]:
    return next(r for r in rapport["refuses"] if r["fait"] == nom)


def empreinte_arbre(racine: Path) -> dict[str, tuple]:
    """Chaque entrée sous `racine` : type, taille, date et SHA-256 pour un fichier."""
    etat: dict[str, tuple] = {}
    for dossier, sous, fichiers in os.walk(racine):
        for nom in sous:
            chemin = os.path.join(dossier, nom)
            etat[chemin] = ("dossier", os.lstat(chemin).st_mtime_ns)
        for nom in fichiers:
            chemin = os.path.join(dossier, nom)
            st = os.lstat(chemin)
            contenu = Path(chemin).read_bytes()
            etat[chemin] = ("fichier", st.st_size, st.st_mtime_ns,
                            hashlib.sha256(contenu).hexdigest())  # fmt: skip
    return etat
