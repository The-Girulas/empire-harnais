"""Les réglages de l'observateur : au schéma (règle 13), lus par le chargeur, dérivés des chemins."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.observateur import reglages as R

from .conftest import charger, ecrire_reglages


def test_les_defauts_du_module_passent_le_schema(reglages):
    assert R.stale_max(reglages) == 2
    assert R.redacteur(reglages) == "default"
    assert R.delai_commande_s(reglages) > 0
    assert R.commande_hermes(reglages)[-1].endswith("hermes-agent")


def test_le_registre_par_defaut_vit_sous_chemins_empire(reglages):
    attendu = Path(reglages["chemins"]["empire"]) / "Registres" / "problemes.md"
    assert R.registre_problemes(reglages) == attendu


def test_un_registre_regle_l_emporte(tmp_path, harnais):
    autre = tmp_path / "autre.md"
    reglages = charger(
        ecrire_reglages(tmp_path, registre_problemes=str(autre)), harnais
    )
    assert R.registre_problemes(reglages) == autre


def test_l_etat_par_defaut_est_hors_du_vault(tmp_path, harnais, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg"))
    chemin = ecrire_reglages(tmp_path)
    donnees = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    del donnees["observateur"]["etat"]
    chemin.write_text(yaml.safe_dump(donnees), encoding="utf-8")
    reglages = charger(chemin, harnais)
    attendu = tmp_path / "xdg" / "empire-harnais" / "observateur"
    assert R.dossier_etat(reglages) == attendu


def test_le_seuil_vient_du_fichier_de_l_utilisateur(tmp_path, harnais):
    reglages = charger(ecrire_reglages(tmp_path, stale_max=5), harnais)
    assert R.stale_max(reglages) == 5


def test_une_commande_hermes_vide_est_refusee_et_nommee(tmp_path, harnais):
    """Vide, la commande lancée serait « kanban … ». Depuis S1, le schéma la refuse au
    chargement (`minItems: 1` sur la clé du socle `commandes.hermes`, docs/INTERFACES.md, § 2) ;
    la lecture du réglage la refuse encore si des réglages partiels, jamais validés, la portent."""
    fichier = ecrire_reglages(tmp_path, commande=[])
    res = config.charger_detail(fichier, dossier_modules=harnais / "empire_harnais")
    (erreur,) = res.erreurs
    assert erreur.chemin == "commandes.hermes" and erreur.valeur == []
    assert erreur.attendu == "au moins un élément"
    with pytest.raises(config.ReglagesInvalides) as refus:
        R.commande_hermes(res.reglages)
    (erreur,) = refus.value.erreurs
    assert erreur.chemin == "commandes.hermes" and erreur.valeur == []


def test_min_items_au_schema_des_que_le_socle_le_comprend():
    """Le socle comprend `minItems` (S1, config_schema.MOTS_DU_SCHEMA) : il est posé sur la
    clé du socle `commandes.hermes`, celle qu'I2 a mise à la place de `observateur.commande_hermes`."""
    assert "minItems" in config.MOTS_DU_SCHEMA
    commande = config.lire_schema()["properties"]["commandes"]["properties"]["hermes"]
    assert commande.get("minItems") == 1


@pytest.mark.parametrize(
    ("texte", "chemin"),
    [
        ("observateur:\n  stale_max: 0\n", "observateur.stale_max"),
        ("observateur:\n  stale_max: deux\n", "observateur.stale_max"),
        ("observateur:\n  redacteur: Default\n", "observateur.redacteur"),
        ("observateur:\n  delai_commande_s: 0\n", "observateur.delai_commande_s"),
        ("commandes:\n  hermes: hermes\n", "commandes.hermes"),
        ("commandes:\n  hermes: []\n", "commandes.hermes"),
        ("observateur:\n  cle_inconnue: 1\n", "observateur.cle_inconnue"),
    ],
)
def test_une_valeur_hors_domaine_est_refusee_et_nommee(
    tmp_path, harnais, texte, chemin
):
    fichier = tmp_path / "u.yaml"
    fichier.write_text(texte, encoding="utf-8")
    res = config.charger_detail(fichier, dossier_modules=harnais / "empire_harnais")
    assert [e.chemin for e in res.erreurs] == [chemin]
