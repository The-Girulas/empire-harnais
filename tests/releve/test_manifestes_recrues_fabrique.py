"""La fabrique des tests du paquet des manifestes : aucun test ici.

Spécification : [source privée] (« Les mots »).

Elle pose la racine fabriquée (les trois recrues telles que C8 les crée nues, le Contrôleur tel
qu'au relevé du 19/11, chacun avec son clone d'essai sans jeton), la copie de la source (SOUL
réelle gardée, pièces absentes garnies comme en C1) et l'empire.yaml d'essai. Toutes les valeurs
de modèle et de fournisseur sont factices ; aucune n'est lue en production. Le faux secret se
construit à l'exécution, dans un .env illisible (mode 0).
"""

from __future__ import annotations

import copy
import os
import secrets
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais.creation import pose
from empire_harnais.releve.cles_hermes import POUSSEES_PARTOUT

ICI = Path(__file__).resolve().parent
HARNAIS = ICI.parents[1]
RECRUES = ("forge", "tresorier", "eclaireur")
GENERAUX = (*RECRUES, "controleur")
# Des modèles factices, de trois familles : celle des exécutants (et d'Amadeus, dont les recrues
# prennent le modèle, DO-P8), celle du Contrôleur, une troisième pour l'essai d'un juge.
EXECUTANTS = "famille-exec/modele-x"
CONTROLEUR = "famille-ctrl/modele-y"
FOURNISSEUR = "fournisseur-factice"
MODELES = {
    "executants": EXECUTANTS,
    "controleur": CONTROLEUR,
    "juge_goal": "controleur",
}
SOUL_ANCIENNE = "# Ancienne SOUL\n\nPosée par la création, remplacée par la relève.\n"
PIECE_FACTICE = "Pièce factice posée par le test.\n"


# ------------------------------------------------------------------ le harnais


def exemple() -> dict[str, Any]:
    """L'empire.yaml d'exemple du harnais, tel quel."""
    return yaml.safe_load((HARNAIS / "empire.yaml").read_text(encoding="utf-8"))


def manifeste_reel(g: str) -> dict[str, Any]:
    chemin = HARNAIS / "profils" / g / "releve.yaml"
    if not chemin.is_file():
        pytest.fail(f"MAN-1 : {chemin} absent")
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        pytest.fail(f"MAN-1 : {chemin} n'est pas une table YAML")
    return brut


def reglages_reels(g: str) -> dict[str, Any]:
    r = manifeste_reel(g).get("reglages") or {}
    return r if isinstance(r, dict) else {}


def fichiers_reels(g: str) -> list[str]:
    return [str(x) for x in (manifeste_reel(g).get("fichiers") or [])]


def nette(rel: str) -> str:
    return "/".join(Path(str(rel).rstrip("/")).parts)


# ------------------------------------------------------------------ la copie de la source


def _sure(rel: str) -> bool:
    """Un chemin que la copie peut garnir ; un autre est laissé au refus de lire_manifeste."""
    parties = Path(rel.rstrip("/")).parts
    return bool(rel.strip()) and not rel.startswith(("/", "~")) and ".." not in parties


def _ecrire(chemin: Path, texte: str, mode: int | None = None) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if mode is not None:
        os.chmod(chemin, mode)


def _garnir(cible: Path, rel: str) -> None:
    if not _sure(rel):
        return
    chemin = cible / rel.rstrip("/")
    if chemin.exists() or chemin.is_symlink():
        return
    if nette(rel) == "skills/patron":
        shutil.copytree(HARNAIS / "skills" / "patron", chemin)
    elif rel.endswith("/"):
        _ecrire(chemin / "LISEZMOI.md", PIECE_FACTICE)
    else:
        _ecrire(chemin, PIECE_FACTICE)


def copie_source(g: str, dest: Path) -> Path:
    """La copie de `profils/<g>/` du harnais, SOUL réelle gardée, pièces absentes garnies."""
    brut = manifeste_reel(g)
    cible = dest / "profils" / g
    shutil.copytree(HARNAIS / "profils" / g, cible, symlinks=True,
                    ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
    for rel in brut.get("fichiers") or []:
        _garnir(cible, str(rel))
    conditions = brut.get("conditions")
    for rel in conditions.values() if isinstance(conditions, dict) else []:
        _garnir(cible, str(rel))
    if brut.get("description_fichier"):
        _garnir(cible, str(brut["description_fichier"]))
    for rel in brut.get("routines_dossiers") or []:
        if _sure(str(rel)):
            (cible / str(rel)).mkdir(parents=True, exist_ok=True)
    return cible


# ------------------------------------------------------------------ l'empire.yaml d'essai


def sections_essai(racine: Path, modeles: dict | None = None) -> dict[str, Any]:
    """Les sections que l'empire.yaml d'essai prend au harnais, et ses modèles factices."""
    ex = exemple()
    hermes = {}
    for cle in POUSSEES_PARTOUT:
        section = cle.split(".", 1)[1]
        if section in ex.get("hermes", {}):
            hermes[section] = copy.deepcopy(ex["hermes"][section])
    return {
        "chemins": {"hermes": str(racine)},
        "profils": copy.deepcopy(ex["profils"]),
        "generaux": copy.deepcopy(ex["generaux"]),
        "gardes_forge": copy.deepcopy(ex["gardes_forge"]),
        "modeles": dict(MODELES if modeles is None else modeles),
        "hermes": hermes,
    }


def avec_terminal(reglages: dict, g: str, table: dict) -> dict:
    """Une copie des réglages chargés où `generaux.<g>.terminal` vaut `table`."""
    sortie = copy.deepcopy(reglages)
    generaux = sortie.setdefault("generaux", {})
    generaux[g] = {**(generaux.get(g) or {}), "terminal": table}
    return sortie


# ------------------------------------------------------------------ la racine fabriquée


def _config_creee(reglages: dict, g: str) -> dict[str, Any]:
    """Le config.yaml qu'écrit la création avant sa pose : le modèle d'Amadeus (DO-P8) et
    agent.max_turns (config set) ; le Contrôleur : sa famille, comme au relevé du 19/11."""
    modele = CONTROLEUR if g == "controleur" else EXECUTANTS
    cfg: dict[str, Any] = {"model": {"provider": FOURNISSEUR, "default": modele}}
    tours = pose.tours(reglages, g)
    if tours is not None:
        cfg["agent"] = {"max_turns": tours}
    if g == "controleur":
        cfg["agent"] = {**cfg.get("agent", {}), "disabled_toolsets": ["code_execution", "browser"]}  # fmt: skip
        cfg["plugins"] = {"disabled": ["browser/browser_use"]}
    return cfg


def _profil(foyer: Path, g: str, reglages: dict, secret: str) -> None:
    if foyer.exists():
        shutil.rmtree(foyer)
    _ecrire(foyer / "config.yaml",
            yaml.safe_dump(_config_creee(reglages, g), sort_keys=False, allow_unicode=True))  # fmt: skip
    geste = pose.geste(reglages, foyer.name, g, foyer)
    if geste is not None:  # le terminal et approvals.deny, posés par la création (C8)
        pose.jouer(foyer, geste)
    _ecrire(foyer / "SOUL.md", SOUL_ANCIENNE)
    _ecrire(foyer / "profile.yaml", yaml.safe_dump({"description": f"Ancienne description de {g}."}))  # fmt: skip
    (foyer / "memories").mkdir()
    _ecrire(foyer / "skills" / ".usage.json", "{}\n")
    (foyer / "cron").mkdir()
    if g == "controleur":
        _ecrire(foyer / "skills" / "empire" / "grille-controleur" / "SKILL.md",
                "---\nname: grille-controleur\n---\nAncienne grille.\n")  # fmt: skip
        _ecrire(foyer / "skills" / "autonomous-ai-agents" / "hermes-agent" / "SKILL.md",
                "---\nname: hermes-agent\n---\nFactice.\n")  # fmt: skip
        _ecrire(foyer / "plugins" / "empire" / "plugin.yaml", "name: empire\n")
        _ecrire(
            foyer / "plugins" / "empire" / "__init__.py", "# ancienne copie factice\n"
        )
    if secret:
        _ecrire(foyer / ".env", f"JETON_FACTICE={secret}\n", 0)


def poser_racine(racine: Path, reglages: dict) -> str:
    """Les quatre profils sous `<racine>/profiles/`, et le clone d'essai sans jeton de chacun.
    Rend le faux secret, construit à l'exécution."""
    secret = "fx" + "Jeton" + secrets.token_hex(16)
    for g in GENERAUX:
        _profil(racine / "profiles" / g, g, reglages, secret)
        _profil(racine / "profiles" / f"{g}-essai", g, reglages, "")
    return secret


def remettre_droits(racine: Path) -> None:
    """Rend lisibles les magasins factices, pour que le dossier temporaire se nettoie."""
    for chemin in racine.rglob("*"):
        if chemin.is_file() and not chemin.is_symlink():
            os.chmod(chemin, 0o600)


# ------------------------------------------------------------------ les lectures


def famille(modele: Any) -> str | None:
    if not isinstance(modele, str) or "/" not in modele:
        return None
    return modele.split("/", 1)[0] or None


def feuilles(valeur: Any, prefixe: str) -> dict[str, Any]:
    """Les feuilles d'une table, une liste étant une feuille ; lues sans le code de la relève."""
    if not isinstance(valeur, dict):
        return {prefixe: valeur}
    sortie: dict[str, Any] = {}
    for cle, v in valeur.items():
        sortie.update(feuilles(v, f"{prefixe}.{cle}"))
    return sortie


def poussees_attendues() -> dict[str, Any]:
    """Chaque feuille non nulle des sections de `hermes` que la relève pousse partout, lue dans
    l'empire.yaml du harnais."""
    ex = exemple().get("hermes", {})
    sortie: dict[str, Any] = {}
    for cle in POUSSEES_PARTOUT:
        section = cle.split(".", 1)[1]
        if section in ex:
            sortie.update({k: v for k, v in feuilles(ex[section], section).items() if v is not None})  # fmt: skip
    return sortie
