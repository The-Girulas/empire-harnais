"""Les liens vers une note, communs au Juriste et à l'Éclaireur (C6-6).

Formes : `[[cible]]`, `[[cible|alias]]`, `[[cible#titre]]`, `[[cible#titre|alias]]`, et les
mêmes précédées de `!`. La cible est le texte avant `|`, puis avant `#`, sans ses blancs de
bord. Une cible vide (un lien vers un titre de la même note) ne donne rien.
"""

from __future__ import annotations

import re

from .commun import Index, avis

_LIEN_NOTE = re.compile(r"!?\[\[([^\[\]\n]*)\]\]")


def cibles(ligne: str) -> list[str]:
    """Les cibles non vides des liens vers une note d'une ligne, dans l'ordre."""
    trouvees = []
    for m in _LIEN_NOTE.finditer(ligne):
        cible = m.group(1).split("|", 1)[0].split("#", 1)[0].strip()
        if cible:
            trouvees.append(cible)
    return trouvees


def liens_morts(numero: int, ligne: str, index: Index) -> list[dict]:
    """Un `lien_mort` par cible introuvable sous la racine de l'index."""
    return [
        avis(
            "lien_mort",
            numero,
            cible,
            f"aucun fichier « {cible} » ni « {cible}.md » sous {index.racine}",
        )
        for cible in cibles(ligne)
        if not index.contient(cible)
    ]
