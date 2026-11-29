"""Ce que partagent les actions de `empire cartes` : les refus, la lecture des fichiers, la copie
de la base en lecture seule, l'écriture d'un fichier neuf, la recherche d'un objet JSON.

Les codes : 0 accepté, 1 refusé (`Refus`), 2 erreur d'usage (`ErreurUsage`). Les messages
nomment un champ, une option ou un chemin, jamais une valeur lue dans une carte.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import chemins, config


class Refus(Exception):
    """Un refus : code 1."""


class ErreurUsage(Exception):
    """Une erreur d'usage (option, fichier, réglage) : code 2."""


# ---------------------------------------------------------------- les fichiers lus


def lire_texte(chemin: str | os.PathLike, option: str) -> str:
    """Le texte exact du fichier (UTF-8, sauts de ligne gardés tels quels)."""
    p = Path(chemin)
    try:
        return p.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise ErreurUsage(f"{option} : fichier introuvable : {p}") from None
    except (OSError, UnicodeDecodeError):
        raise ErreurUsage(
            f"{option} : fichier illisible (UTF-8 attendu) : {p}"
        ) from None


def lire_json(chemin: str | os.PathLike, option: str) -> Any:
    try:
        return json.loads(lire_texte(chemin, option))
    except json.JSONDecodeError:
        raise ErreurUsage(f"{option} : JSON illisible : {chemin}") from None


def lire_table(chemin: str | os.PathLike, option: str) -> dict[str, Any]:
    """Une table JSON, ou YAML hors d'un fichier `.json`."""
    if Path(chemin).suffix.lower() == ".json":
        donnees = lire_json(chemin, option)
    else:
        try:
            donnees = yaml.safe_load(lire_texte(chemin, option))
        except yaml.YAMLError:
            raise ErreurUsage(f"{option} : YAML illisible : {chemin}") from None
    if not isinstance(donnees, dict):
        raise ErreurUsage(f"{option} : une table attendue : {chemin}")
    return donnees


def objet_json(valeur: Any) -> dict[str, Any] | None:
    """Une table, telle quelle ou lue d'un texte JSON ; None sinon."""
    if isinstance(valeur, dict):
        return valeur
    if isinstance(valeur, str):
        try:
            lu = json.loads(valeur)
        except ValueError:
            return None
        return lu if isinstance(lu, dict) else None
    return None


def premier_porteur(sources: Iterable[Any], cle: str) -> dict[str, Any] | None:
    """Le premier objet JSON des sources, dans leur ordre, qui porte `cle`."""
    for source in sources:
        objet = objet_json(source)
        if objet is not None and cle in objet:
            return objet
    return None


def derniere_completee(executions: Iterable[Any]) -> dict[str, Any] | None:
    """La dernière exécution d'issue `completed` d'un fichier `show`, ordre (started_at, id)."""
    closes = [
        e for e in executions if isinstance(e, dict) and e.get("outcome") == "completed"
    ]
    if not closes:
        return None
    return max(closes, key=lambda e: (e.get("started_at") or 0, e.get("id") or 0))


# ---------------------------------------------------------------- la copie de la base


def hermes(reglages: dict[str, Any]) -> Path:
    brut = config.valeur(reglages, "chemins.hermes", config.du_socle("chemins.hermes"))
    return Path(str(brut)).expanduser()


def refuser_sous_hermes(chemin: str | os.PathLike, option: str, reglages: dict) -> None:
    """Un chemin sous `chemins.hermes`, sur le volume réel (liens résolus) : code 2."""
    if chemins.sous(chemin, hermes(reglages), si_doute=True):
        raise ErreurUsage(
            f"{option} : {chemin} est sous chemins.hermes ; une copie attendue (cp -a), "
            "jamais un fichier de Hermes"
        )


@contextmanager
def ouvrir_copie(
    chemin: str | os.PathLike, reglages: dict[str, Any]
) -> Iterator[sqlite3.Connection]:
    """La copie d'une `kanban.db`, hors de `chemins.hermes`, lue en `mode=ro`.

    Mesuré le 12/11 (SQLite 3.54.0, Python 3.14.8 du harnais) : même en `mode=ro`, SQLite crée
    le `-shm` d'une base en WAL s'il manque, et le récrit s'il est périmé, ce qui est le cas
    d'une copie `cp -a` d'une base vivante. La copie du bloc n'est donc jamais ouverte sur
    place : la base et ses fichiers `-wal` ou `-journal` sont recopiés dans un dossier
    temporaire privé, sans `-shm` (SQLite le rebâtit du `-wal`), et c'est là qu'ils s'ouvrent.
    Le dossier de la copie ne reçoit rien ; son SHA-256 ne bouge pas."""
    refuser_sous_hermes(chemin, "--db", reglages)
    p = Path(chemin)
    if not p.is_file():
        raise ErreurUsage(f"--db : base introuvable : {p}")
    attente = config.valeur(
        reglages, "bases.attente_verrou_ms", config.du_socle("bases.attente_verrou_ms")
    )
    with tempfile.TemporaryDirectory(prefix="empire-cartes-") as dossier:
        privee = Path(dossier) / p.name
        shutil.copyfile(p, privee)
        for suffixe in ("-wal", "-journal"):
            voisin = p.with_name(p.name + suffixe)
            if voisin.is_file():
                shutil.copyfile(voisin, privee.with_name(privee.name + suffixe))
        uri = f"{privee.resolve().as_uri()}?mode=ro"
        try:
            con = sqlite3.connect(uri, uri=True, timeout=max(int(attente), 0) / 1000)
        except sqlite3.Error as e:
            raise ErreurUsage(f"--db : copie illisible ({e}) : {p}") from None
        try:
            yield con
        finally:
            con.close()


class CopieRefusee(OSError):
    """Une copie refusée (réglage fautif, plafond, dossier temporaire sous Hermes) : rien n'est
    copié ni ouvert. Le texte nomme la clé de réglage en cause."""


CLE_PLAFOND = "bases.copie.plafond_octets"
CLE_CLONAGE = "bases.copie.clonage"
PLAFOND_DEFAUT = 67108864


def _reglage_copie(reglages: dict[str, Any] | None) -> tuple[int, bool]:
    """(plafond, clonage) ; une valeur fautive refuse la copie en nommant sa clé."""
    r = reglages or {}
    plafond = config.valeur(r, CLE_PLAFOND, PLAFOND_DEFAUT)
    if isinstance(plafond, bool) or not isinstance(plafond, int) or plafond < 0:
        raise CopieRefusee(f"{CLE_PLAFOND} : un entier d'au moins 0 attendu")
    clonage = config.valeur(r, CLE_CLONAGE, True)
    if not isinstance(clonage, bool):
        raise CopieRefusee(f"{CLE_CLONAGE} : un booléen attendu")
    return plafond, clonage


def _cloner(source: Path, cible: Path) -> bool:
    """Clone `source` vers `cible` (copie sur écriture, aucun octet écrit) ; faux si le
    système de fichiers ou la plateforme ne le permet pas."""
    if sys.platform != "darwin":
        return False
    try:
        fonction = ctypes.CDLL("libc.dylib", use_errno=True).clonefile
        return fonction(os.fsencode(source), os.fsencode(cible), 0) == 0
    except (OSError, AttributeError):
        return False


def _taille_totale(base: Path) -> int:
    total = base.stat().st_size
    for suffixe in ("-wal", "-journal"):
        voisin = base.with_name(base.name + suffixe)
        if voisin.is_file():
            total += voisin.stat().st_size
    return total


@contextmanager
def copie_privee(
    chemin: str | os.PathLike,
    reglages: dict[str, Any] | None,
    *,
    prefixe: str,
    garde: str | os.PathLike,
) -> Iterator[Path]:
    """Une copie privée d'une base de Hermes, dans un sous-dossier neuf du dossier temporaire,
    sans `-shm` ; le sous-dossier est effacé à la sortie, même sur erreur.

    Les voisins `-wal` et `-journal` suivent la base. On clone d'abord (`bases.copie.clonage`) ;
    sinon on copie octet par octet, seulement si la base et ses voisins ne dépassent pas
    `bases.copie.plafond_octets` ; au-delà, `CopieRefusee`, rien n'est copié. `garde` : le
    dossier sous lequel le dossier temporaire ne doit pas se trouver."""
    plafond, clonage = _reglage_copie(reglages)
    temp = Path(tempfile.gettempdir())
    if chemins.sous(temp, garde, si_doute=True):
        raise CopieRefusee(
            f"le dossier temporaire {temp} est sous {garde} ; aucune copie"
        )
    p = Path(chemin)
    total = _taille_totale(p)
    dossier = Path(tempfile.mkdtemp(prefix=prefixe, dir=temp))
    try:
        privee = dossier / p.name
        voisins = [
            v
            for v in (p.with_name(p.name + s) for s in ("-wal", "-journal"))
            if v.is_file()
        ]
        if not (clonage and _cloner(p, privee)):
            if total > plafond:
                raise CopieRefusee(
                    f"{CLE_PLAFOND} : {total} octets à copier, plafond {plafond}"
                )
            shutil.copyfile(p, privee)
        for v in voisins:
            cible = dossier / v.name
            if not (clonage and _cloner(v, cible)):
                shutil.copyfile(v, cible)
        yield privee
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


@contextmanager
def lire_copie(
    chemin: str | os.PathLike,
    delai_ms: int,
    reglages: dict[str, Any] | None,
    *,
    prefixe: str,
    garde: str | os.PathLike,
) -> Iterator[sqlite3.Connection]:
    """La connexion `mode=ro` sur une copie privée de la base (`copie_privee`)."""
    with copie_privee(chemin, reglages, prefixe=prefixe, garde=garde) as privee:
        delai = int(max(delai_ms, 0))
        con = sqlite3.connect(
            f"{privee.resolve().as_uri()}?mode=ro", uri=True, timeout=delai / 1000
        )
        try:
            con.execute(f"PRAGMA busy_timeout = {delai}")
            yield con
        finally:
            con.close()


def lire_base(con: sqlite3.Connection, requete: str, parametres: tuple = ()) -> list:
    try:
        return con.execute(requete, parametres).fetchall()
    except sqlite3.Error as e:
        raise ErreurUsage(
            f"--db : lecture refusée ({e}) ; une base en WAL se copie avec son "
            "fichier -wal"
        ) from None


def derniere_completee_base(
    con: sqlite3.Connection, ident: str
) -> tuple[str | None, str | None]:
    """(metadata, summary) de la dernière exécution `completed` d'une carte, ordre
    (started_at, id) ; (None, None) sans exécution close."""
    rangees = lire_base(
        con,
        "SELECT metadata, summary FROM task_runs WHERE task_id = ? AND outcome = 'completed' "
        "ORDER BY started_at DESC, id DESC LIMIT 1",
        (ident,),
    )
    return (rangees[0][0], rangees[0][1]) if rangees else (None, None)


# ---------------------------------------------------------------- les fichiers écrits


def octets_json(objet: Any, *, trier: bool = False) -> bytes:
    """JSON, indentation 2, UTF-8, saut de ligne final."""
    texte = json.dumps(objet, ensure_ascii=False, indent=2, sort_keys=trier) + "\n"
    return texte.encode("utf-8")


def verifier_cible(
    chemin: str | os.PathLike,
    option: str,
    octets: bytes,
    reglages: dict[str, Any],
    copie: str | os.PathLike | None = None,
) -> bool:
    """Juge une cible avant toute écriture. Vrai si elle porte déjà ces octets (rien à
    écrire) ; un fichier d'autres octets est refusé ; jamais sous `chemins.hermes`, ni dans
    le dossier de la copie lue."""
    p = Path(chemin)
    refuser_sous_hermes(p, option, reglages)
    if copie is not None and chemins.sous(
        p, Path(copie).resolve().parent, si_doute=True
    ):
        raise ErreurUsage(
            f"{option} : {p} est dans le dossier de la copie ; rien n'y est écrit"
        )
    if not p.parent.is_dir():
        raise ErreurUsage(f"{option} : dossier absent : {p.parent}")
    if p.is_symlink() or p.exists():
        if p.is_file() and not p.is_symlink() and p.read_bytes() == octets:
            return True
        raise Refus(
            f"{option} : {p} existe avec d'autres octets ; un chemin neuf attendu"
        )
    return False


def ecrire_neuf(chemin: str | os.PathLike, octets: bytes) -> None:
    """Écrit un fichier neuf, en 0600, sans jamais remplacer un fichier venu entre-temps."""
    p = Path(chemin)
    provisoire = p.with_name(f".{p.name}.{os.getpid()}.part")
    fd = os.open(provisoire, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(octets)
        try:
            os.link(provisoire, p)
        except FileExistsError:
            raise Refus(
                f"{p} est apparu pendant l'écriture ; rien n'est remplacé"
            ) from None
    finally:
        provisoire.unlink(missing_ok=True)
