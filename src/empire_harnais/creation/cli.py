"""`empire creation creer <fiche> [--config <empire.yaml>] [--executer] [--json]`.

À blanc par défaut : les gestes sont rendus, rien n'est lancé ni écrit. `--executer` les joue.
Codes : 0 accepté, 1 refusé, 2 fiche hors de sa forme (ou réglages illisibles), 3 échec pendant
l'exécution. Avec `--json`, un seul objet : `{"code", "lignes", "donnees": {"profil",
"gestes", "refus", "echec"}}`. Aucune sortie ne recopie une valeur à forme de secret.
"""

from __future__ import annotations

import argparse
import json
import re
from typing import Any

from empire_harnais import config
from empire_harnais.creation import execution, plan
from empire_harnais.creation.fiche import Forme, Refus, compiler, lire, masquer

CLE_MOTIFS = "secrets.motifs"


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "creation",
        help="la création d'un profil neuf sans jeton (EX-179), à blanc par défaut",
    )
    actions = p.add_subparsers(dest="action_creation", required=True)
    c = actions.add_parser(
        "creer", help="rend les gestes de la création ; --executer les joue"
    )
    c.add_argument(
        "fiche", help="la fiche de création (YAML) : une recrue ou un clone d'essai"
    )
    c.add_argument("--config", help="fichier empire.yaml (sinon l'ordre de config.chemin_par_defaut)")  # fmt: skip
    c.add_argument(
        "--executer", action="store_true", help="agir pour de bon (sinon à blanc)"
    )
    c.add_argument("--json", action="store_true", help="la même sortie, en JSON")
    p.set_defaults(func=_lancer)


def _rendre(
    code: int, lignes: list[str], donnees: dict[str, Any], en_json: bool,
    motifs: list[re.Pattern[str]],
) -> int:  # fmt: skip
    """La sortie, texte ou JSON, chaque motif de secret masqué dans les lignes, les refus et
    l'échec."""
    lignes = [masquer(x, motifs) for x in lignes]
    donnees = {
        **donnees,
        "refus": [masquer(x, motifs) for x in donnees["refus"]],
        "echec": masquer(donnees["echec"], motifs),
    }
    if en_json:
        objet = {"code": code, "lignes": lignes, "donnees": donnees}
        print(json.dumps(objet, ensure_ascii=False, indent=2))
    else:
        print("\n".join(lignes))
    return code


def _donnees(**valeurs: Any) -> dict[str, Any]:
    return {"profil": "", "gestes": [], "refus": [], "echec": "", **valeurs}


def _refus(
    code: int, titre: str, motifs_refus: list[str]
) -> tuple[int, list[str], dict]:
    lignes = [titre, *(f"  {m}" for m in motifs_refus)]
    return code, lignes, _donnees(refus=list(motifs_refus))


def _creer(args: argparse.Namespace, reglages: dict[str, Any], motifs: list) -> tuple[int, list[str], dict]:  # fmt: skip
    try:
        p = plan.construire(lire(args.fiche), reglages, motifs)
    except Forme as e:
        return _refus(2, "Fiche hors de sa forme :", [str(e)])
    except Refus as e:
        return _refus(1, "Création refusée :", e.motifs)
    mode = "pour de bon" if args.executer else "à blanc"
    lignes = [f"Création de {p.profil} ({mode}) : {len(p.gestes)} gestes", *map(plan.titre, p.gestes)]  # fmt: skip
    donnees = _donnees(profil=p.profil, gestes=[dict(g) for g in p.gestes])
    if not args.executer:
        return 0, lignes, donnees
    try:
        execution.jouer(p, reglages)
    except execution.Echec as e:
        donnees["echec"] = str(e)
        return (
            3,
            [*lignes, f"Échec, plus aucun geste, rien n'est défait : {e}"],
            donnees,
        )
    return (
        0,
        [*lignes, f"Fait : {p.profil} créé, sans jeton ni routine active."],
        donnees,
    )


def _lancer(args: argparse.Namespace) -> int:
    motifs = compiler(config.du_socle(CLE_MOTIFS))
    try:
        reglages = config.charger(args.config)
    except (FileNotFoundError, config.ReglagesInvalides) as e:
        code, lignes, donnees = _refus(2, "Réglages refusés :", [str(e)])
        return _rendre(code, lignes, donnees, args.json, motifs)
    motifs = compiler(config.valeur(reglages, CLE_MOTIFS, config.du_socle(CLE_MOTIFS)))
    code, lignes, donnees = _creer(args, reglages, motifs)
    return _rendre(code, lignes, donnees, args.json, motifs)
