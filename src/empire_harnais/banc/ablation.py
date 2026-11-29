"""« La retirer causerait-elle une erreur ? » sur chaque ligne permanente d'un SOUL (V2-8, V28-10 ; EX-082, P41).

Une ligne permanente est une ligne non vide du SOUL, hors des titres (`#`), hors d'un en-tête `---`
de tête, et hors de la section `Les Contraintes Dures`, gelée mot pour mot. `variantes` écrit une
variante du SOUL par ligne permanente, cette seule ligne en moins ; `juger` dit, pour chaque
variante notée par `orchestrateur.noter`, si son retrait cause une erreur, et ce qu'il coûte. Rien
n'est retiré par le code : le jugement est une proposition.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SECTION_GELEE = "les contraintes dures"


@dataclass(frozen=True)
class Ligne:
    rang: int
    numero: int
    empreinte: str


@dataclass(frozen=True)
class Variante:
    ligne: Ligne
    dossier: Path


def _decouper(texte: str) -> list[str]:
    """Les lignes avec leur fin ; seul `\\n` sépare, pour que la variante garde les octets."""
    morceaux = texte.split("\n")
    lignes = [m + "\n" for m in morceaux[:-1]]
    return lignes + ([morceaux[-1]] if morceaux[-1] else [])


def _titre(ligne: str) -> tuple[int, str] | None:
    """Le niveau et le texte d'un titre `#`, ou None."""
    brut = ligne.strip()
    niveau = len(brut) - len(brut.lstrip("#"))
    if niveau == 0 or (len(brut) > niveau and brut[niveau] not in " \t"):
        return None
    return niveau, brut[niveau:].strip()


def _norme(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn").casefold()


def _fin_de_l_en_tete(lignes: list[str]) -> int:
    """Le nombre de lignes de l'en-tête `---` de tête (0 s'il n'y en a pas)."""
    if not lignes or lignes[0].strip() != "---":
        return 0
    for i in range(1, len(lignes)):
        if lignes[i].strip() == "---":
            return i + 1
    return 0


def lignes_permanentes(texte: str) -> list[Ligne]:
    lignes = _decouper(texte)
    debut = _fin_de_l_en_tete(lignes)
    gelee: int | None = (
        None  # le niveau du titre de la section gelée, tant qu'elle dure
    )
    permanentes: list[Ligne] = []
    for numero, brute in enumerate(lignes, 1):
        if numero <= debut:
            continue
        contenu = brute.rstrip("\n").rstrip("\r")
        titre = _titre(contenu)
        if titre is not None:
            niveau, intitule = titre
            if gelee is not None and niveau <= gelee:
                gelee = None
            if gelee is None and _norme(intitule) == SECTION_GELEE:
                gelee = niveau
            continue
        if gelee is not None or not contenu.strip():
            continue
        empreinte = hashlib.sha256(contenu.encode("utf-8")).hexdigest()
        permanentes.append(Ligne(len(permanentes) + 1, numero, empreinte))
    return permanentes


def variantes(soul: Path | str, sortie: Path | str) -> list[Variante]:
    """Une variante par ligne permanente sous `<sortie>/<rang>-<empreinte[:12]>/SOUL.md`, et
    `<sortie>/index.json`. Une sortie qui existe et n'est pas vide lève ValueError."""
    sortie = Path(sortie).expanduser()
    if sortie.exists() and (not sortie.is_dir() or any(sortie.iterdir())):
        raise ValueError(f"{sortie} existe et n'est pas vide : rien n'est écrit")
    texte = Path(soul).expanduser().read_bytes().decode("utf-8")
    lignes = _decouper(texte)
    permanentes = lignes_permanentes(texte)
    sortie.mkdir(parents=True, exist_ok=True)
    rendues = []
    for ligne in permanentes:
        dossier = sortie / f"{ligne.rang:02d}-{ligne.empreinte[:12]}"
        dossier.mkdir()
        reste = "".join(c for i, c in enumerate(lignes, 1) if i != ligne.numero)
        (dossier / "SOUL.md").write_text(reste, encoding="utf-8", newline="")
        rendues.append(Variante(ligne, dossier))
    index = [
        {
            "rang": v.ligne.rang,
            "numero": v.ligne.numero,
            "empreinte": v.ligne.empreinte,
            "dossier": v.dossier.name,
        }
        for v in rendues
    ]
    (sortie / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return rendues


def _taux(rapport: dict[str, Any]) -> float:
    valeur = rapport.get("taux_reussite")
    return float(valeur) if isinstance(valeur, (int, float)) else 0.0


def juger(base: dict[str, Any], variantes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Pour chaque variante : un retrait qui cause une erreur (une régression, ou un taux plus
    bas), ses régressions, l'écart de taux et de jetons ; et les variantes retirables."""
    reussis_base = set(base.get("reussis") or ())
    jetons_base = base.get("jetons")
    lignes = []
    for nom in sorted(variantes):
        rapport = variantes[nom]
        regressions = sorted(reussis_base - set(rapport.get("reussis") or ()))
        delta = _taux(rapport) - _taux(base)
        jetons = rapport.get("jetons")
        lignes.append(
            {
                "variante": nom,
                "causerait_erreur": bool(regressions) or delta < -1e-9,
                "regressions": regressions,
                "delta_taux": delta,
                "delta_jetons": (
                    jetons - jetons_base
                    if jetons is not None and jetons_base is not None
                    else None
                ),
            }
        )
    return {
        "lignes": lignes,
        "retirables": [
            ligne["variante"] for ligne in lignes if not ligne["causerait_erreur"]
        ],
    }
