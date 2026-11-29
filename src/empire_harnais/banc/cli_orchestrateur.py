"""`empire banc orchestrateur` et `empire banc ablation` (V2-8, V28-16).

Sous `orchestrateur` : `noter`, `plan`, `figer`, `comparer`, `rejouer`. Sous `ablation` :
`variantes` et `juger`. Codes de sortie (docs/INTERFACES.md, § 3) : 0 accepté, 1 refusé, 2 erreur
d'usage. Aucune sortie ne montre une valeur d'attendu ni le texte d'un cas : des identifiants de
cas, des noms de champs, des chemins, des comptes et des empreintes.
"""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

from . import ablation as ab
from . import cas as cs
from . import orchestrateur as orch
from . import plan as pl
from . import rejeu as rj

ERREURS = (OSError, ValueError, KeyError, yaml.YAMLError)


def _erreur(message: str) -> int:
    print(f"erreur : {message}", file=sys.stderr)
    return 2


def _json(donnees: Any) -> None:
    print(json.dumps(donnees, ensure_ascii=False, indent=2))


def _lire_json(chemin: str) -> dict[str, Any]:
    donnees = json.loads(Path(chemin).expanduser().read_text(encoding="utf-8"))
    if not isinstance(donnees, dict):
        raise ValueError(f"{chemin} : un objet JSON est attendu")
    return donnees


# ---------------------------------------------------------------- orchestrateur


def _noter(args: argparse.Namespace) -> int:
    try:
        rapport = orch.noter(config.charger(), args.resultats, essais=args.essais)
    except ERREURS as e:
        return _erreur(str(e))
    if args.json:
        _json(rapport)
    else:
        for e in rapport["par_cas"]:
            etat = "reussi" if e["reussi"] else "echoue"
            ecarts = f" ({', '.join(e['ecarts'])})" if e["ecarts"] else ""
            print(
                f"{e['cas']} : {etat}, {e['essais_reussis']}/{e['essais_lus']} essais{ecarts}"
            )
        print(
            f"taux {rapport['taux_reussite']:.2f}, {rapport['cas_reussis']} réussis, "
            f"{rapport['cas_echoues']} échoués, {rapport['essais']} essais exigés"
        )
    return 0 if rapport["cas_echoues"] == 0 else 1


def _plan(args: argparse.Namespace) -> int:
    try:
        plan = orch.planifier(
            config.charger(),
            profil=args.profil,
            version=Path(args.version),
            travail=Path(args.travail),
            essais=args.essais,
        )
    except pl.PlanRefuse as e:
        if args.json:
            _json({"accepte": False, "manques": e.raisons})
        else:
            print("refusé :")
            print("\n".join(e.raisons))
        return 1
    except ERREURS as e:
        return _erreur(str(e))
    if args.json:
        commandes = [
            {"cas": c.cas, "argv": list(c.argv), "corps": str(c.corps)}
            for c in plan.commandes
        ]
        _json(
            {
                "accepte": True,
                "version": plan.version,
                "board": plan.board,
                "commandes": commandes,
            }
        )
    else:
        print(
            f"version {plan.version}, board {plan.board}, {len(plan.commandes)} cartes"
        )
        for c in plan.commandes:
            print(shlex.join(c.argv))
    return 0


def _figer(args: argparse.Namespace) -> int:
    try:
        chemin = orch.figer(
            config.charger(),
            demande=args.demande,
            fiche=args.fiche,
            source=args.source,
            dossier=Path(args.dossier) if args.dossier else None,
        )
    except (cs.BancHorsForme, ValueError) as e:
        if args.json:
            _json({"accepte": False, "manques": [str(e)]})
        else:
            print(f"refusé : {e}")
        return 1
    except ERREURS as e:
        return _erreur(str(e))
    if args.json:
        _json({"accepte": True, "chemin": str(chemin)})
    else:
        print(chemin)
    return 0


def _comparer(args: argparse.Namespace) -> int:
    try:
        comp = orch.comparer(_lire_json(args.avant), _lire_json(args.apres))
    except ERREURS as e:
        return _erreur(str(e))
    if args.json:
        _json(comp)
    else:
        print(f"régressions : {', '.join(comp['regressions']) or 'aucune'}")
        print(f"gains : {', '.join(comp['gains']) or 'aucun'}")
        print(
            f"taux {comp['taux_avant']} puis {comp['taux_apres']} ; jetons {comp['delta_jetons']}"
        )
    return 1 if comp["regressions"] else 0


def _rejouer(args: argparse.Namespace) -> int:
    try:
        rejeu = orch.rejouer(
            config.charger(),
            cibles=args.cible,
            candidate=Path(args.candidate),
            en_place=Path(args.en_place) if args.en_place else None,
            resultats=Path(args.resultats),
            archive=Path(args.archive),
        )
    except rj.CiblesRefusees as e:
        if args.json:
            _json({"accepte": False, "manques": [str(e)]})
        else:
            print(f"candidate refusée : {e}")
        return 1
    except (rj.ArchiveImpossible, *ERREURS) as e:
        return _erreur(str(e))
    rapport = rejeu.rapport
    if args.json:
        _json({"chemin": str(rejeu.chemin), "rapport": rapport})
    else:
        print(
            f"{rapport['verdict_banc']} : taux {rapport['taux_reussite']}, plancher "
            f"{rapport['plancher']}, régressions {len(rapport['regressions'])}, boucle "
            f"{rapport['boucle']}, archive {rapport['commit_archive']} ; rapport {rejeu.chemin}"
        )
    return 0 if rapport["verdict_banc"] == rj.ADOPTE else 1


# ---------------------------------------------------------------- ablation


def _variantes(args: argparse.Namespace) -> int:
    try:
        rendues = ab.variantes(Path(args.soul), Path(args.sortie))
    except ERREURS as e:
        return _erreur(str(e))
    for v in rendues:
        print(f"{v.dossier.name} : ligne {v.ligne.numero}")
    print(f"{len(rendues)} variantes sous {args.sortie}")
    return 0


def _juger(args: argparse.Namespace) -> int:
    try:
        base = _lire_json(args.base)
        dossier = Path(args.variantes).expanduser()
        rapports = {f.stem: _lire_json(str(f)) for f in sorted(dossier.glob("*.json"))}
        jugement = ab.juger(base, rapports)
    except ERREURS as e:
        return _erreur(str(e))
    if args.json:
        _json(jugement)
    else:
        for ligne in jugement["lignes"]:
            verdict = (
                "causerait une erreur" if ligne["causerait_erreur"] else "retirable"
            )
            print(f"{ligne['variante']} : {verdict}, jetons {ligne['delta_jetons']}")
        print(f"{len(jugement['retirables'])} retirables sur {len(jugement['lignes'])}")
    return 0


# ---------------------------------------------------------------- les analyseurs


def _entier(texte: str) -> int:
    try:
        return int(texte)
    except ValueError as e:
        raise argparse.ArgumentTypeError("un entier est attendu") from e


def _register_orchestrateur(actions: argparse._SubParsersAction) -> None:
    o = actions.add_parser(
        "orchestrateur", help="le banc de l'orchestrateur (classement)"
    )
    sous = o.add_subparsers(dest="sous_action", required=True)

    n = sous.add_parser("noter", help="note les fiches obtenues, en k essais sur k")
    n.add_argument("--resultats", required=True, help="<cas>/<k>/classement.md")
    n.add_argument(
        "--essais", type=_entier, help="k exigé (défaut : banc.orchestrateur.essais)"
    )
    n.add_argument("--json", action="store_true")
    n.set_defaults(func=_noter)

    p = sous.add_parser(
        "plan", help="le plan des essais, un par cas et par essai ; rien n'est lancé"
    )
    p.add_argument("--profil", required=True, help="le profil d'essai de -p")
    p.add_argument(
        "--version", required=True, help="le dossier de la version de doctrine"
    )
    p.add_argument(
        "--travail", required=True, help="dossier existant, hors git, des corps"
    )
    p.add_argument("--essais", type=_entier)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_plan)

    f = sous.add_parser(
        "figer", help="fige une mission passée en cas du banc, dans l'instance"
    )
    f.add_argument("--demande", required=True)
    f.add_argument("--fiche", required=True, help="la fiche de classement acceptée")
    f.add_argument(
        "--source", required=True, help="d'où vient la mission (une carte, une date)"
    )
    f.add_argument("--dossier", help="le dossier des cas de l'instance")
    f.add_argument("--json", action="store_true")
    f.set_defaults(func=_figer)

    c = sous.add_parser(
        "comparer", help="les régressions et les gains de deux rapports"
    )
    c.add_argument("--avant", required=True)
    c.add_argument("--apres", required=True)
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=_comparer)

    j = sous.add_parser("rejouer", help="rejoue une version candidate de doctrine")
    j.add_argument("--cible", action="append", required=True, help="une cible déclarée")
    j.add_argument("--candidate", required=True)
    j.add_argument("--en-place", help="le dossier de la version en place")
    j.add_argument("--resultats", required=True)
    j.add_argument("--archive", required=True, help="le dépôt git de l'archive")
    j.add_argument("--json", action="store_true")
    j.set_defaults(func=_rejouer)


def _register_ablation(actions: argparse._SubParsersAction) -> None:
    a = actions.add_parser(
        "ablation", help="la retirer causerait-elle une erreur ? (un SOUL)"
    )
    sous = a.add_subparsers(dest="sous_action", required=True)

    v = sous.add_parser("variantes", help="une variante du SOUL par ligne permanente")
    v.add_argument("--soul", required=True)
    v.add_argument("--sortie", required=True, help="dossier neuf ou vide")
    v.set_defaults(func=_variantes)

    j = sous.add_parser("juger", help="juge les rapports de note des variantes")
    j.add_argument("--base", required=True, help="le rapport de note du SOUL entier")
    j.add_argument("--variantes", required=True, help="un <variante>.json par variante")
    j.add_argument("--json", action="store_true")
    j.set_defaults(func=_juger)


def register(actions: argparse._SubParsersAction) -> None:
    """Pose `orchestrateur` et `ablation` sous `empire banc`."""
    _register_orchestrateur(actions)
    _register_ablation(actions)
