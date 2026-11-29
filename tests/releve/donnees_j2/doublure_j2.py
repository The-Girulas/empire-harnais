"""Doublure de `hermes` pour les tests de A7 (J2) : celle de `doublure_hermes.py`, plus ce que la
relève de default appelle en J2. Elle tient la place de Hermes v0.22.5, jamais de notre code.

Ajouts, d'après le code installé de Hermes v0.22.5 :
- `--version` (ou `-V`, `version`) : « Hermes Agent v0.22.5 (...) »
  (hermes_cli/_startup_fast.py:203) ;
- `-p P curator restore <skill>` : remet `skills/.archive/<skill>` à plat sous `skills/<skill>`,
  refuse un nom absent de l'archive ou une destination qui existe (tools/skill_usage.py:647-671) ;
- `-p P curator archive <skill>` : range le dossier du skill à plat sous `skills/.archive/<skill>`
  (tools/skill_usage.py:617-644) ;
- `-p P curator pin|unpin <skill>` : écrit `"pinned"` dans l'entrée du skill de
  `skills/.usage.json` (F-B1 ; hermes_cli/curator.py:200-237) ;
- `-p P cron list` : une ligne par routine, sans rien écrire ;
- `-p P config set <clé> <valeur>` : celui de doublure_hermes.py, avec en plus un indice de liste
  dans la clé (`custom_providers.0.api_key`). L'effet réel sur Hermes se prouve dans B1
  (hermes_cli/config.py:701-726, lu par le rédacteur d'A7).
Le reste (backup, profile describe et delete, cron create, edit, pause, resume, remove, gateway)
passe à doublure_hermes.py. Chaque appel est noté (argv) dans DOUBLURE_JOURNAL.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import doublure_hermes as base  # noqa: E402

VERSION = "Hermes Agent v0.22.5 (2026.10.24)"


def _journaliser(argv: list[str]) -> None:
    with open(os.environ["DOUBLURE_JOURNAL"], "a", encoding="utf-8") as f:
        f.write(
            json.dumps({"argv": argv, "home": os.environ.get("HERMES_HOME")}) + "\n"
        )


def _poser(noeud, partie: str, valeur) -> None:
    if isinstance(noeud, list):
        noeud[int(partie)] = valeur
    else:
        noeud[partie] = valeur


def config_set(profil: Path, cle: str, texte: str) -> None:
    chemin = profil / "config.yaml"
    sauvegardes = profil / "backups" / "config"
    sauvegardes.mkdir(parents=True, exist_ok=True)
    if chemin.exists():
        nom = f"config.yaml.good.{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(chemin, sauvegardes / nom)
    donnees = (yaml.safe_load(chemin.read_text()) if chemin.exists() else {}) or {}
    noeud = donnees
    parties = cle.split(".")
    for p in parties[:-1]:
        noeud = noeud[int(p)] if isinstance(noeud, list) else noeud.setdefault(p, {})
    valeur = base._valeur(texte)
    _poser(noeud, parties[-1], valeur)
    chemin.write_text(yaml.safe_dump(donnees, sort_keys=False, allow_unicode=True))
    print(f"✓ Set {cle} = {base._affichage(cle, valeur)} in {chemin}")


def _usage(profil: Path) -> tuple[Path, dict]:
    chemin = profil / "skills" / ".usage.json"
    try:
        return chemin, json.loads(chemin.read_text())
    except (FileNotFoundError, ValueError):
        return chemin, {}


def curator(profil: Path, action: str, nom: str) -> int:
    skills = profil / "skills"
    archive = skills / ".archive"
    if action == "restore":
        source, dest = archive / nom, skills / nom
        if not source.is_dir():
            print(f"skill '{nom}' not found in archive", file=sys.stderr)
            return 1
        if dest.exists():
            print(f"destination already exists: {dest}", file=sys.stderr)
            return 1
        shutil.move(str(source), str(dest))
        print(f"restored to {dest}")
        return 0
    if action == "archive":
        trouves = [
            p.parent
            for p in skills.rglob("SKILL.md")
            if ".archive" not in p.relative_to(skills).parts and p.parent.name == nom
        ]
        if not trouves:
            print(f"skill '{nom}' not found", file=sys.stderr)
            return 1
        dest = archive / nom
        if dest.exists():
            dest = dest.with_name(f"{nom}-{time.strftime('%Y%m%d%H%M%S')}")
        archive.mkdir(parents=True, exist_ok=True)
        shutil.move(str(trouves[0]), str(dest))
        print(f"archived to {dest}")
        return 0
    if action in ("pin", "unpin"):
        chemin, usage = _usage(profil)
        usage.setdefault(nom, {})["pinned"] = action == "pin"
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(usage, indent=2) + "\n")
        print(f"{action}ned {nom}")
        return 0
    print(f"doublure : curator {action} inconnu", file=sys.stderr)
    return 2


def cron_list(profil: Path) -> int:
    for j in base._jobs(profil):
        print(f"{j.get('id')}  {j.get('name') or ''}  {j.get('state')}")
    return 0


def main(argv: list[str]) -> int:
    _journaliser(argv)
    profil, reste = "default", list(argv)
    if reste[:1] == ["-p"]:
        profil, reste = reste[1], reste[2:]
    if reste[:1] in (["--version"], ["-V"], ["version"]):
        print(VERSION)
        return 0
    dossier = base._profil(profil)
    if reste[:1] == ["curator"] and len(reste) >= 3:
        return curator(dossier, reste[1], reste[2])
    if reste[:2] in (["cron", "list"], ["cron", "ls"]):
        return cron_list(dossier)
    if reste[:2] == ["config", "set"] and len(reste) >= 4:
        config_set(dossier, reste[2], reste[3])
        return 0
    os.environ["DOUBLURE_JOURNAL"] = os.devnull  # déjà noté ci-dessus
    return base.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
