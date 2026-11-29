"""Le .gitignore est complet par construction : chaque chemin réel sous ~/.hermes (les noms
seulement, jamais le contenu) est recréé sous /tmp, puis le premier commit est fait sur cette
copie de forme. Tout secret, base, journal, session ou mémoire doit y rester ignoré.

Lecture seule de ~/.hermes : os.walk et os.readlink, aucun fichier ouvert, aucun git dessus.
La descente s'arrête dans les arbres d'outils (code de Hermes, environnements, caches) : le
dossier lui-même est recréé avec un témoin, et doit être ignoré en entier.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.depot import depot, sensibles

from .conftest import HERMES_REEL, besoin_git, besoin_gitleaks, suivis

pytestmark = [
    besoin_git,
    besoin_gitleaks,
    pytest.mark.skipif(not HERMES_REEL.is_dir(), reason="pas d'installation Hermes"),
]

ELAGUES = {
    "hermes-agent", "installs", "tools", "node", "node_modules", "lsp", "cache", ".venv",
    "venv", "site-packages", "__pycache__",
}  # fmt: skip
TEMOIN = "__elague__"


def releve_de_forme(
    racine: Path,
) -> tuple[list[str], list[str], dict[str, str], list[str]]:
    """(fichiers, dossiers élagués, liens -> cible, dépôts imbriqués), en chemins relatifs."""
    fichiers, elagues, liens, imbriques = [], [], {}, []
    for dossier, sous, noms in os.walk(racine, followlinks=False):
        ici = Path(dossier)
        rel = ici.relative_to(racine)
        if ".git" in sous or ".git" in noms:
            imbriques.append(str(rel))
        for nom in list(sous):
            chemin = ici / nom
            if chemin.is_symlink():
                liens[str(rel / nom)] = os.readlink(chemin)
                sous.remove(nom)
            elif nom == ".git" or nom in ELAGUES:
                sous.remove(nom)
                if nom != ".git":
                    elagues.append(str(rel / nom))
        for nom in noms:
            chemin = ici / nom
            if nom == ".git":
                continue
            if chemin.is_symlink():
                liens[str(rel / nom)] = os.readlink(chemin)
            else:
                fichiers.append(str(rel / nom))
    return fichiers, elagues, liens, imbriques


def recreer(copie: Path, fichiers, elagues, liens, imbriques) -> None:
    for rel in fichiers:
        p = copie / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}\n" if p.name in ("config.yaml", "mcp.json") else "x\n")
    for rel in elagues:
        (copie / rel).mkdir(parents=True, exist_ok=True)
        (copie / rel / TEMOIN).write_text("x\n")
    for rel, cible in liens.items():
        (copie / rel).parent.mkdir(parents=True, exist_ok=True)
        (copie / rel).symlink_to(cible)
    for rel in sorted(imbriques, key=len, reverse=True):
        if rel == ".":
            continue
        d = copie / rel
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        subprocess.run(["git", "-C", str(d), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(d), "commit", "-q", "--allow-empty", "-m", "c"],
                       check=True)  # fmt: skip


@pytest.fixture(scope="module")
def forme():
    return releve_de_forme(HERMES_REEL)


def test_le_premier_commit_sur_la_forme_reelle(tmp_path, forme, env_git):
    fichiers, elagues, liens, imbriques = forme
    assert len(fichiers) > 1000  # une vraie installation, pas un dossier vide
    copie = tmp_path / "hermes"
    recreer(copie, fichiers, elagues, liens, imbriques)
    reglages = config.fusionner(
        config.charger(Path(__file__).resolve().parents[2] / "empire.yaml"),
        {
            "chemins": {"hermes": str(copie)},
            "depot": {"git_dir": str(tmp_path / "hermes.git")},
        },
    )
    assert depot.preparer(reglages).accepte

    # 1. Les dépôts imbriqués de la production sont refusés, chacun nommé.
    rapport = depot.commiter(reglages, "premier")
    imbriques_permis = {r.chemin for r in rapport.refus if r.type == "depot_imbrique"}
    assert not rapport.accepte
    assert {r.type for r in rapport.refus} == {"depot_imbrique"}, rapport.lignes()
    assert imbriques_permis <= {i for i in imbriques if i != "."}

    # 2. Laissés hors du dépôt par réglage, le premier commit passe.
    exclus = sorted(f"/{chemin}/" for chemin in imbriques_permis)
    reglages = config.fusionner(reglages, {"depot": {"exclus": exclus}})
    assert depot.preparer(reglages).accepte
    rapport = depot.commiter(reglages, "premier")
    assert rapport.accepte, rapport.lignes()

    commis = suivis(Path(config.valeur(reglages, "depot.git_dir")), copie)
    # Aucun chemin sensible de la forme réelle n'est entré.
    reels_sensibles = [
        f for f in fichiers + [f"{e}/{TEMOIN}" for e in elagues] + list(liens)
        if sensibles.nature(f, reglages)
    ]  # fmt: skip
    assert len(reels_sensibles) > 100
    assert sorted(set(reels_sensibles) & commis) == []
    # Aucun arbre d'outils à la racine d'un profil (code de Hermes, environnements, caches),
    # aucun fichier d'un dépôt imbriqué exclu.
    racines_outils = [
        e for e in elagues
        if "/" not in e or (e.startswith("profiles/") and e.count("/") == 2)
    ]  # fmt: skip
    assert {"hermes-agent", "installs", "cache"} <= set(racines_outils)
    assert sorted({f"{e}/{TEMOIN}" for e in racines_outils} & commis) == []
    assert [
        c for c in commis if any(c.startswith(i + "/") for i in imbriques_permis)
    ] == []
    # Ce que la relève attend est bien là : la config et le SOUL de chaque profil réel.
    profils = [""] + [
        f"profiles/{p.name}/"
        for p in (HERMES_REEL / "profiles").iterdir()
        if p.is_dir() and not p.name.startswith(".")
    ]
    attendus = {f"{p}{nom}" for p in profils for nom in ("config.yaml", "SOUL.md")}
    assert sorted(attendus & set(fichiers) - commis) == []
