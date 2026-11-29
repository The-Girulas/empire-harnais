"""Ce qui se lit comme source (C5-5) : la résolution du chemin, les raisons de refus, la lecture.

Les raisons tombent dans l'ordre de `RAISONS_DE_SOURCE`. Les quatre premières se jugent sur le
chemin seul : le fichier n'est pas ouvert, qu'il existe ou non. L'ouverture est non bloquante et
le type du fichier se lit sur le descripteur ouvert : un tube nommé ou un dossier est refusé
sans attente. Rien n'est écrit, rien n'est lancé, aucune connexion n'est ouverte.
"""

from __future__ import annotations

import os
import re
import stat
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais import config

from .regle import cle

RAISONS_DE_SOURCE = (
    "source_distante",
    "source_interdite",
    "source_hors_racine",
    "source_cachee",
    "source_registre",
    "source_introuvable",
    "source_illisible",
)

# Les trois zones que nulle source ne lit (R20) : la racine de Hermes, le registre personnel,
# la partie cachée du banc. Clés du socle (docs/INTERFACES.md, § 4).
CLES_ZONES = ("chemins.hermes", "chemins.personnel", "chemins.banc_cache")

# Un schéma d'adresse en tête de la valeur (RFC 3986, § 3.1), suivi de `//` : `https://`,
# `file://`... Une page se fige d'abord dans un fichier local.
_SCHEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")


class PasUnFichier(OSError):
    """Le chemin mène à autre chose qu'un fichier ordinaire (dossier, tube nommé...)."""


def resoudre(chemin: str | os.PathLike[str], base: Path) -> Path:
    """`~` développé, relatif à `base` (jamais au dossier courant), liens symboliques suivis.

    Par `os.path.realpath`, ce que fait `Path.resolve()` depuis Python 3.13 : une boucle de
    liens rend le chemin au lieu de lever `RuntimeError`, sous 3.11 et 3.12 comme sous 3.14.
    C'est sa lecture qui échoue (ELOOP) : la source se dit illisible sous chaque version."""
    p = Path(os.path.expanduser(os.fspath(chemin)))
    return Path(os.path.realpath(p if p.is_absolute() else base / p))


def lire_octets(chemin: Path) -> bytes:
    """Les octets d'un fichier ordinaire. Lève `FileNotFoundError` s'il manque, `PasUnFichier`
    si ce n'est pas un fichier ordinaire, une autre `OSError` s'il ne s'ouvre pas."""
    fd = os.open(chemin, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise PasUnFichier(f"pas un fichier ordinaire : {chemin}")
        return f.read()


def zones_interdites(reglages: dict[str, Any]) -> tuple[Path, ...]:
    """Les trois zones des réglages, `~` développé (le défaut du socle pour une clé absente)."""
    return tuple(
        Path(str(config.valeur(reglages, c, config.du_socle(c)))).expanduser()
        for c in CLES_ZONES
    )


def _identite(chemin: Path) -> tuple[int, int] | None:
    try:
        st = os.stat(chemin)
    except (OSError, ValueError):
        return None
    return (st.st_dev, st.st_ino)


@dataclass
class Lecteur:
    """Juge les sources d'un registre ; chaque fichier se lit au plus une fois."""

    registre: Path  # le registre, résolu
    dossier: Path  # le dossier du registre, d'où partent les chemins relatifs
    racine: Path  # résolue
    zones: tuple[Path, ...]  # résolues
    _identites: frozenset[tuple[int, int]] = field(init=False)
    _id_registre: tuple[int, int] | None = field(init=False)
    _lus: dict[Path, tuple[str | None, str]] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        trouvees = (_identite(z) for z in self.zones)
        self._identites = frozenset(x for x in trouvees if x is not None)
        self._id_registre = _identite(self.registre)

    def _interdite(self, chemin: Path) -> bool:
        if any(chemin.is_relative_to(z) for z in self.zones):
            return True
        # Le même dossier sous un autre nom (disque insensible à la casse) : par l'identité.
        if not self._identites:
            return False
        return any(_identite(a) in self._identites for a in (chemin, *chemin.parents))

    def _avant_lecture(self, chemin: Path) -> str | None:
        """Les raisons qui se jugent sans ouvrir le fichier, dans leur ordre."""
        if self._interdite(chemin):
            return "source_interdite"
        if not chemin.is_relative_to(self.racine):
            return "source_hors_racine"
        if any(p.startswith(".") for p in chemin.relative_to(self.racine).parts):
            return "source_cachee"
        # Le registre sous un autre nom (casse, lien dur) : par l'identité.
        if chemin == self.registre or (
            self._id_registre is not None and _identite(chemin) == self._id_registre
        ):
            return "source_registre"
        return None

    def _lire(self, chemin: Path) -> tuple[str | None, str]:
        try:
            octets = lire_octets(chemin)
        except (FileNotFoundError, NotADirectoryError, ValueError):
            return "source_introuvable", ""
        except OSError:
            return "source_illisible", ""
        try:
            return None, cle(octets.decode("utf-8"))
        except UnicodeDecodeError:
            return "source_illisible", ""

    def juger(self, valeur: str) -> tuple[str | None, str]:
        """(raison, clé du texte) : la première raison de refus, ou None et la clé de la source."""
        brut = valeur.strip()
        if _SCHEMA.match(brut):
            return "source_distante", ""
        try:
            chemin = resoudre(brut, self.dossier)
        except (OSError, RuntimeError, ValueError):
            return "source_introuvable", ""
        raison = self._avant_lecture(chemin)
        if raison is not None:
            return raison, ""
        if chemin not in self._lus:
            self._lus[chemin] = self._lire(chemin)
        return self._lus[chemin]


def lecteur(
    registre: Path, racine: Path, zones: Iterable[str | os.PathLike[str]]
) -> Lecteur:
    """Le lecteur d'un registre : `registre` en chemin absolu, `racine` résolue. Les zones et
    le registre se résolvent ici comme dans `resoudre`, `~` développé, par `os.path.realpath` :
    une boucle de liens rend le chemin au lieu de lever `RuntimeError` sous 3.11 et 3.12."""
    resolues = tuple(
        Path(os.path.realpath(os.path.expanduser(os.fspath(z)))) for z in zones
    )
    return Lecteur(Path(os.path.realpath(registre)), registre.parent, racine, resolues)
