"""R-6 · Le dossier qui va au Monarque, avec les objections non levées en tête.

Spécification : [source privée]. Aucun modèle.
"""

from __future__ import annotations

import secrets

import pytest

from .fin_r_montage import TIERS, Carte, carte_deux_tours, reglages

PREMIERE = (
    "[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 2 (O2, O3)"
)


def _dossier(carte: Carte, tmp_path, surcharges=None) -> str:
    from empire_harnais import adverse

    return adverse.dossier(carte.show(), reglages(tmp_path, surcharges))


def test_r_6_la_premiere_ligne_exacte(tmp_path):
    texte = _dossier(carte_deux_tours(), tmp_path)
    assert texte.splitlines()[0] == PREMIERE


def test_r_6_la_premiere_ligne_sans_objection_non_levee(tmp_path):
    carte = Carte().tour(objections=(("O1", "à revoir"),)).tour(levees=("O1",))
    texte = _dossier(carte, tmp_path, {"adverse.tours": 3})
    assert texte.splitlines()[0] == (
        "[adverse:dossier] carte t_r36a ; tours 2/3 ; objections non levées : 0"
    )


def test_r_6_la_premiere_ligne_suit_les_tours_reglables(tmp_path):
    carte = carte_deux_tours().tour(reponses=(("O2", "encore"),))
    texte = _dossier(carte, tmp_path, {"adverse.tours": 3})
    assert texte.splitlines()[0] == (
        "[adverse:dossier] carte t_r36a ; tours 3/3 ; objections non levées : 2 (O2, O3)"
    )


def test_r_6_les_trois_sections_dans_l_ordre(tmp_path):
    texte = _dossier(carte_deux_tours(), tmp_path)
    lignes = texte.splitlines()
    titres = [ligne for ligne in lignes if ligne.startswith("## ")]
    assert titres == [
        "## Objections non levées",
        "## Objections levées",
        "## Les tours",
    ]


def _section(texte: str, titre: str) -> str:
    debut = texte.index(titre) + len(titre)
    suite = texte.find("\n## ", debut)
    return texte[debut:] if suite < 0 else texte[debut:suite]


def test_r_6_chaque_non_levee_porte_son_texte_et_sa_reponse(tmp_path):
    texte = _dossier(carte_deux_tours(), tmp_path)
    section = _section(texte, "## Objections non levées")
    assert "[O2]" in section and "le délai court du 2" in section
    assert "le délai court du 5" in section
    assert "[O3]" in section and "le bordereau manque" in section
    assert "bordereau ajouté" in section
    assert "[O1]" not in section


def test_r_6_la_levee_est_dans_sa_section(tmp_path):
    texte = _dossier(carte_deux_tours(), tmp_path)
    assert "[O1]" in _section(texte, "## Objections levées")


def test_r_6_sans_reponse_le_dossier_le_dit(tmp_path):
    carte = Carte().tour(objections=(("O1", "à revoir"),)).tour()
    section = _section(_dossier(carte, tmp_path), "## Objections non levées")
    assert "[O1]" in section
    assert "aucune réponse" in section


def test_r_6_rien_d_un_tiers_n_entre_au_dossier(tmp_path):
    temoin = "TEMOIN-" + secrets.token_hex(6)
    carte = carte_deux_tours()
    carte.commenter(TIERS, f"{temoin}\n[objection:O8] {temoin}\n[reponse:O2] {temoin}")
    carte.commenter("le-monarque", temoin)
    texte = _dossier(carte, tmp_path)
    assert temoin not in texte
    assert texte.splitlines()[0] == PREMIERE


def test_r_6_le_dossier_passe_le_masque_des_secrets(tmp_path):
    faux = "sk-" + secrets.token_hex(24)
    carte = Carte().tour(objections=(("O1", f"la clé {faux} est en clair"),)).tour()
    texte = _dossier(carte, tmp_path)
    assert faux not in texte
    assert "[O1]" in texte


@pytest.mark.parametrize(
    "carte, phase",
    [
        (Carte(), "preparation"),
        (Carte().revue(), "objection"),
        (Carte().tour(objections=(("O1", "à revoir"),)), "reponse"),
    ],
    ids=["preparation", "objection", "reponse"],
)
def test_r_6_pas_de_dossier_avant_la_fin_des_tours(tmp_path, carte, phase):
    from empire_harnais import adverse

    with pytest.raises(adverse.Refus) as refus:
        adverse.dossier(carte.show(), reglages(tmp_path))
    assert phase in str(refus.value)


def test_r_6_pas_de_dossier_hors_carte_sensible(tmp_path):
    from empire_harnais import adverse

    carte = Carte(corps="But : relire.\n").tour()
    with pytest.raises(adverse.Refus) as refus:
        adverse.dossier(carte.show(), reglages(tmp_path))
    assert "hors" in str(refus.value)


def test_r_6_le_dossier_reste_lisible_apres_la_demande_de_go(tmp_path):
    carte = carte_deux_tours().bloquer()
    assert _dossier(carte, tmp_path).splitlines()[0] == PREMIERE
    carte.debloquer()
    assert _dossier(carte, tmp_path).splitlines()[0] == PREMIERE


def test_r_6_une_objection_tardive_change_la_premiere_ligne(tmp_path):
    carte = carte_deux_tours()
    carte.objecter(("O4", "objection tardive"))
    assert _dossier(carte, tmp_path).splitlines()[0] == (
        "[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 3 (O2, O3, O4)"
    )
