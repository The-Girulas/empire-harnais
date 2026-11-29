"""A3-6 et A3-7 · Le paquet de revue, le paquet de recette, et leur consigne (R16, R90).

Le paquet de revue n'a que `revue` (id, intensite, couches), `carte` (id, titre, corps),
`artefact`, `preuves` et `grille` : tout autre champ de l'entrée est écarté, et ce que l'auteur
a écrit hors du corps n'y entre jamais (EX-149). Un fichier texte y entre par son contenu, car
le Contrôleur n'a pas d'outil de fichier ; un autre fichier, par son chemin et son SHA-256.

Le paquet de recette porte, pour chaque ligne demandée, son identifiant, son exigence, sa
preuve attendue et son jalon, recopiés cellule pour cellule ; jamais la colonne Statut.

Un paquet est consigné tel quel : les octets écrits sont ceux que reçoit `--body-file`. Une
valeur à forme de secret (`secrets.motifs`) refuse le paquet, champ nommé, rien d'écrit.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from ._commun import RefusControle, motifs, premier_secret

CHAMPS_DE_LA_REVUE = ("id", "intensite", "couches")
CHAMPS_DE_LA_CARTE = ("id", "titre", "corps")
INTERDITS = ("verdicts", "raisonnement", "statut")
# Les deux formes d'en-tête des lignes de `[source privée]` : `| ID | Exigence | Preuve attendue |
# Jalon | Statut |` et `| N° | Preuve | Ce qui la prouve | Jalon | Statut |`. Chacune donne la clé
# du paquet de chaque colonne lue ; la colonne Statut n'y est jamais. Un tableau d'un autre
# en-tête (les amendements, par exemple) n'est pas une table de lignes de recette.
EN_TETES = (
    {
        "ID": "id",
        "Exigence": "exigence",
        "Preuve attendue": "preuve_attendue",
        "Jalon": "jalon",
    },
    {
        "N°": "id",
        "Preuve": "exigence",
        "Ce qui la prouve": "preuve_attendue",
        "Jalon": "jalon",
    },
)
_NOM_SUR = re.compile(r"[^A-Za-z0-9_.-]+")


# ---------------------------------------------------------------- A3-6, le paquet de revue


def paquet_revue(entree: dict[str, Any]) -> dict[str, Any]:
    """Le paquet de revue tiré de l'entrée ; tout champ hors de la liste est écarté."""
    if not isinstance(entree, dict):
        raise RefusControle("entrée du paquet : une table attendue")
    if "grille" not in entree:
        raise RefusControle("grille absente de l'entrée du paquet")
    return {
        "revue": _table(entree, "revue", CHAMPS_DE_LA_REVUE),
        "carte": _table(entree, "carte", CHAMPS_DE_LA_CARTE),
        "artefact": _pieces(entree, "artefact"),
        "preuves": _pieces(entree, "preuves"),
        "grille": copy.deepcopy(entree["grille"]),
    }


def _table(entree: dict[str, Any], nom: str, champs: tuple[str, ...]) -> dict[str, Any]:
    table = entree.get(nom)
    if not isinstance(table, dict):
        raise RefusControle(f"{nom} : une table attendue ({', '.join(champs)})")
    manquants = [c for c in champs if c not in table]
    if manquants:
        raise RefusControle(f"{nom} : {', '.join(manquants)} absent")
    return {c: copy.deepcopy(table[c]) for c in champs}


def _pieces(entree: dict[str, Any], nom: str) -> list[dict[str, str]]:
    chemins = entree.get(nom, [])
    if not isinstance(chemins, list):
        raise RefusControle(f"{nom} : une liste de chemins attendue")
    return [_piece(chemin, f"{nom}[{i}]") for i, chemin in enumerate(chemins)]


def _piece(chemin: Any, nom: str) -> dict[str, str]:
    p = Path(chemin)
    try:
        octets = p.read_bytes()
    except OSError:
        raise RefusControle(f"{nom} illisible : {p}") from None
    try:
        texte = octets.decode("utf-8")
    except UnicodeDecodeError:
        texte = None
    if texte is not None and "\x00" not in texte:
        return {"chemin": str(p), "contenu": texte}
    return {"chemin": str(p), "sha256": hashlib.sha256(octets).hexdigest()}


# ---------------------------------------------------------------- la consigne


def serialiser(
    paquet: dict[str, Any], reglages: dict[str, Any]
) -> tuple[bytes, str, str]:
    """Les octets du paquet, leur SHA-256 et le nom du fichier ; un secret le refuse."""
    champ = premier_secret(paquet, motifs(reglages))
    if champ:
        raise RefusControle(
            f"champ {champ} : une valeur à forme de secret (secrets.motifs) ; "
            "paquet ni consigné ni envoyé"
        )
    try:
        texte = json.dumps(paquet, ensure_ascii=False, indent=2) + "\n"
    except (TypeError, ValueError):
        raise RefusControle("paquet : des valeurs JSON attendues") from None
    octets = texte.encode("utf-8")
    empreinte = hashlib.sha256(octets).hexdigest()
    return octets, empreinte, f"{_base(paquet)}-{empreinte[:16]}.json"


def _base(paquet: dict[str, Any]) -> str:
    revue = paquet.get("revue") if isinstance(paquet, dict) else None
    ident = revue.get("id") if isinstance(revue, dict) else None
    if isinstance(ident, str) and ident:
        return _NOM_SUR.sub("_", ident)[:64]
    return "recette" if isinstance(paquet, dict) and "lignes" in paquet else "paquet"


def consigner(
    paquet: dict[str, Any], dossier: str | Path, reglages: dict[str, Any]
) -> tuple[Path, str]:
    """Écrit le paquet en JSON sous `dossier`, tel quel ; rend son chemin et son SHA-256."""
    octets, empreinte, nom = serialiser(paquet, reglages)
    racine = Path(dossier)
    racine.mkdir(parents=True, exist_ok=True)
    chemin = racine / nom
    if chemin.exists():
        if chemin.read_bytes() != octets:
            raise RefusControle(
                f"{chemin} existe avec d'autres octets : une consigne ne se récrit pas"
            )
        return chemin, empreinte
    provisoire = racine / f".{nom}.part"
    provisoire.write_bytes(octets)
    os.replace(provisoire, chemin)
    return chemin, empreinte


# ---------------------------------------------------------------- A3-7, le paquet de recette


def paquet_recette(
    recette: str | Path,
    lignes: list[str],
    preuves: dict[str, Any],
    reports: dict[str, Any],
) -> dict[str, Any]:
    """Le paquet que juge le Contrôleur de l'Empire, sans la colonne Statut ni aucun verdict."""
    table, douteuses = _lire_recette(Path(recette))
    rendues = []
    for ident in lignes:
        if ident in douteuses:
            raise RefusControle(f"ligne {ident} de la recette : {douteuses[ident]}")
        if ident not in table:
            raise RefusControle(
                f"ligne {ident} absente de la recette {Path(recette).name}"
            )
        rendues.append(dict(table[ident]))
    _sans_verdict(preuves, "preuves")
    _sans_verdict(reports, "reports")
    return {
        "recette": Path(recette).name,
        "lignes": rendues,
        "preuves": copy.deepcopy(dict(preuves)),
        "reports": copy.deepcopy(dict(reports)),
    }


def _lire_recette(chemin: Path) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError:
        raise RefusControle(f"recette illisible : {chemin}") from None
    table: dict[str, dict[str, str]] = {}
    douteuses: dict[str, str] = {}
    entete: list[str] | None = None
    colonnes: dict[str, str] | None = None
    for ligne in texte.splitlines():
        if not ligne.startswith("|"):
            entete = None
            continue
        cellules = [c.strip(" \t") for c in ligne.strip().strip("|").split("|")]
        if entete is None:
            entete = cellules
            colonnes = _forme(entete)
            continue
        if colonnes is None or all(set(c) <= set("-: ") for c in cellules):
            continue
        rang = entete.index(next(c for c, cle in colonnes.items() if cle == "id"))
        ident = cellules[rang] if len(cellules) > rang else ""
        if len(cellules) != len(entete):
            douteuses[ident] = "nombre de cellules différent de l'en-tête"
        elif ident in table:
            douteuses[ident] = "identifiant en double"
        else:
            rangee = dict(zip(entete, cellules))
            table[ident] = {cle: rangee[colonne] for colonne, cle in colonnes.items()}
    return table, douteuses


def _forme(entete: list[str]) -> dict[str, str] | None:
    """La forme d'en-tête de lignes de recette que porte `entete`, ou None."""
    for forme in EN_TETES:
        if set(forme) <= set(entete):
            return forme
    return None


def _sans_verdict(entrees: Any, nom: str) -> None:
    if not isinstance(entrees, dict):
        raise RefusControle(f"{nom} : une table identifiant vers entrée attendue")
    for ident, entree in entrees.items():
        champ = _champ_interdit(entree)
        if champ:
            raise RefusControle(
                f"{nom}.{ident} porte le champ {champ}, refusé : le Contrôleur de l'Empire "
                "ne reçoit ni verdict, ni raisonnement, ni statut"
            )


def _champ_interdit(valeur: Any) -> str | None:
    if isinstance(valeur, dict):
        for cle, sous in valeur.items():
            if isinstance(cle, str) and cle.lower() in INTERDITS:
                return cle
            trouve = _champ_interdit(sous)
            if trouve:
                return trouve
    if isinstance(valeur, list):
        for sous in valeur:
            trouve = _champ_interdit(sous)
            if trouve:
                return trouve
    return None
