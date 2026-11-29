"""A3-12 · Les vingt et une clés de R39 : deux valeurs, deux comportements.

Chaque essai `test_r39_<racine>__<cle>` joue le même cas avec deux valeurs et vérifie deux
comportements attendus et différents (tableau d'A3-12) ; le reste des réglages est celui de
l'exemple. Le test de lecture parcourt l'arbre syntaxique de `src/empire_harnais/controle/` et
y trouve chaque nom pointé en chaîne littérale, hors docstring (`[source privée]`).
"""

from __future__ import annotations

import ast
import shutil

import pytest

from .aides import (
    CONTROLEUR,
    EXECUTANTS,
    GRAINE,
    MODULE,
    Banc,
    argv_attendu,
    avec,
    carte,
    dossier_de_la_grille,
    fiche,
    nom_de_la_grille,
    plan,
    routine_passage,
)

CLES_R39 = (
    "controle.adverse",
    "controle.couches_actives",
    "controle.criteres_intensite",
    "controle.echantillon",
    "controle.intensite_defaut",
    "controle.intensite_initiale_general",
    "controle.intensite_max_bot_non_releve",
    "controle.passage",
    "controle.routine",
    "controle.selection_aveugle",
    "controle.zone_dangereuse",
    "revue.relecteurs_code",
    "revue.relecteurs_livrables_clients",
    "revue.severites",
    "revue.statuts",
    "revue.verdict_global",
    "profils.controleur",
    "profils.controleur_skills",
    "modeles.controleur",
    "modeles.juge_goal",
    "modeles.executants",
)

A, R = "accepte", "refuse"
CTRL = {"profil": "controleur", "modele": CONTROLEUR}
ZAI = {"profil": "verif-zai", "modele": "z-ai/glm-5"}
PASSE = {"statut": "passe", "constats": []}
CONSTAT = {"severite": "P3", "constat": "c", "preuve": "p", "cause": "k"}


def _adverses(plan_revue: dict) -> list[dict]:
    return [e for e in plan_revue.get("entrees", []) if 3 in e["couches"]]


# ---------------------------------------------------------------- controle.*


def test_r39_controle__adverse(controle, reglages):
    """`controle.adverse` : intensité 3, couche 3 active, un relecteur d'une autre famille."""
    un = avec(
        reglages, "controle.adverse", {"relecteurs_min": 1, "autres_familles": True}
    )
    plan_un = controle.plan_revue(3, un, [CTRL], auteur="chasseur")
    assert len(plan_un["entrees"]) == 1 and plan_un.get("statut") != "humain_requis"
    deux = avec(
        reglages, "controle.adverse", {"relecteurs_min": 2, "autres_familles": True}
    )
    plan_deux = controle.plan_revue(3, deux, [CTRL], auteur="chasseur")
    assert plan_deux["statut"] == "humain_requis" and "1 sur 2" in plan_deux["raison"]


def test_r39_controle__couches_actives(controle, reglages):
    """`controle.couches_actives` : intensité 3, deux relecteurs disponibles."""
    trois = avec(reglages, "controle.couches_actives", [1, 2, 3])
    assert (
        len(_adverses(controle.plan_revue(3, trois, [CTRL, ZAI], auteur="chasseur")))
        == 2
    )
    deux = avec(reglages, "controle.couches_actives", [1, 2])
    assert _adverses(controle.plan_revue(3, deux, [CTRL, ZAI], auteur="chasseur")) == []


def test_r39_controle__criteres_intensite(controle, reglages):
    """`controle.criteres_intensite` : une fiche sans texte pour `volume`."""
    f = fiche("livrable")
    del f["criteres"]["volume"]
    avec_volume = avec(reglages, "controle.criteres_intensite", ["impact", "volume"])
    with pytest.raises(ValueError, match="intensité non justifiée") as refus:
        controle.intensite(f, avec_volume)
    assert "volume" in str(refus.value)
    sans_volume = avec(
        reglages, "controle.criteres_intensite", ["impact", "reversibilite"]
    )
    assert controle.intensite(f, sans_volume) == 2


def test_r39_controle__echantillon(controle, reglages):
    """`controle.echantillon` : six cartes d'intensité 1 d'un général, hors zone, graine fixe."""
    cartes = [carte(f"t{i}", routine_passage()) for i in range(6)]
    un = controle.tirer(
        cartes, avec(reglages, "controle.echantillon", 1), graine=GRAINE
    )
    trois = controle.tirer(
        cartes, avec(reglages, "controle.echantillon", 3), graine=GRAINE
    )
    assert len(un["tirees"]) == 1
    assert len(trois["tirees"]) == 3


def test_r39_controle__intensite_defaut(controle, reglages):
    """`controle.intensite_defaut` : une fiche `livrable` sans intensité fixée."""
    table = dict(reglages["controle"]["intensite_defaut"])
    deux = avec(reglages, "controle.intensite_defaut", {**table, "livrable": 2})
    trois = avec(reglages, "controle.intensite_defaut", {**table, "livrable": 3})
    assert controle.intensite(fiche("livrable"), deux) == 2
    assert controle.intensite(fiche("livrable"), trois) == 3


def test_r39_controle__intensite_initiale_general(controle, reglages, tmp_path):
    """`controle.intensite_initiale_general` : un général sans historique."""
    chemin = tmp_path / "historique.jsonl"
    renforce = avec(reglages, "controle.intensite_initiale_general", "renforce")
    normal = avec(reglages, "controle.intensite_initiale_general", "normal")
    assert controle.etat(chemin, "neuf", renforce) == "renforce"
    assert controle.etat(chemin, "neuf", normal) == "normal"


def test_r39_controle__intensite_max_bot_non_releve(controle, reglages):
    """`controle.intensite_max_bot_non_releve` : une carte d'intensité 2, profil non relevé."""
    un = avec(reglages, "controle.intensite_max_bot_non_releve", 1)
    with pytest.raises(ValueError):
        controle.intensite(fiche("livrable"), un, releve=False)
    deux = avec(reglages, "controle.intensite_max_bot_non_releve", 2)
    assert controle.intensite(fiche("livrable"), deux, releve=False) == 2


def test_r39_controle__passage(controle, reglages):
    """`controle.passage` : la séquence S3, depuis normal."""
    s3 = [A, R, A, A, R]
    deux = avec(reglages, "controle.passage.vers_renforce", {"refus": 2, "sur": 5})
    trois = avec(reglages, "controle.passage.vers_renforce", {"refus": 3, "sur": 5})
    assert controle.passer(s3, deux, depart="normal")[-1] == "renforce"
    assert controle.passer(s3, trois, depart="normal")[-1] == "normal"


def test_r39_controle__routine(controle, reglages):
    """`controle.routine` : une fiche `routine`, phase `passage`, hors zone."""
    f = routine_passage()
    cartes = [carte("r1", f)]
    un = avec(reglages, "controle.routine", {"creation": 2, "passage": 1})
    assert controle.intensite(f, un) == 1
    assert controle.tirer(cartes, un, graine=GRAINE)["tirees"] == ["r1"]
    deux = avec(reglages, "controle.routine", {"creation": 2, "passage": 2})
    assert controle.intensite(f, deux) == 2
    sortie = controle.tirer(cartes, deux, graine=GRAINE)
    assert sortie["tirees"] == [] and "r1" in sortie["porte_p7"]


def test_r39_controle__selection_aveugle(controle, reglages):
    """`controle.selection_aveugle` : la livraison pour une version, la finition pour l'autre,
    le reste égal."""
    versions = [
        {
            "livrable": "v1",
            "auteur": "a1",
            "profil": "p1",
            "modele": "m1",
            "trajectoire": "t1",
        },
        {
            "livrable": "v2",
            "auteur": "a2",
            "profil": "p2",
            "modele": "m2",
            "trajectoire": "t2",
        },
    ]
    _, correspondance = controle.presenter("demande", ["source"], versions, GRAINE)
    premiere = next(e for e, i in correspondance.items() if i == 0)
    seconde = next(e for e, i in correspondance.items() if i == 1)
    jugements = {c: "égal" for c in reglages["controle"]["selection_aveugle"]}
    jugements.update({"livraison": premiere, "finition": seconde})
    reste = ["conformite", "fidelite_sources", "coherence", "aptitude"]
    livraison = avec(
        reglages, "controle.selection_aveugle", ["livraison", *reste, "finition"]
    )
    finition = avec(
        reglages, "controle.selection_aveugle", ["finition", *reste, "livraison"]
    )
    assert controle.departager(jugements, livraison) == premiere
    assert controle.departager(jugements, finition) == seconde


def test_r39_controle__zone_dangereuse(controle, reglages):
    """`controle.zone_dangereuse` : quatre cartes en zone dangereuse, graine fixe."""
    cartes = [carte(f"z{i}", routine_passage(zone_dangereuse=True)) for i in range(4)]
    plein = controle.tirer(
        cartes, avec(reglages, "controle.zone_dangereuse", 1.0), graine=GRAINE
    )
    moitie = controle.tirer(
        cartes, avec(reglages, "controle.zone_dangereuse", 0.5), graine=GRAINE
    )
    assert len(plein["tirees"]) == 4
    assert len(moitie["tirees"]) == 2


# ---------------------------------------------------------------- revue.*


def test_r39_revue__relecteurs_code(controle, reglages):
    """`revue.relecteurs_code` : une carte de genre `code`, intensité 2."""
    dispo = [CTRL, ZAI]
    deux = avec(
        reglages, "revue.relecteurs_code", {"nombre": 2, "axes": 2, "fusion": False}
    )
    un = avec(
        reglages, "revue.relecteurs_code", {"nombre": 1, "axes": 2, "fusion": False}
    )
    assert (
        len(
            controle.plan_revue(2, deux, dispo, auteur="chasseur", genre="code")[
                "entrees"
            ]
        )
        == 2
    )
    assert (
        len(
            controle.plan_revue(2, un, dispo, auteur="chasseur", genre="code")[
                "entrees"
            ]
        )
        == 1
    )


def test_r39_revue__relecteurs_livrables_clients(controle, reglages):
    """`revue.relecteurs_livrables_clients` : un livrable client, trois verdicts `passe`."""
    base = dict(reglages["revue"]["relecteurs_livrables_clients"])
    humain = avec(
        reglages,
        "revue.relecteurs_livrables_clients",
        {**base, "fait_par_humain": True},
    )
    machine = avec(
        reglages,
        "revue.relecteurs_livrables_clients",
        {**base, "fait_par_humain": False},
    )
    assert (
        controle.consolider([PASSE] * 3, humain, genre="livrable_client")["statut"]
        == "humain_requis"
    )
    assert (
        controle.consolider([PASSE] * 3, machine, genre="livrable_client")["statut"]
        == "passe"
    )


def test_r39_revue__severites(controle, reglages):
    """`revue.severites` : un constat `P3`."""
    verdict = {"statut": "ecarts", "constats": [CONSTAT]}
    assert (
        controle.lot_du_verdict(
            verdict, avec(reglages, "revue.severites", ["P0", "P1", "P2", "P3"])
        )
        == R
    )
    with pytest.raises(ValueError):
        controle.lot_du_verdict(
            verdict, avec(reglages, "revue.severites", ["P0", "P1"])
        )


def test_r39_revue__statuts(controle, reglages):
    """`revue.statuts` : un verdict `humain_requis`."""
    verdict = {"statut": "humain_requis", "constats": []}
    avec_humain = avec(reglages, "revue.statuts", ["passe", "ecarts", "humain_requis"])
    assert controle.lot_du_verdict(verdict, avec_humain) is None
    with pytest.raises(ValueError):
        controle.lot_du_verdict(
            verdict, avec(reglages, "revue.statuts", ["passe", "ecarts"])
        )


def test_r39_revue__verdict_global(controle, reglages):
    """`revue.verdict_global` : un verdict sans statut."""
    verdict = {"constats": []}
    with pytest.raises(ValueError):
        controle.lot_du_verdict(verdict, avec(reglages, "revue.verdict_global", True))
    assert (
        controle.lot_du_verdict(verdict, avec(reglages, "revue.verdict_global", False))
        is None
    )


# ---------------------------------------------------------------- profils.*


@pytest.mark.parametrize("profil", ["controleur", "verif"])
def test_r39_profils__controleur(reglages, tmp_path, profil):
    """`profils.controleur` : une carte tirée, passage avec `--executer` ; `controleur` donne
    `--assignee controleur`, `verif` donne `--assignee verif`."""
    racine = tmp_path / profil
    racine.mkdir()
    banc = Banc(racine)
    config_ = banc.ecrire_config(
        avec(reglages, "profils.controleur", profil), "essai.yaml"
    )
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    plan(banc.lancer("--executer", config_=config_))
    (appel,) = banc.appels()
    argv_attendu(appel["argv"], "t1", profil, [nom_de_la_grille()])


def test_r39_profils__controleur_skills(controle, reglages, tmp_path):
    """`profils.controleur_skills` : des pièces synthétiques qui n'ont que la grille."""
    grille = dossier_de_la_grille()
    profil = tmp_path / "controleur"
    shutil.copytree(grille, profil / "skills" / "empire" / grille.name)
    controle.verifier_skills(profil, avec(reglages, "profils.controleur_skills", []))
    with pytest.raises(ValueError, match="verif-x"):
        controle.verifier_skills(
            profil, avec(reglages, "profils.controleur_skills", ["verif-x"])
        )


# ---------------------------------------------------------------- modeles.*


def _modeles(reglages: dict, **valeurs) -> dict:
    r = reglages
    for cle, valeur in valeurs.items():
        r = avec(r, f"modeles.{cle}", valeur)
    return r


def test_r39_modeles__controleur(controle, reglages):
    """`modeles.controleur` : exécutants `xiaomi/mimo-v2.6-pro`."""
    with pytest.raises(ValueError):
        controle.verifier_familles(
            _modeles(reglages, executants=EXECUTANTS, controleur="xiaomi/autre")
        )
    accepte = controle.verifier_familles(
        _modeles(reglages, executants=EXECUTANTS, controleur=CONTROLEUR)
    )
    assert accepte["controleur"] == "meta"


def test_r39_modeles__juge_goal(controle, reglages):
    """`modeles.juge_goal` : contrôleur `meta/muse-ember`, exécutants `xiaomi/mimo-v2.6-pro`."""
    base = _modeles(reglages, executants=EXECUTANTS, controleur=CONTROLEUR)
    assert (
        controle.verifier_familles(avec(base, "modeles.juge_goal", "controleur"))[
            "juge_goal"
        ]
        == "meta"
    )
    with pytest.raises(ValueError):
        controle.verifier_familles(avec(base, "modeles.juge_goal", EXECUTANTS))


def test_r39_modeles__executants(controle, reglages):
    """`modeles.executants` : contrôleur `meta/muse-ember`."""
    base = _modeles(reglages, controleur=CONTROLEUR, juge_goal="controleur")
    assert (
        controle.verifier_familles(avec(base, "modeles.executants", EXECUTANTS))[
            "controleur"
        ]
        == "meta"
    )
    with pytest.raises(ValueError):
        controle.verifier_familles(avec(base, "modeles.executants", "meta/autre"))


# ---------------------------------------------------------------- la lecture littérale


def _docstrings(arbre: ast.AST) -> set[int]:
    ids = set()
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if isinstance(corps, list) and corps and isinstance(corps[0], ast.Expr):
            valeur = corps[0].value
            if isinstance(valeur, ast.Constant) and isinstance(valeur.value, str):
                ids.add(id(valeur))
    return ids


def _chaines_du_module() -> set[str]:
    fichiers = [f for f in sorted(MODULE.rglob("*.py")) if "__pycache__" not in f.parts]
    assert fichiers, f"aucun fichier Python sous {MODULE}"
    chaines = set()
    for fichier in fichiers:
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        exclus = _docstrings(arbre)
        for noeud in ast.walk(arbre):
            if (
                isinstance(noeud, ast.Constant)
                and isinstance(noeud.value, str)
                and id(noeud) not in exclus
            ):
                chaines.add(noeud.value)
    return chaines


@pytest.mark.parametrize("cle", CLES_R39)
def test_a3_12_chaque_cle_se_lit_par_son_nom_pointe_en_litteral(cle):
    """A3-12 : chaque clé se lit par son nom pointé entier, en littéral, dans le code de
    `src/empire_harnais/controle/`, hors des docstrings."""
    chaines = _chaines_du_module()
    assert any(c == cle or c.startswith(cle + ".") for c in chaines), cle


def test_a3_12_vingt_et_une_cles_vingt_et_un_essais():
    """A3-12 : chaque clé de `cles_R39` a son essai `test_r39_<racine>__<cle>` ici."""
    noms = set(globals())
    for cle in CLES_R39:
        racine, _, reste = cle.partition(".")
        assert f"test_r39_{racine}__{reste}" in noms, cle
    assert len(CLES_R39) == 21
