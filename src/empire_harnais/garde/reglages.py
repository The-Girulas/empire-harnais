"""Réglages du garde, avec les défauts du module en repli.

Le chargeur de A1 (`empire_harnais.config`) fusionne déjà `garde/defauts.yaml` sous le fichier
de l'utilisateur. Il n'est importé qu'au moment de lire ce fichier, et toute panne (fichier
absent ou invalide, mais aussi `config.py` qui ne s'importe plus) donne les défauts du garde :
avec `onFailure: "block"`, un crochet qui tombe bloquerait tout (docs/garde.md).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_DEFAUTS = Path(__file__).with_name("defauts.yaml")
# Le repli voulu du garde (A4, résilience) : si le chargeur ne s'importe plus, les clés du socle
# que le garde lit gardent ces valeurs, celles du socle (config.SOCLE). La production reste
# protégée, et le garde ne bloque pas tout, ce qui empêcherait de réparer.
BOARDS_PRODUCTION_REPLI = ("default",)
REPLIS_DU_SOCLE: dict[str, Any] = {
    "boards.production": list(BOARDS_PRODUCTION_REPLI),
    "profils.suffixe_essai": "-essai",
    "chemins.services_demarrage": [
        "~/Library/LaunchAgents",
        "/Library/LaunchAgents",
        "/Library/LaunchDaemons",
    ],
    "commandes.hermes": ["hermes"],
}


@lru_cache(maxsize=1)
def defauts() -> dict[str, Any]:
    with open(_DEFAUTS, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def charger_fichier(chemin: str | os.PathLike | None = None) -> dict[str, Any]:
    """Lit empire.yaml (fusionné et validé par le chargeur de A1, importé ici seulement)."""
    from empire_harnais import config

    return config.charger(chemin)


def charger_ou_defauts(
    chemin: str | os.PathLike | None = None,
) -> tuple[dict[str, Any], str]:
    """(réglages, avertissement). Un empire.yaml absent ou invalide, ou un chargeur en panne,
    donne les défauts du garde, qui protègent la production : le garde ne bloque pas tout,
    ce qui empêcherait de réparer."""
    try:
        return charger_fichier(chemin), ""
    except (
        Exception
    ) as e:  # ReglagesInvalides, FileNotFoundError, YAML, import de config.py
        return {}, f"réglages non lus ({type(e).__name__}) : défauts du garde"


def _valeur(reglages: dict[str, Any], cle: str, defaut: Any) -> Any:
    """Une clé pointée (« garde.journal ») ; le défaut si une partie manque, comme
    `config.valeur` avec défaut, sans dépendre du chargeur de A1."""
    noeud: Any = reglages
    for part in cle.split("."):
        if not (isinstance(noeud, dict) and part in noeud):
            return defaut
        noeud = noeud[part]
    return noeud


def _du_socle(reglages: dict[str, Any], cle: str) -> Any:
    """Une clé du socle commune à plusieurs modules (`boards.production`,
    `profils.suffixe_essai`, `chemins.services_demarrage`, `commandes.hermes`), lue par
    `config.valeur` (docs/INTERFACES.md, § 2). Repli voulu : si `config.py` ne s'importe plus,
    la valeur de REPLIS_DU_SOCLE ; le garde ne s'ouvre pas sur une panne du chargeur."""
    try:
        from empire_harnais import config
    except Exception:  # panne du chargeur de A1 : le garde tient sur son repli voulu
        return _valeur(reglages, cle, REPLIS_DU_SOCLE[cle])
    return config.valeur(reglages, cle, config.du_socle(cle))


def _boards_production(reglages: dict[str, Any]) -> Any:
    """`boards.production`, la clé du socle commune au garde et aux playbooks."""
    return _du_socle(reglages, "boards.production")


def _commande_hermes(reglages: dict[str, Any]) -> tuple[str, ...]:
    """`commandes.hermes` ; vide, le repli voulu (`hermes`) plutôt qu'un argv sans programme."""
    commande = tuple(str(x) for x in _du_socle(reglages, "commandes.hermes") or ())
    return commande or tuple(REPLIS_DU_SOCLE["commandes.hermes"])


def _absolu(chemin: str) -> str:
    """Chemin développé (~, $HOME) et résolu (liens symboliques, `..`)."""
    return os.path.realpath(os.path.expandvars(os.path.expanduser(str(chemin))))


@dataclass(frozen=True)
class Reglages:
    racine_hermes: str
    profils_en_service: tuple[str, ...]
    motifs_essai: tuple[str, ...]  # tiré du socle : « *<profils.suffixe_essai> »
    boards_production: tuple[str, ...]
    services_demarrage: tuple[str, ...]
    crontab_chemins: tuple[str, ...]
    dossier_autorisations: str
    proteger_autorisations: bool
    journal: str
    commande_hermes: tuple[str, ...]
    dossier_alias: str
    avertissement: str = ""

    @property
    def config_racine(self) -> str:
        return os.path.join(self.racine_hermes, "config.yaml")


def construire(reglages: dict[str, Any] | None = None) -> Reglages:
    """Construit les réglages du garde depuis un dict déjà chargé (ou empire.yaml s'il est None)."""
    avertissement = ""
    if reglages is None:
        reglages, avertissement = charger_ou_defauts()
    r = reglages
    d = defauts()["garde"]

    def g(cle: str) -> Any:
        return _valeur(r, f"garde.{cle}", d[cle])

    return Reglages(
        racine_hermes=_absolu(_valeur(r, "chemins.hermes", "~/.hermes")),
        profils_en_service=tuple(_profil(p) for p in g("profils_en_service")),
        motifs_essai=(f"*{_du_socle(r, 'profils.suffixe_essai')}",),
        boards_production=tuple(
            str(b).strip().lower() for b in _boards_production(r) or ()
        ),
        services_demarrage=tuple(
            _absolu(c) for c in _du_socle(r, "chemins.services_demarrage")
        ),
        crontab_chemins=tuple(_absolu(c) for c in g("crontab_chemins")),
        dossier_autorisations=_absolu(g("dossier_autorisations")),
        proteger_autorisations=bool(g("proteger_autorisations")),
        journal=os.path.expanduser(str(g("journal"))),
        commande_hermes=_commande_hermes(r),
        dossier_alias=_absolu(g("dossier_alias")),
        avertissement=avertissement,
    )


def _profil(nom: Any) -> str:
    """Nom canonique d'un profil, comme Hermes (`hermes_cli/profiles.py:362-387`)."""
    s = str(nom).strip()
    return "default" if s.casefold() == "default" else s.lower()


def absolu(chemin: str, base: str | None = None) -> str:
    """Chemin absolu résolu ; un chemin relatif part de `base` (ou du dossier courant)."""
    p = os.path.expandvars(os.path.expanduser(str(chemin)))
    if not os.path.isabs(p):
        p = os.path.join(base or os.getcwd(), p)
    return os.path.realpath(p)


normaliser_profil = _profil
