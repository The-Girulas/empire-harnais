"""Les plugins `empire` et `empire-observateur` dans une passerelle partagée (paquet V1, R02, R64).

Une passerelle multiplexée sert plusieurs profils dans un seul processus : un gestionnaire de
plugins par foyer (hermes_cli/plugins.py:1551-1555, 1663-1682), mais le paquet `empire_harnais`
est commun à tout le processus (hermes_cli/plugins_loader.py:700-709 ne renomme que le module du
plugin). Dans le vrai Hermes, isolé (tests/portes/hermes_isole.py), deux profils chargés dans un
seul processus, chacun avec son empire.yaml : les crochets, appelés par le gestionnaire de
plugins sous la portée de chaque profil, jugent chacun avec leurs réglages, dans les deux ordres
de chargement. Une erreur de `ctx.get_config` donne les crochets de panne ; un `empire_config`
relatif est refusé et nommé ; `./empire.yaml` du répertoire courant n'est jamais lu.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from . import hermes_isole as hi

SCRIPT = hi.ICI / "multi_profil_reel.py"
A, B = "a-essai", "b-essai"
CLASSE_ESSAI = {
    "nom": "envoi_essai",
    "nature": "externe",
    "approbateur": "monarque",
    "outils": ["essai_envoyer"],
    "description": "un envoi d'essai (V1)",
}
REFUS_ENVOI = "Action irréversible refusée : essai_envoyer"


def empire_yaml(dossier: Path, racine: Path, plus: dict | None = None) -> Path:
    """Un empire.yaml d'essai, validé par le chargeur : chaque chemin sous `dossier`, le Tableau
    de la racine de l'essai, et aucun outil de plugin gardé (`classes_instance: []`)."""
    for sous in ("Empire/Flux", "Empire/Registres", "autorisations", "etat"):
        (dossier / sous).mkdir(parents=True, exist_ok=True)
    donnees = {
        "chemins": {
            "empire": str(dossier / "Empire"),
            "flux": str(dossier / "Empire" / "Flux"),
            "personnel": str(dossier / "Prive"),
            "banc_cache": str(dossier / "Banc-secret"),
            "hermes": str(racine),
        },
        "garde": {
            "journal": str(dossier / "garde.jsonl"),
            "dossier_autorisations": str(dossier / "autorisations"),
            "dossier_alias": str(dossier / "bin"),
            "profils_en_service": ["default"],
        },
        "flux": {"kanban": {"curseurs": str(dossier / "etat" / "flux")}},
        "observateur": {"etat": str(dossier / "etat" / "observateur")},
        "irreversible": {
            "classes_instance": [],
            "verrou_plafonds": str(dossier / "etat" / "plafonds.lock"),
        },
    }
    fichier = dossier / "empire.yaml"
    fichier.write_text(
        yaml.safe_dump(config.fusionner(donnees, plus or {}), allow_unicode=True),
        encoding="utf-8",
    )
    config.charger(fichier)
    return fichier


def strict(dossier: Path, racine: Path) -> Path:
    """Les réglages de B : l'envoi d'essai gardé, et la clôture hors de la porte du patron."""
    plus = {
        "irreversible": {"classes_instance": [CLASSE_ESSAI]},
        "portes": {"cloture": ["kanban_request_review"]},
    }
    return empire_yaml(dossier, racine, plus)


def jouer(tmp_path: Path, plan: dict, racine: Path, cwd: Path | None = None) -> dict:
    fichier = tmp_path / "plan.json"
    fichier.write_text(json.dumps(plan), encoding="utf-8")
    courant = cwd or tmp_path
    courant.mkdir(parents=True, exist_ok=True)
    return hi.lancer(
        SCRIPT, str(fichier), racine=racine, maison=tmp_path / "maison", cwd=courant
    )


def reglages_plugin(src: Path, fichier: str | Path | None) -> dict:
    reglages = {"harnais_src": str(src)}
    if fichier is not None:
        reglages["empire_config"] = str(fichier)
    return {p: reglages for p in hi.PLUGINS}


def flux(dossier: Path) -> list[dict]:
    return hi.lignes_du_flux(dossier / "Empire" / "Flux")


def vues(lignes: list[dict]) -> set[tuple]:
    return {(x["source"], x["type"], x["statut"], x.get("outil")) for x in lignes}


def les_rappels_sont_ceux_du_harnais(rappels: dict) -> None:
    assert all(p["enabled"] and p["error"] is None for p in rappels["plugins"].values())
    assert set(rappels["plugins"]) == set(hi.PLUGINS)
    # Dix rappels pre_tool_call depuis la correction de la vague 2 (plugin de bf651a5 ; la liste
    # de tests/portes/test_branchement.py, redite par H3-6a) : les six de la fin (les portes
    # enveloppées par la relance, l'irréversible, le crochet d'écriture, le diagnostic, la porte
    # de lecture de R20, la porte du go de la revue adverse, R36), puis les gardes (V2-2), la
    # garde de la config de Hermes (V2-10), le patron (V2-1) et la sortie de crise (V25-6).
    assert rappels["rappels"]["pre_tool_call"] == [
        "empire_harnais.irreversible.relance.Crochet.pre_tool_call",
        "empire_harnais.irreversible.crochets.pre_tool_call",
        "empire_harnais.irreversible.ecriture.Crochet.pre_tool_call",
        "empire_harnais.diagnostics.crochet.Crochet.pre_tool_call",
        "empire_harnais.portes.zones.Crochet.pre_tool_call",
        "empire_harnais.adverse.crochet.Crochet.pre_tool_call",
        "empire_harnais.gardes.noyau.Gardes.pre_tool_call",
        "empire_harnais.gardes_forge.garde.GardeConfig.pre_tool_call",
        "empire_harnais.patron.crochet.Crochet.pre_tool_call",
        "empire_harnais.crise.approbation.Crochet.pre_tool_call",
    ]
    # Un seul rappel de fin de carte, celui du plugin (R64b) : il appelle l'observateur,
    # puis le branchement du classement. Le module du plugin porte un nom propre à
    # chaque foyer (plugins_loader.py:700-709) : le nom se compare sans lui.
    (fin,) = rappels["rappels"]["kanban_task_completed"]
    assert ".".join(fin.rsplit(".", 2)[1:]) == "FinDeCarte.kanban_task_completed"
    # Quatre rappels post_tool_call depuis l'intégration de la vague 2 (bf651a5) : trois du
    # plugin empire, le compte des actions des gardes (V2-2), le patron (V2-1) et la
    # coordination (V2-7, une classe du plugin, nommée sans son module), puis l'observateur du
    # flux du plugin empire-observateur.
    post = [
        n if n.startswith("empire_harnais.") else ".".join(n.rsplit(".", 2)[1:])
        for n in rappels["rappels"]["post_tool_call"]
    ]
    assert post == [
        "empire_harnais.gardes.noyau.Gardes.post_tool_call",
        "empire_harnais.patron.crochet.Crochet.post_tool_call",
        "Coordination.post_tool_call",
        "empire_harnais.flux.crochets.Observateur.post_tool_call",
    ]


def les_rappels_sont_ceux_de_la_panne(rappels: dict) -> None:
    assert all(p["enabled"] and p["error"] is None for p in rappels["plugins"].values())
    pre = [n.rsplit(".", 2)[-2] for n in rappels["rappels"]["pre_tool_call"]]
    # Les dix pannes, au rang de leur rappel sain (la liste de test_branchement.py, H3-6a).
    assert pre == [
        "Panne",
        "PanneIrreversible",
        "PanneEcriture",
        "PanneDiagnostic",
        "PanneZones",
        "PanneAdverse",
        "PanneGardes",
        "PanneGardeConfig",
        "PanneMuette",
        "PanneRedescente",
    ]
    (fin,) = rappels["rappels"]["kanban_task_completed"]
    assert fin.endswith("PanneObservateur.kanban_task_completed")
    # Les pannes des trois rappels post_tool_call du plugin empire (vague 2), puis celle de
    # l'observateur du flux.
    post = [
        ".".join(n.rsplit(".", 2)[1:]) for n in rappels["rappels"]["post_tool_call"]
    ]
    assert post == [
        "PanneGardes.post_tool_call",
        "PanneMuette.rappel",
        "PanneMuette.rappel",
        "PanneFlux.post_tool_call",
    ]


# ---------------------------------------------------------------- deux profils, un processus


@hi.exige_hermes
@pytest.mark.parametrize("ordre", [[A, B], [B, A]], ids=["a-puis-b", "b-puis-a"])
def test_deux_profils_jugent_chacun_avec_leurs_reglages(tmp_path, ordre):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    fichiers = {
        A: empire_yaml(tmp_path / "a", racine),
        B: strict(tmp_path / "b", racine),
    }
    for nom, fichier in fichiers.items():
        hi.preparer_profil(racine, nom, reglages_plugin(src, fichier))
    rapport = jouer(tmp_path, {"mode": "deux", "ordre": ordre}, racine)

    for nom in ordre:
        les_rappels_sont_ceux_du_harnais(rapport["rappels"][nom])
    # Le même appel, deux verdicts : chaque profil juge avec son empire.yaml, quel que soit le
    # dernier chargé, et encore au second passage (ordre inverse).
    for passage in ("premier_passage", "second_passage"):
        a, b = rapport[passage][A], rapport[passage][B]
        assert a["envoi"] is None, a["envoi"]
        assert b["envoi"] and b["envoi"].startswith(REFUS_ENVOI), b["envoi"]
        assert a["cloture"] and "Porte P6 (étape 9)" in a["cloture"], a["cloture"]
        assert b["cloture"] is None, b["cloture"]
        assert a["lecture"] is None and b["lecture"] is None

    # Chaque profil écrit à son flux, et à lui seul.
    lignes_a, lignes_b = flux(tmp_path / "a"), flux(tmp_path / "b")
    assert {x["profil"] for x in lignes_a if "profil" in x} == {A}
    assert {x["profil"] for x in lignes_b if "profil" in x} == {B}
    assert ("pre_tool_call", "porte", "bloque", "kanban_complete") in vues(lignes_a)
    assert ("post_tool_call", "outil", "ok", "read_file") in vues(lignes_a)
    assert ("irreversible", "irreversible", "bloque", "essai_envoyer") in vues(lignes_b)
    assert ("post_tool_call", "outil", "ok", "read_file") in vues(lignes_b)
    assert not any(x.get("outil") == "essai_envoyer" for x in lignes_a)
    # La clôture n'est pas une porte chez B (portes.cloture la retire) : aucune ligne.
    assert not any(x.get("outil") == "kanban_complete" for x in lignes_b)
    # L'observateur de fin de carte : la clôture hors agent, journalisée au flux de chacun.
    for lignes in (lignes_a, lignes_b):
        (fin,) = [x for x in lignes if x["source"] == "observateur"]
        assert (fin["type"], fin["statut"], fin["carte"]) == (
            "cloture",
            "cloture_humaine_sans_artefact",
            rapport["carte"],
        )
    texte = json.dumps(lignes_a + lignes_b)
    assert "CONTENU" not in texte


# ---------------------------------------------------------------- les pannes de register()


@hi.exige_hermes
def test_une_erreur_de_get_config_donne_les_crochets_de_panne(tmp_path):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    fichier = empire_yaml(tmp_path / "a", racine)
    hi.preparer_profil(racine, A, reglages_plugin(src, fichier))
    plan = {"mode": "un", "profil": A, "panne_get_config": True}
    rapport = jouer(tmp_path, plan, racine)

    les_rappels_sont_ceux_de_la_panne(rapport["rappels"])
    v = rapport["verdicts"]
    assert "get_config en panne" in v["message"] and "RuntimeError" in v["message"]
    assert "Porte de l'Empire fermée" in v["creation"] and "get_config" in v["creation"]
    assert (
        "Porte de l'Empire fermée" in v["cloture"]
    )  # une carte du patron reste retenue
    assert v["lecture"] is None
    # L'observateur en panne ne bloque rien, ne lève rien, et le dit au journal.
    assert rapport["observe"]["fin_de_carte"] == []
    assert any("empire-observateur" in x and "panne" in x for x in rapport["journal"])
    assert flux(tmp_path / "a") == []


@hi.exige_hermes
def test_un_empire_config_relatif_est_refuse_et_nomme(tmp_path):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    courant = tmp_path / "courant"
    empire_yaml(courant, racine)  # ./empire.yaml : il laisserait passer l'envoi d'essai
    hi.preparer_profil(racine, A, reglages_plugin(src, "empire.yaml"))
    rapport = jouer(tmp_path, {"mode": "un", "profil": A}, racine, cwd=courant)

    les_rappels_sont_ceux_de_la_panne(rapport["rappels"])
    v = rapport["verdicts"]
    assert "relatif" in v["envoi"] and "empire.yaml" in v["envoi"]
    assert "Porte de l'Empire fermée" in v["creation"] and "relatif" in v["creation"]
    assert flux(courant) == []


@hi.exige_hermes
def test_sans_empire_config_le_repertoire_courant_n_est_jamais_lu(tmp_path):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    courant = tmp_path / "courant"
    empire_yaml(courant, racine)  # ./empire.yaml permissif : l'envoi d'essai passerait
    hi.preparer_profil(racine, A, reglages_plugin(src, None))
    rapport = jouer(tmp_path, {"mode": "un", "profil": A}, racine, cwd=courant)

    # L'instance (~/.config/empire/empire.yaml) manque : panne fermée, nommée par son chemin
    # (la cause est tronquée à 200 caractères par les portes : le début du chemin suffit).
    v = rapport["verdicts"]
    assert v["envoi"] and "table de l'instance est inconnue" in v["envoi"], v["envoi"]
    assert "Porte de l'Empire fermée" in v["creation"]
    assert "FileNotFoundError" in v["creation"] and "introuvable" in v["creation"]
    assert str(tmp_path / "maison") in v["creation"]
    assert v["lecture"] is None
    assert flux(courant) == []


@hi.exige_hermes
def test_sans_empire_config_le_plugin_lit_l_instance_de_la_maison(tmp_path):
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    maison = tmp_path / "maison"
    instance = empire_yaml(maison / ".config" / "empire", racine)
    courant = tmp_path / "courant"
    strict(courant, racine)  # ./empire.yaml strict : l'envoi d'essai y serait gardé
    hi.preparer_profil(racine, A, reglages_plugin(src, None))
    rapport = jouer(tmp_path, {"mode": "un", "profil": A}, racine, cwd=courant)

    assert instance.is_file()
    les_rappels_sont_ceux_du_harnais(rapport["rappels"])
    assert rapport["verdicts"]["envoi"] is None
    assert ("post_tool_call", "outil", "ok", "read_file") in vues(
        flux(maison / ".config" / "empire")
    )
    assert flux(courant) == []


@hi.exige_hermes
def test_un_second_harnais_dans_le_meme_processus_ferme_le_profil_qui_le_demande(
    tmp_path,
):
    """`sys.modules` est commun au processus : le premier `harnais_src` chargé sert tous les
    profils. Un profil qui en demande un autre ne tourne pas en silence sur celui du voisin."""
    racine = hi.preparer_racine(tmp_path)
    premier = hi.copier_harnais(tmp_path / "harnais-1")
    second = hi.copier_harnais(tmp_path / "harnais-2")
    hi.preparer_profil(
        racine, A, reglages_plugin(premier, empire_yaml(tmp_path / "a", racine))
    )
    hi.preparer_profil(
        racine, B, reglages_plugin(second, strict(tmp_path / "b", racine))
    )
    rapport = jouer(tmp_path, {"mode": "deux", "ordre": [A, B]}, racine)

    les_rappels_sont_ceux_du_harnais(rapport["rappels"][A])
    les_rappels_sont_ceux_de_la_panne(rapport["rappels"][B])
    b = rapport["premier_passage"][B]
    assert "déjà chargé" in b["creation"] and str(second) in b["creation"]
    assert rapport["premier_passage"][A]["envoi"] is None
