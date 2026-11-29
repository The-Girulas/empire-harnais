"""L'état des scripts de la Poste, sous `$HERMES_HOME/courrier/` (C13-13).

Un dossier privé (0700) dans le foyer que Hermes donne au script, des fichiers privés (0600) :
- `etat.json` : les curseurs par dossier, les mails en cours, les clés consommées, le journal
  du compte rendu ; remplacé d'un seul geste, jamais tronqué ;
- `verrou` : le verrou exclusif (`flock`) des deux scripts ; la relève passe son tour s'il est
  pris, le compte rendu l'attend ;
- `sautee` : l'heure de la dernière relève qui a passé son tour (son passage, muet, ne confirme
  aucune présentation) ;
- `pieces/<identifiant>/` : les pièces d'un mail en cours, jusqu'à sa consommation ;
- `corps/` : le corps d'une carte, le temps de sa création.
Rien n'est écrit ailleurs : ni sous `chemins.hermes` hors de ce dossier, ni sous `HOME`.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

DOSSIER = "courrier"
FICHIER = "etat.json"
VERROU = "verrou"
SAUTEE = "sautee"
PIECES = "pieces"
CORPS = "corps"
VERSION = 1
PAS_ATTENTE_S = 0.1


class VerrouPris(Exception):
    """Le verrou est tenu par un autre passage."""


def dossier(foyer: Path) -> Path:
    return Path(foyer) / DOSSIER


def prive(chemin: Path) -> Path:
    """Le dossier créé au besoin, 0700, chacun de ses parents créé ici aussi (`mkdir -p` les
    laisserait au masque du système) ; rend son chemin."""
    if not chemin.is_dir():
        if not chemin.parent.is_dir():
            prive(chemin.parent)
        try:
            os.mkdir(chemin, 0o700)
        except FileExistsError:
            pass
    os.chmod(chemin, 0o700)
    return chemin


@contextmanager
def verrou(etat: Path, attendre_s: float | None) -> Iterator[None]:
    """Le verrou exclusif de l'état. `attendre_s` None : VerrouPris tout de suite s'il est
    tenu ; sinon l'attente, bornée à `attendre_s` secondes."""
    prive(etat)
    fd = os.open(etat / VERROU, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fin = None if attendre_s is None else time.monotonic() + attendre_s
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if fin is None or time.monotonic() >= fin:
                    raise VerrouPris(str(etat / VERROU)) from None
                time.sleep(PAS_ATTENTE_S)
        yield
    finally:
        os.close(fd)


def vide() -> dict[str, Any]:
    return {
        "version": VERSION,
        "dossiers": {},
        "courriers": {},
        "consommes": {},
        "journal": [],
        "dernier_compte_rendu": None,
    }


def charger(etat: Path) -> dict[str, Any]:
    """L'état lu, ou un état vide ; les sections manquantes y sont posées."""
    chemin = etat / FICHIER
    if not chemin.is_file():
        return vide()
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    if not isinstance(donnees, dict):
        raise ValueError(f"{chemin} : une table JSON attendue")
    return {**vide(), **donnees}


def ecrire_prive(chemin: Path, octets: bytes) -> None:
    """Écrit `octets` d'un seul geste dans un fichier 0600 (fichier temporaire voisin puis
    remplacement)."""
    prive(chemin.parent)
    fd, temporaire = tempfile.mkstemp(dir=chemin.parent, prefix=".ecrit-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(octets)
        os.chmod(temporaire, 0o600)
        os.replace(temporaire, chemin)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def sauver(etat: Path, donnees: dict[str, Any]) -> None:
    texte = json.dumps(donnees, ensure_ascii=False, sort_keys=True)
    ecrire_prive(etat / FICHIER, texte.encode("utf-8"))


def noter_sautee(etat: Path, instant: float) -> None:
    """Note qu'une relève a passé son tour, sans le verrou : un fichier à lui seul."""
    ecrire_prive(etat / SAUTEE, repr(float(instant)).encode("ascii"))


def lire_sautee(etat: Path) -> float | None:
    try:
        return float((etat / SAUTEE).read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def pieces(etat: Path, identifiant: str) -> Path:
    return etat / PIECES / identifiant


def retirer_pieces(etat: Path, identifiant: str) -> None:
    shutil.rmtree(pieces(etat, identifiant), ignore_errors=True)
