"""Chargement de empire.yaml : défauts des modules, fichier de l'utilisateur, validation.

Ordre de fusion (fusion profonde, les listes sont remplacées) : le socle (chemins de
docs/INTERFACES.md, § 4, et `boards.production`, § 2), puis
`src/empire_harnais/<module>/defauts.yaml` de chaque module, sous sa seule clé racine, puis le
fichier de l'utilisateur, qui gagne. Le tout est validé contre le schéma du paquet
(`empire_harnais/schema/empire.schema.json`, voir `config_schema`).

Les trois règles du chargeur (docs/INTERFACES.md, § 2) : un defauts.yaml ne pose que sa clé
racine ; aucune clé n'est inférée, toute clé est au schéma ; sans fichier aux lieux par défaut,
`charger()` rend les défauts, et un fichier nommé absent lève.
"""

from __future__ import annotations

import copy
import json
import os
import posixpath
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.config_schema import (  # noqa: F401 (noms publics des réglages)
    ILLISIBLE,
    MOTS_DU_SCHEMA,
    SCHEMA,
    Erreur,
    lire_schema,
    resoudre,
    valider,
    verifier_schema,
)

_ABSENT = object()
PAQUET = Path(__file__).resolve().parent
ORIGINE_UTILISATEUR = "fichier utilisateur"

# La clé unique des boards de production, lue par le garde et les playbooks (INTERFACES § 2).
CLE_BOARDS_PRODUCTION = "boards.production"
# La commande hermes, lue par le garde, la relève, les playbooks, pulse et l'observateur.
CLE_COMMANDE_HERMES = "commandes.hermes"

# Le socle : les valeurs qu'aucun module ne porte seul, lues par plusieurs (docs/INTERFACES.md,
# § 2 et § 4). Chacune remplace un doublon : la raison de chacune est au § 2.
SOCLE: dict[str, Any] = {
    "chemins": {
        "empire": "~/empire/Bibliotheque",
        "personnel": "~/empire/Prive",
        "banc_cache": "~/empire/Banc-secret",
        "flux": None,  # null : <chemins.empire>/Flux
        "hermes": "~/.hermes",
        # Les dossiers des services launchd : le garde y refuse l'écriture, pulse les recense.
        "services_demarrage": [
            "~/Library/LaunchAgents",
            "/Library/LaunchAgents",
            "/Library/LaunchDaemons",
        ],
    },
    "boards": {"production": ["default"], "campagne": None},
    "profils": {"orchestrateur": "default", "suffixe_essai": "-essai"},
    "commandes": {"hermes": ["hermes"]},
    # Ce que lit `controle.trancher`, à la porte P7 (finition, FIN-4) : la grille du verdict et le
    # juge ; les valeurs d'empire.yaml.
    "revue": {
        "statuts": ["passe", "ecarts", "humain_requis"],
        "severites": ["P0", "P1", "P2", "P3"],
        "verdict_global": True,
    },
    "modeles": {"controleur": None},
    # L'attente sur une base de Hermes verrouillée (kanban.db, state.db), en millisecondes.
    # V2-12 : chaque base se lit sur une copie privée ; le plafond d'une copie octet par octet et
    # le clonage du système de fichiers (cartes/commun.py).
    "bases": {
        "attente_verrou_ms": 200,
        "copie": {"plafond_octets": 67108864, "clonage": True},
    },
    # Les valeurs à forme de secret : refusées au flux, masquées par pulse.
    "secrets": {
        "motifs": [
            "sk-[A-Za-z0-9_-]{12,}",
            "gh[pousr]_[A-Za-z0-9]{20,}",
            "xox[abprs]-[A-Za-z0-9-]{10,}",
            "AKIA[0-9A-Z]{16}",
            "AIza[0-9A-Za-z_-]{30,}",
            r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b",
        ]
    },
}


class ReglagesInvalides(ValueError):
    """Des réglages refusés ; `erreurs` porte une Erreur par manque."""

    def __init__(self, erreurs: list[Erreur]):
        self.erreurs = list(erreurs)
        super().__init__("\n".join(e.ligne() for e in self.erreurs))


@dataclass(frozen=True)
class Resultat:
    """Ce que rend `charger_detail` : réglages fusionnés, refus, et les sources."""

    reglages: dict[str, Any]
    erreurs: list[Erreur]
    fichier: Path | None
    sources: tuple = ()  # (nom, données), de la plus forte à la plus faible
    derives: frozenset[str] = frozenset()

    def origine(self, cle: str) -> str:
        """La source qui a posé cette clé : fichier utilisateur, module, socle ou dérivé."""
        return _origine(cle, self.sources, self.derives)


# ---------------------------------------------------------------- lecture des fichiers YAML


class _CleEnDouble(yaml.constructor.ConstructorError):
    def __init__(self, cle: Any, marque: Any):
        super().__init__(None, None, f"clé en double « {cle} »", marque)
        self.cle = cle


class _ChargeurStrict(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):
    """Chargeur sûr qui refuse une clé en double (PyYAML garderait la dernière sans rien dire)."""


def _table_sans_doublon(chargeur: Any, noeud: Any, deep: bool = False) -> dict:
    vues: set = set()
    for noeud_cle, _ in noeud.value:
        if noeud_cle.tag == "tag:yaml.org,2002:merge":
            continue
        cle = chargeur.construct_object(noeud_cle, deep=deep)
        try:
            doublon = cle in vues
        except TypeError:  # clé non hachable : construct_mapping la refusera
            continue
        if doublon:
            raise _CleEnDouble(cle, noeud_cle.start_mark)
        vues.add(cle)
    return chargeur.construct_mapping(noeud, deep=deep)


_ChargeurStrict.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _table_sans_doublon
)


def _erreur_yaml(fichier: Path, e: yaml.YAMLError, origine: str) -> Erreur:
    marque = getattr(e, "problem_mark", None)
    ou = f"{fichier.name}, ligne {marque.line + 1}" if marque else fichier.name
    if isinstance(e, _CleEnDouble):
        return Erreur(
            ou, e.cle, "une seule fois chaque clé d'une table (clé en double)", origine
        )
    probleme = getattr(e, "problem", None) or str(e)
    return Erreur(ou, ILLISIBLE, f"du YAML valide ({probleme})", origine)


def _lire_yaml(fichier: Path, origine: str) -> tuple[dict[str, Any], list[Erreur]]:
    try:
        with open(fichier, encoding="utf-8") as f:
            donnees = yaml.load(f, Loader=_ChargeurStrict)  # noqa: S506 (chargeur sûr)
    except yaml.YAMLError as e:
        return {}, [_erreur_yaml(fichier, e, origine)]
    if donnees is None:
        return {}, []
    if not isinstance(donnees, dict):
        return {}, [
            Erreur("", donnees, "une table de clés à la racine du fichier", origine)
        ]
    return donnees, []


def defauts_modules(
    dossier: str | os.PathLike | None = None,
) -> tuple[dict[str, dict], list[Erreur]]:
    """Lit `<dossier>/<module>/defauts.yaml` ; chaque fichier ne pose que sa propre clé racine."""
    racine = Path(dossier) if dossier is not None else PAQUET
    modules: dict[str, dict] = {}
    erreurs: list[Erreur] = []
    for fichier in sorted(racine.glob("*/defauts.yaml")):
        nom = fichier.parent.name
        origine = f"défaut du module {nom}"
        donnees, refus = _lire_yaml(fichier, origine)
        erreurs += refus
        for cle in donnees:
            if cle != nom:
                attendu = f"seule la clé racine « {nom} » dans {nom}/defauts.yaml"
                erreurs.append(Erreur(str(cle), donnees[cle], attendu, origine))
        if donnees.get(nom) is not None:
            modules[nom] = {nom: donnees[nom]}
    return modules, erreurs


# ---------------------------------------------------------------- fusion et origine


def fusionner(base: dict[str, Any], dessus: dict[str, Any]) -> dict[str, Any]:
    """Fusion profonde, sans toucher aux entrées : `dessus` gagne, les listes sont remplacées."""
    resultat = copy.deepcopy(base)
    for cle, x in dessus.items():
        if isinstance(x, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = fusionner(resultat[cle], x)
        else:
            resultat[cle] = copy.deepcopy(x)
    return resultat


def _deriver(reglages: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    """`chemins.flux` vide vaut `<chemins.empire>/Flux` (docs/INTERFACES.md, § 4)."""
    chemins = reglages.get("chemins")
    if (
        isinstance(chemins, dict)
        and chemins.get("flux") is None
        and isinstance(chemins.get("empire"), str)
    ):
        flux = posixpath.join(chemins["empire"], "Flux")
        return {**reglages, "chemins": {**chemins, "flux": flux}}, {"chemins.flux"}
    return reglages, set()


def _contient(donnees: Any, parties: list[str]) -> bool:
    for partie in parties:
        if isinstance(donnees, list):
            return True
        if not isinstance(donnees, dict) or partie not in donnees:
            return False
        donnees = donnees[partie]
    return True


def _origine(cle: str, sources: tuple, derives: frozenset[str] | set[str]) -> str:
    if cle in derives:
        return "dérivé de chemins.empire"
    parties = [p for p in re.sub(r"\[\d+\]", "", cle).split(".") if p]
    return next((nom for nom, donnees in sources if _contient(donnees, parties)), "")


# ---------------------------------------------------------------- chargement


def chemin_par_defaut() -> Path:
    """Ordre : $EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml."""
    env = os.environ.get("EMPIRE_CONFIG")
    if env:
        return Path(env).expanduser()
    local = Path.cwd() / "empire.yaml"
    if local.is_file():
        return local
    return Path("~/.config/empire/empire.yaml").expanduser()


def _fichier_utilisateur(chemin: str | os.PathLike | None) -> Path | None:
    """Un fichier nommé (argument ou $EMPIRE_CONFIG) doit exister ; sinon, les défauts seuls."""
    explicite = chemin is not None or bool(os.environ.get("EMPIRE_CONFIG"))
    p = Path(chemin).expanduser() if chemin is not None else chemin_par_defaut()
    if p.is_file():
        return p
    if explicite:
        raise FileNotFoundError(f"fichier de réglages introuvable : {p}")
    return None


def charger_detail(
    chemin: str | os.PathLike | None = None,
    *,
    dossier_modules: str | os.PathLike | None = None,
    schema: dict[str, Any] | None = None,
) -> Resultat:
    """Fusionne et valide sans lever sur un refus : chaque manque est une Erreur du résultat."""
    fichier = _fichier_utilisateur(chemin)
    utilisateur, erreurs = (
        _lire_yaml(fichier, ORIGINE_UTILISATEUR) if fichier else ({}, [])
    )
    modules, refus_modules = defauts_modules(dossier_modules)
    erreurs = erreurs + refus_modules
    couches = [
        ("socle", SOCLE),
        *((f"défaut du module {n}", d) for n, d in modules.items()),
        (ORIGINE_UTILISATEUR, utilisateur),
    ]
    reglages: dict[str, Any] = {}
    for _, donnees in couches:
        reglages = fusionner(reglages, donnees)
    reglages, derives = _deriver(reglages)
    sources = tuple(reversed(couches))
    if not erreurs:
        # Aucune inférence : une clé posée par un module et absente du schéma est refusée,
        # avec ce module pour origine.
        erreurs = [
            replace(e, origine=_origine(e.chemin, sources, derives))
            for e in valider(reglages, schema if schema is not None else lire_schema())
        ]
    return Resultat(reglages, erreurs, fichier, sources, frozenset(derives))


def charger(chemin: str | os.PathLike | None = None) -> dict[str, Any]:
    """Lit empire.yaml, y fusionne les défauts des modules, valide ; lève ReglagesInvalides."""
    resultat = charger_detail(chemin)
    if resultat.erreurs:
        raise ReglagesInvalides(resultat.erreurs)
    return resultat.reglages


def valeur(reglages: dict[str, Any], cle: str, defaut: Any = _ABSENT) -> Any:
    """Lit une clé pointée ("patron.boucle_max"). Sans défaut, une clé absente lève KeyError."""
    noeud: Any = reglages
    for part in cle.split("."):
        if isinstance(noeud, dict) and part in noeud:
            noeud = noeud[part]
        elif defaut is _ABSENT:
            raise KeyError(cle)
        else:
            return defaut
    return noeud


def du_socle(cle: str) -> Any:
    """La valeur par défaut d'une clé du socle (copie neuve), par exemple `boards.production`."""
    return copy.deepcopy(valeur(SOCLE, cle))


def commande_hermes(reglages: dict[str, Any]) -> list[str]:
    """`commandes.hermes` (le programme, puis ses premiers arguments) ; le socle si la clé
    manque. Vide, elle est refusée au chargement (`minItems`, S1), et encore ici, nommée,
    pour des réglages partiels jamais validés : une commande vide lancerait son premier argument."""
    commande = [
        str(x)
        for x in valeur(reglages, CLE_COMMANDE_HERMES, du_socle(CLE_COMMANDE_HERMES))
    ]
    if not commande:
        attendu = (
            "au moins un élément : le programme hermes, puis ses premiers arguments"
        )
        raise ReglagesInvalides([Erreur(CLE_COMMANDE_HERMES, [], attendu)])
    return commande


def chemin_reglage(reglages: dict[str, Any], cle: str) -> Path:
    """Lit une clé de chemin (ex. "chemins.flux") et développe `~`."""
    return Path(valeur(reglages, cle)).expanduser()


# ---------------------------------------------------------------- la racine du dépôt


def racine_du_depot() -> Path | None:
    """Le dossier d'où le paquet est installé, ou None s'il ne se lit pas.

    Il se lit dans `direct_url.json` de la distribution (PEP 610), jamais en remontant de
    `__file__` (HP-2 : installé en copie, le paquet vit dans `site-packages`, et ce qui est
    au-dessus n'est plus le dépôt). Une installation éditable doit servir ce paquet même ;
    une copie depuis un dossier (l'export figé) nomme ce dossier s'il porte encore
    `src/empire_harnais`. Une roue venue d'un index ne nomme aucun dossier."""
    from importlib import metadata
    from urllib.parse import unquote, urlparse

    try:
        brut = metadata.distribution("empire-harnais").read_text("direct_url.json")
        donnees = json.loads(brut or "{}")
    except (metadata.PackageNotFoundError, ValueError, OSError):
        return None
    url = urlparse(str(donnees.get("url", "")))
    if url.scheme != "file":
        return None
    racine = Path(unquote(url.path))
    sources = racine / "src" / "empire_harnais"
    if not (sources / "__init__.py").is_file():
        return None
    if (donnees.get("dir_info") or {}).get("editable"):
        if sources.resolve() != PAQUET:
            return None
    return racine
