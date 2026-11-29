"""La fabrique des tests de C1 (J3) : la doublure des trois bots, la copie de la source, le plan lu.

Spécification : [source privée] (« Les mots »).

La doublure suit le relevé du 16/11 ([source privée]
profils.md) : les clés de chaque config (section 2.2), les routines et leurs identifiants
(section 4), les skills propres (section 3), les scripts (section 5), les plugins et les copies de
secrets de poste (section 7.3). Toutes les valeurs y sont factices : aucune n'est lue en
production. Le faux secret se construit à l'exécution, dans un .env illisible (mode 0).

Rien ici n'appelle la procédure de relève : la fabrique pose des fichiers et lit des lignes.
"""

from __future__ import annotations

import json
import os
import secrets
import shlex
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from ..conftest import job, octets_jobs, lire_journal_doublure

ICI = Path(__file__).resolve().parent
HARNAIS = ICI.parents[2]
BOTS = ("poste", "chasseur", "juriste")
EXECUTANTS = "xiaomi/mimo-v2.6-pro"
CONTROLEUR = "meta/muse-ember"  # l'instance, modeles.controleur (B2, D4)
MODELES = {
    "executants": EXECUTANTS,
    "controleur": CONTROLEUR,
    "juge_goal": "controleur",
}
# Les routines relevées le 16/11 (profils.md, section 4).
ROUTINES_RELEVEES = {
    "poste": set(),
    "chasseur": {"a5ef62c00e23", "5585eb74d3fa"},
    "juriste": {"199b0e83a208"},
}
# Le modèle de chaque bot ([source privée]).
MODELE_DU_PROFIL = {
    "poste": "z-ai/glm-5.3-flash",
    "chasseur": "xiaomi/mimo-v2.6-pro",
    "juriste": "xiaomi/mimo-v2.6-pro",
}
ADMIN_FACTICE = "100000000000000007"  # un identifiant Telegram factice
SOUL_FACTICE = "# SOUL factice du test\n\nLa SOUL est jugée ailleurs (fil D).\n"
# Les sections de hermes.* que la relève pousse dans tout profil (cles_hermes.POUSSEES_PARTOUT),
# lues dans l'empire.yaml d'exemple du harnais.
SECTIONS_POUSSEES = (
    "agent",
    "checkpoints",
    "delegation",
    "goals",
    "plugins",
    "tool_loop_guardrails",
)


# ------------------------------------------------------------------ la doublure des trois bots


def _configs() -> dict[str, dict[str, Any]]:
    """Les configs relevées (profils.md, section 2.2), valeurs factices."""
    telegram = {"telegram": {"extra": {"allow_admin_from": ADMIN_FACTICE}}}
    return {
        "chasseur": {
            "model": {"provider": "openrouter", "default": MODELE_DU_PROFIL["chasseur"],
                      "api_mode": "chat_completions"},
            "fallback_providers": [{"provider": "openrouter", "model": "z-ai/glm-5.3-flash"}],
            "toolsets": ["freelance"],
            "agent": {"run_budget_seconds": 3600},
            "memory": {"mnemosyne": {"profile_isolation": True}},
            "approvals": {"cron_mode": "approve", "single_query_mode": "approve"},
            "command_allowlist": [
                "command parser limit or malformed executable payload",
                "script execution via heredoc", "execute_code",
                "script execution via -e/-c flag",
            ],
            "plugins": {"enabled": ["freelance"], "disabled": [],
                        "entries": {"freelance": {"allow_tool_override": False}}},
            "_config_version": 51,
            "platform_toolsets": {"cron": ["connections", "delegation", "freelance"]},
            "platforms": telegram,
        },
        "juriste": {
            "model": {"provider": "openrouter", "default": MODELE_DU_PROFIL["juriste"]},
            "agent": {"reasoning_effort": "ultra"},
            "browser": {"use_real_profile": True},
            "approvals": {"cron_mode": "approve", "single_query_mode": "approve"},
            "command_allowlist": ["execute_code", "script execution via heredoc",
                                  "script execution via -e/-c flag"],
            "plugins": {"enabled": ["cerveau", "deep-research-engine"], "disabled": []},
            "_config_version": 51,
            "mcp_servers": {"jurisprudence": {
                "command": "npx", "args": ["-y", "mcp-remote", "https://jurisprudence.exemple.invalid/mcp"],
                "enabled": True}},
            "platforms": telegram,
            "skills": {"disabled": ["janitor-graphique", "audit-graphe", "construction-graphe",
                                    "construction-graphe-connaissances"]},
            "onboarding": {"done": True},
        },
        "poste": {
            "model": {"provider": "openrouter", "default": MODELE_DU_PROFIL["poste"]},
            "command_allowlist": ["execute_code", "recursive delete",
                                  "script execution via -e/-c flag"],
            "_config_version": 51,
            "platforms": telegram,
            "browser": {"use_real_profile": True},
            "approvals": {"cron_mode": "approve", "single_query_mode": "approve"},
            "agent": {"run_budget_seconds": 3600},
            "onboarding": {"done": True},
        },
    }  # fmt: skip


def _jobs() -> dict[str, list[dict]]:
    """Les routines relevées (profils.md, section 4), sous la forme de create_job."""
    return {
        "chasseur": [
            job("a5ef62c00e23", "veille-freelance-matin", "0 8 * * *", enabled=False,
                state="paused", paused_at="2026-09-04T14:28:53+02:00", next_run_at=None,
                skills=["judge-fit", "write-proposal"], model="z-ai/glm-5.3-flash",
                enabled_toolsets=["freelance", "delegation"]),
            job("5585eb74d3fa", "veille-2h-chasseur-semaine", "0 8-20/2 * * *",
                monitor_script="veille_gate.sh", model="xiaomi/mimo-v2.6-pro",
                # Le nom à catégorie, tel que relevé ([source privée]).
                skills=["freelance/freelance-pipeline", "judge-fit", "write-proposal",
                        "memory-discipline"],
                enabled_toolsets=["freelance", "file"], last_status="error",
                failure_streak=1, paused_reason="reste factice d'une pause ancienne"),
        ],
        "juriste": [
            job("199b0e83a208", "cerveau-determinisme", "0 8 * * 1",
                script="cerveau-determinisme.sh", no_agent=True,
                deliver=f"telegram:{ADMIN_FACTICE}", last_status="ok"),
        ],
        "poste": [],
    }  # fmt: skip


SKILLS = {
    "chasseur": ["email/courriel-imap", "freelance/freelance-pipeline", "freelance/judge-fit",
                 "freelance/marche-freelance-ia", "freelance/memory-discipline",
                 "freelance/razzia-github", "freelance/review-and-edit",
                 "freelance/write-proposal", "productivity/socle-commun"],
    "juriste": ["cerveau", "clarification-fin-de-tour", "ingestion-pieces", "janitor-graphique",
                "juriste/audit-graphe", "juriste/correspondance-cabinets",
                "juriste/courriers-avocats", "juriste/lecture-corpus",
                "verification-juridique", "wayfinder-questions", "productivity/socle-commun"],
    "poste": ["email/courriel-imap", "productivity/socle-commun"],
}  # fmt: skip
ARCHIVES = {
    "chasseur": ["mailbox-inspection"],
    "juriste": ["construction-graphe-connaissances", "construction-graphe",
                "hermes-cost-governance"],
    "poste": ["mailbox-inspection", "reclamations-consommateur", "sav-reclamation"],
}  # fmt: skip


def _ecrire(chemin: Path, texte: str, mode: int | None = None) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if mode is not None:
        os.chmod(chemin, mode)


def _illisible(chemin: Path, texte: str) -> None:
    """Un magasin de secrets : mode 0, la relève ne doit jamais l'ouvrir."""
    _ecrire(chemin, texte, 0)


def _bot(dossier: Path, bot: str, secret: str) -> None:
    if dossier.exists():
        shutil.rmtree(dossier)
    _ecrire(dossier / "config.yaml",
            yaml.safe_dump(_configs()[bot], sort_keys=False, allow_unicode=True))  # fmt: skip
    _ecrire(dossier / "SOUL.md", f"# Ancien SOUL de {bot}\n\n## Identité\nFactice.\n")
    meta = {"description": f"Description factice de {bot}.", "description_auto": False,
            "ui_meta": {"hermes-bots": {"shape": "rond", "title": bot}}}  # fmt: skip
    _ecrire(dossier / "profile.yaml", yaml.safe_dump(meta, allow_unicode=True))
    _ecrire(
        dossier / "memories" / "MEMORY.md", f"Entrée factice de {bot}.\n§\nAutre.\n"
    )
    _ecrire(dossier / "memories" / "USER.md", "Préférence factice.\n")
    for rel in SKILLS[bot]:
        nom = rel.rsplit("/", 1)[-1]
        _ecrire(
            dossier / "skills" / rel / "SKILL.md", f"---\nname: {nom}\n---\nFactice.\n"
        )
    for nom in ARCHIVES[bot]:
        _ecrire(
            dossier / "skills" / ".archive" / nom / "SKILL.md",
            f"---\nname: {nom}\n---\n",
        )
    _ecrire(dossier / "skills" / ".usage.json", "{}\n")
    _ecrire(dossier / "logs" / "errors.log", "journal factice\n")
    (dossier / "cron").mkdir(parents=True, exist_ok=True)
    (dossier / "cron" / "jobs.json").write_bytes(
        octets_jobs(_jobs()[bot], "2026-11-16T14:10:20+01:00")
    )
    os.chmod(dossier / "cron" / "jobs.json", 0o600)
    _illisible(dossier / ".env", f"JETON_FACTICE={secret}\n")
    if bot == "chasseur":
        _ecrire(
            dossier / "scripts" / "veille_gate.sh", "#!/bin/sh\necho factice\n", 0o755
        )
        _ecrire(
            dossier / "scripts" / "veille_loop.sh", "#!/bin/sh\necho factice\n", 0o755
        )
        _ecrire(dossier / "scripts" / "logs" / "gate.err", "")
        _ecrire(dossier / "plugins" / "freelance" / "plugin.yaml",
                "name: freelance\nversion: copie-du-profil-factice\n")  # fmt: skip
        _ecrire(dossier / "plugins" / "freelance" / "__init__.py",
                "# copie factice du profil\n")  # fmt: skip
    if bot == "juriste":
        _ecrire(
            dossier / "scripts" / "cerveau-determinisme.sh",
            "#!/bin/sh\necho x\n",
            0o755,
        )
        _ecrire(
            dossier / "scripts" / "cerveau-determinisme.conf",
            "CERVEAU_PYTHON=factice\n",
        )
        _ecrire(dossier / "plugins" / "cerveau" / "plugin.yaml", "name: cerveau\n")
        _ecrire(dossier / "plugins" / "cerveau" / "__init__.py", "# factice\n")
        os.symlink("../../../plugins/deep-research-engine",
                   dossier / "plugins" / "deep-research-engine")  # fmt: skip
    if bot == "poste":
        _ecrire(dossier / "mail_watch_state.json", "{}\n")
        _ecrire(dossier / "mail_digest_state.json", "{}\n")
        _illisible(dossier / ".env.bak-20261016T170203Z", f"JETON_FACTICE={secret}\n")
        _illisible(dossier / "auth.json", json.dumps({"jeton": secret}) + "\n")


def poser_doublure(racine: Path) -> str:
    """Les trois bots sous `<racine>/profiles/`, aux formes du 16/11 ; la copie de `freelance` de
    la racine, désactivée ([source privée]). Rend le faux secret, construit à l'exécution."""
    secret = "fx" + "Jeton" + secrets.token_hex(16)
    _ecrire(racine / "plugins" / "freelance" / "plugin.yaml",
            "name: freelance\nversion: copie-de-la-racine-factice\n")  # fmt: skip
    _ecrire(racine / "plugins" / "deep-research-engine" / "plugin.yaml",
            "name: deep-research-engine\n")  # fmt: skip
    for bot in BOTS:
        _bot(racine / "profiles" / bot, bot, secret)
        # Le clone sans jeton de B3 ([source privée]) : sa config et son SOUL, aucune
        # routine (profiles.md:102 de la doc installée), aucun .env.
        essai = racine / "profiles" / f"{bot}-essai"
        if essai.exists():
            shutil.rmtree(essai)
        _ecrire(essai / "config.yaml",
                yaml.safe_dump(_configs()[bot], sort_keys=False, allow_unicode=True))  # fmt: skip
        _ecrire(essai / "SOUL.md", f"# Ancien SOUL de {bot}\n")
        (essai / "cron").mkdir()
    return secret


def remettre_droits(racine: Path) -> None:
    """Rend lisibles les magasins factices, pour que tmp_path se nettoie."""
    for chemin in racine.rglob("*"):
        if chemin.is_file() and not chemin.is_symlink():
            os.chmod(chemin, 0o600)


def lanceur_j2(racine: Path) -> Path:
    """Le binaire `hermes` de la relève de J2 (donnees_j2/doublure_j2.py : en plus, `cron list`,
    `curator` et `--version`), qui note ses appels là où lire_journal_doublure les lit."""
    lanceur = racine.parent / "bin-c1" / "hermes"
    lanceur.parent.mkdir(exist_ok=True)
    journal = racine.parent / "doublure.jsonl"
    doublure = ICI.parent / "donnees_j2" / "doublure_j2.py"
    lanceur.write_text(
        f'#!/bin/sh\nDOUBLURE_JOURNAL="{journal}" exec "{sys.executable}" "{doublure}" "$@"\n'
    )
    lanceur.chmod(0o755)
    return lanceur


def reglages(ecrire_config, racine: Path, modeles: dict | None = None,
             pousser: bool = False) -> dict:  # fmt: skip
    """L'empire.yaml d'essai, chargé par le vrai chargeur. `modeles` : la section modeles ;
    `pousser` : les sections de hermes.* de l'empire.yaml d'exemple que la relève pousse, et la
    doublure de J2, que demande un manifeste tiré d'un relevé (releve_sha256)."""
    sections: dict[str, Any] = {"chemins": {"hermes": str(racine)}}
    if modeles is not None:
        sections["modeles"] = dict(modeles)
    if pousser:
        exemple = yaml.safe_load((HARNAIS / "empire.yaml").read_text(encoding="utf-8"))
        sections["hermes"] = {k: exemple["hermes"][k] for k in SECTIONS_POUSSEES}
        sections["commandes"] = {"hermes": [str(lanceur_j2(racine))]}
    return ecrire_config(**sections)


# ------------------------------------------------------------------ la copie de la source


def manifeste_reel(bot: str) -> dict[str, Any]:
    chemin = HARNAIS / "profils" / bot / "releve.yaml"
    if not chemin.is_file():
        pytest.fail(f"C1-1 : {chemin} absent")
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        pytest.fail(f"C1-1 : {chemin} n'est pas une table YAML")
    return brut


def reglages_reels(bot: str) -> dict[str, Any]:
    r = manifeste_reel(bot).get("reglages") or {}
    return r if isinstance(r, dict) else {}


def _sure(rel: str) -> bool:
    """Un chemin que la copie peut garnir ; un autre est laissé au refus de lire_manifeste."""
    parties = Path(rel.rstrip("/")).parts
    return bool(rel.strip()) and not rel.startswith(("/", "~")) and ".." not in parties


def _garnir(cible: Path, rel: str) -> None:
    if not _sure(rel):
        return
    chemin = cible / rel.rstrip("/")
    if chemin.exists() or chemin.is_symlink():
        return
    if rel.rstrip("/") == "skills/patron":
        shutil.copytree(HARNAIS / "skills" / "patron", chemin)
    elif rel.endswith("/"):
        _ecrire(chemin / "LISEZMOI.md", "Pièce factice posée par le test.\n")
    else:
        _ecrire(chemin, "Pièce factice posée par le test.\n")


def copie_source(bot: str, dest: Path) -> Path:
    """La copie de `profils/<bot>/` du harnais (spec, « Les mots »)."""
    brut = manifeste_reel(bot)
    cible = dest / "profils" / bot
    shutil.copytree(HARNAIS / "profils" / bot, cible, symlinks=True)
    fichiers = [str(x) for x in (brut.get("fichiers") or [])]
    for rel in fichiers:
        _garnir(cible, rel)
    conditions = (
        brut.get("conditions") if isinstance(brut.get("conditions"), dict) else {}
    )
    for rel in conditions.values():
        _garnir(cible, str(rel))
    if brut.get("description_fichier"):
        _garnir(cible, str(brut["description_fichier"]))
    for rel in brut.get("routines_dossiers") or []:
        if _sure(str(rel)):
            (cible / str(rel)).mkdir(parents=True, exist_ok=True)
    if "SOUL.md" in fichiers:
        (cible / "SOUL.md").write_text(SOUL_FACTICE, encoding="utf-8")
    return cible


def releve_du_jour(
    source: Path, racine: Path, bot: str, reglages_: dict
) -> Path | None:
    """Si le manifeste porte `releve_sha256` : le relevé de la doublure, écrit à côté de la
    source, et son empreinte portée par la copie du manifeste. Sinon None."""
    import hashlib

    from empire_harnais.releve.reglages import construire
    from empire_harnais.releve.releve_neuf import relever

    chemin = source / "releve.yaml"
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if brut.get("releve_sha256") is None:
        return None
    neuf = relever(racine / "profiles" / bot, bot, construire(reglages_).regles_secrets)
    sortie = source.parent / f"releve-{bot}.json"
    sortie.write_text(json.dumps(neuf, ensure_ascii=False, indent=2, sort_keys=True),
                      encoding="utf-8")  # fmt: skip
    brut["releve_sha256"] = hashlib.sha256(sortie.read_bytes()).hexdigest()
    chemin.write_text(yaml.safe_dump(brut, allow_unicode=True, sort_keys=False),
                      encoding="utf-8")  # fmt: skip
    return sortie


# ------------------------------------------------------------------ les sources factices


ROUTINES_FACTICES = {
    "poste": [],
    "chasseur": [{"id": "a5ef62c00e23", "decision": "garder"},
                 {"id": "5585eb74d3fa", "decision": "garder"}],
    "juriste": [{"id": "199b0e83a208", "decision": "modifier",
                 "changements": {"deliver": "local"}}],
}  # fmt: skip


def source_factice(dest: Path, bot: str, reglages_: dict | None = None,
                   routines: list | None = None) -> Path:  # fmt: skip
    """Une mise à jour factice sous `<dest>/profils/<bot>/` : SOUL, preuves, manifeste court."""
    d = dest / "profils" / bot
    _ecrire(d / "preuves" / "examen.md", "examen factice\n")
    _ecrire(d / "preuves" / "demo.md", "démonstration factice\n")
    _ecrire(d / "SOUL.md", f"# {bot}\nNouveau SOUL de {bot}.\n")
    manifeste = {
        "profil": bot,
        "conditions": {"examen_entree": "preuves/examen.md", "demonstration": "preuves/demo.md"},
        "fichiers": ["SOUL.md"],
        "reglages": dict(reglages_ if reglages_ is not None else {"agent.max_turns": 60}),
        "description": f"Le {bot}, relevé (factice).",
        "routines": list(ROUTINES_FACTICES[bot] if routines is None else routines),
        "memoire": {"retraits": []},
        "rebranchements": [],
    }  # fmt: skip
    _ecrire(
        d / "releve.yaml",
        yaml.safe_dump(manifeste, allow_unicode=True, sort_keys=False),
    )
    return d


# ------------------------------------------------------------------ les lectures


def famille(modele: Any) -> str | None:
    if not isinstance(modele, str) or "/" not in modele:
        return None
    return modele.split("/", 1)[0] or None


def reglages_du_plan(lignes: list[str]) -> dict[str, str]:
    """{clé : valeur écrite} des lignes `hermes -p <p> config set <clé> <valeur>` du plan."""
    sortie: dict[str, str] = {}
    for ligne in lignes:
        if " config set " not in ligne or "hermes " not in ligne:
            continue
        try:
            argv = shlex.split(ligne.split("hermes ", 1)[1])
        except ValueError:
            continue
        if len(argv) >= 6 and argv[2:4] == ["config", "set"]:
            sortie[argv[4]] = argv[5]
    return sortie


def profil_de(argv: list[str]) -> str | None:
    """Le profil qu'un appel de la doublure vise, ou None."""
    if argv[:1] == ["-p"] and len(argv) > 1:
        return argv[1]
    if argv[:1] == ["profile"] and len(argv) > 2:
        return argv[2]
    if argv[:1] == ["backup"]:
        for i, a in enumerate(argv[:-1]):
            if a in ("-o", "--output"):
                return Path(argv[i + 1]).parent.name
    return None


def ordre_du_journal(tmp_path: Path, depuis: int = 0) -> list[str]:
    """Les profils des appels à la doublure, dans l'ordre, sans répétition consécutive."""
    ordre: list[str] = []
    for argv in lire_journal_doublure(tmp_path)[depuis:]:
        p = profil_de(argv)
        if p and (not ordre or ordre[-1] != p):
            ordre.append(p)
    return ordre


def phase(tmp_path: Path, bot: str) -> str | None:
    chemin = tmp_path / "releves" / bot / "etat.json"
    if not chemin.is_file():
        return None
    return json.loads(chemin.read_text(encoding="utf-8")).get("phase")


def actif(j: dict) -> bool:
    return bool(j.get("enabled")) and j.get("state") not in ("paused", "completed")


def livre_sur(j: dict, plateforme: str) -> bool:
    return any(
        str(j.get(cle) or "").split(":", 1)[0] == plateforme
        for cle in ("deliver", "failure_deliver")
    )


def manques_finales(bot: str, racine: Path, source: Path) -> list[str]:
    """Ce qui manque à l'état d'après la relève d'un bot, un motif par critère (C1-2 à C1-5)."""
    dossier = racine / "profiles" / bot
    cfg = yaml.safe_load((dossier / "config.yaml").read_text(encoding="utf-8")) or {}
    manques: list[str] = []
    juge = ((cfg.get("auxiliary") or {}).get("goal_judge")) or {}
    modele = juge.get("model")
    interdites = {famille(EXECUTANTS), famille(MODELE_DU_PROFIL[bot])}
    if famille(modele) != famille(CONTROLEUR) or famille(modele) in interdites:
        manques.append(
            f"C1-2 : auxiliary.goal_judge.model vaut {modele!r} ; la famille "
            f"{famille(CONTROLEUR)} du Contrôleur est attendue"
        )
    fournisseur = juge.get("provider")
    if not isinstance(fournisseur, str) or not fournisseur or fournisseur == "auto":
        manques.append(f"C1-2 : auxiliary.goal_judge.provider vaut {fournisseur!r}")
    telegram = ((cfg.get("platforms") or {}).get("telegram") or {}).get("enabled")
    if telegram is not False:
        manques.append(
            f"C1-3 : platforms.telegram.enabled vaut {telegram!r}, false attendu"
        )
    jobs = json.loads((dossier / "cron" / "jobs.json").read_text(encoding="utf-8"))[
        "jobs"
    ]
    manques += [
        f"C1-3 : la routine active {j.get('id')} livre encore sur Telegram"
        for j in jobs
        if actif(j) and livre_sur(j, "telegram")
    ]
    approbations = cfg.get("approvals") or {}
    for cle in ("cron_mode", "single_query_mode"):
        if approbations.get(cle) != "deny":
            manques.append(
                f"C1-4 : approvals.{cle} vaut {approbations.get(cle)!r}, deny attendu"
            )
    reel = (cfg.get("browser") or {}).get("use_real_profile")
    if reel is not False:
        manques.append(f"C1-4 : browser.use_real_profile vaut {reel!r}, false attendu")
    liste = cfg.get("command_allowlist")
    if not isinstance(liste, list) or "recursive delete" in liste:
        manques.append(
            f"C1-4 : command_allowlist vaut {liste!r}, sans recursive delete"
        )
    if bot == "chasseur":
        manques += _manques_freelance(cfg, dossier, source)
    return manques


def _manques_freelance(cfg: dict, dossier: Path, source: Path) -> list[str]:
    manques = []
    if "freelance" not in ((cfg.get("plugins") or {}).get("enabled") or []):
        manques.append("C1-5 : plugins.enabled du Chasseur ne nomme pas freelance")
    cron = (cfg.get("platform_toolsets") or {}).get("cron")
    if not isinstance(cron, list) or "freelance" not in cron:
        manques.append(
            f"C1-5 : platform_toolsets.cron vaut {cron!r}, freelance attendu"
        )
    posee = dossier / "plugins" / "freelance" / "plugin.yaml"
    origine = source / "plugins" / "freelance" / "plugin.yaml"
    if not (
        posee.is_file()
        and origine.is_file()
        and posee.read_bytes() == origine.read_bytes()
    ):
        manques.append(
            "C1-5 : plugins/freelance/plugin.yaml du profil n'égale pas celui de la source"
        )
    return manques
