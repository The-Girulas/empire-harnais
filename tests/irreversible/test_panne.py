"""Sans réglages valides, la porte se ferme ; une panne du jugement bloque et le dit.

Deux cas laissaient passer les outils du Chasseur pour tous les profils : un empire.yaml
illisible sans bon réglage en cache (les défauts des modules seuls), et un empire.yaml valide
qui ne déclare pas `irreversible.classes_instance`. Dans les deux, la table de l'instance est
inconnue : tout outil qu'aucune classe du module ne reconnaît est bloqué, sauf ceux de
`irreversible.outils_surs`.
"""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.irreversible import crochets

from .conftest import charge, ecrire_empire, lignes_du_flux, profil

CONTENU = "CONTENU-ARGUMENT-k4j3 Madame, voici ma candidature"
OUTILS_DU_CHASSEUR = ("soumettre_formulaire", "submit_external", "send_application_email")


def _est_un_blocage(rendu) -> bool:
    """La forme que Hermes retient (hermes_cli/plugins.py:1977-1985) : action block, message non vide."""
    return (
        isinstance(rendu, dict)
        and rendu.get("action") == "block"
        and isinstance(rendu.get("message"), str)
        and bool(rendu["message"].strip())
    )


@pytest.fixture
def casse(racine):
    """Un empire.yaml illisible dès le départ : aucun bon réglage en cache."""
    fichier = racine / "casse.yaml"
    fichier.write_text("irreversible: [casse\n", encoding="utf-8")
    crochets.configurer(fichier)
    return fichier


@pytest.mark.parametrize("outil", OUTILS_DU_CHASSEUR)
@pytest.mark.parametrize("nom_profil", ["default", "chasseur", "juriste"])
def test_un_empire_casse_des_le_depart_bloque_les_outils_du_chasseur(
    casse, racine, monkeypatch, outil, nom_profil
):
    profil(monkeypatch, racine, nom_profil)
    rendu = crochets.pre_tool_call(
        **charge(outil, {"application": {"draft_text": CONTENU}})
    )
    assert _est_un_blocage(rendu), (nom_profil, outil, rendu)
    assert "table de l'instance est inconnue" in rendu["message"]
    assert "réglages illisibles" in rendu["message"] and outil in rendu["message"]
    assert CONTENU not in rendu["message"]


def test_un_empire_casse_laisse_les_outils_surs_et_les_classes_du_module(
    casse, racine, monkeypatch, caplog
):
    profil(monkeypatch, racine, "default")
    for sur in ("read_file", "search_files", "kanban_show", "todo_list"):
        assert crochets.pre_tool_call(**charge(sur)) is None, sur
    # Les classes du module tiennent : natif passe, Monarque bloque sans go.
    assert crochets.pre_tool_call(**charge("terminal", {"command": "ls"})) is None
    assert _est_un_blocage(crochets.pre_tool_call(**charge("message_agent")))
    # Un outil d'un plugin inconnu de la table du module est bloqué.
    assert _est_un_blocage(crochets.pre_tool_call(**charge("plugin_inconnu_agir")))
    assert "réglages" in caplog.text


def test_un_empire_casse_n_ecrit_pas_le_flux_aux_chemins_par_defaut(
    casse, racine, monkeypatch
):
    """Les défauts des modules visent ~/empire/Bibliotheque/Flux : le crochet n'y écrit pas à la place
    du flux voulu (comme l'observateur, flux/crochets.py, Observateur.depuis_reglages)."""
    profil(monkeypatch, racine, "chasseur")
    assert _est_un_blocage(crochets.pre_tool_call(**charge("soumettre_formulaire")))
    assert _est_un_blocage(crochets.pre_tool_call(**charge("message_agent")))
    assert not (racine / "Empire" / "Bibliotheque").exists()
    assert lignes_du_flux(racine) == []


def _sans_classes_instance(racine):
    fichier = ecrire_empire(racine)
    donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    del donnees["irreversible"]["classes_instance"]
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return fichier


@pytest.mark.parametrize("outil", OUTILS_DU_CHASSEUR)
def test_sans_classes_instance_declarees_les_outils_inconnus_sont_bloques(
    racine, monkeypatch, outil
):
    crochets.configurer(_sans_classes_instance(racine))
    profil(monkeypatch, racine, "chasseur")
    rendu = crochets.pre_tool_call(**charge(outil))
    assert _est_un_blocage(rendu)
    assert "classes_instance" in rendu["message"]
    assert crochets.pre_tool_call(**charge("read_file")) is None
    (ligne,) = lignes_du_flux(
        racine
    )  # les réglages sont valides : le flux voulu reçoit le refus
    assert (ligne["statut"], ligne["outil"], ligne["source"]) == (
        "bloque",
        outil,
        "irreversible",
    )


def test_des_classes_instance_declarees_vides_laissent_l_inconnu_libre(
    racine, monkeypatch
):
    """Une instance qui déclare n'avoir aucun outil de plugin à garder : rien n'est inconnu."""
    crochets.configurer(
        ecrire_empire(racine, {"irreversible": {"classes_instance": []}})
    )
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge("plugin_inconnu_agir")) is None
    assert lignes_du_flux(racine) == []


def test_les_outils_surs_se_reglent(racine, monkeypatch):
    plus = {"irreversible": {"outils_surs": ["read_file", "plugin_lire_*"]}}
    fichier = _sans_classes_instance(racine)
    donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    donnees["irreversible"].update(plus["irreversible"])
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    crochets.configurer(fichier)
    profil(monkeypatch, racine, "default")
    assert crochets.pre_tool_call(**charge("plugin_lire_offres")) is None
    assert _est_un_blocage(crochets.pre_tool_call(**charge("search_files")))


# ------------------------------------------------------------- une panne du jugement


def test_une_panne_du_jugement_bloque_et_le_dit(racine, monkeypatch):
    """Le verrou des plafonds sous un fichier ordinaire : son dossier ne se crée pas, le
    jugement lève (plafonds.verrou), et rien ne l'attrape avant pre_tool_call."""
    (racine / "pas-un-dossier").write_text("x", encoding="utf-8")
    verrou = racine / "pas-un-dossier" / "plafonds.lock"
    crochets.configurer(
        ecrire_empire(racine, {"irreversible": {"verrou_plafonds": str(verrou)}})
    )
    profil(monkeypatch, racine, "chasseur")
    rendu = crochets.pre_tool_call(**charge("send_application_email"))
    assert _est_un_blocage(rendu)
    assert "en panne" in rendu["message"]


def test_un_chemin_de_reglages_impossible_bloque_et_le_dit(racine, monkeypatch):
    """Un chemin de réglages qui lève à la lecture (octet nul) : la panne ferme la porte."""
    crochets.configurer(str(racine / "empire\x00.yaml"))
    profil(monkeypatch, racine, "default")
    rendu = crochets.pre_tool_call(**charge("soumettre_formulaire"))
    assert _est_un_blocage(rendu)
    assert "en panne" in rendu["message"]


def test_la_table_dit_qu_elle_est_inconnue(racine):
    """`empire irreversible table` (Table.problemes) le dit au pilote avant le branchement."""
    from empire_harnais import config
    from empire_harnais.irreversible.table import Table

    sans = Table.depuis_reglages(config.charger(_sans_classes_instance(racine)))
    assert any("classes_instance non déclarée" in p for p in sans.problemes())
    avec = Table.depuis_reglages(config.charger(ecrire_empire(racine)))
    assert not any("classes_instance" in p for p in avec.problemes())
