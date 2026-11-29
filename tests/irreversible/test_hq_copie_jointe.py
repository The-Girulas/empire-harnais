"""HQ · La sortie jointe (R28) lue après la clôture : le test d'acceptation A5, pour
l'observateur et le branchement (le tableau des routines : tests/routines/test_hq_copie_jointe.py).

Spécification : `[source privée]` de la campagne. Les mêmes mots :

- HQ-2. Pour toute clôture que la porte accepte, l'observateur, sur l'état d'après la clôture
  (espace effacé, pièces jointes copiées par Hermes), rend zéro manque : il lit la copie jointe.
  De même pour les autres lecteurs d'après clôture qui lisent la sortie
  (`irreversible/branchement.py`, `routines/tableau.py`).
- A5 (HQ-2) : pour une clôture jointe, le chemin de sortie tiré des métadonnées du run clos vise
  la pièce jointe, dans l'observateur, le branchement et le tableau des routines.

L'état d'après la clôture est écrit comme Hermes v0.22.5 l'écrit. L'espace `scratch` géré de la
carte (`<kanban_home>/kanban/workspaces/<carte>`) est effacé (`_cleanup_workspace`,
`hermes_cli/kanban_db_workspace.py:362-408`). Chaque fichier déclaré dans `artifacts` est copié
dans `<kanban_home>/kanban/attachments/<carte>/` sous un nom libre : le nom d'origine, ou
`<nom>_<n><suffixe>` quand ce nom y est déjà pris (`_unique_attachment_path`,
`hermes_cli/kanban_db.py:3035-3044`). `metadata["artifacts"]` du run clos est réécrit avec les
copies, `metadata.patron.sortie` ne l'est pas (`_persist_scratch_completion_artifacts`,
:2917-2995 ; `_stage_completion_artifacts`, :2810-2823). Le nom est déjà pris quand la carte a
demandé une revue avec la même sortie jointe : `request_review` copie ses pièces au même dossier
(:3363-3369), puis la clôture qui suit en copie une seconde. Deux cas : la copie garde le nom
d'origine ; la copie est renommée, la copie de la revue antérieure gardant le nom d'origine.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.cloture import juger

from .conftest import ecrire_empire
from .test_branchement_classement import ACTES, ENTETE_1, FICHE, scene  # noqa: F401

CAS = pytest.mark.parametrize("cas", ["meme_nom", "renommee"])
ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: operation\n---\n\nLivrer le rythme.\n"
ACTE_ANCIEN = "déposer une pièce nommée par une revue antérieure"


def joindre_comme_hermes(
    kanban_home: Path, carte: str, nom: str, texte: str, cas: str, ancien: str
) -> dict:
    """L'état d'après une clôture jointe : la sortie était `<espace>/<nom>`, l'espace est effacé,
    la copie est parmi les pièces jointes de la carte ; rend les métadonnées du run clos. Cas
    « renommee » : une copie antérieure (texte `ancien`) tient déjà le nom d'origine."""
    espace = kanban_home / "kanban" / "workspaces" / carte
    assert not espace.exists()
    pieces = kanban_home / "kanban" / "attachments" / carte
    pieces.mkdir(parents=True, exist_ok=True)
    if cas == "renommee":
        (pieces / nom).write_text(ancien, encoding="utf-8")
        copie_ = pieces / f"{Path(nom).stem}_1{Path(nom).suffix}"
    else:
        copie_ = pieces / nom
    copie_.write_text(texte, encoding="utf-8")
    return {
        "patron": {"sortie": str(espace / nom)},
        "artifacts": [str(copie_.resolve())],
        "worker_session_id": f"seance-{carte}",
    }


def frontmatter(donnees: dict, corps: str = "Notes libres.\n") -> str:
    entete = yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False)
    return f"---\n{entete}---\n{corps}"


def impossible(preuve: str) -> str:
    """Une sortie « impossible » de l'étape 9 ; valide si `preuve` n'est pas vide."""
    return frontmatter(
        {
            "etape": 9,
            "niveau": "operation",
            "sources": ["carte de la demande"],
            "impossible": {
                "raison": "aucun outil du Tableau ne réécrit le corps d'une carte",
                "preuve": preuve,
            },
        }
    )


# ---------------------------------------------------------------- l'observateur


@CAS
def test_a5_l_observateur_juge_la_copie_jointe(racine, cas):
    """A5, l'observateur : la carte d'étape 9 close par l'outil d'un worker, sa sortie
    « impossible » valide jointe, l'espace effacé. Le jugement de l'observateur
    (`observateur.cloture.juger`, que `traiter_cloture` appelle) ne relève aucun manque : il lit
    la copie de cette clôture. Au cas renommé, la copie antérieure, de même nom que la sortie,
    porte une preuve vide : la lire donnerait un manque."""
    reglages = config.charger(ecrire_empire(racine))
    meta = joindre_comme_hermes(
        racine / "hermes", "t_hq", "impossible.md",
        impossible("la liste des quinze outils kanban, relue"), cas, impossible(""),
    )  # fmt: skip
    carte = K.Carte(
        id="t_hq", titre="Livrer", corps=ENTETE_9, assigne="default", statut="done"
    )
    run = K.Run(id=3, carte="t_hq", profil="default", outcome="completed", fin=1,
                metadata=meta, pris=True)  # fmt: skip
    jugement = juger(carte, run, {}, reglages)
    assert (jugement.patron, jugement.etape, jugement.agent) == (True, 9, True)
    assert jugement.manques == (), jugement.manques


# ---------------------------------------------------------------- le branchement


def fiche_de_classement(irreversibles: list[str]) -> str:
    """Une fiche de classement d'étape 1 (tests/irreversible/test_branchement_classement.py)."""
    return frontmatter({**FICHE, "irreversibles": irreversibles})


@CAS
def test_a5_le_branchement_pose_les_cartes_de_la_copie_jointe(scene, cas):  # noqa: F811
    """A5, le branchement : la carte d'étape 1 close, sa fiche de classement jointe, l'espace
    effacé. Le crochet du plugin `empire` pose une carte pour chaque acte de la copie de cette
    clôture, et aucune pour l'acte de la copie antérieure (cas renommé)."""
    carte, run = scene.clore(ENTETE_1, None)
    meta = joindre_comme_hermes(
        scene.racine / "hermes", carte, "classement.md",
        fiche_de_classement(ACTES), cas, fiche_de_classement([ACTE_ANCIEN]),
    )  # fmt: skip
    con = sqlite3.connect(scene.base)
    try:
        con.execute(
            "UPDATE task_runs SET metadata = ? WHERE id = ?", (json.dumps(meta), run)
        )
        con.commit()
    finally:
        con.close()
    scene.passer(carte, run)
    corps = [n["body"] or "" for n in scene.nees()]
    assert len(corps) == len(ACTES), corps
    for acte in ACTES:
        assert any(acte in c for c in corps), (acte, corps)
    assert not any(ACTE_ANCIEN in c for c in corps), corps
