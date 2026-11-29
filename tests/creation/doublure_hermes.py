"""Doublure de `hermes` pour les tests d'acceptation du paquet C8 (la création sans jeton).

Elle tient la place de Hermes, que les tests sous le bac ne lancent pas. Ce n'est pas une
doublure de notre code. Elle écrit comme le code installé (v0.22.5, `~/.hermes/hermes-agent`) :
- `-p <nom>` sur un profil absent rend 1 (hermes_cli/main.py:631-648 ; profiles.py:2457) ;
- `profile create <nom>` : les dossiers de `_PROFILE_DIRS`, le bloc `model` de la racine, un
  `.env` vide en 0600 (profiles_initialization.py:21), un alias sans `--no-alias` ; avec un
  clone (`--clone`, `--clone-from`, `--clone-all`), la copie de `config.yaml`, `.env`, `SOUL.md`,
  des skills, de la mémoire et des plugins de la source (profiles.py:38, :1367, :1375) ;
- `config path`, `config set` (valeur convertie, config.py:3207-3241), `memory off`,
  `curator pause`, `cron create` (`--paused` : en pause d'une seule écriture, cron.py:91) ;
- `status` : les lignes `Platforms:` et `Jobs:` (status.py:251-262, :404-405).

Chaque appel est noté dans DOUBLURE_JOURNAL : l'argv entier et les variables HERMES_* reçues.
Les pannes s'ordonnent par variables d'environnement : DOUBLURE_ECHEC (un appel dont l'argv
porte ce texte rend 1), DOUBLURE_REPLI (il écrit la marque du repli de `-p`), DOUBLURE_DERIVE
(`profile create` écrit sous `profiles/chasseur/profiles/`, K28), DOUBLURE_CHEMIN_AUTRE
(`config path` rend celui de la racine), DOUBLURE_PLATEFORME (`status` nomme cette plateforme),
DOUBLURE_JOB_ACTIF (`status` compte une routine active).
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import sys
from pathlib import Path

import yaml

PROFILE_DIRS = ["memories", "sessions", "skills", "skins", "logs", "plans", "workspace", "cron", "home"]  # fmt: skip
ENV_VIDE = (
    "# Per-profile secrets for this Hermes profile.\n"
    "# API keys and tokens set here override the shell environment.\n"
    "# Behavioral settings belong in config.yaml, not here.\n"
)


def _racine() -> Path:
    """La racine que nomme HERMES_HOME (profile_root_for_env_home) ; KeyError sans elle."""
    home = Path(os.environ["HERMES_HOME"])
    return home.parent.parent if home.parent.name == "profiles" else home


def _profil(nom: str) -> Path:
    return _racine() if nom == "default" else _racine() / "profiles" / nom


def _lire_yaml(chemin: Path) -> dict:
    return (yaml.safe_load(chemin.read_text()) or {}) if chemin.exists() else {}


def _ecrire_yaml(chemin: Path, donnees: dict) -> None:
    chemin.write_text(yaml.safe_dump(donnees, sort_keys=False, allow_unicode=True))


def _valeur(texte: str):
    """`_coerce_config_set_value` de Hermes, réduite : booléen, nombre, YAML structuré, texte."""
    bas = texte.strip().lower()
    if bas in ("true", "false", "null"):
        return {"true": True, "false": False, "null": None}[bas]
    for convertir in (int, float):
        try:
            return convertir(texte)
        except ValueError:
            pass
    if texte.lstrip()[:1] in ("[", "{"):
        ouverte = yaml.safe_load(texte)
        if isinstance(ouverte, (list, dict)):
            return ouverte
    return texte


def config_set(profil: Path, cle: str, texte: str) -> None:
    chemin = profil / "config.yaml"
    donnees = _lire_yaml(chemin)
    noeud = donnees
    parties = cle.split(".")
    for p in parties[:-1]:
        noeud = noeud.setdefault(p, {})
    noeud[parties[-1]] = _valeur(texte)
    _ecrire_yaml(chemin, donnees)
    print(f"✓ Set {cle} in {chemin}")


def _options(
    args: list[str], drapeaux: set[str]
) -> tuple[list[str], dict[str, list[str]]]:
    positions: list[str] = []
    options: dict[str, list[str]] = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and "=" in a:
            nom, v = a.split("=", 1)
            options.setdefault(nom, []).append(v)
        elif a in drapeaux:
            options.setdefault(a, []).append("")
        elif a.startswith("-"):
            options.setdefault(a, []).append(args[i + 1])
            i += 1
        else:
            positions.append(a)
        i += 1
    return positions, options


def _copier_clone(source: Path, cible: Path) -> None:
    """Le clone natif (profiles.py:38, :1367-1375) : il copie aussi le `.env`."""
    for nom in ("config.yaml", ".env", "SOUL.md"):
        if (source / nom).exists():
            shutil.copy2(source / nom, cible / nom)
    for nom in ("memories/MEMORY.md", "memories/USER.md"):
        if (source / nom).exists():
            shutil.copy2(source / nom, cible / nom)
    for nom in ("skills", "plugins"):
        if (source / nom).is_dir():
            shutil.copytree(source / nom, cible / nom, dirs_exist_ok=True)


def profile_create(args: list[str]) -> int:
    drapeaux = {"--clone", "--clone-all", "--clone-channels", "--sync-imports", "--no-alias", "--no-skills"}  # fmt: skip
    pos, opt = _options(args, drapeaux)
    nom = pos[0]
    base = _racine() / "profiles"
    if os.environ.get("DOUBLURE_DERIVE"):
        base = (
            _racine() / "profiles" / "chasseur" / "profiles"
        )  # HERMES_HOME tiré vers chasseur
    dossier = base / nom
    if dossier.exists():
        print(f"Error: profile '{nom}' already exists", file=sys.stderr)
        return 1
    dossier.mkdir(parents=True)
    for sous in PROFILE_DIRS:
        (dossier / sous).mkdir(exist_ok=True)
    clone = "--clone" in opt or "--clone-from" in opt or "--clone-all" in opt
    if clone:
        source = _profil((opt.get("--clone-from") or ["default"])[-1])
        _copier_clone(source, dossier)
    else:
        modele = _lire_yaml(_racine() / "config.yaml").get("model", {})
        _ecrire_yaml(dossier / "config.yaml", {"model": modele})
    env = dossier / ".env"
    if not env.exists():
        env.write_text(ENV_VIDE)
    env.chmod(0o600)
    if not (dossier / "SOUL.md").exists():
        (dossier / "SOUL.md").write_text("# Hermes\nSOUL par défaut.\n")
    if "--no-skills" in opt:
        (dossier / ".no-bundled-skills").write_text("")
    else:
        (dossier / "skills" / "fournis" / "lot").mkdir(parents=True, exist_ok=True)
        (dossier / "skills" / "fournis" / "lot" / "SKILL.md").write_text(
            "---\nname: lot\n---\n"
        )
    description = (opt.get("--description") or [None])[-1]
    if description:
        _ecrire_yaml(
            dossier / "profile.yaml",
            {"description": description, "description_auto": False},
        )
    if "--no-alias" not in opt:
        alias = Path(os.environ["DOUBLURE_ALIAS"]) / nom
        alias.parent.mkdir(parents=True, exist_ok=True)
        alias.write_text(f'#!/bin/sh\nexec hermes -p {nom} "$@"\n')
    print(f"Profile '{nom}' created at {dossier}")
    return 0


def cron_create(profil: Path, args: list[str]) -> int:
    pos, opt = _options(args, {"--paused", "--no-agent", "--pin", "--continuity"})
    chemin = profil / "cron" / "jobs.json"
    jobs = json.loads(chemin.read_text())["jobs"] if chemin.exists() else []
    en_pause = "--paused" in opt
    ident = secrets.token_hex(6)
    jobs.append({
        "id": ident, "name": (opt.get("--name") or [None])[-1],
        "prompt": pos[1] if len(pos) > 1 else "",
        "skills": opt.get("--skill", []),
        "schedule": {"kind": "cron", "expr": pos[0], "display": pos[0]},
        "enabled": not en_pause, "state": "paused" if en_pause else "scheduled",
        "deliver": (opt.get("--deliver") or [None])[-1],
    })  # fmt: skip
    chemin.parent.mkdir(exist_ok=True)
    chemin.write_text(json.dumps({"jobs": jobs}, indent=2, ensure_ascii=False))
    print(f"Created job: {ident}")
    return 0


def status(profil: Path) -> int:
    plateformes = []
    if os.environ.get("DOUBLURE_PLATEFORME"):
        plateformes.append(os.environ["DOUBLURE_PLATEFORME"])
    if _lire_yaml(profil / "config.yaml").get("platforms"):
        plateformes.append("Telegram")
    env = profil / ".env"
    if env.exists() and "BOT_TOKEN" in env.read_text():
        plateformes.append("Telegram")
    chemin = profil / "cron" / "jobs.json"
    if chemin.exists():
        jobs = json.loads(chemin.read_text()).get("jobs", [])
        actives = sum(1 for j in jobs if j.get("enabled", True))
        if os.environ.get("DOUBLURE_JOB_ACTIF"):
            actives += 1
        resume = f"{actives} active, {len(jobs)} total"
    else:
        resume = "1 active, 1 total" if os.environ.get("DOUBLURE_JOB_ACTIF") else "0"
    print("◆ Status")
    print(f"  {'Model:':<14}doublure")
    print(
        f"  {'Platforms:':<14}{', '.join(dict.fromkeys(plateformes)) or 'none configured'}"
    )
    print(f"  {'Jobs:':<14}{resume}")
    return 0


def main(argv: list[str]) -> int:
    with open(os.environ["DOUBLURE_JOURNAL"], "a", encoding="utf-8") as f:
        env = {k: v for k, v in os.environ.items() if k.startswith("HERMES_")}
        f.write(json.dumps({"argv": argv, "env": env}, ensure_ascii=False) + "\n")
    echec = os.environ.get("DOUBLURE_ECHEC")
    if echec and any(echec in a for a in argv):
        print("échec simulé de la doublure", file=sys.stderr)
        return 1
    repli = os.environ.get("DOUBLURE_REPLI")
    if repli and any(repli in a for a in argv):
        print(
            "Warning: profile override failed (doublure), using default",
            file=sys.stderr,
        )
        return 0
    if argv[:1] != ["-p"] or len(argv) < 3:
        print("doublure : appel sans -p <profil>", file=sys.stderr)
        return 2
    nom, reste = argv[1], argv[2:]
    profil = _profil(nom)
    if nom != "default" and not profil.is_dir():
        print(f"Error: Profile '{nom}' does not exist.", file=sys.stderr)
        return 1
    commande, args = reste[0], reste[1:]
    action = args[0] if args else None
    if commande == "profile" and action == "create":
        return profile_create(args[1:])
    if commande == "config" and action == "path":
        cible = _racine() if os.environ.get("DOUBLURE_CHEMIN_AUTRE") else profil
        print(cible / "config.yaml")
        return 0
    if commande == "config" and action == "set":
        config_set(profil, args[1], args[2])
        return 0
    if commande == "memory" and action == "off":
        config_set(profil, "memory.provider", "")
        return 0
    if commande == "curator" and action == "pause":
        (profil / "curator_state.json").write_text('{"paused": true}\n')
        print("curator: paused")
        return 0
    if commande == "cron" and action in ("create", "add"):
        return cron_create(profil, args[1:])
    if commande == "status" and not args:
        return status(profil)
    print(f"doublure : commande inconnue {reste[:2]}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
