"""Correction de la vague 2, part des branchements : les rappels du patron (arbitrages 8, 9, 10).

- 8 : `kanban_create` d'une carte dont un parent est une carte d'étape 1 au patron n'est permise
  qu'après une fiche de classement complète, la sortie que nomment les métadonnées du dernier
  run clos du parent (`passation.fille_permise`) ;
- 9 : `kanban_complete` d'une carte au patron dont `metadata.patron` diffère de
  `fin.metadonnees(...)["patron"]` est refusé, le message donnant la valeur attendue ;
- 10 : `brief.verifier_taches` ne juge que les délégations faites depuis une carte au patron.
Sans Hermes : les lectures du Kanban sont des doublures.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from empire_harnais.patron import fin
from empire_harnais.patron.crochet import Crochet

from .exemples import ecrire_md
from .test_v2_1_blocs import REGLAGES_V21, complete

ENTETE_1 = "---\npatron:\n  etape: 1\n---\n\nClasser la demande.\n"
ENTETE_3 = "---\npatron:\n  etape: 3\n  niveau: operation\n---\n\nInventorier.\n"
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}}


class _Carte:
    def __init__(self, body: str):
        self.body = body


def _crochet(cartes: dict[str, str], runs: dict[str, list], **plus) -> Crochet:
    return Crochet(
        lire_carte=lambda i: _Carte(cartes[i]) if i in cartes else None,
        lire_runs=lambda i: runs.get(i, []),
        reglages=lambda: REGLAGES_V21,
        environ=plus.pop("environ", {}),
        **plus,
    )


def _creer(
    crochet: Crochet, parents: list[str], body: str = "Une suite."
) -> dict | None:
    args = {"title": "suite", "body": body, "parents": parents}
    return crochet.pre_tool_call(tool_name="kanban_create", args=args)


# ---------------------------------------------------------------- arbitrage 8


def test_8_parent_d_etape_1_sans_run_clos_la_fille_est_refusee():
    refus = _creer(_crochet({"t_p": ENTETE_1}, {}), ["t_p"])
    assert refus is not None and "parent t_p" in refus["message"]
    assert "fiche de classement absente" in refus["message"]


def test_8_fiche_complete_la_fille_passe(sorties, dossier):
    fiche = ecrire_md(dossier / "classement.md", complete(1, sorties))
    runs = {"t_p": [{"patron": {"etape": 1, "sortie": str(fiche)}}]}
    assert _creer(_crochet({"t_p": ENTETE_1}, runs), ["t_p"]) is None


def test_8_fiche_incomplete_la_fille_est_refusee_le_manque_nomme(sorties, dossier):
    s = complete(1, sorties)
    del s["forme"]
    fiche = ecrire_md(dossier / "classement.md", s)
    runs = {"t_p": [{"patron": {"etape": 1, "sortie": str(fiche)}}]}
    refus = _creer(_crochet({"t_p": ENTETE_1}, runs), ["t_p"])
    assert refus is not None and "champ absent : forme" in refus["message"]


def test_8_le_dernier_run_qui_nomme_une_sortie_fait_foi(sorties, dossier):
    s = complete(1, sorties)
    del s["forme"]
    vieille = ecrire_md(dossier / "vieille.md", s)
    bonne = ecrire_md(dossier / "classement.md", complete(1, sorties))
    runs = {
        "t_p": [
            {"patron": {"sortie": str(vieille)}},
            {"patron": {"etape": 1, "sortie": str(bonne)}},
            {"autre": "sans sortie"},
        ]
    }
    assert _creer(_crochet({"t_p": ENTETE_1}, runs), ["t_p"]) is None


def test_8_la_copie_jointe_se_lit_quand_l_espace_est_efface(sorties, dossier, tmp_path):
    jointe = tmp_path / "pieces" / "classement.md"
    jointe.parent.mkdir()
    ecrire_md(jointe, complete(1, sorties))
    efface = dossier / "espace-efface" / "classement.md"
    meta = {"patron": {"etape": 1, "sortie": str(efface)}, "artifacts": [str(jointe)]}
    assert _creer(_crochet({"t_p": ENTETE_1}, {"t_p": [meta]}), ["t_p"]) is None


def test_8_un_parent_d_une_autre_etape_ou_hors_patron_n_est_pas_juge():
    cartes = {"t_3": ENTETE_3, "t_libre": "Une carte ordinaire."}
    crochet = _crochet(cartes, {})
    assert _creer(crochet, ["t_3"]) is None
    assert _creer(crochet, ["t_libre", "t_inconnue"]) is None
    assert _creer(crochet, []) is None


def test_8_deux_valeurs_le_meme_parent_refuse_puis_permis(sorties, dossier):
    """Essai à deux valeurs : le seul run clos du parent change le verdict."""
    runs: dict[str, list] = {"t_p": []}
    crochet = _crochet({"t_p": ENTETE_1}, runs)
    assert _creer(crochet, ["t_p"]) is not None
    fiche = ecrire_md(dossier / "classement.md", complete(1, sorties))
    runs["t_p"].append({"patron": {"etape": 1, "sortie": str(fiche)}})
    assert _creer(crochet, ["t_p"]) is None


# ---------------------------------------------------------------- arbitrage 9


def _sortie_9(dossier: Path) -> tuple[Path, dict]:
    donnees = {
        "passation": {
            "etat": "termine",
            "resume": "fait",
            "fichiers_changes": ["a.md"],
        },
        "preuves": [{"reference": "test -f a.md"}],
    }
    chemin = dossier / "sortie.md"
    chemin.write_text(
        "---\n" + yaml.safe_dump(donnees, allow_unicode=True) + "---\n",
        encoding="utf-8",
    )
    return chemin, donnees


ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: quete\n---\n"


def test_9_metadonnees_autres_refusees_la_valeur_attendue_donnee(tmp_path):
    chemin, donnees = _sortie_9(tmp_path)
    crochet = _crochet({"t_9": ENTETE_9}, {}, actions=lambda _c: 1)
    args = {"task_id": "t_9", "metadata": {"patron": {"sortie": str(chemin)}}}
    refus = crochet.pre_tool_call(tool_name="kanban_complete", args=args)
    attendu = fin.metadonnees(donnees, etape=9, chemin=str(chemin))["patron"]
    assert refus is not None and "metadata.patron diffère" in refus["message"]
    donne = refus["message"].split("metadata.patron = ", 1)[1]
    assert json.loads(donne) == attendu


def test_9_metadonnees_exactes_la_reconfirmation_passe(tmp_path):
    chemin, donnees = _sortie_9(tmp_path)
    crochet = _crochet({"t_9": ENTETE_9}, {}, actions=lambda _c: 1)
    meta = fin.metadonnees(donnees, etape=9, chemin=str(chemin))
    args = {"task_id": "t_9", "metadata": meta}
    premiere = crochet.pre_tool_call(tool_name="kanban_complete", args=args)
    assert premiere is not None and "reconfirmer" in premiere["message"]
    assert crochet.pre_tool_call(tool_name="kanban_complete", args=args) is None


def test_9_sans_action_le_refus_de_fin_passe_le_premier(tmp_path):
    chemin, _ = _sortie_9(tmp_path)
    crochet = _crochet({"t_9": ENTETE_9}, {}, actions=lambda _c: 0)
    args = {"task_id": "t_9", "metadata": {"patron": {"sortie": str(chemin)}}}
    refus = crochet.pre_tool_call(tool_name="kanban_complete", args=args)
    assert refus is not None and "sans action" in refus["message"]


# ---------------------------------------------------------------- arbitrage 10


def _deleguer(crochet: Crochet, avec_schema: bool) -> dict | None:
    tache = {"goal": "lire le dossier"}
    if avec_schema:
        tache["output_schema"] = SCHEMA
    return crochet.pre_tool_call(tool_name="delegate_task", args={"tasks": [tache]})


def test_10_sur_une_carte_au_patron_le_schema_est_exige():
    crochet = _crochet({"t_9": ENTETE_9}, {}, environ={"HERMES_KANBAN_TASK": "t_9"})
    refus = _deleguer(crochet, avec_schema=False)
    assert refus is not None and "output_schema" in refus["message"]
    assert _deleguer(crochet, avec_schema=True) is None


def test_10_hors_carte_ou_sur_une_carte_hors_patron_rien_n_est_juge():
    assert _deleguer(_crochet({}, {}, environ={}), avec_schema=False) is None
    libre = _crochet(
        {"t_l": "Une carte ordinaire."}, {}, environ={"HERMES_KANBAN_TASK": "t_l"}
    )
    assert _deleguer(libre, avec_schema=False) is None
