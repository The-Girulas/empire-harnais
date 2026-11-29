"""La porte de clôture (R02) : aucune carte du patron ne se clôt sans l'artefact de son étape.

Formes de Hermes v0.22.5 :
- `pre_tool_call` reçoit `tool_name`, `args`, `task_id` (de la séance), `session_id`...
  (hermes_cli/plugins.py:1941-1961) ; `{"action": "block", "message"}` bloque (1962-1987) ;
- `kanban_complete` et `kanban_request_review` prennent `task_id`, sinon la carte du worker
  (`HERMES_KANBAN_TASK`, tools/kanban_tools.py:189-207), et `board` (`_board`, 312-327).
"""

from __future__ import annotations

from pathlib import Path

from patron.exemples import ecrire_md, sortie_9
from . import kanban_hermes as kh

ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: eclair\n---\n\nFaire le rythme.\n"


def _sortie(espace, tour: int, nom: str = "sortie9.md") -> Path:
    livrable = espace.racine / "travail" / "rythme.md"
    livrable.write_text("le rythme\n", encoding="utf-8")
    donnees = {**sortie_9(str(livrable)), "niveau": "eclair", "tour": tour}
    return ecrire_md(espace.racine / "travail" / nom, donnees)


def _clore(espace, sortie: Path | None = None, **plus):
    args = {"task_id": "t_p9", "summary": "fait", **plus}
    if sortie is not None:
        args["metadata"] = {"patron": {"sortie": str(sortie)}}
    return espace.appeler("kanban_complete", args)


def test_une_carte_hors_patron_passe_sans_artefact(espace):
    kh.carte(espace.db, "t_libre", "Une carte ordinaire, sans en-tête.\n")
    assert (
        espace.appeler("kanban_complete", {"task_id": "t_libre", "summary": "x"})
        is None
    )
    assert espace.flux() == []


def test_un_outil_hors_des_portes_passe_sans_rien_lire(espace):
    assert espace.appeler("read_file", {"path": "/etc/hosts"}) is None
    assert espace.appeler("kanban_block", {"task_id": "t_x", "reason": "r"}) is None


def test_cloture_sans_artefact_refusee_avec_sa_liste(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    verdict = _clore(espace)
    assert verdict["action"] == "block"
    assert "Porte P6" in verdict["message"]
    assert "sortie absente : l'étape 9 exige son artefact" in verdict["message"]


def test_le_refus_va_au_flux_sans_contenu(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    _clore(espace)
    (ligne,) = espace.flux()
    assert ligne["statut"] == "bloque" and ligne["type"] == "porte"
    assert (ligne["porte"], ligne["carte"], ligne["etape"]) == ("P6", "t_p9", 9)
    assert (ligne["outil"], ligne["source"], ligne["profil"]) == (
        "kanban_complete",
        "pre_tool_call",
        "redacteur-essai",
    )
    assert "sortie absente" not in espace.flux_brut()


def test_la_porte_s_inscrit_sur_la_carte(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    _clore(espace)
    ((auteur, texte),) = kh.commentaires(espace.db, "t_p9")
    assert auteur == "empire-portes"
    assert texte.startswith("Porte P6 (étape 9) : kanban_complete refusé")
    assert "- sortie absente : l'étape 9 exige son artefact" in texte


def test_inscription_desactivee_par_empire_yaml(espace):
    espace.reglages["portes"] = {"carte": {"inscrire": False}}
    kh.carte(espace.db, "t_p9", ENTETE_9)
    assert _clore(espace)["action"] == "block"
    assert kh.commentaires(espace.db, "t_p9") == []


def test_acceptee_une_fois_l_artefact_present(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    assert _clore(espace, _sortie(espace, tour=1)) is None
    assert espace.flux() == []


def test_l_artefact_nomme_dans_artifacts_suffit(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    assert _clore(espace, artifacts=[str(_sortie(espace, tour=1))]) is None


def test_chemin_relatif_lu_depuis_le_dossier_de_la_seance(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    _sortie(espace, tour=1, nom="relative.md")
    args = {
        "task_id": "t_p9",
        "summary": "x",
        "metadata": {"patron": {"sortie": "relative.md"}},
    }
    assert espace.appeler("kanban_complete", args) is None


def test_la_revue_demandee_est_une_cloture(espace):
    kh.carte(espace.db, "t_p9", ENTETE_9)
    verdict = espace.appeler(
        "kanban_request_review", {"task_id": "t_p9", "summary": "x"}
    )
    assert verdict["action"] == "block" and "sortie absente" in verdict["message"]


def test_la_carte_du_worker_par_defaut(worker):
    kh.carte(worker.db, "t_p9", ENTETE_9)
    worker.environ["HERMES_KANBAN_TASK"] = "t_p9"
    verdict = worker.appeler("kanban_complete", {"summary": "fait"})
    assert verdict["action"] == "block" and "étape 9" in verdict["message"]


def test_un_en_tete_malforme_est_refuse_jamais_hors_patron(espace):
    kh.carte(espace.db, "t_mal", "---\npatron: {etape: 13}\n---\n")
    verdict = espace.appeler("kanban_complete", {"task_id": "t_mal", "summary": "x"})
    assert verdict["action"] == "block"
    assert "en-tête patron invalide" in verdict["message"]
    assert espace.flux()[0]["porte"] == "patron"


def test_une_carte_inconnue_est_laissee_a_hermes(espace):
    """Hermes refuse lui-même une carte inconnue (`_existing_task`, kanban_tools.py:329-332)."""
    assert (
        espace.appeler("kanban_complete", {"task_id": "t_absente", "summary": "x"})
        is None
    )


def test_carte_d_un_autre_board(espace):
    db = kh.creer_base(espace.hermes.chemin_db("chantier"))
    kh.carte(db, "t_p9", ENTETE_9)
    verdict = espace.appeler(
        "kanban_complete", {"task_id": "t_p9", "summary": "x", "board": "chantier"}
    )
    assert verdict["action"] == "block"
    assert espace.flux()[0]["board"] == "chantier"
    assert kh.commentaires(db, "t_p9")


def test_en_worker_un_board_explicite_reste_epingle(worker):
    """En worker, un `board=` explicite résout encore par HERMES_KANBAN_DB : `_board_path`
    (hermes_cli/kanban_db.py:553) et `explicit_board_intent_is_pinned`
    (agent/delegation_context.py:76-93). La porte lit la carte épinglée et la retient."""
    kh.carte(worker.db, "t_p9", ENTETE_9)
    worker.environ["HERMES_KANBAN_TASK"] = "t_p9"
    verdict = worker.appeler("kanban_complete", {"summary": "fait", "board": "autre"})
    assert verdict is not None and verdict["action"] == "block"
    assert "sortie absente" in verdict["message"]
    assert worker.flux()[0]["board"] == "default"
    ((auteur, _),) = kh.commentaires(worker.db, "t_p9")
    assert auteur == "empire-portes"


def test_hors_worker_un_board_explicite_l_emporte_sur_l_epingle(espace):
    """Hors worker, l'épingle ne vaut que sans `board=` (kanban_db.py:553)."""
    db = kh.creer_base(espace.hermes.chemin_db("chantier"))
    kh.carte(db, "t_p9", ENTETE_9)
    espace.environ["HERMES_KANBAN_DB"] = str(espace.db)
    args = {"task_id": "t_p9", "summary": "x", "board": "chantier"}
    assert espace.appeler("kanban_complete", args)["action"] == "block"
    assert (
        espace.appeler("kanban_complete", {"task_id": "t_p9", "summary": "x"}) is None
    )
