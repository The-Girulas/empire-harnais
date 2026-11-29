"""A3-2 · Les règles de passage : un test par séquence, S1 à S7, avec les valeurs de l'exemple
(`empire.yaml:191-197`), et l'alinéa de `vers_reduit`.

Interface : `passer(lots, reglages, depart=None) -> list[str]` rend l'état après chaque lot.
Un lot vaut "accepte" ou "refuse" ; un état vaut "normal", "renforce", "reduit" ou "arret".
`depart` à None : l'état de départ est `controle.intensite_initiale_general`.
`etat(chemin_historique, general, reglages) -> str` relit l'état d'un général (A3-2, historique).
"""

from __future__ import annotations

from .aides import avec

A, R = "accepte", "refuse"


def test_a3_2_s1_un_general_neuf_est_en_renforce(controle, reglages, tmp_path):
    """A3-2, S1 : un général sans historique part de `controle.intensite_initiale_general`."""
    assert controle.etat(tmp_path / "historique.jsonl", "neuf", reglages) == "renforce"
    assert controle.passer([A], reglages) == ["renforce"]


def test_a3_2_s2_depuis_renforce_cinq_acceptations_donnent_normal(controle, reglages):
    """A3-2, S2 : depuis renforcé, A A A A A donne normal au cinquième lot."""
    etats = controle.passer([A, A, A, A, A], reglages, depart="renforce")
    assert etats == ["renforce", "renforce", "renforce", "renforce", "normal"]


def test_a3_2_s3_depuis_normal_deux_refus_sur_cinq_donnent_renforce(controle, reglages):
    """A3-2, S3 : depuis normal, A R A A R donne renforcé au cinquième."""
    etats = controle.passer([A, R, A, A, R], reglages, depart="normal")
    assert etats == ["normal", "normal", "normal", "normal", "renforce"]


def test_a3_2_s4_deux_refus_hors_de_la_fenetre_restent_normal(controle, reglages):
    """A3-2, S4 : depuis normal, R A A A A A R reste normal au septième."""
    etats = controle.passer([R, A, A, A, A, A, R], reglages, depart="normal")
    assert etats == ["normal"] * 7


def test_a3_2_s5_cinq_refus_en_renforce_donnent_l_arret(controle, reglages):
    """A3-2, S5 : depuis renforcé, R A R A R A R A R donne l'arrêt au neuvième (refus de suite
    ou non)."""
    etats = controle.passer([R, A, R, A, R, A, R, A, R], reglages, depart="renforce")
    assert etats[:8] == ["renforce"] * 8
    assert etats[8] == "arret"


def test_a3_2_s6_l_arret_ne_se_quitte_par_aucune_sequence(controle, reglages):
    """A3-2, S6 : depuis l'arrêt, A A A A A reste à l'arrêt."""
    assert controle.passer([A] * 5, reglages, depart="arret") == ["arret"] * 5
    assert controle.passer([R, A, R, A] * 5, reglages, depart="arret") == ["arret"] * 20


def test_a3_2_s7_vers_reduit_nul_jamais_reduit(controle, reglages):
    """A3-2, S7 : depuis normal, vingt A restent normal (`vers_reduit` nul)."""
    assert reglages["controle"]["passage"]["vers_reduit"] is None
    assert controle.passer([A] * 20, reglages, depart="normal") == ["normal"] * 20


def test_a3_2_vers_reduit_non_nul_donne_reduit_puis_normal(controle, reglages):
    """A3-2 : `vers_reduit` non nul, de normal à réduit après `vers_reduit.acceptations`
    acceptés de suite, et de réduit à normal après `reduit_vers_normal.refus` refusés."""
    r = avec(reglages, "controle.passage.vers_reduit", {"acceptations": 3})
    assert controle.passer([A, A, A, R], r, depart="normal") == [
        "normal", "normal", "reduit", "normal"]  # fmt: skip
    r2 = avec(r, "controle.passage.reduit_vers_normal", {"refus": 2})
    assert controle.passer([A, A, A, R, R], r2, depart="normal") == [
        "normal", "normal", "reduit", "reduit", "normal"]  # fmt: skip


def test_a3_2_vers_reduit_compte_les_acceptations_de_suite(controle, reglages):
    """A3-2 : une acceptation coupée par un refus ne compte pas vers réduit."""
    r = avec(reglages, "controle.passage.vers_reduit", {"acceptations": 3})
    assert controle.passer([A, A, R, A, A], r, depart="normal") == ["normal"] * 5
