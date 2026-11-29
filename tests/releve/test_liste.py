"""La liste cochée de la spécification J1 § 2, comme données, et son lien au code."""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.releve import liste
from empire_harnais.releve.procedure import OPERATIONS


def test_les_six_etapes_de_la_spec_dans_l_ordre():
    etapes = liste.charger_liste()
    assert [e.nom for e in etapes] == [
        "conditions", "point_de_retour", "mise_a_jour", "reprise", "retour_arriere",
        "profil_essai",
    ]  # fmt: skip
    assert [e.numero for e in etapes] == [1, 2, 3, 4, 5, 6]
    assert {e.commande for e in etapes} == {"appliquer", "defaire", "cloturer"}


def test_chaque_point_dit_qui_le_fait_et_sa_source():
    for etape in liste.charger_liste():
        for p in etape.points:
            assert p.fait_par in ("harnais", "pilote")
            assert p.texte.strip() and p.source.strip()


def test_chaque_point_du_harnais_a_son_operation_et_reciproquement():
    harnais = {
        p.id for e in liste.charger_liste() for p in e.points if p.fait_par == "harnais"
    }
    assert harnais == set(OPERATIONS)


def test_les_points_cles_de_la_spec_y_sont():
    ids = {p.id for e in liste.charger_liste() for p in e.points}
    attendus = {
        "autorisation", "sauvegarde", "commit_avant", "routines", "memoire", "commit_apres",
        "redemarrage", "essai_routines", "restaurer_commit", "routines_comme_avant",
        "suppression_essai",
    }  # fmt: skip
    assert attendus <= ids


@pytest.mark.parametrize(
    "fautif, attendu",
    [
        ({"etapes": [{"numero": 1, "nom": "x", "titre": "X", "commande": "appliquer",
                      "points": [{"id": "a", "texte": "t", "fait_par": "robot", "source": "s"}]}]},
         "fait_par"),
        ({"etapes": [{"numero": 1, "nom": "x", "titre": "X", "commande": "appliquer",
                      "points": [{"id": "a", "texte": "t", "fait_par": "pilote", "source": "s"},
                                 {"id": "a", "texte": "t", "fait_par": "pilote", "source": "s"}]}]},
         "en double"),
        ({"etapes": [{"numero": 1, "nom": "x", "titre": "X", "commande": "lancer", "points": []}]},
         "commande"),
        ({"etapes": [{"numero": 1, "nom": "x", "titre": "X", "commande": "appliquer",
                      "points": [{"id": "a", "texte": "", "fait_par": "pilote", "source": "s"}]}]},
         "texte"),
    ],
)  # fmt: skip
def test_une_liste_mal_formee_est_refusee_avec_son_motif(tmp_path, fautif, attendu):
    chemin = tmp_path / "liste.yaml"
    chemin.write_text(yaml.safe_dump(fautif, allow_unicode=True))
    with pytest.raises(liste.ListeInvalide, match=attendu):
        liste.charger_liste(chemin)


def test_la_liste_se_rend_cochee_en_texte():
    etapes = liste.charger_liste()
    texte = liste.en_texte(etapes, coches={"autorisation", "sauvegarde"})
    assert "[x] " in texte and "[ ] " in texte
    assert "1. Les conditions" in texte
    assert "(pilote)" in texte


def test_un_temoin_n_est_pas_coche_comme_fait():
    texte = liste.en_texte(liste.charger_liste(), coches={"autorisation"}, temoins={"redemarrage"})
    ligne = next(x for x in texte.splitlines() if "gateway restart relit" in x)
    assert ligne.strip().startswith("[t] ")
