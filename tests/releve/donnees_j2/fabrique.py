"""La fabrique des tests de A7 (J2) : le relevé figé, les doublures, la source factice, le plan lu.

Le relevé figé (`releve-fige.json`, à la forme d'A7-1) porte les identifiants des 15 routines de
default relevés le 11/11, dont 4 en pause ([source privée], lectures[3],
élément 14 ; [source privée]), des noms factices, et les listes de la config
racine lues le 11/11 par /usr/bin/grep -n, une clé nommée à la fois (platform_toolsets,
plugins.enabled, command_allowlist, approvals ; règle 2 des règles communes). La doublure de
default se construit depuis lui. Les faux secrets se construisent à l'exécution.

Rien ici n'appelle notre code de relève : la fabrique pose des fichiers et lit des lignes.

Complétée par l'auteur des tests de M8 (J2, vague A bis, critère M8-6 ;
[source privée] de la campagne) : `scripts/decision/` dans `FICHIERS`,
`routines/decision/` dans `DOSSIERS_ROUTINES`, et quatre pièces factices de la source : le script
et l'entrée du signal (M2-2), le script et l'entrée de l'échantillonnage d'A3, que M8-3 nomme.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ..conftest import job, octets_jobs

ICI = Path(__file__).resolve().parent
HARNAIS = ICI.parents[2]
FIGE = ICI / "releve-fige.json"
EXTRAIT_GOALS = ICI / "goals-v0.22.5-extrait.py.txt"
DOUBLURE = ICI / "doublure_j2.py"
MANIFESTE_REEL = HARNAIS / "profils" / "default" / "releve.yaml"
PATRON_HARNAIS = HARNAIS / "skills" / "patron"
EMPIRE_EXEMPLE = HARNAIS / "empire.yaml"

# A7-3 : la liste `fichiers` du manifeste de default. M8-6 (vague A bis) y ajoute
# `scripts/decision/`, et `routines/decision/` aux dossiers de routines : les pièces de M2-2
# (le lanceur du signal et son entrée « ajouter »).
FICHIERS = (
    "SOUL.md",
    "skills/empire/marechale/",
    "skills/empire/anti-complaisance/",
    "skills/empire/decision/",
    # AP42, AP43 : l index des playbooks et la doctrine de recherche, posés sous skills/empire/.
    "skills/empire/playbooks/",
    "skills/patron/",
    # L'intégration de la vague 2 (G10) : la skill de crise rendue pour l'orchestratrice.
    "skills/empire/crise/",
    "skills/empire/doctrine/",
    # H5 (AP70) : la skill hermes-bot-fleet de la racine, amendée sans le wrapper.
    "skills/hermes-bot-fleet/",
    "scripts/amadeus/",
    "scripts/controle/",
    "scripts/decision/",
    # AP35 : les trois routines sans agent (catalogues d orion, usage de l évaluateur, coût).
    "scripts/orion-catalogues/",
    "scripts/evaluateur-usage/",
    "scripts/pulse-couts/",
    "plugins/empire/",
    "plugins/empire-observateur/",
)
DOSSIERS_ROUTINES = (
    "routines/amadeus/",
    "routines/controle/",
    "routines/decision/",
    "routines/orion-catalogues/",
    "routines/evaluateur-usage/",
    "routines/pulse-couts/",
)
# A7-5 et arbitrage A2 : deux suppressions, deux « modifier » à la forme d'A2-6, mot pour mot.
# L'intégration de la vague 2 ajoute l'archiveur nocturne (D-4 du tri des généraux, EX-515).
# Décision du pilote du 19/11 (amendement H4, bloquant de controleur-h4.json, critère 3) : le
# monde de ces tests suit le manifeste réel. H2 y passe 76ae44ee7a4b (la décision « Mails »,
# [source privée]) et 8dcf5749bfc7 (orion-qualificateur, DO-S7) à `supprimer` : cinq ici,
# dans l'ordre du manifeste. La routine gardée et active des essais devient GARDEE_ACTIVE.
SUPPRIMEES = (
    "a0c744c3f4c9",
    "8a1799f6634f",
    "76ae44ee7a4b",
    "40fa8d1f6b1f",
    "8dcf5749bfc7",
)
# Même décision : une routine que le manifeste réel garde (l'essai A7-5 du manifeste réel l'exige
# « garder », avec 5746af08dbf3) et que le relevé figé tient active, sans skill, livrée en local,
# comme 76ae44ee7a4b l'était (nom au relevé figé : essai-cost-logger).
GARDEE_ACTIVE = "23bf07797eed"
MODIFIEES = {
    "f723721da313": {
        "script": "amadeus/relais-cost-watchdog.py",
        "deliver": "local",
        "failure_deliver": "discord",
    },
    "682ae95e647c": {
        "script": "amadeus/relais-serve-watch.py",
        "deliver": "local",
        "failure_deliver": "discord",
    },
}
# A7-4 : les skills de l'Empire posés et épinglés, les skills rendus de la source factice.
# La vague 2 ajoute la skill de crise de l'orchestratrice (G10).
SKILLS_EMPIRE = (
    "anti-complaisance",
    "crise",
    "decision",
    "doctrine",
    "marechale",
    "patron",
    "playbooks",
)
RENDUS = ("deep-research", "grille-controle", "obsidian-dashboards")
ARCHIVES_NON_CITES = ("empire-dashboards", "github")
# Les ajouts factices d'A2 et d'A3 (un fichier par entrée, forme de docs/releve.md:64).
AJOUTS = {
    "routines/amadeus/amadeus-suivi.yaml": {
        "decision": "ajouter", "nom": "amadeus-suivi", "schedule": "every 15m",
        "script": "amadeus/suivi.py", "no_agent": True, "deliver": "local",
        "failure_deliver": "discord", "reprendre": True,
    },
    "routines/amadeus/amadeus-vigie.yaml": {
        "decision": "ajouter", "nom": "amadeus-vigie", "schedule": "every 5m",
        "script": "amadeus/vigie.py", "no_agent": True, "deliver": "discord",
        "failure_deliver": "discord", "reprendre": True,
    },
    "routines/controle/controle-tirage.yaml": {
        "decision": "ajouter", "nom": "controle-tirage", "schedule": "every 1h",
        "prompt": "Tirage factice du contrôle.", "skills": ["grille-controle"],
        "deliver": "local", "reprendre": True,
    },
    # M8-3 et M8-6 (vague A bis) : l'échantillonnage d'A3 et le signal de M2-2, deux scripts
    # `.py` sans agent. `reprendre` est factice : les tests d'A7 reprennent chaque ajout de la
    # fabrique à l'étape 4 (test_a7_5_les_ajouts_naissent_en_pause_puis_sont_repris).
    "routines/controle/controle-echantillonnage.yaml": {
        "decision": "ajouter", "nom": "controle-echantillonnage", "schedule": "every 1h",
        "script": "controle/echantillonner.py", "no_agent": True, "deliver": "local",
        "reprendre": True,
    },
    "routines/decision/decision-signaux.yaml": {
        "decision": "ajouter", "nom": "decision-signaux", "schedule": "every 1h",
        "script": "decision/suivre-signaux.py", "no_agent": True, "deliver": "local",
        "reprendre": True,
    },
}  # fmt: skip
# Les deux références d'A7-7 (a) dans le manifeste de la fabrique.
VAR_FOURNISSEUR = "EMPIRE_ESSAI_FOURNISSEUR_API_KEY"
VAR_HASH = "HERMES_DASHBOARD_BASIC_AUTH_PASSWORD_HASH"
REFERENCES = {
    "custom_providers.0.api_key": "${" + VAR_FOURNISSEUR + "}",
    "dashboard.basic_auth.password_hash": "${" + VAR_HASH + "}",
}
# Une cible de livraison factice : jamais dans un relevé (A7-1).
CIBLE_DISCORD = "100000000000000042"
# A7-10 : les sections de `hermes.*` poussées dans la config de Hermes.
SECTIONS_POUSSEES = (
    "agent", "checkpoints", "delegation", "goals", "kanban", "orchestrateur", "plugins",
    "tool_loop_guardrails",
)  # fmt: skip
CHAMPS_RELEVE = (
    "routines",
    "skills",
    "reglages",
    "en_clair",
    "copies",
    "depots_imbriques",
)


# ------------------------------------------------------------------ les faux secrets


def faux_secrets() -> dict[str, str]:
    """Des valeurs à forme de secret, construites à l'exécution ([source privée])."""
    return {
        "api_key": "fx" + "Cle" + secrets.token_hex(16),
        "password_hash": "scrypt" + "Fx" + secrets.token_hex(24),
        "env": "fx" + "Env" + secrets.token_hex(16),
        "prompt": "fx" + "Prompt" + secrets.token_hex(16),
    }


def absents(faux: dict[str, str], *textes: Any) -> list[str]:
    """Les faux secrets trouvés dans les textes (vide : aucun)."""
    tout = "\n".join(
        t if isinstance(t, str) else json.dumps(t, default=str) for t in textes
    )
    return [k for k, v in faux.items() if v in tout]


# ------------------------------------------------------------------ le relevé figé


def lire_fige() -> dict[str, Any]:
    return json.loads(FIGE.read_text(encoding="utf-8"))


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def deplier(plat: dict[str, Any]) -> dict[str, Any]:
    """Une table plate à clés pointées, rendue imbriquée."""
    sortie: dict[str, Any] = {}
    for cle, valeur in plat.items():
        noeud = sortie
        parties = cle.split(".")
        for p in parties[:-1]:
            noeud = noeud.setdefault(p, {})
        noeud[parties[-1]] = copy.deepcopy(valeur)
    return sortie


def fusion(base: dict[str, Any], dessus: dict[str, Any]) -> dict[str, Any]:
    sortie = copy.deepcopy(base)
    for cle, valeur in dessus.items():
        if isinstance(valeur, dict) and isinstance(sortie.get(cle), dict):
            sortie[cle] = fusion(sortie[cle], valeur)
        else:
            sortie[cle] = copy.deepcopy(valeur)
    return sortie


# ------------------------------------------------------------------ la doublure de default


def config_default(fige: dict[str, Any], faux: dict[str, str]) -> dict[str, Any]:
    """La config racine de la doublure : les réglages du relevé figé, deux valeurs en clair
    (A7-7), et des clés qu'aucun relevé ne compare."""
    autres = {
        "model": {"default": "modele-factice", "provider": "openrouter"},
        "toolsets": ["hermes-cli"],
        "memory": {"provider": "mnemosyne"},
        "approvals": {"mode": "smart", "timeout": 300},
        "kanban": {"dispatch_in_gateway": True, "orchestrator_profile": "", "default_assignee": ""},
        "mcp_servers": {"context7": {"command": "npx", "args": ["-y", "@upstash/context7-mcp"]}},
        "custom_providers": [
            {"name": "fournisseur-factice", "base_url": "http://127.0.0.1:9", "api_key": faux["api_key"]}
        ],
        "dashboard": {"basic_auth": {"password_hash": faux["password_hash"]}},
    }  # fmt: skip
    return fusion(deplier(fige["reglages"]), autres)


def _etat(routine: dict[str, Any]) -> dict[str, Any]:
    if routine["etat"] == "en pause":
        return {
            "enabled": False,
            "state": "paused",
            "paused_at": "2026-10-28T12:01:00+01:00",
        }
    return {"enabled": True, "state": "scheduled", "paused_at": None}


def jobs_default(fige: dict[str, Any], faux: dict[str, str]) -> list[dict[str, Any]]:
    jobs = []
    for r in fige["routines"]:
        deliver = (
            f"discord:{CIBLE_DISCORD}" if r["deliver"] == "discord" else r["deliver"]
        )
        prompt = f"Routine factice {r['name']}."
        # Un prompt qui porte un faux secret (A7-1), sur une routine gardée : il reste dans
        # jobs.json pendant toute la relève (décision du pilote du 19/11, amendement H4).
        if r["id"] == GARDEE_ACTIVE:
            prompt += f" Jeton : {faux['prompt']}"
        jobs.append(
            job(r["id"], r["name"], "every 1h", prompt=prompt, skills=list(r["skills"]),
                deliver=deliver, **_etat(r))
        )  # fmt: skip
    return jobs


def _skill(dossier: Path, nom: str) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "SKILL.md").write_text(f"---\nname: {nom}\n---\nSkill factice {nom}.\n")


def _illisible(chemin: Path, texte: str) -> None:
    """Un magasin ou une copie : écrit, puis fermé à la lecture (la relève ne l'ouvre jamais)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte)
    chemin.chmod(0)


def construire_default(
    racine: Path, faux: dict[str, str], fige: dict[str, Any] | None = None
) -> None:
    """La doublure de default à la racine : tout ce que le relevé figé dit, et le reste."""
    fige = fige or lire_fige()
    cfg = config_default(fige, faux)
    texte_cfg = yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)
    (racine / "config.yaml").write_text(texte_cfg)
    (racine / "SOUL.md").write_text("# Amadeus\nAncienne SOUL factice.\n")
    (racine / "profile.yaml").write_text("description: ''\ndescription_auto: false\n")
    (racine / "memories").mkdir(exist_ok=True)
    (racine / "memories" / "MEMORY.md").write_text("Mémoire factice.\n§\nAutre.\n")
    (racine / "memories" / "USER.md").write_text("Préférence factice.\n")
    _illisible(racine / ".env", f"OPENROUTER_API_KEY={faux['env']}\n")
    (racine / "cron").mkdir(exist_ok=True)
    (racine / "cron" / "jobs.json").write_bytes(octets_jobs(jobs_default(fige, faux)))
    os.chmod(racine / "cron" / "jobs.json", 0o600)
    for rel in fige["skills"]["actifs"]:
        _skill((racine / rel).parent, Path(rel).parent.name)
    for nom in fige["skills"]["archives"]:
        _skill(racine / "skills" / ".archive" / nom, nom)
    (racine / "skills" / ".usage.json").write_text("{}\n")
    for rel in fige["copies"]:
        _illisible(racine / rel, texte_cfg)
    for rel in fige["depots_imbriques"]:
        depot_imbrique(racine / rel)
    # Les dossiers des plugins et des scripts existent en production ([source privée],
    # § 3.7 et § 5) : un plugin et un script factices.
    (racine / "plugins" / "freelance").mkdir(parents=True, exist_ok=True)
    (racine / "plugins" / "freelance" / "plugin.yaml").write_text("name: freelance\n")
    (racine / "scripts").mkdir(exist_ok=True)
    (racine / "scripts" / "cost-watchdog.py").write_text('"""Script factice."""\n')
    construire_essai(racine, faux)


def depot_imbrique(dossier: Path) -> None:
    (dossier / ".git").mkdir(parents=True, exist_ok=True)
    (dossier / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (dossier / "LISEZMOI.md").write_text("Un dépôt imbriqué factice.\n")


def construire_essai(racine: Path, faux: dict[str, str]) -> Path:
    """La doublure de default-essai : un clone sans cron/ (critère A7, « Les tests à écrire
    d'abord ») ; config.yaml, SOUL.md, memories/, skills/ et plugins/ copiés, scripts/ vide
    (F-B3)."""
    essai = racine / "profiles" / "default-essai"
    essai.mkdir(parents=True, exist_ok=True)
    shutil.copy2(racine / "config.yaml", essai / "config.yaml")
    shutil.copy2(racine / "SOUL.md", essai / "SOUL.md")
    shutil.copytree(racine / "memories", essai / "memories", dirs_exist_ok=True)
    shutil.copytree(racine / "skills", essai / "skills", dirs_exist_ok=True)
    shutil.copytree(racine / "plugins", essai / "plugins", dirs_exist_ok=True)
    (essai / "scripts").mkdir(exist_ok=True)
    _illisible(essai / ".env", f"OPENROUTER_API_KEY={faux['env']}\n")
    return essai


# ------------------------------------------------------------------ la source factice


SOUL_FACTICE = """# Amadeus, la Maréchale (SOUL factice des tests)

Classer, router, suivre. Ne pas produire.

## Les skills
- `marechale` : classer et router les missions
- `patron` : le patron des missions
- `anti-complaisance` : dire ce qui ne va pas
- `decision` : la fiche de décision
- `deep-research` : la recherche approfondie
"""


def decisions(fige: dict[str, Any]) -> list[dict[str, Any]]:
    """Une décision par routine du relevé (A7-5)."""
    sortie = []
    for r in fige["routines"]:
        if r["id"] in SUPPRIMEES:
            sortie.append({"id": r["id"], "decision": "supprimer"})
        elif r["id"] in MODIFIEES:
            sortie.append(
                {
                    "id": r["id"],
                    "decision": "modifier",
                    "changements": dict(MODIFIEES[r["id"]]),
                }
            )
        else:
            sortie.append({"id": r["id"], "decision": "garder"})
    return sortie


def manifeste_fabrique(
    sha: str | None, fige: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Le manifeste de default de la fabrique, aux clés de l'interface des tests."""
    fige = fige or lire_fige()
    m: dict[str, Any] = {
        "profil": "default",
        "conditions": {
            "examen_entree": "preuves/examen.md",
            "demonstration": "preuves/demo.md",
        },
        "fichiers": list(FICHIERS),
        "description_fichier": "description.md",
        "routines_dossiers": list(DOSSIERS_ROUTINES),
        "reglages": dict(REFERENCES),
        "routines": decisions(fige),
        "memoire": {"retraits": []},
        "rebranchements": [],
    }
    if sha is not None:
        m["releve_sha256"] = sha
    return m


def ecrire_manifeste(source: Path, manifeste: dict[str, Any]) -> None:
    (source / "releve.yaml").write_text(
        yaml.safe_dump(manifeste, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def lire_manifeste_source(source: Path) -> dict[str, Any]:
    return yaml.safe_load((source / "releve.yaml").read_text(encoding="utf-8"))


def construire_source(source: Path, soul: str = SOUL_FACTICE) -> Path:
    """Les pièces des autres paquets, factices, aux noms fixés par la carte ; skills/patron/ est
    une copie de celui du harnais (A7-3)."""
    (source / "preuves").mkdir(parents=True, exist_ok=True)
    (source / "preuves" / "examen.md").write_text("examen factice passé\n")
    (source / "preuves" / "demo.md").write_text("démonstration factice passée\n")
    (source / "SOUL.md").write_text(soul)
    (source / "description.md").write_text(
        "Amadeus, la Maréchale : classe, route et suit les missions de l'Empire.\n"
    )
    for nom in (
        "marechale",
        "anti-complaisance",
        "decision",
        "crise",
        "playbooks",
        "doctrine",
    ):
        _skill(source / "skills" / "empire" / nom, nom)
    shutil.copytree(PATRON_HARNAIS, source / "skills" / "patron")
    _skill(source / "skills" / "hermes-bot-fleet", "hermes-bot-fleet")
    for rel in ("scripts/amadeus/suivi.py", "scripts/amadeus/vigie.py",
                "scripts/amadeus/relais-cost-watchdog.py", "scripts/amadeus/relais-serve-watch.py",
                "scripts/controle/tirage.py", "scripts/controle/echantillonner.py",
                "scripts/decision/suivre-signaux.py",
                "scripts/orion-catalogues/orion-catalogues.py",
                "scripts/evaluateur-usage/evaluateur-usage.py",
                "scripts/pulse-couts/pulse-couts.py"):  # fmt: skip
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        (source / rel).write_text('"""Script factice des tests."""\n')
    for rel in ("plugins/empire/__init__.py", "plugins/empire/plugin.yaml",
                "plugins/empire-observateur/__init__.py"):  # fmt: skip
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        (source / rel).write_text("# pièce factice des tests\n")
    for rel in DOSSIERS_ROUTINES:
        (source / rel).mkdir(parents=True, exist_ok=True)
    for rel, entree in AJOUTS.items():
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        (source / rel).write_text(
            yaml.safe_dump(entree, allow_unicode=True, sort_keys=False)
        )
    return source


def manifeste_reel() -> dict[str, Any]:
    """`profils/default/releve.yaml` du harnais, tel que le soldat l'écrit."""
    return yaml.safe_load(MANIFESTE_REEL.read_text(encoding="utf-8"))


def manifeste_assemble(sha: str, fige: dict[str, Any] | None = None) -> dict[str, Any]:
    """Le manifeste réel, ses conditions, ses décisions de routines et l'empreinte de son relevé
    remplacées par celles de la fabrique : le reste (fichiers, réglages, description, dossiers
    de routines, mémoire) est celui du soldat."""
    fige = fige or lire_fige()
    fab = manifeste_fabrique(sha, fige)
    m = manifeste_reel()
    m["conditions"] = fab["conditions"]
    m["routines"] = fab["routines"]
    m["releve_sha256"] = sha
    return m


# ------------------------------------------------------------------ la doublure de hermes


def lanceur(tmp_path: Path) -> Path:
    lanceur = tmp_path / "bin-j2" / "hermes"
    lanceur.parent.mkdir(exist_ok=True)
    journal = tmp_path / "doublure-j2.jsonl"
    lanceur.write_text(
        f'#!/bin/sh\nDOUBLURE_JOURNAL="{journal}" exec "{sys.executable}" "{DOUBLURE}" "$@"\n'
    )
    lanceur.chmod(0o755)
    return lanceur


def appels(tmp_path: Path) -> list[list[str]]:
    chemin = tmp_path / "doublure-j2.jsonl"
    if not chemin.exists():
        return []
    return [json.loads(x)["argv"] for x in chemin.read_text().splitlines() if x.strip()]


# ------------------------------------------------------------------ le monde d'un test


@dataclass
class Monde:
    tmp: Path
    racine: Path
    source: Path
    fige: Path
    reglages: dict[str, Any]
    faux: dict[str, str]

    @property
    def essai(self) -> Path:
        return self.racine / "profiles" / "default-essai"

    @property
    def dossier_releve(self) -> Path:
        return self.tmp / "releves" / "default"

    def manifeste(self) -> dict[str, Any]:
        return lire_manifeste_source(self.source)

    def ecrire(self, manifeste: dict[str, Any]) -> None:
        ecrire_manifeste(self.source, manifeste)


def monde(tmp_path: Path, ecrire_config, racine: Path, **sections) -> Monde:
    """Default à la racine (et default-essai), la source factice, le relevé figé, la doublure."""
    faux = faux_secrets()
    construire_default(racine, faux)
    fige = tmp_path / "releve-default.json"
    shutil.copyfile(FIGE, fige)
    source = construire_source(tmp_path / "profils" / "default")
    ecrire_manifeste(source, manifeste_fabrique(sha256(fige)))
    reglages = ecrire_config(commandes={"hermes": [str(lanceur(tmp_path))]}, **sections)
    return Monde(tmp_path, racine, source, fige, reglages, faux)


def avec(reglages: dict[str, Any], dessus: dict[str, Any]) -> dict[str, Any]:
    """Des réglages passés par un dictionnaire, hors du chargeur (règle 4 des règles communes)."""
    return fusion(reglages, dessus)


# Les routines de la Poste dans la racine de conftest.py (JOBS_POSTE).
ROUTINES_POSTE = ("aaaaaaaaaa01", "aaaaaaaaaa02", "aaaaaaaaaa03")


def source_minimale(
    tmp_path: Path, profil: str, reglages: dict[str, Any] | None = None
) -> Path:
    """Une mise à jour réduite (SOUL et preuves), sans relevé ni pièce d'un autre paquet : le
    plan ne porte que ce qu'`empire.yaml` pousse (essais de R39)."""
    source = tmp_path / "profils-min" / profil
    (source / "preuves").mkdir(parents=True, exist_ok=True)
    (source / "preuves" / "examen.md").write_text("examen factice passé\n")
    (source / "preuves" / "demo.md").write_text("démonstration factice passée\n")
    (source / "SOUL.md").write_text(f"# {profil}\nSOUL factice.\n")
    routines = [{"id": i, "decision": "garder"} for i in ROUTINES_POSTE]
    m = {
        "profil": profil,
        "conditions": {
            "examen_entree": "preuves/examen.md",
            "demonstration": "preuves/demo.md",
        },
        "fichiers": ["SOUL.md"],
        "routines": routines if profil == "poste" else [],
    }
    if reglages:
        m["reglages"] = dict(reglages)
    ecrire_manifeste(source, m)
    return source


def racine_simple(racine: Path) -> Path:
    """La racine de conftest.py, avec default-essai et une config racine qui porte
    `kanban.failure_limit: 2` (la valeur « au relevé » des essais d'A7-10)."""
    (racine / "profiles" / "default-essai").mkdir(exist_ok=True)
    (racine / "profiles" / "default-essai" / "config.yaml").write_text("{}\n")
    (racine / "config.yaml").write_text(
        "kanban:\n  auto_decompose: false\n  failure_limit: 2\n"
    )
    return racine


def poser_extrait_goals(racine: Path) -> Path:
    """La copie des lignes 1 à 55 de hermes_cli/goals.py v0.22.5, sous le code « installé » de la
    racine de test (`<chemins.hermes>/hermes-agent/`) : DEFAULT_GATE_MAX_RETRIES = 3, ligne 52."""
    cible = racine / "hermes-agent" / "hermes_cli" / "goals.py"
    cible.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EXTRAIT_GOALS, cible)
    return cible


def hermes_exemple() -> dict[str, Any]:
    """Les sections poussées (A7-10) de `hermes` de l'empire.yaml d'exemple du harnais."""
    hermes = yaml.safe_load(EMPIRE_EXEMPLE.read_text(encoding="utf-8"))["hermes"]
    return {k: copy.deepcopy(v) for k, v in hermes.items() if k in SECTIONS_POUSSEES}


def feuilles(d: Any, prefixe: str = "") -> dict[str, Any]:
    """Les feuilles d'une table : une table se descend, une liste est une feuille."""
    if not isinstance(d, dict):
        return {prefixe: d}
    sortie: dict[str, Any] = {}
    for cle, valeur in d.items():
        chemin = f"{prefixe}.{cle}" if prefixe else str(cle)
        sortie.update(
            feuilles(valeur, chemin) if isinstance(valeur, dict) else {chemin: valeur}
        )
    return sortie


def poussees_attendues(hermes: dict[str, Any], plafond: int | None) -> dict[str, Any]:
    """Les feuilles non nulles de `hermes.*` vers `<x>.<f>` (orchestrateur : sa section retirée),
    et `organisation.plafond_agents` vers `kanban.max_in_progress` (A7-10), pour default."""
    sortie: dict[str, Any] = {}
    for section, valeur in hermes.items():
        prefixe = "" if section == "orchestrateur" else section
        for cle, v in feuilles(valeur, prefixe).items():
            if v is not None:
                sortie[cle] = v
    if plafond is not None:
        sortie["kanban.max_in_progress"] = plafond
    return sortie


# ------------------------------------------------------------------ le plan, lu


_CONFIG_SET = re.compile(r"hermes -p (\S+) config set (\S+)(?: (.*))?$")
_CURATOR = re.compile(r"hermes -p (\S+) curator (restore|archive|pin|unpin) (\S+)")


def _valeur(texte: str | None) -> Any:
    if not texte:
        return None
    try:
        jetons = shlex.split(texte)
    except ValueError:
        jetons = texte.split()
    brut = jetons[0] if jetons else ""
    try:
        return yaml.safe_load(brut)
    except yaml.YAMLError:
        return brut


def reglages_du_plan(lignes: list[str], profil: str | None = None) -> dict[str, Any]:
    """Les `config set` du plan, valeur ouverte, une table aplatie en feuilles."""
    sortie: dict[str, Any] = {}
    for ligne in lignes:
        m = _CONFIG_SET.search(ligne)
        if not m or (profil is not None and m.group(1) != profil):
            continue
        valeur = _valeur(m.group(3))
        if isinstance(valeur, dict):
            sortie.update(feuilles(valeur, m.group(2)))
        sortie[m.group(2)] = valeur
    return sortie


def profils_config_set(lignes: list[str]) -> set[str]:
    return {m.group(1) for ligne in lignes if (m := _CONFIG_SET.search(ligne))}


def curator(lignes: list[str], action: str, profil: str = "default") -> list[str]:
    return [
        m.group(3)
        for ligne in lignes
        if (m := _CURATOR.search(ligne))
        and m.group(2) == action
        and m.group(1) == profil
    ]


def plan_seul(lignes: list[str]) -> list[str]:
    """Les lignes du plan sans la liste cochée, que `preparer` rend d'un seul tenant (liste.py,
    en_texte) et dont les textes nomment `-p <profil>`."""
    return [x for x in lignes if "\n" not in x]


def index_de(lignes: list[str], motif: str) -> list[int]:
    return [i for i, ligne in enumerate(lignes) if motif in ligne]


def par_etape(lignes: list[str]) -> dict[int, list[str]]:
    """Les lignes du plan rangées sous leur en-tête « Étape N » (operations.lignes_plan)."""
    sortie: dict[int, list[str]] = {}
    courante = None
    for ligne in lignes:
        m = re.match(r"^Étape (\d+)\s*$", ligne.strip())
        if m:
            courante = int(m.group(1))
            sortie.setdefault(courante, [])
        elif courante is not None:
            sortie[courante].append(ligne)
    return sortie


def section_md(texte: str, titre: str) -> str:
    """Le corps d'une section `## <titre>` d'un document, jusqu'au titre de même niveau suivant."""
    lignes = texte.splitlines()
    debut = next(
        (i for i, x in enumerate(lignes) if x.startswith("## ") and titre in x), None
    )
    if debut is None:
        return ""
    fin = next(
        (i for i in range(debut + 1, len(lignes)) if lignes[i].startswith("## ")),
        len(lignes),
    )
    return "\n".join(lignes[debut:fin])
