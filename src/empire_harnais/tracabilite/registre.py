"""Le registre de recette : ses identifiants, et la citation d'un identifiant dans un texte."""

from __future__ import annotations

import re
from pathlib import Path

_CELLULES = re.compile(r"(?<!\\)\|")
_SEPARATEUR = re.compile(r":?-+:?")


def _cellules(ligne: str) -> list[str] | None:
    brut = ligne.strip()
    if not brut.startswith("|"):
        return None
    brut = brut[1:]
    if brut.endswith("|") and not brut.endswith("\\|"):
        brut = brut[:-1]
    return [c.strip() for c in _CELLULES.split(brut)]


def _est_separateur(cellules: list[str] | None) -> bool:
    return (
        cellules is not None
        and any(cellules)
        and all(_SEPARATEUR.fullmatch(c) for c in cellules if c)
    )


def _est_entete(cellules: list[str]) -> bool:
    return (
        len(cellules) >= 2
        and cellules[0].casefold() in ("id", "n°")
        and cellules[-1].casefold() == "statut"
    )


def lire_registre(chemin: str | Path) -> list[str]:
    """Les identifiants des tables de recette, dans l'ordre de leur première rangée.

    Une table de recette a pour première cellule d'en-tête `ID` ou `N°` et pour dernière
    `Statut`. Un fichier absent lève `FileNotFoundError`.
    """
    texte = Path(chemin).read_text(encoding="utf-8", errors="replace")
    lignes = [_cellules(ligne) for ligne in texte.split("\n")]
    vus: dict[str, None] = {}
    dans_recette = False
    for i, cellules in enumerate(lignes):
        if cellules is None:
            dans_recette = False
            continue
        suivante = lignes[i + 1] if i + 1 < len(lignes) else None
        if _est_separateur(suivante) and not _est_separateur(cellules):
            dans_recette = _est_entete(cellules)
            continue
        if not dans_recette or _est_separateur(cellules):
            continue
        ident = cellules[0].replace(" ", "")
        if ident:
            vus.setdefault(ident, None)
    return list(vus)


def cite(texte: str, ident: str) -> bool:
    """Vrai si `ident` paraît dans `texte`, casse ignorée, sans alphanumérique collé."""
    if not ident:
        return False
    for trouve in re.finditer(re.escape(ident), texte, re.IGNORECASE):
        avant = texte[trouve.start() - 1] if trouve.start() > 0 else ""
        apres = texte[trouve.end()] if trouve.end() < len(texte) else ""
        if not (avant and avant.isalnum()) and not (apres and apres.isalnum()):
            return True
    return False
