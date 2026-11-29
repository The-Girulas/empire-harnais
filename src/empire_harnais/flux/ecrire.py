"""L'écrivain unique du flux d'événements (docs/INTERFACES.md, § 6 ; EX-074, EX-075).

Une ligne JSON par événement dans `<chemins.flux>/AAAA-MM-JJ.jsonl`. Seuls les champs du
contrat passent, chacun sous une forme bornée qui ne peut pas porter de contenu (texte de
message, argument d'outil, chemin, secret). L'écriture se fait sous verrou de fichier, en
un seul appel `write` sur un descripteur en ajout : plusieurs profils dans un processus et
plusieurs processus donnent des lignes entières.
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

CHAMPS: tuple[str, ...] = (
    "ts",
    "profil",
    "board",
    "carte",
    "etape",
    "porte",
    "type",
    "statut",
    "duree_ms",
    "outil",
    "modele",
    "fournisseur",  # R45 (B5b) : le fournisseur d'un appel de modèle, un identifiant court
    "tokens_entree",
    "tokens_sortie",
    "cout_usd",
    "source",
)
OBLIGATOIRES = ("type", "source")
ENTIERS = ("duree_ms", "tokens_entree", "tokens_sortie")
REELS = ("cout_usd",)

# Un identifiant : pas d'espace, pas de barre oblique, borné. Rien d'autre ne passe.
IDENTIFIANT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:@+-]{0,127}")
# Un nom de modèle peut porter une barre oblique (fournisseur/modèle).
MODELE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:@+/-]{0,159}")
FORMATS = {champ: IDENTIFIANT for champ in CHAMPS} | {"modele": MODELE}

_verrou_local = threading.Lock()


class EvenementRefuse(ValueError):
    """Événement refusé : la liste des raisons, une par champ fautif."""

    def __init__(self, raisons: list[str]):
        self.raisons = raisons
        super().__init__("événement refusé : " + " ; ".join(raisons))


def maintenant_iso() -> str:
    """Horodatage ISO 8601 avec fuseau local, à la milliseconde."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _verifier_ts(valeur: Any) -> str | None:
    if not isinstance(valeur, str):
        return "ts : une chaîne ISO 8601 est attendue"
    try:
        moment = datetime.fromisoformat(valeur)
    except ValueError:
        return f"ts : {valeur[:40]!r} n'est pas ISO 8601"
    if moment.tzinfo is None:
        return "ts : le fuseau horaire manque"
    return None


def _verifier_nombre(champ: str, valeur: Any) -> str | None:
    if isinstance(valeur, bool):
        return f"{champ} : un nombre est attendu, pas un booléen"
    if champ in ENTIERS and not isinstance(valeur, int):
        return f"{champ} : un entier est attendu"
    if champ in REELS and not isinstance(valeur, (int, float)):
        return f"{champ} : un nombre est attendu"
    if isinstance(valeur, float) and not math.isfinite(valeur):
        return f"{champ} : nombre non fini"
    if valeur < 0:
        return f"{champ} : nombre négatif"
    return None


def _verifier_texte(champ: str, valeur: Any) -> str | None:
    if champ == "etape" and isinstance(valeur, int) and not isinstance(valeur, bool):
        return None if valeur >= 0 else "etape : nombre négatif"
    if not isinstance(valeur, str):
        return f"{champ} : une chaîne est attendue"
    if not FORMATS[champ].fullmatch(valeur):
        return f"{champ} : forme refusée (identifiant court sans espace attendu)"
    return None


def _verifier_champ(champ: str, valeur: Any) -> str | None:
    if champ == "ts":
        return _verifier_ts(valeur)
    if champ in ENTIERS or champ in REELS:
        return _verifier_nombre(champ, valeur)
    return _verifier_texte(champ, valeur)


def _interdits(evenement: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    """Secrets et chemins vers Prive/, cherchés dans toute valeur texte."""
    motifs = [re.compile(m) for m in rg.motifs_secrets(reglages)]
    personnel = str(rg.dossier_personnel(reglages))
    raisons = []
    for champ, valeur in evenement.items():
        if not isinstance(valeur, str):
            continue
        if any(m.search(valeur) for m in motifs):
            raisons.append(f"{champ} : ressemble à un secret")
        if personnel in valeur or "Prive/" in valeur:
            raisons.append(f"{champ} : chemin vers Prive/")
    return raisons


def valider(evenement: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    """Liste des manques et des refus ; vide si l'événement peut entrer au flux."""
    if not isinstance(evenement, dict):
        return ["l'événement doit être un dictionnaire"]
    raisons = [
        f"{c} : champ hors de la liste du flux" for c in evenement if c not in CHAMPS
    ]
    raisons += [
        f"{c} : champ obligatoire absent" for c in OBLIGATOIRES if c not in evenement
    ]
    for champ in CHAMPS:
        if champ in evenement:
            raison = _verifier_champ(champ, evenement[champ])
            if raison:
                raisons.append(raison)
    return raisons + _interdits(evenement, reglages)


def _dossier_sur(reglages: dict[str, Any]) -> Path:
    """Le dossier du flux ; jamais sous Prive/ ; son parent doit exister."""
    dossier = rg.dossier_flux(reglages)
    personnel = rg.dossier_personnel(reglages)
    if dossier.resolve().is_relative_to(personnel.resolve()):
        raise EvenementRefuse([f"chemins.flux : {dossier} est sous Prive/"])
    if not dossier.parent.is_dir():
        raise FileNotFoundError(f"dossier parent du flux absent : {dossier.parent}")
    dossier.mkdir(exist_ok=True)
    return dossier


def _ajouter(dossier: Path, nom: str, ligne: bytes) -> None:
    """Ajout d'une ligne entière : verrou exclusif sur le fichier du jour lui-même (aucun
    fichier de verrou à côté), et verrou de fil pour les crochets d'un même processus."""
    with _verrou_local:
        fd = os.open(dossier / nom, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            vue = memoryview(ligne)
            while vue:
                vue = vue[os.write(fd, vue) :]
        finally:
            os.close(fd)


def ecrire(evenement: dict[str, Any], reglages: dict[str, Any] | None = None) -> Path:
    """Seule porte d'écriture du flux. Rend le fichier écrit ; lève EvenementRefuse sinon."""
    if reglages is None:
        reglages = config.charger()
    complet = dict(evenement) if isinstance(evenement, dict) else evenement
    if isinstance(complet, dict) and "ts" not in complet:
        complet["ts"] = maintenant_iso()
    raisons = valider(complet, reglages)
    if raisons:
        raise EvenementRefuse(raisons)
    dossier = _dossier_sur(reglages)
    ordonne = {c: complet[c] for c in CHAMPS if c in complet}
    ligne = json.dumps(ordonne, ensure_ascii=False, separators=(",", ":")) + "\n"
    nom = f"{datetime.fromisoformat(complet['ts']).date().isoformat()}.jsonl"
    _ajouter(dossier, nom, ligne.encode("utf-8"))
    return dossier / nom
