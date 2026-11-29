"""J2, paquet A6 : les treize clés de R39 (A6-9, A6-10), chacune essayée à deux valeurs.

Critères : `[source privée]` de la campagne ; règle commune 5 de la vague A.
Chaque `test_r39_<racine>__<cle>` joue le même cas avec deux valeurs de la clé, posées dans une
instance nommée par `--config`, et vérifie deux comportements différents, chacun attendu.

`empire patron generer-skill` (en écriture et avec `--verifier`) et `empire patron
controle-etape` appellent `contrats.incoherences` sur les réglages de l'instance avant tout :
une incohérence sort en code 2, en nommant chaque clé en cause, sans rien écrire ni juger.
Le contenu du skill reste indépendant de l'instance.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from empire_harnais.patron import cli as patron_cli

from .exemples import copie, ecrire_md, sortie_1, sortie_2, sortie_6, sortie_12
from .test_j2_refus_decision import (
    ARCHETYPES,
    OPTIONS_MIN,
    fiche,
    instance_decision,
    relier,
)

RACINE = Path(__file__).resolve().parents[2]
SKILL = RACINE / "skills" / "patron"
PORTES = [f"P{i}" for i in range(10)]


def lancer(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def instance(tmp_path: Path, texte: str, nom: str = "empire.yaml") -> str:
    """Une instance empire.yaml d'essai ; `chemins.hermes` reste dans le dossier d'essai."""
    chemin = tmp_path / nom
    chemin.write_text(
        f"chemins:\n  hermes: {tmp_path / 'hermes'}\n{texte}", encoding="utf-8"
    )
    return str(chemin)


def verifier_skill(tmp_path: Path, capsys, texte: str, nom: str) -> tuple[int, str]:
    """`generer-skill skills/patron --verifier --config <instance>` : le code et la sortie."""
    capsys.readouterr()
    code = lancer(
        "patron", "generer-skill", str(SKILL), "--verifier",
        "--config", instance(tmp_path, texte, nom),
    )  # fmt: skip
    vu = capsys.readouterr()
    return code, vu.out + vu.err


def controler(
    tmp_path: Path, capsys, donnees: dict, texte: str, nom: str
) -> tuple[int, str]:
    """`controle-etape <sortie> --json --config <instance>` : le code et la sortie."""
    capsys.readouterr()
    sortie = ecrire_md(tmp_path / f"sortie-{nom}.md", donnees)
    code = lancer(
        "patron", "controle-etape", str(sortie), "--json",
        "--journal", str(tmp_path / f"journal-{nom}.jsonl"),
        "--config", instance(tmp_path, texte, f"{nom}.yaml"),
    )  # fmt: skip
    vu = capsys.readouterr()
    return code, vu.out + vu.err


def manques(sortie: str) -> list[str]:
    return json.loads(sortie)["manques"]


# ------------------------------------------------------------------ A6-9 : l'API seule avant J2


def test_r39_patron__etapes(tmp_path, capsys):
    """A6-9 : `patron.etapes` 12, code 0 ; 11, code 2, la clé nommée."""
    assert verifier_skill(tmp_path, capsys, "patron:\n  etapes: 12\n", "a")[0] == 0
    code, sortie = verifier_skill(tmp_path, capsys, "patron:\n  etapes: 11\n", "b")
    assert code == 2 and "patron.etapes" in sortie, sortie


def test_r39_patron__mouvements(tmp_path, capsys):
    """A6-9 : `patron.mouvements` 5, code 0 ; 4, code 2, la clé nommée."""
    assert verifier_skill(tmp_path, capsys, "patron:\n  mouvements: 5\n", "a")[0] == 0
    code, sortie = verifier_skill(tmp_path, capsys, "patron:\n  mouvements: 4\n", "b")
    assert code == 2 and "patron.mouvements" in sortie, sortie


def test_r39_patron__activites_continues(tmp_path, capsys):
    """A6-9 : `patron.activites_continues` 5, code 0 ; 4, code 2, la clé nommée."""
    texte = "patron:\n  activites_continues: {}\n"
    assert verifier_skill(tmp_path, capsys, texte.format(5), "a")[0] == 0
    code, sortie = verifier_skill(tmp_path, capsys, texte.format(4), "b")
    assert code == 2 and "patron.activites_continues" in sortie, sortie


def test_r39_patron__portes(tmp_path, capsys):
    """A6-9 : `patron.portes` de P0 à P9, code 0 ; de P0 à P8, code 2, la clé nommée."""
    texte = "patron:\n  portes: [{}]\n"
    assert (
        verifier_skill(tmp_path, capsys, texte.format(", ".join(PORTES)), "a")[0] == 0
    )
    code, sortie = verifier_skill(
        tmp_path, capsys, texte.format(", ".join(PORTES[:-1])), "b"
    )
    assert code == 2 and "patron.portes" in sortie, sortie


def test_r39_patron__gardiens(tmp_path, capsys):
    """A6-9 : `patron.gardiens` `P4: [controleur]`, code 0 ; `P4: [orchestrateur]`, code 2, la
    clé nommée."""
    texte = "patron:\n  gardiens:\n    P4: [{}]\n"
    assert verifier_skill(tmp_path, capsys, texte.format("controleur"), "a")[0] == 0
    code, sortie = verifier_skill(tmp_path, capsys, texte.format("orchestrateur"), "b")
    assert code == 2 and "patron.gardiens" in sortie, sortie


def test_r39_patron__barreau_minimal(tmp_path, capsys):
    """A6-9 : `patron.barreau_minimal` `crochet`, code 0 ; `second_avis`, code 2, la clé et P1
    nommées."""
    texte = "patron:\n  barreau_minimal: {}\n"
    assert verifier_skill(tmp_path, capsys, texte.format("crochet"), "a")[0] == 0
    code, sortie = verifier_skill(tmp_path, capsys, texte.format("second_avis"), "b")
    assert code == 2 and "patron.barreau_minimal" in sortie and "P1" in sortie, sortie


# ------------------------------------------------------------------ A6-9 : les trois clés neuves


def test_r39_patron__debrief_questions(tmp_path, capsys):
    """A6-9 : `controle-etape --config` d'une sortie valide de l'étape 12 ;
    `patron.debrief_questions` 4, code 0 ; 3, code 2, la clé nommée."""
    texte = "patron:\n  debrief_questions: {}\n"
    assert controler(tmp_path, capsys, sortie_12(), texte.format(4), "a")[0] == 0
    code, sortie = controler(tmp_path, capsys, sortie_12(), texte.format(3), "b")
    assert code == 2 and "patron.debrief_questions" in sortie, sortie


def test_r39_patron__bloc_intention_lignes(tmp_path, capsys):
    """A6-9 : un ordre de mission dont `intention.but` tient sur deux lignes, quatre lignes non
    vides en tout ; `patron.bloc_intention_lignes` 3, refusé, le bloc d'intention nommé ; 4,
    accepté."""
    donnees = copie(sortie_2())
    donnees["intention"]["but"] = "un rythme tenable\nqui dure tout le trimestre"
    texte = "patron:\n  bloc_intention_lignes: {}\n"
    code, sortie = controler(tmp_path, capsys, donnees, texte.format(3), "a")
    assert code == 1 and any("intention" in m for m in manques(sortie)), sortie
    code, sortie = controler(tmp_path, capsys, donnees, texte.format(4), "b")
    assert code == 0, sortie


def test_r39_patron__premortem_soldats(tmp_path, capsys):
    """A6-9 : une fiche de décision au niveau operation, `premortem.soldats` à deux éléments ;
    `patron.premortem_soldats` 3, refusée ; 2, acceptée."""
    donnees = copie(sortie_6())
    donnees["premortem"] = {"soldats": ["soldat 1", "soldat 2"]}
    texte = "patron:\n  premortem_soldats: {}\n"
    code, sortie = controler(tmp_path, capsys, donnees, texte.format(3), "a")
    assert code == 1 and any("premortem" in m for m in manques(sortie)), sortie
    code, sortie = controler(tmp_path, capsys, donnees, texte.format(2), "b")
    assert code == 0, sortie


def test_r39_patron__classement(tmp_path, capsys):
    """A6-9 : une fiche de classement, `confiance: 0.8`, sans `tranche_par` ;
    `patron.classement.seuil_confiance` null, refusée ; 0.5, acceptée."""
    donnees = copie(sortie_1())
    donnees["confiance"] = 0.8
    del donnees["tranche_par"]
    texte = "patron:\n  classement:\n    seuil_confiance: {}\n"
    code, sortie = controler(tmp_path, capsys, donnees, texte.format("null"), "a")
    assert code == 1 and any("tranche_par" in m for m in manques(sortie)), sortie
    code, sortie = controler(tmp_path, capsys, donnees, texte.format(0.5), "b")
    assert code == 0, sortie


# ------------------------------------------------------------------ A6-10 : la décision


def test_r39_decision__options_min(tmp_path, capsys):
    """A6-10 : une fiche D2 à quatre options, deux générateurs de deux familles ;
    `decision.options_min.D2.options` 5, refusée ; 4, acceptée. La fiche est reliée à ses
    générateurs (HQ-6)."""
    donnees = relier(
        fiche(
            options=4, archetypes_options=("statu_quo", "attendre", "essai", "a_et_b")
        ),
        tmp_path,
    )
    cinq = {**OPTIONS_MIN, "D2": {**OPTIONS_MIN["D2"], "options": 5}}
    quatre = {**OPTIONS_MIN, "D2": {**OPTIONS_MIN["D2"], "options": 4}}
    code, sortie = controler(tmp_path, capsys, donnees, instance_decision(cinq), "a")
    assert code == 1 and any("options" in m for m in manques(sortie)), sortie
    code, sortie = controler(tmp_path, capsys, donnees, instance_decision(quatre), "b")
    assert code == 0, sortie


def test_r39_decision__archetypes(tmp_path, capsys):
    """A6-10 : une fiche D1 dont deux options portent `statu_quo` et `attendre`, aucun archétype
    écarté ; `decision.archetypes` aux huit de l'exemple, refusée, les six autres nommés ;
    `[statu_quo, attendre]`, acceptée. D1 exige un générateur à l'exemple : la fiche est reliée
    à ses générateurs (HQ-6)."""
    donnees = relier(
        fiche(palier="D1", options=3, archetypes_options=("statu_quo", "attendre"),
              ecarter=False),
        tmp_path,
    )  # fmt: skip
    assert donnees["archetypes_ecartes"] == []
    code, sortie = controler(tmp_path, capsys, donnees, instance_decision(), "a")
    assert code == 1, sortie
    vus = manques(sortie)
    for autre in ARCHETYPES[2:]:
        assert any(autre in m for m in vus), (autre, vus)
    deux = instance_decision(archetypes=["statu_quo", "attendre"])
    code, sortie = controler(tmp_path, capsys, donnees, deux, "b")
    assert code == 0, sortie


def test_r39_modeles__generateurs_familles(tmp_path, capsys):
    """A6-10 : une fiche D2 à cinq options, deux générateurs d'une même famille ;
    `modeles.generateurs_familles.D2` 2, refusée ; 1, acceptée. La fiche est reliée à ses
    générateurs (HQ-6)."""
    donnees = relier(fiche(familles=("famille-a", "famille-a")), tmp_path)
    code, sortie = controler(
        tmp_path,
        capsys,
        donnees,
        instance_decision(familles={"D1": 1, "D2": 2, "D3": 3}),
        "a",
    )
    assert code == 1 and any("famille" in m for m in manques(sortie)), sortie
    code, sortie = controler(
        tmp_path,
        capsys,
        donnees,
        instance_decision(familles={"D1": 1, "D2": 1, "D3": 3}),
        "b",
    )
    assert code == 0, sortie


# ------------------------------------------------------------------ A6-9 : sans rien écrire ni juger


def test_generer_skill_en_ecriture_refuse_une_instance_incoherente(tmp_path, capsys):
    """A6-9 : `generer-skill` en écriture, sur une instance incohérente : code 2, la clé
    nommée, rien d'écrit."""
    cible = tmp_path / "skills" / "patron"
    code = lancer(
        "patron", "generer-skill", str(cible),
        "--config", instance(tmp_path, "patron:\n  etapes: 11\n"),
    )  # fmt: skip
    vu = capsys.readouterr()
    assert code == 2 and "patron.etapes" in vu.out + vu.err
    assert not cible.exists()


def test_controle_etape_refuse_une_instance_incoherente_sans_juger(tmp_path, capsys):
    """A6-9 : `controle-etape` sur une instance incohérente : code 2, la clé nommée, ni jugement
    ni journal écrit."""
    sortie = ecrire_md(tmp_path / "mission.md", sortie_2())
    journal = tmp_path / "journal.jsonl"
    code = lancer(
        "patron", "controle-etape", str(sortie), "--journal", str(journal),
        "--config", instance(tmp_path, "patron:\n  mouvements: 4\n"),
    )  # fmt: skip
    vu = capsys.readouterr()
    assert code == 2 and "patron.mouvements" in vu.out + vu.err
    assert not journal.exists()


def test_le_skill_ne_depend_pas_de_l_instance(tmp_path, capsys):
    """A6-9 : le contenu du skill reste indépendant de l'instance : deux instances cohérentes
    qui diffèrent rendent le même skill."""
    from empire_harnais.patron import skill

    une, autre = tmp_path / "une" / "patron", tmp_path / "autre" / "patron"
    texte = "patron:\n  premortem_soldats: 7\n  boucle_max_tours: 5\n"
    assert lancer("patron", "generer-skill", str(une),
                  "--config", instance(tmp_path, "patron: {}\n", "a.yaml")) == 0  # fmt: skip
    assert lancer("patron", "generer-skill", str(autre),
                  "--config", instance(tmp_path, texte, "b.yaml")) == 0  # fmt: skip
    assert skill.empreinte_dossier(une) == skill.empreinte_dossier(autre)
