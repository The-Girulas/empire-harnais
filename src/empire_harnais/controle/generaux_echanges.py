"""R76 : chaque échange direct entre généraux laisse sa trace (J3, C7-10 à C7-13).

Un échange direct est une ligne du flux de l'Empire (`docs/INTERFACES.md`, § 6) de type `outil`,
dont l'outil est `message_agent`, au statut `ok`. Au statut `bloque`, `erreur` ou `annule`, rien
n'est parti. Le flux ne porte ni le destinataire ni le contenu : le contrôle ne les invente pas.
Sa trace : un commentaire de la carte par le même profil dans une base du Tableau, ou une
entrée d'un registre du même profil, à `delai_s` secondes au plus, avant ou après.

Une base n'est jamais ouverte là où elle est : en WAL, même en `mode=ro`, SQLite ferait naître
ses fichiers `-wal` et `-shm` à côté d'elle, ou changerait les octets du `-shm` d'une base
vivante. Elle se copie, avec ses fichiers `-wal` et `-shm` s'ils existent, dans un dossier
temporaire hors de `chemins.hermes` ; la copie s'ouvre en lecture seule (`mode=ro`), puis
s'efface. Seules les colonnes `id`, `task_id`, `author` et `created_at` de `task_comments` sont
lues : jamais le corps d'un commentaire. « Aucun ordre d'un général à un autre » est un jugement
du Contrôleur sur l'échantillon, pas de ce code.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais.registres import entrees as registre_entrees

from .generaux_commun import ErreurUsage, fichier_donne, lire_texte, rendu

TYPE_OUTIL = "outil"
OUTIL_ECHANGE = "message_agent"
STATUT_PARTI = "ok"
STATUTS_NON_PARTIS = ("bloque", "erreur", "annule")
# Le délai d'une trace : un quart d'heure, le temps d'un tour d'agent (lecture de l'auteur de
# C7, à juger). `--delai-s` le remplace.
DELAI_S = 900
# L'attente sur une base verrouillée, en secondes (le défaut de sqlite3).
ATTENTE_BASE_S = 5.0
# Les fichiers d'une base en WAL : la base, son journal, son index partagé.
SUFFIXES_BASE = ("", "-wal", "-shm")
# Une base qui change pendant sa copie se recopie, autant de fois au plus.
ESSAIS_COPIE = 5
PREFIXE_COPIE = "empire-kanban-"
REQUETE_COMMENTAIRES = (
    "SELECT id, task_id, author, created_at FROM task_comments"
    " WHERE task_id = ? AND author = ? AND created_at BETWEEN ? AND ?"
    " ORDER BY created_at, id"
)


# ---------------------------------------------------------------- les instants


def instant(valeur: Any) -> datetime | None:
    """Un instant ISO 8601 à fuseau (texte, ou date YAML) ; None sans fuseau ou illisible."""
    if isinstance(valeur, datetime):
        moment = valeur
    elif isinstance(valeur, str):
        try:
            moment = datetime.fromisoformat(valeur.strip())
        except ValueError:
            return None
    else:
        return None
    if moment.tzinfo is None or moment.utcoffset() is None:
        return None
    return moment


# ---------------------------------------------------------------- le flux


def _texte_ou_rien(valeur: Any) -> str | None:
    return valeur if isinstance(valeur, str) and valeur.strip() else None


def lire_flux(fichiers: list[Path]) -> tuple[list[tuple], list[tuple], int]:
    """Les échanges partis et non partis, chacun (instant, rang, entrée), et les illisibles."""
    partis: list[tuple] = []
    non_partis: list[tuple] = []
    illisibles = 0
    for rang_fichier, fichier in enumerate(fichiers):
        for rang_ligne, brute in enumerate(lire_texte(fichier).splitlines()):
            if not brute.strip():
                continue
            try:
                ligne = json.loads(brute)
            except ValueError:
                ligne = None
            if not isinstance(ligne, dict):
                illisibles += 1
                continue
            if ligne.get("type") != TYPE_OUTIL or ligne.get("outil") != OUTIL_ECHANGE:
                continue
            moment, profil = (
                instant(ligne.get("ts")),
                _texte_ou_rien(ligne.get("profil")),
            )
            if moment is None or profil is None:
                illisibles += 1
                continue
            base = {"ts": ligne["ts"], "profil": profil}
            carte = _texte_ou_rien(ligne.get("carte"))
            rang = (moment, rang_fichier, rang_ligne)
            statut = ligne.get("statut")
            if statut == STATUT_PARTI:
                partis.append((rang, {**base, "carte": carte}))
            elif statut in STATUTS_NON_PARTIS:
                non_partis.append((rang, {**base, "carte": carte, "statut": statut}))
    return sorted(partis, key=_rang), sorted(non_partis, key=_rang), illisibles


def _rang(element: tuple) -> tuple:
    return element[0]


# ---------------------------------------------------------------- les traces


def ouvrir_base(chemin: Path) -> sqlite3.Connection:
    """Une base en lecture seule (`mode=ro`) : jamais créée. Ne s'ouvre que sur une copie."""
    uri = f"{chemin.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=ATTENTE_BASE_S)


def _etat(fichiers: list[Path]) -> tuple:
    """(inode, taille, date) de chaque fichier, None pour un fichier absent."""
    etat = []
    for fichier in fichiers:
        try:
            st = os.stat(fichier)
        except FileNotFoundError:
            etat.append(None)
        else:
            etat.append((st.st_ino, st.st_size, st.st_mtime_ns))
    return tuple(etat)


def copier_base(base: Path, dossier: Path) -> Path:
    """Copie la base, et ses fichiers `-wal` et `-shm` s'ils existent, dans `dossier` ; rend
    la copie. Les octets seuls sont lus : la base n'est pas ouverte par SQLite. Une base qui
    change pendant la copie se recopie, `ESSAIS_COPIE` fois au plus."""
    reelle = base.resolve()
    sources = [reelle.with_name(reelle.name + s) for s in SUFFIXES_BASE]
    copie = dossier / "kanban.db"
    cibles = [copie.with_name(copie.name + s) for s in SUFFIXES_BASE]
    for _ in range(ESSAIS_COPIE):
        avant = _etat(sources)
        if avant[0] is None:
            raise ErreurUsage(f"--kanban introuvable : {base}")
        try:
            for source, cible, present in zip(sources, cibles, avant, strict=True):
                cible.unlink(missing_ok=True)
                if present is not None:
                    shutil.copyfile(source, cible)
        except FileNotFoundError:
            continue  # un -wal retiré pendant la copie : on recopie
        except OSError as e:
            raise ErreurUsage(f"--kanban illisible : {base} ({e.strerror})") from None
        if _etat(sources) == avant:
            return copie
    raise ErreurUsage(f"--kanban illisible : {base} (la base change pendant sa copie)")


@contextmanager
def base_copiee(base: Path, hermes: Path | None) -> Iterator[sqlite3.Connection]:
    """La copie de `base`, ouverte en lecture seule, dans un dossier temporaire hors de
    `hermes` ; le dossier et la copie sont effacés à la sortie, même sur une erreur."""
    racine = Path(tempfile.gettempdir())
    if hermes is not None and racine.resolve().is_relative_to(hermes.resolve()):
        raise ErreurUsage(
            f"--kanban : le dossier temporaire {racine} est sous chemins.hermes"
        )
    with tempfile.TemporaryDirectory(prefix=PREFIXE_COPIE) as dossier:
        copie = copier_base(base, Path(dossier))
        try:
            connexion = ouvrir_base(copie)
        except sqlite3.Error as e:
            raise ErreurUsage(f"--kanban illisible : {base} ({e})") from None
        with closing(connexion):
            yield connexion


def traces_tableau(
    connexion: sqlite3.Connection,
    base: Path,
    echange: tuple[datetime, str, str],
    delai: int,
) -> list[dict[str, Any]]:
    """Les commentaires de la carte par le même profil, dans le délai."""
    moment, profil, carte = echange
    centre = moment.timestamp()
    try:
        rangees = connexion.execute(
            REQUETE_COMMENTAIRES, (carte, profil, centre - delai, centre + delai)
        ).fetchall()
    except sqlite3.Error as e:
        raise ErreurUsage(f"--kanban illisible : {base} ({e})") from None
    return [
        {"type": "tableau", "base": rendu(base), "carte": carte, "commentaire": r[0]}
        for r in rangees
    ]


def lire_registre(chemin: Path) -> list[tuple[str, str, datetime]]:
    """Les entrées d'un registre qui portent un `profil` et un `ts` à fuseau."""
    sortie = []
    for entree in registre_entrees.entrees(lire_texte(chemin)):
        donnees = entree.donnees or {}
        profil, moment = (
            _texte_ou_rien(donnees.get("profil")),
            instant(donnees.get("ts")),
        )
        if profil is not None and moment is not None:
            sortie.append((entree.ident, profil, moment))
    return sortie


def traces_registres(
    registres: list[tuple[Path, list[tuple[str, str, datetime]]]],
    moment: datetime,
    profil: str,
    delai: int,
) -> list[dict[str, Any]]:
    return [
        {"type": "registre", "registre": rendu(chemin), "entree": ident}
        for chemin, lues in registres
        for ident, auteur, quand in lues
        if auteur == profil and abs((quand - moment).total_seconds()) <= delai
    ]


# ---------------------------------------------------------------- le rapport


def tracer(
    flux: list[str],
    kanban: list[str],
    registres: list[str],
    delai_s: int | None,
    hermes: Path | None = None,
) -> dict[str, Any]:
    """Le rapport de R76 : le délai, les échanges et leurs traces, les non partis, les comptes.
    `hermes` : `chemins.hermes`, sous lequel aucune copie de base n'est faite."""
    delai = DELAI_S if delai_s is None else delai_s
    if delai < 0:
        raise ErreurUsage("--delai-s : un nombre de secondes positif ou nul attendu")
    chemins_flux = [fichier_donne(f, "--flux") for f in flux]
    bases = [fichier_donne(k, "--kanban") for k in kanban]
    chemins_registres = [fichier_donne(r, "--registre") for r in registres]
    partis, non_partis, illisibles = lire_flux(chemins_flux)
    lus = [(chemin, lire_registre(chemin)) for chemin in chemins_registres]
    traces: list[list[dict[str, Any]]] = [[] for _ in partis]
    for base in bases:
        with base_copiee(base, hermes) as connexion:
            for i, ((moment, *_), echange) in enumerate(partis):
                if echange["carte"] is not None:
                    cle = (moment, echange["profil"], echange["carte"])
                    traces[i] += traces_tableau(connexion, base, cle, delai)
    echanges = []
    for ((moment, *_), echange), du_tableau in zip(partis, traces, strict=True):
        toutes = du_tableau + traces_registres(lus, moment, echange["profil"], delai)
        echanges.append({**echange, "traces": toutes, "trace": bool(toutes)})
    return {
        "delai_s": delai,
        "echanges": echanges,
        "non_partis": [entree for _, entree in non_partis],
        "illisibles": illisibles,
        "sans_trace": sum(1 for e in echanges if not e["trace"]),
    }


def lignes(rapport: dict[str, Any]) -> list[str]:
    """La sortie lisible : une ligne par échange sans trace, puis le résumé."""
    sortie = [
        f"sans trace : {e['profil']} · {e['ts']} · carte {e['carte'] or 'aucune'}"
        for e in rapport["echanges"]
        if not e["trace"]
    ]
    sortie.append(
        f"echanges : {len(rapport['echanges'])} échange(s), {rapport['sans_trace']} sans "
        f"trace, {len(rapport['non_partis'])} non parti(s), {rapport['illisibles']} "
        f"ligne(s) illisible(s), délai de {rapport['delai_s']} s"
    )
    return sortie
