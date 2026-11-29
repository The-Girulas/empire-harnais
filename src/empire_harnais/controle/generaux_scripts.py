"""R19 : aucun script n'écrit directement à un bot, sauf `watchdog.sh` (J3, C7-14 à C7-19).

La recherche lit, sous `chemins.hermes`, les scripts (`scripts/`) et les skills (`skills/`) de la
racine et de chaque profil ; hors de `chemins.hermes`, chaque script nommé par le relevé de la
crontab et chaque `--racine`. Tout fichier, à toute profondeur, sauf les fichiers et dossiers
cachés, `__pycache__`, `node_modules` et les dossiers `venv*`. Un fichier atteint deux fois est
lu une fois : son origine est la première de l'ordre `scripts`, `skills`, `crontab`, `racine`.

Deux sortes de voies d'écriture. Les voies de commande se lisent par `pulse.appels.detecter` :
prises dans une commande, elles écrivent ; ailleurs (une consigne, une docstring), elles citent.
Les voies d'adresse se cherchent dans le texte entier : chaque occurrence écrit, car `detecter`
saute une chaîne Python d'un seul jeton, et une adresse passée à un client HTTP lui échapperait.
Le texte d'un script n'est jamais recopié : seulement le motif trouvé, masqué.

Un fichier n'est jamais compté lu sans avoir été lu. Un fichier de plus de
`pulse.appels.TAILLE_MAX` octets, que `detecter` saute, ou un fichier qui ne s'ouvre pas, va
dans `non_lus` avec sa raison, hors de `fichiers_lus`, et la commande rend 1.

Un fichier de secrets n'est jamais ouvert (intégration de J3, controleur-c7.json, mineure 1) :
un nom de `NOMS_SECRETS`, ou un dossier `DOSSIER_SECRETS` sur son chemin, tel qu'écrit ou
résolu, la casse ignorée. Il est compté par son nom seul : `non_lus`, raison `secret`.
"""

from __future__ import annotations

import os
import re
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.pulse import appels
from empire_harnais.pulse.masque import masquer_texte

from .generaux_commun import (
    ErreurUsage,
    dossier_donne,
    fichier_donne,
    lire_texte,
    profils_hermes,
    rendu,
)
from .generaux_declencheurs import lire_crontab, lire_routines

# Les voies de commande. `hermes_chat` : le motif de `pulse.motifs_modele`
# (`pulse/defauts.yaml`), `hermes … chat` ou `hermes … -z`. `hermes_send` : `hermes [-p <profil>]
# send`, sauf `send --list`, qui liste seulement. `carte` : la voie conforme, une carte créée en
# ligne de commande (`[source privée]`, J3, « Les scripts »).
VOIES_COMMANDE = (
    (
        "hermes_chat",
        r"\bhermes\b(?:\s+(?!send\b|cron\b|kanban\b|webhook\b)\S+){0,6}?\s+(?:chat|-z)\b",
    ),
    (
        "hermes_send",
        r"\bhermes\b(?:\s+(?:-p|--profile)[\s=]+\S+)?\s+send\b(?!\s+--list\b)",
    ),
    (
        "carte",
        (
            r"\bhermes\b(?:\s+(?!chat\b|send\b|-z\b)\S+){0,6}?\s+kanban\b"
            r"(?:\s+\S+){0,6}?\s+create\b"
        ),
    ),
)
VOIE_CARTE = "carte"
# Les voies d'adresse : les API de Discord et de Telegram, et les rouages de Hermes que
# `deliver-repair.py` et `handoff.py` employaient (`[source privée]`).
VOIES_ADRESSE = (
    ("api_discord", re.compile(r"discord(?:app)?\.com/api")),
    ("api_telegram", re.compile(r"api\.telegram\.org/bot")),
    ("relais_bot", re.compile(r"bot_mode_dm|bot_relay")),
)
VOIES_ECRITURE = (
    "hermes_chat",
    "hermes_send",
    *(voie for voie, _ in VOIES_ADRESSE),
)
# L'exception de R19 : le gardien externe, qui alerte par `hermes send` (`[source privée]`, R19).
GARDIEN = "watchdog.sh"
VOIE_GARDIEN = "hermes_send"
DOSSIERS_SAUTES = frozenset(("__pycache__", "node_modules", ".venv"))
PREFIXE_VENV = "venv"
RANG_ORIGINE = {"scripts": 0, "skills": 1, "crontab": 2, "racine": 3}
STATUTS_SIGNALES = ("direct", "exception", "explique")
# Les raisons d'un fichier non lu : plus gros que la borne de `detecter`, ou qui ne s'ouvre pas.
NON_LU_TROP_GROS = "trop_gros"
NON_LU_ILLISIBLE = "illisible"
NON_LU_SECRET = "secret"
# Les fichiers de secrets, jamais ouverts : ces noms, et tout fichier sous un dossier de ce nom.
NOMS_SECRETS = frozenset((".env", "credentials.json", "token.json", "auth.json"))
DOSSIER_SECRETS = "secrets"


# ---------------------------------------------------------------- ce qui est lu


def _saute(nom: str) -> bool:
    return nom.startswith((".", PREFIXE_VENV)) or nom in DOSSIERS_SAUTES


def parcourir(racine: Path) -> list[Path]:
    """Chaque fichier ordinaire sous `racine`, hors des cachés et des dossiers sautés."""
    if not racine.is_dir():
        return []
    trouves: list[Path] = []
    vus: set[str] = set()
    for dossier, sous, fichiers in os.walk(racine, followlinks=True):
        reel = os.path.realpath(dossier)
        if reel in vus:
            sous[:] = []
            continue
        vus.add(reel)
        sous[:] = sorted(d for d in sous if not _saute(d))
        for nom in sorted(fichiers):
            chemin = Path(dossier) / nom
            if not nom.startswith(".") and chemin.is_file():
                trouves.append(chemin)
    return trouves


class Recolte:
    """Les fichiers lus, chacun une fois, par son chemin réel : origine, profil, déclencheurs."""

    def __init__(self) -> None:
        self.fichiers: dict[str, dict[str, Any]] = {}

    def ajouter(self, chemin: Path, origine: str, profil: str | None) -> dict[str, Any]:
        cle = os.path.realpath(chemin)
        present = self.fichiers.get(cle)
        if present is None:
            present = {"chemin": chemin, "origine": origine, "profil": profil}
            self.fichiers[cle] = {**present, "declencheurs": []}
        elif RANG_ORIGINE[origine] < RANG_ORIGINE[present["origine"]]:
            self.fichiers[cle] = {**present, "origine": origine, "profil": profil}
        return self.fichiers[cle]

    def poser(
        self,
        chemin: Path,
        declencheur: dict[str, Any],
        origine: str,
        profil: str | None,
    ) -> None:
        fichier = self.ajouter(chemin, origine, profil)
        if declencheur not in fichier["declencheurs"]:
            fichier["declencheurs"].append(dict(declencheur))


# ---------------------------------------------------------------- les écritures


def _secret(parties: tuple[str, ...]) -> bool:
    noms = [p.casefold() for p in parties]
    return bool(noms) and (noms[-1] in NOMS_SECRETS or DOSSIER_SECRETS in noms[:-1])


def secret(chemin: Path) -> bool:
    """Le fichier est-il un fichier de secrets, par son chemin tel qu'écrit ou résolu ? Rien
    n'est ouvert : le chemin résolu se lit par `os.path.realpath`."""
    return _secret(chemin.parts) or _secret(Path(os.path.realpath(chemin)).parts)


def lire(chemin: Path) -> tuple[str | None, str | None]:
    """(texte, None) pour un fichier lu ; (None, raison) pour un fichier qui ne l'est pas. Un
    fichier de secrets n'est pas ouvert."""
    if secret(chemin):
        return None, NON_LU_SECRET
    try:
        if chemin.stat().st_size > appels.TAILLE_MAX:
            return None, NON_LU_TROP_GROS
        return lire_texte(chemin), None
    except OSError:
        return None, NON_LU_ILLISIBLE


def _adresses(texte: str | None, secrets: list[str]) -> list[dict[str, Any]]:
    if texte is None:
        return []
    return [
        {
            "voie": voie,
            "motif": masquer_texte(m.group(0), secrets),
            "ligne": texte.count("\n", 0, m.start()) + 1,
        }
        for voie, motif in VOIES_ADRESSE
        for m in motif.finditer(texte)
    ]


def examiner(
    chemin: Path, secrets: list[str], texte: str | None = None
) -> dict[str, list[dict[str, Any]]]:
    """Les écritures, les citations et les branchements d'un fichier ; motifs masqués. `texte`
    est celui du fichier, déjà lu ; sans lui, le fichier est lu ici. Un fichier de secrets
    n'est pas ouvert : rien n'y est trouvé."""
    if secret(chemin):
        return {"ecritures": [], "citations": [], "branchements": []}
    if texte is None:
        texte, _ = lire(chemin)
    chaines = [{"motif": motif, "chaine": voie} for voie, motif in VOIES_COMMANDE]
    trouve: dict[str, list[dict[str, Any]]] = {
        "ecritures": [],
        "citations": [],
        "branchements": [],
    }
    vus: set[tuple[str, str, bool]] = set()
    for detection in appels.detecter(chemin, [], chaines):
        voie, direct = detection["chaine"], bool(detection["direct"])
        motif = masquer_texte(detection["motif"], secrets)
        if (voie, motif, direct) in vus:
            continue
        vus.add((voie, motif, direct))
        if voie == VOIE_CARTE:
            if direct:
                trouve["branchements"].append({"voie": voie, "motif": motif})
        else:
            sorte = "ecritures" if direct else "citations"
            trouve[sorte].append({"voie": voie, "motif": motif})
    trouve["ecritures"] += _adresses(texte, secrets)
    return trouve


# ---------------------------------------------------------------- les explications


def _texte(valeur: Any) -> bool:
    return isinstance(valeur, str) and bool(valeur.strip())


def _explication(rang: int, entree: Any) -> dict[str, Any]:
    if not isinstance(entree, dict):
        raise ErreurUsage(f"--explications : l'entrée {rang} n'est pas une table")
    manques = [champ for champ in ("chemin", "raison") if not _texte(entree.get(champ))]
    if manques:
        raise ErreurUsage(
            f"--explications : l'entrée {rang} sans {' ni '.join(manques)}"
        )
    voie = entree.get("voie")
    if voie is not None and voie not in VOIES_ECRITURE:
        attendu = ", ".join(VOIES_ECRITURE)
        raise ErreurUsage(
            f"--explications : l'entrée {rang}, voie inconnue (une de {attendu} attendue)"
        )
    return {"chemin": entree["chemin"], "voie": voie, "raison": entree["raison"]}


def lire_explications(brut: str | None) -> list[dict[str, Any]]:
    """Les explications de `--explications` : `{chemin, voie, raison}`, chemin en fnmatch."""
    if brut is None:
        return []
    fichier = fichier_donne(brut, "--explications")
    try:
        donnees = yaml.safe_load(lire_texte(fichier))
    except yaml.YAMLError:
        raise ErreurUsage(
            f"--explications illisible : {brut} (du YAML valide attendu)"
        ) from None
    liste = donnees.get("explications") if isinstance(donnees, dict) else None
    if not isinstance(liste, list):
        raise ErreurUsage(
            f"--explications mal formé : {brut} (une liste « explications » attendue)"
        )
    return [_explication(rang, e) for rang, e in enumerate(liste, start=1)]


def _raison(chemin: str, voie: str, explications: list[dict[str, Any]]) -> str | None:
    for e in explications:
        if fnmatchcase(chemin, e["chemin"]) and e["voie"] in (None, voie):
            return e["raison"]
    return None


# ---------------------------------------------------------------- le statut


def qualifier(
    chemin: str, nom: str, ecritures: list[dict[str, Any]], explications: list
) -> tuple[list[dict[str, Any]], str]:
    """Les écritures marquées (`explique`, `raison`) et le statut du fichier."""
    gardien = (
        nom == GARDIEN
        and bool(ecritures)
        and all(e["voie"] == VOIE_GARDIEN for e in ecritures)
    )
    marquees = []
    for e in ecritures:
        raison = _raison(chemin, e["voie"], explications)
        marque = {**e, "explique": raison is not None}
        marquees.append({**marque, "raison": raison} if raison is not None else marque)
    if not gardien and any(not e["explique"] for e in marquees):
        return marquees, "direct"
    if gardien:
        return marquees, "exception"
    if marquees:
        return marquees, "explique"
    return marquees, "conforme"


def juger_fichier(
    fichier: dict[str, Any], secrets: list[str], explications: list
) -> dict[str, Any]:
    """Le fichier jugé ; un fichier non lu porte sa `raison` au lieu de ses écritures."""
    chemin = rendu(fichier["chemin"])
    commun = {
        "chemin": chemin,
        "origine": fichier["origine"],
        "profil": fichier["profil"],
        "declencheurs": list(fichier["declencheurs"]),
    }
    texte, raison = lire(fichier["chemin"])
    if raison is not None:
        return {**commun, "raison": raison}
    trouve = examiner(fichier["chemin"], secrets, texte)
    ecritures, statut = qualifier(
        chemin, fichier["chemin"].name, trouve["ecritures"], explications
    )
    return {
        **commun,
        "ecritures": ecritures,
        "citations": trouve["citations"],
        "branchements": trouve["branchements"],
        "statut": statut,
    }


# ---------------------------------------------------------------- le rapport


def _signale(fichier: dict[str, Any]) -> bool:
    return any(
        fichier[cle]
        for cle in ("ecritures", "citations", "branchements", "declencheurs")
    )


def chercher(
    racine_hermes: Path,
    options: dict[str, Any],
    secrets: list[str],
) -> dict[str, Any]:
    """Le rapport de R19. `options` : `crontab` (ou None), `racines`, `explications` (ou None)."""
    explications = lire_explications(options.get("explications"))
    brut_crontab = options.get("crontab")
    crontab = fichier_donne(brut_crontab, "--crontab") if brut_crontab else None
    racines = [dossier_donne(r, "--racine") for r in options.get("racines") or []]
    profils = profils_hermes(racine_hermes)
    recolte = Recolte()
    for sorte in ("scripts", "skills"):
        for profil, dossier in profils.items():
            for chemin in parcourir(dossier / sorte):
                recolte.ajouter(chemin, sorte, profil)
    tirs: list[dict[str, Any]] = []
    introuvables: list[str] = []
    if crontab is not None:
        tirs, introuvables = lire_crontab(
            crontab, secrets, lambda p, d: recolte.poser(p, d, "crontab", None)
        )
    introuvables += lire_routines(
        profils, lambda p, d: recolte.poser(p, d, "scripts", d["profil"])
    )
    for dossier in racines:
        for chemin in parcourir(dossier):
            recolte.ajouter(chemin, "racine", None)
    juges = [juger_fichier(f, secrets, explications) for f in recolte.fichiers.values()]
    lus = [f for f in juges if "raison" not in f]
    non_lus = sorted((f for f in juges if "raison" in f), key=lambda f: f["chemin"])
    fichiers = sorted((f for f in lus if _signale(f)), key=lambda f: f["chemin"])
    statuts = [f["statut"] for f in fichiers]
    return {
        "fichiers": fichiers,
        "non_lus": non_lus,
        "crontab": tirs,
        "introuvables": sorted(set(introuvables)),
        "resume": {
            "fichiers_lus": len(lus),
            "non_lus": len(non_lus),
            "directs": statuts.count("direct"),
            "exceptions": statuts.count("exception"),
            "expliques": statuts.count("explique"),
        },
    }


def lignes(rapport: dict[str, Any]) -> list[str]:
    """La sortie lisible : une ligne par fichier direct, excepté ou expliqué, une par fichier
    non lu, puis le résumé."""
    sortie = []
    for f in rapport["fichiers"]:
        if f["statut"] in STATUTS_SIGNALES:
            voies = ", ".join(sorted({e["voie"] for e in f["ecritures"]}))
            sortie.append(f"{f['statut']} : {f['chemin']} ({voies})")
    sortie += [f"non lu : {f['chemin']} ({f['raison']})" for f in rapport["non_lus"]]
    resume = rapport["resume"]
    sortie.append(
        f"scripts : {resume['fichiers_lus']} fichier(s) lu(s), {resume['non_lus']} non "
        f"lu(s), {resume['directs']} direct(s), {resume['exceptions']} exception(s), "
        f"{resume['expliques']} expliqué(s), {len(rapport['introuvables'])} introuvable(s)"
    )
    return sortie
