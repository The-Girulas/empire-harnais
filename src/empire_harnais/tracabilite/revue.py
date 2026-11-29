"""R82 : le paquet limité d'une revue d'intention à froid.

L'outil assemble, archive, vérifie et joint la réponse ; il ne lance aucun agent. Le paquet
ne porte que les extraits des pièces nommées, une liste exacte et leurs empreintes.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

from . import reglages as rt

ROLES = ("intention", "reference", "registre", "demonstration")
JALON = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
BORNES = re.compile(r"(.+):(\d+)-(\d+)", re.DOTALL)
PAQUET = "paquet.md"
LISTE = "liste.json"
JOINTE = "jointe.json"


def _sha(donnees: bytes) -> str:
    return hashlib.sha256(donnees).hexdigest()


def _extrait(texte: str, lignes: list[int] | None) -> str:
    if lignes is None:
        return texte
    return "".join(texte.splitlines(keepends=True)[lignes[0] - 1 : lignes[1]])


def _decouper(piece: str) -> tuple[str, list[int] | None]:
    trouve = BORNES.fullmatch(piece)
    if trouve:
        return trouve.group(1), [int(trouve.group(2)), int(trouve.group(3))]
    return piece, None


def _roles(pieces: Mapping[str, Any]) -> dict[str, list[str]]:
    inconnus = [r for r in pieces if r not in ROLES]
    if inconnus:
        raise ValueError(f"rôle inconnu : {', '.join(map(str, inconnus))}")
    rendu: dict[str, list[str]] = {}
    for role in ROLES:
        liste = pieces.get(role) or []
        if isinstance(liste, (str, os.PathLike)):
            liste = [liste]
        rendu[role] = [os.fspath(p) for p in liste]
    manquants = [r for r in ROLES if not rendu[r]]
    if manquants:
        raise ValueError(f"rôle sans pièce : {', '.join(manquants)}")
    return rendu


def _motifs(reglages: dict[str, Any]) -> list[re.Pattern[str]]:
    cle = "secrets.motifs"
    try:
        brut = config.valeur(reglages, cle, config.du_socle(cle)) or []
        return [re.compile(str(m)) for m in brut]
    except re.error as erreur:
        raise ValueError(f"{cle} : motif invalide ({erreur})") from erreur


def _piece(
    reglages: dict[str, Any],
    role: str,
    brut: str,
    zones: list[Path],
    motifs: list[re.Pattern[str]],
) -> tuple[dict[str, Any], str]:
    nom, lignes = _decouper(brut)
    chemin = rt.resoudre(reglages, nom).resolve()
    if rt.dans_une_zone(chemin, zones):
        raise ValueError(f"pièce {brut} : sous une zone interdite")
    if not chemin.is_file():
        raise ValueError(f"pièce {brut} : fichier absent")
    try:
        source = chemin.read_bytes()
        texte = source.decode("utf-8")
    except (OSError, UnicodeDecodeError) as erreur:
        raise ValueError(f"pièce {chemin} : illisible en UTF-8") from erreur
    if lignes is not None:
        total = len(texte.splitlines(keepends=True))
        if not 1 <= lignes[0] <= lignes[1] <= total:
            raise ValueError(f"pièce {brut} : lignes hors du fichier ({total} lignes)")
    extrait = _extrait(texte, lignes)
    if any(m.search(extrait) for m in motifs):
        raise ValueError(f"pièce {chemin} : valeur à forme de secret")
    donnees = extrait.encode("utf-8")
    entree = {
        "role": role,
        "chemin": str(chemin),
        "lignes": lignes,
        "octets": len(donnees),
        "sha256": _sha(donnees),
        "sha256_source": _sha(source),
    }
    return entree, extrait


def _texte_du_paquet(
    jalon: str, questions: list[str], pieces: list[tuple[dict[str, Any], str]]
) -> str:
    sortie = [f"# Revue d'intention à froid : {jalon}\n\n", "Questions :\n\n"]
    sortie += [f"- {q}\n" for q in questions]
    sortie.append("\nPièces :\n\n")
    for entree, _ in pieces:
        bornes = entree["lignes"]
        lignes = f", lignes {bornes[0]}-{bornes[1]}" if bornes else ""
        sortie.append(
            f"- {entree['role']} : {entree['chemin']}{lignes}, sha256 {entree['sha256']}\n"
        )
    for entree, extrait in pieces:
        sortie.append(f"\n## {entree['role']} : {entree['chemin']}\n\n")
        sortie.append(extrait if extrait.endswith("\n") else extrait + "\n")
    return "".join(sortie)


def assembler_revue(
    reglages: dict[str, Any],
    pieces: Mapping[str, Any],
    jalon: str,
    maintenant: dt.datetime | None = None,
) -> Path:
    """Assemble le paquet dans `<archive>/<jalon>-<AAAAMMJJ>T<HHMMSS>Z` ; rend ce dossier."""
    if not isinstance(jalon, str) or not JALON.fullmatch(jalon):
        raise ValueError(f"jalon hors de sa forme : {jalon!r}")
    par_role = _roles(pieces)
    taille_max = rt.taille_max(reglages)
    questions = rt.questions(reglages)
    brut_archive = rt.chemin_ou_nul(reglages, rt.CLE_ARCHIVE)
    archive = (
        rt.resoudre(reglages, brut_archive)
        if brut_archive
        else rt.empire(reglages) / rt.DOSSIER_ARCHIVE_DEFAUT
    )
    if rt.sous(archive, rg.dossier_hermes(reglages).resolve()):
        raise ValueError(f"{rt.CLE_ARCHIVE} : une archive sous chemins.hermes")
    zones, motifs = rt.zones_interdites(reglages), _motifs(reglages)
    retenues = [
        _piece(reglages, role, brut, zones, motifs)
        for role in ROLES
        for brut in par_role[role]
    ]
    date = maintenant or dt.datetime.now(dt.timezone.utc)
    if date.tzinfo is None:
        date = date.replace(tzinfo=dt.timezone.utc)
    date = date.astimezone(dt.timezone.utc).replace(microsecond=0)
    texte = _texte_du_paquet(jalon, questions, retenues).encode("utf-8")
    if len(texte) > taille_max:
        raise ValueError(
            f"{rt.CLE_TAILLE_MAX} : {len(texte)} octets transmis, plus de {taille_max}"
        )
    dossier = archive / f"{jalon}-{date:%Y%m%dT%H%M%SZ}"
    if dossier.exists():
        raise FileExistsError(f"le dossier existe déjà : {dossier}")
    liste = {
        "jalon": jalon,
        "date": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "questions": questions,
        "pieces": [e for e, _ in retenues],
        "paquet": {"fichier": PAQUET, "octets": len(texte), "sha256": _sha(texte)},
    }
    archive.mkdir(parents=True, exist_ok=True)
    dossier.mkdir()
    try:
        (dossier / PAQUET).write_bytes(texte)
        corps = json.dumps(liste, ensure_ascii=False, indent=2) + "\n"
        (dossier / LISTE).write_text(corps, encoding="utf-8")
    except BaseException:
        shutil.rmtree(dossier, ignore_errors=True)
        raise
    return dossier


# ---------------------------------------------------------------- vérifier, joindre


def _liste(dossier: Path) -> dict[str, Any]:
    try:
        liste = json.loads((dossier / LISTE).read_text(encoding="utf-8"))
        forme = isinstance(liste["pieces"], list) and "sha256" in liste["paquet"]
    except (OSError, ValueError, KeyError, TypeError) as erreur:
        raise ValueError(f"{dossier} : liste.json absente ou illisible") from erreur
    if not forme:
        raise ValueError(f"{dossier} : liste.json hors de sa forme")
    return liste


def _source_inchangee(piece: dict[str, Any]) -> bool:
    try:
        texte = Path(piece["chemin"]).read_bytes().decode("utf-8")
        extrait = _extrait(texte, piece["lignes"]).encode("utf-8")
    except (OSError, UnicodeDecodeError, KeyError, TypeError, IndexError):
        return False
    return _sha(extrait) == piece.get("sha256")


def verifier_revue(dossier: str | os.PathLike[str]) -> dict[str, Any]:
    """Le paquet relu a-t-il son empreinte, et chaque source redonne-t-elle son extrait ?"""
    base = Path(dossier)
    liste = _liste(base)
    try:
        donnees = (base / PAQUET).read_bytes()
        intact = _sha(donnees) == liste["paquet"]["sha256"]
    except OSError:
        intact = False
    changees = [p["chemin"] for p in liste["pieces"] if not _source_inchangee(p)]
    return {"paquet_intact": intact, "sources_changees": changees}


def joindre_reponse(
    dossier: str | os.PathLike[str],
    reponse: str | os.PathLike[str],
    reglages: dict[str, Any] | None = None,
) -> Path:
    """Copie la réponse dans le dossier et écrit `jointe.json` ; une seule réponse par paquet."""
    base, source = Path(dossier), Path(reponse)
    if reglages is not None and rt.sous(base, rg.dossier_hermes(reglages).resolve()):
        raise ValueError("un dossier sous chemins.hermes est refusé")
    if not verifier_revue(base)["paquet_intact"]:
        raise ValueError(f"{base} : paquet altéré, la réponse n'est pas jointe")
    if (base / JOINTE).exists() or any(base.glob("reponse*")):
        raise ValueError(f"{base} : une réponse est déjà jointe")
    if not source.is_file():
        raise ValueError(f"{source} : réponse absente")
    donnees = source.read_bytes()
    copie = base / f"reponse{source.suffix}"
    jointe = {
        "fichier": copie.name,
        "sha256": _sha(donnees),
        "paquet_sha256": _sha((base / PAQUET).read_bytes()),
    }
    copie.write_bytes(donnees)
    try:
        corps = json.dumps(jointe, ensure_ascii=False, indent=2) + "\n"
        (base / JOINTE).write_text(corps, encoding="utf-8")
    except BaseException:
        copie.unlink(missing_ok=True)
        raise
    return copie
