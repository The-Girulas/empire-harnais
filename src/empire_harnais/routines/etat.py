"""L'état des routines d'Amadeus : la boîte de la Vigie, les curseurs et les signaux émis.

Un dossier par profil, sur le modèle des curseurs du flux (`flux/reglages.py`,
`dossier_curseurs`) : `$XDG_STATE_HOME/empire-harnais/routines/<profil>-<empreinte du foyer>`,
`~/.local/state` sans `XDG_STATE_HOME`. Il est hors du vault, de tout dépôt et du foyer de
Hermes : ni dans git, ni dans Syncthing, ni dans le point de retour de la relève.

Deux fichiers et un verrou :
- `boite.jsonl` : les alertes, une par ligne, dans l'ordre des dépôts. On n'y fait qu'ajouter ;
  la position d'une alerte dans la boîte fait foi pour l'ordre (jamais l'heure) ;
- `memoire.json` : le curseur de la Vigie, les alertes en attente d'un briefing, la position du
  dernier briefing, les curseurs du suivi et les signaux déjà émis ;
- `verrou` : tout passage (suivi, Vigie, briefing, dépôt) se fait sous ce verrou exclusif.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.kanban import lire_curseur, sauver_curseur, verrou

from . import reglages as R

BOITE = "boite.jsonl"
MEMOIRE = "memoire.json"
VERROU = "verrou"


def dossier_etat(reglages: dict[str, Any], foyer: Path) -> Path:
    """Le dossier d'état du profil dont `foyer` est le HERMES_HOME. Il n'est pas créé.

    Le profil est `default` pour la racine de Hermes, `<nom>` pour `<racine>/profiles/<nom>` ;
    l'empreinte du foyer sépare deux installations qui auraient un profil du même nom. Un
    dossier sous `chemins.empire`, sous `chemins.hermes`, sous le foyer ou dans un dépôt git
    (un `XDG_STATE_HOME` mal posé) est refusé.
    """
    foyer = Path(foyer).expanduser().resolve()
    profil = foyer.name if foyer.parent.name == "profiles" else "default"
    empreinte = hashlib.sha256(str(foyer).encode("utf-8")).hexdigest()[:8]
    brut = os.environ.get("XDG_STATE_HOME") or ""
    base = Path(brut) if os.path.isabs(brut) else Path.home() / ".local" / "state"
    dossier = base / "empire-harnais" / "routines" / f"{profil}-{empreinte}"
    vrai = dossier.resolve()
    interdits = (rg.dossier_empire(reglages), rg.dossier_hermes(reglages), foyer)
    if any(vrai.is_relative_to(d.resolve()) for d in interdits) or any(
        (p / ".git").exists() for p in vrai.parents
    ):
        raise ValueError(
            f"dossier d'état {dossier} : hors du vault, de chemins.hermes et de tout dépôt"
        )
    return dossier


@contextmanager
def tenu(etat: Path) -> Iterator[None]:
    """Le verrou exclusif du dossier d'état, créé au besoin (0700 : il porte les alertes)."""
    Path(etat).mkdir(parents=True, exist_ok=True, mode=0o700)
    with verrou(Path(etat) / VERROU):
        yield


def lire_memoire(etat: Path) -> dict[str, Any]:
    return lire_curseur(Path(etat) / MEMOIRE)


def sauver_memoire(etat: Path, memoire: dict[str, Any]) -> None:
    sauver_curseur(Path(etat) / MEMOIRE, memoire)


def lire_boite(etat: Path) -> list[dict[str, Any]]:
    """Toutes les alertes de la boîte, dans l'ordre ; à lire sous le verrou."""
    chemin = Path(etat) / BOITE
    if not chemin.is_file():
        return []
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lignes if x.strip()]


def ajouter(etat: Path, alertes: list[dict[str, Any]]) -> None:
    """Ajoute des alertes déjà vérifiées à la boîte ; à appeler sous le verrou."""
    if not alertes:
        return
    texte = "".join(
        json.dumps(a, ensure_ascii=False, sort_keys=True) + "\n" for a in alertes
    )
    fd = os.open(Path(etat) / BOITE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        vue = memoryview(texte.encode("utf-8"))
        while vue:
            vue = vue[os.write(fd, vue) :]
    finally:
        os.close(fd)


def _identifiant(nom: str, valeur: Any, facultatif: bool) -> str | None:
    if valeur is None and facultatif:
        return None
    if not isinstance(valeur, str) or not IDENTIFIANT.fullmatch(valeur):
        raise ValueError(f"alerte : {nom} attendu, un identifiant court sans espace")
    return valeur


def alerte_valide(alerte: dict[str, Any]) -> dict[str, Any]:
    """L'alerte telle qu'elle entre dans la boîte : niveau, texte, source, carte, board, sorte."""
    if not isinstance(alerte, dict):
        raise ValueError("alerte : une table est attendue")
    niveau = alerte.get("niveau")
    if niveau not in R.NIVEAUX:
        raise ValueError(f"alerte : niveau {niveau!r}, attendu de N1 à N5")
    texte = alerte.get("texte")
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError("alerte : un texte non vide est attendu")
    propre = {
        "niveau": niveau,
        "texte": texte,
        "source": _identifiant("source", alerte.get("source"), False),
        "carte": _identifiant("carte", alerte.get("carte"), True),
    }
    for champ in ("board", "sorte"):
        if alerte.get(champ) is not None:
            propre[champ] = _identifiant(champ, alerte[champ], False)
    return propre


def deposer(etat: Path, alerte: dict[str, Any]) -> None:
    """Dépose une alerte {niveau: N1 à N5, texte, source, carte facultative} dans la boîte."""
    propre = alerte_valide(alerte)
    with tenu(etat):
        ajouter(etat, [propre])


def boite(etat: Path) -> list[dict[str, Any]]:
    """Toutes les alertes déposées, dans l'ordre ; chacune porte niveau, texte et carte."""
    if not Path(etat).is_dir():
        return []
    with tenu(etat):
        return lire_boite(etat)
