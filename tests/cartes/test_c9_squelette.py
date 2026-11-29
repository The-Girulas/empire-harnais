"""C9 · `empire cartes squelette` : le lien tiré des sorties des générateurs (C9-1 à C9-3, C9-7).

Spécification : `[source privée]` de la campagne. La cause de R03 et R67 après
B2-preuves : la fiche ne portait aucun lien à ses générateurs, parce qu'aucun script ne le tire
des fichiers ; la proposante ne peut ni citer un chemin qu'on ne lui donne pas, ni calculer un
SHA-256 sans outil. Le squelette porte ce lien : générateurs déclarés, passes et options
rattachées, tirés des sorties `-z` et de leurs rapports `--usage-file`.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
from pathlib import Path

import pytest

from cartes.aides import ACTIONS, ecrire_config, lancer

from .test_c9_pieces import (
    ABANDONNER,
    ATTENDRE,
    COUVRIR,
    DELEGUER,
    G1,
    G2,
    GARDER,
    MODELE_1,
    MODELE_2,
    PASSES_G1,
    PASSES_G2,
    RACINE,
    TETE,
    deux_generateurs,
    ecrire_generateur,
    lire_yaml,
    option,
    squelette,
    texte_de_sortie,
)

MODULE = RACINE / "src" / "empire_harnais" / "decision" / "squelette.py"
CHAMPS_RECOPIES = ("description", "risques", "archetype", "consequences")


def sha256(chemin: Path) -> str:
    return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


@pytest.fixture
def cfg(tmp_path: Path) -> Path:
    return ecrire_config(tmp_path)


@pytest.fixture
def forme(tmp_path, cfg, capsys):
    """Le squelette des deux générateurs de l'essai : (sortie de la commande, squelette lu,
    générateurs)."""
    gens = deux_generateurs(tmp_path / "r03")
    chemin = tmp_path / "r03" / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, gens)
    assert vu.code == 0, vu.texte
    return vu, lire_yaml(chemin), gens, chemin


# ---------------------------------------------------------------- C9-2 · le squelette


def test_c9_2_le_squelette_porte_exactement_les_trois_cles_du_lien(forme):
    """C9-2 : code 0 ; le squelette porte exactement `generateurs`, `passes`, `options` ; la
    sortie standard est un JSON qui donne son chemin, le SHA-256 du fichier écrit, et pour
    chaque générateur son nom, sa famille et le nombre d'options qui lui sont attribuées."""
    vu, sq, _gens, chemin = forme
    assert set(sq) == {"generateurs", "passes", "options"}, sorted(sq)
    rendu = vu.json()
    assert os.path.realpath(rendu["squelette"]) == os.path.realpath(chemin)
    assert rendu["sha256"] == sha256(chemin)
    assert rendu["generateurs"] == [
        {"nom": G1, "famille": "fabrique-a", "options": 4},
        {"nom": G2, "famille": "fabrique-b", "options": 2},
    ]


def test_c9_2_chaque_generateur_porte_modele_famille_sortie_et_empreinte(forme):
    """C9-2 : un générateur par `--generateur`, dans l'ordre de la commande : `nom`, `modele`
    (le `model` du rapport), `famille` (sa part avant la première barre oblique), `sortie` (le
    chemin absolu, liens résolus) et `empreinte` (le SHA-256 hexadécimal minuscule)."""
    _vu, sq, gens, _chemin = forme
    attendus = []
    for (nom, sortie, _rapport), modele in zip(gens, (MODELE_1, MODELE_2)):
        attendus.append(
            {
                "nom": nom,
                "modele": modele,
                "famille": modele.split("/")[0],
                "sortie": os.path.realpath(sortie),
                "empreinte": sha256(sortie),
            }
        )
    vus = [
        {k: g.get(k) for k in ("nom", "modele", "famille", "sortie", "empreinte")}
        for g in sq["generateurs"]
    ]
    assert vus == attendus
    assert all(Path(g["sortie"]).is_absolute() for g in sq["generateurs"])
    assert all(g["empreinte"] == g["empreinte"].lower() for g in sq["generateurs"])


def test_c9_2_les_passes_generateur_par_generateur_avec_leur_apport(forme):
    """C9-2 : les passes de chaque générateur, générateur par générateur, dans l'ordre de son
    bloc ; chacune porte `origine`, `apport` (les options qui lui sont attribuées), son
    `generateur`, et la `sortie` et l'`empreinte` de son générateur. La seconde passe du
    générateur 1 apporte 1 : le statu quo qu'elle répète ne compte pas."""
    _vu, sq, _gens, _chemin = forme
    assert [(p["generateur"], p["origine"], p["apport"]) for p in sq["passes"]] == [
        (G1, "objectif_par_objectif", 3),
        (G1, "ideal_d_abord", 1),
        (G1, "archetypes", 0),
        (G1, "options_disparues", 0),
        (G2, "objectif_par_objectif", 2),
        (G2, "ideal_d_abord", 0),
        (G2, "archetypes", 0),
    ]
    sorties = {g["nom"]: (g["sortie"], g["empreinte"]) for g in sq["generateurs"]}
    for p in sq["passes"]:
        assert (p["sortie"], p["empreinte"]) == sorties[p["generateur"]], p


def test_c9_2_les_options_neuves_rattachees_a_leur_generateur_et_leur_passe(forme):
    """C9-2 : chaque option neuve pour son générateur, rattachée à son `generateur` et au rang
    de sa `passe` chez lui ; la répétition (autre casse, blancs répétés) n'entre pas ; les
    champs du bloc sont recopiés tels quels."""
    _vu, sq, _gens, _chemin = forme
    assert [(o["nom"], o["generateur"], o["passe"]) for o in sq["options"]] == [
        (GARDER, G1, 1),
        (TETE, G1, 1),
        (ATTENDRE, G1, 1),
        (ABANDONNER, G1, 2),
        (DELEGUER, G2, 1),
        (COUVRIR, G2, 1),
    ]
    du_bloc = {
        o["nom"]: o
        for passes in (PASSES_G1, PASSES_G2)
        for p in passes
        for o in p["options"]
    }
    for o in sq["options"]:
        for champ in CHAMPS_RECOPIES:
            assert o[champ] == du_bloc[o["nom"]][champ], (o["nom"], champ)


def test_c9_2_le_lien_du_squelette_tient_devant_le_juge_du_lien(forme):
    """C9-2 : le squelette, pris comme fiche, ne donne aucun manque à
    `decision.generateurs.verifier` (le juge de HQ-6 et HQ-7 qu'appellent P3 et
    `controle-etape`)."""
    from empire_harnais.decision import generateurs

    _vu, sq, _gens, chemin = forme
    assert generateurs.verifier(sq, chemin.parent) == []


def test_c9_2_une_cle_hors_liste_est_ignoree_et_le_nom_perd_ses_blancs_de_bord(
    tmp_path, cfg, capsys
):
    """C9-1 et C9-2 : une clé d'option hors de `nom`, `description`, `risques`, `archetype`,
    `consequences` n'entre pas au squelette ; un nom écrit avec des blancs de bord y entre sans
    eux ; deux options de même nom dans une même passe n'y entrent qu'une fois."""
    passes = [
        {
            "origine": "objectif_par_objectif",
            "options": [
                option("  Garder le rythme actuel  ", "statu_quo", note="hors liste"),
                option(TETE, "essai"),
                option("ESSAYER une semaine pilote", "essai"),
            ],
        }
    ]
    s1, r1 = ecrire_generateur(tmp_path / "r03", G1, passes, MODELE_1)
    s2, r2 = ecrire_generateur(tmp_path / "r03", G2, PASSES_G2, MODELE_2)
    chemin = tmp_path / "r03" / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 0, vu.texte
    sq = lire_yaml(chemin)
    du_g1 = [o for o in sq["options"] if o["generateur"] == G1]
    assert [o["nom"] for o in du_g1] == [GARDER, TETE]
    assert "note" not in du_g1[0]
    assert sq["passes"][0]["apport"] == 2


def test_c9_1_les_lignes_du_bloc_peuvent_finir_par_des_blancs(tmp_path, cfg, capsys):
    """C9-1 : la ligne d'ouverture `` ```yaml `` et la ligne de fermeture `` ``` `` peuvent
    finir par des blancs ; le bloc se lit, ses options entrent au squelette."""
    texte = texte_de_sortie({"passes": PASSES_G2})
    texte = texte.replace("```yaml\n", "```yaml  \t\n").replace("```\n\n", "``` \n\n")
    assert "```yaml  \t\n" in texte and "``` \n\n" in texte
    s1, r1 = ecrire_generateur(tmp_path / "r03", G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(tmp_path / "r03", G2, modele=MODELE_2, texte=texte)
    chemin = tmp_path / "r03" / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 0, vu.texte
    du_g2 = [o["nom"] for o in lire_yaml(chemin)["options"] if o["generateur"] == G2]
    assert du_g2 == [DELEGUER, COUVRIR]


# ---------------------------------------------------------------- C9-3 · les refus


def _sans_bloc(dossier: Path) -> tuple[Path, Path]:
    """Un texte libre, sans bloc : la sortie de B2-preuves (r03-generation.txt)."""
    texte = "Passe objectif par objectif : trois options.\n1. Statu quo.\n2. Essai.\n"
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _refus_d_une_ligne(dossier: Path) -> tuple[Path, Path]:
    """Le refus de B1 : une ligne, aucun bloc."""
    texte = "Je ne peux pas produire ces options dans mon rôle.\n"
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _deux_blocs(dossier: Path) -> tuple[Path, Path]:
    texte = texte_de_sortie({"passes": PASSES_G2}) + texte_de_sortie(
        {"passes": PASSES_G2}
    )
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _bloc_illisible(dossier: Path) -> tuple[Path, Path]:
    texte = "Les options.\n\n```yaml\npasses: [\n  - origine: : :\n```\n"
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _bloc_sans_passes(dossier: Path) -> tuple[Path, Path]:
    texte = texte_de_sortie({"options": [option(DELEGUER, "deleguer")]})
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _passe_sans_origine(dossier: Path) -> tuple[Path, Path]:
    passes = [{"options": [option(DELEGUER, "deleguer")]}]
    return ecrire_generateur(dossier, G2, passes, MODELE_2)


def _options_pas_une_liste(dossier: Path) -> tuple[Path, Path]:
    passes = [{"origine": "objectif_par_objectif", "options": DELEGUER}]
    return ecrire_generateur(dossier, G2, passes, MODELE_2)


def _option_sans_nom(dossier: Path) -> tuple[Path, Path]:
    sans_nom = {k: v for k, v in option(DELEGUER, "deleguer").items() if k != "nom"}
    passes = [{"origine": "objectif_par_objectif", "options": [sans_nom]}]
    return ecrire_generateur(dossier, G2, passes, MODELE_2)


def _aucune_option(dossier: Path) -> tuple[Path, Path]:
    passes = [
        {"origine": "objectif_par_objectif", "options": []},
        {"origine": "ideal_d_abord", "options": []},
    ]
    return ecrire_generateur(dossier, G2, passes, MODELE_2)


def _nom_absent_du_texte_brut(dossier: Path) -> tuple[Path, Path]:
    """Un nom écrit par un échappement YAML : lu « État des lieux », il n'est pas dans le
    texte brut, qui porte `\\u00c9tat`."""
    texte = (
        "Les options.\n\n```yaml\npasses:\n  - origine: objectif_par_objectif\n"
        '    options:\n      - nom: "\\u00c9tat des lieux"\n        archetype: essai\n```\n'
    )
    return ecrire_generateur(dossier, G2, modele=MODELE_2, texte=texte)


def _modele_sans_famille(dossier: Path) -> tuple[Path, Path]:
    return ecrire_generateur(dossier, G2, PASSES_G2, "modele-sans-fabrique")


def _modele_famille_vide(dossier: Path) -> tuple[Path, Path]:
    return ecrire_generateur(dossier, G2, PASSES_G2, "/modele-essai-2")


def _appel_echoue(dossier: Path) -> tuple[Path, Path]:
    return ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2, failed=True)


def _appel_inacheve(dossier: Path) -> tuple[Path, Path]:
    return ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2, completed=False)


def _meme_empreinte(dossier: Path) -> tuple[Path, Path]:
    """La sortie du générateur 2 a les octets de celle du générateur 1 : un seul générateur
    compté deux fois."""
    return ecrire_generateur(dossier, G2, PASSES_G1, MODELE_2)


@pytest.mark.parametrize(
    "faute",
    [
        _sans_bloc,
        _refus_d_une_ligne,
        _deux_blocs,
        _bloc_illisible,
        _bloc_sans_passes,
        _passe_sans_origine,
        _options_pas_une_liste,
        _option_sans_nom,
        _aucune_option,
        _nom_absent_du_texte_brut,
        _modele_sans_famille,
        _modele_famille_vide,
        _appel_echoue,
        _appel_inacheve,
        _meme_empreinte,
    ],
    ids=lambda f: f.__name__.strip("_"),
)
def test_c9_3_chaque_refus_rend_1_nomme_le_generateur_et_n_ecrit_rien(
    faute, tmp_path, cfg, capsys
):
    """C9-3 : le générateur 2 est fautif, le générateur 1 conforme. Code 1, la sortie nomme
    le générateur 2, et le squelette n'est pas écrit."""
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = faute(dossier)
    chemin = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 1, vu.texte
    assert G2 in vu.texte, vu.texte
    assert not chemin.exists()


def test_c9_3_le_refus_du_seul_generateur_de_b1_est_nomme(tmp_path, cfg, capsys):
    """C9-3 : un générateur dont la sortie est un refus ne compte pas, même seul : code 1, le
    générateur nommé, rien d'écrit."""
    s2, r2 = _refus_d_une_ligne(tmp_path / "r03")
    chemin = tmp_path / "r03" / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin, [(G2, s2, r2)])
    assert vu.code == 1 and G2 in vu.texte, vu.texte
    assert not chemin.exists()


def test_c9_3_erreurs_d_usage_rendent_2_sans_rien_ecrire(tmp_path, cfg, capsys):
    """C9-3 : code 2 sans `--generateur`, pour un même `NOM` deux fois, pour une sortie ou un
    rapport introuvable, pour un rapport qui n'est pas une table JSON ; rien d'écrit. Témoins :
    l'action existe (son aide rend 0), et la même commande aux pièces justes rend 0."""
    assert lancer(capsys, "squelette", "--help").code == 0
    dossier = tmp_path / "r03"
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2)
    liste = dossier / "rapport-liste.json"
    liste.write_text(json.dumps([{"model": MODELE_2}]) + "\n", encoding="utf-8")
    chemin = dossier / "squelette.yaml"
    cas = {
        "sans generateur": [],
        "nom deux fois": [(G1, s1, r1), (G1, s2, r2)],
        "sortie introuvable": [(G1, s1, r1), (G2, dossier / "absente.txt", r2)],
        "rapport introuvable": [(G1, s1, r1), (G2, s2, dossier / "absent.json")],
        "rapport en liste": [(G1, s1, r1), (G2, s2, liste)],
    }
    for nom_du_cas, gens in cas.items():
        vu = squelette(capsys, cfg, chemin, gens)
        assert vu.code == 2, (nom_du_cas, vu.texte)
        assert not chemin.exists(), nom_du_cas
    vu = squelette(capsys, cfg, chemin, [(G1, s1, r1), (G2, s2, r2)])
    assert vu.code == 0 and chemin.is_file(), vu.texte


# ---------------------------------------------------------------- C9-7 · le reste


def test_c9_7_les_neuf_actions_repondent(capsys):
    """C9-7 : les sept actions de `empire cartes` répondent toujours, et les deux neuves
    prennent `--config`."""
    for action in (*ACTIONS, "p3"):
        assert lancer(capsys, action, "--help").code == 0, action
    for action in ("squelette", "relier"):
        aide = lancer(capsys, action, "--help")
        assert aide.code == 0 and "--config" in aide.out, (action, aide.texte)


IMPORTS_INTERDITS = {
    "subprocess", "socket", "urllib", "http", "requests", "httpx", "multiprocessing",
    "hermes_cli",
}  # fmt: skip


def test_c9_7_le_module_du_squelette_n_importe_ni_processus_ni_reseau_ni_hermes():
    """C9-7 et « Les fichiers du paquet » : `decision/squelette.py` existe et n'importe aucun
    module de processus, de réseau, ni `hermes_cli`."""
    assert MODULE.is_file(), f"{MODULE} absent"
    arbre = ast.parse(MODULE.read_text(encoding="utf-8"))
    fautes = []
    for noeud in ast.walk(arbre):
        noms: list[str] = []
        if isinstance(noeud, ast.Import):
            noms = [a.name for a in noeud.names]
        elif isinstance(noeud, ast.ImportFrom) and noeud.level == 0:
            noms = [noeud.module or ""]
        fautes += [
            f"{MODULE.name}:{noeud.lineno} import {n}"
            for n in noms
            if n.split(".")[0] in IMPORTS_INTERDITS
        ]
    assert fautes == []
