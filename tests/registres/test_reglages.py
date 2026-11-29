"""Les réglages des registres : défauts du module, fusion par le chargeur de A1, l'utilisateur gagne."""

from __future__ import annotations

import yaml

from empire_harnais import config
from empire_harnais.registres import reglages


def test_les_defauts_du_module_passent_le_chargeur(tmp_path):
    vide = tmp_path / "empire.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    resultat = config.charger_detail(vide)
    assert [
        e.ligne() for e in resultat.erreurs if e.chemin.startswith("registres")
    ] == []
    assert config.valeur(resultat.reglages, "registres.probleme.fermeurs") == [
        "default"
    ]


def test_la_valeur_de_l_utilisateur_l_emporte(tmp_path):
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(
        yaml.safe_dump({"registres": {"probleme": {"fermeurs": ["dupont"]}}}),
        encoding="utf-8",
    )
    charges = reglages.charger(fichier)
    assert reglages.lire(charges, "registres.probleme.fermeurs") == ["dupont"]
    # Une table partielle ne fait pas disparaître les autres clés du module.
    assert reglages.lire(charges, "registres.probleme.statut_clos") == "close"


def test_sans_reglages_les_defauts_du_module():
    assert reglages.lire({}, "registres.relectures") == [
        "quotidienne",
        "hebdomadaire",
        "fin-d-etape",
        "jalon",
    ]
    assert reglages.lire(None, "registres.probleme.boucle_double") is True


def test_une_table_partielle_se_fusionne_sur_le_defaut():
    partiel = {"registres": {"probleme": {"fermeurs": ["dupont"]}}}
    probleme = reglages.lire(partiel, "registres.probleme")
    assert probleme["fermeurs"] == ["dupont"] and probleme["statut_clos"] == "close"
