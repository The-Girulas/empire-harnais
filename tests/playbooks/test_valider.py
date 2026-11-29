"""valider-playbook : ses cinq refus (EX-073), un test par cas, et la forme du fichier."""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.playbooks import reglages as R
from empire_harnais.playbooks.profils import profils_connus
from empire_harnais.playbooks.valider import ErreurPlaybook, charger_playbook, valider

from .conftest import EXEMPLE, PROFILS, RACINE_DEPOT, RACINE_HERMES, modifie

# La source unique des portes du patron (module patron, A2).
CONTRATS_PATRON = RACINE_DEPOT / "src" / "empire_harnais" / "patron" / "contrats.yaml"


def test_le_playbook_de_base_est_accepte(base):
    assert valider(base, PROFILS) == []


@pytest.mark.skipif(
    not (RACINE_HERMES / "profiles").is_dir(), reason="pas d'installation Hermes"
)
def test_l_exemple_est_accepte_contre_les_profils_reels():
    assert valider(charger_playbook(EXEMPLE), profils_connus(RACINE_HERMES)) == []


# Cas 1 : un parent qui n'existe pas.
def test_cas1_parent_inexistant(base):
    pb = modifie(base, "faire", parents=["cadrage", "fantome"])
    assert valider(pb, PROFILS) == ["carte « faire » : parent « fantome » inexistant"]


# Cas 2 : un cycle.
def test_cas2_cycle(base):
    pb = modifie(base, "cadrage", parents=["revue"])
    assert valider(pb, PROFILS) == ["cycle : cadrage -> faire -> revue -> cadrage"]


def test_cas2_carte_parente_d_elle_meme(base):
    pb = modifie(base, "faire", parents=["faire"])
    assert valider(pb, PROFILS) == ["cycle : faire -> faire"]


# Cas 3 : une carte sans étape ou sans porte.
def test_cas3_carte_sans_etape(base):
    pb = modifie(base, "faire", etape=None)
    assert valider(pb, PROFILS) == ["carte « faire » : sans étape"]


def test_cas3_carte_sans_porte(base):
    pb = modifie(base, "faire", porte=None)
    assert valider(pb, PROFILS) == [
        "carte « faire » : sans porte (l'étape 9 a la porte P6)"
    ]


def test_cas3_porte_qui_ne_ferme_pas_l_etape(base):
    pb = modifie(base, "faire", porte="P7")
    assert valider(pb, PROFILS) == [
        "carte « faire » : porte P7 au lieu de P6 pour l'étape 9"
    ]


def test_cas3_etape_hors_du_patron(base):
    pb = modifie(base, "faire", etape=13)
    assert valider(pb, PROFILS) == [
        "carte « faire » : étape 13 hors du patron (1 à 12)"
    ]


def test_les_etapes_3_et_4_n_ont_pas_de_porte(base):
    pb = modifie(base, "faire", etape=3, porte=None)
    assert valider(pb, PROFILS) == []


def test_la_table_des_portes_suit_celle_du_patron():
    """portes_par_etape recopie la table du patron : les deux ne doivent pas diverger."""
    patron = yaml.safe_load(CONTRATS_PATRON.read_text(encoding="utf-8"))
    par_etape = {e["numero"]: e["porte"] for e in patron["etapes"] if e["porte"]}
    par_porte = {p["etape"]: p["id"] for p in patron["portes"]}
    defauts = {int(e): p for e, p in R.lire(None, "portes_par_etape").items()}
    assert defauts == par_etape
    assert defauts == par_porte


# Cas 4 : un acte irréversible sans la porte du Monarque.
def test_cas4_etape_irreversible_sans_monarque(base):
    pb = modifie(base, "remise", monarque=None)
    attendu = "carte « remise » : acte irréversible sans porte du Monarque (monarque: true attendu)"
    assert valider(pb, PROFILS) == [attendu]


def test_cas4_acte_declare_irreversible_sans_monarque(base):
    pb = modifie(base, "faire", irreversible=True)
    attendu = "carte « faire » : acte irréversible sans porte du Monarque (monarque: true attendu)"
    assert valider(pb, PROFILS) == [attendu]


def test_cas4_irreversible_false_n_efface_pas_l_etape(base):
    pb = modifie(base, "remise", monarque=None, irreversible=False)
    assert len(valider(pb, PROFILS)) == 1


def test_cas4_le_reglage_des_etapes_irreversibles_change_le_comportement(base):
    pb = modifie(base, "remise", monarque=None)
    reglages = {"playbooks": {"etapes_irreversibles": []}}
    assert valider(pb, PROFILS, reglages) == []


# Cas 5 : un assignee qui n'est pas un profil existant.
def test_cas5_assignee_inconnu(base):
    pb = modifie(base, "revue", assignee="inconnu")
    assert valider(pb, PROFILS) == [
        "carte « revue » : assignee « inconnu » n'est pas un profil existant"
    ]


def test_cas5_carte_sans_assignee(base):
    pb = modifie(base, "revue", assignee=None)
    assert valider(pb, PROFILS) == ["carte « revue » : sans assignee"]


def test_cas5_pilote_inconnu(base):
    pb = {**base, "pilote": "absent"}
    assert valider(pb, PROFILS) == ["pilote « absent » n'est pas un profil existant"]


def test_cas5_nom_normalise_comme_hermes(base):
    pb = modifie(base, "revue", assignee="Controleur")
    assert valider(pb, PROFILS) == []


def test_les_cinq_cas_ensemble_donnent_cinq_lignes(base):
    pb = modifie(base, "faire", parents=["cadrage", "fantome"])
    pb = modifie(pb, "cadrage", parents=["revue"], porte=None)
    pb = modifie(pb, "remise", monarque=None)
    pb = modifie(pb, "revue", assignee="inconnu")
    manques = valider(pb, PROFILS)
    assert manques == [
        "carte « faire » : parent « fantome » inexistant",
        "cycle : cadrage -> faire -> revue -> cadrage",
        "carte « cadrage » : sans porte (l'étape 2 a la porte P1)",
        "carte « remise » : acte irréversible sans porte du Monarque (monarque: true attendu)",
        "carte « revue » : assignee « inconnu » n'est pas un profil existant",
    ]


# La forme du fichier.
def test_champ_de_carte_inconnu(base):
    pb = modifie(base, "faire", parent=["cadrage"])
    assert valider(pb, PROFILS) == ["carte « faire » : champ inconnu « parent »"]


def test_champ_de_playbook_inconnu(base):
    pb = {**base, "etapes": 12}
    assert valider(pb, PROFILS) == ["playbook : champ inconnu « etapes »"]


def test_identifiant_en_double(base):
    pb = {**base, "cartes": [*base["cartes"], dict(base["cartes"][0])]}
    assert valider(pb, PROFILS) == ["carte « cadrage » : identifiant en double"]


def test_sans_nom_ni_version_ni_carte():
    assert valider({}, PROFILS) == [
        "playbook : « playbook » absent ou invalide (lettres minuscules, chiffres, - et _)",
        "playbook : « version » doit être un entier supérieur ou égal à 1",
        "playbook : aucune carte",
    ]


def test_niveau_inconnu(base):
    pb = {**base, "niveau": "geant"}
    assert valider(pb, PROFILS) == [
        "playbook : niveau « geant » inconnu (eclair, quete, operation, campagne)"
    ]


def test_parametre_non_declare(base):
    pb = modifie(base, "cadrage", titre="Cadrer {annee}")
    assert valider(pb, PROFILS) == [
        "carte « cadrage » : paramètre « annee » non déclaré"
    ]


def test_provider_sans_modele(base):
    pb = modifie(base, "faire", provider="un-fournisseur")
    assert valider(pb, PROFILS) == ["carte « faire » : « provider » exige « modele »"]


def test_duree_max_mal_formee(base):
    pb = modifie(base, "faire", duree_max="deux heures")
    assert valider(pb, PROFILS) == [
        "carte « faire » : duree_max « deux heures » mal formée (300, 30s, 5m, 2h, 1d)"
    ]


def test_dossier_relatif(base):
    pb = modifie(base, "faire", dossier="travail/ici")
    assert valider(pb, PROFILS) == [
        "carte « faire » : dossier « travail/ici » doit être absolu"
    ]


@pytest.mark.parametrize("dossier", ["~{periode}/x", "~inconnu-de-ce-mac/x"])
def test_dossier_dont_la_maison_est_introuvable(base, dossier):
    # Path.expanduser lève RuntimeError sur un « ~nom » inconnu : refus nommé, pas de trace.
    pb = modifie(base, "faire", dossier=dossier)
    assert valider(pb, PROFILS) == [
        f"carte « faire » : dossier « {dossier} » doit être absolu"
    ]


def test_dossier_qui_remonte(base):
    pb = modifie(base, "faire", dossier="/base/../etc")
    assert valider(pb, PROFILS) == [
        "carte « faire » : dossier « /base/../etc » ne doit pas contenir « .. »"
    ]


def test_valeur_qui_commence_par_un_tiret(base):
    pb = modifie(base, "faire", titre="-p default")
    assert valider(pb, PROFILS) == [
        "carte « faire » : titre ne doit pas commencer par un tiret"
    ]


def test_branche_vers_une_carte_inexistante(base):
    pb = {**base, "branches": [{"si": "un refus", "ajouter": ["absente"]}]}
    assert valider(pb, PROFILS) == [
        "branche « un refus » : carte « absente » inexistante"
    ]


def test_carte_de_base_qui_depend_d_une_branche(base):
    pb = {**base, "branches": [{"si": "un refus", "ajouter": ["revue"]}]}
    assert valider(pb, PROFILS) == [
        "carte « remise » : parent « revue » n'existe que dans une branche"
    ]


def test_charger_un_fichier_qui_n_est_pas_un_playbook(tmp_path):
    f = tmp_path / "liste.yaml"
    f.write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ErreurPlaybook):
        charger_playbook(f)


def test_charger_un_yaml_casse(tmp_path):
    f = tmp_path / "casse.yaml"
    f.write_text("playbook: [\n", encoding="utf-8")
    with pytest.raises(ErreurPlaybook):
        charger_playbook(f)
