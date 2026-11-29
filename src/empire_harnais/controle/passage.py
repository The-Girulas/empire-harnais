"""A3-2 · Les règles de passage d'un général, et son historique d'intensité.

Quatre états : normal, renforcé, réduit, arrêt. Un lot est un verdict sur une carte du général,
accepté ou refusé (A3-8). Les compteurs repartent de zéro à chaque entrée dans un état.

- normal vers renforcé : `vers_renforce.refus` refus parmi les `vers_renforce.sur` derniers
  lots depuis l'entrée en normal ;
- renforcé vers normal : `vers_normal.acceptations` acceptations de suite ;
- renforcé vers l'arrêt : `arret.refus_en_renforce` refus depuis l'entrée en renforcé ;
- `vers_reduit` nul : jamais réduit ; sinon normal vers réduit après `vers_reduit.acceptations`
  acceptations de suite, et réduit vers normal après `reduit_vers_normal.refus` refus ;
- l'arrêt ne se quitte par aucune séquence de lots.

L'historique est un fichier JSONL : chaque lot y ajoute une ligne, jamais récrite. L'état d'un
général se relit en rejouant ses lots depuis sa première ligne, qui porte son état initial.

C10 (R68) : l'historique est mêlé. Une ligne de tirage (`type: tirage`, écrite par la routine
ou la simulation, `controle/historique.py`) ne compte jamais comme un lot. Un lot porte
`type: lot` ; une ligne sans `type` qui porte `resultat` est un lot (les historiques d'avant
C10). Le départ d'un général est sa première ligne : l'état d'avant d'un lot, ou l'intensité
d'un tirage, même si `controle.intensite_initiale_general` a changé depuis.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._commun import RefusControle, reglage

NORMAL, RENFORCE, REDUIT, ARRET = "normal", "renforce", "reduit", "arret"
ETATS = (NORMAL, RENFORCE, REDUIT, ARRET)
ACCEPTE, REFUSE = "accepte", "refuse"
LOTS = (ACCEPTE, REFUSE)
AUCUNE = "aucune transition"
TIRAGE, LOT = "tirage", "lot"


@dataclass(frozen=True)
class _Seuils:
    renforce_refus: int
    renforce_sur: int
    normal_acceptations: int
    reduit_acceptations: int | None
    reduit_vers_normal_refus: int | None
    arret_refus: int


def _entier(table: Any, champ: str, nom: str) -> int:
    valeur = table.get(champ) if isinstance(table, dict) else None
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        raise RefusControle(f"{nom}.{champ} : un entier positif attendu")
    return valeur


def _seuils(reglages: dict[str, Any]) -> _Seuils:
    vers_renforce = reglage(reglages, "controle.passage.vers_renforce")
    vers_normal = reglage(reglages, "controle.passage.vers_normal")
    vers_reduit = reglage(reglages, "controle.passage.vers_reduit")
    arret = reglage(reglages, "controle.passage.arret")
    reduit, retour = None, None
    if vers_reduit is not None:
        reduit = _entier(vers_reduit, "acceptations", "controle.passage.vers_reduit")
        retour = _entier(
            reglage(reglages, "controle.passage.reduit_vers_normal"),
            "refus",
            "controle.passage.reduit_vers_normal",
        )
    return _Seuils(
        renforce_refus=_entier(
            vers_renforce, "refus", "controle.passage.vers_renforce"
        ),
        renforce_sur=_entier(vers_renforce, "sur", "controle.passage.vers_renforce"),
        normal_acceptations=_entier(
            vers_normal, "acceptations", "controle.passage.vers_normal"
        ),
        reduit_acceptations=reduit,
        reduit_vers_normal_refus=retour,
        arret_refus=_entier(arret, "refus_en_renforce", "controle.passage.arret"),
    )


def etat_initial(reglages: dict[str, Any]) -> str:
    """L'état d'un général sans historique : `controle.intensite_initiale_general`."""
    return _etat_valide(
        reglage(reglages, "controle.intensite_initiale_general"),
        "controle.intensite_initiale_general",
    )


def _etat_valide(etat: Any, nom: str) -> str:
    if etat not in ETATS:
        raise RefusControle(f"{nom} « {etat} » : un de {', '.join(ETATS)} attendu")
    return etat


def _lot_valide(lot: Any) -> str:
    if lot not in LOTS:
        raise RefusControle(f"lot « {lot} » : {ACCEPTE} ou {REFUSE} attendu")
    return lot


class _Machine:
    """L'état d'un général et ses compteurs depuis l'entrée dans cet état."""

    def __init__(self, depart: str, seuils: _Seuils):
        self.seuils = seuils
        self.lignes = 0
        self.derniere: tuple[str, Any] | None = None
        self._entrer(depart)

    def _entrer(self, etat: str) -> None:
        self.etat = etat
        self.fenetre: list[str] = []
        self.acceptes_de_suite = 0
        self.refus = 0

    def _vers(self, etat: str, regle: str) -> str:
        self._entrer(etat)
        return regle

    def pas(self, lot: str) -> str:
        """Joue un lot ; rend la règle appliquée."""
        s = self.seuils
        if self.etat == ARRET:
            return AUCUNE
        if lot == ACCEPTE:
            self.acceptes_de_suite += 1
        else:
            self.acceptes_de_suite = 0
            self.refus += 1
        self.fenetre = (self.fenetre + [lot])[-s.renforce_sur :]
        if self.etat == NORMAL:
            if lot == REFUSE and self.fenetre.count(REFUSE) >= s.renforce_refus:
                return self._vers(RENFORCE, "controle.passage.vers_renforce")
            if (
                lot == ACCEPTE
                and s.reduit_acceptations is not None
                and self.acceptes_de_suite >= s.reduit_acceptations
            ):
                return self._vers(REDUIT, "controle.passage.vers_reduit")
        elif self.etat == RENFORCE:
            if lot == REFUSE and self.refus >= s.arret_refus:
                return self._vers(ARRET, "controle.passage.arret")
            if lot == ACCEPTE and self.acceptes_de_suite >= s.normal_acceptations:
                return self._vers(NORMAL, "controle.passage.vers_normal")
        elif self.etat == REDUIT:
            if lot == REFUSE and self.refus >= (s.reduit_vers_normal_refus or 1):
                return self._vers(NORMAL, "controle.passage.reduit_vers_normal")
        return AUCUNE

    def jouer(self, lot: str, carte: Any) -> str:
        """Joue le lot d'une carte ; une transition garde sa règle et sa carte (C10-3)."""
        regle = self.pas(lot)
        if regle != AUCUNE:
            self.derniere = (regle, carte)
        return regle


def passer(
    lots: list[str], reglages: dict[str, Any], depart: str | None = None
) -> list[str]:
    """L'état après chaque lot ; `depart` à None part de l'état initial des réglages."""
    debut = etat_initial(reglages) if depart is None else _etat_valide(depart, "depart")
    machine = _Machine(debut, _seuils(reglages))
    etats = []
    for lot in lots:
        machine.pas(_lot_valide(lot))
        etats.append(machine.etat)
    return etats


# ---------------------------------------------------------------- l'historique


def est_tirage(ligne: dict[str, Any]) -> bool:
    """Une ligne de tirage (C10-2)."""
    return ligne.get("type") == TIRAGE


def est_lot(ligne: dict[str, Any]) -> bool:
    """Une ligne de lot : `type: lot`, ou sans `type` avec `resultat` (avant C10)."""
    genre = ligne.get("type")
    return genre == LOT or (genre is None and "resultat" in ligne)


def _verifier_ligne(ligne: Any, ou: str) -> None:
    if not isinstance(ligne, dict):
        raise RefusControle(f"{ou} : une table JSON attendue")
    if "general" not in ligne:
        raise RefusControle(f"{ou} : general attendu")
    if est_tirage(ligne):
        if "intensite" not in ligne:
            raise RefusControle(f"{ou} : un tirage sans intensite")
    elif est_lot(ligne):
        if "resultat" not in ligne:
            raise RefusControle(f"{ou} : un lot sans resultat")
    else:
        raise RefusControle(
            f"{ou} : ni un tirage (type: tirage) ni un lot (type: lot, ou resultat)"
        )


def lire_historique(chemin: str | Path) -> list[dict[str, Any]]:
    """Les lignes de l'historique, tirages et lots ; un fichier absent est un historique vide."""
    p = Path(chemin)
    if not p.exists():
        return []
    lignes = []
    for numero, texte in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not texte.strip():
            continue
        try:
            ligne = json.loads(texte)
        except json.JSONDecodeError:
            raise RefusControle(
                f"historique {p}, ligne {numero} : JSON illisible"
            ) from None
        _verifier_ligne(ligne, f"historique {p}, ligne {numero}")
        lignes.append(ligne)
    return lignes


def _depart(premiere: dict[str, Any]) -> str:
    if est_tirage(premiere):
        # V2-4 : une observation passée ne fige pas le départ, `intensite_base` le garde.
        base = premiere.get("intensite_base", premiere.get("intensite"))
        return _etat_valide(base, "intensite de la première ligne")
    return _etat_valide(premiere.get("etat_avant"), "etat_avant de la première ligne")


def _rejouer(
    lignes: list[dict[str, Any]], general: str, reglages: dict[str, Any]
) -> _Machine:
    du_general = [x for x in lignes if x["general"] == general]
    depart = _depart(du_general[0]) if du_general else etat_initial(reglages)
    machine = _Machine(depart, _seuils(reglages))
    machine.lignes = len(du_general)
    for ligne in du_general:
        if est_lot(ligne):
            machine.jouer(_lot_valide(ligne["resultat"]), ligne.get("carte"))
    return machine


@dataclass(frozen=True)
class Rejeu:
    """L'état d'un général rejoué : ses lignes, et la règle et la carte de sa dernière
    transition, s'il en a une (C10-3)."""

    etat: str
    lignes: int
    regle: str | None
    carte: Any


def rejouer(
    lignes: list[dict[str, Any]], general: str, reglages: dict[str, Any]
) -> Rejeu:
    """L'état d'un général rejoué des lignes déjà lues de l'historique."""
    machine = _rejouer(lignes, general, reglages)
    regle, carte = machine.derniere or (None, None)
    return Rejeu(machine.etat, machine.lignes, regle, carte)


def etat(chemin: str | Path, general: str, reglages: dict[str, Any]) -> str:
    """L'état d'un général, relu de l'historique en rejouant ses lots depuis le début."""
    return _rejouer(lire_historique(chemin), general, reglages).etat


def ajouter_lot(
    chemin: str | Path,
    general: str,
    carte: str,
    resultat: str,
    reglages: dict[str, Any],
    *,
    revue: str | None = None,
) -> dict[str, Any]:
    """Ajoute la ligne d'un lot à l'historique et la rend ; les octets d'avant restent en tête."""
    _lot_valide(resultat)
    p = Path(chemin)
    machine = _rejouer(lire_historique(p), general, reglages)
    avant = machine.etat
    regle = machine.pas(resultat)
    ligne: dict[str, Any] = {
        "horodatage": horodatage(),
        "type": LOT,
        "general": general,
        "carte": carte,
        "resultat": resultat,
        "etat_avant": avant,
        "etat_apres": machine.etat,
        "regle": regle,
    }
    if revue is not None:
        ligne["revue"] = revue
    _ajouter(p, json.dumps(ligne, ensure_ascii=False) + "\n")
    return ligne


def horodatage() -> str:
    """L'heure UTC d'une ligne, en ISO 8601 au suffixe `Z`."""
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _ajouter(p: Path, texte: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 0:
        with p.open("rb") as f:
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                texte = "\n" + texte
    with p.open("a", encoding="utf-8") as f:
        f.write(texte)
