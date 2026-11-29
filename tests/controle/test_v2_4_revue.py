"""V2-4 · V24-7 et V24-8 : le rejeu vient du paquet (PI-10, K3) ; la grille du jugé (R36, K2).

Spécification : [source privée], V24-7 et V24-8.
Interface : `completer_paquet(paquet, *, rejeux, audit, harnais)` rend une copie du paquet ;
`trancher(verdict, paquet, reglages)` rend `statut`, `constats`, `raison`, `lot`,
`harnais_commit`, `modele_juge` ; `skills_de_la_revue(reglages, general)` rend les skills de
la carte de revue, passés par `--skill` à `kanban create`.

Le Contrôleur ne rejoue rien lui-même (son profil coupe `terminal` et `file`) : un verdict
`passe` sans rejeu complet au paquet, ou qui cite un rejeu absent, donne `humain_requis`.
"""

from __future__ import annotations

import copy

import pytest

from .aides import avec, carte, exemple, nom_de_la_grille, plan, routine_passage

HARNAIS = {"harnais_commit": "a" * 40, "modele_juge": "meta/muse-ember"}
REJEU = {"commande": "pytest -q tests/a.py", "code": 0, "sortie": "3 passed"}
CONSTAT = {
    "severite": "P2",
    "constat": "le titre ne dit pas l'effet",
    "preuve": "livrable.md, ligne 1",
    "cause": "rédaction",
}
AUDIT = {
    "detecteur": "relecture_sans_ouverture",
    "severite": "P1",
    "constat": "docs/b.md déclaré relu, jamais ouvert",
    "preuve": "trace : aucun read_file de docs/b.md",
    "cause": "compte rendu contre trace",
}


def _paquet(**plus) -> dict:
    base = {
        "revue": {"id": "revue-t1", "intensite": 2, "couches": [1, 2]},
        "carte": {"id": "t1", "titre": "Le rythme", "corps": "Le texte."},
        "artefact": [],
        "preuves": [],
        "grille": {"skills": ["grille-controleur"]},
        "rejeux": [],
        "audit": [],
        "harnais": dict(HARNAIS),
    }
    base.update(plus)
    return base


def _verdict(statut: str = "passe", constats=None, **plus) -> dict:
    return {"statut": statut, "constats": list(constats or []), **plus}


# ---------------------------------------------------------------- V24-7, completer_paquet


def test_v24_7_completer_paquet_rend_une_copie(controle):
    """V24-7 : une copie qui porte `rejeux`, `audit` et `harnais` ; l'original ne change pas."""
    original = {
        k: v for k, v in _paquet().items() if k not in ("rejeux", "audit", "harnais")
    }
    temoin = copy.deepcopy(original)
    complet = controle.completer_paquet(
        original, rejeux=[dict(REJEU)], audit=[dict(AUDIT)], harnais=dict(HARNAIS)
    )
    assert original == temoin
    assert complet["rejeux"] == [REJEU]
    assert complet["audit"] == [AUDIT]
    assert complet["harnais"] == HARNAIS
    assert {k: complet[k] for k in temoin} == temoin


@pytest.mark.parametrize("commande", [None, "", "   ", 3])
def test_v24_7_un_rejeu_sans_commande_est_refuse(controle, commande):
    """V24-7 : un rejeu dont `commande` n'est pas un texte non vide lève `RefusControle`."""
    with pytest.raises(controle.RefusControle):
        controle.completer_paquet(
            _paquet(),
            rejeux=[{"commande": commande, "code": 0, "sortie": ""}],
            audit=[],
            harnais=dict(HARNAIS),
        )


# ---------------------------------------------------------------- V24-7, trancher


def test_v24_7_passe_avec_son_rejeu_reste_passe(controle, reglages):
    """V24-7, point 5 : `passe`, un rejeu complet au paquet et cité : `passe`, lot `accepte`,
    le commit et le juge recopiés du paquet ; blancs réduits pour la citation."""
    verdict = _verdict(preuves_rejouees=["pytest  -q   tests/a.py"])
    rendu = controle.trancher(verdict, _paquet(rejeux=[dict(REJEU)]), reglages)
    assert rendu["statut"] == "passe"
    assert rendu["lot"] == "accepte"
    assert rendu["harnais_commit"] == HARNAIS["harnais_commit"]
    assert rendu["modele_juge"] == HARNAIS["modele_juge"]


def test_v24_7_passe_sans_rejeu_donne_humain_requis(controle, reglages):
    """V24-7, point 4 : `passe` sans aucun rejeu complet au paquet : `humain_requis`, aucun
    lot, une raison."""
    rendu = controle.trancher(_verdict(), _paquet(), reglages)
    assert rendu["statut"] == "humain_requis"
    assert rendu["lot"] is None
    assert isinstance(rendu["raison"], str) and rendu["raison"].strip()


def test_v24_7_un_rejeu_sans_sa_sortie_n_est_pas_complet(controle, reglages):
    """V24-7, points 3 et 4 : un rejeu sans `sortie`, cité ou non, ne fonde pas un `passe`."""
    sans_sortie = {"commande": "pytest -q tests/a.py", "code": 0}
    for verdict in (_verdict(), _verdict(preuves_rejouees=["pytest -q tests/a.py"])):
        rendu = controle.trancher(verdict, _paquet(rejeux=[sans_sortie]), reglages)
        assert rendu["statut"] == "humain_requis", verdict


@pytest.mark.parametrize("statut", ["passe", "ecarts"])
def test_v24_7_un_rejeu_cite_absent_du_paquet(controle, reglages, statut):
    """V24-7, point 3 : une commande de `preuves_rejouees` absente des rejeux du paquet :
    `humain_requis`, la raison nomme la commande, même sous `ecarts`."""
    constats = [CONSTAT] if statut == "ecarts" else []
    verdict = _verdict(statut, constats, preuves_rejouees=["make check"])
    rendu = controle.trancher(verdict, _paquet(rejeux=[dict(REJEU)]), reglages)
    assert rendu["statut"] == "humain_requis"
    assert "make check" in rendu["raison"]


def test_v24_7_l_audit_l_emporte_sur_le_juge(controle, reglages):
    """V24-7, point 2 : un audit non vide donne `ecarts`, lot `refuse`, les constats de
    l'audit ajoutés à ceux du verdict ; le déterministe garde."""
    verdict = _verdict("passe", [], preuves_rejouees=["pytest -q tests/a.py"])
    rendu = controle.trancher(
        verdict, _paquet(rejeux=[dict(REJEU)], audit=[dict(AUDIT)]), reglages
    )
    assert rendu["statut"] == "ecarts"
    assert rendu["lot"] == "refuse"
    assert AUDIT in rendu["constats"]
    ecarts = _verdict("ecarts", [CONSTAT])
    rendu = controle.trancher(ecarts, _paquet(audit=[dict(AUDIT)]), reglages)
    assert rendu["constats"] == [CONSTAT, AUDIT]


def test_v24_7_refus_du_verdict_et_du_paquet(controle, reglages):
    """V24-7, point 1 : un verdict invalide (`lot_du_verdict`) ou un paquet sans `harnais`
    lève `RefusControle` ; ce dernier nomme `harnais`."""
    with pytest.raises(controle.RefusControle):
        controle.trancher(_verdict("bon"), _paquet(rejeux=[dict(REJEU)]), reglages)
    sans = _paquet(rejeux=[dict(REJEU)])
    del sans["harnais"]
    with pytest.raises(controle.RefusControle, match="harnais"):
        controle.trancher(_verdict(), sans, reglages)


def test_v24_7_trancher_ne_touche_pas_ses_entrees(controle, reglages):
    """V24-7 : le verdict et le paquet sont les mêmes avant et après."""
    verdict = _verdict("ecarts", [CONSTAT], preuves_rejouees=["pytest -q tests/a.py"])
    paquet = _paquet(rejeux=[dict(REJEU)], audit=[dict(AUDIT)])
    temoins = copy.deepcopy((verdict, paquet))
    controle.trancher(verdict, paquet, reglages)
    assert (verdict, paquet) == temoins


# ---------------------------------------------------------------- V24-8, la grille du jugé

GRILLES = ["grille-poste", "grille-chasseur", "verif-x"]


def test_v24_8_skills_de_la_revue(controle, reglages):
    """V24-8 : la grille commune, les skills hors grilles, puis `grille-<général>` s'il est
    posé ; jamais la grille d'un autre ; sous `[]`, la seule grille commune."""
    r = avec(reglages, "profils.controleur_skills", GRILLES)
    grille = controle.GRILLE
    assert controle.skills_de_la_revue(r, "chasseur") == [
        grille,
        "verif-x",
        "grille-chasseur",
    ]
    assert controle.skills_de_la_revue(r, "juriste") == [grille, "verif-x"]
    vide = avec(reglages, "profils.controleur_skills", [])
    assert controle.skills_de_la_revue(vide, "chasseur") == [grille]


def _skills_de(argv: list[str]) -> list[str]:
    return [argv[i + 1] for i, x in enumerate(argv) if x == "--skill"]


def test_v24_8_la_commande_de_la_routine_porte_la_grille_du_juge(banc):
    """V24-8 (R36) : la commande `kanban create` de chaque carte tirée passe par `--skill` les
    skills de la revue du général jugé."""
    config = banc.ecrire_config(
        avec(exemple(), "profils.controleur_skills", GRILLES), nom="grilles.yaml"
    )
    banc.cartes(
        [
            carte("t1", routine_passage(), "chasseur"),
            carte("t5", routine_passage(), "juriste"),
        ]
    )
    sortie = plan(banc.lancer(config_=config))
    par_carte = {argv[-1]: _skills_de(argv) for argv in sortie["commandes"]}
    grille = nom_de_la_grille()
    assert par_carte == {
        "revue-t1": [grille, "verif-x", "grille-chasseur"],
        "revue-t5": [grille, "verif-x"],
    }
