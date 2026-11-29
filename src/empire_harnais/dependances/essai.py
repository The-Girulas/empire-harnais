"""Essai à blanc de la résolution des dépendances de plugins, comme le fait PM de Hermes v0.22.5.

Porté de [source privée]. Script autonome (bibliothèque standard
seulement) : `empire dependances essayer` le lance avec l'interpréteur de la passerelle, qui
seul peut importer le code de PM :

    <python de la passerelle> -I -B essai.py --candidat <identité>=<dossier proposé> --sortie <dossier neuf>

Ce que fait l'essai, dans un dossier jetable seulement :
1. lit la sélection courante avec le code de Hermes (pm.workspace.enabled_member_dirs) ;
2. remplace ou ajoute les candidats (identité installée = dossier proposé) ;
3. génère l'espace de travail exactement comme PM (pm.workspace._generate_pyproject) ;
4. l'amorce avec le uv.lock de la génération sélectionnée, puis lance `uv lock` avec le uv et le
   Python épinglés par pm/lock.json, cache uv dans le dossier de sortie.

Rien n'est écrit sous la racine de Hermes : ni environnement, ni configuration, ni cache uv ;
-B empêche Python d'y poser des fichiers .pyc en important le code de PM.
Sortie : un résumé JSON sur stdout ; code 0 si la résolution passe, 1 sinon, 2 si l'usage est faux.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

DELAI_UV = 1800  # secondes, comme PM (pm/environment.py, lock)


def _arreter(message: str) -> None:
    """Erreur d'usage ou installation illisible : message sur stderr, code 2."""
    print(message, file=sys.stderr)
    raise SystemExit(2)


def _normaliser(nom: str) -> str:
    """Nom de distribution normalisé (PEP 503)."""
    return re.sub(r"[-_.]+", "-", nom).lower()


def racine_hermes(hermes: Path) -> Path:
    """Le dépôt de Hermes installé, dont le code PM est lu."""
    racine = hermes / "hermes-agent"
    if not (racine / "pm" / "workspace.py").is_file():
        _arreter(f"code de Hermes introuvable : {racine}")
    return racine


def generation_selectionnee(hermes: Path) -> dict:
    """Environnement et verrou de la génération sélectionnée (facts.json de l'installation)."""
    trouves = []
    for facts in sorted((hermes / "installs").glob("*/facts.json")):
        venv = (
            json.loads(facts.read_text(encoding="utf-8"))
            .get("packages", {})
            .get("venv", {})
        )
        if venv.get("environment") and venv.get("resolved_lock"):
            trouves.append(venv)
    if len(trouves) != 1:
        _arreter(
            f"une seule installation attendue sous {hermes / 'installs'}, trouvé {len(trouves)}"
        )
    return trouves[0]


def outils_epingles(hermes: Path, racine: Path) -> tuple[Path, Path]:
    """Le uv et le Python que PM épingle (pm/lock.json), pris dans le magasin d'outils."""
    verrou = json.loads((racine / "pm" / "lock.json").read_text(encoding="utf-8"))[
        "packages"
    ]
    uv = sorted((hermes / "tools").glob(f"uv-{verrou['uv']['version']}-*/uv"))
    python = sorted(
        (hermes / "tools").glob(f"python-{verrou['python']['version']}-*/bin/python3")
    )
    if not uv or not python:
        _arreter("uv ou Python épinglé absent du magasin d'outils")
    return uv[0], python[0]


def lire_candidats(valeurs: list[str]) -> dict[Path, Path]:
    """`identité=dossier` : identité = chemin installé, dossier = version proposée."""
    candidats = {}
    for valeur in valeurs:
        identite, _, dossier = valeur.partition("=")
        if not identite or not dossier:
            _arreter(f"candidat mal formé : {valeur!r} (attendu identité=dossier)")
        source = Path(dossier).expanduser().resolve()
        if not source.is_dir():
            _arreter(f"dossier candidat introuvable : {source}")
        candidats[Path(identite).expanduser().absolute()] = source
    return candidats


def membres(candidats: dict[Path, Path]) -> dict[Path, Path]:
    """La sélection courante de PM, avec les candidats à la place de leur identité."""
    from pm.workspace import enabled_member_dirs

    courant = {Path(d).absolute(): Path(d) for d in enabled_member_dirs()}
    return {**courant, **candidats}


def preparer_espace(
    sortie: Path, racine: Path, plan: dict[Path, Path], verrou: Path
) -> Path:
    """L'espace de travail que PM générerait, amorcé par le verrou sélectionné."""
    from pm.workspace import _generate_pyproject

    espace = sortie / "espace"
    _generate_pyproject(plan, espace, source=racine)
    shutil.copyfile(verrou, espace / "uv.lock")
    return espace


def lancer_uv(
    uv: Path, python: Path, espace: Path, cache: Path, delai: int = DELAI_UV
) -> subprocess.CompletedProcess:
    """`uv lock` comme PM : Python épinglé, pas de téléchargement d'interpréteur, config isolée."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("UV_", "PYTHON")) and k != "VIRTUAL_ENV"
    }
    with tempfile.TemporaryDirectory(prefix="empire-uv-config-") as config:
        env.update(
            UV_CACHE_DIR=str(cache),
            UV_PYTHON_DOWNLOADS="never",
            XDG_CONFIG_HOME=config,
            XDG_CONFIG_DIRS=config,
        )
        return subprocess.run(
            [str(uv), "lock", "--python", str(python)],
            cwd=espace,
            env=env,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
        )


def versions(verrou: Path) -> dict[str, str]:
    """Nom normalisé -> version, pour chaque paquet d'un uv.lock."""
    donnees = tomllib.loads(verrou.read_text(encoding="utf-8"))
    return {
        _normaliser(p["name"]): str(p.get("version", ""))
        for p in donnees.get("package", [])
    }


def comparer(avant: dict[str, str], apres: dict[str, str]) -> dict:
    """Ce que la résolution ajoute, retire ou change par rapport au verrou sélectionné."""
    return {
        "ajoutes": {n: v for n, v in sorted(apres.items()) if n not in avant},
        "retires": sorted(n for n in avant if n not in apres),
        "changes": {
            n: [avant[n], apres[n]]
            for n in sorted(avant)
            if n in apres and avant[n] != apres[n]
        },
    }


def essayer(
    hermes: Path,
    candidats: dict[Path, Path],
    sortie: Path,
    cache: Path | None,
    delai: int = DELAI_UV,
) -> dict:
    """Prépare, résout, compare. Rend le résumé (la clé `ok` dit si la résolution passe)."""
    racine = racine_hermes(hermes)
    sys.path.insert(0, str(racine))
    generation = generation_selectionnee(hermes)
    uv, python = outils_epingles(hermes, racine)
    verrou = Path(generation["resolved_lock"])
    plan = membres(candidats)
    espace = preparer_espace(sortie, racine, plan, verrou)
    resultat = lancer_uv(uv, python, espace, cache or sortie / "cache-uv", delai)
    resume = {
        "ok": resultat.returncode == 0,
        "uv": str(uv),
        "python": str(python),
        "verrou_amorce": str(verrou),
        "membres": sorted(str(p) for p in plan),
        "candidats": {str(k): str(v) for k, v in candidats.items()},
    }
    if resume["ok"]:
        resume["ecarts"] = comparer(versions(verrou), versions(espace / "uv.lock"))
    else:
        resume["erreur"] = (resultat.stderr or resultat.stdout)[-3000:]
    return resume


def analyser(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Essai à blanc de la résolution PM avec des manifestes candidats."
    )
    parser.add_argument("--hermes", type=Path, default=Path.home() / ".hermes")
    parser.add_argument(
        "--candidat", action="append", default=[], metavar="IDENTITE=DOSSIER"
    )
    parser.add_argument(
        "--sortie",
        type=Path,
        required=True,
        help="dossier neuf, hors de la racine de Hermes",
    )
    parser.add_argument(
        "--cache", type=Path, default=None, help="cache uv réutilisable, hors de Hermes"
    )
    parser.add_argument(
        "--delai", type=int, default=DELAI_UV, help="délai de uv lock (s)"
    )
    return parser.parse_args(argv)


def verifier_sortie(sortie: Path, hermes: Path, cache: Path | None) -> None:
    """Refuse toute écriture sous la racine de Hermes et tout dossier de sortie déjà rempli."""
    for chemin in (sortie, cache):
        if chemin is not None and chemin.resolve().is_relative_to(hermes.resolve()):
            _arreter(f"refusé : {chemin} est sous {hermes}")
    if sortie.exists() and any(sortie.iterdir()):
        _arreter(f"le dossier de sortie doit être neuf : {sortie}")


def main(argv: list[str] | None = None) -> int:
    args = analyser(sys.argv[1:] if argv is None else argv)
    hermes = args.hermes.expanduser()
    verifier_sortie(args.sortie, hermes, args.cache)
    args.sortie.mkdir(parents=True, exist_ok=True)
    candidats = lire_candidats(args.candidat)
    resume = essayer(hermes, candidats, args.sortie, args.cache, args.delai)
    print(json.dumps(resume, ensure_ascii=False, indent=2))
    return 0 if resume["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
