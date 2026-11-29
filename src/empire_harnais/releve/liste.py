"""La liste cochée de la relève (la spécification J1 § 2), lue depuis `liste.yaml`, et son rendu."""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import yaml

LISTE = Path(__file__).with_name("liste.yaml")
FAIT_PAR = ("harnais", "pilote")
COMMANDES = ("appliquer", "defaire", "cloturer")


class ListeInvalide(ValueError):
    """La liste cochée est mal formée."""


@dataclass(frozen=True)
class Point:
    id: str
    texte: str
    fait_par: str
    source: str


@dataclass(frozen=True)
class Etape:
    numero: int
    nom: str
    titre: str
    commande: str
    points: tuple[Point, ...]


def _texte(brut: dict, cle: str, ou: str) -> str:
    valeur = brut.get(cle)
    if not isinstance(valeur, str) or not valeur.strip():
        raise ListeInvalide(f"{ou} : {cle} manquant ou vide")
    return valeur.strip()


def _point(brut: object, ou: str) -> Point:
    if not isinstance(brut, dict):
        raise ListeInvalide(f"{ou} : un point est une table")
    p = Point(*(_texte(brut, c, ou) for c in ("id", "texte", "fait_par", "source")))
    if p.fait_par not in FAIT_PAR:
        raise ListeInvalide(
            f"{ou} ({p.id}) : fait_par vaut {p.fait_par!r}, attendu {FAIT_PAR}"
        )
    return p


def _etape(brut: object, i: int) -> Etape:
    if not isinstance(brut, dict):
        raise ListeInvalide(f"étape {i} : une étape est une table")
    ou = f"étape {brut.get('numero', i)}"
    commande = _texte(brut, "commande", ou)
    if commande not in COMMANDES:
        raise ListeInvalide(f"{ou} : commande {commande!r}, attendu {COMMANDES}")
    points = brut.get("points")
    if not isinstance(points, list):
        raise ListeInvalide(f"{ou} : points doit être une liste")
    numero = brut.get("numero")
    if not isinstance(numero, int):
        raise ListeInvalide(f"{ou} : numero doit être un entier")
    return Etape(
        numero, _texte(brut, "nom", ou), _texte(brut, "titre", ou), commande,
        tuple(_point(p, ou) for p in points),
    )  # fmt: skip


def charger_liste(chemin: str | os.PathLike = LISTE) -> tuple[Etape, ...]:
    """Les étapes, dans l'ordre ; lève ListeInvalide (un identifiant en double compris)."""
    with open(chemin, encoding="utf-8") as f:
        brut = yaml.safe_load(f) or {}
    if not isinstance(brut, dict) or not isinstance(brut.get("etapes"), list):
        raise ListeInvalide("la liste doit porter une clé `etapes` (liste)")
    etapes = tuple(_etape(e, i + 1) for i, e in enumerate(brut["etapes"]))
    vus: set[str] = set()
    for e in etapes:
        for p in e.points:
            if p.id in vus:
                raise ListeInvalide(f"point {p.id!r} en double")
            vus.add(p.id)
    return etapes


def en_texte(
    etapes: Iterable[Etape], coches: Iterable[str] = (), temoins: Iterable[str] = ()
) -> str:
    """La liste cochée, une ligne par point : [x] fait, [t] témoin (commande écrite, non jouée),
    [ ] à faire ; (pilote) pour un geste du pilote."""
    faits, ecrits = set(coches), set(temoins)
    lignes: list[str] = []
    for e in etapes:
        lignes.append(f"{e.numero}. {e.titre} (empire releve {e.commande})")
        for p in e.points:
            case = "[x]" if p.id in faits else ("[t]" if p.id in ecrits else "[ ]")
            qui = " (pilote)" if p.fait_par == "pilote" else ""
            lignes.append(f"   {case} {p.texte}{qui}")
    return "\n".join(lignes)
