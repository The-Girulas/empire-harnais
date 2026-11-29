"""Masquage des secrets : rien ne sort du recensement qu'un nom de variable.

Trois règles, appliquées au catalogue, au relevé et aux fixtures :
- une affectation `NOM=valeur` garde le nom, jamais la valeur ;
- une valeur qui ressemble à une clé connue (motifs du socle `secrets.motifs`) est masquée ;
- dans un argv (plist), l'élément qui suit un drapeau secret seul (`--api-key`, `VALEUR`) aussi ;
- une cible de livraison `plateforme:identifiant` garde la plateforme seule.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

MASQUE = "<masqué>"
AFFECTATION = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|[^\s;&|]+)")
NOM_DRAPEAU_SECRET = (
    r"--?[A-Za-z0-9_-]*(?:token|key|secret|password|passwd|pwd|auth)[A-Za-z0-9_-]*"
)
DRAPEAU_SECRET = re.compile(
    rf"({NOM_DRAPEAU_SECRET})(\s+|=)(\"[^\"]*\"|'[^']*'|[^\s;&|]+)",
    re.IGNORECASE,
)
DRAPEAU_SEUL = re.compile(NOM_DRAPEAU_SECRET, re.IGNORECASE)
CIBLE = re.compile(r"\b([a-z][a-z0-9_-]*):([^\s,]+)")
PLATEFORMES = (
    "telegram",
    "discord",
    "slack",
    "whatsapp",
    "signal",
    "matrix",
    "mattermost",
    "email",
    "sms",
)


def _compiler(motifs: Iterable[str]) -> list[re.Pattern[str]]:
    return [re.compile(m) for m in motifs or []]


# Les secrets à forme fixe, masqués toujours, quels que soient les motifs du socle : l'identifiant
# d'une URL (`://utilisateur:motdepasse@hôte`, `://jeton@hôte`) et un jeton `Bearer`.
# L'autorité d'une URL court de `://` au premier `/`, `?`, `#` ou blanc ; son identifiant, jusqu'au
# dernier `@` de l'autorité, comme urllib.parse le lit : un `@` non encodé, une apostrophe ou un
# guillemet y restent (la classe est gourmande, le moteur revient au dernier `@`). Un masque trop
# large vaut mieux qu'un secret en clair. Un identifiant déjà masqué vaut `<masqué>` tout entier :
# la porte ne le refuse pas, mais elle voit un reste en clair (`://<masqué>@x:y@hôte`).
# Ces formes passent avant tout autre motif (second tour du 27/11) : un motif lu d'abord prend une
# part de l'identifiant pour autre chose et lui retire son `@` (le `=` d'un remplissage base64 lu
# comme une affectation `NOM=valeur`, `,telegram:` lu comme une cible de livraison, `'x.sh` lu
# comme un script), et la part qui précède sort en clair.
_IDENTIFIANT_URL = re.compile(r"(://)([^\s/?#]+)@")
_BEARER = re.compile(r"(\bBearer\s+)[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)


def masquer_formes(texte: str) -> str:
    """L'identifiant d'une URL et un jeton Bearer masqués ; à appliquer avant tout autre motif."""
    texte = _IDENTIFIANT_URL.sub(rf"\1{MASQUE}@", texte)
    return _BEARER.sub(rf"\1{MASQUE}", texte)


def _porte_une_forme(texte: str) -> bool:
    """La porte lit la forme que `masquer_formes` masque : elle refuse ce que le masque change."""
    return masquer_formes(texte) != texte


def masquer_motifs(texte: str, motifs_secrets: Iterable[str] = ()) -> str:
    """Masque une URL à identifiants et un Bearer d'abord, puis les valeurs du socle."""
    texte = masquer_formes(texte)
    for motif in _compiler(motifs_secrets):
        texte = motif.sub(MASQUE, texte)
    return texte


def masquer_texte(texte: str, motifs_secrets: Iterable[str] = ()) -> str:
    """Masque les formes fixes d'abord, puis les affectations, les drapeaux et les clés."""
    sortie = masquer_formes(texte)
    sortie = AFFECTATION.sub(lambda m: f"{m.group(1)}={MASQUE}", sortie)
    sortie = DRAPEAU_SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}{MASQUE}", sortie)
    return masquer_motifs(sortie, motifs_secrets)


def masquer_argv(args: Iterable[str], motifs_secrets: Iterable[str] = ()) -> list[str]:
    """Chaque élément masqué, ses formes fixes d'abord ; celui qui suit un drapeau secret seul est
    masqué en entier."""
    motifs = list(motifs_secrets or [])
    sortie: list[str] = []
    for arg in (masquer_formes(str(a)) for a in args):
        drapeau_avant = bool(sortie) and DRAPEAU_SEUL.fullmatch(sortie[-1]) is not None
        sortie.append(MASQUE if drapeau_avant else masquer_texte(arg, motifs))
    return sortie


def masquer_cible(cible: Any) -> Any:
    """`telegram:6659…` devient `telegram` ; `local`, `all`, `origin` restent."""
    if isinstance(cible, list):
        return [masquer_cible(c) for c in cible]
    if not isinstance(cible, str):
        return cible
    return ",".join(_cible_simple(c.strip()) for c in cible.split(","))


def _cible_simple(cible: str) -> str:
    if ":" in cible:
        plateforme = cible.split(":", 1)[0]
        return plateforme if plateforme else MASQUE
    return cible


def masquer_cibles_dans(texte: str) -> str:
    """Dans une sortie brute, `telegram:123` devient `telegram:<masqué>`. Les formes fixes passent
    avant : `://u:p,telegram:x@hôte` lu d'abord comme une cible laisserait `u:p` en clair."""

    def remplacer(m: re.Match[str]) -> str:
        if m.group(1) in PLATEFORMES:
            return f"{m.group(1)}:{MASQUE}"
        return m.group(0)

    return CIBLE.sub(remplacer, masquer_formes(texte))


def contient_secret(texte: str, motifs_secrets: Iterable[str] = ()) -> bool:
    """La porte : un motif du socle, ou une forme fixe lue comme `masquer_motifs` la masque."""
    return any(m.search(texte) for m in _compiler(motifs_secrets)) or _porte_une_forme(
        texte
    )
