"""Les autorisations : une relève ou une fiche C2 ouvre des cibles jusqu'à une échéance.

Un fichier YAML par autorisation, dans `garde.dossier_autorisations` :

    fiche: C2-2026-11-02-releve-poste   # nom de la relève ou de la fiche C2
    cibles:                             # ce qu'elle ouvre
      - profil:poste                    # un profil en service (son dossier entier)
      - config_racine                   # ~/.hermes/config.yaml
      - services_demarrage              # LaunchAgents et LaunchDaemons
      - crontab                         # la commande crontab et ses fichiers
      - ~/.hermes/profiles/poste/SOUL.md  # ou un chemin, et tout ce qu'il contient
    echeance: 2026-11-02T18:00:00+01:00 # au-delà, l'autorisation est échue
    motif: relève de la Poste           # facultatif
    commande: "hermes -p poste config set kanban.auto_decompose"  # facultatif (W4)

Une date seule vaut jusqu'à la fin de ce jour, heure locale. Un fichier mal formé ne vaut rien.
Aucune autorisation n'ouvre le dossier des autorisations lui-même, ni les règles des cartes.

`commande` (un texte, ou une liste de textes) borne l'autorisation à cette commande : elle ne
couvre plus qu'une écriture faite par une commande simple dont les mots commencent par les
siens (le programme comparé par son nom, sans dossier). Une redirection, un Write, un Edit
ou toute autre commande restent refusés. Sans `commande`, rien ne change (rétrocompatible).
"""

from __future__ import annotations

import datetime as dt
import os
import shlex
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from empire_harnais.garde.reglages import absolu, normaliser_profil
from empire_harnais.garde.zones import Atteinte, sous

CIBLES_SYMBOLIQUES = ("config_racine", "services_demarrage", "crontab")
NON_LEVABLES = ("autorisations",)


@dataclass(frozen=True)
class Autorisation:
    fichier: str
    fiche: str
    cibles: tuple[str, ...]
    echeance: dt.datetime
    commandes: tuple[tuple[str, ...], ...] = ()

    def valide(self, maintenant: dt.datetime) -> bool:
        return maintenant <= self.echeance

    def couvre(self, atteinte: Atteinte, argv: tuple[str, ...] | None = None) -> bool:
        if atteinte.code in NON_LEVABLES:
            return False
        if self.commandes and not any(_commence_par(argv, c) for c in self.commandes):
            return False
        for cible in self.cibles:
            if _est_chemin(cible):
                # Un permis : le doute ne l'accorde pas (volume réel, chemins.sous).
                if atteinte.chemin and sous(
                    atteinte.chemin, absolu(cible), si_doute=False
                ):
                    return True
            elif atteinte.code != "ancetre_protege" and cible == atteinte.cible:
                return True
        return False


def _est_chemin(cible: str) -> bool:
    return cible.startswith(("/", "~", "$HOME"))


def _commence_par(argv: tuple[str, ...] | None, commande: tuple[str, ...]) -> bool:
    """Les mots de la commande jugée commencent par ceux de l'autorisation, mot pour mot ;
    le programme se compare par son nom (`/x/bin/hermes` vaut `hermes`)."""
    if not argv or len(argv) < len(commande):
        return False
    tete = (os.path.basename(argv[0]), *argv[1 : len(commande)])
    return tete == (os.path.basename(commande[0]), *commande[1:])


def _commandes(brute: object) -> tuple[tuple[str, ...], ...]:
    """`commande` : un texte ou une liste de textes non vides, découpés comme le shell."""
    if brute is None:
        return ()
    textes = brute if isinstance(brute, list) else [brute]
    if not textes or not all(isinstance(t, str) and t.strip() for t in textes):
        raise ValueError("commande doit être un texte non vide, ou une liste de textes")
    try:
        return tuple(tuple(shlex.split(t)) for t in textes)
    except ValueError as e:
        raise ValueError(f"commande illisible : {e}") from e


def _echeance(valeur: object) -> dt.datetime:
    if isinstance(valeur, dt.datetime):
        moment = valeur
    elif isinstance(valeur, dt.date):
        moment = dt.datetime.combine(valeur, dt.time(23, 59, 59))
    elif isinstance(valeur, str):
        moment = dt.datetime.fromisoformat(valeur.strip())
    else:
        raise ValueError(f"echeance illisible : {valeur!r}")
    return moment if moment.tzinfo else moment.astimezone()


def _cible(brute: object) -> str:
    s = str(brute).strip()
    if _est_chemin(s) or s in CIBLES_SYMBOLIQUES:
        return s
    if s.startswith("profil:") and s[len("profil:") :].strip():
        return "profil:" + normaliser_profil(s[len("profil:") :])
    raise ValueError(
        f"cible inconnue : {s!r} (attendu : profil:<nom>, {', '.join(CIBLES_SYMBOLIQUES)}, ou un chemin)"
    )


def lire(fichier: str | os.PathLike) -> Autorisation:
    """Lit une autorisation ; lève ValueError si elle est mal formée."""
    with open(fichier, encoding="utf-8") as f:
        brut = yaml.safe_load(f)
    if not isinstance(brut, dict):
        raise ValueError("le fichier n'est pas un dictionnaire YAML")
    manques = [c for c in ("fiche", "cibles", "echeance") if not brut.get(c)]
    if manques:
        raise ValueError("champ manquant : " + ", ".join(manques))
    if not isinstance(brut["cibles"], list):
        raise ValueError("cibles doit être une liste")
    return Autorisation(
        fichier=str(fichier),
        fiche=str(brut["fiche"]).strip(),
        cibles=tuple(_cible(c) for c in brut["cibles"]),
        echeance=_echeance(brut["echeance"]),
        commandes=_commandes(brut.get("commande")),
    )


def charger(dossier: str) -> tuple[list[Autorisation], list[tuple[str, str]]]:
    """Toutes les autorisations du dossier, et les fichiers rejetés avec leur raison."""
    lues: list[Autorisation] = []
    rejets: list[tuple[str, str]] = []
    racine = Path(dossier)
    if not racine.is_dir():
        return lues, rejets
    for fichier in sorted(racine.glob("*.y*ml")):
        try:
            lues.append(lire(fichier))
        except (ValueError, OSError, yaml.YAMLError) as e:
            rejets.append((str(fichier), str(e)))
    return lues, rejets


def bornee(
    atteinte: Atteinte, autorisations: list[Autorisation], maintenant: dt.datetime
) -> Autorisation | None:
    """Une autorisation valide qui ouvrirait la cible, mais bornée à d'autres commandes :
    le refus la nomme, pour dire ce qu'elle permet."""
    for a in autorisations:
        if (
            a.commandes
            and a.valide(maintenant)
            and replace(a, commandes=()).couvre(atteinte)
        ):
            return a
    return None


def chercher(
    atteinte: Atteinte,
    autorisations: list[Autorisation],
    maintenant: dt.datetime,
    argv: tuple[str, ...] | None = None,
) -> tuple[Autorisation | None, Autorisation | None]:
    """(autorisation valide qui couvre l'atteinte, autorisation échue qui la couvrait) ;
    `argv` : les mots de la commande qui écrit (None : redirection, Write, Edit)."""
    echue = None
    for a in autorisations:
        if a.couvre(atteinte, argv):
            if a.valide(maintenant):
                return a, None
            echue = echue or a
    return None, echue
