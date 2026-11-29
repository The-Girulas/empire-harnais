"""Les déclencheurs portés par les plugins activés, dont le sommeil de mnemosyne (X49, R49).

Ce que Hermes v0.22.5 charge (lu dans le code installé) :
- un plugin général est opt-in : il se charge s'il est dans `plugins.enabled` du config.yaml de
  son foyer, et pas dans `plugins.disabled` (hermes_cli/plugins_discovery.py:112-131, 278-279,
  299-303) ; il vit dans `<foyer>/plugins/<dossier>/`, avec un manifeste `plugin.yaml`
  (plugins_discovery.py:209-211 ; hermes_cli/plugins.py:6-7) ; sa clé est le nom du manifeste ou
  le nom du dossier (plugins_discovery.py:266) ;
- un fournisseur de mémoire (`kind: exclusive`) ne passe pas par `plugins.enabled` : il est
  choisi par `memory.provider` (plugins_discovery.py:281-285 ; plugins/memory/__init__.py:497-504)
  et cherché dans le même dossier `<foyer>/plugins/<nom>` (plugins/memory/__init__.py:147-160).

Le code de chaque plugin activé se lit sans l'importer : chaque fil, minuterie, tâche asyncio,
crochet ou plateforme (MOTIF) est un site. Un site jugé dans JUGES porte sa cadence, ce qu'il
lance et s'il appelle un modèle ; un site non jugé sort « inconnu » et compte comme écart
(`non_qualifie`, pulse/ecarts.py). Un plugin activé sans site sort une ligne « aucun
déclencheur ». Aucune clé de réglage : la table des jugements vit ici, citée.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.pulse.code_passerelle import _fonctions, ligne, lire
from empire_harnais.pulse.reglages import abreger
from empire_harnais.pulse.src_hermes import lire_config, section
from empire_harnais.pulse.src_plugins_juges import JUGES, SANS_DECLENCHEUR

MOTIF = re.compile(
    r"threading\.(?:Thread|Timer)\(|\bcreate_task\(|\bensure_future\("
    r"|register_hook\(\s*[\"'](?P<crochet>\w+)|register_platform\("
)
EXCLUS = {"tests", "test", "__pycache__", "node_modules", ".venv", "venv", "dist"}


def _liste(valeur: Any) -> list[str] | None:
    return [str(x) for x in valeur] if isinstance(valeur, list) else None


def _manifeste(dossier: Path) -> dict[str, Any] | None:
    fichier = dossier / "plugin.yaml"
    if not fichier.is_file():
        return None
    try:
        donnees = yaml.safe_load(fichier.read_text(encoding="utf-8-sig")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return (
        {k: donnees.get(k) for k in ("name", "kind")}
        if isinstance(donnees, dict)
        else {}
    )


def trouver(foyer: Path, nom: str) -> Path | None:
    """Le dossier du plugin `nom` : `<foyer>/plugins/<nom>`, ou celui dont le manifeste le nomme."""
    racine = foyer / "plugins"
    if (racine / nom).is_dir():
        return racine / nom
    if racine.is_dir():
        for sous in sorted(racine.iterdir()):
            if sous.is_dir() and (_manifeste(sous) or {}).get("name") == nom:
                return sous
    return None


def _fichiers(dossier: Path) -> list[Path]:
    return sorted(
        f
        for f in dossier.rglob("*.py")
        if not (set(f.relative_to(dossier).parts[:-1]) & EXCLUS)
        and not f.name.startswith("test_")
    )


def sites(dossier: Path) -> list[dict[str, Any]]:
    """Chaque fil, tâche, crochet ou plateforme du code d'un plugin, avec sa clé de jugement."""
    sortie = []
    for f in _fichiers(dossier):
        texte = lire(f)
        relatif = f.relative_to(dossier).as_posix()
        fonctions = _fonctions(texte)
        for m in MOTIF.finditer(texte):
            if m.group("crochet"):
                cle = f"crochet:{m.group('crochet')}"
            elif "register_platform" in m.group(0):
                cle = "plateforme"
            else:
                englobe = [n for n, debut, fin in fonctions if debut <= m.start() < fin]
                cle = f"{relatif}:{englobe[-1] if englobe else '<module>'}"
            sortie.append(
                {"cle": cle, "fichier": relatif, "ligne": ligne(texte, m.start())}
            )
    return sortie


def _etat_selon(juge: dict[str, Any], cfg: dict[str, Any]) -> str:
    """Un site coupé par une clé du config.yaml du foyer (`cle_etat`, défaut du plugin)."""
    chemin = juge.get("cle_etat")
    if not chemin:
        return "actif"
    *parents, nom = chemin
    valeur = section(cfg, *parents).get(nom)
    return (
        "actif"
        if (juge.get("defaut_etat", True) if valeur is None else valeur)
        else "desactive"
    )


def _entree(
    profil: str, plugin: str, suffixe: str | None, **champs: Any
) -> dict[str, Any]:
    ident = f"passerelle:plugin:{profil}:{plugin}" + (f":{suffixe}" if suffixe else "")
    return {
        "id": ident,
        "categorie": "passerelle",
        "profil": profil,
        "plugin": plugin,
        "modele": None,
        "garde": None,
        "au_releve": False,
        **champs,
    }


def _juger(
    profil: str, plugin: str, dossier: Path, activation: str, cfg: dict
) -> list[dict]:
    trouves = sites(dossier)
    juges = JUGES.get(plugin, {})
    sortie = []
    for s in trouves:
        preuve = f"{abreger(dossier / s['fichier'])}:{s['ligne']}"
        juge = juges.get(s["cle"])
        if juge is None:
            sortie.append(_entree(
                profil, plugin, f"{s['fichier']}:{s['ligne']}", nom=s["cle"],
                cadence="à qualifier", lance="site non jugé (fil, tâche, crochet)",
                appel_modele="inconnu", etat="actif", activation=activation, preuve=preuve,
            ))  # fmt: skip
            continue
        sortie.append(_entree(
            profil, plugin, juge["court"], nom=juge["nom"], cadence=juge["cadence"],
            lance=juge["lance"], appel_modele=juge["appel_modele"], modele=juge.get("modele"),
            etat=_etat_selon(juge, cfg), activation=activation,
            preuve=preuve + (f" ; {juge['source']}" if juge.get("source") else ""),
        ))  # fmt: skip
    if not trouves:
        init = dossier / "__init__.py"
        raison = SANS_DECLENCHEUR.get(
            plugin, "ni fil, ni minuterie, ni tâche, ni crochet dans son code"
        )
        sortie.append(_entree(
            profil, plugin, None, nom=f"plugin {plugin}", cadence="aucune",
            lance=f"aucun déclencheur : {raison}", appel_modele="non", etat="actif",
            activation=activation, preuve=abreger(init if init.is_file() else dossier),
        ))  # fmt: skip
    return sortie


def _hors_charge(profil: str, nom: str, dossier: Path | None, activation: str) -> dict:
    """Activé mais non chargé : dossier absent, ou sans `plugin.yaml` (hermes_cli/plugins.py:6-7)."""
    etat = "introuvable" if dossier is None else "non_charge"
    lieu = abreger(dossier) if dossier else f"plugins/{nom} absent du foyer"
    return _entree(
        profil, (dossier.name if dossier else nom), None, nom=f"plugin {nom}",
        cadence="aucune", lance="aucun : " + ("dossier absent" if dossier is None
        else "pas de plugin.yaml, Hermes ne le charge pas (hermes_cli/plugins.py:6-7)"),
        appel_modele="non", etat=etat, activation=activation, preuve=lieu,
    )  # fmt: skip


def recenser_foyer(profil: str, foyer: Path) -> list[dict[str, Any]]:
    cfg = lire_config(foyer)
    actives = _liste(section(cfg, "plugins").get("enabled")) or []
    coupes = set(_liste(section(cfg, "plugins").get("disabled")) or [])
    fournisseur = section(cfg, "memory").get("provider")
    voulus = [(n, "plugins.enabled") for n in actives if n not in coupes]
    if isinstance(fournisseur, str) and fournisseur and fournisseur not in coupes:
        voulus.append((fournisseur, "memory.provider"))
    sortie: list[dict[str, Any]] = []
    vus: set[Path] = set()
    for nom, activation in voulus:
        dossier = trouver(foyer, nom)
        if dossier is not None and dossier.resolve() in vus:
            continue
        if dossier is None or _manifeste(dossier) is None:
            sortie.append(_hors_charge(profil, nom, dossier, activation))
            continue
        vus.add(dossier.resolve())
        sortie += _juger(profil, dossier.name, dossier, activation, cfg)
    return sortie


def recenser_plugins(profils: dict[str, Path]) -> list[dict[str, Any]]:
    """Les déclencheurs des plugins activés de chaque profil (racine comprise)."""
    sortie: list[dict[str, Any]] = []
    for profil, foyer in profils.items():
        sortie += recenser_foyer(profil, foyer)
    return fusionner_doublons(sortie)


def fusionner_doublons(liste: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deux sites du même jugement (deux tâches sur une ligne) : une entrée, leurs lieux joints."""
    par_id: dict[str, dict[str, Any]] = {}
    for d in liste:
        deja = par_id.get(d["id"])
        if deja is None:
            par_id[d["id"]] = d
        elif d["preuve"] not in deja["preuve"]:
            par_id[d["id"]] = {**deja, "preuve": f"{deja['preuve']} ; {d['preuve']}"}
    return list(par_id.values())
