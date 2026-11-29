"""Les pièces communes des trois diagnostics : l'avis, les lignes, les blocs de code, le tri,
le masque des secrets, l'index des noms sous une racine.

Spécification : `[source privée]` de la campagne (C6-1, C6-6, C6-12).
"""

from __future__ import annotations

import datetime
import os
import re
import unicodedata
from collections.abc import Iterable, Iterator

MASQUE = "[masqué]"
_FIN_DE_LIGNE = re.compile(r"\r\n|\r|\n")
_CLOTURE = ("```", "~~~")
BOM = chr(0xFEFF)  # la marque d'ordre des octets, écrite en clair : elle est invisible


def avis(code: str, ligne: int, objet: str, message: str) -> dict:
    """Un avis : quatre clés exactement (C6-1)."""
    return {"code": code, "ligne": int(ligne), "objet": objet, "message": message}


def trier(liste: Iterable[dict]) -> list[dict]:
    """Les avis triés par `(ligne, code, objet)` (C6-1)."""
    return sorted(liste, key=lambda a: (a["ligne"], a["code"], a["objet"]))


def lignes(texte: str) -> list[str]:
    """Les lignes d'un texte, coupées à `\\n`, `\\r\\n` ou `\\r` seulement : la ligne 1 est
    la première, comme dans un éditeur. Une marque d'ordre des octets en tête est retirée."""
    return _FIN_DE_LIGNE.split(texte.removeprefix(BOM))


def lignes_lues_md(texte: str) -> Iterator[tuple[int, str]]:
    """Les lignes lues d'un `.md`, numérotées à partir de 1 (C6-1).

    Une ligne qui s'ouvre sur trois accents graves ou trois tildes ouvre un bloc de code ; la
    suivante de ce genre le ferme. Les deux lignes de clôture et celles d'entre elles ne sont
    pas lues. Une clôture qui n'est jamais fermée n'enferme rien : les lignes qui la suivent
    sont lues, faute d'une seconde ligne entre lesquelles elles seraient.
    """
    toutes = lignes(texte)
    clotures = [i for i, ligne in enumerate(toutes) if ligne.startswith(_CLOTURE)]
    sautees: set[int] = set()
    for debut, fin in zip(clotures[0::2], clotures[1::2], strict=False):
        sautees.update(range(debut, fin + 1))
    for i, ligne in enumerate(toutes):
        if i not in sautees:
            yield i + 1, ligne


def date_existe(annee: int, mois: int, jour: int) -> bool:
    """Vrai si la date existe au calendrier."""
    try:
        datetime.date(annee, mois, jour)
    except ValueError:
        return False
    return True


def nfc(texte: str) -> str:
    """La forme composée d'un texte : un nom écrit par macOS peut venir décomposé."""
    return unicodedata.normalize("NFC", texte)


def _identite(chemin: str) -> tuple[int, int] | None:
    """Le volume et le nœud d'un dossier : la casse et les liens n'y changent rien."""
    try:
        st = os.stat(chemin)
    except (OSError, ValueError):
        return None
    return (st.st_dev, st.st_ino)


def _identites(zones: Iterable[str | os.PathLike]) -> set[tuple[int, int]]:
    trouvees = set()
    for zone in zones:
        identite = _identite(os.path.expanduser(os.fspath(zone)))
        if identite is not None:
            trouvees.add(identite)
    return trouvees


def _dans_une_zone(chemin: str, zones: set[tuple[int, int]]) -> bool:
    """Le dossier, ou l'un de ses parents, est-il une zone ?"""
    courant = os.path.realpath(chemin)
    while True:
        if _identite(courant) in zones:
            return True
        parent = os.path.dirname(courant)
        if parent == courant:
            return False
        courant = parent


class Index:
    """Les noms des fichiers sous une racine, lus une seule fois et à la demande (C6-6).

    Le parcours n'entre pas dans un dossier dont le nom commence par un point, ni dans une zone
    de `interdits` (`chemins.personnel`, `chemins.banc_cache` : intégration de J3,
    controleur-c6.json, mineure 3), même pour lister des noms ; une racine dans une zone ne
    liste rien. Une zone se reconnaît par l'identité du dossier, comme le volume la voit. Il
    ne lit que des noms : aucun fichier n'est ouvert.
    """

    def __init__(
        self, racine: str | os.PathLike, interdits: Iterable[str | os.PathLike] = ()
    ):
        self.racine = os.path.abspath(racine)
        self.interdits = tuple(interdits)
        self._noms: set[str] | None = None
        self._relatifs: set[str] = set()

    def _parcourir(self) -> None:
        noms: set[str] = set()
        relatifs: set[str] = set()
        zones = _identites(self.interdits)
        if zones and _dans_une_zone(self.racine, zones):
            self._noms, self._relatifs = noms, relatifs
            return
        for dossier, sous, fichiers in os.walk(self.racine):
            sous[:] = [
                d
                for d in sous
                if not d.startswith(".")
                and not (zones and _identite(os.path.join(dossier, d)) in zones)
            ]
            base = os.path.relpath(dossier, self.racine)
            for nom in fichiers:
                rel = nom if base == os.curdir else os.path.join(base, nom)
                noms.add(nfc(nom))
                relatifs.add(nfc(rel.replace(os.sep, "/")))
        self._noms, self._relatifs = noms, relatifs

    def contient(self, cible: str) -> bool:
        """Vrai si un fichier a pour nom, ou pour chemin relatif en `/`, la cible ou la cible
        suivie de `.md`."""
        if self._noms is None:
            self._parcourir()
        assert self._noms is not None
        cible = nfc(cible)
        for forme in (cible, cible + ".md"):
            if forme in self._noms or forme in self._relatifs:
                return True
        return False


def compiler_motifs(motifs: Iterable[str]) -> list[re.Pattern]:
    """Les motifs de secrets compilés ; un motif invalide lève `ValueError`."""
    compiles = []
    for motif in motifs:
        try:
            compiles.append(re.compile(str(motif)))
        except re.error as e:
            raise ValueError(f"motif de secret invalide : {e}") from None
    return compiles


def masquer(texte: str, motifs: list[re.Pattern]) -> str:
    """Le texte où chaque chaîne qui répond à un motif est remplacée par `[masqué]`.

    Un remplacement peut en rapprocher deux morceaux : le masque repasse tant qu'un motif
    répond encore, au plus une fois de plus qu'il n'y a de motifs.
    """
    for _ in range(len(motifs) + 1):
        if not any(m.search(texte) for m in motifs):
            return texte
        for m in motifs:
            texte = m.sub(MASQUE, texte)
    return texte
