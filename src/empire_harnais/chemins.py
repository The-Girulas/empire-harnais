"""Comparer deux chemins comme le volume qui les porte (V2, « la casse des chemins »).

Le disque du Mac est APFS, qui confond les casses et les normalisations Unicode (mesuré le
28/10/2026 : un fichier créé puis relu en majuscules donne le même inode, un nom NFC se relit
en NFD) : `~/empire/GARDE/autorisations` est `~/empire/garde/autorisations`. Le harnais est
publiable : un autre volume peut les distinguer (APFS sensible, ext4). Rien n'est supposé.

- La partie du chemin qui existe se compare par identité de fichier (`st_dev`, `st_ino`), après
  résolution des liens et des `..` (`os.path.realpath`, qui ne corrige pas la casse).
- La partie qui n'existe pas encore se compare selon la règle du volume de son dernier dossier
  existant, mesurée sans rien écrire : sous macOS, `pathconf(_PC_CASE_SENSITIVE)` (constante 11,
  `sys/unistd.h:154` du SDK) ; sinon, une entrée du dossier relue dans l'autre casse (même
  inode : confondues ; absente ou autre inode : distinctes). La normalisation se mesure de même,
  sur une entrée qui porte un accent.
- Une règle qu'aucune mesure ne donne est un doute. Chaque appelant dit de quel côté il tombe :
  `si_doute=True` pour un refus (le doute refuse), `si_doute=False` pour un permis (le doute ne
  permet pas).

Limite écrite : le repli de casse est `str.casefold`, un peu plus large que celui d'APFS pour
quelques lettres (ß et ss) ; il ne joue que sur la partie absente du chemin.
"""

from __future__ import annotations

import os
import sys
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass

_PC_CASE_SENSITIVE = (
    11  # macOS : 1 si le volume distingue les casses (sys/unistd.h:154)
)
SONDES_MAX = 64  # entrées relues au plus pour mesurer un dossier


@dataclass(frozen=True)
class Regle:
    """La règle d'un volume : vrai s'il confond, faux s'il distingue, None si non mesuré."""

    casse: bool | None
    normalisation: bool | None


INCONNUE = Regle(None, None)

Chemin = str | os.PathLike


def _absolu(chemin: Chemin) -> str:
    """Absolu (dossier courant, `~`), liens et `..` résolus dans l'ordre où le noyau les lit
    (un `..` après un lien remonte de sa cible) ; la casse reste celle écrite."""
    return os.path.realpath(os.path.expanduser(os.fspath(chemin)))


def _parties(chemin: str) -> list[str]:
    return [p for p in chemin.split(os.sep) if p]


def _joindre(parties: list[str]) -> str:
    return os.sep + os.sep.join(parties)


def _identite(chemin: str) -> tuple[int, int] | None:
    try:
        st = os.stat(chemin)
    except (OSError, ValueError):
        return None
    return st.st_dev, st.st_ino


def _dossier_existant(chemin: str) -> str:
    """Le dernier dossier existant sur le chemin (lui-même s'il en est un)."""
    parties = _parties(chemin)
    for i in range(len(parties), -1, -1):
        if os.path.isdir(_joindre(parties[:i])):
            return _joindre(parties[:i])
    return os.sep


def _ascii_inverse(nom: str) -> str:
    return "".join(c.swapcase() if c.isascii() else c for c in nom)


def _autre_forme(nom: str) -> str:
    nfc = unicodedata.normalize("NFC", nom)
    return unicodedata.normalize("NFD", nom) if nom == nfc else nfc


def _meme_entree(dossier: str, nom: str, variante: str) -> bool | None:
    """Vrai si `variante` mène à l'entrée `nom` du dossier ; faux si elle mène ailleurs ou
    nulle part ; None si la lecture échoue."""
    try:
        a = os.lstat(os.path.join(dossier, nom))
        b = os.lstat(os.path.join(dossier, variante))
    except FileNotFoundError:
        return False
    except OSError:
        return None
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def _sonder(dossier: str) -> Regle:
    """La règle lue sur les entrées du dossier, sans rien écrire."""
    casse = normalisation = None
    try:
        with os.scandir(dossier) as entrees:
            for i, entree in enumerate(entrees):
                if i >= SONDES_MAX or None not in (casse, normalisation):
                    break
                nom = entree.name
                if casse is None and _ascii_inverse(nom) != nom:
                    casse = _meme_entree(dossier, nom, _ascii_inverse(nom))
                if normalisation is None and _autre_forme(nom) != nom:
                    normalisation = _meme_entree(dossier, nom, _autre_forme(nom))
    except OSError:
        pass
    return Regle(casse, normalisation)


def _casse_par_pathconf(dossier: str) -> bool | None:
    if sys.platform != "darwin":
        return None
    try:
        return os.pathconf(dossier, _PC_CASE_SENSITIVE) == 0
    except (OSError, ValueError):
        return None


def regle(chemin: Chemin) -> Regle:
    """La règle du volume où vit `chemin` : celle de son dernier dossier existant."""
    dossier = _dossier_existant(_absolu(chemin))
    sonde = _sonder(dossier)
    casse = _casse_par_pathconf(dossier)
    return Regle(sonde.casse if casse is None else casse, sonde.normalisation)


def cle(texte: str, r: Regle, *, si_doute: bool) -> str:
    """La forme sous laquelle un volume de règle `r` lit ce texte ; ce que `r` ne dit pas
    prend la valeur du doute."""
    casse = si_doute if r.casse is None else r.casse
    norme = si_doute if r.normalisation is None else r.normalisation
    if norme:
        texte = unicodedata.normalize("NFD", texte)
    if casse:
        texte = texte.casefold()
        if norme:
            texte = unicodedata.normalize("NFD", texte)
    return texte


def cle_de_texte(texte: str, dossier: Chemin, *, si_doute: bool) -> str:
    """`cle` selon la règle du volume de `dossier` : pour chercher un chemin dans un texte."""
    return cle(texte, regle(dossier), si_doute=si_doute)


def _paresseuse(dossier: str) -> Callable[[], Regle]:
    """La règle du dossier, mesurée au premier besoin seulement."""
    memo: list[Regle] = []

    def obtenir() -> Regle:
        if not memo:
            memo.append(regle(dossier))
        return memo[0]

    return obtenir


def _commence(
    suite: list[str], prefixe: list[str], r: Callable[[], Regle], si_doute: bool
) -> bool:
    if len(suite) < len(prefixe):
        return False
    return all(
        a == b or cle(a, r(), si_doute=si_doute) == cle(b, r(), si_doute=si_doute)
        for a, b in zip(suite, prefixe)
    )


def _ancre(chemin: str) -> tuple[tuple[int, int] | None, str, list[str]]:
    """(identité, chemin) du dernier ancêtre existant de `chemin` (lui-même compris), et le
    reste du chemin sous lui."""
    parties = _parties(chemin)
    for i in range(len(parties), -1, -1):
        ident = _identite(_joindre(parties[:i]))
        if ident is not None:
            return ident, _joindre(parties[:i]), parties[i:]
    return None, os.sep, parties


def relatif(chemin: Chemin, base: Chemin, *, si_doute: bool) -> tuple[str, ...] | None:
    """Les composantes de `chemin` sous `base` (dans l'écriture de `chemin`), `()` si c'est
    le même, None s'il n'est pas dessous."""
    rc, rb = _absolu(chemin), _absolu(base)
    parties_c, parties_b = _parties(rc), _parties(rb)
    if parties_c[: len(parties_b)] == parties_b:
        return tuple(parties_c[len(parties_b) :])
    ident_b, ancre_b, reste_b = _ancre(rb)
    if ident_b is None:
        return None
    for i in range(len(parties_c), -1, -1):
        if _identite(_joindre(parties_c[:i])) == ident_b:
            suite = parties_c[i:]
            if _commence(suite, reste_b, _paresseuse(ancre_b), si_doute):
                return tuple(suite[len(reste_b) :])
            return None
    return None


def sous(chemin: Chemin, base: Chemin, *, si_doute: bool) -> bool:
    """Vrai si `chemin` est `base` ou se trouve dessous, sur le volume réel."""
    return relatif(chemin, base, si_doute=si_doute) is not None


def meme(a: Chemin, b: Chemin, *, si_doute: bool) -> bool:
    """Vrai si `a` et `b` désignent la même place sur le volume réel."""
    return relatif(a, b, si_doute=si_doute) == ()
