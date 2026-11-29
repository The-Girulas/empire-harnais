"""Ce qu'une commande de worker fait partir, vu de la porte du Tableau (W1, R02).

- `Cible` : un fichier qu'un programme lance, à lire avant qu'il parte (un script, un module, un
  `conftest.py`) ;
- `Commande` : une commande shell écrite ailleurs que dans la commande jugée, que le programme
  lance lui-même (une recette de `Makefile`, un script de `package.json`, un alias `!` de git,
  le texte de `watch`, une commande de `system()` en awk) ;
- `Trouve` : la somme de ce qu'une commande fait partir, et de ce qui ne se lit pas.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Cible:
    mot: str  # tel que la commande l'écrit, ou le chemin trouvé par le lanceur
    famille: str | None  # None : le fichier est lancé lui-même (son `#!` dit sa langue)
    nu: bool = False  # un nom sans dossier, cherché dans le PATH


@dataclass(frozen=True)
class Commande:
    nom: str  # ce qui la porte : « Makefile », « package.json (test) », « watch »
    texte: str  # la commande shell que le programme lancera
    brut: str = ""  # le texte entier d'où elle vient, lu par les marqueurs
    chemin: Path | None = None  # le fichier d'où elle vient (contre les boucles)
    dossier: Path | None = (
        None  # le dossier où elle part, s'il n'est pas celui de la séance
    )


@dataclass(frozen=True)
class Trouve:
    cibles: tuple[Cible, ...] = ()
    codes: tuple[
        str, ...
    ] = ()  # le code d'un interpréteur (`python3 -c`), lu comme un code
    commandes: tuple[Commande, ...] = ()
    manques: tuple[str, ...] = ()

    def __add__(self, autre: Trouve) -> Trouve:
        return Trouve(
            self.cibles + autre.cibles,
            self.codes + autre.codes,
            self.commandes + autre.commandes,
            self.manques + autre.manques,
        )


RIEN = Trouve()
