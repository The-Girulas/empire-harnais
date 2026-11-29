"""Les Contraintes Dures : une référence, le contrôle mot pour mot de chaque SOUL (paquet I, I-4 à I-6).

La référence est `contraintes_dures.md`, à côté de ce module : sept lignes, dont la première porte
`{{appel}}`. Une SOUL la recopie sous le titre `## Les Contraintes Dures`, rendue pour son général
(`instance.rendre`). Le contrôle compare ligne à ligne, octet pour octet : un mot, une
ponctuation, une apostrophe typographique ou une espace finale en trop fait refuser.

`verifier_profils` lit les SOUL des profils sous `chemins.hermes` et n'écrit rien.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.marechale import instance

REFERENCE = Path(__file__).resolve().with_name("contraintes_dures.md")
TITRE = "## Les Contraintes Dures"
PREFIXE = "contraintes : "
PROFIL_RACINE = "default"


class ReferenceNonRendue(ValueError):
    """La référence ne se rend pas sous ces réglages : les motifs sont dans `motifs`."""

    def __init__(self, motifs: tuple[str, ...]):
        self.motifs = motifs
        super().__init__(" ; ".join(motifs))


def _lignes_brutes() -> list[str]:
    texte = REFERENCE.read_text(encoding="utf-8")
    return [x for x in texte.split("\n") if x.strip()]


def reference(
    reglages: dict[str, Any] | None = None, general: str | None = None
) -> str:
    """Les sept lignes, jointes par un saut de ligne, sans fin de ligne finale. Brutes sans
    réglages ; rendues pour ce général avec eux (lève `ReferenceNonRendue` si un jeton manque)."""
    brute = "\n".join(_lignes_brutes())
    if reglages is None:
        return brute
    rendu = instance.rendre(brute, reglages, general or "")
    if rendu.texte is None:
        raise ReferenceNonRendue(rendu.motifs)
    return rendu.texte


def _section(texte: str) -> tuple[list[str] | None, str | None]:
    """(lignes de la section, motif) : le corps sous le titre exact, sans ses lignes vides
    d'un bout ni de l'autre."""
    lignes = texte.split("\n")
    titres = [i for i, x in enumerate(lignes) if x == TITRE]
    if not titres:
        return None, f"{PREFIXE}section absente"
    if len(titres) > 1:
        return None, f"{PREFIXE}section en double"
    corps: list[str] = []
    for x in lignes[titres[0] + 1 :]:
        if x.startswith("## "):
            break
        corps.append(x)
    while corps and not corps[0].strip():
        corps.pop(0)
    while corps and not corps[-1].strip():
        corps.pop()
    return corps, None


def ecarts(
    texte: str,
    reglages: dict[str, Any] | None = None,
    general: str | None = None,
) -> list[str]:
    """Les motifs d'écart de la section d'une SOUL à la référence ; `[]` si elle tient."""
    corps, motif = _section(texte)
    if motif:
        return [motif]
    try:
        attendues = reference(reglages, general).split("\n")
    except ReferenceNonRendue as e:
        return [f"{PREFIXE}référence non rendue : {m}" for m in e.motifs]
    if len(corps or []) != len(attendues):
        return [
            f"{PREFIXE}{len(corps or [])} lignes dans la section, "
            f"{len(attendues)} attendues"
        ]
    return [
        f"{PREFIXE}ligne {rang} différente de la référence"
        for rang, (vue, juste) in enumerate(zip(corps or [], attendues), start=1)
        if vue != juste
    ]


# ---------------------------------------------------------------- les profils (I-6)


def _noms(reglages: dict[str, Any]) -> list[str]:
    orchestrateur = config.valeur(reglages, "profils.orchestrateur", PROFIL_RACINE)
    generaux = config.valeur(reglages, "generaux", {}) or {}
    return sorted({str(orchestrateur), *map(str, generaux)})


def _soul(racine: Path, profil: str) -> Path:
    if profil == PROFIL_RACINE:
        return racine / "SOUL.md"
    return racine / "profiles" / profil / "SOUL.md"


def _juger(chemin: Path, reglages: dict[str, Any], profil: str) -> list[str]:
    try:
        texte = chemin.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return [f"{PREFIXE}SOUL absente"]
    except (OSError, UnicodeDecodeError):
        return [f"{PREFIXE}SOUL illisible"]
    return ecarts(texte, reglages, profil)


def verifier_profils(
    reglages: dict[str, Any], profils: list[str] | None = None
) -> dict[str, Any]:
    """Le rapport du contrôle des SOUL : une entrée `{profil, soul, ecarts, tient}` par profil.
    Lecture seule. Sans liste : `profils.orchestrateur` et les clés de `generaux`, triés."""
    brut = config.valeur(reglages, "chemins.hermes", config.du_socle("chemins.hermes"))
    racine = Path(os.path.expanduser(str(brut)))
    entrees: list[dict[str, Any]] = []
    for profil in profils if profils is not None else _noms(reglages):
        if not profil or "/" in profil or profil in (".", ".."):
            chemin, motifs = (
                racine / "profiles" / "?",
                [f"{PREFIXE}nom de profil refusé"],
            )
        else:
            chemin = _soul(racine, profil)
            motifs = _juger(chemin, reglages, profil)
        entrees.append(
            {
                "profil": profil,
                "soul": str(chemin),
                "ecarts": motifs,
                "tient": not motifs,
            }
        )
    tenus = sum(1 for e in entrees if e["tient"])
    return {
        "reference_sha256": hashlib.sha256(REFERENCE.read_bytes()).hexdigest(),
        "profils": entrees,
        "tenus": tenus,
        "non_tenus": len(entrees) - tenus,
    }
