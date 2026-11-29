"""HQ · La fiche D2 reliée à ses générateurs (R03, R67) : les tests d'acceptation A6 à A9.

Spécification : `[source privée]` de la campagne, critères HQ-6 à HQ-8. Les mêmes mots :

- HQ-6. Dès qu'un palier exige un minimum de générateurs (`decision.options_min`, clé
  `generateurs`), chaque entrée de `generateurs` porte `sortie` (le chemin de la sortie brute du
  générateur, relatif au dossier de la fiche ou absolu) et `empreinte` (SHA-256 hexadécimal de ce
  fichier) ; chaque option et chaque finaliste porte `generateur` (le `nom` d'un générateur
  déclaré) ; chaque entrée de `passes` porte `generateur`, `sortie` et `empreinte`, et chaque
  option porte `passe` (le rang, à partir de 1, d'une passe de son générateur).
- HQ-7. À ces paliers, `controle-etape` (étape 6) et P3 refusent, en nommant le fautif : un
  fichier de sortie absent ou dont l'empreinte diffère ; un générateur déclaré sans aucune option
  attribuée ; une option ou un finaliste dont le `nom` ne figure pas dans la sortie de son
  générateur (comparaison sans égard à la casse ni aux blancs répétés) ; une option dont le `nom`
  ne figure pas dans la sortie de sa passe ; un `apport` de passe différent du nombre d'options
  attribuées à cette passe.
- HQ-8. Une fiche à un palier sans minimum de générateurs passe comme à `6b243e3`.

La fiche est une seule pièce, comme celle de B1 (`~/essais/j2-b1b3/r03/fiche.yaml`) : les champs
de l'étape 6 (`patron/contrats.yaml`, étape 6) et ceux du dossier P3 (`decision/p3.py`), dans un
fichier YAML. Elle passe les deux juges par leurs commandes : `empire patron controle-etape
<fiche> --json --config <instance>` et `empire cartes p3 --fiche <fiche> --config <instance>
--maintenant <date>`. L'instance est l'exemple `empire.yaml` du harnais, chemins sous le dossier
du test (`tests/cartes/aides.py`, `ecrire_config`) : D2 y exige 2 générateurs de 2 familles et
5 options. Le dossier P3 vient de `tests/decision/donnees.py` (`fiche_d2`), chargé par son
chemin ; ses noms d'options et de générateurs sont remplacés par ceux de ce fichier.

Lecture de l'auteur des tests, dite dans son rapport : « le rang d'une passe de son générateur »
se lit comme le rang de la passe parmi les passes de ce générateur, dans l'ordre de `passes`
(la première passe de `generateur-2` a le rang 1, quelle que soit sa place dans la liste). Les
options d'un générateur portent ainsi le rang que sa propre sortie donne à ses passes.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from cartes.aides import ecrire_config
from cartes.aides import lancer as lancer_cartes
from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron import contrats
from empire_harnais.patron.controle_etape import verifier_sortie

from .exemples import ECHEANCE, REGLAGES, copie, sortie_6
from .test_j2_refus_decision import OPTIONS_MIN, fiche, instance_decision

RACINE = Path(__file__).resolve().parents[2]


def _charger_donnees():
    """`tests/decision/donnees.py`, chargé par son chemin (comme tests/cartes/test_j2_p3.py)."""
    chemin = RACINE / "tests" / "decision" / "donnees.py"
    spec = importlib.util.spec_from_file_location("hq_donnees_decision", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DONNEES = _charger_donnees()
ISO_MAINTENANT = "2026-11-12T10:00:00Z"  # DONNEES.MAINTENANT

G1, G2 = "generateur-1", "generateur-2"
TETE = "Essayer une semaine pilote"
GARDER = "Garder le rythme actuel"
DELEGUER = "Déléguer le suivi au pilote"
# (nom, archétype, générateur, rang de la passe chez son générateur)
OPTIONS = (
    (GARDER, "statu_quo", G1, 1),
    (TETE, "essai", G1, 1),
    ("Attendre la fin du trimestre", "attendre", G1, 1),
    (DELEGUER, "deleguer", G2, 1),
    ("Couvrir avec un double planning", "se_couvrir", G2, 1),
    ("Abandonner le changement", "abandonner", G1, 2),
)
ECARTES = ("a_et_b", "inverse")
FINALISTES = ((TETE, G1), (GARDER, G1), (DELEGUER, G2))
# (générateur, origine, fichier) ; les deux dernières passes, d'origines différentes, n'apportent
# rien : la saturation de P3 (`decision.saturation_passes` 2).
PASSES = (
    (G1, "objectif_par_objectif", "passes/g1-passe-1.md"),
    (G2, "ideal_d_abord", "passes/g2-passe-1.md"),
    (G1, "objectif_par_objectif", "passes/g1-passe-2.md"),
    (G2, "ideal_d_abord", "passes/g2-passe-2.md"),
    (G1, "objectif_par_objectif", "passes/g1-passe-3.md"),
)
# Le nom de l'option en tête, écrit par son générateur avec une autre casse et des blancs
# répétés : la comparaison de HQ-7 n'en tient pas compte.
ECRIT_PAR_G1 = {TETE: "essayer une  semaine   PILOTE"}
REFUS = "Je ne peux pas produire ces options dans mon rôle : ce travail passe par une carte.\n"
RIEN_DE_NEUF = (
    "Aucune option neuve : les idées de cette passe reprennent les précédentes.\n"
)


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def outils_de_l_etape_6() -> dict:
    """Une trace pour chaque outil de l'étape 6 : exigé ou non, aucun ne manque."""
    return {
        o["id"]: f"trace de {o['id']}"
        for o in contrats.charger()["outils"]
        if 6 in o["etapes"]
    }


# ---------------------------------------------------------------- la fiche et ses pièces


def _rangs(passes) -> list[tuple[str, int]]:
    """(générateur, rang chez ce générateur) de chaque passe, dans l'ordre de `passes`."""
    vus: dict[str, int] = {}
    rangs = []
    for gen, _origine, _fichier in passes:
        vus[gen] = vus.get(gen, 0) + 1
        rangs.append((gen, vus[gen]))
    return rangs


def _texte_de_passe(noms: list[str], gen: str) -> str:
    if not noms:
        return RIEN_DE_NEUF
    ecrit = ECRIT_PAR_G1 if gen == G1 else {}
    return "".join(f"- {ecrit.get(n, n)} : une option de la passe.\n" for n in noms)


def ecrire_fiche(
    dossier: Path,
    options=OPTIONS,
    finalistes=FINALISTES,
    passes=PASSES,
    refus_de: str | None = None,
    absolue: int | None = 1,
) -> tuple[Path, dict[str, Any]]:
    """Écrit les sorties des passes et des générateurs, puis la fiche D2 conforme qui les cite ;
    rend (chemin de la fiche, fiche). `refus_de` : ce générateur a pour sortie un refus d'une
    ligne. `absolue` : l'indice de la passe dont la sortie est citée par un chemin absolu, les
    autres l'étant relativement au dossier de la fiche."""
    dossier.mkdir(parents=True, exist_ok=True)
    rangs = _rangs(passes)
    entrees_passes, textes_gen = [], {G1: "", G2: ""}
    for i, ((gen, origine, fichier), rang) in enumerate(zip(passes, rangs)):
        noms = [o[0] for o in options if (o[2], o[3]) == rang]
        chemin = dossier / fichier
        chemin.parent.mkdir(parents=True, exist_ok=True)
        texte = _texte_de_passe(noms, gen)
        chemin.write_text(texte, encoding="utf-8")
        textes_gen[gen] += f"## Passe {rang[1]}\n\n{texte}\n"
        entrees_passes.append(
            {
                "origine": origine,
                "apport": len(noms),
                "generateur": gen,
                "sortie": str(chemin) if i == absolue else fichier,
                "empreinte": sha256(chemin),
            }
        )
    generateurs = []
    for gen, famille in ((G1, "famille-a"), (G2, "famille-b")):
        relatif = (
            "generateurs/refus.txt" if gen == refus_de else f"generateurs/{gen}.md"
        )
        chemin = dossier / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            REFUS if gen == refus_de else textes_gen[gen], encoding="utf-8"
        )
        generateurs.append(
            {
                "nom": gen,
                "famille": famille,
                "sortie": relatif,
                "empreinte": sha256(chemin),
            }
        )
    donnees = _fiche_d2(options, finalistes, generateurs, entrees_passes)
    chemin = dossier / "fiche.yaml"
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin, donnees


def _fiche_d2(options, finalistes, generateurs, passes) -> dict[str, Any]:
    """Le dossier P3 complet de `donnees.fiche_d2`, avec les champs de l'étape 6 au niveau
    operation et les champs de HQ-6."""
    p3 = DONNEES.fiche_d2()
    noms_finalistes = [n for n, _ in finalistes]
    p3.update(
        {
            "options_examinees": [o[0] for o in options],
            "rejetees": {"Couvrir avec un double planning": "test de ruine échoué"},
            "choix": TETE,
            "option_en_tete": TETE,
            "passes": passes,
            "finalistes": [
                {"nom": n, "generateur": g, "consequences": ["coup 1", "coup 2"]}
                for n, g in finalistes
            ],
            "table": {
                **p3["table"],
                "options": noms_finalistes,
                "bascule": [f"si le coût de {TETE} double, {GARDER} passe en tête"],
            },
        }
    )
    p3["signaux"][0]["reponse"] = f"basculer vers {GARDER}"
    p3["premortem"] = {
        **p3["premortem"],
        "option": TETE,
        "soldats": ["soldat 1", "soldat 2", "soldat 3"],
    }
    return {
        "etape": 6,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "tour": 1,
        "outils": outils_de_l_etape_6(),
        **p3,
        "echeance": ECHEANCE,
        # V2-1 (V21-9, V21-10) : la version réversible cherchée, la règle d'arrêt nommée.
        "version_reversible": {"cherchee": "un essai d'une semaine", "retenue": False},
        "arret": {"regle": "saturation", "constat": "deux passes sans option neuve"},
        "options": [
            {
                "nom": nom,
                "description": f"l'option {nom}",
                "risques": ["fatigue"],
                "archetype": archetype,
                "generateur": gen,
                "passe": rang,
            }
            for nom, archetype, gen, rang in options
        ],
        "raison": "la plus réversible",
        "conditions_bascule": ["deux semaines sans tenue"],
        "registre": "decisions.md, ligne 4",
        "generateurs": generateurs,
        "archetypes_ecartes": [
            {"archetype": a, "raison": f"écarté pour ce choix : {a}"} for a in ECARTES
        ],
        "ponderation": {"methode": "echanges_equivalents"},
    }


def reecrire(chemin: Path, donnees: dict) -> Path:
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


# ---------------------------------------------------------------- les deux juges


def lancer_patron(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def controle_etape(capsys, fiche_: Path, cfg: Path) -> tuple[int, list[str]]:
    """`empire patron controle-etape <fiche> --json --config <cfg>` : le code et les manques."""
    capsys.readouterr()
    code = lancer_patron(
        "patron", "controle-etape", str(fiche_), "--json",
        "--journal", str(fiche_.parent / "journal-controle.jsonl"), "--config", str(cfg),
    )  # fmt: skip
    vu = capsys.readouterr()
    return code, json.loads(vu.out)["manques"]


def p3(capsys, fiche_: Path, cfg: Path) -> tuple[int, dict]:
    """`empire cartes p3 --fiche <fiche> --config <cfg> --maintenant <date>` : code et verdict."""
    sortie = lancer_cartes(
        capsys, "p3", "--fiche", fiche_, "--config", cfg, "--maintenant", ISO_MAINTENANT
    )
    return sortie.code, sortie.json()


def texte(verdict: Any) -> str:
    return json.dumps(verdict, ensure_ascii=False)


def lignes(valeur: Any) -> list[str]:
    """Chaque texte d'un verdict JSON (listes et tables parcourues), une ligne par texte."""
    if isinstance(valeur, str):
        return [valeur]
    if isinstance(valeur, dict):
        return [x for v in valeur.values() for x in lignes(v)]
    if isinstance(valeur, list):
        return [x for v in valeur for x in lignes(v)]
    return []


def refus_des_deux_juges(capsys, fiche_: Path, cfg: Path) -> dict[str, list[str]]:
    """Les deux juges refusent ; rend les lignes de chaque refus : les manques de
    `controle-etape`, les textes du verdict de P3."""
    code, manques = controle_etape(capsys, fiche_, cfg)
    assert code == 1 and manques, f"controle-etape accepte la fiche fautive : {manques}"
    code3, verdict = p3(capsys, fiche_, cfg)
    assert (code3, verdict["verdict"]) == (1, "fermée"), texte(verdict)
    return {"controle-etape": manques, "P3": lignes(verdict)}


def une_ligne(
    refus: list[str], *, avec: tuple[str, ...], sans: tuple[str, ...] = ()
) -> bool:
    """Une ligne du refus porte l'un des mots de `avec` (sans égard à la casse) et aucun de
    `sans`."""
    return any(
        any(a.lower() in ligne.lower() for a in avec)
        and not any(s.lower() in ligne.lower() for s in sans)
        for ligne in refus
    )


@pytest.fixture
def cfg(tmp_path: Path) -> Path:
    """L'exemple `empire.yaml`, chemins sous le dossier du test."""
    return ecrire_config(tmp_path)


# ---------------------------------------------------------------- A6 (HQ-6, HQ-7)


def test_a6_la_fiche_d2_conforme_est_acceptee_par_controle_etape_et_p3(
    tmp_path, cfg, capsys
):
    """A6 : une fiche D2 synthétique conforme, deux générateurs, chacun une sortie et une
    empreinte justes, chaque option et chaque finaliste présents dans la sortie de leur générateur
    et de leur passe, apports égaux aux comptes : `controle-etape` l'accepte et P3 s'ouvre. Une
    sortie de passe est citée par un chemin absolu, les autres relativement au dossier de la
    fiche ; le nom de l'option en tête est écrit par son générateur avec une autre casse et des
    blancs répétés."""
    chemin, donnees = ecrire_fiche(tmp_path / "d2")
    assert [g["nom"] for g in donnees["generateurs"]] == [G1, G2]
    assert [p["apport"] for p in donnees["passes"]] == [3, 2, 1, 0, 0]
    assert Path(donnees["passes"][1]["sortie"]).is_absolute()
    assert not Path(donnees["generateurs"][0]["sortie"]).is_absolute()

    code, manques = controle_etape(capsys, chemin, cfg)
    assert (code, manques) == (0, []), manques
    code3, verdict = p3(capsys, chemin, cfg)
    assert (code3, verdict["verdict"], verdict["manquants"]) == (0, "ouverte", []), (
        texte(verdict)
    )


# ---------------------------------------------------------------- A7 (HQ-7)


def test_a7_le_generateur_qui_refuse_ne_compte_pas_et_ses_finalistes_sont_nommes(
    tmp_path, cfg, capsys
):
    """A7 : la même fiche dont le second générateur a pour sortie un refus d'une ligne (sa juste
    empreinte), aucune option ne lui est attribuée, et deux finalistes lui sont attribués, dont
    les noms ne sont que dans la sortie du premier (le cas de B1, `lecture-r03.json`). Les deux
    juges refusent, en nommant le générateur sans option et les deux finalistes absents de sa
    sortie."""
    options = tuple(
        (nom, archetype, G1, 1 if rang == 1 and gen == G1 else 2)
        for nom, archetype, gen, rang in OPTIONS
    )
    passes = (
        (G1, "objectif_par_objectif", "passes/g1-passe-1.md"),
        (G1, "ideal_d_abord", "passes/g1-passe-2.md"),
        (G1, "objectif_par_objectif", "passes/g1-passe-3.md"),
        (G1, "ideal_d_abord", "passes/g1-passe-4.md"),
    )
    finalistes = ((TETE, G1), (GARDER, G2), (DELEGUER, G2))
    chemin, donnees = ecrire_fiche(
        tmp_path / "d2", options, finalistes, passes, refus_de=G2, absolue=None
    )
    refus = (tmp_path / "d2" / "generateurs" / "refus.txt").read_text(encoding="utf-8")
    assert refus.count("\n") == 1 and GARDER not in refus and DELEGUER not in refus
    assert [p["apport"] for p in donnees["passes"]] == [3, 3, 0, 0]

    for juge, refus in refus_des_deux_juges(capsys, chemin, cfg).items():
        # Le générateur sans option, nommé par une ligne à lui, hors des lignes des finalistes.
        assert une_ligne(refus, avec=(G2,), sans=(GARDER, DELEGUER)), (juge, refus)
        for finaliste in (GARDER, DELEGUER):
            assert une_ligne(refus, avec=(finaliste,)), (juge, finaliste, refus)


# ---------------------------------------------------------------- A8 (HQ-7)


def _passe_sans_fichier(dossier: Path, donnees: dict) -> tuple[str, ...]:
    """La dernière passe, à apport 0 : son fichier de sortie n'existe pas. Le fautif se nomme
    par son fichier ou par sa place dans `passes`."""
    passe = donnees["passes"][-1]
    assert passe["apport"] == 0
    (dossier / passe["sortie"]).unlink()
    return (Path(passe["sortie"]).name, "passes[4]")


def _passe_sans_champ_sortie(dossier: Path, donnees: dict) -> tuple[str, ...]:
    """La dernière passe, à apport 0, ne cite aucun fichier de sortie."""
    passe = donnees["passes"][-1]
    assert passe["apport"] == 0
    (dossier / passe["sortie"]).unlink()
    del passe["sortie"]
    return ("sortie",)


def _apport_faux(dossier: Path, donnees: dict) -> tuple[str, ...]:
    """La première passe déclare 2 options d'apport ; 3 lui sont attribuées."""
    assert donnees["passes"][0]["apport"] == 3
    donnees["passes"][0]["apport"] = 2
    return ("apport",)


def _empreinte_fausse(dossier: Path, donnees: dict) -> tuple[str, ...]:
    """L'empreinte de la sortie du premier générateur n'est pas celle de son fichier. Le fautif
    se nomme par son fichier (`generateur-1.md`) ou par son générateur."""
    donnees["generateurs"][0]["empreinte"] = hashlib.sha256(
        b"un autre texte"
    ).hexdigest()
    return (G1,)


@pytest.mark.parametrize(
    ("faute", "mots_du_motif"),
    [
        (_passe_sans_fichier, ("absent", "introuvable", "manque", "existe")),
        (_passe_sans_champ_sortie, ("absent", "manque", "exig")),
        (_apport_faux, ("apport",)),
        (_empreinte_fausse, ("empreinte", "sha-256", "sha256")),
    ],
    ids=[
        "passe-apport-0-fichier-absent",
        "passe-apport-0-sans-sortie",
        "apport-faux",
        "empreinte-fausse",
    ],  # fmt: skip
)
def test_a8_trois_fiches_fautives_refusees_chacune_par_son_motif(
    faute, mots_du_motif, tmp_path, cfg, capsys
):
    """A8 : trois fiches fautives, refusées chacune par un motif distinct, par les deux juges :
    une passe à `apport` 0 sans fichier de sortie (le fichier cité manque, ou la passe n'en cite
    aucun : deux formes du même défaut) ; un `apport` différent du compte des options attribuées
    à sa passe ; une empreinte fausse. Le refus nomme le fautif et dit son motif."""
    dossier = tmp_path / "d2"
    chemin, donnees = ecrire_fiche(dossier)
    fautifs = faute(dossier, donnees)
    reecrire(chemin, donnees)

    for juge, refus in refus_des_deux_juges(capsys, chemin, cfg).items():
        # Une même ligne nomme le fautif (l'une de ses formes) et dit le motif.
        assert any(
            any(f.lower() in ligne.lower() for f in fautifs)
            and any(m in ligne.lower() for m in mots_du_motif)
            for ligne in refus
        ), (juge, fautifs, mots_du_motif, refus)


# ---------------------------------------------------------------- A9 (HQ-8)


def test_a9_la_fiche_d1_de_l_exemple_passe_comme_a_6b243e3(tmp_path):
    """A9 : la fiche de décision D1 de `tests/patron/exemples.py`, sans aucun champ neuf, sous
    les réglages d'essai du patron (aucun `decision.options_min`, donc aucun minimum de
    générateurs) : `controle-etape` l'accepte, comme à `6b243e3`."""
    donnees = copie(sortie_6())
    assert donnees["palier"] == "D1"
    assert "passes" not in donnees and "finalistes" not in donnees
    assert all(set(g) == {"nom", "famille"} for g in donnees["generateurs"])
    assert all("generateur" not in o and "passe" not in o for o in donnees["options"])
    assert verifier_sortie(6, donnees, reglages=REGLAGES, base=tmp_path) == []


def test_a9_une_fiche_d1_sous_un_palier_sans_minimum_passe_par_la_commande(
    tmp_path, capsys
):
    """A9 : une fiche D1 sans les champs neufs, un seul générateur `{nom, famille}`, sous une
    instance dont `decision.options_min.D1.generateurs` est nul (D2 en exige toujours 2) :
    `controle-etape` rend 0, sans manque, comme à `6b243e3`."""
    sans_minimum = copy.deepcopy(OPTIONS_MIN)
    sans_minimum["D1"]["generateurs"] = None
    donnees = fiche(palier="D1", options=3, archetypes_options=("statu_quo", "attendre"),
                    familles=("famille-a",))  # fmt: skip
    assert all(set(g) == {"nom", "famille"} for g in donnees["generateurs"])
    sortie = tmp_path / "fiche-d1.yaml"
    reecrire(sortie, donnees)
    instance = tmp_path / "instance.yaml"
    instance.write_text(
        f"chemins:\n  hermes: {tmp_path / 'hermes'}\n{instance_decision(sans_minimum)}",
        encoding="utf-8",
    )
    code, manques = controle_etape(capsys, sortie, instance)
    assert (code, manques) == (0, []), manques
