"""Le relevé neuf d'un profil, en lecture seule (A7-1 et A7-2, J2).

`relever(dossier_profil, profil)` rend six champs, nommés à l'avance :

- `routines` : pour chaque routine de `cron/jobs.json`, `id`, `name`, `etat` (« active »,
  « en pause » ou « terminée »), `skills` (les noms de son champ `skills`) et `deliver` (la
  plateforme seule, sans sa cible) ;
- `skills` : `actifs`, les chemins des `SKILL.md` hors de `skills/.archive/`, relatifs au profil ;
  `archives`, les noms des dossiers de `skills/.archive/` ;
- `reglages` : la valeur de chaque clé que la relève pose ou compare (`cle_relevee` : A7-6, et
  les feuilles qu'empire.yaml pousse, A7-10), à plat (clé pointée, une table se descend, une
  liste est une feuille), sans aucune clé à forme de secret ni aucune valeur qui en porte une ;
  aucune autre clé de la config, donc aucun prompt (`personalities`, `agent.coding_instructions`,
  `<plateforme>.channel_prompts`) ;
- `en_clair` : les noms des clés à forme de secret dont la valeur est en clair, jamais la valeur ;
- `copies` : les copies de la config (`backups/config/config.yaml.good.*`, `config.yaml.bak.*`),
  par leur nom, jamais ouvertes ;
- `depots_imbriques` : les dossiers du profil qui portent leur propre `.git`.

Aucun prompt, aucun script, aucune cible de livraison. Le `.env` n'est jamais ouvert. Pour
`default`, le dossier est la racine de Hermes, sans les autres profils ni le code de Hermes
(`RACINE_HORS_DEFAULT`). La forme d'une clé à forme de secret est celle de Hermes
(`secrets_reglages.py`) unie à celle du relevé des secrets du dépôt (`depot.releve.cles` et
`depot.releve.suffixes`, `depot/defauts.yaml:37-58`) : `password_hash`, que Hermes ne masque pas,
en est donc une. En production, la fonction ne tourne que dans les blocs du Monarque.
"""

from __future__ import annotations

import datetime as dt
import functools
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.config_schema import lire_schema, resoudre
from empire_harnais.releve.cles_hermes import (
    CLE_DELEGATION_MODELE,
    CLE_KANBAN,
    CLE_ORCHESTRATEUR,
    POUSSEES_PARTOUT,
)
from empire_harnais.releve.secrets_unis import (
    Regles,
    feuilles_en_clair,
    porte_un_secret,
    regles_depot,
)
from empire_harnais.releve.empreinte import RACINE_HORS_DEFAULT, SAUTES_PARTOUT
from empire_harnais.releve.routines import lire_jobs

CHAMPS = ("routines", "skills", "reglages", "en_clair", "copies", "depots_imbriques")
# Les copies de la config racine que Hermes fait (hermes_cli/config_backups.py:44-71) et celles
# laissées à la main à la racine (inventaire, six copies au 11/11).
MOTIFS_COPIES = ("backups/config/config.yaml.good.*", "config.yaml.bak.*")
# Les clés que la relève pose ou compare (A7-1), hors des feuilles poussées par empire.yaml.
# A7-6 (c) et (d) : posées par le manifeste de default.
CLES_DU_MANIFESTE = frozenset(
    {
        "approvals.cron_mode",
        "approvals.single_query_mode",
        "browser.use_real_profile",
        "command_allowlist",
        "plugins.enabled",
    }
)
# A7-6 (b) : `platform_toolsets.<plateforme>`, lue au relevé et posée sans freelance, avec kanban.
TABLE_PLATEFORMES = "platform_toolsets"
# A7-6 (f) : `mcp_servers.<nom>.url` et `mcp_servers.<nom>.auth`, jamais le reste d'une entrée.
TABLE_MCP, FEUILLES_MCP = "mcp_servers", ("url", "auth")
# A7-10 : `organisation.plafond_agents` poussée dans `kanban.max_in_progress` (cles_hermes.py).
CLE_PLAFOND_HERMES = "kanban.max_in_progress"


class ReleveImpossible(ValueError):
    """Le profil ne se relève pas ; le motif ne porte aucune valeur."""


# ---------------------------------------------------------------- la config, à plat


def _json(valeur: Any) -> Any:
    """Une valeur que JSON sait écrire (YAML lit une date en objet)."""
    if isinstance(valeur, dict):
        return {str(k): _json(v) for k, v in valeur.items()}
    if isinstance(valeur, list):
        return [_json(v) for v in valeur]
    if isinstance(valeur, (dt.date, dt.datetime, dt.time)):
        return valeur.isoformat()
    return valeur


def lire_config(dossier: Path) -> dict[str, Any]:
    chemin = Path(dossier) / "config.yaml"
    if not chemin.is_file():
        return {}
    try:
        donnees = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    except (
        yaml.YAMLError
    ) as e:  # PyYAML recopie la ligne fautive : seul son numéro sort
        marque = getattr(e, "problem_mark", None)
        ligne = f", ligne {marque.line + 1}" if marque else ""
        raise ReleveImpossible(f"config.yaml illisible (YAML{ligne})") from None
    return donnees if isinstance(donnees, dict) else {}


def _feuilles(noeud: dict[str, Any], prefixe: str = "") -> Iterator[tuple[str, Any]]:
    for cle, valeur in noeud.items():
        chemin = f"{prefixe}.{cle}" if prefixe else str(cle)
        if isinstance(valeur, dict) and valeur:
            yield from _feuilles(valeur, chemin)
        else:
            yield chemin, valeur


def reglages_plats(cfg: dict[str, Any], regles: Regles | None = None) -> dict[str, Any]:
    """La config à plat, sans clé à forme de secret ni valeur qui en porte une. Usage interne
    de la relève ; le relevé n'en garde que les clés relevées (`reglages_releves`)."""
    regles = regles or regles_depot()
    return {c: _json(v) for c, v in _feuilles(cfg) if not porte_un_secret(c, v, regles)}


def _feuilles_du_schema(
    noeud: dict[str, Any], racine: dict[str, Any], prefixe: str = ""
) -> Iterator[str]:
    noeud = resoudre(noeud, racine)
    proprietes = noeud.get("properties")
    if not proprietes:
        if prefixe:
            yield prefixe
        return
    for cle, sous in proprietes.items():
        yield from _feuilles_du_schema(
            sous, racine, f"{prefixe}.{cle}" if prefixe else cle
        )


@functools.lru_cache(maxsize=1)
def cles_poussees_possibles() -> frozenset[str]:
    """A7-10 : chaque clé de Hermes qu'empire.yaml peut pousser, tirée du schéma.
    `hermes.<x>.<f>` vers `<x>.<f>` pour les sections de `POUSSEES_PARTOUT` et `hermes.kanban` ;
    `hermes.orchestrateur.<y>.<f>` vers `<y>.<f>` ; et `kanban.max_in_progress`."""
    schema = lire_schema()
    hermes = resoudre(schema["properties"]["hermes"], schema)["properties"]
    cles = {CLE_PLAFOND_HERMES, CLE_DELEGATION_MODELE}
    for section in (*POUSSEES_PARTOUT, CLE_KANBAN):
        nom = section.split(".", 1)[1]
        cles |= set(_feuilles_du_schema(hermes.get(nom, {}), schema, nom))
    nom_orchestrateur = CLE_ORCHESTRATEUR.split(".", 1)[1]
    cles |= set(_feuilles_du_schema(hermes.get(nom_orchestrateur, {}), schema))
    return frozenset(cles)


def cle_relevee(cle: str) -> bool:
    """Vrai si la relève pose ou compare cette clé de Hermes (A7-6, A7-10). A7-11 ne lit aucune
    clé de config.yaml : la version, les constats et le terminal viennent d'empire.yaml et du code
    installé, l'environnement reste un geste du pilote."""
    parties = cle.split(".")
    if cle in CLES_DU_MANIFESTE or cle in cles_poussees_possibles():
        return True
    if parties[0] == TABLE_PLATEFORMES:
        return len(parties) == 2
    return parties[0] == TABLE_MCP and len(parties) == 3 and parties[2] in FEUILLES_MCP


def reglages_releves(
    cfg: dict[str, Any], regles: Regles | None = None
) -> dict[str, Any]:
    """Le champ `reglages` du relevé (A7-1) : les seules clés relevées, sans forme de secret."""
    return {c: v for c, v in reglages_plats(cfg, regles).items() if cle_relevee(c)}


def cles_en_clair(cfg: dict[str, Any], regles: Regles | None = None) -> list[str]:
    regles = regles or regles_depot()
    return sorted(
        {c for k, v in cfg.items() for c in feuilles_en_clair(str(k), v, regles)}
    )


# ---------------------------------------------------------------- routines, skills, copies


def etat_routine(job: dict[str, Any]) -> str:
    if job.get("state") == "completed":
        return "terminée"
    if (
        not job.get("enabled", True)
        or job.get("state") == "paused"
        or job.get("paused_at")
    ):
        return "en pause"
    return "active"


def _plateforme(deliver: Any) -> str | None:
    return str(deliver).split(":", 1)[0] if deliver else None


def _routines(dossier: Path) -> list[dict[str, Any]]:
    try:
        jobs = lire_jobs(dossier / "cron" / "jobs.json")[1]
    except ValueError:
        raise ReleveImpossible("cron/jobs.json illisible (JSON)") from None
    sortie = []
    for j in jobs:
        skills = j.get("skills") or []
        sortie.append(
            {
                "id": j.get("id"),
                "name": j.get("name"),
                "etat": etat_routine(j),
                "skills": [
                    str(s) for s in (skills if isinstance(skills, list) else [skills])
                ],
                "deliver": _plateforme(j.get("deliver")),
            }
        )
    return sortie


def _skills(dossier: Path) -> dict[str, list[str]]:
    base = dossier / "skills"
    actifs: list[str] = []
    for chemin, sous, noms in os.walk(base, followlinks=False):
        exclus = SAUTES_PARTOUT | ({".archive"} if Path(chemin) == base else set())
        sous[:] = sorted(d for d in sous if d not in exclus)
        if "SKILL.md" in noms:
            actifs.append(Path(os.path.relpath(chemin, dossier), "SKILL.md").as_posix())
    archive = base / ".archive"
    archives = (
        sorted(p.name for p in archive.iterdir() if p.is_dir() and not p.is_symlink())
        if archive.is_dir()
        else []
    )
    return {"actifs": sorted(actifs), "archives": archives}


def copies(dossier: Path) -> list[str]:
    """Les copies de la config, par leur nom : un glob lit le dossier, jamais un fichier."""
    trouvees = {
        p.relative_to(dossier).as_posix()
        for motif in MOTIFS_COPIES
        for p in Path(dossier).glob(motif)
    }
    return sorted(trouvees)


def depots_imbriques(dossier: Path, sautes: frozenset[str] = frozenset()) -> list[str]:
    trouves: list[str] = []
    for chemin, sous, noms in os.walk(dossier, followlinks=False):
        rel = os.path.relpath(chemin, dossier)
        if rel != "." and (".git" in sous or ".git" in noms):
            trouves.append(Path(rel).as_posix())
            sous[:] = []
            continue
        sous[:] = [
            d
            for d in sous
            if d not in SAUTES_PARTOUT and not (rel == "." and d in sautes)
        ]
    return sorted(trouves)


def relever(
    dossier_profil: str | os.PathLike,
    profil: str,
    regles: Regles | None = None,
) -> dict[str, Any]:
    """Le relevé neuf du profil (forme de l'en-tête) ; lève ReleveImpossible."""
    dossier = Path(dossier_profil)
    if not dossier.is_dir():
        raise ReleveImpossible(f"profil {profil} introuvable ({dossier})")
    regles = regles or regles_depot()
    sautes = RACINE_HORS_DEFAULT if profil.strip().lower() == "default" else frozenset()
    cfg = lire_config(dossier)
    return {
        "heure": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "profil": profil,
        "routines": _routines(dossier),
        "skills": _skills(dossier),
        "reglages": reglages_releves(cfg, regles),
        "en_clair": cles_en_clair(cfg, regles),
        "copies": copies(dossier),
        "depots_imbriques": depots_imbriques(dossier, sautes),
    }


# ---------------------------------------------------------------- la comparaison (A7-2)


def _ensembles(nom: str, attendu: list, neuf: list) -> list[str]:
    a, n = set(attendu), set(neuf)
    return [
        f"relevé : {nom} : {x} : au relevé, absent du profil" for x in sorted(a - n)
    ] + [f"relevé : {nom} : {x} : au profil, absent du relevé" for x in sorted(n - a)]


def differences(attendu: dict[str, Any], neuf: dict[str, Any]) -> list[str]:
    """Une ligne par différence, qui nomme le champ et l'identifiant, jamais une valeur.
    Les routines (identifiant, état), les SKILL.md actifs, les copies et les dépôts imbriqués se
    comparent à l'égalité ; les réglages, sur les seules clés du relevé (absente : nulle)."""
    lignes: list[str] = []
    ra = {r.get("id"): r for r in attendu.get("routines") or []}
    rn = {r.get("id"): r for r in neuf.get("routines") or []}
    lignes += [
        f"relevé : routines : {i} : au relevé, absente du profil"
        for i in sorted(ra.keys() - rn.keys())
    ]
    lignes += [
        f"relevé : routines : {i} : au profil, absente du relevé"
        for i in sorted(rn.keys() - ra.keys())
    ]
    for i in sorted(ra.keys() & rn.keys()):
        if ra[i].get("etat") != rn[i].get("etat"):
            lignes.append(
                f"relevé : routines : {i} : état « {ra[i].get('etat')} » au relevé, "
                f"« {rn[i].get('etat')} » au profil"
            )
    skills_a = (attendu.get("skills") or {}).get("actifs") or []
    skills_n = (neuf.get("skills") or {}).get("actifs") or []
    lignes += _ensembles("skills", skills_a, skills_n)
    reglages_n = neuf.get("reglages") or {}
    for cle, valeur in sorted((attendu.get("reglages") or {}).items()):
        if reglages_n.get(cle) != valeur:
            lignes.append(f"relevé : reglages : {cle} : changé depuis le relevé")
    lignes += _ensembles(
        "copies", attendu.get("copies") or [], neuf.get("copies") or []
    )
    lignes += _ensembles(
        "depots_imbriques",
        attendu.get("depots_imbriques") or [],
        neuf.get("depots_imbriques") or [],
    )
    return lignes
