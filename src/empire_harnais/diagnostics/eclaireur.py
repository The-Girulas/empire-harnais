"""Le diagnostic de l'Éclaireur : liens vers une note, liens locaux, URL (C6-6 à C6-8).

Les URL ne sont jugées que par une sonde passée en paramètre. Sans elle, aucune ne l'est.
"""

from __future__ import annotations

import os
import re
import urllib.parse
from collections.abc import Callable, Iterable

from .commun import Index, avis, lignes_lues_md
from .notes import liens_morts

ISSUES = {"vivant": None, "mort": "lien_mort", "injoignable": "lien_injoignable"}

_URL = re.compile(r"https?://[^\s<>\"]+")
_FIN_D_URL = ".,;:!?'\")]"
_LIEN_MD = re.compile(r"!?\[[^\]\n]*\]\(\s*(<[^>\n]*>|[^\s)]+)")
_SCHEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


# ---------------------------------------------------------------- C6-8, les URL


def urls(ligne: str) -> list[str]:
    """Les URL d'une ligne, dans l'ordre, une par occurrence écrite.

    Une URL commence par `http://` ou `https://` et finit au premier blanc ou à `<`, `>` ou
    `"` ; ses derniers caractères de ponctuation sont retirés. Une URL dans un lien
    `[texte](url)` se lit de même : elle n'est comptée qu'une fois.
    """
    trouvees = []
    for m in _URL.finditer(ligne):
        url = m.group(0).rstrip(_FIN_D_URL)
        if url.split("://", 1)[1]:
            trouvees.append(url)
    return trouvees


def urls_du_texte(texte: str) -> set[str]:
    """Les URL qui se lisent dans un texte Markdown, blocs de code clôturés exclus."""
    return {url for _, ligne in lignes_lues_md(texte) for url in urls(ligne)}


class Sondage:
    """La sonde appelée une seule fois par URL distincte ; les URL `deja` ne sont jamais
    sondées et ne donnent aucun avis."""

    def __init__(self, sonde: Callable[[str], str], deja: Iterable[str] = ()):
        self.sonde = sonde
        self.deja = set(deja)
        self.issues: dict[str, str] = {}

    def code(self, url: str) -> str | None:
        if url in self.deja:
            return None
        if url not in self.issues:
            issue = self.sonde(url)
            if issue not in ISSUES:
                raise ValueError(f"issue de sonde inconnue : {issue!r}")
            self.issues[url] = issue
        return ISSUES[self.issues[url]]


def _urls(numero: int, ligne: str, sondage: Sondage) -> list[dict]:
    trouves = []
    for url in urls(ligne):
        code = sondage.code(url)
        if code == "lien_mort":
            trouves.append(
                avis(code, numero, url, "lien mort : la page ou son nom n'existe plus")
            )
        elif code == "lien_injoignable":
            trouves.append(
                avis(code, numero, url, "lien injoignable : la page n'a pas répondu")
            )
    return trouves


# ---------------------------------------------------------------- C6-7, les liens locaux


def cibles_locales(ligne: str) -> list[str]:
    """La cible telle qu'écrite de chaque lien local `[texte](cible)` de la ligne."""
    trouvees = []
    for m in _LIEN_MD.finditer(ligne):
        cible = m.group(1)
        if cible.startswith("<"):
            cible = cible[1:-1].strip()
        if cible and not cible.startswith("#") and not _SCHEMA.match(cible):
            trouvees.append(cible)
    return trouvees


def _resoudre(cible: str, dossier: str) -> str:
    chemin = urllib.parse.unquote(re.split(r"[?#]", cible, maxsplit=1)[0])
    return os.path.join(dossier, chemin)


def _liens_locaux(numero: int, ligne: str, dossier: str) -> list[dict]:
    return [
        avis("lien_mort", numero, cible, "lien local : rien à ce chemin")
        for cible in cibles_locales(ligne)
        if not os.path.exists(_resoudre(cible, dossier))
    ]


# ---------------------------------------------------------------- le diagnostic


def concerne(chemin: str) -> bool:
    return chemin.endswith(".md")


def diagnostiquer(
    chemin: str, texte: str, index: Index, sondage: Sondage | None
) -> list[dict]:
    """Les avis de l'Éclaireur sur un `.md`."""
    if not concerne(chemin):
        return []
    dossier = os.path.dirname(os.path.abspath(chemin))
    trouves: list[dict] = []
    for numero, ligne in lignes_lues_md(texte):
        trouves += liens_morts(numero, ligne, index)
        trouves += _liens_locaux(numero, ligne, dossier)
        if sondage is not None:
            trouves += _urls(numero, ligne, sondage)
    return trouves
