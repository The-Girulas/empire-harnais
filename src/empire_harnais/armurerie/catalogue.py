"""Le catalogue de l'Armurerie (C3-1 à C3-6) : le relevé de chaque profil, assemblé et écrit.

`catalogue.json` porte `format`, `racine` (`chemins.hermes`), `profils` (la liste triée des
profils lus), `resume` (pour chaque type, le compte de ses armes par profil), `armes` (rangées
par `id`) et `anomalies` (les sources illisibles, nommées sans leur contenu). Rien n'y dépend
de l'heure ni des réglages de l'onglet : deux passages sur le même arbre écrivent les mêmes
octets, et l'historique git du catalogue ne montre que des changements réels (C3-5, R44).

Deux armes de même `id` (deux skills d'un même `name`, deux routines d'un même nom) n'en font
qu'une, la première du parcours ; les preuves des autres vont sous `doublons`. Un outil nommé
par plusieurs sources réunit ses `origines`.

Chaque texte écrit passe le masque de `secrets.motifs` : une valeur à forme de secret n'apparaît
ni dans le catalogue, ni dans l'onglet, ni sur la sortie (C3-6) ; le catalogue est écrit quand
même.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from . import modeles, onglet, sources
from .commun import (
    PROFIL_COMMUN,
    TYPES,
    ErreurUsage,
    abreger,
    dossier_hermes,
    ecrire_atomique,
    masquer,
    motifs,
    sous,
    texte_json,
)

FORMAT = 1
NOM_CATALOGUE = "catalogue.json"
NOM_ONGLET = "onglet"


def relever(
    hermes: Path, declaration: modeles.Declaration
) -> tuple[sources.Releve, list[str]]:
    """Le relevé brut de chaque profil, puis des modèles déclarés ; rend aussi les profils lus."""
    releve = sources.Releve()
    trouves = sources.profils(hermes, releve)
    for profil, dossier in trouves.items():
        cfg = sources.config_profil(dossier, releve)
        sources.skills(profil, dossier, releve)
        sources.outils_config(profil, dossier, cfg, releve)
        sources.mcp(profil, dossier, cfg, releve)
        sources.plugins(profil, dossier, cfg, releve)
        sources.scripts(profil, dossier, releve)
        sources.routines(profil, dossier, releve)
    releve.armes.extend(modeles.armes(declaration))
    return releve, sorted(trouves)


def _fondre(gardee: dict[str, Any], autre: dict[str, Any]) -> dict[str, Any]:
    """Deux armes de même `id` : la première reste ; l'autre ajoute ses origines ou sa preuve."""
    if "origines" in gardee and "origines" in autre:
        return {
            **gardee,
            "origines": sorted(set(gardee["origines"]) | set(autre["origines"])),
        }
    if autre["preuve"] == gardee["preuve"]:
        return gardee
    doublons = sorted(set(gardee.get("doublons", [])) | {autre["preuve"]})
    return {**gardee, "doublons": doublons}


def _resume(
    armes: list[dict[str, Any]], profils: list[str]
) -> dict[str, dict[str, int]]:
    resume: dict[str, dict[str, int]] = {
        t: ({PROFIL_COMMUN: 0} if t == "modele" else dict.fromkeys(profils, 0))
        for t in TYPES
    }
    for a in armes:
        par_profil = resume.setdefault(a["type"], {})
        par_profil[a["profil"]] = par_profil.get(a["profil"], 0) + 1
    return resume


def assembler(
    releve: sources.Releve,
    profils: list[str],
    hermes: Path,
    compiles: list[re.Pattern[str]],
) -> dict[str, Any]:
    """Le catalogue masqué : chaque arme masquée, puis sa description coupée, avant d'être rangée
    par son `id`. Masquer d'abord : une coupe faite avant laisserait un fragment de secret."""
    par_id: dict[str, dict[str, Any]] = {}
    for brute in releve.armes:
        a = sources.couper(masquer(brute, compiles))
        par_id[a["id"]] = _fondre(par_id[a["id"]], a) if a["id"] in par_id else a
    armes = [par_id[i] for i in sorted(par_id)]
    profils_masques = sorted(masquer(profils, compiles))
    return {
        "format": FORMAT,
        "racine": masquer(abreger(hermes), compiles),
        "profils": profils_masques,
        "resume": _resume(armes, profils_masques),
        "armes": armes,
        "anomalies": sorted(set(masquer(releve.anomalies, compiles))),
    }


def recenser(
    reglages: dict[str, Any], fichier_modeles: str | None = None
) -> dict[str, Any]:
    """Le catalogue de l'instance que nomme `chemins.hermes`, sans rien écrire."""
    compiles = motifs(reglages)
    declaration = modeles.lire(fichier_modeles)
    hermes = dossier_hermes(reglages)
    if not hermes.is_dir():
        raise ErreurUsage(f"chemins.hermes : {abreger(hermes)} n'est pas un dossier")
    releve, profils = relever(hermes, declaration)
    return assembler(releve, profils, hermes, compiles)


def elements_ecrits(sortie: Path) -> list[Path]:
    """Chaque chemin que `recenser` écrit ou retire sous la sortie, dossiers compris."""
    return [
        sortie,
        sortie / NOM_CATALOGUE,
        sortie / NOM_ONGLET,
        *onglet.elements(sortie / NOM_ONGLET),
    ]


def verifier_sortie(sortie: Path, reglages: dict[str, Any]) -> None:
    """Rien ne s'écrit sous `chemins.hermes` (K3), et rien ne s'écrit ni ne se retire par un lien.

    Avant toute écriture et tout retrait de l'onglet : une sortie qui mène sous `chemins.hermes`
    est refusée, et aussi un élément de la sortie (elle-même, `catalogue.json`, `onglet/` et ce
    qu'il porte) qui est un lien symbolique ou qui mène sous `chemins.hermes`. Les dossiers
    au-dessus de la sortie peuvent être des liens (sous macOS, `/tmp` en est un) : seul ce que la
    commande touche compte."""
    hermes = dossier_hermes(reglages)
    for element in elements_ecrits(sortie):
        if os.path.islink(element):
            raise ErreurUsage(
                f"--sortie : {abreger(element)} est un lien symbolique ; rien ne s'écrit ni "
                "ne se retire par un lien"
            )
        if os.path.lexists(element) and sous(element, hermes):
            raise ErreurUsage(
                f"--sortie : {abreger(element)} est sous chemins.hermes, en lecture seule"
            )
    if sous(sortie, hermes):
        raise ErreurUsage(
            f"--sortie : {abreger(sortie)} est sous chemins.hermes, en lecture seule"
        )


def ecrire(
    catalogue: dict[str, Any],
    sortie: Path,
    reglages: dict[str, Any],
    avec_onglet: bool,
) -> tuple[list[Path], list[str]]:
    """Écrit `catalogue.json` et, sur demande, l'onglet ; rend les chemins écrits et les avis."""
    verifier_sortie(sortie, reglages)
    compiles = motifs(reglages)
    sortie.mkdir(parents=True, exist_ok=True)
    fichier = sortie / NOM_CATALOGUE
    ecrire_atomique(fichier, masquer(texte_json(catalogue), compiles))
    if avec_onglet:
        return [fichier, *onglet.ecrire(sortie / NOM_ONGLET, catalogue, compiles)], []
    avis = onglet.retirer(sortie / NOM_ONGLET)
    return [fichier], [avis] if avis else []
