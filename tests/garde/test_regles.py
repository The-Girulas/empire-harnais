"""Les refus et acceptations du contrat A4, jugés par `verifier` sur des chemins réels."""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pytest

from empire_harnais.garde.regles import Action, verifier, verifier_carte


def codes(verdict) -> list[str]:
    return [m.code for m in verdict.motifs]


# Les refus : profil en service, racine, LaunchAgent, crontab.


def test_refuse_ecriture_dans_un_profil_en_service(hermes: Path, reglages: dict):
    v = verifier(
        Action("ecriture", chemin=str(hermes / "profiles/juriste/SOUL.md")), reglages
    )
    assert not v.accepte
    assert codes(v) == ["profil_en_service"]
    assert v.motifs[0].cible == "profil:juriste"
    assert "relève ou une fiche C2" in v.motifs[0].message


def test_refuse_ecriture_dans_le_dossier_de_default_a_la_racine(
    hermes: Path, reglages: dict
):
    v = verifier(Action("ecriture", chemin=str(hermes / "SOUL.md")), reglages)
    assert codes(v) == ["profil_en_service"]
    assert v.motifs[0].cible == "profil:default"


def test_refuse_la_configuration_racine(hermes: Path, reglages: dict):
    v = verifier(Action("ecriture", chemin=str(hermes / "config.yaml")), reglages)
    assert codes(v) == ["config_racine"]


def test_la_casse_ne_contourne_pas_le_garde(hermes: Path, reglages: dict):
    chemin = str(hermes / "CONFIG.YAML")
    assert codes(verifier(Action("ecriture", chemin=chemin), reglages)) == [
        "config_racine"
    ]


def test_refuse_un_launchagent(reglages: dict):
    plist = os.path.expanduser("~/Library/LaunchAgents/ai.hermes.gateway.plist")
    v = verifier(Action("ecriture", chemin=plist), reglages)
    assert codes(v) == ["services_demarrage"]


def test_refuse_la_crontab(reglages: dict):
    assert codes(verifier(Action("crontab", detail="crontab -e"), reglages)) == [
        "crontab"
    ]
    assert codes(
        verifier(Action("ecriture", chemin="/var/at/tabs/amadeus"), reglages)
    ) == ["crontab"]


def test_refuse_un_dossier_parent_d_une_zone_protegee(hermes: Path, reglages: dict):
    v = verifier(Action("ecriture", chemin=str(hermes / "profiles")), reglages)
    assert codes(v) == ["ancetre_protege"]


def test_refuse_d_ecrire_une_autorisation(autorisations: Path, reglages: dict):
    v = verifier(Action("ecriture", chemin=str(autorisations / "c2.yaml")), reglages)
    assert codes(v) == ["autorisations"]


# Les acceptations : profil d'essai, profil hors service, lecture.


def test_accepte_un_profil_d_essai(hermes: Path, reglages: dict):
    v = verifier(
        Action("ecriture", chemin=str(hermes / "profiles/poste-essai/SOUL.md")),
        reglages,
    )
    assert v.accepte and v.motifs == ()


def test_accepte_un_profil_neuf_qui_n_existe_pas_encore(hermes: Path, reglages: dict):
    v = verifier(
        Action("ecriture", chemin=str(hermes / "profiles/controleur/SOUL.md")), reglages
    )
    assert v.accepte


def test_accepte_hors_de_toute_zone(tmp_path: Path, reglages: dict):
    assert verifier(
        Action("ecriture", chemin=str(tmp_path / "travail.txt")), reglages
    ).accepte


def test_la_liste_des_profils_en_service_est_un_reglage(hermes: Path, reglages: dict):
    reglages["garde"]["profils_en_service"] = ["default", "poste-essai"]
    assert not verifier(Action("profil", profil="poste-essai"), reglages).accepte
    assert verifier(Action("profil", profil="juriste"), reglages).accepte


# Les cartes (Q48).


def test_refuse_une_carte_de_production_vers_un_profil_d_essai(reglages: dict):
    v = verifier_carte("default", "poste-essai", reglages)
    assert codes(v) == ["carte_profil_essai"]
    assert "Q48" in v.motifs[0].message


def test_refuse_une_carte_de_production_vers_un_profil_gare(reglages: dict, garer):
    garer("veilleur")
    v = verifier_carte("Default", "Veilleur", reglages)
    assert codes(v) == ["carte_profil_gare"]
    assert "gateway.parked" in v.motifs[0].message


def test_accepte_une_carte_du_board_refonte_vers_un_profil_essai(reglages: dict, garer):
    garer("poste-essai")
    assert verifier_carte("chantier", "poste-essai", reglages).accepte


def test_les_boards_de_production_viennent_de_la_cle_du_socle(
    reglages: dict, tmp_path: Path
):
    """`boards.production`, lue dans un vrai empire.yaml par le chargeur (INTERFACES § 2)."""
    from empire_harnais import config
    from empire_harnais.garde.reglages import construire

    fichier = tmp_path / "empire.yaml"
    fichier.write_text("boards:\n  production: [chantier]\n", encoding="utf-8")
    charges = config.fusionner(config.charger(fichier), reglages)
    assert construire(charges).boards_production == ("chantier",)
    assert codes(verifier_carte("chantier", "poste-essai", charges)) == [
        "carte_profil_essai"
    ]
    assert verifier_carte("default", "poste-essai", charges).accepte
    # Sans réglage, le socle protège `default`.
    assert construire(reglages).boards_production == ("default",)


def test_accepte_une_carte_de_production_vers_un_profil_servi(reglages: dict):
    assert verifier_carte("default", "poste", reglages).accepte
    assert verifier_carte("default", None, reglages).accepte


def test_le_marqueur_de_default_est_ignore_comme_dans_hermes(
    hermes: Path, reglages: dict
):
    (hermes / "gateway.parked").write_text("")
    assert verifier_carte("default", "default", reglages).accepte


def test_refuse_une_carte_sans_board_nomme(reglages: dict):
    assert codes(verifier_carte(None, "poste", reglages)) == ["cible_implicite"]


def test_une_autorisation_ne_leve_pas_la_regle_des_cartes(
    autorisations: Path, reglages: dict
):
    ecrire_autorisation(autorisations, "c2", ["profil:poste-essai"], "2099-01-01")
    assert not verifier_carte("default", "poste-essai", reglages).accepte


# Les autorisations.


def ecrire_autorisation(
    dossier: Path, nom: str, cibles: list[str], echeance: str
) -> Path:
    lignes = (
        [f"fiche: {nom}", "cibles:"]
        + [f"  - {c}" for c in cibles]
        + [f"echeance: {echeance}"]
    )
    fichier = dossier / f"{nom}.yaml"
    fichier.write_text("\n".join(lignes) + "\n")
    return fichier


def test_une_autorisation_valide_ouvre_sa_cible(
    hermes: Path, autorisations: Path, reglages: dict
):
    ecrire_autorisation(
        autorisations, "releve-juriste", ["profil:juriste"], "2026-11-02T18:00:00+01:00"
    )
    maintenant = dt.datetime(2026, 11, 1, 12, tzinfo=dt.timezone.utc)
    v = verifier(
        Action("ecriture", chemin=str(hermes / "profiles/juriste/SOUL.md")),
        reglages,
        maintenant,
    )
    assert v.accepte
    assert v.autorisations == ("releve-juriste",)


def test_une_autorisation_echue_est_refusee(
    hermes: Path, autorisations: Path, reglages: dict
):
    ecrire_autorisation(
        autorisations, "releve-juriste", ["profil:juriste"], "2026-10-27"
    )
    maintenant = dt.datetime(2026, 10, 28, 12, tzinfo=dt.timezone.utc)
    v = verifier(
        Action("ecriture", chemin=str(hermes / "profiles/juriste/SOUL.md")),
        reglages,
        maintenant,
    )
    assert codes(v) == ["autorisation_echue"]
    assert "releve-juriste" in v.motifs[0].message


def test_une_autorisation_n_ouvre_que_ses_cibles(
    hermes: Path, autorisations: Path, reglages: dict
):
    ecrire_autorisation(
        autorisations, "releve-juriste", ["profil:juriste"], "2099-01-01"
    )
    v = verifier(Action("ecriture", chemin=str(hermes / "config.yaml")), reglages)
    assert codes(v) == ["config_racine"]


def test_une_autorisation_par_chemin(hermes: Path, autorisations: Path, reglages: dict):
    soul = hermes / "profiles/poste/SOUL.md"
    ecrire_autorisation(autorisations, "c2-soul", [str(soul)], "2099-01-01")
    assert verifier(Action("ecriture", chemin=str(soul)), reglages).accepte
    assert not verifier(
        Action("ecriture", chemin=str(hermes / "profiles/poste/.env")), reglages
    ).accepte


def test_une_autorisation_de_profil_n_ouvre_pas_ses_parents(
    hermes: Path, autorisations: Path, reglages: dict
):
    ecrire_autorisation(
        autorisations, "releve-juriste", ["profil:juriste"], "2099-01-01"
    )
    v = verifier(Action("ecriture", chemin=str(hermes / "profiles")), reglages)
    assert codes(v) == ["ancetre_protege"]


def test_une_autorisation_mal_formee_ne_vaut_rien(
    hermes: Path, autorisations: Path, reglages: dict
):
    (autorisations / "faux.yaml").write_text(
        "fiche: x\ncibles: [n_importe_quoi]\necheance: 2099-01-01\n"
    )
    v = verifier(Action("profil", profil="juriste"), reglages)
    assert codes(v) == ["profil_en_service"]


def test_un_genre_inconnu_est_une_erreur(reglages: dict):
    with pytest.raises(ValueError):
        verifier(Action("deplacement"), reglages)
