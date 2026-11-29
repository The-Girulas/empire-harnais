"""`empire releve preparer|appliquer|defaire|cloturer|liste <profil>` (docs/INTERFACES.md § 3),
et `empire releve bloc <profil>...` (C1 de J3) : plusieurs relèves préparées, dans un même bloc.

Codes : 0 accepté, 1 refusé, 2 erreur d'usage. À blanc par défaut : `--executer` pour agir.
`--sans-redemarrage` remplace `hermes -p <profil> gateway restart` par un témoin écrit au
journal : la passerelle n'est jamais lancée dans un Hermes isolé (règle 11 de la vague 2).
`preparer` prend seul `--interpreteur-routines` et `--dossier-routines` (B1, M8) : une valeur
refusée rend 1, l'option nommée, rien d'écrit ; `appliquer` et `defaire` les refusent (code 2).
"""

from __future__ import annotations

import argparse
import json
import sys

from empire_harnais import config
from empire_harnais.releve import procedure
from empire_harnais.releve.operations import Resultat


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "releve",
        help="la relève d'un profil existant (la spécification J1 § 2), à blanc par défaut",
    )
    actions = p.add_subparsers(dest="action_releve", required=True)
    prep = actions.add_parser(
        "preparer", help="contrôle la mise à jour et pose le plan de la relève"
    )
    prep.add_argument(
        "--source",
        required=True,
        help="la mise à jour préparée (profils/<nom>/, avec releve.yaml)",
    )
    app = actions.add_parser(
        "appliquer",
        help="conditions, point de retour, mise à jour, reprise (étapes 1 à 4)",
    )
    dfr = actions.add_parser(
        "defaire",
        help="le retour arrière (étape 5), puis la comparaison octet pour octet",
    )
    clo = actions.add_parser(
        "cloturer", help="supprime le profil d'essai après l'observation (étape 6)"
    )
    lst = actions.add_parser("liste", help="la liste cochée de la relève")
    for a in (prep, app, dfr, clo, lst):
        a.add_argument("profil", help="le profil relevé (son nom Hermes)")
        a.add_argument(
            "--config",
            help="fichier empire.yaml (sinon l'ordre de config.chemin_par_defaut)",
        )
        a.add_argument("--json", action="store_true", help="la même sortie, en JSON")
    for a in (prep, app, dfr, clo):
        a.add_argument(
            "--executer", action="store_true", help="agir pour de bon (sinon à blanc)"
        )
    for a in (app, dfr):
        a.add_argument("--sans-redemarrage", action="store_true",
                       help="témoin à la place de gateway restart (Hermes isolé)")  # fmt: skip
    prep.add_argument(
        "--releve", help="le relevé neuf dont le manifeste porte l'empreinte (A7-2)"
    )
    # B1, M8 : à preparer seul ; appliquer rejoue les valeurs du plan.
    prep.add_argument(
        "--interpreteur-routines",
        help="le Python (chemin absolu) des routines à script .py (cron --interpreter)",
    )
    prep.add_argument(
        "--dossier-routines",
        help="le dossier de travail (absolu, avec empire.yaml) de ces routines (cron --workdir)",
    )
    for a in (prep, app, dfr):
        a.add_argument("--essai", action="store_true",
                       help="la relève jouée à blanc sur <profil>-essai (A7-8)")  # fmt: skip
    # C1 (J3) : plusieurs relèves préparées, jouées dans un même bloc, dans l'ordre des arguments.
    blc = actions.add_parser(
        "bloc",
        help="plusieurs relèves préparées dans un même bloc, dans l'ordre des arguments",
    )
    blc.add_argument("profils", nargs="*", help="les profils relevés, dans l'ordre")
    blc.add_argument(
        "--config",
        help="fichier empire.yaml (sinon l'ordre de config.chemin_par_defaut)",
    )
    blc.add_argument("--json", action="store_true", help="la même sortie, en JSON")
    blc.add_argument(
        "--executer", action="store_true", help="agir pour de bon (sinon à blanc)"
    )
    blc.add_argument("--sans-redemarrage", action="store_true",
                     help="témoin à la place de gateway restart (Hermes isolé)")  # fmt: skip
    p.set_defaults(func=_lancer)


def _rendre(r: Resultat, en_json: bool) -> int:
    if en_json:
        print(
            json.dumps(
                {"code": r.code, "lignes": r.lignes, "donnees": r.donnees},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("\n".join(r.lignes))
    return r.code


def _lancer(args: argparse.Namespace) -> int:
    try:
        reglages = config.charger(args.config)
    except FileNotFoundError as e:
        print(f"Relève : {e}", file=sys.stderr)
        return 2
    except config.ReglagesInvalides as e:
        print(f"Relève : réglages refusés\n{e}", file=sys.stderr)
        return 2
    redemarrer = not getattr(args, "sans_redemarrage", False)
    executer = getattr(args, "executer", False)
    essai = getattr(args, "essai", False)
    try:
        if args.action_releve == "bloc":
            r = procedure.appliquer_bloc(
                args.profils, reglages, executer=executer, redemarrer=redemarrer
            )
        elif args.action_releve == "preparer":
            r = procedure.preparer(
                args.profil, args.source, reglages, executer=executer,
                releve=args.releve, essai=essai,
                interpreteur_routines=args.interpreteur_routines,
                dossier_routines=args.dossier_routines,
            )  # fmt: skip
        elif args.action_releve == "appliquer":
            r = procedure.appliquer(
                args.profil, reglages, executer=executer, redemarrer=redemarrer,
                essai=essai,
            )  # fmt: skip
        elif args.action_releve == "defaire":
            r = procedure.defaire(
                args.profil, reglages, executer=executer, redemarrer=redemarrer,
                essai=essai,
            )  # fmt: skip
        elif args.action_releve == "cloturer":
            r = procedure.cloturer(args.profil, reglages, executer=executer)
        else:
            r = procedure.etat_liste(args.profil, reglages)
    except procedure.ErreurUsage as e:
        print(f"Relève : {e}", file=sys.stderr)
        return 2
    return _rendre(r, args.json)
