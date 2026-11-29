"""Le lien d'une fiche de décision à ses générateurs, tiré des fichiers par un script (C9 de J3 ;
R03, R67).

Le juge du lien (`generateurs.verifier`, HQ-6 et HQ-7) exige que chaque générateur, passe, option
et finaliste soit relié à la sortie brute qui l'a produit. Ce module en est le producteur :
- `lire_generateurs` lit, pour chaque générateur, sa sortie brute (la sortie standard d'un appel
  `hermes -z`) et son rapport `--usage-file` (`hermes_cli/oneshot.py:31-35` et `:215-235` de
  Hermes v0.22.5 : `model`, `completed`, `failed`) ;
- `former` tire de ces pièces le squelette : `generateurs`, `passes` et `options`, chacun relié à
  son générateur, à sa sortie et à son empreinte ;
- `relier` pose ce squelette sur la fiche de la proposante, tel quel, et rend à chaque finaliste
  le générateur de son option.

La forme d'une sortie (C9-1) : un texte UTF-8 qui porte exactement un bloc ouvert par une ligne
`` ```yaml `` et fermé par la première ligne `` ``` `` qui suit, blancs de fin permis. Le bloc est
une table dont `passes` est une liste non vide ; chaque passe porte `origine` et `options` ;
chaque option porte `nom`, et peut porter `description`, `risques`, `archetype`,
`consequences`. Toute autre clé est ignorée. Un nom se compare sans égard à la casse ni aux
blancs répétés, comme le fait le juge.

Deux refus : `UsageLien` (code 2, une pièce introuvable ou mal donnée) et `RefusLien` (code 1, une
pièce qui n'a pas la forme). Le module lit les fichiers qu'on lui nomme, n'écrit rien, n'appelle
ni Hermes ni modèle, et ne lance ni processus ni connexion.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .generateurs import figure

LIEN = ("generateurs", "passes", "options")
RECOPIES = ("description", "risques", "archetype", "consequences")
# Les lignes du bloc : la clôture est la première ligne « ``` » qui suit l'ouverture.
OUVERTURE = re.compile(r"```yaml[^\S\n]*")
FERMETURE = re.compile(r"```[^\S\n]*")


class RefusLien(Exception):
    """Une pièce qui n'a pas la forme, ou une fiche qui ne se relie pas : code 1."""


class UsageLien(Exception):
    """Une pièce introuvable ou mal donnée : code 2."""


@dataclass(frozen=True)
class Generateur:
    """Un générateur lu : son nom, le chemin absolu de sa sortie (liens résolus), ses octets,
    et son rapport `--usage-file`."""

    nom: str
    sortie: Path
    octets: bytes
    rapport: dict[str, Any]

    @property
    def qui(self) -> str:
        return f"générateur « {self.nom} » ({self.sortie.name})"


# ---------------------------------------------------------------- la lecture


def lire_generateurs(triples: Sequence[Sequence[str]]) -> list[Generateur]:
    """Chaque `(NOM, SORTIE, RAPPORT)` lu. `UsageLien` : aucun générateur, un nom vide ou donné
    deux fois, une sortie ou un rapport introuvable, un rapport qui n'est pas une table JSON."""
    if not triples:
        raise UsageLien("--generateur : au moins un générateur attendu")
    noms = [str(t[0]).strip() for t in triples]
    if not all(noms):
        raise UsageLien("--generateur : un NOM vide ; chaque générateur porte un nom")
    doubles = sorted({n for n in noms if noms.count(n) > 1})
    if doubles:
        raise UsageLien(f"--generateur : NOM donné deux fois : {', '.join(doubles)}")
    return [
        _lire_un(nom, Path(sortie), Path(rapport))
        for nom, (_, sortie, rapport) in zip(noms, triples)
    ]


def _lire_un(nom: str, sortie: Path, rapport: Path) -> Generateur:
    qui = f"--generateur {nom}"
    chemin = sortie.expanduser()
    if not chemin.is_file():
        raise UsageLien(f"{qui} : sortie introuvable : {sortie}")
    chemin = chemin.resolve()
    try:
        octets = chemin.read_bytes()
    except OSError as e:
        raise UsageLien(
            f"{qui} : sortie illisible ({type(e).__name__}) : {sortie}"
        ) from None
    return Generateur(nom, chemin, octets, _lire_rapport(qui, rapport.expanduser()))


def _lire_rapport(qui: str, chemin: Path) -> dict[str, Any]:
    if not chemin.is_file():
        raise UsageLien(f"{qui} : rapport introuvable : {chemin}")
    try:
        lu = json.loads(chemin.read_bytes().decode("utf-8"))
    except OSError as e:
        raise UsageLien(
            f"{qui} : rapport illisible ({type(e).__name__}) : {chemin}"
        ) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise UsageLien(f"{qui} : rapport en JSON illisible : {chemin}") from None
    if not isinstance(lu, dict):
        raise UsageLien(f"{qui} : rapport qui n'est pas une table JSON : {chemin}")
    return lu


# ---------------------------------------------------------------- le squelette


def former(
    generateurs: Sequence[Generateur],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Le squelette (`generateurs`, `passes`, `options`) et le résumé de chaque générateur
    (`nom`, `famille`, `options` attribuées). `RefusLien` nomme chaque générateur fautif, un
    motif par générateur."""
    fautes: list[str] = []
    vues: dict[str, str] = {}
    entrees: list[dict[str, Any]] = []
    passes: list[dict[str, Any]] = []
    options: list[dict[str, Any]] = []
    resume: list[dict[str, Any]] = []
    for g in generateurs:
        empreinte = hashlib.sha256(g.octets).hexdigest()
        try:
            if empreinte in vues:
                raise RefusLien(
                    f"{g.qui} : même sortie que « {vues[empreinte]} » (même empreinte) ; "
                    "un générateur ne compte qu'une fois"
                )
            vues[empreinte] = g.nom
            modele, famille = _modele(g)
            texte = _texte_brut(g)
            ses_passes, ses_options = _passes(g, _bloc(g, texte), texte, empreinte)
        except RefusLien as refus:
            fautes.append(str(refus))
            continue
        entrees.append(
            {
                "nom": g.nom,
                "modele": modele,
                "famille": famille,
                "sortie": str(g.sortie),
                "empreinte": empreinte,
            }
        )
        passes += ses_passes
        options += ses_options
        resume.append({"nom": g.nom, "famille": famille, "options": len(ses_options)})
    if fautes:
        raise RefusLien(" ; ".join(fautes))
    return {"generateurs": entrees, "passes": passes, "options": options}, resume


def _modele(g: Generateur) -> tuple[str, str]:
    """Le `model` du rapport et sa famille, la part avant la première barre oblique ; un appel
    échoué ou inachevé est refusé."""
    model = g.rapport.get("model")
    modele = model.strip() if isinstance(model, str) else ""
    famille, barre, reste = modele.partition("/")
    if not (barre and famille.strip() and reste.strip()):
        raise RefusLien(
            f"{g.qui} : model du rapport absent ou sans la forme <famille>/<nom>, les deux "
            "parts non vides"
        )
    if g.rapport.get("failed") is True:
        raise RefusLien(f"{g.qui} : l'appel a échoué (failed vaut true)")
    if g.rapport.get("completed") is not True:
        raise RefusLien(
            f"{g.qui} : l'appel n'est pas allé au bout (completed ne vaut pas true)"
        )
    return modele, famille


def _texte_brut(g: Generateur) -> str:
    try:
        return g.octets.decode("utf-8")
    except UnicodeDecodeError:
        raise RefusLien(f"{g.qui} : sortie qui n'est pas un texte UTF-8") from None


def _bloc(g: Generateur, texte: str) -> list[Any]:
    """La liste `passes` de l'unique bloc `yaml` du texte brut de la sortie."""
    lignes = texte.split("\n")
    blocs: list[str] = []
    i = 0
    while i < len(lignes):
        if not OUVERTURE.fullmatch(lignes[i]):
            i += 1
            continue
        fin = next(
            (j for j in range(i + 1, len(lignes)) if FERMETURE.fullmatch(lignes[j])),
            None,
        )
        if fin is None:
            raise RefusLien(f"{g.qui} : bloc yaml ouvert ligne {i + 1}, jamais fermé")
        blocs.append("\n".join(lignes[i + 1 : fin]))
        i = fin + 1
    if len(blocs) != 1:
        raise RefusLien(f"{g.qui} : {len(blocs)} bloc(s) yaml ; un seul attendu")
    try:
        lu = yaml.safe_load(blocs[0])
    except yaml.YAMLError as e:
        marque = getattr(e, "problem_mark", None)
        ou = f" (ligne {marque.line + 1} du bloc)" if marque is not None else ""
        raise RefusLien(f"{g.qui} : bloc yaml illisible{ou}") from None
    liste = lu.get("passes") if isinstance(lu, dict) else None
    if not isinstance(liste, list) or not liste:
        raise RefusLien(f"{g.qui} : le bloc ne porte pas de liste passes non vide")
    return liste


def _passes(
    g: Generateur, liste: list[Any], texte: str, empreinte: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Les passes du générateur, dans l'ordre de son bloc, et ses options neuves ; `texte`
    est le texte brut de sa sortie."""
    lien = {"generateur": g.nom, "sortie": str(g.sortie), "empreinte": empreinte}
    vus: set[str] = set()
    passes: list[dict[str, Any]] = []
    options: list[dict[str, Any]] = []
    for i, p in enumerate(liste):
        if not isinstance(p, dict):
            raise RefusLien(f"{g.qui} : passes[{i}] n'est pas une table")
        origine = _texte(p.get("origine"))
        if not origine:
            raise RefusLien(f"{g.qui} : passes[{i}] sans origine")
        if not isinstance(p.get("options"), list):
            raise RefusLien(f"{g.qui} : passes[{i}].options n'est pas une liste")
        neuves = _neuves(g, i, p["options"], texte, vus)
        options += neuves
        passes.append({"origine": origine, "apport": len(neuves), **lien})
    if not options:
        raise RefusLien(
            f"{g.qui} : aucune option attribuée ; un refus ne compte pas comme générateur"
        )
    return passes, options


def _neuves(
    g: Generateur, i: int, brutes: list[Any], texte: str, vus: set[str]
) -> list[dict[str, Any]]:
    """Les options de la passe `i` dont le nom est neuf pour le générateur ; `vus` reçoit leurs
    noms comparés."""
    neuves: list[dict[str, Any]] = []
    for j, o in enumerate(brutes):
        nom = _texte(o.get("nom")) if isinstance(o, dict) else ""
        if not nom:
            raise RefusLien(f"{g.qui} : passes[{i}].options[{j}] sans nom")
        cle = _norme(nom)
        if cle in vus:
            continue
        if not figure(nom, texte):
            raise RefusLien(
                f"{g.qui} : passes[{i}].options[{j}] « {nom} » : nom absent du texte brut"
            )
        vus.add(cle)
        recopies = {c: o[c] for c in RECOPIES if c in o}
        neuves.append({"nom": nom, "generateur": g.nom, "passe": i + 1, **recopies})
    return neuves


# ---------------------------------------------------------------- la reliure


def relier(
    fiche: dict[str, Any], squelette: dict[str, Any]
) -> tuple[dict[str, Any], list[str], list[str]]:
    """La fiche reliée, les clés du lien remplacées (`remplaces`) et les finalistes corrigés
    (`corriges`). `UsageLien` : un squelette sans liste non vide à l'une des trois clés.
    `RefusLien` : un finaliste hors des options, ou d'un nom de plusieurs générateurs sans qu'il
    nomme l'un d'eux."""
    for cle in LIEN:
        valeur = squelette.get(cle)
        if not isinstance(valeur, list) or not valeur:
            raise UsageLien(f"--squelette : {cle} n'est pas une liste non vide")
    remplaces = [c for c in LIEN if c in fiche and fiche[c] != squelette[c]]
    reliee = {**fiche, **{c: squelette[c] for c in LIEN}}
    finalistes = fiche.get("finalistes")
    if not isinstance(finalistes, list):
        return reliee, remplaces, []
    neufs, corriges = _finalistes(
        finalistes, _generateurs_par_nom(squelette["options"])
    )
    return {**reliee, "finalistes": neufs}, remplaces, corriges


def _generateurs_par_nom(options: list[Any]) -> dict[str, list[str]]:
    """Pour chaque nom d'option comparé, les générateurs qui la portent, dans l'ordre."""
    par_nom: dict[str, list[str]] = {}
    for o in options:
        if not isinstance(o, dict):
            continue
        nom, gen = _texte(o.get("nom")), _texte(o.get("generateur"))
        if nom and gen and gen not in par_nom.get(_norme(nom), []):
            par_nom[_norme(nom)] = [*par_nom.get(_norme(nom), []), gen]
    return par_nom


def _finalistes(
    finalistes: list[Any], par_nom: dict[str, list[str]]
) -> tuple[list[Any], list[str]]:
    """Chaque finaliste qui porte un nom, avec le générateur de son option ; les noms de ceux
    dont le générateur manquait ou différait."""
    fautes: list[str] = []
    neufs: list[Any] = []
    corriges: list[str] = []
    for k, f in enumerate(finalistes):
        nom = _texte(f.get("nom")) if isinstance(f, dict) else ""
        if not nom:
            neufs.append(f)
            continue
        gens = par_nom.get(_norme(nom), [])
        actuel = _texte(f.get("generateur"))
        if not gens:
            fautes.append(
                f"finalistes[{k}] « {nom} » : aucune option du squelette de ce nom"
            )
            continue
        if len(gens) > 1 and actuel not in gens:
            fautes.append(
                f"finalistes[{k}] « {nom} » : option de plusieurs générateurs "
                f"({', '.join(gens)}) ; le finaliste doit nommer l'un d'eux"
            )
            continue
        choisi = actuel if len(gens) > 1 else gens[0]
        if f.get("generateur") != choisi:
            corriges.append(f["nom"])
        neufs.append({**f, "generateur": choisi})
    if fautes:
        raise RefusLien(" ; ".join(fautes))
    return neufs, corriges


# ---------------------------------------------------------------- les aides


def _texte(x: Any) -> str:
    return x.strip() if isinstance(x, str) else ""


def _norme(texte: str) -> str:
    """Comme le juge du lien : sans égard à la casse ni aux blancs répétés."""
    return " ".join(texte.split()).casefold()
