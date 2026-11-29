"""La fabrique des tests du paquet H1, les généraux de domaine : aucun test ici.

Spécification : [source privée] (« Les mots »).

Elle pose l'instance d'essai (l'empire.yaml du harnais, ses chemins sous un dossier temporaire,
des valeurs factices pour le principal), une racine de Hermes vide, les faux programmes
(`hermes`, `hledger`) qui notent leurs appels, et lit les manifestes et les fiches du harnais.
Aucune valeur n'est lue en production. Un faux secret se construit à l'exécution.
"""

from __future__ import annotations

import copy
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ICI = Path(__file__).resolve().parent
HARNAIS = ICI.parents[1]
PROFILS = HARNAIS / "profils"
RECRUES = ("tresorier", "eclaireur")
BOTS = ("chasseur", "juriste")
QUATRE = (*RECRUES, *BOTS)
FICHE = "creation.yaml"
NOM_FACTICE = "Ilse Factice"
TITRE_FACTICE = "la Régente"
ROUTINE_VEILLE = "eclaireur-veille"
ROUTINE_JURISTE = "199b0e83a208"
ROUTINE_CHASSEUR = "5585eb74d3fa"
QUATRE_OUTILS = (
    "resolve_apply_channel",
    "send_application_email",
    "submit_external",
    "prepare_relance",
)
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


# ------------------------------------------------------------------ le harnais


def exemple() -> dict[str, Any]:
    """L'empire.yaml du harnais, tel quel."""
    return yaml.safe_load((HARNAIS / "empire.yaml").read_text(encoding="utf-8"))


def manifeste(g: str) -> dict[str, Any]:
    chemin = PROFILS / g / "releve.yaml"
    if not chemin.is_file():
        pytest.fail(f"{chemin} absent")
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        pytest.fail(f"{chemin} n'est pas une table YAML")
    return brut


def texte_manifeste(g: str) -> str:
    return (PROFILS / g / "releve.yaml").read_text(encoding="utf-8")


def nette(rel: str) -> str:
    return "/".join(Path(str(rel).rstrip("/")).parts)


def fichiers(g: str) -> list[str]:
    return [nette(x) for x in (manifeste(g).get("fichiers") or [])]


def reglages_manifeste(g: str) -> dict[str, Any]:
    r = manifeste(g).get("reglages") or {}
    return r if isinstance(r, dict) else {}


def lignes_texte(g: str) -> list[str]:
    """Les gestes et les rebranchements du manifeste, en texte."""
    brut = manifeste(g)
    return [
        str(x) for cle in ("gestes", "rebranchements") for x in (brut.get(cle) or [])
    ]


def routines(g: str) -> list[dict[str, Any]]:
    return [r for r in (manifeste(g).get("routines") or []) if isinstance(r, dict)]


def routine_par_id(g: str, ident: str) -> dict[str, Any]:
    trouvees = [r for r in routines(g) if r.get("id") == ident]
    assert len(trouvees) == 1, (
        f"la routine {ident} n'est décidée qu'une fois : {trouvees}"
    )
    return trouvees[0]


def ajout(g: str, nom: str) -> dict[str, Any]:
    trouvees = [
        r for r in routines(g) if r.get("decision") == "ajouter" and r.get("nom") == nom
    ]
    assert len(trouvees) == 1, f"un seul ajout {nom} au manifeste de {g} : {trouvees}"
    return trouvees[0]


def script_du_profil(g: str, script: str) -> Path:
    """Le fichier du harnais que nomme le `script` d'une routine, relatif à scripts/."""
    return PROFILS / g / "scripts" / script


def pose_par_fichiers(g: str, script: str) -> bool:
    chemin = nette(f"scripts/{script}")
    return any(chemin == e or chemin.startswith(e + "/") for e in fichiers(g))


def fiche_brute(g: str) -> dict[str, Any]:
    chemin = PROFILS / g / FICHE
    if not chemin.is_file():
        pytest.fail(f"AP32 : {chemin} absent (la fiche de création de la recrue)")
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        pytest.fail(f"AP32 : {chemin} n'est pas une table YAML")
    return brut


# ------------------------------------------------------------------ l'instance d'essai


def ecrire(chemin: Path, texte: str, mode: int | None = None) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if mode is not None:
        os.chmod(chemin, mode)
    return chemin


def faux_hermes(tmp: Path) -> tuple[Path, Path]:
    """Un `hermes` factice qui note chaque argv, une ligne JSON par appel, et rend 0."""
    journal = tmp / "appels-hermes.jsonl"
    programme = tmp / "bin" / "hermes"
    ecrire(
        programme,
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"with open({str(journal)!r}, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        "print('carte factice t_000001')\n",
        0o755,
    )
    return programme, journal


def appels(journal: Path) -> list[list[str]]:
    if not journal.exists():
        return []
    return [
        json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines() if x
    ]


def cartes(journal: Path) -> list[list[str]]:
    """Les appels `kanban create`, où qu'ils soient dans l'argv."""
    sortie = []
    for argv in appels(journal):
        for i, a in enumerate(argv[:-1]):
            if a == "kanban" and argv[i + 1] == "create":
                sortie.append(argv)
                break
    return sortie


def valeur_option(argv: list[str], option: str) -> list[str]:
    trouvees = []
    for i, a in enumerate(argv):
        if a == option and i + 1 < len(argv):
            trouvees.append(argv[i + 1])
        elif a.startswith(option + "="):
            trouvees.append(a.split("=", 1)[1])
    return trouvees


def instance(
    tmp: Path, programme_hermes: Path, generaux: dict[str, dict] | None = None
) -> Path:
    """L'empire.yaml d'essai : celui du harnais, la racine de Hermes, le garde et le programme
    `hermes` sous `tmp`, le principal factice ; `generaux` fusionné par général."""
    d = copy.deepcopy(exemple())
    racine = tmp / "hermes"
    (racine / "profiles").mkdir(parents=True, exist_ok=True)
    if not (racine / "config.yaml").exists():
        ecrire(racine / "config.yaml", "model:\n  default: famille-exec/modele-x\n")
    d["principal"] = {"nom": NOM_FACTICE, "titre": TITRE_FACTICE}
    d["chemins"]["hermes"] = str(racine)
    d.setdefault("garde", {})
    d["garde"].update(
        {
            "dossier_autorisations": str(tmp / "autorisations"),
            "journal": str(tmp / "garde" / "journal.jsonl"),
            "dossier_alias": str(tmp / "alias"),
        }
    )
    d["commandes"] = {"hermes": [str(programme_hermes)]}
    for g, table in (generaux or {}).items():
        d["generaux"][g] = {**(d["generaux"].get(g) or {}), **table}
    chemin = tmp / "empire.yaml"
    chemin.write_text(yaml.safe_dump(d, allow_unicode=True), encoding="utf-8")
    return chemin


def environnement(tmp: Path, cfg: Path, bin_: Path) -> dict[str, str]:
    """L'environnement d'un script lancé comme par Hermes : rien d'hérité de la machine."""
    maison = tmp / "maison"
    maison.mkdir(exist_ok=True)
    return {
        "HOME": str(maison),
        "PATH": f"{bin_}:/usr/bin:/bin",
        "EMPIRE_CONFIG": str(cfg),
        "EMPIRE_HARNAIS_SRC": str(HARNAIS / "src"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "LANG": "fr_FR.UTF-8",
    }


def lancer_script(
    script: Path, env: dict[str, str], cwd: Path | None = None
) -> subprocess.CompletedProcess:
    """Le script tel que Hermes le lance : son interpréteur, depuis son dossier."""
    if script.suffix == ".py":
        argv = [sys.executable, "-B", str(script)]
    else:
        argv = ["/bin/sh", str(script)]
    return subprocess.run(
        argv,
        cwd=str(cwd or script.parent),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def derniere_ligne(sortie: str) -> str:
    lignes = [x for x in sortie.splitlines() if x.strip()]
    return lignes[-1].strip() if lignes else ""


def faux_secret() -> str:
    """Une valeur à forme de clé, construite à l'exécution."""
    return "fx" + "CleBanque" + secrets.token_hex(16)


# ------------------------------------------------------------------ l'arbre rendu


def arbre_rendu(g: str, tmp: Path, reglages: dict[str, Any]) -> Path:
    """L'arbre d'une recrue tel que le bloc le rend : profils/<g>/ du harnais, skills/patron/
    et skills/crise/ du harnais posés en skills/patron/ et skills/empire/crise/, rendus par
    marechale.instance.rendre_profil avec le principal factice."""
    from empire_harnais.marechale.instance import rendre_profil

    source = tmp / "source" / g
    shutil.copytree(
        PROFILS / g, source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    if not (source / "skills" / "patron").exists():
        shutil.copytree(HARNAIS / "skills" / "patron", source / "skills" / "patron")
    if not (source / "skills" / "empire" / "crise").exists():
        shutil.copytree(
            HARNAIS / "skills" / "crise", source / "skills" / "empire" / "crise"
        )
    sortie = tmp / "rendu" / g
    motifs = rendre_profil(source, sortie, reglages, g)
    assert motifs == [], f"le rendu de {g} est refusé : {motifs}"
    return sortie


def fichiers_sous(base: Path, entrees: tuple[str, ...]) -> set[str]:
    """Les fichiers ordinaires sous chaque entrée, sans __pycache__ ni .pyc, relatifs à base."""
    sortie: set[str] = set()
    for e in entrees:
        p = base / e
        if p.is_file():
            sortie.add(e)
            continue
        for f in p.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                sortie.add(f.relative_to(base).as_posix())
    return sortie
