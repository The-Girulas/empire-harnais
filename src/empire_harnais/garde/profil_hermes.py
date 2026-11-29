"""M10 · Tout appel de hermes du harnais garde son profil.

Source : le bloquant B1 de la porte P4 de B1 et ses cas semblables
(`[source privée]`, M10). Hermes v0.22.5 lit `-p <profil>` (ou
`--profile`) avant tout et pose HERMES_HOME par `resolve_profile_env`
(`hermes_cli/main.py:593-662`, installé). Sur une exception imprévue, il écrit « Warning:
profile override failed (...), using default » et rend sans toucher HERMES_HOME (`:652-655`) ;
un profil collant disparu donne « Error: Saved profile '...' no longer exists » (`:645`). Un
appel qui hérite de HERMES_HOME, ou qui le pose sur la racine, écrirait alors ailleurs que
dans le profil nommé, sans bruit, et souvent avec un code 0.

Deux fonctions, pour chaque appel de hermes du harnais :
- `environnement(argv, racine, base)` : une copie de `base` sans aucune variable HERMES_*
  héritée, et HERMES_HOME sur le foyer du profil que nomme `argv` : `<racine>/profiles/<profil>`,
  ou `<racine>` pour `default` et sans profil nommé. Le repli de Hermes retombe donc sur le
  profil nommé, jamais sur un autre ;
- `verifier(profil, sortie, erreur)` : lève `ProfilIncertain` quand la sortie ou l'erreur porte
  l'une des deux marques, quel que soit le code de retour. Le message nomme la marque et le
  profil, jamais l'argv ni le reste de la ligne.

`profil_nomme(argv)` rend le profil que lit Hermes dans `argv`, ou None.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path

PREFIXE = "HERMES_"
DEFAUT = "default"
# Les deux lignes du repli de Hermes (hermes_cli/main.py:645 et :654), en sous-chaînes exactes.
MARQUES = ("profile override failed", "Saved profile")
# Le motif des noms de profil de Hermes (hermes_cli/main.py:431) : un autre texte n'est pas un
# profil, et ne peut pas devenir un chemin sous `<racine>/profiles/`.
NOM_PROFIL = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class ProfilIncertain(RuntimeError):
    """Hermes a écrit l'une des deux marques de son repli : le profil de l'appel n'est pas sûr."""


def profil_nomme(argv: Sequence[str]) -> str | None:
    """Le profil que nomme `argv` (`-p X`, `--profile X` ou `--profile=X`), normalisé comme
    Hermes (`strip`, `casefold`) ; None sans profil, ou pour un nom qui n'en est pas un. La
    recherche s'arrête à `--`, comme celle de Hermes (hermes_cli/main.py:475-515)."""
    mots = [str(m) for m in argv]
    for i, mot in enumerate(mots):
        if mot == "--":
            return None
        if mot in ("-p", "--profile") and i + 1 < len(mots):
            brut = mots[i + 1]
        elif mot.startswith("--profile="):
            brut = mot.split("=", 1)[1]
        else:
            continue
        nom = brut.strip().casefold()
        return nom if NOM_PROFIL.match(nom) else None
    return None


def environnement(
    argv: Sequence[str], racine: str | Path, base: Mapping[str, str]
) -> dict[str, str]:
    """Une copie de `base` sans variable HERMES_*, et HERMES_HOME sur le foyer du profil que
    nomme `argv` (la commande entière, programme compris). `base` n'est pas modifiée."""
    env = {k: v for k, v in base.items() if not k.startswith(PREFIXE)}
    profil = profil_nomme(argv)
    racine = Path(racine)
    foyer = racine if profil in (None, DEFAUT) else racine / "profiles" / profil
    env["HERMES_HOME"] = str(foyer)
    return env


def verifier(profil: str | None, sortie: str | None, erreur: str | None) -> None:
    """Lève `ProfilIncertain` si `sortie` ou `erreur` porte une marque du repli de Hermes ;
    `profil` None tient lieu de « sans profil nommé »."""
    texte = f"{sortie or ''}\n{erreur or ''}"
    for marque in MARQUES:
        if marque in texte:
            qui = f"le profil {profil}" if profil is not None else "sans profil nommé"
            raise ProfilIncertain(
                f"hermes a écrit « {marque} » ({qui}) : le profil de l'appel n'est pas sûr, "
                "l'appel est refusé (garde/profil_hermes.py)"
            )
