"""Le crochet pre_tool_call de l'irréversible (R64) : bloqué sans go explicite, permis avec une
autorisation du garde en cours de validité, permis pour le Chasseur sur ses seuls outils."""

from __future__ import annotations

import os

import pytest

from empire_harnais import config
from empire_harnais.irreversible import crochets
from empire_harnais.irreversible.table import Table

from .conftest import (
    autoriser,
    charge,
    ecrire_empire,
    lignes_du_flux,
    octets_du_flux,
    profil,
)

CONTENU = "CONTENU-ARGUMENT-z9y8 Madame, veuillez trouver ma candidature"


CONNECTEUR = "connectors__gmail__send_email"


def _classes_gardees(reglages) -> list[tuple[str, str]]:
    """(classe, un outil de la classe) pour chaque classe dont l'approbateur est le Monarque."""
    sortie = []
    for c in Table.depuis_reglages(reglages).classes:
        if c.approbateur == "monarque":
            outil = (
                c.outils[0] if c.outils else c.motifs[0].replace("*", "serveur__outil")
            )
            sortie.append((c.nom, outil))
    return sortie


def _agir(reglages, classe: str, texte: str = "") -> dict:
    """Des arguments qui agissent : chaque argument de lecture de la classe prend une valeur
    qui n'est pas une lecture (une classe sans lecture : le seul texte)."""
    c = Table.depuis_reglages(reglages).par_nom(classe)
    args = {"texte": texte} if texte else {}
    args.update({cle: "CONTENU-AGIR" for cle in dict(c.lecture)})
    return args


def _est_un_blocage(rendu) -> bool:
    """La forme que Hermes retient (hermes_cli/plugins.py:1977-1985) : action block, message non vide."""
    return (
        isinstance(rendu, dict)
        and rendu.get("action") == "block"
        and isinstance(rendu.get("message"), str)
        and bool(rendu["message"].strip())
    )


def test_la_table_couvre_les_envois_message_agent_mcp_et_connecteurs(reglages):
    noms = dict(_classes_gardees(reglages))
    assert {
        "message_agent",
        "mcp",
        "connecteur",
        "depot_formulaire",
        "depot_ats",
        "envoi_courriel",
    } <= set(noms)


def test_chaque_classe_est_bloquee_sans_go(configure, reglages, racine, monkeypatch):
    profil(monkeypatch, racine, "juriste")
    for classe, outil in _classes_gardees(reglages):
        rendu = crochets.pre_tool_call(
            **charge(outil, _agir(reglages, classe, CONTENU))
        )
        assert _est_un_blocage(rendu), (classe, rendu)
        assert classe in rendu["message"]
    lignes = lignes_du_flux(racine)
    assert len(lignes) == len(_classes_gardees(reglages))
    assert {x["statut"] for x in lignes} == {"bloque"}
    assert {x["source"] for x in lignes} == {"irreversible"}
    assert CONTENU not in octets_du_flux(racine)


def test_chaque_classe_est_permise_avec_une_autorisation_valide(
    reglages, racine, monkeypatch
):
    """Une autorisation déposée hors de l'utilisateur des agents (test_sources.py) : ici, un
    utilisateur des agents autre que le propriétaire du fichier, comme root pour la passerelle."""
    profil(monkeypatch, racine, "default")
    classes = _classes_gardees(reglages)
    autoriser(
        racine,
        "go",
        [f"irreversible:{c}" for c, _ in classes],
        "2099-01-01T00:00:00+01:00",
    )
    for classe, outil in classes:
        verdict = crochets.juger(
            outil,
            _agir(reglages, classe),
            reglages=reglages,
            uid_agents=os.geteuid() + 1,
        )
        assert verdict.statut == "permis_autorisation", classe
    assert {x["statut"] for x in lignes_du_flux(racine)} == {"permis_autorisation"}


# ------------------------------------------------------------- manque 1 : les connecteurs


def test_un_connecteur_est_bloque_sans_go(configure, racine, monkeypatch):
    """connectors__<connecteur>__<outil> (tools/connectors/gateway/names.py:21), envoyé par
    model_tools.py:836-838 après le crochet (model_tools.py:941)."""
    profil(monkeypatch, racine, "default")
    rendu = crochets.pre_tool_call(
        **charge(CONNECTEUR, {"to": "madame@exemple.invalid", "body": CONTENU})
    )
    assert _est_un_blocage(rendu) and "connecteur" in rendu["message"]
    assert CONTENU not in rendu["message"] and "madame@" not in rendu["message"]
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"], ligne["profil"]) == (
        "bloque",
        CONNECTEUR,
        "default",
    )
    assert CONTENU not in octets_du_flux(racine)


def test_un_connecteur_est_permis_avec_une_autorisation_irreversible_connecteur(
    reglages, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    autoriser(racine, "go", ["irreversible:connecteur"], "2099-01-01T00:00:00+01:00")
    verdict = crochets.juger(
        CONNECTEUR, {}, reglages=reglages, uid_agents=os.geteuid() + 1
    )
    assert (verdict.statut, verdict.classe) == ("permis_autorisation", "connecteur")
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"]) == ("permis_autorisation", CONNECTEUR)


def test_un_connecteur_autorise_par_une_autre_classe_reste_bloque(
    reglages, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    autoriser(racine, "go", ["irreversible:mcp"], "2099-01-01T00:00:00+01:00")
    verdict = crochets.juger(
        CONNECTEUR, {}, reglages=reglages, uid_agents=os.geteuid() + 1
    )
    assert (verdict.statut, verdict.classe) == ("bloque", "connecteur")


def test_l_instance_declare_ses_connecteurs_en_lecture_par_un_motif_plus_long(racine):
    """Comme lecture_mcp : un motif plus long que connectors__* l'emporte (table.py)."""
    lecture = {
        "nom": "lecture_gmail",
        "nature": "lire",
        "approbateur": "aucun",
        "motifs": ["connectors__gmail__search_*"],
    }
    plus = {"irreversible": {"classes_instance": [lecture]}}
    table = Table.depuis_reglages(config.charger(ecrire_empire(racine, plus)))
    assert table.classer("connectors__gmail__search_emails").nom == "lecture_gmail"
    assert table.classer(CONNECTEUR).nom == "connecteur"


def test_une_autorisation_echue_ou_d_une_autre_classe_ne_vaut_rien(
    configure, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    autoriser(
        racine, "vieille", ["irreversible:message_agent"], "2020-01-01T00:00:00+01:00"
    )
    autoriser(racine, "autre", ["irreversible:depot_ats"], "2099-01-01T00:00:00+01:00")
    assert _est_un_blocage(crochets.pre_tool_call(**charge("message_agent")))


def test_une_autorisation_mal_formee_ne_vaut_rien(configure, racine, monkeypatch):
    profil(monkeypatch, racine, "default")
    (racine / "autorisations" / "casse.yaml").write_text(
        "fiche: x\ncibles: irreversible:mcp\n"
    )
    assert _est_un_blocage(crochets.pre_tool_call(**charge("mcp__inconnu__ecrire")))


@pytest.mark.parametrize(
    "outil", ["soumettre_formulaire", "submit_external", "send_application_email"]
)
def test_le_chasseur_agit_seul_sur_ses_outils_declares(
    configure, racine, monkeypatch, outil
):
    profil(monkeypatch, racine, "chasseur")
    assert (
        crochets.pre_tool_call(
            **charge(outil, {"application": {"draft_text": CONTENU}})
        )
        is None
    )
    (ligne,) = lignes_du_flux(racine)
    assert (ligne["statut"], ligne["outil"], ligne["profil"]) == (
        "permis_exception",
        outil,
        "chasseur",
    )
    assert CONTENU not in octets_du_flux(racine)


@pytest.mark.parametrize("outil", ["message_agent", "a2a_call", "mcp__inconnu__ecrire"])
def test_un_outil_du_chasseur_hors_de_sa_liste_est_bloque(
    configure, racine, monkeypatch, outil
):
    profil(monkeypatch, racine, "chasseur")
    assert _est_un_blocage(crochets.pre_tool_call(**charge(outil)))


def test_un_autre_profil_ne_profite_pas_de_l_exception_du_chasseur(
    configure, racine, monkeypatch
):
    profil(monkeypatch, racine, "default")
    assert _est_un_blocage(crochets.pre_tool_call(**charge("soumettre_formulaire")))


def test_un_profil_inconnu_ne_profite_d_aucune_exception(
    configure, racine, monkeypatch
):
    monkeypatch.setenv("HERMES_HOME", str(racine / "ailleurs"))
    assert _est_un_blocage(crochets.pre_tool_call(**charge("send_application_email")))


@pytest.mark.parametrize(
    "outil", ["read_file", "terminal", "execute_code", "mcp__context7__query-docs"]
)
def test_un_outil_non_garde_passe_sans_ligne(configure, racine, monkeypatch, outil):
    profil(monkeypatch, racine, "juriste")
    assert crochets.pre_tool_call(**charge(outil, {"command": "ls"})) is None
    assert lignes_du_flux(racine) == []


def test_le_plafond_du_jour_du_chasseur_est_tenu(racine, monkeypatch):
    plus = {"generaux": {"chasseur": {"plafonds_jour": {"courriels": 2}}}}
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, "chasseur")
    rendus = [
        crochets.pre_tool_call(**charge("send_application_email")) for _ in range(3)
    ]
    assert rendus[:2] == [None, None]
    assert _est_un_blocage(rendus[2]) and "courriels" in rendus[2]["message"]
    # candidatures vaut null : les dépôts restent permis.
    assert crochets.pre_tool_call(**charge("soumettre_formulaire")) is None


def test_le_plafond_commun_compte_toutes_les_classes_qui_le_partagent(
    racine, monkeypatch
):
    plus = {"generaux": {"chasseur": {"plafonds_jour": {"candidatures": 2}}}}
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, "chasseur")
    assert crochets.pre_tool_call(**charge("soumettre_formulaire")) is None
    assert crochets.pre_tool_call(**charge("submit_external")) is None
    assert _est_un_blocage(crochets.pre_tool_call(**charge("send_application_email")))


def test_un_bloc_du_crochet_ne_porte_jamais_les_arguments(
    configure, racine, monkeypatch
):
    profil(monkeypatch, racine, "juriste")
    rendu = crochets.pre_tool_call(**charge("message_agent", {"message": CONTENU}))
    assert CONTENU not in rendu["message"]


def test_les_reglages_illisibles_gardent_la_table_du_module(
    racine, monkeypatch, caplog
):
    """Un empire.yaml cassé : le crochet ne lève pas, et tient encore les classes du module."""
    casse = racine / "casse.yaml"
    casse.write_text("irreversible:\n  inconnue: 1\n", encoding="utf-8")
    crochets.configurer(casse)
    profil(monkeypatch, racine, "juriste")
    assert _est_un_blocage(crochets.pre_tool_call(**charge("message_agent")))
    assert crochets.pre_tool_call(**charge("read_file")) is None
    assert "réglages" in caplog.text


def test_le_dernier_bon_reglage_reste_si_le_fichier_se_casse(racine, monkeypatch):
    fichier = ecrire_empire(racine)
    crochets.configurer(fichier)
    profil(monkeypatch, racine, "chasseur")
    assert crochets.pre_tool_call(**charge("soumettre_formulaire")) is None
    fichier.write_text("irreversible: [casse\n", encoding="utf-8")
    assert crochets.pre_tool_call(**charge("soumettre_formulaire")) is None


def test_juger_rend_un_verdict_lisible(reglages, racine, monkeypatch):
    profil(monkeypatch, racine, "chasseur")
    verdict = crochets.juger(
        "soumettre_formulaire", {}, reglages=reglages, ecrire_flux=False
    )
    assert verdict.permis and verdict.statut == "permis_exception"
    assert verdict.classe == "depot_formulaire"
    assert config.valeur(reglages, "irreversible.marqueur_go") == "[go:{classe}]"
