"""Relevé des modifications locales des plugins installés depuis un dépôt, sur copie.

Porté de [source privée]. Pourquoi sur copie : même `git status` écrit
dans le dépôt (un .git/index.lock fugace, et l'index rafraîchi). Le relevé copie donc chaque
plugin hors de la racine de Hermes, puis ne lance git que sur la copie.

Le classement suit celui de Hermes v0.22.5 (`_local_changes`,
hermes_cli/plugins_cmd_catalog.py:331-357) :
- fichiers suivis modifiés : une mise à jour du catalogue ne les reporte pas (copie dans
  plugins-backup, « re-apply by hand », plugins_cmd_catalog.py:585-635) ; ce sont eux qu'il faut
  sauver en correctif ;
- fichiers non suivis ou ignorés : la mise à jour les reporte dans la nouvelle révision ;
- __pycache__, *.pyc, .git et .hermes-catalog.json : bruit, écartés comme le fait Hermes
  (plugins_cmd_catalog.py:303, 314-316).

Quels plugins : ceux qu'une fiche d'installation nomme (`<foyer>/plugins/.install-metadata.json`,
hermes_cli/plugins_cmd_git.py:33-34), ceux qui portent un .git, et ceux qui portent le fichier de
provenance du catalogue dans leur arbre (règle d'A8). « catalogue » si la fiche porte le bloc du
catalogue (seule source que Hermes croit, plugins_cmd_catalog.py:157-190), « depot » sinon : un
plugin installé par URL, mis à jour par `git pull` (hermes_cli/plugins_cmd_update.py:91-105).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from empire_harnais.dependances import lecture

BRUIT = ("__pycache__", ".git", ".hermes-catalog.json")  # plugins_cmd_catalog.py:303
DELAI_GIT = 60  # secondes, comme la mise à jour de Hermes


class Refus(ValueError):
    """Un geste refusé : git ou une écriture visée sous la racine de Hermes."""


def _sous(chemin: Path, racine: Path) -> bool:
    return chemin.resolve().is_relative_to(racine.resolve())


def _bruit(relatif: str) -> bool:
    """Le filtre _skip_preserve de Hermes, appliqué à chaque partie du chemin."""
    return any(p in BRUIT or p.endswith(".pyc") for p in Path(relatif).parts)


def git_sur_copie(copie: Path, hermes: Path, *args: str, delai: int = DELAI_GIT) -> str:
    """Lance git sur une copie, jamais sous la racine de Hermes ; configuration écartée."""
    if _sous(copie, hermes):
        raise Refus(f"refusé : git ne tourne pas sous {hermes} ({copie})")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_DIR=str(copie / ".git"),
        GIT_WORK_TREE=str(copie),
    )
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", *args],
        cwd=copie,
        env=env,
        capture_output=True,
        text=True,
        timeout=delai,
        check=True,
    ).stdout


def fiches_d_installation(plugins: Path) -> dict:
    """Le contenu de `<plugins>/.install-metadata.json` (provenance, sans secret), ou {}."""
    meta = plugins / ".install-metadata.json"
    if not meta.is_file():
        return {}
    lu = json.loads(meta.read_text(encoding="utf-8-sig"))
    return lu if isinstance(lu, dict) else {}


def installation(dossier: Path, fiches: dict) -> str | None:
    """« catalogue », « depot », ou None pour un plugin posé à la main (hors relevé)."""
    fiche = fiches.get(dossier.name)
    if isinstance(fiche, dict) and (
        isinstance(fiche.get("catalog"), dict) or fiche.get("catalog_name")
    ):
        return "catalogue"
    if (
        isinstance(fiche, dict)
        or (dossier / ".git").exists()
        or lecture.origine(dossier) == "catalogue"
    ):
        return "depot"
    return None


def plugins_installes(hermes: Path) -> list[tuple[str, Path]]:
    """(foyer, dossier) de chaque plugin installé depuis un dépôt, racine puis profils."""
    trouves = []
    for foyer in lecture.foyers(hermes):
        plugins = foyer / "plugins"
        if not plugins.is_dir():
            continue
        fiches = fiches_d_installation(plugins)
        trouves += [
            (lecture.nom_du_foyer(foyer, hermes), d)
            for d in sorted(plugins.glob("*"))
            if d.is_dir()
            and not d.name.startswith(".")
            and installation(d, fiches) is not None
        ]
    return trouves


def revision_epinglee(dossier: Path) -> str | None:
    """La révision que l'installeur a notée pour ce plugin, ou None."""
    fiche = fiches_d_installation(dossier.parent).get(dossier.name) or {}
    return fiche.get("revision") if isinstance(fiche, dict) else None


def _etat(
    copie: Path, hermes: Path, delai: int
) -> tuple[list[str], list[str], list[str]]:
    """(suivis modifiés, non suivis, ignorés), bruit écarté, comme _local_changes de Hermes."""
    sortie = git_sur_copie(
        copie, hermes, "status", "--porcelain", "-z", "--untracked-files=all",
        "--ignored=matching", delai=delai,
    )  # fmt: skip
    suivis, non_suivis, ignores = [], [], []
    elements = iter(sortie.split("\0"))
    for element in elements:
        if len(element) < 4:
            continue
        code, relatif = element[:2], element[3:]
        if code[0] in "RC":
            next(elements, None)  # l'ancien nom d'un renommage
        if _bruit(relatif):
            continue
        {"??": non_suivis, "!!": ignores}.get(code, suivis).append(relatif)
    return suivis, non_suivis, ignores


def _lignes(copie: Path, hermes: Path, suivis: list[str], delai: int) -> list[dict]:
    """Lignes ajoutées et retirées de chaque fichier suivi modifié (None pour un binaire)."""
    comptes = {}
    numstat = git_sur_copie(copie, hermes, "diff", "--numstat", "HEAD", delai=delai)
    for ligne in numstat.splitlines():
        ajouts, retraits, relatif = ligne.split("\t", 2)
        comptes[relatif] = (
            None if ajouts == "-" else int(ajouts),
            None if retraits == "-" else int(retraits),
        )
    return [
        {
            "chemin": r,
            "ajouts": comptes.get(r, (0, 0))[0],
            "retraits": comptes.get(r, (0, 0))[1],
        }
        for r in suivis
    ]


def _correctif(
    copie: Path, hermes: Path, chemins: list[str], fichier: Path, delai: int
) -> None:
    """Le correctif binaire des suivis modifiés et des non suivis, applicable par `git apply` sur
    la révision épinglée. L'index modifié est celui de la copie."""
    if chemins:
        git_sur_copie(copie, hermes, "add", "--", *chemins, delai=delai)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(
        git_sur_copie(
            copie, hermes, "diff", "--cached", "--binary", "HEAD", delai=delai
        ),
        encoding="utf-8",
    )


def relever_plugin(
    dossier: Path,
    copies: Path,
    hermes: Path,
    correctifs: Path | None = None,
    foyer: str = "racine",
    delai: int = DELAI_GIT,
) -> dict:
    """Copie le plugin hors de la racine de Hermes, puis relève l'état git de la copie."""
    releve = {
        "foyer": foyer,
        "plugin": dossier.name,
        "source": str(dossier),
        "installation": installation(dossier, fiches_d_installation(dossier.parent))
        or "depot",
    }
    if not (dossier / ".git").is_dir() or (dossier / ".git").is_symlink():
        return {**releve, "refus": ".git n'est pas un dossier : git n'est pas lancé"}
    copie = copies / f"{foyer}-{dossier.name}"
    shutil.copytree(dossier, copie, symlinks=True)
    suivis, non_suivis, ignores = _etat(copie, hermes, delai)
    releve.update(
        copie=str(copie),
        revision_installee=git_sur_copie(
            copie, hermes, "rev-parse", "HEAD", delai=delai
        ).strip(),
        revision_epinglee=revision_epinglee(dossier),
        modifies=_lignes(copie, hermes, suivis, delai),
        non_suivis=non_suivis,
        ignores=ignores,
    )
    if correctifs is not None:
        fichier = correctifs / f"{foyer}-{dossier.name}.diff"
        _correctif(copie, hermes, suivis + non_suivis, fichier, delai)
        releve["correctif"] = str(fichier)
    return releve


def a_preserver(releve: dict) -> bool:
    """Vrai s'il y a une modification locale, une révision hors épingle ou un refus."""
    return bool(
        releve.get("refus")
        or releve.get("modifies")
        or releve.get("non_suivis")
        or releve.get("ignores")
        or releve.get("revision_installee") != releve.get("revision_epinglee")
    )


def en_texte(releve: dict) -> str:
    tete = f"{releve['foyer']}:{releve['plugin']} : "
    if releve.get("refus"):
        return tete + "refusé, " + releve["refus"]
    morceaux = [
        f"modifié {m['chemin']} (+{m['ajouts']} -{m['retraits']})"
        for m in releve["modifies"]
    ]
    morceaux += [f"non suivi {c}" for c in releve["non_suivis"]]
    morceaux += [f"ignoré {c}" for c in releve["ignores"]]
    if releve["revision_installee"] != releve["revision_epinglee"]:
        morceaux.append(
            f"révision {releve['revision_installee'][:8]} hors épingle "
            f"{(releve['revision_epinglee'] or 'absente')[:8]}"
        )
    return tete + (" ; ".join(morceaux) or "aucune modification locale")


def refus_de_dossier(chemin: Path, hermes: Path, nom: str) -> str | None:
    """Le motif de refus d'un dossier d'écriture, ou None s'il est neuf et hors de Hermes."""
    if _sous(chemin, hermes):
        return f"refusé : le dossier {nom} {chemin} est sous {hermes}"
    if chemin.exists() and any(chemin.iterdir()):
        return f"le dossier {nom} doit être neuf : {chemin}"
    return None


def relever(
    hermes: Path, copies: Path, correctifs: Path | None, delai: int = DELAI_GIT
) -> list[dict]:
    """Le relevé de chaque plugin installé depuis un dépôt, copies dans `copies`."""
    return [
        relever_plugin(d, copies, hermes, correctifs, foyer, delai)
        for foyer, d in plugins_installes(hermes)
    ]
