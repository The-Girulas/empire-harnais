"""C10-8 à C10-10 · La simulation des séquences de l'historique d'intensité (R68), sans modèle.

    python -m empire_harnais.controle.simulation --config <empire.yaml> --sequence <fichier>
        --historique <fichier> [--graine <n>]

La séquence est un YAML de forme fermée : une table aux clés `pas` (une liste, exigée) et
`description` (un texte, facultatif). Chaque pas est une table à une seule clé, `tirage` ou
`lots`, qui porte une liste. Une carte de tirage : `carte`, `general`, `categorie` (textes non
vides, exigés), `phase` (texte), `intensite` (entier de 0 à 3), `zone_dangereuse` (booléen) ;
un identifiant de carte une seule fois dans toute la séquence. Un lot : `general`, `carte`
(textes non vides) et `resultat` (`accepte` ou `refuse`). Un identifiant ou un général à forme
de secret (`secrets.motifs`) est hors de la forme.

Un pas `tirage` bâtit chaque carte avec une fiche `controle:` complète (un texte pour chaque
critère de `controle.criteres_intensite`), puis tire et écrit comme la routine, par le même
chemin (`routine.tirer_le_passage`, `routine.lignes_du_passage`). Un pas `lots` ajoute chaque
lot dans l'ordre (`ajouter_lot`). Une même graine vaut pour chaque pas ; sans `--graine`, celle
du système, que la sortie porte.

Sans modèle : aucun processus, aucune connexion, aucun appel de `hermes`. La simulation n'écrit
que son `--historique`, toujours neuf : jamais celui de la routine.

La sortie standard est un objet JSON : `historique` (le chemin), `graine`, `lignes` (le nombre
de lignes écrites) et `etats` (l'état final de chaque général de la séquence). Codes : 0 joué ;
1 un refus des règles pendant le jeu ; 2 une erreur d'usage, avant toute écriture.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

from . import historique, routine
from ._commun import masquer, motifs, premier_secret, reglage
from .passage import LOTS, ajouter_lot, etat, lire_historique

JOUE, REFUS, USAGE = 0, 1, 2
TIRAGE, LOTS_DU_PAS = "tirage", "lots"
CLES_SEQUENCE = ("pas", "description")
CLES_CARTE = ("carte", "general", "categorie", "phase", "intensite", "zone_dangereuse")
EXIGEES_CARTE = ("carte", "general", "categorie")
CLES_LOT = ("general", "carte", "resultat")
TEXTE_CRITERE = "carte simulée (controle.simulation)"


class ErreurUsage(Exception):
    """Une erreur d'usage : rien n'est écrit, code 2."""


# ---------------------------------------------------------------- la séquence


def lire_sequence(chemin: str | Path, compiles: list[re.Pattern]) -> list[tuple]:
    """Les pas de la séquence, validés contre sa forme fermée ; une erreur d'usage sinon."""
    p = Path(chemin)
    try:
        texte = p.read_text(encoding="utf-8")
    except OSError:
        raise ErreurUsage(f"séquence illisible ou absente : {p}") from None
    try:
        donnees = yaml.safe_load(texte)
    except yaml.YAMLError:
        raise ErreurUsage(f"séquence {p} : YAML illisible") from None
    if not isinstance(donnees, dict):
        raise ErreurUsage("séquence : une table aux clés pas et description attendue")
    _cles_connues(donnees, CLES_SEQUENCE, "séquence")
    if "pas" not in donnees:
        raise ErreurUsage("séquence : la clé pas manque, une liste attendue")
    if not isinstance(donnees["pas"], list):
        raise ErreurUsage("séquence : pas doit être une liste de pas")
    if "description" in donnees and not isinstance(donnees["description"], str):
        raise ErreurUsage("séquence : description, un texte attendu")
    vues: set[str] = set()
    rendu = []
    for i, un in enumerate(donnees["pas"]):
        ou = f"pas[{i}]"
        if (
            not isinstance(un, dict)
            or len(un) != 1
            or next(iter(un))
            not in (
                TIRAGE,
                LOTS_DU_PAS,
            )
        ):
            raise ErreurUsage(
                f"{ou} : un pas est une table à une seule clé, tirage ou lots"
            )
        genre, liste = next(iter(un.items()))
        if not isinstance(liste, list):
            raise ErreurUsage(f"{ou}.{genre} : une liste attendue")
        if genre == TIRAGE:
            entrees = [
                _carte_valide(c, f"{ou}.tirage[{j}]", vues, compiles)
                for j, c in enumerate(liste)
            ]
        else:
            entrees = [
                _lot_valide(x, f"{ou}.lots[{j}]", compiles) for j, x in enumerate(liste)
            ]
        rendu.append((genre, entrees))
    return rendu


def _cles_connues(table: dict, connues: tuple[str, ...], ou: str) -> None:
    inconnues = sorted(str(k) for k in table if k not in connues)
    if inconnues:
        raise ErreurUsage(
            f"{ou} : clé inconnue {', '.join(inconnues)} ({', '.join(connues)} attendues)"
        )


def _texte(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _sans_secret(table: dict, champs: tuple[str, ...], ou: str, compiles) -> None:
    for champ in champs:
        if premier_secret(table[champ], compiles):
            raise ErreurUsage(
                f"{ou}.{champ} : une valeur à forme de secret (secrets.motifs), refusée"
            )


def _carte_valide(
    carte: Any, ou: str, vues: set[str], compiles: list[re.Pattern]
) -> dict[str, Any]:
    if not isinstance(carte, dict):
        raise ErreurUsage(f"{ou} : une table attendue ({', '.join(CLES_CARTE)})")
    _cles_connues(carte, CLES_CARTE, ou)
    for cle in EXIGEES_CARTE:
        if not _texte(carte.get(cle)):
            raise ErreurUsage(f"{ou} : {cle} manque ou est vide, un texte attendu")
    _sans_secret(carte, ("carte", "general"), ou, compiles)
    if "phase" in carte and not isinstance(carte["phase"], str):
        raise ErreurUsage(f"{ou} (carte {carte['carte']}) : phase, un texte attendu")
    niveau = carte.get("intensite", 0)
    if isinstance(niveau, bool) or not isinstance(niveau, int) or not 0 <= niveau <= 3:
        raise ErreurUsage(
            f"{ou} (carte {carte['carte']}) : intensite, un entier de 0 à 3 attendu"
        )
    if not isinstance(carte.get("zone_dangereuse", False), bool):
        raise ErreurUsage(
            f"{ou} (carte {carte['carte']}) : zone_dangereuse, un booléen attendu"
        )
    if carte["carte"] in vues:
        raise ErreurUsage(
            f"{ou} : carte {carte['carte']} en double ; un identifiant de carte une "
            "seule fois dans la séquence"
        )
    vues.add(carte["carte"])
    return dict(carte)


def _lot_valide(lot: Any, ou: str, compiles: list[re.Pattern]) -> dict[str, Any]:
    if not isinstance(lot, dict):
        raise ErreurUsage(f"{ou} : une table attendue ({', '.join(CLES_LOT)})")
    _cles_connues(lot, CLES_LOT, ou)
    for cle in ("general", "carte"):
        if not _texte(lot.get(cle)):
            raise ErreurUsage(f"{ou} : {cle} manque ou est vide, un texte attendu")
    _sans_secret(lot, ("carte", "general"), ou, compiles)
    if lot.get("resultat") not in LOTS:
        raise ErreurUsage(f"{ou} : resultat, {' ou '.join(LOTS)} attendu")
    return dict(lot)


# ---------------------------------------------------------------- le jeu


def carte_simulee(entree: dict[str, Any], reglages: dict[str, Any]) -> dict[str, Any]:
    """Une carte finie aux colonnes de `tasks`, dont le corps porte une fiche complète."""
    criteres = reglage(reglages, "controle.criteres_intensite")
    fiche: dict[str, Any] = {
        "categorie": entree["categorie"],
        "zone_dangereuse": entree.get("zone_dangereuse", False),
        "criteres": {str(c): TEXTE_CRITERE for c in criteres},
    }
    for champ in ("phase", "intensite"):
        if champ in entree:
            fiche[champ] = entree[champ]
    entete = yaml.safe_dump({"controle": fiche}, allow_unicode=True, sort_keys=False)
    return {
        "id": entree["carte"],
        "assignee": entree["general"],
        "status": "done",
        "body": f"---\n{entete}---\n",
    }


def jouer(
    pas: list[tuple], chemin: Path, reglages: dict[str, Any], graine: int
) -> tuple[int, dict[str, str]]:
    """Joue chaque pas dans l'ordre ; rend le nombre de lignes écrites et l'état final de
    chaque général de la séquence."""
    ecrites = 0
    generaux: dict[str, None] = {}
    for genre, entrees in pas:
        for entree in entrees:
            generaux.setdefault(entree["general"])
        if genre == TIRAGE:
            cartes = [carte_simulee(e, reglages) for e in entrees]
            anciennes = lire_historique(chemin)
            tire = routine.tirer_le_passage(cartes, anciennes, reglages, graine)
            lignes = routine.lignes_du_passage(cartes, tire, anciennes, reglages)
            historique.ecrire(chemin, lignes)
            ecrites += len(lignes)
            continue
        for lot in entrees:
            ajouter_lot(chemin, lot["general"], lot["carte"], lot["resultat"], reglages)
            ecrites += 1
    return ecrites, {g: etat(chemin, g, reglages) for g in generaux}


# ---------------------------------------------------------------- la commande


def analyser(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m empire_harnais.controle.simulation",
        description="La simulation des séquences de l'historique d'intensité (R68), "
        "sans modèle.",
    )
    p.add_argument("--config", required=True, help="empire.yaml")
    p.add_argument("--sequence", required=True, help="la séquence (YAML)")
    p.add_argument(
        "--historique", required=True, help="l'historique à écrire, toujours neuf"
    )
    p.add_argument("--graine", type=int, help="la graine ; sans elle, le système")
    return p.parse_args(argv)


def _dire(texte: str, compiles: list[re.Pattern], flux) -> None:
    print(masquer(texte, compiles), file=flux)


def principal(argv: list[str] | None = None) -> int:
    """Codes : 0 joué, 1 un refus des règles pendant le jeu, 2 une erreur d'usage."""
    try:
        args = analyser(argv)
    except SystemExit as sortie:
        return sortie.code if isinstance(sortie.code, int) else USAGE
    compiles = motifs({})
    chemin = Path(args.historique)
    try:
        if os.path.lexists(chemin):
            raise ErreurUsage(
                f"historique {chemin} existe déjà : la simulation n'écrit que dans un "
                "historique neuf, jamais dans celui de la routine"
            )
        try:
            reglages = config.charger(args.config)
        except (OSError, ValueError) as e:
            raise ErreurUsage(f"réglages : {e}") from None
        compiles = motifs(reglages)
        pas = lire_sequence(args.sequence, compiles)
    except (ErreurUsage, ValueError) as e:
        _dire(json.dumps({"erreur": str(e)}, ensure_ascii=False), compiles, sys.stderr)
        return USAGE
    graine = args.graine if args.graine is not None else secrets.randbelow(2**32)
    try:
        ecrites, etats = jouer(pas, chemin, reglages, graine)
    except (ValueError, OSError) as e:
        _dire(json.dumps({"erreur": str(e)}, ensure_ascii=False), compiles, sys.stderr)
        return REFUS
    resume = {
        "historique": str(chemin),
        "graine": graine,
        "lignes": ecrites,
        "etats": etats,
    }
    _dire(json.dumps(resume, ensure_ascii=False, indent=2), compiles, sys.stdout)
    return JOUE


if __name__ == "__main__":
    sys.exit(principal())
