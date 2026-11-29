"""La règle du mot pour mot (C5-3, C5-4), reprise de la skill native `grounded-citations`.

Source : `~/.hermes/hermes-agent/skills/research/grounded-citations/scripts/sources.py`,
`_MD_LINK_RE` et `_MD_NOISE_RE` (lignes 243 et 244), `_match_key` (lignes 247 à 256),
`quote_in_evidence` (lignes 259 à 263), le seuil de trois mots (lignes 272 et 273). Les deux
motifs sont recopiés tels quels. Le paquet ajoute une seule étape, en tête : la forme NFC
d'Unicode, pour qu'une lettre accentuée composée et sa forme décomposée se valent.
"""

from __future__ import annotations

import re
import unicodedata

# Le seuil de la skill native : une citation de moins de trois mots est refusée.
MOTS_MIN = 3

# Un lien Markdown `[libellé](cible)`, ramené à son libellé (sources.py:243).
_LIEN = re.compile(r"\[([^\]]*)\]\((?:[^()\s]|\([^()]*\))*\)")
# Les marques `*`, `_`, `` ` ``, `~`, et la barre oblique inverse d'un échappement (sources.py:244).
_MARQUES = re.compile(r"[*_`~]|\\(?=[^\w\s])")


def cle(texte: str) -> str:
    """La clé de comparaison : NFC, liens ramenés au libellé, marques retirées, blancs réduits
    à une espace, sans blanc en tête ni en fin, casse repliée."""
    compose = unicodedata.normalize("NFC", texte or "")
    sans_lien = _LIEN.sub(r"\1", compose)
    return " ".join(_MARQUES.sub("", sans_lien).split()).casefold()


def citation_dans(citation: str, texte: str) -> bool:
    """Vrai si la clé de la citation est non vide et figure dans la clé du texte. Les mots ne
    sont pas comptés ici (voir `assez_de_mots`)."""
    attendue = cle(citation)
    return bool(attendue) and attendue in cle(texte)


def assez_de_mots(citation: str) -> bool:
    """Vrai si la citation, telle qu'écrite, porte au moins `MOTS_MIN` mots séparés par des
    blancs."""
    return len(citation.split()) >= MOTS_MIN
