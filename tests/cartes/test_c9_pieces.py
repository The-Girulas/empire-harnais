"""C9 · Les pièces des tests de la fiche reliée à ses générateurs (R03, R67). Aucun test ici.

Spécification : `[source privée]` de la campagne, critères C9-1 à C9-7.

Tout est synthétique, sous `tmp_path`. Une sortie de générateur a la forme de C9-1 : une phrase,
un seul bloc `yaml` qui porte `passes`, une phrase. Un rapport a les clés du rapport
`--usage-file` de Hermes v0.22.5 (`hermes_cli/oneshot.py:31-35`, `:215-235`). La proposante
est simulée par `remplir` : elle écrit les champs du jugement (le dossier P3 de
`tests/decision/donnees.py`, chargé par son chemin, et les champs de l'étape 6), et, selon la
forme demandée, aucun lien ou les champs de la consigne de B2-preuves
(`[source privée]`, `:34`, `:39`, `:41`).

Ce fichier n'importe ni `empire_harnais.cartes` ni `empire_harnais.decision.squelette` :
`lancer` importe `cartes.cli` à l'appel, pour que chaque test soit rouge à part tant que les
actions manquent.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

import yaml

from cartes.aides import Sortie, ecrire_config, lancer
from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron import contrats
from patron.exemples import ECHEANCE

RACINE = Path(__file__).resolve().parents[2]
ISO_MAINTENANT = "2026-11-12T10:00:00Z"  # donnees.MAINTENANT


def _charger_donnees():
    """`tests/decision/donnees.py`, chargé par son chemin (comme le fait HQ)."""
    chemin = RACINE / "tests" / "decision" / "donnees.py"
    spec = importlib.util.spec_from_file_location("c9_donnees_decision", chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


DONNEES = _charger_donnees()

G1, G2 = "generateur-1", "generateur-2"
MODELE_1, MODELE_2 = "fabrique-a/modele-essai-1", "fabrique-b/modele-essai-2"
GARDER = "Garder le rythme actuel"
TETE = "Essayer une semaine pilote"
ATTENDRE = "Attendre la fin du trimestre"
ABANDONNER = "Abandonner le changement"
DELEGUER = "Déléguer le suivi au pilote"
COUVRIR = "Couvrir avec un double planning"
ARCHETYPES = (
    "statu_quo", "attendre", "essai", "a_et_b", "se_couvrir", "abandonner", "deleguer", "inverse",
)  # fmt: skip


def option(nom: str, archetype: str, **autres: Any) -> dict[str, Any]:
    """Une option telle qu'un générateur l'écrit dans son bloc."""
    return {
        "nom": nom,
        "description": f"Ce que fait l'option {nom}. Sa seconde phrase.",
        "risques": [f"un risque de {nom}"],
        "archetype": archetype,
        "consequences": [f"premier coup de {nom}", f"second coup de {nom}"],
        **autres,
    }


# Le générateur 1 : deux passes qui apportent (la seconde répète le statu quo, avec une autre
# casse et des blancs répétés, qui ne compte pas), puis deux passes de relance sans apport.
PASSES_G1 = [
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
            option("garder  le RYTHME actuel", "statu_quo"),
        ],
    },
    {"origine": "archetypes", "options": []},
    {"origine": "options_disparues", "options": []},
]
# Le générateur 2 : une passe qui apporte deux options, puis deux passes sans apport, d'origines
# différentes : la saturation de P3 (`decision.saturation_passes` 2) sur les deux dernières.
PASSES_G2 = [
    {
        "origine": "objectif_par_objectif",
        "options": [option(DELEGUER, "deleguer"), option(COUVRIR, "se_couvrir")],
    },
    {"origine": "ideal_d_abord", "options": []},
    {"origine": "archetypes", "options": []},
]
FINALISTES = (TETE, GARDER, DELEGUER)


def texte_de_sortie(bloc: Any) -> str:
    """Une sortie brute à la forme de C9-1 : une phrase, le bloc `yaml`, une phrase."""
    corps = yaml.safe_dump(bloc, allow_unicode=True, sort_keys=False)
    return (
        "Voici les options de cette décision, passe par passe.\n\n"
        f"```yaml\n{corps}```\n\n"
        "Les hypothèses dont tout dépend suivent ce bloc.\n"
    )


def rapport(modele: str = MODELE_1, **champs: Any) -> dict[str, Any]:
    """Un rapport `--usage-file` d'un appel `-z` allé au bout."""
    return {
        "estimated_cost_usd": 0.01,
        "cost_status": "estimated",
        "cost_source": "provider",
        "input_tokens": 1200,
        "output_tokens": 900,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "reasoning_tokens": 300,
        "total_tokens": 2100,
        "api_calls": 1,
        "model": modele,
        "provider": "fournisseur-essai",
        "session_id": f"session-essai-{modele.split('/')[-1]}",
        "completed": True,
        "partial": False,
        "interrupted": False,
        "turn_exit_reason": "text_response(finish_reason=stop)",
        "failed": False,
        "service_tier": None,
        **champs,
    }


def ecrire_generateur(
    dossier: Path,
    nom: str,
    passes: Any = None,
    modele: str = MODELE_1,
    texte: str | None = None,
    **champs_rapport: Any,
) -> tuple[Path, Path]:
    """Écrit la sortie brute d'un générateur (`texte`, sinon le bloc de `passes`) et son
    rapport ; rend (sortie, rapport)."""
    dossier.mkdir(parents=True, exist_ok=True)
    sortie = dossier / f"options-{nom}.txt"
    sortie.write_text(
        texte if texte is not None else texte_de_sortie({"passes": passes}),
        encoding="utf-8",
    )
    chemin_rapport = dossier / f"rapport-{nom}.json"
    chemin_rapport.write_text(
        json.dumps(rapport(modele, **champs_rapport), indent=2) + "\n", encoding="utf-8"
    )
    return sortie, chemin_rapport


def deux_generateurs(dossier: Path) -> list[tuple[str, Path, Path]]:
    """Les deux générateurs de l'essai, de deux familles : (nom, sortie, rapport)."""
    s1, r1 = ecrire_generateur(dossier, G1, PASSES_G1, MODELE_1)
    s2, r2 = ecrire_generateur(dossier, G2, PASSES_G2, MODELE_2)
    return [(G1, s1, r1), (G2, s2, r2)]


# ---------------------------------------------------------------- les deux actions


def squelette(
    capsys, cfg: Path, sortie: Path, generateurs: list[tuple[str, Path, Path]]
) -> Sortie:
    """`empire cartes squelette --generateur NOM SORTIE RAPPORT ... --sortie S --config C`."""
    argv: list[Any] = ["squelette"]
    for nom, s, r in generateurs:
        argv += ["--generateur", nom, s, r]
    return lancer(capsys, *argv, "--sortie", sortie, "--config", cfg)


def relier(capsys, cfg: Path, fiche: Path, squelette_: Path, sortie: Path) -> Sortie:
    """`empire cartes relier --fiche F --squelette S --sortie O --config C`."""
    return lancer(
        capsys, "relier", "--fiche", fiche, "--squelette", squelette_,
        "--sortie", sortie, "--config", cfg,
    )  # fmt: skip


def lire_yaml(chemin: Path) -> Any:
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def ecrire_yaml(chemin: Path, donnees: Any) -> Path:
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


# ---------------------------------------------------------------- la proposante simulée


def outils_de_l_etape_6() -> dict[str, str]:
    """Une trace pour chaque outil de l'étape 6 : exigé ou non, aucun ne manque."""
    return {
        o["id"]: f"trace de {o['id']}"
        for o in contrats.charger()["outils"]
        if 6 in o["etapes"]
    }


def remplir(
    sq: dict[str, Any],
    forme: str = "sans_lien",
    finalistes: tuple[str, ...] = FINALISTES,
    memoire: dict[str, str] | None = None,
) -> dict[str, Any]:
    """La fiche de la proposante, écrite d'après le squelette `sq` : les champs du jugement,
    l'option en tête étant le premier finaliste.

    `forme` : « sans_lien », aucune des trois clés du lien, et des finalistes sans générateur ;
    « b2p », les champs de la consigne de B2-preuves : `generateurs` en `{nom, famille}` (la
    famille du premier est fausse), `passes` en `{origine, apport}`, `options` en
    `{nom, description, risques, archetype}`, et chaque finaliste avec le générateur que lui
    donne `memoire` (nom vers générateur ; sans entrée, celui du squelette)."""
    noms = [o["nom"] for o in sq["options"]]
    tete = finalistes[0]
    couverts = {o.get("archetype") for o in sq["options"]}
    p3 = DONNEES.fiche_d2()
    for cle in ("generateurs", "options", "passes", "rejetees"):
        p3.pop(cle, None)
    p3["signaux"][0]["reponse"] = f"basculer vers {finalistes[1]}"
    p3["premortem"] = {
        **p3["premortem"],
        "option": tete,
        "soldats": ["pré-mortem du soldat 1", "pré-mortem du soldat 2",
                    "pré-mortem du soldat 3"],
    }  # fmt: skip
    fiche: dict[str, Any] = {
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
        "options_examinees": noms,
        "choix": tete,
        "option_en_tete": tete,
        "raison": "la plus réversible",
        "conditions_bascule": ["deux semaines sans tenue"],
        "registre": "decisions.md, ligne 4",
        "archetypes_ecartes": [
            {"archetype": a, "raison": f"aucune option ne le porte ici : {a}"}
            for a in ARCHETYPES
            if a not in couverts
        ],
        "ponderation": {"methode": "echanges_equivalents"},
        "table": {
            **p3["table"],
            "options": list(finalistes),
            "bascule": [f"si le coût de {tete} double, {finalistes[1]} passe en tête"],
        },
    }
    du_squelette = {o["nom"]: o["generateur"] for o in sq["options"]}
    if forme == "sans_lien":
        fiche["finalistes"] = [
            {"nom": n, "consequences": ["coup 1", "coup 2"]} for n in finalistes
        ]
        return fiche
    assert forme == "b2p", forme
    memoire = memoire or {}
    fiche["generateurs"] = [
        {"nom": g["nom"], "famille": "meta" if i == 0 else g["famille"]}
        for i, g in enumerate(sq["generateurs"])
    ]
    fiche["passes"] = [
        {"origine": p["origine"], "apport": p["apport"]} for p in sq["passes"]
    ]
    fiche["options"] = [
        {k: o[k] for k in ("nom", "description", "risques", "archetype") if k in o}
        for o in sq["options"]
    ]
    fiche["finalistes"] = [
        {
            "nom": n,
            "generateur": memoire.get(n, du_squelette.get(n)),
            "consequences": ["coup 1", "coup 2"],
        }
        for n in finalistes
    ]
    return fiche


# ---------------------------------------------------------------- les deux juges


def lancer_patron(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def controle_etape(capsys, fiche: Path, cfg: Path) -> tuple[int, list[str]]:
    """`empire patron controle-etape <fiche> --json --config <cfg>` : le code et les manques."""
    capsys.readouterr()
    code = lancer_patron(
        "patron", "controle-etape", str(fiche), "--json",
        "--journal", str(fiche.parent / "journal-controle.jsonl"), "--config", str(cfg),
    )  # fmt: skip
    vu = capsys.readouterr()
    return code, json.loads(vu.out)["manques"]


def p3(capsys, fiche: Path, cfg: Path) -> tuple[int, dict[str, Any]]:
    """`empire cartes p3 --fiche <fiche> --config <cfg> --maintenant <date>` : code et verdict."""
    sortie = lancer(
        capsys, "p3", "--fiche", fiche, "--config", cfg, "--maintenant", ISO_MAINTENANT
    )
    return sortie.code, sortie.json()


# ---------------------------------------------------------------- la chaîne entière


def chaine(
    tmp_path: Path,
    capsys,
    generateurs: list[tuple[str, Path, Path]] | None = None,
    finalistes: tuple[str, ...] = FINALISTES,
    forme: str = "sans_lien",
    memoire: dict[str, str] | None = None,
) -> tuple[Path, Path]:
    """Squelette, fiche de la proposante, fiche reliée ; rend (fiche reliée, config). Chaque
    action doit rendre 0."""
    cfg = ecrire_config(tmp_path)
    dossier = tmp_path / "r03"
    gens = generateurs if generateurs is not None else deux_generateurs(dossier)
    chemin_sq = dossier / "squelette.yaml"
    vu = squelette(capsys, cfg, chemin_sq, gens)
    assert vu.code == 0, vu.texte
    sq = lire_yaml(chemin_sq)
    fiche = ecrire_yaml(
        dossier / "fiche-proposante.yaml", remplir(sq, forme, finalistes, memoire)
    )
    reliee = dossier / "fiche.yaml"
    vu = relier(capsys, cfg, fiche, chemin_sq, reliee)
    assert vu.code == 0, vu.texte
    return reliee, cfg
