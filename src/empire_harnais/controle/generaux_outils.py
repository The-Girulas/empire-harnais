"""R75 : les outils permanents sous le plafond, le noyau toujours visible (J3, C7-5 à C7-9).

Le harnais ne recalcule pas les outils d'un profil : il lit ce que Hermes rend. Le relevé est un
dossier, un sous-dossier par profil, et dedans un `*.json` par plateforme, chacun la sortie de
`hermes -p <profil> prompt-size --platform <plateforme> --json` (Hermes v0.22.5,
`hermes_cli/prompt_size.py:185-196`). La plateforme est le champ `platform` du fichier, jamais
son nom. Chaque groupe de `toolsets_breakdown` compte pour un élément, `(unknown)` compris (la
convention du harnais, `docs/marechale.md`). Un élément du noyau est visible si l'un des
ensembles que lui donne la correspondance est au relevé.
"""

from __future__ import annotations

import json
from pathlib import Path
from collections.abc import Callable
from types import MappingProxyType
from typing import Any

import yaml

from empire_harnais import config

from .generaux_commun import (
    ErreurUsage,
    dossier_donne,
    entier,
    exiger,
    fichier_donne,
    lire_texte,
    rendu,
)

CLE_PLAFOND = "organisation.outils_permanents_max"
CLE_NOYAU = "organisation.outils_noyau"
CHAMP_PLAFOND = "outils_permanents_max"
CLE_CORRESPONDANCE = "organisation.outils_noyau_correspondance"
# La correspondance du noyau avec les ensembles d'outils de Hermes (lecture de l'auteur de C7,
# à juger) : `clarify` pose une question, `kanban` bloque et commente une carte
# (`website/docs/reference/toolsets-reference.md:56`, `:72`), l'escalade passe par la carte
# bloquée, les alertes N1 et N2 par le suivi du Tableau (`docs/INTERFACES.md`).
CORRESPONDANCE = MappingProxyType(
    {
        "demander": ("clarify",),
        "bloquer": ("kanban",),
        "escalader": ("kanban",),
        "alerter": ("kanban",),
    }
)
MOTIF_SANS_RELEVE = "releve : absent"


# ---------------------------------------------------------------- les entrées


def _est_entier(valeur: Any) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool) and valeur >= 0


def noyau_des_reglages(reglages: dict[str, Any]) -> list[str]:
    noyau = exiger(reglages, CLE_NOYAU)
    if not isinstance(noyau, list) or not all(isinstance(x, str) for x in noyau):
        raise ErreurUsage(f"{CLE_NOYAU} : une liste de textes attendue")
    return list(dict.fromkeys(noyau))


def _table_de_listes(donnees: Any) -> bool:
    return isinstance(donnees, dict) and all(
        isinstance(cle, str)
        and isinstance(v, list)
        and all(isinstance(x, str) for x in v)
        for cle, v in donnees.items()
    )


def correspondance_des_reglages(
    reglages: dict[str, Any],
) -> dict[str, list[str]] | None:
    """`organisation.outils_noyau_correspondance` : la table posée, ou `None` si la clé manque ou
    est nulle (la correspondance du module reste). Une table mal formée est une erreur d'usage."""
    brut = config.valeur(reglages, CLE_CORRESPONDANCE, None)
    if brut is None:
        return None
    if not _table_de_listes(brut):
        raise ErreurUsage(
            f"{CLE_CORRESPONDANCE} mal formée : une table {{élément: [ensemble, ...]}} attendue"
        )
    return {cle: list(v) for cle, v in brut.items()}


def lire_correspondance(
    brut: str | None, reglages: dict[str, Any] | None = None
) -> dict[str, list[str]]:
    """La correspondance du fichier `--correspondance`, qui l'emporte ; sinon celle des réglages
    (`organisation.outils_noyau_correspondance`) ; sinon celle du module."""
    if brut is None:
        posee = correspondance_des_reglages(reglages) if reglages else None
        if posee is not None:
            return posee
        return {element: list(v) for element, v in CORRESPONDANCE.items()}
    fichier = fichier_donne(brut, "--correspondance")
    attendu = "une table {élément: [ensemble, ...]} attendue"
    try:
        donnees = yaml.safe_load(lire_texte(fichier))
    except yaml.YAMLError:
        raise ErreurUsage(f"--correspondance illisible : {brut} ({attendu})") from None
    if not _table_de_listes(donnees):
        raise ErreurUsage(f"--correspondance mal formée : {brut} ({attendu})")
    return {cle: list(v) for cle, v in donnees.items()}


# ---------------------------------------------------------------- le plafond par général


def _plafond_du_general(reglages: dict[str, Any], general: str) -> int | None:
    """`generaux.<general>.outils_permanents_max`, `None` s'il n'est pas posé ; mal formé, une
    erreur d'usage qui nomme la clé."""
    cle = f"generaux.{general}.{CHAMP_PLAFOND}"
    posee = config.valeur(reglages, cle, None) if "." not in general else None
    if posee is None:
        return None
    if isinstance(posee, bool) or not isinstance(posee, int) or posee < 1:
        raise ErreurUsage(f"{cle} : un entier d'au moins 1 attendu")
    return posee


def plafonds(reglages: dict[str, Any], commun: int) -> Callable[[str], tuple[int, str]]:
    """Le plafond de chaque profil et sa source : celui de son général s'il est posé, sinon le
    commun ; un profil d'essai `<p><profils.suffixe_essai>` prend celui de `<p>`. Les plafonds
    posés se jugent tous d'avance : un mal formé est refusé même sans relevé de son général."""
    generaux = config.valeur(reglages, "generaux", None)
    posees = {
        str(g): _plafond_du_general(reglages, str(g))
        for g in (generaux if isinstance(generaux, dict) else {})
    }
    suffixe = str(
        config.valeur(
            reglages, "profils.suffixe_essai", config.du_socle("profils.suffixe_essai")
        )
    )

    def pour(profil: str) -> tuple[int, str]:
        general = profil
        if general not in posees and suffixe and profil.endswith(suffixe):
            general = profil[: -len(suffixe)]
        valeur = posees.get(general)
        if valeur is None:
            return commun, CLE_PLAFOND
        return valeur, f"generaux.{general}.{CHAMP_PLAFOND}"

    return pour


def lire_releve(fichier: Path) -> tuple[str, list[dict[str, Any]]]:
    """La plateforme et les groupes d'un fichier du relevé ; une forme fausse le nomme."""
    attendu = (
        "un objet JSON à `platform` et `toolsets_breakdown`, chaque groupe à `toolset` "
        "et `tool_count` entier"
    )
    try:
        donnees = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        donnees = None
    groupes = donnees.get("toolsets_breakdown") if isinstance(donnees, dict) else None
    plateforme = donnees.get("platform") if isinstance(donnees, dict) else None
    if (
        not isinstance(plateforme, str)
        or not plateforme.strip()
        or not isinstance(groupes, list)
        or not all(
            isinstance(g, dict)
            and isinstance(g.get("toolset"), str)
            and _est_entier(g.get("tool_count"))
            for g in groupes
        )
    ):
        raise ErreurUsage(f"relevé illisible : {fichier} ({attendu})")
    return plateforme, groupes


def juger_plateforme(
    profil: str,
    fichier: Path,
    bornes: tuple[tuple[int, str], list[str], dict[str, list[str]]],
) -> dict[str, Any]:
    """L'entrée d'un profil sur une plateforme : ses ensembles, le plafond, le noyau."""
    (plafond, source_plafond), noyau, correspondance = bornes
    plateforme, groupes = lire_releve(fichier)
    ensembles = sorted(g["toolset"] for g in groupes)
    motifs: list[str] = []
    if len(groupes) > plafond:
        motifs.append(f"plafond : {len(groupes)} ensembles, au-delà de {plafond}")
    absents: list[str] = []
    for element in noyau:
        if element not in correspondance:
            absents.append(element)
            motifs.append(f"noyau : « {element} » sans correspondance")
        elif not set(correspondance[element]) & set(ensembles):
            absents.append(element)
            motifs.append(f"noyau : « {element} » absent")
    return {
        "profil": profil,
        "plateforme": plateforme,
        "releve": rendu(fichier),
        "ensembles": ensembles,
        "plafond": plafond,
        "source_plafond": source_plafond,
        "nombre_ensembles": len(groupes),
        "nombre_outils": sum(g["tool_count"] for g in groupes),
        "noyau_absents": absents,
        "motifs": motifs,
        "tient": not motifs,
    }


def sans_releve(profil: str, plafond: tuple[int, str]) -> dict[str, Any]:
    return {
        "profil": profil,
        "plafond": plafond[0],
        "source_plafond": plafond[1],
        "plateforme": None,
        "releve": None,
        "ensembles": [],
        "nombre_ensembles": 0,
        "nombre_outils": 0,
        "noyau_absents": [],
        "motifs": [MOTIF_SANS_RELEVE],
        "tient": False,
    }


def _fichiers_du_profil(dossier: Path) -> list[Path]:
    if not dossier.is_dir():
        return []
    return [
        f
        for f in sorted(dossier.glob("*.json"))
        if f.is_file() and not f.name.startswith(".")
    ]


# ---------------------------------------------------------------- le rapport


def juger(
    reglages: dict[str, Any],
    releve: str,
    correspondance: str | None,
    voulus: list[str] | None,
) -> dict[str, Any]:
    """Le rapport de R75 : le plafond, le noyau, la correspondance, une entrée par profil et
    plateforme, rangées par profil puis plateforme, et les comptes."""
    plafond = entier(reglages, CLE_PLAFOND, minimum=1)
    noyau = noyau_des_reglages(reglages)
    table = lire_correspondance(correspondance, reglages)
    plafond_de = plafonds(reglages, plafond)
    dossier = dossier_donne(releve, "--releve")
    if voulus:
        profils = sorted(set(voulus))
    else:
        profils = sorted(
            d.name
            for d in dossier.iterdir()
            if d.is_dir() and not d.name.startswith(".")
        )
    entrees: list[dict[str, Any]] = []
    for profil in profils:
        fichiers = _fichiers_du_profil(dossier / profil)
        if not fichiers:
            entrees.append(sans_releve(profil, plafond_de(profil)))
        entrees += [
            juger_plateforme(profil, f, (plafond_de(profil), noyau, table))
            for f in fichiers
        ]
    entrees.sort(key=lambda e: (e["profil"], e["plateforme"] or "", e["releve"] or ""))
    tenus = sum(1 for e in entrees if e["tient"])
    return {
        "plafond": plafond,
        "noyau": noyau,
        "correspondance": table,
        "profils": entrees,
        "tenus": tenus,
        "non_tenus": len(entrees) - tenus,
    }


def lignes(rapport: dict[str, Any]) -> list[str]:
    """La sortie lisible : une ligne par entrée non tenue, puis le résumé."""
    sortie = [
        f"{e['profil']} · {e['plateforme'] or 'sans relevé'} : {' ; '.join(e['motifs'])}"
        for e in rapport["profils"]
        if not e["tient"]
    ]
    sortie.append(
        f"outils : {rapport['tenus']} entrée(s) tenue(s), {rapport['non_tenus']} non "
        f"tenue(s), plafond de {rapport['plafond']} ensembles"
    )
    return sortie
