"""`empire playbooks valider|instancier|index|installer` (INTERFACES § 3).

Alias du contrat : `valider-playbook`, `instancier-playbook`. Codes : 0 accepté, 1 refusé,
2 erreur d'usage. `--json` rend la même chose en JSON. `index` et `installer` (V2-8) sont dans
`cli_index.py`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.playbooks import cli_index
from empire_harnais.playbooks import reglages as R
from empire_harnais.playbooks.executer import ErreurExecution, executer
from empire_harnais.playbooks.instancier import Plan, Refus, planifier
from empire_harnais.playbooks.profils import profils_effectifs
from empire_harnais.playbooks.valider import ErreurPlaybook, charger_playbook, valider


def register(subparsers: Any) -> None:
    p = subparsers.add_parser("playbooks", help="valider et instancier les playbooks")
    actions = p.add_subparsers(dest="action_playbooks", required=True)
    v = actions.add_parser(
        "valider", aliases=["valider-playbook"], help="contrôle un playbook"
    )
    v.add_argument(
        "fichier", help="chemin du playbook, ou son nom dans le dossier des playbooks"
    )
    v.add_argument("--json", action="store_true", help="sortie en JSON")
    v.set_defaults(func=_valider)
    i = actions.add_parser(
        "instancier",
        aliases=["instancier-playbook"],
        help="plan des commandes hermes kanban create (rien n'est lancé sans --executer)",
    )
    i.add_argument(
        "fichier", help="chemin du playbook, ou son nom dans le dossier des playbooks"
    )
    i.add_argument(
        "--instance", required=True, help="identifiant de l'instance (dans la clé)"
    )
    i.add_argument("--board", required=True, help="board Hermes visé, toujours nommé")
    i.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="NOM=VALEUR",
        help="valeur d'un paramètre déclaré (répétable)",
    )
    i.add_argument(
        "--branche",
        action="append",
        default=[],
        metavar="CARTE",
        help="ajoute une carte de branche, sur décision (répétable)",
    )
    i.add_argument(
        "--production", action="store_true", help="autorise un board de production"
    )
    i.add_argument(
        "--bloquees",
        action="store_true",
        help="crée toutes les cartes bloquées : aucun worker n'est lancé",
    )
    i.add_argument(
        "--executer",
        action="store_true",
        help="lance les commandes (refusé dans un worker Kanban : Hermes y ignore --board)",
    )
    i.add_argument("--json", action="store_true", help="sortie en JSON")
    i.set_defaults(func=_instancier)
    cli_index.register(actions)


def _erreur(message: str) -> int:
    print(f"erreur : {message}", file=sys.stderr)
    return 2


def _chemin_playbook(nom: str, reglages: dict[str, Any]) -> Path:
    p = Path(nom).expanduser()
    if p.exists() or "/" in nom or nom.endswith((".yaml", ".yml")):
        return p
    dossier = R.lire(reglages, "dossier")
    base = (
        Path(dossier).expanduser()
        if dossier
        else R.chemin(reglages, "chemins.empire", "~/empire/Bibliotheque") / "Playbooks"
    )
    return base / f"{nom}.yaml"


def _charger(nom: str) -> tuple[dict[str, Any], Path, dict[str, Any]]:
    """Réglages, chemin et contenu du playbook ; lève ErreurPlaybook en cas d'usage fautif."""
    try:
        reglages = config.charger()
    except (
        Exception
    ) as e:  # le chargeur de A1 a ses propres erreurs : on les nomme, sans les taire
        raise ErreurPlaybook(f"réglages illisibles ({type(e).__name__} : {e})") from e
    chemin = _chemin_playbook(nom, reglages)
    return reglages, chemin, charger_playbook(chemin)


def _valider(args: argparse.Namespace) -> int:
    try:
        reglages, chemin, pb = _charger(args.fichier)
    except ErreurPlaybook as e:
        return _erreur(str(e))
    manques = valider(pb, profils_effectifs(reglages), reglages)
    if args.json:
        print(
            json.dumps(
                {"fichier": str(chemin), "accepte": not manques, "manques": manques},
                ensure_ascii=False,
                indent=2,
            )
        )
    elif manques:
        print(
            f"refusé : {chemin} ({len(manques)} manque{'s' if len(manques) > 1 else ''})"
        )
        print("\n".join(manques))
    else:
        print(f"accepté : {chemin}")
    return 1 if manques else 0


def _parametres(brut: list[str]) -> dict[str, str]:
    valeurs: dict[str, str] = {}
    for item in brut:
        nom, egal, valeur = item.partition("=")
        if not egal or not nom.strip():
            raise ErreurPlaybook(f"--param attend NOM=VALEUR, reçu « {item} »")
        valeurs[nom.strip()] = valeur
    return valeurs


def _instancier(args: argparse.Namespace) -> int:
    try:
        reglages, _, pb = _charger(args.fichier)
        parametres = _parametres(args.param)
    except ErreurPlaybook as e:
        return _erreur(str(e))
    try:
        plan = planifier(
            pb,
            instance=args.instance,
            board=args.board,
            profils=profils_effectifs(reglages),
            parametres=parametres,
            branches=args.branche,
            production=args.production,
            bloquees=args.bloquees,
            reglages=reglages,
        )
        ids = executer(plan, reglages=reglages) if args.executer else {}
    except Refus as e:
        return _refus(e.manques, args.json)
    except ErreurExecution as e:
        return _echec(e, args.json)
    _montrer(plan, ids, args.executer, args.json)
    return 0


def _refus(manques: list[str], en_json: bool) -> int:
    if en_json:
        print(
            json.dumps(
                {"accepte": False, "manques": manques}, ensure_ascii=False, indent=2
            )
        )
    else:
        print("refusé :")
        print("\n".join(manques))
    return 1


def _echec(e: ErreurExecution, en_json: bool) -> int:
    if en_json:
        print(
            json.dumps(
                {"accepte": False, "execute": True, "erreur": str(e), "ids": e.ids},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"échec à l'exécution : {e}")
        print(
            f"cartes déjà créées ou retrouvées : {len(e.ids)} ; relancer ne crée pas de doublon"
        )
        print("\n".join(f"  {c} -> {i}" for c, i in e.ids.items()))
    return 1


def _montrer(plan: Plan, ids: dict[str, str], execute: bool, en_json: bool) -> None:
    if en_json:
        cartes = [
            {
                "carte": c.carte,
                "cle": c.cle,
                "parents": list(c.parents),
                "commande": c.afficher(),
                **({"id": ids[c.carte]} if execute else {}),
            }
            for c in plan.commandes
        ]
        print(
            json.dumps(
                {
                    "accepte": True,
                    "playbook": plan.playbook,
                    "version": plan.version,
                    "instance": plan.instance,
                    "board": plan.board,
                    "execute": execute,
                    "cartes": cartes,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    print(
        f"Plan : {len(plan.commandes)} cartes, playbook « {plan.playbook} » version {plan.version}, "
        f"instance « {plan.instance} », board « {plan.board} »."
    )
    print(
        "Exécuté : cartes créées ou retrouvées."
        if execute
        else "Plan seul : rien n'est exécuté (--executer pour lancer)."
    )
    for n, c in enumerate(plan.commandes, 1):
        suite = f"  -> {ids[c.carte]}" if execute else ""
        print(f"{n:2d}. {c.carte}  clé {c.cle}{suite}")
        print(f"    {c.afficher()}")
