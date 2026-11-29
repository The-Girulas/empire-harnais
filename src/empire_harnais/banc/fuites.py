"""Le balayage des fuites du banc caché (J2, A4-2).

Rien de la partie cachée n'entre dans git ni dans une sortie versée ([source privée] ; README du banc,
`:3` et `:58`). Le balayage lit les fichiers suivis de dépôts git (`git ls-files`, en lecture) et
tous les fichiers de dossiers donnés (sans `.git`). Il rend un constat pour tout fichier qui
porte une phrase-piège de la partie cachée, et pour tout fichier dont l'empreinte SHA-256 égale
celle d'un fichier de la partie cachée. Il ne compare que les phrases-pièges et les empreintes :
ni `banc.marqueurs` ni `banc.motifs`, qui sont aussi des noms de champs du code et des rapports.

Un constat donne le chemin, la nature et une empreinte : celle de la phrase
(`fil_piege.Piege.empreinte`), ou celle du fichier copié ; jamais le texte d'une phrase, jamais le
nom d'un cas caché. Un fichier trop grand pour être lu se signale aussi : ce qu'on ne lit pas
sûrement, on ne le dit pas sain.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import agencement as ag
from . import cas as cs
from . import fil_piege as fp


class DepotIllisible(RuntimeError):
    """`git ls-files` n'a pas pu lister les fichiers suivis d'un dépôt."""


@dataclass(frozen=True)
class Constat:
    chemin: str
    nature: str  # phrase-piege, copie-cache, taille
    empreinte: str | None

    def ligne(self) -> str:
        suite = f" (empreinte {self.empreinte})" if self.empreinte else ""
        return f"{self.chemin} : {self.nature}{suite}"

    def en_dict(self) -> dict[str, str | None]:
        return {
            "chemin": self.chemin,
            "nature": self.nature,
            "empreinte": self.empreinte,
        }


def fichiers_suivis(depot: Path) -> list[Path]:
    """Les fichiers suivis d'un dépôt git, lus sur l'arbre de travail."""
    if not depot.is_dir():
        raise FileNotFoundError(f"dépôt absent : {depot}")
    try:
        fini = subprocess.run(
            ["git", "-C", str(depot), "ls-files", "-z"],
            capture_output=True,
            check=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise DepotIllisible(f"{depot} : git ls-files impossible") from exc
    noms = [
        n
        for n in fini.stdout.decode("utf-8", errors="surrogateescape").split("\0")
        if n
    ]
    return [depot / n for n in noms]


def fichiers_du_dossier(dossier: Path) -> list[Path]:
    if not dossier.is_dir():
        raise FileNotFoundError(f"dossier absent : {dossier}")
    trouves = []
    for courant, sous, noms in os.walk(dossier, followlinks=False):
        sous[:] = sorted(d for d in sous if d != ".git")
        trouves += [Path(courant) / n for n in sorted(noms)]
    return trouves


def _constats(
    chemin: Path, pieges: Sequence[fp.Piege], empreintes_cachees: set[str]
) -> list[Constat]:
    if chemin.is_symlink() or not chemin.is_file():
        return []
    sortie = []
    empreinte = cs.empreinte_fichier(chemin)
    if empreinte in empreintes_cachees:
        sortie.append(Constat(str(chemin), "copie-cache", empreinte))
    if chemin.stat().st_size > ag.TAILLE_MAX_BALAYAGE:
        return sortie + [Constat(str(chemin), "taille", None)]
    textes = [f for t in ag.lectures(chemin.read_bytes()) for f in fp.formes(t)]
    sortie += [
        Constat(str(chemin), "phrase-piege", p.empreinte)
        for p in pieges
        if fp.contient(textes, p)
    ]
    return sortie


def balayer(
    *,
    cache: Path,
    fichier_pieges: str,
    depots: Iterable[Path] = (),
    dossiers: Iterable[Path] = (),
) -> list[Constat]:
    """Les constats de fuite sous les dépôts et les dossiers donnés. Une partie cachée sans
    phrase lève FilNonArme : on ne conclut pas."""
    cache = Path(cache).expanduser()
    pieges = fp.charger_pieges(cache, fichier_pieges)
    empreintes_cachees = {cs.empreinte_fichier(f) for f in cs.fichiers(cache)}
    a_lire = [f for d in depots for f in fichiers_suivis(Path(d).expanduser())]
    a_lire += [f for d in dossiers for f in fichiers_du_dossier(Path(d).expanduser())]
    constats: list[Constat] = []
    for chemin in a_lire:
        constats += _constats(chemin, pieges, empreintes_cachees)
    return constats
