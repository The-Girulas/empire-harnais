"""Le schéma complet (I1) : chaque clé des `defauts.yaml` des modules y est déclarée, avec son
type, ses bornes et sa description, dans des tables fermées. Plus aucune clé inférée.

Le test de sortie est figé ici : `empire config verifier empire.yaml` rend 0 sans rien sur
stderr, et il échoue dès qu'un module pose une clé que le schéma ne déclare pas.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import empire_harnais
from empire_harnais import config
from empire_harnais.config import charger_detail, lire_schema, resoudre, valider

from .conftest import EXEMPLE, RACINE

SCHEMA = lire_schema()
MODULES, REFUS_MODULES = config.defauts_modules()
NOMS_MODULES = sorted(MODULES)
# Les racines décrites clé par clé : celles des modules, et celles du socle (config.SOCLE).
RACINES_DECRITES = [*NOMS_MODULES, *config.SOCLE]


def _sous_noeuds(s: dict):
    """Les sous-schémas d'un nœud déjà résolu : propriétés, éléments, valeurs de table."""
    yield from s.get("properties", {}).items()
    if isinstance(s.get("items"), dict):
        yield "[]", s["items"]
    if isinstance(s.get("additionalProperties"), dict):
        yield "*", s["additionalProperties"]


def _parcourir(noeud: dict, chemin: str):
    """(chemin, nœud brut, nœud résolu) pour ce nœud et tout ce qu'il contient."""
    resolu = resoudre(noeud, SCHEMA)
    yield chemin, noeud, resolu
    for cle, sous in _sous_noeuds(resolu):
        yield from _parcourir(sous, f"{chemin}.{cle}")


def _noeuds_decrits():
    for racine in RACINES_DECRITES:
        yield from _parcourir(SCHEMA["properties"][racine], racine)


MODULES_VAGUE_1 = {"banc", "flux", "garde", "patron", "playbooks", "pulse", "registres"}
MODULES_VAGUE_2 = {
    "portes",
    "observateur",
    "irreversible",
    "depot",
    "releve",
    "dependances",
}
# La fin, vague 1 : orion/defauts.yaml, exigé par le test d'A1 (test_fin_a1_plugin).
MODULES_FIN = {"orion"}
# La fin, vague 2 : les gardes du plugin (V2-2) et la garde de la config de Hermes (V2-10).
MODULES_FIN_V2 = {"gardes", "gardes_forge"}


def test_les_modules_sont_lus_sans_refus():
    """Après l'intégration I2, l'ensemble des modules est une égalité : chaque module a ses
    défauts, chaque section du schéma est remplie."""
    assert REFUS_MODULES == []
    assert (
        set(NOMS_MODULES)
        == MODULES_VAGUE_1 | MODULES_VAGUE_2 | MODULES_FIN | MODULES_FIN_V2
    )


@pytest.mark.parametrize("module", sorted(MODULES_VAGUE_2))
def test_chaque_section_de_la_vague_2_est_remplie(module):
    section = SCHEMA["properties"][module]
    assert section.get("properties"), module
    assert section.get("additionalProperties") is False


@pytest.mark.parametrize("module", NOMS_MODULES)
def test_chaque_cle_des_defauts_du_module_est_au_schema(module):
    """Validés seuls contre le schéma réel : une clé non déclarée est un refus nommé."""
    erreurs = valider(MODULES[module], SCHEMA)
    assert [e.ligne() for e in erreurs] == []


def test_chaque_table_des_modules_et_du_socle_est_fermee():
    ouvertes = [
        chemin
        for chemin, _, s in _noeuds_decrits()
        if "properties" in s and s.get("additionalProperties") is not False
    ]
    assert ouvertes == []


def test_aucune_table_du_schema_n_est_ouverte_sans_schema_de_valeur():
    """Ailleurs aussi : une table est fermée, ou ses valeurs ont un schéma (jamais libres)."""
    libres = []

    def voir(noeud, chemin):
        types = noeud.get("type")
        types = [types] if isinstance(types, str) else (types or [])
        if "object" in types and not isinstance(
            noeud.get("additionalProperties"), (bool, dict)
        ):
            libres.append(chemin)
        if noeud.get("additionalProperties") is True:
            libres.append(chemin)
        for mot in ("properties", "$defs"):
            for cle, sous in noeud.get(mot, {}).items():
                voir(sous, f"{chemin}/{mot}/{cle}")
        for mot in ("items", "additionalProperties"):
            if isinstance(noeud.get(mot), dict):
                voir(noeud[mot], f"{chemin}/{mot}")

    voir(SCHEMA, "#")
    assert libres == []


def test_chaque_cle_des_modules_et_du_socle_a_sa_description():
    """La description est posée sur la clé elle-même, pas seulement sur un $defs partagé."""
    sans = [
        chemin
        for chemin, brut, _ in _noeuds_decrits()
        if not chemin.endswith(("[]", "*"))
        and not str(brut.get("description", "")).strip()
    ]
    assert sans == []


def test_chaque_cle_des_defauts_est_une_propriete_declaree():
    """Aucune clé d'un défaut n'est acceptée par une table ouverte : chacune est nommée."""
    non_nommees = []

    def voir(donnees, noeud, chemin):
        s = resoudre(noeud, SCHEMA)
        if isinstance(donnees, dict):
            for cle, x in donnees.items():
                sous = s.get("properties", {}).get(cle)
                if sous is None:
                    non_nommees.append(f"{chemin}.{cle}")
                else:
                    voir(x, sous, f"{chemin}.{cle}")
        elif isinstance(donnees, list) and isinstance(s.get("items"), dict):
            for x in donnees:
                voir(x, s["items"], f"{chemin}[]")

    for nom, donnees in MODULES.items():
        voir(donnees[nom], SCHEMA["properties"][nom], nom)
    assert non_nommees == []


# ---------------------------------------------------------------- les bornes tirées du code


@pytest.mark.parametrize(
    ("texte", "chemin"),
    [
        ("boards:\n  production: [Prod]\n", "boards.production[0]"),
        ("garde:\n  profils_en_service: ['mon profil']\n", "garde.profils_en_service[0]"),
        ("garde:\n  proteger_autorisations: oui\n", "garde.proteger_autorisations"),
        ("flux:\n  kanban:\n    lot: 0\n", "flux.kanban.lot"),
        ("flux:\n  kanban:\n    boards: ['../x']\n", "flux.kanban.boards[0]"),
        ("flux:\n  statuts_outil:\n    blockd: bloque\n", "flux.statuts_outil.blockd"),
        ("flux:\n  kanban:\n    etats:\n      created: Créée\n", "flux.kanban.etats.created"),
        ("bases:\n  attente_verrou_ms: -1\n", "bases.attente_verrou_ms"),
        ("banc:\n  fichier_pieges: ../pieges.txt\n", "banc.fichier_pieges"),
        ("banc:\n  taille_max_octets: 0\n", "banc.taille_max_octets"),
        ("banc:\n  armes: [Juriste]\n", "banc.armes[0]"),
        ("patron:\n  sortie_lignes_max: 1\n", "patron.sortie_lignes_max"),
        ("patron:\n  outils_obligatoires_des:\n    outil_neuf: D1\n", "patron.outils_obligatoires_des.outil_neuf"),
        ("playbooks:\n  portes_par_etape: {'13': P1}\n", "playbooks.portes_par_etape.13"),
        ("playbooks:\n  portes_par_etape: {'3': P12}\n", "playbooks.portes_par_etape.3"),
        ("playbooks:\n  delai_commande_s: 0\n", "playbooks.delai_commande_s"),
        ("profils:\n  orchestrateur: Default\n", "profils.orchestrateur"),
        ("profils:\n  suffixe_essai: essai\n", "profils.suffixe_essai"),
        ("commandes:\n  hermes: [' ']\n", "commandes.hermes[0]"),
        ("secrets:\n  motifs: ['']\n", "secrets.motifs[0]"),
        ("chemins:\n  services_demarrage: ['']\n", "chemins.services_demarrage[0]"),
        ("boards:\n  campagne: Refonte\n", "boards.campagne"),
        ("playbooks:\n  etapes_irreversibles: [13]\n", "playbooks.etapes_irreversibles[0]"),
        ("pulse:\n  commandes:\n    delai_s: 0\n", "pulse.commandes.delai_s"),
        ("pulse:\n  passerelle:\n    taches:\n      Paste sweep: {appel_modele: peut_etre}\n",
         "pulse.passerelle.taches.Paste sweep.appel_modele"),
        ("pulse:\n  passerelle:\n    taches:\n      Curator tick: {condition: curator}\n",
         "pulse.passerelle.taches.Curator tick.condition"),
        ("pulse:\n  passerelle:\n    taches:\n      Tache inventee: {appel_modele: non, role: x}\n",
         "pulse.passerelle.taches.Tache inventee"),
        ("pulse:\n  regles:\n    - {categorie: launchagents, cle: x, raison: r, source: s, type: autre}\n",
         "pulse.regles[0].type"),
        ("pulse:\n  regles:\n    - {categorie: launchagents, cle: x, raison: r}\n",
         "pulse.regles[0].source"),
        ("pulse:\n  profils_scripts:\n    - {script: a.py, profils: [chasseur]}\n",
         "pulse.profils_scripts[0].source"),
        ("registres:\n  verrou_attente_s: -1\n", "registres.verrou_attente_s"),
        ("registres:\n  probleme:\n    fermeurs: [Default]\n", "registres.probleme.fermeurs[0]"),
        ("registres:\n  relectures: [Hebdo]\n", "registres.relectures[0]"),
    ],
)  # fmt: skip
def test_une_valeur_hors_domaine_est_refusee_et_nommee(texte, chemin, ecrire):
    res = charger_detail(ecrire("u.yaml", texte))
    assert [e.chemin for e in res.erreurs] == [chemin]
    assert res.erreurs[0].origine == "fichier utilisateur"


def test_les_valeurs_tirees_du_code_passent(ecrire):
    texte = (
        "boards:\n  production: [default, prod_2]\n"
        "flux:\n  kanban:\n    boards: [default, chantier]\n    curseurs: /tmp/curseurs\n"
        "playbooks:\n  portes_par_etape: {'3': P2}\n  dossier: null\n  delai_commande_s: 1.5\n"
        "pulse:\n  profils: [default, poste-essai]\n"
        "registres:\n  verrou_attente_s: 0\n  relectures: [fin-d-etape]\n"
    )
    res = charger_detail(ecrire("u.yaml", texte))
    assert [e.ligne() for e in res.erreurs] == []


# ---------------------------------------------------------------- le test de sortie, figé


def _verifier(cwd: Path, *args: str, env: dict | None = None):
    env = {**os.environ, **(env or {})}
    env.pop("EMPIRE_CONFIG", None)
    return subprocess.run(
        [sys.executable, "-B", "-m", "empire_harnais.cli", "config", "verifier", *args],
        capture_output=True, text=True, cwd=cwd, env=env, check=False, timeout=60,
    )  # fmt: skip


def test_verifier_l_exemple_rend_zero_sans_rien_sur_stderr():
    fini = _verifier(RACINE, "empire.yaml")
    assert (fini.returncode, fini.stderr) == (0, "")
    assert fini.stdout == "accepté : empire.yaml\n"


def test_une_cle_ajoutee_par_un_module_sans_la_declarer_fait_echouer_la_verification(
    tmp_path,
):
    """Copie réelle du paquet, une clé ajoutée au defauts.yaml du banc : refus, code 1."""
    copie = tmp_path / "copie" / "empire_harnais"
    shutil.copytree(
        Path(empire_harnais.__file__).parent,
        copie,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    defauts = copie / "banc" / "defauts.yaml"
    defauts.write_text(
        defauts.read_text(encoding="utf-8") + "  cle_neuve: 3\n", encoding="utf-8"
    )
    fini = _verifier(RACINE, str(EXEMPLE), env={"PYTHONPATH": str(copie.parent)})
    assert fini.returncode == 1, fini.stdout + fini.stderr
    assert fini.stdout.startswith("banc.cle_neuve : 3 ; attendu : aucune clé de ce nom")
    assert fini.stdout.rstrip().endswith("(défaut du module banc)")
