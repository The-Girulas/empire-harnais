"""L'ancrage obligatoire (EX-088, tension 85 ; R63, W3) : un registre ou un livrable déclaré de la
Bibliothèque ne s'écrit que par l'écriture ancrée, jamais par `write_file` ni `patch`.

Pourquoi le refus plutôt qu'un contrôle d'empreinte dans le crochet (le choix de W3) : le
crochet `pre_tool_call` juge avant l'écriture, hors de tout verrou, et Hermes ne tient l'état
des lectures qu'en mémoire du processus, par tâche (tools/file_state.py:66-125 ;
tools/file_tools_read_tracking.py:278-296) ; `patch` sur un fichier changé depuis la lecture ne
fait qu'avertir (tools/file_tools.py:991, 1015-1016). L'écriture ancrée compare l'empreinte et
remplace sous un verrou entre processus (ancre.py). Le format d'édition reste libre : l'agent
prépare le contenu dans un fichier de travail hors de la Bibliothèque, par l'outil qu'il veut.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.registres import ancrage

from .conftest import ENTETE_LIVRABLE, ENTETE_REGISTRE


@pytest.fixture
def biblio(tmp_path) -> Path:
    dossier = tmp_path / "Empire"
    (dossier / "Registres").mkdir(parents=True)
    return dossier


@pytest.fixture
def reglages(biblio) -> dict:
    return {"chemins": {"empire": str(biblio)}}


def _fichier(dossier: Path, nom: str, texte: str) -> Path:
    chemin = dossier / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def test_un_registre_de_la_bibliotheque_ne_s_ecrit_que_par_l_ancre(biblio, reglages):
    chemin = _fichier(biblio, "Registres/essais.md", ENTETE_REGISTRE)
    (motif,) = ancrage.refus_hors_ancre(chemin, reglages)
    assert "écriture ancrée" in motif and "« default »" in motif
    assert f"empire registre lire {chemin}" in motif
    assert f"empire registre ecrire {chemin} --empreinte" in motif


def test_un_livrable_declare_aussi(biblio, reglages):
    chemin = _fichier(biblio, "Campagnes/c1/livrable.md", ENTETE_LIVRABLE)
    assert ancrage.refus_hors_ancre(chemin, reglages)


def test_une_note_sans_redacteur_s_ecrit(biblio, reglages):
    chemin = _fichier(biblio, "notes.md", "# Des notes\n")
    assert ancrage.refus_hors_ancre(chemin, reglages, "# Autres notes\n") == []


def test_creer_un_registre_par_un_outil_est_refuse(biblio, reglages):
    neuf = biblio / "Registres" / "neuf.md"
    (motif,) = ancrage.refus_hors_ancre(neuf, reglages, ENTETE_REGISTRE)
    assert "--nouveau" in motif


def test_donner_un_redacteur_a_une_note_est_refuse(biblio, reglages):
    chemin = _fichier(biblio, "notes.md", "# Des notes\n")
    assert ancrage.refus_hors_ancre(chemin, reglages, ENTETE_LIVRABLE)


def test_un_en_tete_illisible_est_refuse(biblio, reglages):
    chemin = _fichier(biblio, "Registres/casse.md", "---\nredacteur: [\n---\n")
    (motif,) = ancrage.refus_hors_ancre(chemin, reglages)
    assert "illisible" in motif


def test_une_copie_de_travail_hors_bibliotheque_s_ecrit(tmp_path, reglages):
    copie = _fichier(tmp_path / "travail", "essais.md", ENTETE_REGISTRE)
    assert ancrage.refus_hors_ancre(copie, reglages, ENTETE_REGISTRE + "x\n") == []


def test_la_casse_du_chemin_ne_fait_pas_sortir_de_la_bibliotheque(biblio, reglages):
    """Le disque du Mac confond les casses (V2) : EMPIRE/registres est la Bibliothèque."""
    chemin = _fichier(biblio, "Registres/essais.md", ENTETE_REGISTRE)
    autre = Path(str(chemin).replace("/Empire/Registres/", "/EMPIRE/registres/"))
    if not autre.exists():
        pytest.skip("volume sensible à la casse")
    assert ancrage.refus_hors_ancre(autre, reglages)


@pytest.mark.parametrize(
    "ajout",
    [
        "---\nredacteur: default\n---\n# notes",
        "titre: x\nredacteur: default",
        "  registre: x",
        "---",
    ],
)
def test_un_ajout_incalculable_qui_porte_un_en_tete_est_refuse(biblio, reglages, ajout):
    """Un patch dont le contenu neuf ne se calcule pas (texte approché, W3 reprise) : son ajout
    seul est jugé ; une clé d'en-tête ou une ligne `---` suffit au refus."""
    chemin = _fichier(biblio, "notes.md", "# Des notes\n")
    (motif,) = ancrage.refus_incertain(chemin, reglages, ajout)
    assert "prudence" in motif and "écriture ancrée" in motif and "--nouveau" in motif


def test_un_retrait_incalculable_sur_une_note_qui_porte_une_cle_est_refuse(
    biblio, reglages
):
    """La note porte `redacteur:` dans son corps : retirer ce qui précède son `---` en ferait un
    en-tête. Le retrait approché ne se calcule pas ; la clé du fichier d'avant suffit au refus."""
    avant = "# titre\n---\nredacteur: default\n---\nTexte.\n"
    chemin = _fichier(biblio, "notes.md", avant)
    assert ancrage.refus_incertain(chemin, reglages, "", avant)
    assert ancrage.refus_incertain(chemin, reglages, "")  # le fichier en place, lu


def test_un_ajout_incalculable_sans_en_tete_ou_hors_bibliotheque_passe(
    tmp_path, biblio, reglages
):
    chemin = _fichier(biblio, "notes.md", "# Des notes\n")
    assert (
        ancrage.refus_incertain(chemin, reglages, "# Notes\nredacteurs du mois") == []
    )
    copie = _fichier(tmp_path / "travail", "n.md", "# x\n")
    assert (
        ancrage.refus_incertain(copie, reglages, "---\nredacteur: default\n---\n") == []
    )


# ------------------------------------------------- le chemin tel que Hermes le résout (W3b, R63)


def test_un_detour_par_un_dossier_absent_reste_dans_la_bibliotheque(biblio, reglages):
    """Hermes écrit `<Bibliothèque>/absent/../Registres/essais.md` (Path.resolve, tools/
    file_tools_paths.py:170-173) ; le chemin brut ne s'ouvre pas, le chemin résolu si."""
    chemin = _fichier(biblio, "Registres/essais.md", ENTETE_REGISTRE)
    detour = Path(f"{biblio}/absent/../Registres/essais.md")
    (motif,) = ancrage.refus_hors_ancre(detour, reglages)
    assert "écriture ancrée" in motif and f"empire registre lire {chemin}" in motif
    (motif,) = ancrage.refus_incertain(detour, reglages, "", None)
    assert "prudence" in motif


def test_un_lien_vers_un_registre_est_juge_sur_sa_cible(tmp_path, biblio, reglages):
    chemin = _fichier(biblio, "Registres/essais.md", ENTETE_REGISTRE)
    lien = tmp_path / "travail" / "lien.md"
    lien.parent.mkdir()
    lien.symlink_to(chemin)
    assert ancrage.refus_hors_ancre(lien, reglages)


def test_l_entree_d_un_lien_mort_de_la_bibliotheque_y_reste(tmp_path, biblio, reglages):
    """Delete et Move visent l'entrée (dossier résolu, dernier nom gardé : tools/
    file_tools_paths.py:317-324) : un lien de la Bibliothèque vers dehors y est jugé."""
    lien = biblio / "Registres" / "lien.md"
    lien.symlink_to(tmp_path / "dehors" / "absent.md")
    assert ancrage.dans_la_bibliotheque(lien, reglages)
    (motif,) = ancrage.refus_hors_ancre(lien, reglages, ENTETE_REGISTRE)
    assert "--nouveau" in motif


def test_un_detour_qui_sort_de_la_bibliotheque_n_y_est_pas(tmp_path, biblio, reglages):
    dehors = _fichier(tmp_path / "travail", "essais.md", ENTETE_REGISTRE)
    detour = Path(f"{biblio}/Registres/../../travail/essais.md")
    assert not ancrage.dans_la_bibliotheque(detour, reglages)
    assert ancrage.refus_hors_ancre(detour, reglages, ENTETE_REGISTRE + "x\n") == []
    assert dehors.exists()


def test_les_racines_et_la_commande_se_reglent(tmp_path, biblio):
    ailleurs = tmp_path / "Livrables"
    chemin = _fichier(ailleurs, "l.md", ENTETE_LIVRABLE)
    reglages = {
        "chemins": {"empire": str(biblio)},
        "registres": {
            "ecriture_ancree": {
                "racines": [str(ailleurs)],
                "commande": "/opt/empire/bin/empire",
            }
        },
    }
    (motif,) = ancrage.refus_hors_ancre(chemin, reglages)
    assert "/opt/empire/bin/empire registre ecrire" in motif
    dedans = _fichier(biblio, "Registres/essais.md", ENTETE_REGISTRE)
    assert ancrage.refus_hors_ancre(dedans, reglages) == []
