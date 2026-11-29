"""La fabrique des tests du paquet H2 (Amadeus, la Poste, le Contrôleur, la Forge, les communs) :
aucun test ici.

Spécification : [source privée] de la campagne (« Les mots »). Tests
d'acceptation de l'auteur neuf, écrits avant le code ; le soldat ne les récrit pas.

Elle pose l'instance d'essai (l'empire.yaml du harnais, ses chemins sous un dossier temporaire,
un principal factice), une racine de Hermes vide, un faux `hermes` qui note ses appels, et
l'arbre rendu d'un profil tel que le bloc le bâtit. Aucune valeur n'est lue en production.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ICI = Path(__file__).resolve().parent
HARNAIS = ICI.parents[1]
PROFILS = HARNAIS / "profils"
SKILLS = HARNAIS / "skills"
PLAYBOOKS = HARNAIS / "playbooks"
PLUGINS = HARNAIS / "plugins"
EXEMPLE = HARNAIS / "empire.yaml"
DOCTRINE_PATRON = HARNAIS / "src" / "empire_harnais" / "patron" / "doctrine"
H2 = ("default", "poste", "controleur", "forge")
FICHE = "creation.yaml"
# Le principal factice : deux mots chacun, comme le titre de l'instance (la page de R17 tient).
NOM_FACTICE = "Ada Lovelace"
TITRE_FACTICE = "la Régente"
JETON = r"\{\{[a-z_]+\}\}"


# ------------------------------------------------------------------ les pièces du harnais


def manifeste(p: str) -> dict[str, Any]:
    """`profils/<p>/releve.yaml` du harnais, lu tel quel."""
    brut = yaml.safe_load((PROFILS / p / "releve.yaml").read_text(encoding="utf-8"))
    assert isinstance(brut, dict), f"profils/{p}/releve.yaml n'est pas une table"
    return brut


def nette(rel: str) -> str:
    return str(rel).strip().rstrip("/")


def fichiers(p: str) -> list[str]:
    return [nette(f) for f in (manifeste(p).get("fichiers") or [])]


def gestes(p: str) -> list[str]:
    return [str(g) for g in (manifeste(p).get("gestes") or [])]


def routines_ajoutees(p: str) -> list[tuple[str, dict[str, Any]]]:
    """(dossier, entrée) de chaque fichier *.yaml des `routines_dossiers` du manifeste."""
    sortie = []
    for rel in manifeste(p).get("routines_dossiers") or []:
        dossier = PROFILS / p / nette(rel)
        if not dossier.is_dir():
            continue
        for f in sorted(dossier.glob("*.yaml")):
            entree = yaml.safe_load(f.read_text(encoding="utf-8"))
            if isinstance(entree, dict):
                sortie.append((nette(rel), entree))
    return sortie


def fiche_brute(g: str) -> dict[str, Any]:
    chemin = PROFILS / g / FICHE
    if not chemin.is_file():
        pytest.fail(
            f"AP32 : {chemin.relative_to(HARNAIS)} absent (la fiche de création)"
        )
    brut = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    if not isinstance(brut, dict):
        pytest.fail(f"AP32 : {chemin.relative_to(HARNAIS)} n'est pas une table YAML")
    return brut


def textes(valeur: Any) -> list[str]:
    """Chaque texte d'une valeur, clés comprises, au fond des listes et des tables."""
    if isinstance(valeur, str):
        return [valeur]
    if isinstance(valeur, dict):
        return [t for k, v in valeur.items() for t in (str(k), *textes(v))]
    if isinstance(valeur, list):
        return [t for v in valeur for t in textes(v)]
    return []


# ------------------------------------------------------------------ l'instance d'essai


def ecrire(chemin: Path, texte: str, mode: int | None = None) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    if mode is not None:
        chemin.chmod(mode)
    return chemin


def faux_hermes(tmp: Path) -> tuple[Path, Path]:
    """Un programme `hermes` qui note chaque appel (une ligne JSON par argv) et rend 0."""
    journal = tmp / "faux-hermes.jsonl"
    script = ecrire(
        tmp / "bin" / "faux_hermes.py",
        "import json, sys\n"
        f"with open({str(journal)!r}, 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n",
    )
    lanceur = ecrire(
        tmp / "bin" / "hermes",
        f'#!/bin/sh\nexec "{sys.executable}" -B "{script}" "$@"\n',
        0o755,
    )
    return lanceur, journal


def appels(journal: Path) -> list[list[str]]:
    if not journal.is_file():
        return []
    return [
        json.loads(x) for x in journal.read_text(encoding="utf-8").splitlines() if x
    ]


def _poser(donnees: dict[str, Any], cle: str, valeur: Any) -> None:
    *tete, fin = cle.split(".")
    d = donnees
    for partie in tete:
        if not isinstance(d.get(partie), dict):
            d[partie] = {}
        d = d[partie]
    d[fin] = valeur


def instance(tmp: Path, programme: Path | None = None, **cles: Any) -> Path:
    """L'empire.yaml d'essai : celui du harnais, chaque chemin sous `tmp`, le principal
    factice ; `cles` pose des clés pointées (`orion__catalogues__pulse` pour
    `orion.catalogues.pulse`)."""
    d = copy.deepcopy(yaml.safe_load(EXEMPLE.read_text(encoding="utf-8")))
    racine = tmp / "hermes"
    (racine / "profiles").mkdir(parents=True, exist_ok=True)
    if not (racine / "config.yaml").exists():
        ecrire(racine / "config.yaml", "model:\n  default: famille-exec/modele-x\n")
    base = {
        "principal.nom": NOM_FACTICE,
        "principal.titre": TITRE_FACTICE,
        "chemins.hermes": str(racine),
        "chemins.empire": str(tmp / "vault"),
        "chemins.personnel": str(tmp / "personnel"),
        "chemins.banc_cache": str(tmp / "banc-secret"),
        "garde.dossier_autorisations": str(tmp / "autorisations"),
        "garde.journal": str(tmp / "garde" / "journal.jsonl"),
        "garde.dossier_alias": str(tmp / "alias"),
    }
    if programme is not None:
        base["commandes.hermes"] = [str(programme)]
    base.update({k.replace("__", "."): v for k, v in cles.items()})
    for cle, valeur in base.items():
        _poser(d, cle, valeur)
    chemin = tmp / "empire.yaml"
    chemin.write_text(
        yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


@pytest.fixture
def isole(monkeypatch, tmp_path):
    """Ni empire.yaml réel, ni variable de Hermes héritée, ni dossier personnel réel."""
    for nom in [n for n in os.environ if n.startswith(("HERMES_", "EMPIRE_"))]:
        monkeypatch.delenv(nom)
    (tmp_path / "maison").mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)
    return tmp_path


# ------------------------------------------------------------------ l'arbre rendu


def commune(entree: str) -> Path | None:
    """La pièce commune du harnais que désigne une entrée de `fichiers` absente du profil :
    `skills/patron` vient de `skills/patron/`, `skills/empire/<nom>` de `skills/<nom>/`."""
    e = nette(entree)
    if e == "skills/patron":
        return SKILLS / "patron"
    parties = e.split("/")
    if len(parties) == 3 and parties[:2] == ["skills", "empire"]:
        cible = SKILLS / parties[2]
        return cible if cible.is_dir() else None
    return None


def assembler(p: str, tmp: Path) -> Path:
    """La source d'avant le rendu : `profils/<p>/` du harnais, puis chaque pièce commune que le
    manifeste nomme et que le profil ne porte pas (convention du bloc, spec, « Les mots »)."""
    source = tmp / "source" / p
    shutil.copytree(
        PROFILS / p, source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    for e in fichiers(p):
        cible, origine = source / e, commune(e)
        if not cible.exists() and origine is not None:
            shutil.copytree(
                origine, cible, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
    return source


def arbre_rendu(p: str, tmp: Path, reglages: dict[str, Any]) -> Path:
    """L'arbre que rend `marechale.instance.rendre_profil` sur la source assemblée."""
    from empire_harnais.marechale.instance import rendre_profil

    sortie = tmp / "rendu" / p
    motifs = rendre_profil(assembler(p, tmp), sortie, reglages, p)
    assert motifs == [], f"le rendu de {p} est refusé : {motifs}"
    return sortie


def avec_plugins(rendu: Path, p: str) -> Path:
    """Les plugins que nomme le manifeste, copiés du harnais dans l'arbre rendu, comme le bloc
    le fait (K5 : plugins/empire/ copié de la racine du harnais dans la source)."""
    for e in fichiers(p):
        if e.startswith("plugins/") and not (rendu / e).exists():
            shutil.copytree(
                HARNAIS / e,
                rendu / e,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
    return rendu


def fichiers_sous(base: Path, entrees: tuple[str, ...]) -> set[str]:
    """Les fichiers ordinaires sous chaque entrée, sans __pycache__ ni .pyc, relatifs à base."""
    sortie: set[str] = set()
    for e in entrees:
        chemin = base / e
        if chemin.is_file():
            sortie.add(e)
            continue
        for f in chemin.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                sortie.add(f.relative_to(base).as_posix())
    return sortie


def valeur_option(argv: list[str], option: str) -> list[str]:
    trouvees = []
    for i, a in enumerate(argv):
        if a == option and i + 1 < len(argv):
            trouvees.append(argv[i + 1])
        elif a.startswith(option + "="):
            trouvees.append(a.split("=", 1)[1])
    return trouvees


def ecarts_au_commun(
    rendu: Path, commun: Path, reglages: dict[str, Any], p: str
) -> list[str]:
    """Les écarts entre un dossier de l'arbre rendu et la pièce commune du harnais rendue pour
    `p` : chaque .md rendu, tout autre fichier octet pour octet ; vide s'ils sont égaux."""
    from empire_harnais.marechale.instance import rendre

    def liste(base: Path) -> set[str]:
        if not base.is_dir():
            return set()
        return {
            f.relative_to(base).as_posix()
            for f in base.rglob("*")
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"
        }

    ici, la = liste(rendu), liste(commun)
    ecarts = [f"absent de l'arbre rendu : {r}" for r in sorted(la - ici)]
    ecarts += [f"en trop dans l'arbre rendu : {r}" for r in sorted(ici - la)]
    for rel in sorted(ici & la):
        if rel.endswith(".md"):
            r = rendre((commun / rel).read_text(encoding="utf-8"), reglages, p)
            attendu = r.texte.encode("utf-8") if r.texte is not None else None
        else:
            attendu = (commun / rel).read_bytes()
        if (rendu / rel).read_bytes() != attendu:
            ecarts.append(f"différent : {rel}")
    return ecarts
