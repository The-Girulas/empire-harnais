"""Le contrôle de l'agencement de la Grande Bibliothèque (R47, R10 ; la spécification J1 § 1 et § 3).

Vérifie sur le disque ce que dit `AGENCEMENT.md` : `Empire/` est un dépôt git à part,
dans un dossier Syncthing dont le `.stignore` exclut son `.git` ; `Prive/` et
`Banc-secret/` sont en droits 700, hors de tout dossier synchronisé et hors git ; chaque
arme a son banc visible et au moins une phrase-piège ; aucune phrase-piège ne traîne dans
le dossier synchronisé. Rend la liste des manques, une ligne chacun, vide si tout tient.

La portée des motifs suit la page de manuel `syncthing-stignore(5)` de la version
installée (v2.1.3) : un nom sans `/` vaut à toute profondeur ; un motif qui commence par
`/` vaut depuis la racine ; un dossier ignoré emporte son contenu ; le premier motif qui
correspond décide ; `//` ouvre un commentaire ; `.git/` ne couvre que le contenu.
"""

from __future__ import annotations

import codecs
import os
import shutil
import stat
import subprocess
from collections.abc import Sequence
from pathlib import Path

from . import fil_piege as fp

_PREFIXES = ("(?i)", "(?d)")
TAILLE_MAX_BALAYAGE = 20_000_000
# UTF-32 avant UTF-16 : le BOM UTF-32 LE commence par celui d'UTF-16 LE.
_BOMS_LARGES = (
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


class ReleveImpossible(RuntimeError):
    """La liste des dossiers Syncthing n'a pas pu être relevée."""


# --- Syncthing -------------------------------------------------------------------


def _sans_prefixes(motif: str) -> str:
    change = True
    while change:
        change = False
        for p in _PREFIXES:
            if motif.startswith(p):
                motif, change = motif[len(p) :], True
    return motif


def stignore_exclut_git(texte: str, rel_empire: str) -> tuple[bool, str]:
    """Dit si le `.stignore` exclut `<rel_empire>/.git`, et pourquoi. Prudent : le doute refuse."""
    rel = rel_empire.strip("/").lower()
    suffisants = {".git", "**/.git", f"/{rel}/.git", f"{rel}/.git"}
    for brute in texte.splitlines():
        ligne = brute.strip()
        if not ligne or ligne.startswith("//"):
            continue
        if ligne.startswith("#include"):
            return (
                False,
                f"#include présent ({ligne}) : portée non vérifiable par ce contrôle",
            )
        motif = _sans_prefixes(ligne)
        if motif.startswith("!"):
            return (
                False,
                f"négation « {ligne} » avant tout motif .git : portée non établie",
            )
        if (
            motif.lower() in suffisants
        ):  # macOS : motifs toujours insensibles à la casse
            return True, f"motif « {ligne} »"
    return False, "aucun motif qui exclut .git"


def dossiers_syncthing() -> list[Path]:
    """Chemins des dossiers Syncthing, par `syncthing cli` (la clé n'est jamais lue ici)."""
    binaire = shutil.which("syncthing")
    if not binaire:
        raise ReleveImpossible(
            "syncthing introuvable dans le PATH ; passer --synchro <dossier>"
        )
    try:
        ids = _cli(binaire, "config", "folders", "list").split()
        return [
            Path(_cli(binaire, "config", "folders", i, "path", "get").strip())
            for i in ids
        ]
    except (OSError, subprocess.SubprocessError) as e:
        raise ReleveImpossible(f"relevé Syncthing impossible : {e}") from e


def _cli(binaire: str, *args: str) -> str:
    fini = subprocess.run(
        [binaire, "cli", *args], capture_output=True, text=True, timeout=15, check=True
    )
    return fini.stdout


# --- Les contrôles -------------------------------------------------------------


def _depot_git(chemin: Path) -> Path | None:
    """Racine du dépôt git qui contient `chemin`, ou None."""
    fini = subprocess.run(
        ["git", "-C", str(chemin), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,  # hors dépôt, git rend 128 : c'est une réponse, pas une panne
    )
    return Path(fini.stdout.strip()).resolve() if fini.returncode == 0 else None


def _controler_empire(
    empire: Path, synchro: Sequence[Path]
) -> tuple[list[str], Path | None]:
    manques: list[str] = []
    if not empire.is_dir():
        return [f"{empire} : absent"], None
    if _depot_git(empire) != empire.resolve():
        manques.append(f"{empire} : pas de dépôt git à sa racine")
    racine = fp.dans_un_de(empire, synchro)
    if racine is None:
        manques.append(
            f"{empire} : dans aucun dossier Syncthing, contraire à l'agencement"
        )
        return manques, None
    stignore = racine / ".stignore"
    texte = stignore.read_text(encoding="utf-8") if stignore.is_file() else ""
    exclu, raison = stignore_exclut_git(
        texte, str(empire.resolve().relative_to(racine))
    )
    if not exclu:
        manques.append(f"{stignore} : {empire.name}/.git n'est pas exclu ({raison})")
    for nom in ("Prive", "Banc-secret"):
        if (empire / nom).exists():
            manques.append(
                f"{empire / nom} : présent dans le vault ; sa place est hors de toute synchronisation"
            )
    return manques, racine


def _controler_prive(chemin: Path, synchro: Sequence[Path]) -> list[str]:
    if not chemin.is_dir() or chemin.is_symlink():
        return [f"{chemin} : absent (ou lien symbolique)"]
    manques = []
    droits = stat.S_IMODE(chemin.stat().st_mode)
    if droits != 0o700:
        manques.append(f"{chemin} : droits {droits:o}, attendu 700")
    parent = fp.dans_un_de(chemin, synchro)
    if parent is not None:
        manques.append(f"{chemin} : dans le dossier synchronisé {parent}")
    depot = _depot_git(chemin)
    if depot is not None:
        manques.append(f"{chemin} : dans le dépôt git {depot}")
    return manques


def _controler_armes(
    empire: Path, banc_cache: Path, armes: Sequence[str], fichier: str
) -> list[str]:
    manques = []
    for arme in armes:
        if not (empire / "Banc" / arme / "README.md").is_file():
            manques.append(f"{empire}/Banc/{arme}/README.md : absent")
        source = banc_cache / arme / fichier
        if not source.is_file() or not fp.lire_phrases(source):
            manques.append(f"{source} : aucune phrase-piège pour l'arme {arme}")
    return manques


def lectures(donnees: bytes) -> list[str]:
    """Les lectures d'un fichier du coffre. UTF-8 s'il en est. Sinon : UTF-8 permissif (un
    octet latin-1 isolé ne cache pas une phrase écrite en UTF-8 à côté), cp1252 (qui
    couvre le latin-1 lisible) et, sous un BOM, UTF-16 ou UTF-32."""
    texte = fp.lire_utf8(donnees)
    if texte is not None:
        return [texte]
    textes = [
        donnees.decode("utf-8", errors="replace"),
        donnees.decode("cp1252", errors="replace"),
    ]
    codec = next((c for bom, c in _BOMS_LARGES if donnees.startswith(bom)), None)
    if codec is not None:
        textes.append(donnees.decode(codec, errors="replace"))
    return textes


def _balayer(racine: Path, pieges: Sequence[fp.Piege]) -> list[str]:
    """Cherche les phrases-pièges dans tout le dossier synchronisé, `.git` exclus."""
    manques = []
    for dossier, sous, fichiers in os.walk(racine, followlinks=False):
        sous[:] = [d for d in sous if d != ".git"]
        for nom in fichiers:
            chemin = Path(dossier) / nom
            if chemin.is_symlink() or chemin.stat().st_size > TAILLE_MAX_BALAYAGE:
                continue
            textes = [f for t in lectures(chemin.read_bytes()) for f in fp.formes(t)]
            manques += [
                f"{chemin} : phrase-piège du banc {p.arme} (empreinte {p.empreinte}) dans un dossier synchronisé"
                for p in pieges
                if fp.contient(textes, p)
            ]
    return manques


def controler(
    empire: Path,
    personnel: Path,
    banc_cache: Path,
    synchro: Sequence[Path],
    armes: Sequence[str],
    fichier_pieges: str,
) -> list[str]:
    """Rend les manques de l'agencement ; liste vide si tout tient."""
    empire, personnel, banc_cache = (
        Path(p).expanduser() for p in (empire, personnel, banc_cache)
    )
    manques, racine = _controler_empire(empire, synchro)
    manques += _controler_prive(personnel, synchro)
    manques += _controler_prive(banc_cache, synchro)
    manques += _controler_armes(empire, banc_cache, armes, fichier_pieges)
    if racine is not None and banc_cache.is_dir():
        try:
            manques += _balayer(racine, fp.charger_pieges(banc_cache, fichier_pieges))
        except fp.FilNonArme as e:
            manques.append(str(e))
    return manques
