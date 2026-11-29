"""Les réglages du crochet de l'irréversible, en cache, rangés par foyer Hermes (B5 ; sortis de
crochets.py par B5b ; rangés par foyer par V1).

Pourquoi par foyer. Une passerelle multiplexée sert plusieurs profils dans un seul processus : un
gestionnaire de plugins par foyer (hermes_cli/plugins.py:1551-1555, 1663-1682), mais le paquet
`empire_harnais` est importé une fois pour tout le processus (hermes_cli/plugins_loader.py:700-709
ne renomme que le module du plugin). Un cache global suivrait le dernier `configurer()`, et un
profil jugerait avec l'empire.yaml d'un autre. Donc :
- `configurer()` range le fichier sous le foyer courant : celui que Hermes lie au chargement du
  plugin (`_plugin_home_scope`, plugins_loader.py:183-190, transmis au fil du chargement par
  `copy_context`, plugins_loader.py:128-145) ;
- `lire()` le reprend sous le foyer de l'appel : la surcharge que la passerelle pose pour chaque
  tour routé (gateway/run.py:1802-1835), transmise au fil d'un crochet borné par `copy_context`
  (hermes_cli/plugins_dispatch.py:356-378) ; dans un worker, le HERMES_HOME du profil.
Le foyer est celui que lit Hermes (`get_hermes_home`, hermes_constants.py:188-195), résolu comme la
clé des gestionnaires de plugins (`_plugin_home_key`, plugins.py:1569-1575).

Hors d'un processus Hermes (ligne de commande, tests du harnais), une seule clé : un tel processus
ne sert qu'une instance. Dans Hermes, un foyer jamais réglé ne lit pas la résolution du harnais
(`./empire.yaml` du répertoire courant) : il tient les défauts des modules seuls et la panne
nommée `PANNE_FOYER`, et le crochet ferme la porte sur l'inconnu.

Relus quand empire.yaml change (chemin, date, taille) ; le dernier bon reste si le fichier se
casse ; sans aucun bon, les défauts des modules seuls et la panne nommée (`PANNE_REGLAGES`) :
le crochet ferme alors la porte sur l'inconnu, et n'écrit pas le flux (crochets.py).
"""

from __future__ import annotations

import functools
import logging
import os
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.irreversible.table import Table

logger = logging.getLogger("empire_harnais.irreversible.crochets")

PANNE_REGLAGES = "réglages illisibles"
PANNE_FOYER = "foyer non réglé"
HORS_HERMES = "hors-hermes"


@dataclass(frozen=True)
class _Cache:
    """Les réglages d'un foyer : le fichier réglé, sa signature et ce qui en est tiré."""

    chemin: Any = None
    regle: bool = True
    cle: tuple | None = None
    reglages: dict[str, Any] | None = None
    table: Table | None = None
    panne: str | None = None


_caches: dict[str, _Cache] = {}
_verrou_cache = threading.Lock()


@functools.cache
def _lecteur_de_foyer():
    """`get_hermes_home` de Hermes, ou None hors d'un processus Hermes."""
    try:
        from hermes_constants import get_hermes_home
    except ImportError:
        return None
    return get_hermes_home


def foyer() -> str:
    """Le foyer Hermes de l'appel en cours, résolu ; `HORS_HERMES` hors de Hermes."""
    lecteur = _lecteur_de_foyer()
    if lecteur is None:
        return HORS_HERMES
    chemin = Path(lecteur()).expanduser()
    try:
        return str(chemin.resolve())
    except OSError:
        return str(chemin)


def configurer(chemin: str | os.PathLike | None) -> None:
    """Le fichier empire.yaml du crochet pour le foyer courant (None : la résolution du
    harnais). Vide le cache de ce foyer seulement."""
    cle = foyer()
    with _verrou_cache:
        _caches[cle] = _Cache(chemin=chemin)


def _signature(chemin: Any) -> tuple:
    try:
        fichier = (
            Path(chemin).expanduser()
            if chemin is not None
            else config.chemin_par_defaut()
        )
        etat = fichier.stat()
        return (str(fichier), etat.st_mtime_ns, etat.st_size)
    except OSError:
        return (str(chemin), None, None)


def _defauts_seuls() -> dict[str, Any]:
    modules, _ = config.defauts_modules()
    reglages = dict(config.SOCLE)
    for donnees in modules.values():
        reglages = config.fusionner(reglages, donnees)
    return reglages


def _non_regle(cache: _Cache, cle_foyer: str) -> _Cache:
    """Un foyer de Hermes jamais réglé : les défauts seuls, la panne nommée (dite une fois)."""
    if cache.reglages is not None:
        return cache
    logger.warning(
        "irréversible : foyer %s jamais réglé, outils inconnus refusés (%s)",
        cle_foyer,
        PANNE_FOYER,
    )
    reglages = _defauts_seuls()
    return replace(
        cache,
        reglages=reglages,
        table=Table.depuis_reglages(reglages),
        panne=PANNE_FOYER,
    )


def _relu(cache: _Cache) -> _Cache:
    """Le cache du foyer, relu si son fichier a changé."""
    cle = _signature(cache.chemin)
    if cle == cache.cle and cache.reglages is not None:
        return cache
    panne = None
    try:
        reglages = config.charger(cache.chemin)
    except Exception as exc:  # réglages illisibles, refusés, fichier nommé absent
        logger.warning("irréversible : réglages illisibles (%s)", exc)
        if cache.reglages is not None and cache.panne is None:
            reglages = cache.reglages
        else:
            reglages, panne = _defauts_seuls(), PANNE_REGLAGES
    table = Table.depuis_reglages(reglages)
    return replace(cache, cle=cle, reglages=reglages, table=table, panne=panne)


def lire() -> tuple[dict[str, Any], Table, str | None]:
    """(réglages, table, panne) du foyer de l'appel : la panne est None, sauf sans aucun bon
    réglage (`PANNE_REGLAGES`) ou pour un foyer de Hermes jamais réglé (`PANNE_FOYER`)."""
    cle_foyer = foyer()
    with _verrou_cache:
        cache = _caches.get(cle_foyer) or _Cache(regle=cle_foyer == HORS_HERMES)
        cache = _relu(cache) if cache.regle else _non_regle(cache, cle_foyer)
        _caches[cle_foyer] = cache
        return cache.reglages, cache.table, cache.panne
