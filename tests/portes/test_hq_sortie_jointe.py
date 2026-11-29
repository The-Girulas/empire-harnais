"""HQ · La sortie jointe (R28) à la porte de clôture : les tests d'acceptation A1 et A4 (la part
de la porte et de `controle-etape`).

Spécification : `[source privée]` de la campagne. Les mêmes mots :

- HQ-1. La porte de clôture refuse `kanban_complete` et `kanban_request_review` d'une carte du
  patron quand la sortie nommée (`metadata.patron.sortie`, ou le premier `.md` d'`artifacts`) est
  sous l'espace de travail jetable géré de la carte sans figurer dans `artifacts` (l'argument ou
  `metadata.artifacts`). Le refus nomme `artifacts` et le chemin. Pour un espace d'un autre genre
  (`dir`, `worktree`), le comportement ne change pas. La conservation reste celle de Hermes, qui
  refuse la clôture si la copie échoue (`ArtifactPreservationError`,
  `hermes_cli/kanban_db.py:2960-2970`) : aucun module ajouté.
- HQ-4. Aucune voie n'est ouverte : une sortie absente, illisible ou non jointe, ou une sortie
  « impossible » à `raison` ou `preuve` vide, reste refusée par la porte.

L'espace de travail de la carte est celui que Hermes v0.22.5 écrit dans `tasks`
(`workspace_kind`, `workspace_path`) : un espace `scratch` géré vit sous
`<kanban_home>/kanban/workspaces/<carte>` pour le board `default`, dont la base est
`<kanban_home>/kanban.db` (`_managed_scratch_path_info`, `hermes_cli/kanban_db_workspace.py:
260-332` ; `_scratch_workspace`, :335-343). Hermes l'efface à la clôture, avant le crochet, et
n'en garde que les fichiers déclarés dans `artifacts` (`hermes_cli/kanban_db.py:2739-2742,
2917-2995`). Le Tableau d'essai est celui de `tests/portes/conftest.py` : la racine de
l'adaptateur (`HermesEssai.racine`) y tient lieu de `kanban_home`. Les deux colonnes de
l'espace y sont ajoutées par ce fichier quand le schéma d'essai ne les a pas.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from pathlib import Path

import pytest
import yaml

from empire_harnais.patron import cli as patron_cli
from patron.exemples import ecrire_md

from . import kanban_hermes as kh

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

OUTILS = ("kanban_complete", "kanban_request_review")


def entete(etape: int = 9, niveau: str = "operation") -> str:
    """Le corps d'une carte du patron, l'en-tête écrit en YAML."""
    texte = yaml.safe_dump(
        {"patron": {"etape": etape, "niveau": niveau}},
        allow_unicode=True,
        sort_keys=False,
    )
    return f"---\n{texte}---\n\nUne carte d'essai.\n"


def impossible(
    etape: int = 9, preuve: str = "la liste des quinze outils kanban, relue"
) -> dict:
    """Une sortie « impossible, voici pourquoi » valide : champs communs, `raison`, `preuve`."""
    return {
        "etape": etape,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "impossible": {
            "raison": "aucun outil du Tableau ne réécrit le corps d'une carte",
            "preuve": preuve,
        },
    }


def espace_de_travail(espace, tid: str, genre: str) -> Path:
    """Le dossier de l'espace de travail de la carte, selon son genre : `scratch` géré sous la
    racine kanban du board `default`, `dir` et `worktree` hors d'elle."""
    if genre == "scratch":
        dossier = espace.hermes.racine / "kanban" / "workspaces" / tid
    else:
        dossier = espace.racine / f"espace-{genre}" / tid
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier


def carte_avec_espace(espace, tid: str, genre: str, corps: str | None = None) -> Path:
    """La carte au Tableau d'essai, son espace de travail écrit comme Hermes l'écrit ; rend le
    dossier de l'espace."""
    kh.carte(espace.db, tid, corps or entete())
    dossier = espace_de_travail(espace, tid, genre)
    con = sqlite3.connect(espace.db)
    try:
        colonnes = {ligne[1] for ligne in con.execute("PRAGMA table_info(tasks)")}
        for colonne in ("workspace_kind", "workspace_path"):
            if colonne not in colonnes:
                con.execute(f"ALTER TABLE tasks ADD COLUMN {colonne} TEXT")
        con.execute(
            "UPDATE tasks SET workspace_kind = ?, workspace_path = ? WHERE id = ?",
            (genre, str(dossier), tid),
        )
        con.commit()
    finally:
        con.close()
    return dossier


def clore(espace, tid: str, sortie: Path, outil: str = "kanban_complete", joindre=None):
    """La clôture d'une carte qui nomme sa sortie par `metadata.patron.sortie` ; `joindre` :
    None (rien dans `artifacts`), « argument » (l'argument `artifacts`) ou « metadata »
    (`metadata.artifacts`), au même chemin."""
    metadata: dict = {"patron": {"sortie": str(sortie)}}
    args: dict = {"task_id": tid, "summary": "impossible, voici pourquoi"}
    if joindre == "argument":
        args["artifacts"] = [str(sortie)]
    elif joindre == "metadata":
        metadata["artifacts"] = [str(sortie)]
    args["metadata"] = metadata
    return espace.appeler(outil, args)


def nomme(message: str, chemin: Path) -> bool:
    return str(chemin) in message or os.path.realpath(chemin) in message


# ------------------------------------------------------------------ A1 (HQ-1)


@pytest.mark.parametrize("outil", OUTILS)
def test_a1_sortie_dans_l_espace_jetable_sans_artifacts_refusee(espace, outil):
    """A1 : carte du patron à l'étape 9, espace `scratch` géré ; `metadata.patron.sortie` vise
    une sortie « impossible » valide sous cet espace, sans `artifacts` : la porte refuse, et le
    refus nomme `artifacts` et le chemin de la sortie."""
    dossier = carte_avec_espace(espace, "t_hq", "scratch")
    sortie = ecrire_md(dossier / "impossible.md", impossible())
    verdict = clore(espace, "t_hq", sortie, outil)
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "artifacts" in verdict["message"], verdict["message"]
    assert nomme(verdict["message"], sortie), verdict["message"]


@pytest.mark.parametrize("joindre", ["argument", "metadata"])
def test_a1_sortie_jointe_au_meme_chemin_acceptee(espace, joindre):
    """A1 : la même clôture avec `artifacts` au même chemin, par l'argument ou par
    `metadata.artifacts` : acceptée."""
    dossier = carte_avec_espace(espace, "t_hq", "scratch")
    sortie = ecrire_md(dossier / "impossible.md", impossible())
    assert clore(espace, "t_hq", sortie, joindre=joindre) is None


@pytest.mark.parametrize("genre", ["dir", "worktree"])
def test_a1_un_espace_d_un_autre_genre_garde_le_comportement_de_6b243e3(espace, genre):
    """A1 : un espace `dir` (et `worktree`, que HQ-1 nomme aussi) : comportement de `6b243e3`,
    la sortie « impossible » valide nommée sans `artifacts` passe la clôture."""
    dossier = carte_avec_espace(espace, "t_hq", genre)
    sortie = ecrire_md(dossier / "impossible.md", impossible())
    assert clore(espace, "t_hq", sortie) is None


# ------------------------------------------------------------------ A4 (HQ-4)


def lancer(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


PREUVES_VIDES = pytest.mark.parametrize(
    "preuve", ["", "   \t  "], ids=["preuve-vide", "preuve-d-espaces"]
)


@PREUVES_VIDES
def test_a4_controle_etape_nomme_la_preuve_vide(preuve, tmp_path, capsys):
    """A4 : `impossible.md` à `preuve` vide ou faite d'espaces : `empire patron controle-etape`
    refuse (code 1), et un manque nomme `preuve`."""
    fichier = ecrire_md(tmp_path / "impossible.md", impossible(preuve=preuve))
    config = tmp_path / "empire.yaml"
    config.write_text("patron: {}\n", encoding="utf-8")
    capsys.readouterr()
    code = lancer(
        "patron", "controle-etape", str(fichier), "--json",
        "--journal", str(tmp_path / "journal.jsonl"), "--config", str(config),
    )  # fmt: skip
    manques = json.loads(capsys.readouterr().out)["manques"]
    assert code == 1, manques
    assert any("preuve" in m for m in manques), manques


@PREUVES_VIDES
@pytest.mark.parametrize("outil", OUTILS)
def test_a4_la_porte_refuse_la_preuve_vide_meme_jointe(espace, outil, preuve):
    """A4 : la même sortie, sous l'espace `scratch` géré de la carte et jointe (`artifacts` au
    même chemin) : la porte refuse, et le refus nomme `preuve`."""
    dossier = carte_avec_espace(espace, "t_hq", "scratch")
    sortie = ecrire_md(dossier / "impossible.md", impossible(preuve=preuve))
    verdict = clore(espace, "t_hq", sortie, outil, joindre="argument")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "preuve" in verdict["message"], verdict["message"]
