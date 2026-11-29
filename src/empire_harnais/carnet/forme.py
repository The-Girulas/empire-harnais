"""Le contrôle de la forme du carnet : une raison par manque, chacune nommée par sa clé.

`controler` ne lève jamais : il rend la liste des raisons, vide si le carnet est accepté.
Les preuves (un fichier, une commande, une URL) suivent les mêmes règles pour un fait vérifié
et pour un résultat ; un chemin relatif se lit sous `base`.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.patron.seuils import NIVEAUX

from . import reglages as R
from .rendu import tete

VERSION = 1
CLES = (
    "version", "carte", "niveau", "objectif", "criteres", "statut", "prise_de_poste",
    "progression", "surprises", "decisions", "resultats", "faits",
)  # fmt: skip
ETATS = ("en_cours", "bloque", "en_attente", "fini")
CLES_STATUT = ("etat", "etape", "resume", "prochaine_action", "attend", "maj")
CLES_PRISE = ("lire", "verifier", "etat_connu")
JOURNAUX = {
    "progression": ("ts", "texte"),
    "surprises": ("ts", "texte"),
    "decisions": ("ts", "decision", "raison"),
    "resultats": ("ts", "texte", "preuve"),
}
MARQUES = ("verifie", "rapporte")


def _texte(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _entier(valeur: Any) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def _horodatage(valeur: Any) -> str | None:
    if not isinstance(valeur, str):
        return "une date ISO 8601 est attendue"
    try:
        moment = datetime.fromisoformat(valeur)
    except ValueError:
        return "pas une date ISO 8601"
    return "le fuseau horaire manque" if moment.tzinfo is None else None


def _cles(
    objet: dict[str, Any], attendues: tuple[str, ...], nom: str, facultatives=()
) -> list[str]:
    raisons = [
        f"{nom}.{c} : absent"
        for c in attendues
        if c not in objet and c not in facultatives
    ]
    return raisons + [
        f"{nom}.{c} : clé hors de la forme" for c in objet if c not in attendues
    ]


def _liste_de_textes(valeur: Any, nom: str) -> list[str]:
    if not isinstance(valeur, list) or not valeur:
        return [f"{nom} : une liste non vide est attendue"]
    return [f"{nom}[{i}] : texte vide" for i, v in enumerate(valeur) if not _texte(v)]


def _fichier(preuve: dict[str, Any], base: Path, nom: str) -> list[str]:
    chemin = preuve.get("chemin")
    if not _texte(chemin):
        return [f"{nom}.chemin : texte vide"]
    cible = base / chemin
    if not cible.is_file():
        return [f"{nom}.chemin : fichier absent ({chemin})"]
    attendu = preuve.get("sha256")
    if attendu is None:
        return []
    if not isinstance(attendu, str):
        return [f"{nom}.sha256 : une empreinte hexadécimale est attendue"]
    if hashlib.sha256(cible.read_bytes()).hexdigest() != attendu.lower():
        return [f"{nom}.sha256 : ne correspond pas au fichier {chemin}"]
    return []


def _url(preuve: dict[str, Any], nom: str) -> list[str]:
    url = preuve.get("url")
    if not _texte(url):
        return [f"{nom}.url : texte vide"]
    analyse = urlparse(url.strip())
    if analyse.scheme not in ("http", "https") or not analyse.hostname:
        return [f"{nom}.url : un schéma http ou https et un hôte sont attendus"]
    return []


def _preuve(preuve: Any, base: Path, nom: str) -> list[str]:
    if not isinstance(preuve, dict):
        return [f"{nom} : une preuve (objet) est attendue"]
    nature = preuve.get("nature")
    champs = {
        "fichier": ("nature", "chemin", "sha256"),
        "commande": ("nature", "commande", "sortie"),
        "url": ("nature", "url"),
    }
    if nature not in champs:
        return [f"{nom}.nature : fichier, commande ou url attendus"]
    raisons = [
        f"{nom}.{c} : clé hors de la forme" for c in preuve if c not in champs[nature]
    ]
    if nature == "fichier":
        return raisons + _fichier(preuve, base, nom)
    if nature == "url":
        return raisons + _url(preuve, nom)
    for champ in ("commande", "sortie"):
        if not _texte(preuve.get(champ)):
            raisons.append(f"{nom}.{champ} : texte vide")
    return raisons


def _statut(statut: Any, resultats: Any) -> list[str]:
    if not isinstance(statut, dict):
        return ["statut : un objet est attendu"]
    raisons = _cles(statut, CLES_STATUT, "statut", ("attend",))
    etat = statut.get("etat")
    if "etat" in statut and etat not in ETATS:
        raisons.append(f"statut.etat : {', '.join(ETATS)} attendus")
    etape = statut.get("etape")
    if "etape" in statut and not (_entier(etape) and 1 <= etape <= 12):
        raisons.append("statut.etape : un entier de 1 à 12 est attendu")
    for champ in ("resume", "prochaine_action"):
        if champ in statut and not _texte(statut[champ]):
            raisons.append(f"statut.{champ} : texte vide")
    if "maj" in statut and (faute := _horodatage(statut["maj"])):
        raisons.append(f"statut.maj : {faute}")
    attend = statut.get("attend")
    if etat in ("bloque", "en_attente") and not _texte(attend):
        raisons.append(f"statut.attend : à dire quand l'état est {etat}")
    elif etat in ETATS and etat not in ("bloque", "en_attente") and attend is not None:
        raisons.append(f"statut.attend : absent ou nul quand l'état est {etat}")
    if etat == "fini" and not (isinstance(resultats, list) and resultats):
        raisons.append("resultats : aucun résultat pour un état fini")
    return raisons


def _prise(prise: Any) -> list[str]:
    if not isinstance(prise, dict):
        return ["prise_de_poste : un objet est attendu"]
    raisons = _cles(prise, CLES_PRISE, "prise_de_poste")
    for champ in ("lire", "verifier"):
        if champ in prise:
            raisons += _liste_de_textes(prise[champ], f"prise_de_poste.{champ}")
    if "etat_connu" in prise and not _texte(prise["etat_connu"]):
        raisons.append("prise_de_poste.etat_connu : texte vide")
    return raisons


def _journal(nom: str, entrees: Any, base: Path) -> list[str]:
    if not isinstance(entrees, list):
        return [f"{nom} : une liste est attendue"]
    raisons: list[str] = []
    for i, entree in enumerate(entrees):
        lieu = f"{nom}[{i}]"
        if not isinstance(entree, dict):
            raisons.append(f"{lieu} : un objet est attendu")
            continue
        raisons += _cles(entree, JOURNAUX[nom], lieu)
        if "ts" in entree and (faute := _horodatage(entree["ts"])):
            raisons.append(f"{lieu}.ts : {faute}")
        for champ in JOURNAUX[nom]:
            if (
                champ not in ("ts", "preuve")
                and champ in entree
                and not _texte(entree[champ])
            ):
                raisons.append(f"{lieu}.{champ} : texte vide")
        if "preuve" in entree:
            raisons += _preuve(entree["preuve"], base, f"{lieu}.preuve")
    return raisons


def _fait(fait: Any, origines: list[str], base: Path, lieu: str) -> list[str]:
    if not isinstance(fait, dict):
        return [f"{lieu} : un objet est attendu"]
    marque = fait.get("marque")
    permis = ("id", "enonce", "marque") + (
        ("preuve",) if marque == "verifie" else ("origine",)
    )
    raisons = [f"{lieu}.{c} : clé hors de la forme" for c in fait if c not in permis]
    if not _texte(fait.get("enonce")):
        raisons.append(f"{lieu}.enonce : texte vide")
    elif "\n" in fait["enonce"]:
        raisons.append(f"{lieu}.enonce : un fait tient sur une seule ligne")
    if marque == "verifie":
        if "preuve" not in fait:
            raisons.append(f"{lieu}.preuve : un fait vérifié porte sa preuve")
        else:
            raisons += _preuve(fait["preuve"], base, f"{lieu}.preuve")
    elif marque == "rapporte":
        if "preuve" in fait:
            raisons.append(f"{lieu}.preuve : un fait avec preuve passe verifie")
        if fait.get("origine") not in origines:
            raisons.append(
                f"{lieu}.origine : une origine parmi {', '.join(origines)} est attendue"
            )
    else:
        raisons.append(f"{lieu}.marque : verifie ou rapporte attendus")
    return raisons


def _faits(faits: Any, origines: list[str], base: Path) -> list[str]:
    if not isinstance(faits, list):
        return ["faits : une liste est attendue"]
    raisons: list[str] = []
    vus: set[str] = set()
    for i, fait in enumerate(faits):
        ident = fait.get("id") if isinstance(fait, dict) else None
        if not isinstance(ident, str) or not IDENTIFIANT.fullmatch(ident):
            raisons.append(f"faits[{i}].id : un identifiant court est attendu")
            ident = f"#{i}"
        elif ident in vus:
            raisons.append(f"faits[{ident}].id : identifiant en double")
        vus.add(ident)
        raisons += _fait(fait, origines, base, f"faits[{ident}]")
    return raisons


def _en_tete(carnet: dict[str, Any]) -> list[str]:
    raisons: list[str] = []
    if carnet.get("version") != VERSION or not _entier(carnet.get("version")):
        raisons.append(f"version : {VERSION} attendu")
    carte = carnet.get("carte")
    if not isinstance(carte, str) or not IDENTIFIANT.fullmatch(carte):
        raisons.append("carte : un identifiant court sans espace ni barre est attendu")
    if carnet.get("niveau") not in NIVEAUX:
        raisons.append(f"niveau : {', '.join(NIVEAUX)} attendus")
    if not _texte(carnet.get("objectif")):
        raisons.append("objectif : texte vide")
    if "criteres" in carnet:
        raisons += _liste_de_textes(carnet["criteres"], "criteres")
    return raisons


def _taille_de_tete(
    carnet: dict[str, Any], reglages: dict[str, Any] | None
) -> list[str]:
    maximum = int(R.lire(reglages, "carnet.tete_max"))
    taille = len(tete(carnet, reglages=reglages))
    if taille > maximum:
        return [f"tete : {taille} caractères, au-delà de carnet.tete_max ({maximum})"]
    return []


def controler(
    carnet: Any, *, base: str | Path, reglages: dict[str, Any] | None = None
) -> list[str]:
    """Les raisons du refus ; vide si le carnet est accepté. `base` résout les preuves relatives."""
    if not isinstance(carnet, dict):
        return ["carnet : un objet est attendu"]
    base = Path(base)
    raisons = [f"{c} : clé obligatoire absente" for c in CLES if c not in carnet]
    raisons += [f"{c} : clé hors de la forme" for c in carnet if c not in CLES]
    raisons += _en_tete(carnet)
    if "statut" in carnet:
        raisons += _statut(carnet["statut"], carnet.get("resultats"))
    if "prise_de_poste" in carnet:
        raisons += _prise(carnet["prise_de_poste"])
    for nom in JOURNAUX:
        if nom in carnet:
            raisons += _journal(nom, carnet[nom], base)
    if "faits" in carnet:
        origines = list(R.lire(reglages, "carnet.origines") or [])
        raisons += _faits(carnet["faits"], origines, base)
    if not raisons:
        raisons += _taille_de_tete(carnet, reglages)
    return raisons
