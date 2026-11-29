"""A7-4 : les skills rendus et épinglés à la relève de default.

Critères : [source privée]. La SOUL factice cite,
sous la forme « - `nom` : rôle » (arbitrage A1), les quatre skills de l'Empire et `deep-research`
(archivé au relevé figé) ; la routine gardée 5746af08dbf3 cite `obsidian-dashboards` (archivé) ;
l'entrée « ajouter » d'A3 cite `grille-controle` (archivé) ; `github` et `empire-dashboards` sont
archivés et cités par personne ; la routine supprimée a0c744c3f4c9 cite `skill-agenda`, absent.
"""

from __future__ import annotations

import pytest

from empire_harnais.releve.procedure import appliquer, defaire, preparer

from .donnees_j2 import fabrique as f


@pytest.fixture
def m(tmp_path, ecrire_config, hermes):
    return f.monde(tmp_path, ecrire_config, hermes)


def _plan(m):
    r = preparer("default", m.source, m.reglages, releve=m.fige)
    assert r.code == 0, r.lignes
    return r.lignes


def test_a7_4_la_releve_ne_rend_que_les_skills_cites_et_archives(m):
    """A7-4 : la liste rendue est exactement l'union des citations archivées (SOUL, routines
    gardées, entrées « ajouter ») ; un skill archivé non cité n'y est pas ; chaque rendu par
    hermes -p default curator restore <skill>."""
    lignes = _plan(m)
    rendus = f.curator(lignes, "restore")
    assert sorted(set(rendus)) == sorted(f.RENDUS)
    assert len(rendus) == len(set(rendus))
    for nom in f.ARCHIVES_NON_CITES:
        assert nom not in rendus, nom


def test_a7_4_les_skills_de_l_empire_sont_epingles_apres_la_pose(m):
    """A7-4 : hermes -p default curator pin <skill> pour chaque skill de l'Empire posé, après la
    pose des fichiers ; les restaurations d'abord, puis les épingles."""
    lignes = _plan(m)
    epingles = f.curator(lignes, "pin")
    assert sorted(set(epingles)) == sorted(f.SKILLS_EMPIRE)
    poses = f.index_de(lignes, "] pose ")
    restaurations = [
        i for i, x in enumerate(lignes) if f._CURATOR.search(x) and "restore" in x
    ]
    pins = [i for i, x in enumerate(lignes) if f._CURATOR.search(x) and " pin " in x]
    assert poses and restaurations and pins
    assert max(poses) < min(restaurations + pins)
    assert max(restaurations) < min(pins)


def test_a7_4_le_retour_desepingle_et_rearchive(m, autoriser):
    """A7-4 : le retour arrière porte curator unpin pour chaque épingle et curator archive pour
    chaque skill rendu."""
    rp = preparer("default", m.source, m.reglages, executer=True, releve=m.fige)
    assert rp.code == 0, rp.lignes
    autoriser(rp.donnees["cibles_requises"], fiche="C3-essai-default")
    ra = appliquer("default", m.reglages, executer=True, redemarrer=False)
    assert ra.code == 0, ra.lignes
    for nom in f.RENDUS:
        assert ["-p", "default", "curator", "restore", nom] in f.appels(m.tmp), nom
    rd = defaire("default", m.reglages, redemarrer=False)
    assert rd.code == 0, rd.lignes
    assert sorted(set(f.curator(rd.lignes, "unpin"))) == sorted(f.SKILLS_EMPIRE)
    assert sorted(set(f.curator(rd.lignes, "archive"))) == sorted(f.RENDUS)


def test_a7_4_un_skill_cite_ni_actif_ni_archive_est_un_manque(m):
    """A7-4 : un skill cité par la SOUL, ni actif ni archivé au relevé : code 1, le nom dit."""
    (m.source / "SOUL.md").write_text(
        f.SOUL_FACTICE + "- `introuvable-essai` : un skill qui n'existe nulle part\n"
    )
    r = preparer("default", m.source, m.reglages, releve=m.fige)
    assert r.code == 1
    assert any("introuvable-essai" in x for x in r.lignes), r.lignes
