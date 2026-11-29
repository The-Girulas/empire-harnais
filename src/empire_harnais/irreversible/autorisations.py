"""Le go par autorisation du garde (A4) : un fichier YAML du dossier des autorisations.

Même format que le garde (garde/autorisations.py:1-16 : fiche, cibles, echeance), même dossier
(`garde.dossier_autorisations`, lu par l'API publique du garde, `garde.reglages.construire`).
La cible d'un go est `irreversible:<classe>`. Le garde ne connaît pas encore cette cible : son
`lire` refuse le fichier (`_cible`, garde/autorisations.py:73-81), qui ne vaut alors rien pour
lui, ce qui est voulu (il n'ouvre aucune écriture). L'élargir est un besoin du pilote ; d'ici
là, ce module lit le fichier lui-même, avec la même règle d'échéance (une date seule vaut
jusqu'à la fin du jour, heure locale ; sans fuseau, l'heure locale).

La preuve qu'un agent ne fabrique pas (`irreversible.autorisation_hors_agents`, vrai par
défaut). Le contenu seul ne prouve rien : un agent qui écrit un fichier (terminal,
execute_code) peut écrire « irreversible:<classe> », et la reconnaissance du dossier dans ses
arguments (sources.py) n'est pas complète. Une autorisation ne vaut donc que si son fichier est
un fichier ordinaire (lstat : pas un lien), dont le propriétaire n'est pas l'utilisateur des
agents, et que ni le groupe ni les autres ne peuvent modifier. Les agents de Hermes tournent
dans le processus de la passerelle, qui est aussi celui du crochet : l'utilisateur des agents
est l'utilisateur effectif de ce processus (os.geteuid). Sans les droits de root, un processus
ne crée pas de fichier à un autre propriétaire, ni ne modifie un fichier 0644 d'un autre : c'est
le noyau qui tient la porte, pas le texte. Le Monarque dépose donc un go par
`sudo install -o root -g wheel -m 0644 <fiche>.yaml <dossier des autorisations>/`.
Condition : aucun agent n'a sudo. Vérifié le 28/10/2026 : `sudo -n true` rend « a password is
required » pour l'utilisateur de la passerelle. Mais Hermes donne sudo à ses agents si
SUDO_PASSWORD est posé dans le .env d'un profil (tools/terminal_tool_sudo.py:94-108 ;
tools/approval_detection.py:185-194) : le pilote vérifie, par le nom seul, qu'aucun profil ne
le pose. Faux : le seul contenu suffit, et un agent peut se donner le go (mode d'avant).
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.garde.reglages import construire as reglages_du_garde

logger = logging.getLogger(__name__)

PREFIXE = "irreversible:"


@dataclass(frozen=True)
class Autorisation:
    fichier: str
    fiche: str
    classes: tuple[str, ...]
    echeance: dt.datetime

    def couvre(self, classe: str, maintenant: dt.datetime) -> bool:
        return classe in self.classes and maintenant <= self.echeance


@dataclass(frozen=True)
class Trouvee:
    """Ce que rend `chercher` : la fiche d'un go valide, et si un go a été écarté faute de preuve."""

    fiche: str | None
    ecartee: bool = False


def hors_agents(fichier: Path, uid_agents: int) -> bool:
    """Vrai si le fichier est ordinaire, n'appartient pas aux agents, et qu'eux ne peuvent pas le
    modifier par le groupe ou les autres (lstat : un lien ne vaut rien)."""
    try:
        etat = os.lstat(fichier)
    except OSError:
        return False
    return (
        stat.S_ISREG(etat.st_mode)
        and etat.st_uid != uid_agents
        and not etat.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
    )


def dossier(reglages: dict[str, Any]) -> Path:
    """Le dossier des autorisations, tel que le garde le résout (chemin absolu, liens suivis)."""
    return Path(reglages_du_garde(reglages).dossier_autorisations)


def _echeance(valeur: object) -> dt.datetime:
    if isinstance(valeur, dt.datetime):
        moment = valeur
    elif isinstance(valeur, dt.date):
        moment = dt.datetime.combine(valeur, dt.time(23, 59, 59))
    elif isinstance(valeur, str):
        moment = dt.datetime.fromisoformat(valeur.strip())
    else:
        raise ValueError("echeance illisible")
    return moment if moment.tzinfo else moment.astimezone()


def lire(fichier: Path) -> Autorisation:
    """Une autorisation ; lève ValueError si elle est mal formée."""
    brut = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        raise ValueError("pas un dictionnaire YAML")
    if not brut.get("fiche") or not brut.get("echeance"):
        raise ValueError("fiche ou echeance absente")
    cibles = brut.get("cibles")
    if not isinstance(cibles, list):
        raise ValueError("cibles doit être une liste")
    classes = tuple(
        str(c).strip()[len(PREFIXE) :]
        for c in cibles
        if str(c).strip().startswith(PREFIXE) and str(c).strip()[len(PREFIXE) :]
    )
    return Autorisation(
        str(fichier), str(brut["fiche"]).strip(), classes, _echeance(brut["echeance"])
    )


def chercher(
    classe: str,
    reglages: dict[str, Any],
    maintenant: dt.datetime,
    uid_agents: int | None = None,
) -> Trouvee:
    """La fiche d'une autorisation en cours de validité qui couvre la classe et porte la preuve
    (module, docstring) ; `uid_agents` None : l'utilisateur effectif de ce processus."""
    racine = dossier(reglages)
    if not racine.is_dir():
        return Trouvee(None)
    exiger = bool(config.valeur(reglages, "irreversible.autorisation_hors_agents", True))
    uid = os.geteuid() if uid_agents is None else uid_agents
    ecartee = False
    for fichier in sorted(racine.glob("*.y*ml")):
        try:
            autorisation = lire(fichier)
        except (ValueError, OSError, yaml.YAMLError) as exc:
            logger.info(
                "autorisation ignorée (%s) : %s", os.path.basename(fichier), exc
            )
            continue
        if not autorisation.couvre(classe, maintenant):
            continue
        if exiger and not hors_agents(fichier, uid):
            logger.info(
                "autorisation écartée (%s) : sans preuve hors des agents",
                os.path.basename(fichier),
            )
            ecartee = True
            continue
        return Trouvee(autorisation.fiche)
    return Trouvee(None, ecartee)
