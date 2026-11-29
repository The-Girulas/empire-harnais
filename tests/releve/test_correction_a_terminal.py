"""Correction A de l'intégration de la vague 2 : la relève (bloquant 4, arbitrages 4, 6, 7, 19).

Pièces : le rapport du Contrôleur neuf de l'intégration de la vague 2
(bloquant 4 : un montage de `chemins.hermes` passait) et
les arbitrages du pilote de l'intégration de la vague 2 (4, 6, 7, 19).

- Bloquant 4 : `chemins.hermes` est une zone refusée, comme le registre personnel et la partie
  cachée du banc ; un essai par zone, en lecture et en écriture, avec et sans tilde.
- Arbitrage 4 : le Contrôleur (`profils.controleur`) ne monte rien en écriture.
- Arbitrages 6 et 7 : `approvals.deny` fusionné, écrit dans `config.yaml` par la relève, pour les
  profils de `gardes_forge.profils` ; les commandes catastrophiques pour l'orchestratrice.
- Arbitrage 19 : `generaux.<g>.max_turns` est lu par la relève et poussé en `agent.max_turns`.

Hermes v0.22.5, relu : `container_persistent` vaut vrai par défaut
(hermes_cli/config_defaults.py:364) et monte alors deux dossiers d'hôte en écriture
(tools/environments/docker.py:907-918) ; les outils de fichier tournent dans l'environnement du
terminal (tools/file_tools.py:270-372).
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from empire_harnais.releve import cles_hermes, terminal
from empire_harnais.releve.procedure import appliquer, defaire, preparer


class _Approbations:
    """Le module neuf, importé à l'appel : chaque essai rougit seul tant qu'il manque."""

    def __getattr__(self, nom: str):
        from empire_harnais.releve import approbations as module

        return getattr(module, nom)


approbations = _Approbations()

CIBLES = ["profil:default", "profil:poste", "services_demarrage"]
DOCKER = {"backend": "docker", "docker_network": False, "container_persistent": False}


def _ctx(empire: dict, profil: str, origine: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        empire=empire,
        profil=profil,
        nom_origine=origine or profil,
        R=SimpleNamespace(regles_secrets=(frozenset(), ())),
    )


def _empire(table: dict | None = None, profil: str = "forge", **sections) -> dict:
    empire = {
        "chemins": {
            "personnel": "~/empire/Prive",
            "banc_cache": "~/empire/Banc-secret",
            "hermes": "~/.hermes",
        },
    }
    if table is not None:
        empire["generaux"] = {profil: {"terminal": table}}
    for cle, valeur in sections.items():
        empire[cle] = valeur
    return empire


# ---------------------------------------------------------------- bloquant 4 : les zones

ZONES = [
    ("~/empire/Prive", "le registre personnel"),
    ("~/empire/Banc-secret", "la partie cachée du banc"),
    ("~/.hermes", "la racine de Hermes"),
]


@pytest.mark.parametrize(("zone", "nom"), ZONES, ids=["personnel", "banc", "hermes"])
@pytest.mark.parametrize("mode", ["", ":ro"], ids=["ecriture", "lecture"])
@pytest.mark.parametrize("ecrit", ["tilde", "absolu"])
def test_correction_a_b4_chaque_zone_est_refusee(zone, nom, mode, ecrit):
    hote = zone if ecrit == "tilde" else os.path.expanduser(zone)
    assert hote.startswith("~") == (ecrit == "tilde")
    table = {**DOCKER, "docker_volumes": [f"{hote}:/monte{mode}"]}
    refus = terminal.refus(_ctx(_empire(table), "forge"))
    assert any("docker_volumes" in x and nom in x for x in refus), refus


@pytest.mark.parametrize(
    "volume",
    ["~/.hermes/profiles/forge:/p", "~/.hermes/config.yaml:/c.yaml:ro", "~:/maison:ro"],
    ids=["dessous", "fichier-dessous", "ancetre"],
)
def test_correction_a_b4_la_racine_de_hermes_dessous_et_ancetre(volume):
    refus = terminal.refus(
        _ctx(_empire({**DOCKER, "docker_volumes": [volume]}), "forge")
    )
    assert any("la racine de Hermes" in x for x in refus), refus


def test_correction_a_b4_la_racine_par_les_arguments_de_docker():
    table = {**DOCKER, "docker_extra_args": ["-v", "~/.hermes:/h:ro"]}
    refus = terminal.refus(_ctx(_empire(table), "forge"))
    assert any("docker_extra_args" in x and "la racine de Hermes" in x for x in refus)


def test_correction_a_b4_la_zone_vient_de_chemins_hermes(tmp_path):
    """R39 : `chemins.hermes` déplacée, l'ancien chemin passe et le nouveau est refusé."""
    ailleurs = tmp_path / "ailleurs" / "hh"
    empire = _empire({**DOCKER, "docker_volumes": ["~/.hermes:/h:ro"]})
    empire["chemins"]["hermes"] = str(ailleurs)
    assert terminal.refus(_ctx(empire, "forge")) == []
    empire["generaux"]["forge"]["terminal"]["docker_volumes"] = [f"{ailleurs}:/h:ro"]
    refus = terminal.refus(_ctx(empire, "forge"))
    assert any("la racine de Hermes" in x for x in refus), refus


def test_correction_a_b4_un_atelier_hors_des_zones_passe():
    table = {**DOCKER, "docker_volumes": ["~/Ateliers/forge:/atelier", "/srv/x:/x:ro"]}
    assert terminal.refus(_ctx(_empire(table), "forge")) == []


# ---------------------------------------------------------------- arbitrage 4 : le Contrôleur

PROFILS = {"controleur": "controleur", "orchestrateur": "default"}


def _refus_controleur(table: dict, profils: dict | None = None) -> list[str]:
    empire = _empire(table, "controleur", profils=profils or PROFILS)
    return terminal.refus(_ctx(empire, "controleur"))


@pytest.mark.parametrize(
    "table",
    [
        {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces:ro"]},
        {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces:ro,z"]},
        {**DOCKER, "docker_extra_args": ["-v", "/srv/p:/p:ro"]},
        {**DOCKER, "docker_extra_args": ["--mount", "type=bind,source=/srv/p,target=/p,readonly"]},
        {**DOCKER, "docker_extra_args": ["--mount=type=bind,src=/srv/p,dst=/p,ro=true"]},
        {**DOCKER, "docker_volumes": []},
    ],
    ids=["volume-ro", "volume-ro-z", "v-ro", "mount-readonly", "mount-ro-true", "aucun"],
)  # fmt: skip
def test_correction_a_4_le_controleur_monte_en_lecture_seule(table):
    assert _refus_controleur(table) == []


@pytest.mark.parametrize(
    "table",
    [
        {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces"]},
        {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces:rw"]},
        {**DOCKER, "docker_volumes": ["cache-nomme:/cache"]},
        {**DOCKER, "docker_extra_args": ["-v", "/srv/p:/p"]},
        {**DOCKER, "docker_extra_args": ["--mount", "type=bind,source=/srv/p,target=/p"]},
        {**DOCKER, "docker_extra_args": ["--mount", "type=bind,source=/srv/p,target=/p,readonly=false"]},
        {"backend": "docker", "docker_network": False, "docker_volumes": []},
        {**DOCKER, "container_persistent": True},
        {**DOCKER, "cwd": "/srv/pieces", "docker_mount_cwd_to_workspace": True},
    ],
    ids=["volume-rw-implicite", "volume-rw", "volume-nomme", "v-rw", "mount-rw",
         "mount-readonly-false", "persistance-par-defaut", "persistance", "cwd-monte"],
)  # fmt: skip
def test_correction_a_4_le_controleur_ne_monte_rien_en_ecriture(table):
    refus = _refus_controleur(table)
    assert any("lecture seule" in x for x in refus), refus


def test_correction_a_4_la_regle_vise_profils_controleur():
    """R39, `profils.controleur` : « controleur » refuse le volume en écriture, « autre » le
    laisse (la règle suit la clé, jamais le nom écrit dans le code)."""
    table = {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces"]}
    assert _refus_controleur(table, {"controleur": "controleur"})
    assert _refus_controleur(table, {"controleur": "autre"}) == []


def test_correction_a_4_un_autre_general_peut_monter_en_ecriture():
    table = {**DOCKER, "docker_volumes": ["/srv/atelier:/atelier"]}
    empire = _empire(table, "forge", profils=PROFILS)
    assert terminal.refus(_ctx(empire, "forge")) == []


def test_correction_a_4_l_essai_du_controleur_suit_la_meme_regle():
    table = {**DOCKER, "docker_volumes": ["/srv/pieces:/pieces"]}
    empire = _empire(table, "controleur", profils=PROFILS)
    refus = terminal.refus(_ctx(empire, "controleur-essai", "controleur"))
    assert any("lecture seule" in x for x in refus), refus


# ---------------------------------------------------------------- arbitrages 6 et 7 : deny


def _gardes(**valeurs) -> dict:
    return {"gardes_forge": valeurs, "profils": PROFILS}


def test_correction_a_7_un_profil_garde_recoit_les_motifs_de_hermes():
    empire = _empire(**_gardes(profils=["forge", "forge-essai"]))
    motifs = approbations.motifs(empire, "forge", "forge")
    assert "hermes config" in motifs and "hermes * config *" in motifs
    assert approbations.motifs(empire, "forge-essai", "forge-essai") == motifs


def test_correction_a_7_un_profil_non_garde_ne_recoit_rien():
    empire = _empire(**_gardes(profils=["forge"]))
    assert approbations.motifs(empire, "poste", "poste") == []


def test_correction_a_7_sans_liste_le_general_et_son_essai_sont_gardes():
    """`gardes_forge.profils` nul : le général de `gardes_forge.general` et son essai, même
    quand `generaux` ne le nomme pas (le nom suffit à garder)."""
    empire = _empire(**_gardes(profils=None, general="atelier"))
    assert approbations.motifs(empire, "atelier", "atelier")
    assert approbations.motifs(empire, "atelier-essai", "atelier-essai")
    assert approbations.motifs(empire, "forge", "forge") == []


def test_correction_a_7_le_programme_vient_de_commandes_hermes():
    empire = _empire(
        **_gardes(profils=["forge"]), commandes={"hermes": ["/opt/bin/hh"]}
    )
    assert "hh config" in approbations.motifs(empire, "forge", "forge")


def test_correction_a_6_l_orchestratrice_recoit_les_commandes_catastrophiques():
    empire = _empire(**_gardes(profils=["default"], catastrophiques=["shred *"]))
    motifs = approbations.motifs(empire, "default", "default")
    assert "shred *" in motifs and "hermes config" in motifs
    assert approbations.motifs(empire, "default-essai", "default") == motifs


def test_correction_a_6_essai_a_deux_valeurs_des_commandes_catastrophiques():
    """R39, `gardes_forge.catastrophiques` : deux valeurs, deux listes posées."""
    un = approbations.motifs(
        _empire(**_gardes(catastrophiques=["shred *"])), "default", "default"
    )
    deux = approbations.motifs(
        _empire(**_gardes(catastrophiques=["srm *"])), "default", "default"
    )
    assert "shred *" in un and "shred *" not in deux
    assert "srm *" in deux and "srm *" not in un


def test_correction_a_6_les_commandes_catastrophiques_ne_vont_qu_a_l_orchestratrice():
    empire = _empire(**_gardes(profils=["forge"], catastrophiques=["shred *"]))
    assert "shred *" not in approbations.motifs(empire, "forge", "forge")


def test_correction_a_6_l_orchestratrice_vient_de_profils_orchestrateur():
    empire = _empire(**_gardes(profils=[], catastrophiques=["shred *"]))
    empire["profils"] = {"orchestrateur": "maitresse"}
    assert approbations.motifs(empire, "maitresse", "maitresse") == ["shred *"]
    assert approbations.motifs(empire, "default", "default") == []


def test_correction_a_7_des_reglages_refuses_sont_dits():
    empire = _empire(**_gardes(sous_commandes=[]))
    refus = approbations.refus(_ctx(empire, "forge"))
    assert refus and all("gardes_forge" in x for x in refus), refus


def _manifeste(source: Path, changer) -> None:
    chemin = source / "releve.yaml"
    m = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    changer(m)
    chemin.write_text(yaml.safe_dump(m, allow_unicode=True), encoding="utf-8")


def test_correction_a_7_la_releve_ecrit_deny_fusionne_puis_le_retour_le_retire(
    tmp_path, source, ecrire_config, autoriser, poste
):
    (poste / "config.yaml").write_text(
        "model:\n  provider: openrouter\napprovals:\n  mode: manual\n"
        "  deny:\n  - git push --force*\n  - HERMES CONFIG\n",
        encoding="utf-8",
    )
    regl = ecrire_config(gardes_forge={"profils": ["poste"]})
    r = preparer("poste", source, regl, executer=True)
    assert r.code == 0, r.lignes
    assert any("approvals.deny" in x and "config.yaml" in x for x in r.lignes), r.lignes
    autoriser(CIBLES)
    r = appliquer("poste", regl, executer=True)
    assert r.code == 0, r.lignes
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    deny = cfg["approvals"]["deny"]
    assert deny[:2] == ["git push --force*", "HERMES CONFIG"]
    assert "hermes config" not in deny  # déjà là, sans casse
    assert "hermes * config *" in deny and "hermes profile" in deny
    assert cfg["approvals"]["mode"] == "manual"
    assert cfg["model"] == {"provider": "openrouter"}
    assert not any(
        "config" in a and "set" in a and any(x.startswith("approvals") for x in a)
        for a in _journal(tmp_path)
    )

    assert defaire("poste", regl, executer=True).code == 0
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["approvals"]["deny"] == ["git push --force*", "HERMES CONFIG"]


def test_correction_a_7_un_profil_non_garde_ne_recoit_aucun_deny(
    source, ecrire_config, autoriser, poste
):
    regl = ecrire_config(gardes_forge={"profils": ["forge"]})
    assert preparer("poste", source, regl, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", regl, executer=True).code == 0
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert "approvals" not in cfg


def test_correction_a_7_des_reglages_refuses_refusent_la_releve(
    tmp_path, source, ecrire_config
):
    regl = copy.deepcopy(ecrire_config(gardes_forge={"profils": ["poste"]}))
    regl["gardes_forge"]["sous_commandes"] = []
    r = preparer("poste", source, regl)
    assert r.code == 1, r.lignes
    assert any("gardes_forge.sous_commandes" in x for x in r.lignes), r.lignes
    assert not (tmp_path / "releves").exists()


def _journal(tmp_path: Path) -> list[list[str]]:
    from .conftest import lire_journal_doublure

    return lire_journal_doublure(tmp_path)


# ---------------------------------------------------------------- arbitrage 19 : max_turns


def test_correction_a_19_generaux_max_turns_est_pousse():
    """R39, `generaux.<g>.max_turns` : deux valeurs, deux réglages poussés."""
    un = cles_hermes.poussees({"generaux": {"poste": {"max_turns": 40}}}, "poste")
    deux = cles_hermes.poussees({"generaux": {"poste": {"max_turns": 25}}}, "poste")
    assert un["agent.max_turns"] == (40, "generaux.poste.max_turns")
    assert deux["agent.max_turns"] == (25, "generaux.poste.max_turns")


def test_correction_a_19_nul_ne_pousse_rien_et_un_autre_general_non_plus():
    reglages = {
        "generaux": {"poste": {"max_turns": None}, "juriste": {"max_turns": 60}}
    }
    assert "agent.max_turns" not in cles_hermes.poussees(reglages, "poste")
    assert "agent.max_turns" not in cles_hermes.poussees(reglages, "chasseur")


def test_correction_a_19_le_general_l_emporte_sur_hermes_agent():
    reglages = {
        "hermes": {"agent": {"max_turns": 90}},
        "generaux": {"poste": {"max_turns": 40}},
    }
    assert cles_hermes.poussees(reglages, "poste")["agent.max_turns"] == (
        40,
        "generaux.poste.max_turns",
    )
    assert cles_hermes.poussees(reglages, "juriste")["agent.max_turns"] == (
        90,
        "hermes.agent",
    )


def test_correction_a_19_un_manifeste_qui_le_pose_autrement_est_refuse(
    tmp_path, source, ecrire_config
):
    regl = ecrire_config(generaux={"poste": {"max_turns": 40}})
    r = preparer("poste", source, regl)
    assert r.code == 1, r.lignes
    assert any(
        "agent.max_turns" in x and "generaux.poste.max_turns" in x for x in r.lignes
    ), r.lignes


def test_correction_a_19_la_releve_pose_max_turns_depuis_empire_yaml(
    tmp_path, source, ecrire_config, autoriser, poste
):
    _manifeste(source, lambda m: m["reglages"].pop("agent.max_turns"))
    regl = ecrire_config(generaux={"poste": {"max_turns": 40}})
    assert preparer("poste", source, regl, executer=True).code == 0
    autoriser(CIBLES)
    r = appliquer("poste", regl, executer=True)
    assert r.code == 0, r.lignes
    cfg = yaml.safe_load((poste / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["agent"]["max_turns"] == 40
    assert ["-p", "poste", "config", "set", "agent.max_turns", "40"] in _journal(
        tmp_path
    )
