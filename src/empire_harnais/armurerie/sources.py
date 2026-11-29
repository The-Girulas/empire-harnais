"""Les six sources d'un profil de Hermes (C3-1) ; les modèles locaux sont dans `modeles.py`.

Ce que lit chaque source, d'après le code de Hermes installé (`~/.hermes/hermes-agent`) :
- `skill` : chaque `SKILL.md` sous `<profil>/skills/`. Le parcours est celui de Hermes : il suit
  les liens et saute les dossiers de `EXCLUS_SKILLS`, dont `.archive` et `.hub`, et les dossiers
  de soutien d'une skill (`agent/skill_utils.py:24-32`, `:859-868`). Le nom est le `name` de
  l'en-tête, lu comme Hermes le lit (`agent/skill_utils.py:67-87`), sinon le nom du dossier ;
- `outil` : les ensembles de `toolsets` et de `platform_toolsets.<plateforme>`, et les outils que
  déclare `provides_tools` d'un plugin, qui ne décide pas de ce qui se charge : l'arme porte
  `declare` (`website/docs/developer-guide/plugins/index.md:355-369`) ;
- `mcp` : chaque clé de `mcp_servers`. `enabled` se lit comme Hermes le lit
  (`tools/mcp_tool_common.py:124-144`) ; le transport est `http` avec `url`, `stdio` avec
  `command` (`tools/mcp_tool_discovery.py:866`). Rien d'autre du serveur n'est gardé ;
- `plugin` : chaque dossier non caché de `<profil>/plugins/` ; ses alias sont le `name` de son
  `plugin.yaml` et le nom du dossier, jugés contre `plugins.enabled` et `plugins.disabled`
  (`hermes_cli/plugins_discovery.py:262-299`) ;
- `script` : chaque fichier non caché sous `<profil>/scripts/`, hors `__pycache__` ;
- `routine` : chaque routine de `<profil>/cron/jobs.json`, à l'état de `pulse.src_cron.etat_job`.

Un lien cassé reste une arme, à l'état `absent` : sa preuve n'existe pas (C3-3).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.pulse.src_cron import etat_job, lire_jobs

from .commun import Illisible, abreger, lire_texte, lire_yaml

# agent/skill_utils.py:24-28 et :32.
EXCLUS_SKILLS = frozenset(
    (".git", ".github", ".hub", ".archive", ".curator_backups", ".locks", ".venv",
     "venv", "node_modules", "site-packages", "__pycache__", ".tox", ".nox",
     ".pytest_cache", ".mypy_cache", ".ruff_cache")
)  # fmt: skip
SOUTIEN_SKILLS = frozenset(("references", "templates", "assets", "scripts"))
FIN_ENTETE = re.compile(r"\n---\s*\n")  # agent/skill_utils.py:72
FAUX = frozenset(("false", "0", "no", "off"))  # tools/mcp_tool_common.py:121
LONGUEUR_DESCRIPTION = 300


@dataclass
class Releve:
    """Ce que le passage relève : les armes, dans l'ordre du parcours, et les anomalies."""

    armes: list[dict[str, Any]] = field(default_factory=list)
    anomalies: list[str] = field(default_factory=list)


def arme(
    type_: str, profil: str, nom: str, etat: str, preuve: Path | str, **plus: Any
) -> dict[str, Any]:
    return {
        "id": f"{type_}:{profil}:{nom}",
        "type": type_,
        "profil": profil,
        "nom": nom,
        "etat": etat,
        "preuve": abreger(preuve),
        **plus,
    }


def _texte(valeur: Any) -> str:
    return valeur.strip() if isinstance(valeur, str) else ""


def _liste(valeur: Any) -> list[str]:
    """Les noms d'une liste de réglages ; un nom seul vaut une liste d'un nom."""
    if isinstance(valeur, str):
        valeur = [valeur]
    if not isinstance(valeur, list):
        return []
    return [
        str(x).strip() for x in valeur if isinstance(x, str | int) and str(x).strip()
    ]


def _description(valeur: Any) -> dict[str, str]:
    """La description entière, blancs ramenés à un seul : elle n'est coupée qu'une fois masquée
    (`couper`, par catalogue.assembler), pour qu'un secret à cheval sur la coupe ne laisse aucun
    fragment qui ne répondrait plus au motif."""
    texte = " ".join(_texte(valeur).split())
    return {"description": texte} if texte else {}


def couper(arme_masquee: dict[str, Any]) -> dict[str, Any]:
    """L'arme, sa description coupée à `LONGUEUR_DESCRIPTION` signes. À n'appeler que sur une
    arme déjà masquée par `secrets.motifs`."""
    texte = arme_masquee.get("description")
    if not isinstance(texte, str) or len(texte) <= LONGUEUR_DESCRIPTION:
        return arme_masquee
    coupee = texte[: LONGUEUR_DESCRIPTION - 3].rstrip() + "..."
    return {**arme_masquee, "description": coupee}


def _etat_fichier(chemin: Path, present: str) -> str:
    return present if chemin.exists() else "absent"


def _parcourir(
    base: Path, garder: Callable[[str, list[str]], bool]
) -> Iterator[tuple[Path, list[str]]]:
    """`os.walk` qui suit les liens comme Hermes, sans tourner en rond sur une boucle de liens.

    `garder(dossier, fichiers_du_parent)` décide de chaque sous-dossier ; les dossiers et les
    fichiers sortent triés, pour un catalogue stable (C3-5)."""
    vus: set[tuple[int, int]] = set()
    for racine, dossiers, fichiers in os.walk(base, followlinks=True):
        try:
            etat = os.stat(racine)
        except OSError:
            dossiers[:] = []
            continue
        cle = (etat.st_dev, etat.st_ino)
        if cle in vus:
            dossiers[:] = []
            continue
        vus.add(cle)
        dossiers[:] = sorted(d for d in dossiers if garder(d, fichiers))
        yield Path(racine), sorted(fichiers)


# ---------------------------------------------------------------- les profils


def profils(hermes: Path, releve: Releve) -> dict[str, Path]:
    """`default`, la racine ; chaque `profiles/<nom>/` non caché qui porte un `config.yaml`."""
    trouves = {"default": hermes}
    dossier = hermes / "profiles"
    if not dossier.is_dir():
        return trouves
    for sous in sorted(dossier.iterdir(), key=lambda p: p.name):
        if sous.name.startswith(".") or not (sous / "config.yaml").is_file():
            continue
        if sous.name == "default":
            releve.anomalies.append(
                f"{abreger(sous)} : sauté, `default` est la racine de Hermes"
            )
            continue
        trouves[sous.name] = sous
    return trouves


def config_profil(dossier: Path, releve: Releve) -> dict[str, Any]:
    fichier = dossier / "config.yaml"
    if not fichier.is_file():
        return {}
    try:
        donnees = lire_yaml(fichier)
    except Illisible as e:
        releve.anomalies.append(str(e))
        return {}
    if donnees is None:
        return {}
    if not isinstance(donnees, dict):
        releve.anomalies.append(f"{abreger(fichier)} : une table de clés est attendue")
        return {}
    return donnees


# ---------------------------------------------------------------- skill


def entete_skill(fichier: Path, releve: Releve) -> dict[str, Any]:
    """L'en-tête YAML d'un `SKILL.md`, lu comme Hermes : repli ligne à ligne sur un YAML faux."""
    try:
        texte = lire_texte(fichier).removeprefix("﻿")
    except Illisible as e:
        releve.anomalies.append(str(e))
        return {}
    fin = FIN_ENTETE.search(texte[3:]) if texte.startswith("---") else None
    if fin is None:
        return {}
    bloc = texte[3 : fin.start() + 3]
    try:
        donnees = yaml.safe_load(bloc)
    except yaml.YAMLError:
        donnees = None
        repli: dict[str, Any] = {}
        for ligne in bloc.strip().split("\n"):
            if ":" in ligne:
                cle, valeur = ligne.split(":", 1)
                repli[cle.strip()] = valeur.strip()
        return repli
    return donnees if isinstance(donnees, dict) else {}


def skills(profil: str, dossier: Path, releve: Releve) -> None:
    base = dossier / "skills"
    if not base.is_dir():
        return

    def garder(nom: str, fichiers: list[str]) -> bool:
        return nom not in EXCLUS_SKILLS and not (
            "SKILL.md" in fichiers and nom in SOUTIEN_SKILLS
        )

    for racine, fichiers in _parcourir(base, garder):
        if "SKILL.md" not in fichiers:
            continue
        fichier = racine / "SKILL.md"
        if not fichier.exists():
            releve.armes.append(arme("skill", profil, racine.name, "absent", fichier))
            continue
        entete = entete_skill(fichier, releve)
        nom = str(entete.get("name") or "").strip() or racine.name
        plus = _description(entete.get("description"))
        releve.armes.append(arme("skill", profil, nom, "installe", fichier, **plus))


# ---------------------------------------------------------------- outil, mcp, plugin


def outils_config(
    profil: str, dossier: Path, cfg: dict[str, Any], releve: Releve
) -> None:
    origines: dict[str, list[str]] = {}
    for nom in _liste(cfg.get("toolsets")):
        origines.setdefault(nom, []).append("toolsets")
    plateformes = cfg.get("platform_toolsets")
    if isinstance(plateformes, dict):
        for plateforme in sorted(plateformes, key=str):
            for nom in _liste(plateformes[plateforme]):
                origines.setdefault(nom, []).append(f"platform_toolsets.{plateforme}")
    for nom, liste in origines.items():
        releve.armes.append(
            arme("outil", profil, nom, "actif", dossier / "config.yaml",
                 origines=sorted(set(liste)))
        )  # fmt: skip


def _active(valeur: Any) -> bool:
    """`mcp_server_enabled` de Hermes : absent, nul ou illisible vaut activé."""
    if isinstance(valeur, str):
        return valeur.strip().lower() not in FAUX
    if isinstance(valeur, bool | int | float):
        return bool(valeur)
    return True


def mcp(profil: str, dossier: Path, cfg: dict[str, Any], releve: Releve) -> None:
    serveurs = cfg.get("mcp_servers")
    if not isinstance(serveurs, dict):
        return
    for nom in sorted(serveurs, key=str):
        conf = serveurs[nom] if isinstance(serveurs[nom], dict) else {}
        etat = "actif" if _active(conf.get("enabled", True)) else "desactive"
        transport = (
            "http" if "url" in conf else "stdio" if "command" in conf else "inconnu"
        )
        releve.armes.append(
            arme(
                "mcp",
                profil,
                str(nom),
                etat,
                dossier / "config.yaml",
                transport=transport,
            )
        )


def _manifeste(fichier: Path, releve: Releve) -> dict[str, Any]:
    if not fichier.is_file():
        return {}
    try:
        donnees = lire_yaml(fichier)
    except Illisible as e:
        releve.anomalies.append(str(e))
        return {}
    if donnees is not None and not isinstance(donnees, dict):
        releve.anomalies.append(f"{abreger(fichier)} : une table de clés est attendue")
    return donnees if isinstance(donnees, dict) else {}


def plugins(profil: str, dossier: Path, cfg: dict[str, Any], releve: Releve) -> None:
    racine = dossier / "plugins"
    if not racine.is_dir():
        return
    reglage = cfg.get("plugins") if isinstance(cfg.get("plugins"), dict) else {}
    actives, coupes = (
        set(_liste(reglage.get("enabled"))),
        set(_liste(reglage.get("disabled"))),
    )
    memoire = cfg.get("memory") if isinstance(cfg.get("memory"), dict) else {}
    fournisseur = _texte(memoire.get("provider"))
    for sous in sorted(racine.iterdir(), key=lambda p: p.name):
        if sous.name.startswith(".") or not sous.is_dir():
            continue
        fichier = sous / "plugin.yaml"
        manifeste = _manifeste(fichier, releve)
        nom = _texte(manifeste.get("name")) or sous.name
        alias = {nom, sous.name}
        etat = (
            "desactive" if alias & coupes else "actif" if alias & actives else "inactif"
        )
        plus = _description(manifeste.get("description"))
        if manifeste.get("kind") == "exclusive" and fournisseur in alias:
            plus["fournisseur_memoire"] = (
                True  # choisi par memory.provider, hors de la liste
            )
        if (sous / "dashboard" / "manifest.json").is_file():
            plus["onglet"] = True
        preuve = fichier if fichier.is_file() else sous
        releve.armes.append(arme("plugin", profil, nom, etat, preuve, **plus))
        for outil in _liste(manifeste.get("provides_tools")):
            releve.armes.append(
                arme("outil", profil, outil, etat, fichier,
                     origines=[f"provides_tools:{nom}"], declare=True)
            )  # fmt: skip


# ---------------------------------------------------------------- script, routine


def scripts(profil: str, dossier: Path, releve: Releve) -> None:
    base = dossier / "scripts"
    if not base.is_dir():
        return

    def garder(nom: str, _fichiers: list[str]) -> bool:
        return not nom.startswith(".") and nom != "__pycache__"

    for racine, fichiers in _parcourir(base, garder):
        for nom in fichiers:
            if nom.startswith("."):
                continue
            fichier = racine / nom
            relatif = fichier.relative_to(base).as_posix()
            etat = _etat_fichier(fichier, "installe")
            releve.armes.append(arme("script", profil, relatif, etat, fichier))


def _cadence(job: dict[str, Any]) -> dict[str, str]:
    programme = job.get("schedule") if isinstance(job.get("schedule"), dict) else {}
    valeur = (
        job.get("schedule_display") or programme.get("display") or programme.get("expr")
    )
    return {"cadence": str(valeur)} if valeur else {}


def routines(profil: str, dossier: Path, releve: Releve) -> None:
    fichier = dossier / "cron" / "jobs.json"
    if not fichier.is_file():
        return
    try:
        jobs = lire_jobs(fichier)
    except (OSError, ValueError, TypeError) as e:
        # TypeError : un JSON lisible mais mal formé (`{"jobs": 5}`), que `lire_jobs` parcourt.
        releve.anomalies.append(f"{abreger(fichier)} : illisible ({type(e).__name__})")
        return
    for rang, job in enumerate(jobs):
        nom = str(job.get("name") or job.get("id") or "").strip()
        if not nom:
            nom = f"#{rang}"
            releve.anomalies.append(
                f"{abreger(fichier)} : routine {nom} sans name ni id"
            )
        releve.armes.append(
            arme("routine", profil, nom, etat_job(job), fichier, **_cadence(job))
        )
