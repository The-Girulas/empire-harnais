"""La source d'une mise à jour (`profils/<nom>/`), parcourue sans jamais suivre un lien.

Un lien symbolique de la source n'est ni suivi ni lu : posé sous un dossier de `fichiers` et
pointé vers un magasin (le .env d'un profil), il serait lu, posé dans le profil, puis commité au
point de retour. La relève refuse donc tout lien de la source, qu'il en sorte ou non (manque 3 du
second Contrôleur de B3) : un fichier se pose par lui-même. La racine de la source peut, elle,
être atteinte par un lien (sous macOS, /tmp en est un) : seul l'intérieur compte.

Le parcours se fait par `os.walk(followlinks=False)` et `os.lstat` ; la lecture d'un fichier
vérifie chaque élément de son chemin, puis l'ouvre avec O_NOFOLLOW : un lien glissé entre le
contrôle et la pose n'est pas lu non plus.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

from empire_harnais import chemins


class LienRefuse(ValueError):
    """Un lien symbolique dans la source ; le message ne porte que son chemin relatif."""

    def __init__(self, rel: str):
        self.rel = rel
        super().__init__(f"{rel} : lien symbolique, jamais suivi ni lu")


def _rel(chemin: str, racine: Path) -> str:
    return Path(os.path.relpath(chemin, racine)).as_posix()


def parcourir(dossier: Path, racine: Path | None = None) -> tuple[list[str], list[str]]:
    """(fichiers ordinaires, liens) sous `dossier`, relatifs à `racine` (défaut : `dossier`),
    sans suivre aucun lien : un dossier lié est relevé comme lien, jamais parcouru."""
    racine = Path(racine or dossier)
    fichiers, liens = [], []
    for chemin, sous, noms in os.walk(dossier, followlinks=False):
        for nom in [*sous, *noms]:
            plein = os.path.join(chemin, nom)
            mode = os.lstat(plein).st_mode
            if stat.S_ISLNK(mode):
                liens.append(_rel(plein, racine))
            elif stat.S_ISREG(mode):
                fichiers.append(_rel(plein, racine))
        # os.walk(followlinks=False) range un dossier lié dans `sous` sans y descendre.
    return sorted(fichiers), sorted(liens)


def liens(source: Path) -> list[tuple[str, bool]]:
    """(chemin relatif, sort de la source) de chaque lien de la source. La cible n'est résolue
    que par son nom (realpath lit des liens, jamais un contenu)."""
    racine = os.path.realpath(source)
    trouves = []
    for rel in parcourir(Path(source))[1]:
        cible = os.path.realpath(os.path.join(source, rel))
        sort = not chemins.sous(cible, racine, si_doute=False)  # volume réel (V2)
        trouves.append((rel, sort))
    return trouves


def sans_lien(source: Path, rel: str) -> None:
    """Lève LienRefuse si un élément du chemin, de la source à `rel`, est un lien."""
    courant = Path(source)
    for partie in Path(rel).parts:
        courant = courant / partie
        if courant.is_symlink():
            raise LienRefuse(courant.relative_to(source).as_posix())


def fichiers(source: Path, entree: str) -> list[str]:
    """Les fichiers ordinaires d'une entrée de `fichiers` (un fichier, ou un dossier entier),
    relatifs à la source ; lève LienRefuse sur un lien, à tout niveau."""
    rel = entree.rstrip("/")
    sans_lien(source, rel)
    base = Path(source) / rel
    if not base.is_dir():
        return [rel]
    trouves, lies = parcourir(base, Path(source))
    if lies:
        raise LienRefuse(lies[0])
    return trouves


def lire(source: Path, rel: str) -> tuple[bytes, int]:
    """Les octets et le mode d'un fichier de la source, sans suivre aucun lien."""
    sans_lien(source, rel)
    try:
        fd = os.open(Path(source) / rel, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as e:
        if os.path.islink(Path(source) / rel):
            raise LienRefuse(rel) from None
        raise e
    with os.fdopen(fd, "rb") as f:
        return f.read(), os.fstat(f.fileno()).st_mode & 0o777


def empreinte_source(source: Path) -> str:
    """SHA-256 de l'arbre de la source (chemins et contenus) : ce qui a été préparé. Un lien y
    entre par sa cible écrite, jamais par le contenu qu'il vise."""
    source = Path(source)
    ordinaires, lies = parcourir(source)
    h = hashlib.sha256()
    for rel in sorted([*ordinaires, *lies]):
        h.update(rel.encode() + b"\0")
        if rel in lies:
            h.update(b"lien\0" + os.readlink(source / rel).encode())
        else:
            h.update(hashlib.sha256(lire(source, rel)[0]).digest())
    return h.hexdigest()
