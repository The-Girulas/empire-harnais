"""Point d'entrée `empire`. Chaque module expose `register(subparsers)` dans `<module>/cli.py`.

Depuis l'intégration I2, chaque module de la liste a sa ligne de commande : un `cli.py` absent
fait échouer `empire`, il n'est plus sauté en silence. Le module `portes` n'a pas de commande :
il vit dans le plugin `empire` de Hermes (docs/portes.md).

Trois exceptions de forme, écrites ici : `config_cli` est un module, pas un paquet ; `marechale`
(J2, arbitrage A1) n'a pas de `cli.py`. Sa branche `empire marechale` est posée par ce fichier et
passe ses arguments tels quels à `empire_harnais.marechale.commande.main`, la fonction de
`python -m empire_harnais.marechale` : les deux formes ont les mêmes actions (`rendre`,
`verifier`, `skills`), les mêmes options et les mêmes codes (docs/marechale.md). Enfin,
`generaux` (J3, C7) n'est pas un module : c'est une commande du module `controle`, posée par
`empire_harnais.controle.generaux_cli.register` (`COMMANDES`, docs/INTERFACES.md, § 3).

L'intégration de la fin (vague 1) ajoute six modules à `MODULES` (`adverse`, `orion`,
`carnet`, `evaluateur`, `routines`, `tracabilite`) et trois branches de `BRANCHES` :
`crise`, qui passe ses arguments tels quels à `empire_harnais.crise.cli.principal` (la fonction
de `python -m empire_harnais.crise`), puis `socle` (`portes/socle_cli.py`, le module `portes`
n'ayant pas de `cli.py`) et `enlisement` (`routines/cli.py`, `register_enlisement`), deux
commandes que leurs paquets ont nommées hors de leur module.

L'intégration de la vague 2 ajoute le module `organisation` (V2-7 : envergure, recruter, regle,
skills, ledger, taille) et la branche `arrets` (V2-6 : `empire arrets verifier`, posée par
`routines/cli.py`, `register_arrets`). Les sous-commandes neuves de `pulse`, `crise`, `carnet`,
`banc` et `playbooks` passent par le `register` de leur module, déjà branché.
"""

from __future__ import annotations

import argparse
import importlib
import sys

MODULES = (
    "config_cli", "patron", "playbooks", "registres", "flux", "garde", "banc", "pulse",
    "observateur", "irreversible", "depot", "releve", "dependances", "marechale",
    "cartes", "creation", "armurerie", "citations", "diagnostics",
    "adverse", "orion", "carnet", "crise", "enlisement", "evaluateur", "routines",
    "socle", "tracabilite", "organisation", "arrets",
)  # fmt: skip
# Les commandes qui ne sont pas un module : leur `register` vit dans le module qui les porte.
COMMANDES = {"generaux": "empire_harnais.controle.generaux_cli"}


def _register_marechale(sub: argparse._SubParsersAction) -> None:
    """`empire marechale <action> [options]` : la commande de `python -m empire_harnais.marechale`."""
    commande = importlib.import_module("empire_harnais.marechale.commande")
    p = sub.add_parser(
        "marechale",
        help="la SOUL de la Maréchale : rendre, verifier, skills (docs/marechale.md)",
        description=(
            "La SOUL de la Maréchale. Les actions et leurs options sont celles de "
            "`python -m empire_harnais.marechale` : rendre --config <empire.yaml> "
            "[--sortie <fichier>] ; verifier --config <empire.yaml> --soul <fichier> ; "
            "skills --soul <fichier>. `empire marechale <action> --help` les détaille."
        ),
    )
    p.add_argument(
        "argv",
        nargs=argparse.REMAINDER,
        metavar="action",
        help="rendre, verifier ou skills, suivie de ses options",
    )
    p.set_defaults(func=lambda args: commande.main(list(args.argv)))


def _crise(args: argparse.Namespace) -> int:
    """Les réglages de `--config`, s'il est donné, puis `crise.cli.principal` sur l'action."""
    principal = importlib.import_module("empire_harnais.crise.cli").principal
    reglages = None
    if args.config is not None:
        config = importlib.import_module("empire_harnais.config")
        try:
            reglages = config.charger(args.config)
        except (OSError, ValueError) as e:
            sys.stdout.write(f"ERREUR : {e}\n")
            return 2
    return principal(list(args.argv), reglages)


def _register_crise(sub: argparse._SubParsersAction) -> None:
    """`empire crise [--config <empire.yaml>] <action> [options]` : la commande de
    `python -m empire_harnais.crise` (paquet K de la fin, docs/crise.md)."""
    p = sub.add_parser(
        "crise",
        help="le mode crise et ses écrits : etat, echeances, declarer, redescendre, "
        "main-courante, verifier (docs/crise.md)",
        description=(
            "Le mode crise. Les actions et leurs options sont celles de "
            "`python -m empire_harnais.crise`. `--config` se place avant l'action ; sans "
            "lui, empire.yaml est lu aux lieux par défaut. Codes : 0, 1 pour des manques "
            "d'écrits, 2 pour un refus ou un argument mal formé."
        ),
    )
    p.add_argument("--config", help="le fichier empire.yaml")
    p.add_argument(
        "argv",
        nargs=argparse.REMAINDER,
        metavar="action",
        help="etat, echeances, declarer, redescendre, main-courante ou verifier, "
        "suivie de ses options",
    )
    p.set_defaults(func=_crise)


def _register_socle(sub: argparse._SubParsersAction) -> None:
    """`empire socle rapport | etat` (paquet L2 de la fin), du module `portes`."""
    importlib.import_module("empire_harnais.portes.socle_cli").register(sub)


def _register_enlisement(sub: argparse._SubParsersAction) -> None:
    """`empire enlisement garde-fous` (paquet L3 de la fin), du module `routines`."""
    importlib.import_module("empire_harnais.routines.cli").register_enlisement(sub)


def _register_arrets(sub: argparse._SubParsersAction) -> None:
    """`empire arrets verifier` (V2-6), du module `routines`."""
    importlib.import_module("empire_harnais.routines.cli").register_arrets(sub)


BRANCHES = {
    "marechale": _register_marechale,
    "crise": _register_crise,
    "socle": _register_socle,
    "enlisement": _register_enlisement,
    "arrets": _register_arrets,
}


def construire() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="empire", description="Harnais de l'Empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    for nom in MODULES:
        if nom in BRANCHES:
            BRANCHES[nom](sub)
            continue
        cible = (
            f"empire_harnais.{nom}"
            if nom == "config_cli"
            else f"empire_harnais.{nom}.cli"
        )
        importlib.import_module(cible).register(sub)
    for cible in COMMANDES.values():
        importlib.import_module(cible).register(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construire().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
