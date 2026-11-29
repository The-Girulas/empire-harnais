"""Le chargeur : défauts des modules, puis fichier de l'utilisateur qui gagne, puis validation."""

from __future__ import annotations

import pytest

from empire_harnais import config
from empire_harnais.config import ReglagesInvalides, charger, charger_detail, valeur


def test_le_fichier_de_l_utilisateur_gagne_sur_le_defaut_d_un_module(ecrire, modules):
    ecrire(
        "modules/patron/defauts.yaml", "patron:\n  boucle_max_tours: 3\n  etapes: 12\n"
    )
    sans = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    avec = charger_detail(
        ecrire("u.yaml", "patron:\n  boucle_max_tours: 5\n"), dossier_modules=modules
    )
    assert sans.erreurs == [] and avec.erreurs == []
    assert valeur(sans.reglages, "patron.boucle_max_tours") == 3
    assert valeur(avec.reglages, "patron.boucle_max_tours") == 5
    # la fusion est profonde : la clé voisine du module reste
    assert valeur(avec.reglages, "patron.etapes") == 12
    assert avec.origine("patron.boucle_max_tours") == "fichier utilisateur"
    assert avec.origine("patron.etapes") == "défaut du module patron"


def test_les_listes_sont_remplacees_pas_ajoutees(ecrire, modules):
    ecrire(
        "modules/garde/defauts.yaml",
        "garde:\n  profils_en_service: [default, chasseur]\n",
    )
    res = charger_detail(
        ecrire("u.yaml", "garde:\n  profils_en_service: [juriste]\n"),
        dossier_modules=modules,
    )
    assert valeur(res.reglages, "garde.profils_en_service") == ["juriste"]


def test_un_null_de_l_utilisateur_l_emporte(ecrire, modules):
    ecrire("modules/patron/defauts.yaml", "patron:\n  boucle_max_tours: 3\n")
    res = charger_detail(
        ecrire("u.yaml", "organisation:\n  plafond_agents: null\n"),
        dossier_modules=modules,
    )
    assert (
        res.erreurs == []
        and valeur(res.reglages, "organisation.plafond_agents") is None
    )


def test_fichier_vide_rend_le_socle_et_derive_le_flux(ecrire, modules):
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert res.erreurs == []
    assert valeur(res.reglages, "chemins.empire") == "~/empire/Bibliotheque"
    assert valeur(res.reglages, "chemins.flux") == "~/empire/Bibliotheque/Flux"
    res2 = charger_detail(
        ecrire("u.yaml", "chemins:\n  empire: /srv/empire/\n"), dossier_modules=modules
    )
    assert valeur(res2.reglages, "chemins.flux") == "/srv/empire/Flux"
    assert res2.origine("chemins.flux") == "dérivé de chemins.empire"


def test_trois_fautes_trois_lignes_nommees(modules):
    from .conftest import DONNEES

    res = charger_detail(DONNEES / "fautif.yaml", dossier_modules=modules)
    assert len(res.erreurs) == 3
    lignes = {e.chemin: e.ligne() for e in res.erreurs}
    assert set(lignes) == {
        "patron.boucle_max_tours",
        "controle.intensite_initiale_general",
        "budget.plafond_secret",
    }
    assert "entier" in lignes["patron.boucle_max_tours"]
    assert "parmi" in lignes["controle.intensite_initiale_general"]
    assert "clé inconnue" in lignes["budget.plafond_secret"]
    assert all("(fichier utilisateur)" in ligne for ligne in lignes.values())


def test_charger_leve_avec_les_lignes(ecrire, monkeypatch):
    chemin = ecrire("u.yaml", "patron:\n  boucle_max_tours: trois\n")
    with pytest.raises(ReglagesInvalides) as exc:
        charger(chemin)
    assert [e.chemin for e in exc.value.erreurs] == ["patron.boucle_max_tours"]
    assert "patron.boucle_max_tours" in str(exc.value)


def test_cle_dupliquee_refusee_avec_sa_ligne(ecrire, modules):
    res = charger_detail(
        ecrire("u.yaml", "budget:\n  avertissement: 0.9\n  avertissement: 0.5\n"),
        dossier_modules=modules,
    )
    assert len(res.erreurs) == 1
    assert (
        "budget.avertissement" in res.erreurs[0].ligne()
        or "avertissement" in res.erreurs[0].ligne()
    )
    assert "ligne 3" in res.erreurs[0].ligne()


def test_yaml_illisible_refuse(ecrire, modules):
    res = charger_detail(ecrire("u.yaml", "patron: [1, 2\n"), dossier_modules=modules)
    assert len(res.erreurs) == 1 and "YAML illisible" in res.erreurs[0].ligne()


def test_racine_qui_n_est_pas_une_table_refusee(ecrire, modules):
    res = charger_detail(ecrire("u.yaml", "- a\n- b\n"), dossier_modules=modules)
    assert len(res.erreurs) == 1 and "table" in res.erreurs[0].attendu


def test_un_module_ne_pose_que_sa_cle_racine(ecrire, modules):
    ecrire(
        "modules/garde/defauts.yaml",
        "garde:\n  profils_en_service: [default]\npatron:\n  boucle_max_tours: 9\n",
    )
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert len(res.erreurs) == 1
    assert res.erreurs[0].chemin == "patron" and "garde" in res.erreurs[0].ligne()


def test_cle_d_un_module_absente_du_schema_refusee_et_nommee(ecrire, modules):
    """Plus aucune clé inférée (INTERFACES § 2) : un module qui pose une clé que le schéma
    ne déclare pas est refusé, avec son module pour origine, au lieu d'être typé en silence."""
    ecrire(
        "modules/garde/defauts.yaml",
        "garde:\n  profils_en_service: [default]\n  delai_inconnu_s: 30\n",
    )
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert [(e.chemin, e.origine) for e in res.erreurs] == [
        ("garde.delai_inconnu_s", "défaut du module garde")
    ]
    assert "clé inconnue" in res.erreurs[0].attendu


def test_module_neuf_sans_section_au_schema_refuse(ecrire, modules):
    ecrire("modules/neuf/defauts.yaml", "neuf:\n  seuil: 2\n")
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert [(e.chemin, e.origine) for e in res.erreurs] == [
        ("neuf", "défaut du module neuf")
    ]


def test_le_resultat_ne_porte_plus_de_notes_d_inference(ecrire):
    res = charger_detail(ecrire("vide.yaml", ""))
    assert res.erreurs == []
    assert not hasattr(res, "notes")


def test_defaut_de_module_hors_domaine_nomme_son_module(ecrire, modules):
    ecrire("modules/garde/defauts.yaml", "garde:\n  profils_en_service: default\n")
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert (
        len(res.erreurs) == 1 and "(défaut du module garde)" in res.erreurs[0].ligne()
    )


def test_fichier_explicite_absent_leve(tmp_path):
    with pytest.raises(FileNotFoundError):
        charger_detail(tmp_path / "absent.yaml")


def test_sans_fichier_utilisateur_les_defauts_seuls(modules):
    res = charger_detail(None, dossier_modules=modules)
    assert res.fichier is None and res.erreurs == []


def test_charger_sans_fichier_aux_lieux_par_defaut_rend_les_defauts():
    """Règle 3 du chargeur (INTERFACES § 2) : ni $EMPIRE_CONFIG, ni ./empire.yaml, ni
    ~/.config/empire/empire.yaml (HOME et dossier courant isolés par conftest)."""
    reglages = charger()
    assert valeur(reglages, "chemins.empire") == "~/empire/Bibliotheque"
    assert valeur(reglages, "boards.production") == ["default"]
    assert valeur(reglages, "garde.profils_en_service")  # défaut d'un module réel


def test_charger_un_fichier_nomme_absent_leve(tmp_path, monkeypatch):
    with pytest.raises(FileNotFoundError):
        charger(tmp_path / "absent.yaml")
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "absent.yaml"))
    with pytest.raises(FileNotFoundError):
        charger()


def test_boards_production_est_une_cle_du_socle(ecrire, modules):
    res = charger_detail(ecrire("vide.yaml", ""), dossier_modules=modules)
    assert valeur(res.reglages, "boards.production") == ["default"]
    assert res.origine("boards.production") == "socle"
    autre = charger_detail(
        ecrire("u.yaml", "boards:\n  production: [default, prod]\n"),
        dossier_modules=modules,
    )
    assert valeur(autre.reglages, "boards.production") == ["default", "prod"]
    assert autre.origine("boards.production") == "fichier utilisateur"


@pytest.mark.parametrize("module", ["garde", "playbooks"])
def test_l_ancien_doublon_boards_production_est_retire(module, ecrire):
    modules, _ = config.defauts_modules()
    assert "boards_production" not in modules[module][module]
    res = charger_detail(
        ecrire("u.yaml", f"{module}:\n  boards_production: [default]\n")
    )
    assert [e.chemin for e in res.erreurs] == [f"{module}.boards_production"]


def test_variable_d_environnement_explicite(ecrire, modules, monkeypatch):
    monkeypatch.setenv(
        "EMPIRE_CONFIG", str(ecrire("env.yaml", "monarque: Quelqu'un\n"))
    )
    assert (
        valeur(charger_detail(None, dossier_modules=modules).reglages, "monarque")
        == "Quelqu'un"
    )
    monkeypatch.setenv("EMPIRE_CONFIG", "/chemin/qui/n/existe/pas.yaml")
    with pytest.raises(FileNotFoundError):
        charger_detail(None, dossier_modules=modules)


def test_charger_ne_modifie_pas_le_socle(ecrire):
    avant = config.SOCLE["chemins"]["empire"]
    charger(ecrire("u.yaml", "chemins:\n  empire: /ailleurs\n"))
    assert config.SOCLE["chemins"]["empire"] == avant


def test_chemin_developpe_le_tilde(ecrire, tmp_path):
    reglages = charger(ecrire("vide.yaml", ""))
    assert str(config.chemin_reglage(reglages, "chemins.empire")).startswith(
        str(tmp_path / "maison")
    )
