"""Essais du soldat de C11 : deux choix de mise en oeuvre que les tests de l'auteur ne jugent pas.

Spécification : `[source privée]`. Montage : `montage_c11`.
"""

from __future__ import annotations

import json
import os

import pytest

from .montage_c11 import Essai, crochet_module, joint

DATE = "15/12/2026"


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def test_c11_soldat_un_fichier_en_panne_ne_prive_pas_les_autres(essai, monkeypatch):
    """Un patch V4A de deux fichiers : le diagnostic lève sur le premier, le second garde son
    avis (C11-3 : la panne laisse passer ; C11-9 : un avis par fichier)."""
    from empire_harnais.diagnostics import juriste

    vrai = juriste.diagnostiquer

    def leve_sur_a(chemin, texte, index):
        if os.path.basename(chemin) == "A.md":
            raise RuntimeError("diagnostic en panne d'essai")
        return vrai(chemin, texte, index)

    monkeypatch.setattr(juriste, "diagnostiquer", leve_sur_a)
    a = essai.ecrire(essai.juridique / "Affaire" / "A.md", "# A\n")
    b = essai.ecrire(essai.juridique / "Affaire" / "B.md", "# B\n")
    texte_patch = (
        "*** Begin Patch\n"
        f"*** Update File: {a}\n@@\n # A\n+Échéance : {DATE}.\n"
        f"*** Update File: {b}\n@@\n # B\n+Échéance : {DATE}.\n"
        "*** End Patch\n"
    )
    h = essai.brancher("juriste")

    def faire():
        a.write_text(f"# A\nÉchéance : {DATE}.\n", encoding="utf-8")
        b.write_text(f"# B\nÉchéance : {DATE}.\n", encoding="utf-8")

    resultat = json.dumps({"success": True, "files_modified": [str(a), str(b)]})
    texte = joint(
        h.appeler(
            "patch", {"mode": "patch", "patch": texte_patch}, faire, resultat=resultat
        )
    )
    assert texte == essai.attendu("juriste", b, "# B\n", racine=essai.juridique)
    assert str(a.resolve()) not in texte


def test_c11_soldat_une_piece_lourde_se_juge_sur_son_nom(essai):
    """OCTETS_MAX borne la lecture (C11-6) : une pièce du Juriste n'est jamais lue, sa taille
    n'y change rien. Un scan mal nommé plus gros que la borne a son avis, sans être ouvert."""
    borne = crochet_module().OCTETS_MAX
    piece = essai.juridique / "Affaire" / "PIECES" / "scan du contrat.pdf"
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(piece, "x" * (borne + 1))
    texte = joint(issue)
    assert texte is not None and "piece_hors_format" in texte
    assert os.path.realpath(piece) not in issue.ouverts
    assert texte == essai.attendu("juriste", piece, None, racine=essai.juridique)
