"""Les fichiers cités d'une sortie, et leur copie jointe après la clôture (HQ-11, HQ-12).

Un fichier cité est un chemin que `controle-etape` lit d'après la sortie : un chemin de `sources`
(ou d'un champ de type `sources`), un champ de type `chemin`, `carte_brouillard`,
`generateurs[].sortie`, `passes[].sortie`. Chacun de ces lecteurs passe par `cite`
(`patron/formes.py`, `patron/controle_etape.py`, et `decision/generateurs.py`, à qui la règle
`generateurs_relies` de `patron/regles.py` la passe), et `controler_fichier` passe la sortie par
`a_lire` : une seule résolution, pour deux usages.

- À la porte de clôture, `releves()` recueille les fichiers cités pendant le contrôle de la
  sortie (`portes/cloture.py`, HQ-11).
- Après la clôture, dans `lues_dans(artefacts)`, un fichier qui manque à son chemin, la sortie ou
  un fichier cité, se lit dans sa copie jointe (`copie_de` ; l'observateur, HQ-2 et HQ-12). Hermes
  copie à plat chaque fichier déclaré dans `artifacts` et situé sous l'espace jetable, sous son
  seul nom, ou sous `<nom>_<n><suffixe>` quand ce nom est déjà pris parmi les pièces de la carte,
  puis réécrit `metadata["artifacts"]` avec les copies (hermes_cli/kanban_db.py:2917-2995,
  3035-3044). La copie est la seule entrée de `metadata["artifacts"]` qui porte ce nom ou ce nom
  numéroté ; deux candidates, ou aucune : le fichier reste introuvable. Un fichier disparu n'est
  jamais accepté au motif que Hermes l'aurait effacé : seule la copie jointe vaut preuve (HQ-4).

Hors de ces deux blocs, `cite` et `a_lire` rendent le chemin tel quel.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

# Les copies jointes de la clôture jugée (`metadata["artifacts"]` du run clos), ou None.
_ARTEFACTS: ContextVar[tuple[str, ...] | None] = ContextVar(
    "empire_artefacts_joints", default=None
)
# Les fichiers cités recueillis par la porte, ou None.
_RELEVE: ContextVar[list[Path] | None] = ContextVar(
    "empire_fichiers_cites", default=None
)


def se_confond(nom: str | Path, autre: str | Path) -> bool:
    """La copie à plat de `autre` passerait-elle pour celle d'un fichier nommé comme `nom` : le
    même nom, ou `<nom>_<n><suffixe>` ?"""
    p = Path(nom)
    motif = rf"{re.escape(p.stem)}(?:_[0-9]+)?{re.escape(p.suffix)}"
    return re.fullmatch(motif, Path(autre).name) is not None


def copie_de(chemin: str | Path, artefacts: Any) -> str | None:
    """La copie jointe du fichier : la seule entrée d'`artefacts` qui se confond avec son nom,
    et lisible."""
    if not isinstance(artefacts, (list, tuple)):
        return None
    memes = [a for a in artefacts if isinstance(a, str) and se_confond(chemin, a)]
    return memes[0] if len(memes) == 1 and Path(memes[0]).is_file() else None


@contextmanager
def lues_dans(artefacts: Any) -> Iterator[None]:
    """Après la clôture : dans le bloc, un fichier qui manque à son chemin se lit dans sa copie
    parmi `artefacts` (`metadata["artifacts"]` du run clos)."""
    copies = (
        tuple(a for a in artefacts if isinstance(a, str))
        if isinstance(artefacts, list)
        else ()
    )
    jeton = _ARTEFACTS.set(copies)
    try:
        yield
    finally:
        _ARTEFACTS.reset(jeton)


@contextmanager
def releves() -> Iterator[list[Path]]:
    """Les fichiers cités lus dans le bloc, dans l'ordre de lecture."""
    cites: list[Path] = []
    jeton = _RELEVE.set(cites)
    try:
        yield cites
    finally:
        _RELEVE.reset(jeton)


def a_lire(chemin: Path) -> Path:
    """Le fichier à lire : le chemin s'il existe ; sinon, dans `lues_dans`, sa copie jointe ;
    sinon le chemin, qui reste introuvable."""
    copies = _ARTEFACTS.get()
    if copies is None or chemin.exists():
        return chemin
    copie = copie_de(chemin, copies)
    return Path(copie) if copie else chemin


def cite(chemin: Path) -> Path:
    """Un fichier cité par la sortie : relevé dans `releves`, puis lu par `a_lire`."""
    cites = _RELEVE.get()
    if cites is not None:
        cites.append(chemin)
    return a_lire(chemin)
