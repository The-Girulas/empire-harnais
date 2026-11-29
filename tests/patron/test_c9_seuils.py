"""C9 · Les refus de R67, chacun sur une fiche reliée à ses générateurs (C9-6).

Spécification : `[source privée]` de la campagne. R67 (`[source privée]`) :
« `controle-etape` refuse une fiche sans palier ni décideur ni échéance, une D2 à moins de cinq
options ou deux générateurs, un archétype oublié sans raison, une pondération de 1 à 10 ».

Chaque fiche vient de la chaîne de C9-5 (deux sorties de générateurs, le squelette, la fiche de
la proposante, `relier`) ; un seul seuil y est rompu. Le refus doit nommer ce seuil, et aucun
manque ne doit toucher le lien : un refus qui ne tiendrait qu'à un lien rompu ne prouve pas le
seuil. Les refus eux-mêmes existent depuis A6-7 (`test_j2_refus_decision.py`), sur des fiches
non reliées ; ces tests sont rouges tant que la chaîne de C9 manque.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from cartes.test_c9_pieces import (
    ABANDONNER,
    ATTENDRE,
    COUVRIR,
    DELEGUER,
    G1,
    G2,
    GARDER,
    MODELE_1,
    MODELE_2,
    TETE,
    chaine,
    controle_etape,
    ecrire_generateur,
    ecrire_yaml,
    lire_yaml,
    option,
)

# Les mots d'un manque du lien (decision/generateurs.py) : aucun ne doit paraître.
MOTS_DU_LIEN = (
    "sortie absente",
    "fichier de sortie",
    "empreinte",
    "generateur absent",
    "aucune option attribuée",
    "non déclaré dans generateurs",
    "passe absente",
)


def _sans(champ: str) -> Callable[[dict], None]:
    def faute(fiche: dict) -> None:
        del fiche[champ]

    faute.__name__ = f"sans_{champ}"
    return faute


def _archetype_oublie(fiche: dict) -> None:
    """`inverse`, qu'aucune option ne porte, n'est plus écarté."""
    assert "inverse" not in {o.get("archetype") for o in fiche["options"]}
    fiche["archetypes_ecartes"] = [
        e for e in fiche["archetypes_ecartes"] if e["archetype"] != "inverse"
    ]


def _archetype_sans_raison(fiche: dict) -> None:
    """`inverse` reste écarté, sans raison."""
    fiche["archetypes_ecartes"] = [
        {**e, "raison": ""} if e["archetype"] == "inverse" else e
        for e in fiche["archetypes_ecartes"]
    ]


def _importance_1_10(fiche: dict) -> None:
    fiche["ponderation"] = {"methode": "importance_1_10"}


# (faute sur la fiche reliée, mots dont l'un au moins doit être dans un même manque)
FAUTES_SUR_LA_FICHE: list[tuple[Callable[[dict], None], tuple[str, ...]]] = [
    (_sans("palier"), ("palier",)),
    (_sans("decideur"), ("decideur",)),
    (_sans("echeance"), ("echeance",)),
    (_archetype_oublie, ("inverse",)),
    (_archetype_sans_raison, ("inverse",)),
    (_importance_1_10, ("importance de 1 à 10",)),
]


def _refuse_pour(manques: list[str], mots: tuple[str, ...]) -> None:
    assert manques, "controle-etape accepte la fiche fautive"
    assert any(all(m.lower() in ligne.lower() for m in mots) for ligne in manques), (
        mots,
        manques,
    )
    du_lien = [x for x in manques if any(m in x.lower() for m in MOTS_DU_LIEN)]
    assert du_lien == [], du_lien


@pytest.mark.parametrize(
    ("faute", "mots"),
    FAUTES_SUR_LA_FICHE,
    ids=[f.__name__.strip("_") for f, _ in FAUTES_SUR_LA_FICHE],
)
def test_c9_6_un_seuil_rompu_sur_la_fiche_reliee_est_refuse_pour_lui(
    faute, mots, tmp_path, capsys
):
    """C9-6 : la fiche reliée est d'abord acceptée (code 0, aucun manque) ; le seuil rompu
    seul, `controle-etape` rend 1, un manque nomme le seuil, aucun ne touche le lien."""
    reliee, cfg = chaine(tmp_path, capsys)
    code, manques = controle_etape(capsys, reliee, cfg)
    assert (code, manques) == (0, []), manques

    fiche: dict[str, Any] = lire_yaml(reliee)
    faute(fiche)
    fautive = ecrire_yaml(reliee.with_name("fiche-fautive.yaml"), fiche)
    code, manques = controle_etape(capsys, fautive, cfg)
    assert code == 1, manques
    _refuse_pour(manques, mots)


def test_c9_6_une_d2_a_quatre_options_est_refusee_pour_le_nombre(tmp_path, capsys):
    """C9-6 : deux générateurs qui n'apportent que quatre options en tout (trois et une) ;
    la fiche reliée est refusée, un manque nomme `options` et le minimum de 5, aucun ne touche
    le lien."""
    dossier = tmp_path / "r03"
    passes_g1 = [
        {
            "origine": "objectif_par_objectif",
            "options": [
                option(GARDER, "statu_quo"),
                option(TETE, "essai"),
                option(ATTENDRE, "attendre"),
            ],
        },
        {"origine": "ideal_d_abord", "options": []},
    ]
    passes_g2 = [
        {"origine": "objectif_par_objectif", "options": [option(DELEGUER, "deleguer")]},
        {"origine": "ideal_d_abord", "options": []},
        {"origine": "archetypes", "options": []},
    ]
    s1, r1 = ecrire_generateur(dossier, G1, passes_g1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, passes_g2, MODELE_2)
    reliee, cfg = chaine(tmp_path, capsys, [(G1, s1, r1), (G2, s2, r2)])
    assert len(lire_yaml(reliee)["options"]) == 4
    code, manques = controle_etape(capsys, reliee, cfg)
    assert code == 1, manques
    _refuse_pour(manques, ("options", "5"))


def test_c9_6_une_d2_a_un_seul_generateur_est_refusee_pour_le_nombre(tmp_path, capsys):
    """C9-6 : un seul générateur, cinq options ; la fiche reliée est refusée, un manque nomme
    `generateurs` et le minimum de 2, aucun ne touche le lien."""
    dossier = tmp_path / "r03"
    passes = [
        {
            "origine": "objectif_par_objectif",
            "options": [
                option(GARDER, "statu_quo"),
                option(TETE, "essai"),
                option(ATTENDRE, "attendre"),
            ],
        },
        {
            "origine": "ideal_d_abord",
            "options": [
                option(ABANDONNER, "abandonner"),
                option(COUVRIR, "se_couvrir"),
            ],
        },
        {"origine": "archetypes", "options": []},
        {"origine": "options_disparues", "options": []},
    ]
    s1, r1 = ecrire_generateur(dossier, G1, passes, MODELE_1)
    reliee, cfg = chaine(
        tmp_path, capsys, [(G1, s1, r1)], finalistes=(TETE, GARDER, ABANDONNER)
    )
    assert [g["nom"] for g in lire_yaml(reliee)["generateurs"]] == [G1]
    code, manques = controle_etape(capsys, reliee, cfg)
    assert code == 1, manques
    _refuse_pour(manques, ("generateurs", "2"))
