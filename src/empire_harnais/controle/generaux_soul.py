"""R17 : la SOUL de chaque profil tient en une page ; le reste est en skills (J3, C7-1 à C7-4).

La SOUL d'un profil est `<dossier du profil>/SOUL.md` ; `default` est la racine
`chemins.hermes`. La page se mesure comme celle de la Maréchale (`marechale.soul`) : un mot est
une suite que sépare `str.split()`, la borne vaut `MOTS_PAR_PAGE` fois
`organisation.contexte_soul_pages`, tout juste égal tient. Le reste en skills : la section
`## L'index de mes skills` existe, et chacun de ses noms est une skill installée du profil (le
`name` de l'en-tête de son `SKILL.md`, ou le nom de son dossier, la double clé de Hermes).
Lecture seule : aucun fichier n'est écrit.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.marechale import soul

from .generaux_commun import entier, lire_texte, profils_hermes, rendu

CLE_PAGES = "organisation.contexte_soul_pages"
FICHIER_SOUL = "SOUL.md"
FICHIER_SKILL = "SKILL.md"
# Les dossiers que Hermes ne parcourt pas en cherchant les skills, `.archive` et `.hub` compris
# (Hermes v0.22.5, `agent/skill_utils.py:24-28`, EXCLUDED_SKILL_DIRS).
DOSSIERS_EXCLUS = frozenset(
    (
        ".git",
        ".github",
        ".hub",
        ".archive",
        ".curator_backups",
        ".locks",
        ".venv",
        "venv",
        "node_modules",
        "site-packages",
        "__pycache__",
        ".tox",
        ".nox",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
    )
)
# Les dossiers d'appui d'une skill, jamais lus comme des skills (`agent/skill_utils.py:32`).
DOSSIERS_APPUI = frozenset(("references", "templates", "assets", "scripts"))
FIN_ENTETE = re.compile(r"\n---\s*\n")

MOTIF_PROFIL_ABSENT = "profil : absent de chemins.hermes"
MOTIF_ABSENTE = "absente"
MOTIF_SANS_INDEX = "index : section absente"


# ---------------------------------------------------------------- les skills installées


def nom_de_l_entete(texte: str) -> str | None:
    """Le `name` de l'en-tête YAML d'un SKILL.md, lu comme Hermes (`parse_frontmatter`)."""
    texte = texte.removeprefix("﻿")
    if not texte.startswith("---"):
        return None
    fin = FIN_ENTETE.search(texte[3:])
    if fin is None:
        return None
    bloc = texte[3 : fin.start() + 3]
    try:
        entete = yaml.safe_load(bloc)
    except yaml.YAMLError:
        # Comme Hermes : un en-tête illisible se lit ligne à ligne, `clé: valeur`.
        paires = (ligne.partition(":") for ligne in bloc.strip().split("\n"))
        entete = {cle.strip(): val.strip() for cle, sep, val in paires if sep}
    if not isinstance(entete, dict) or not entete.get("name"):
        return None
    return str(entete["name"])


def skills_installees(dossier: Path) -> set[str]:
    """Les noms des skills sous `dossier` : celui de l'en-tête et celui du dossier."""
    noms: set[str] = set()
    if not dossier.is_dir():
        return noms
    vus: set[str] = set()
    for racine, sous, fichiers in os.walk(dossier, followlinks=True):
        reel = os.path.realpath(racine)
        if reel in vus:
            sous[:] = []
            continue
        vus.add(reel)
        porte = FICHIER_SKILL in fichiers
        sous[:] = [
            d
            for d in sous
            if d not in DOSSIERS_EXCLUS and not (porte and d in DOSSIERS_APPUI)
        ]
        if porte:
            fichier = Path(racine) / FICHIER_SKILL
            noms.add(fichier.parent.name)
            try:
                nom = nom_de_l_entete(fichier.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeDecodeError):
                nom = None
            if nom:
                noms.add(nom)
    return noms


# ---------------------------------------------------------------- un profil


def _entree(nom: str, chemin: Path | None, motifs: list[str], **mesure: Any) -> dict:
    entree = {
        "profil": nom,
        "soul": rendu(chemin) if chemin is not None else None,
        "mots": mesure.get("mots"),
        "index": mesure.get("index"),
        "skills_absentes": list(mesure.get("absentes", [])),
        "motifs": list(motifs),
    }
    return {**entree, "tient": not motifs}


def juger_profil(nom: str, dossier: Path | None, borne: int) -> dict[str, Any]:
    """L'entrée d'un profil : sa SOUL, ses mots, son index, ses skills absentes, ses motifs."""
    if dossier is None:
        return _entree(nom, None, [MOTIF_PROFIL_ABSENT])
    fichier = dossier / FICHIER_SOUL
    if not fichier.is_file():
        return _entree(nom, None, [MOTIF_ABSENTE])
    texte = lire_texte(fichier)
    mots = soul.mots(texte)
    motifs: list[str] = []
    if mots > borne:
        motifs.append(f"page : {mots} mots, au-delà de {borne}")
    index = soul.noms_de_l_index(texte)
    absentes: list[str] = []
    if index is None:
        motifs.append(MOTIF_SANS_INDEX)
    else:
        installees = skills_installees(dossier / "skills")
        absentes = list(dict.fromkeys(n for n in index if n not in installees))
        motifs += [f"skill : « {n} » absente du profil" for n in absentes]
    return _entree(nom, fichier, motifs, mots=mots, index=index, absentes=absentes)


# ---------------------------------------------------------------- le rapport


def mesurer(
    reglages: dict[str, Any], racine: Path, voulus: list[str] | None
) -> dict[str, Any]:
    """Le rapport de R17 : la borne, une entrée par profil rangée par nom, les comptes."""
    borne = soul.MOTS_PAR_PAGE * entier(reglages, CLE_PAGES, minimum=1)
    connus = profils_hermes(racine)
    noms = sorted(set(voulus)) if voulus else sorted(connus)
    entrees = [juger_profil(nom, connus.get(nom), borne) for nom in noms]
    tenus = sum(1 for e in entrees if e["tient"])
    return {
        "borne_mots": borne,
        "profils": entrees,
        "tenus": tenus,
        "non_tenus": len(entrees) - tenus,
    }


def lignes(rapport: dict[str, Any]) -> list[str]:
    """La sortie lisible : une ligne par profil non tenu, puis le résumé."""
    sortie = [
        f"{e['profil']} : {' ; '.join(e['motifs'])}"
        for e in rapport["profils"]
        if not e["tient"]
    ]
    sortie.append(
        f"soul : {rapport['tenus']} profil(s) tenu(s), {rapport['non_tenus']} non "
        f"tenu(s), borne de {rapport['borne_mots']} mots"
    )
    return sortie
