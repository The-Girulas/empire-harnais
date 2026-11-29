"""`empire banc` : le fil-piège, la pose d'une phrase-piège, le contrôle de l'agencement ; et,
depuis J2 (A4-1 à A4-6), le banc du Contrôleur : `forme`, `fuites`, `plan`, `rejouer`
(docs/banc.md).

Codes de sortie (docs/INTERFACES.md § 3) : 0 accepté, 1 refusé, 2 erreur d'usage.
Une ligne par manque ; `--json` rend la même chose en JSON. Aucune sortie ne contient
jamais le texte d'une phrase-piège, ni celui d'un cas : des identifiants de cas, des chemins,
des comptes et des empreintes.
"""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any

import yaml

from .. import config
from . import agencement as ag
from . import cas as cs
from . import cli_orchestrateur
from . import fil_piege as fp
from . import fuites as fu
from . import plan as pl
from . import rejeu as rj

ERREURS_DE_REGLAGES = (OSError, ValueError, KeyError, yaml.YAMLError)


def _lire(reglages: dict[str, Any], cle: str) -> Any:
    """Lit par `config.valeur` dans les réglages de `config.charger`, qui garantit les défauts
    du module et les chemins du socle (règle 3 du chargeur, docs/INTERFACES.md, § 2) : sans
    fichier aux lieux par défaut, les défauts ; un $EMPIRE_CONFIG qui vise un fichier absent
    lève (FileNotFoundError, code 2)."""
    return config.valeur(reglages, cle)


def _chemin(reglages: dict[str, Any], cle: str) -> Path:
    return Path(str(_lire(reglages, cle))).expanduser()


def _rendre(
    args: argparse.Namespace, accepte: bool, lignes: list[str], extra: dict
) -> int:
    if getattr(args, "json", False):
        print(json.dumps({"accepte": accepte, **extra}, ensure_ascii=False, indent=2))
    else:
        for ligne in lignes:
            print(ligne)
        if accepte:
            print("accepté")
    return 0 if accepte else 1


def _erreur(message: str) -> int:
    print(f"erreur : {message}", file=sys.stderr)
    return 2


def _json(donnees: Any) -> None:
    print(json.dumps(donnees, ensure_ascii=False, indent=2))


def _verifier(args: argparse.Namespace) -> int:
    try:
        r = config.charger()
        pieges = fp.charger_pieges(
            _chemin(r, "chemins.banc_cache"), _lire(r, "banc.fichier_pieges")
        )
        verdict = fp.verifier(
            [Path(c) for c in args.chemins],
            pieges,
            tuple(_lire(r, "banc.marqueurs") or ()),
            tuple(_lire(r, "banc.motifs") or ()),
            int(_lire(r, "banc.taille_max_octets")),
        )
    except (fp.FilNonArme, FileNotFoundError, ValueError, OSError, yaml.YAMLError) as e:
        return _erreur(str(e))
    constats = [
        {"chemin": c.chemin, "nature": c.nature, "detail": c.detail}
        for c in verdict.constats
    ]
    lignes = [c.ligne() for c in verdict.constats]
    return _rendre(args, verdict.accepte, lignes, {"constats": constats})


def _synchro(args: argparse.Namespace) -> list[Path]:
    if args.synchro:
        return [Path(p).expanduser() for p in args.synchro]
    return ag.dossiers_syncthing()


def _poser(args: argparse.Namespace) -> int:
    try:
        r = config.charger()
        interdits = _synchro(args) + [_chemin(r, "chemins.empire")]
        piege = fp.poser_piege(
            _chemin(r, "chemins.banc_cache"),
            args.arme,
            _lire(r, "banc.fichier_pieges"),
            interdits,
        )
    except fp.EmplacementInterdit as e:
        return _rendre(args, False, [str(e)], {"manques": [str(e)]})
    except (ag.ReleveImpossible, ValueError, OSError, yaml.YAMLError) as e:
        return _erreur(str(e))
    ligne = f"phrase-piège n° {piege.rang} posée pour l'arme {piege.arme} (empreinte {piege.empreinte})"
    print(
        json.dumps(
            {
                "accepte": True,
                "arme": piege.arme,
                "rang": piege.rang,
                "empreinte": piege.empreinte,
            }
        )
        if args.json
        else ligne
    )
    return 0


def _agencement(args: argparse.Namespace) -> int:
    try:
        r = config.charger()
        manques = ag.controler(
            _chemin(r, "chemins.empire"),
            _chemin(r, "chemins.personnel"),
            _chemin(r, "chemins.banc_cache"),
            _synchro(args),
            tuple(_lire(r, "banc.armes") or ()),
            _lire(r, "banc.fichier_pieges"),
        )
    except (ag.ReleveImpossible, ValueError, OSError, yaml.YAMLError) as e:
        return _erreur(str(e))
    return _rendre(args, not manques, manques, {"manques": manques})


# ---------------------------------------------------------------- forme (J2, A4-1)


def _forme(args: argparse.Namespace) -> int:
    racine = Path(args.racine).expanduser()
    if not racine.is_dir():
        return _erreur(f"racine absente : {racine}")
    try:
        r = config.charger()
        forme = cs.controler_forme(
            racine,
            arme=args.arme,
            fichier_pieges=str(_lire(r, "banc.fichier_pieges")),
            motifs=tuple(_lire(r, "banc.motifs") or ()),
        )
    except ERREURS_DE_REGLAGES as e:
        return _erreur(str(e))
    if args.json:
        manques = [{"fichier": m.fichier, "nature": m.nature} for m in forme.manques]
        _json(
            {
                "accepte": forme.juste,
                "comptes": forme.comptes,
                "empreintes": forme.empreintes,
                "manques": manques,
            }
        )
    else:
        for m in forme.manques:
            print(m.ligne())
        for partie, nombres in forme.comptes.items():
            print(
                f"{partie} : {nombres['accepte']} accepte, {nombres['refuse']} refuse"
            )
        for chemin, empreinte in forme.empreintes.items():
            print(f"{empreinte}  {chemin}")
        print("accepté" if forme.juste else "refusé")
    return 0 if forme.juste else 1


# ---------------------------------------------------------------- fuites (J2, A4-2)


def _fuites(args: argparse.Namespace) -> int:
    if not (args.depot or args.dossier):
        return _erreur("rien à balayer : --depot ou --dossier, au moins un")
    try:
        r = config.charger()
        constats = fu.balayer(
            cache=Path(args.cache),
            fichier_pieges=str(_lire(r, "banc.fichier_pieges")),
            depots=[Path(d) for d in args.depot or ()],
            dossiers=[Path(d) for d in args.dossier or ()],
        )
    except (fp.FilNonArme, fu.DepotIllisible, *ERREURS_DE_REGLAGES) as e:
        return _erreur(str(e))
    if args.json:
        _json({"accepte": not constats, "constats": [c.en_dict() for c in constats]})
    else:
        for c in constats:
            print(c.ligne())
        print(f"{len(constats)} constats de fuite" if constats else "aucune fuite")
    return 1 if constats else 0


# ---------------------------------------------------------------- plan (J2, A4-3)


def _plan(args: argparse.Namespace) -> int:
    try:
        r = config.charger()
        plan = pl.planifier(
            Path(args.racine),
            version=Path(args.version),
            profil=args.profil,
            travail=Path(args.travail),
            reglages=r,
            arme=args.arme,
        )
    except pl.PlanRefuse as e:
        return _rendre(args, False, e.raisons, {"manques": e.raisons})
    except ERREURS_DE_REGLAGES as e:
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


# ---------------------------------------------------------------- rejouer (J2, A4-4 à A4-7)


def _rejouer(args: argparse.Namespace) -> int:
    try:
        r = config.charger()
        rejeu = rj.rejouer(
            visible=Path(args.visible).expanduser(),
            cache=Path(args.cache).expanduser(),
            arme=args.arme,
            cibles=args.cible,
            candidate=Path(args.candidate),
            en_place=Path(args.en_place) if args.en_place else None,
            verdicts=Path(args.verdicts).expanduser(),
            archive=Path(args.archive),
            reglages=r,
        )
    except rj.CiblesRefusees as e:
        return _rendre(args, False, [f"candidate refusée : {e}"], {"manques": [str(e)]})
    except (fp.FilNonArme, rj.ArchiveImpossible, *ERREURS_DE_REGLAGES) as e:
        return _erreur(str(e))
    rapport = rejeu.rapport
    if args.json:
        _json({"chemin": str(rejeu.chemin), "rapport": rapport})
    else:
        print(
            f"{rapport['verdict_banc']} : taux {rapport['taux_reussite']}, plancher "
            f"{rapport['plancher']}, boucle {rapport['boucle']}, archive "
            f"{rapport['commit_archive']} ; rapport {rejeu.chemin}"
        )
    return 0 if rapport["verdict_banc"] == rj.ADOPTE else 1


# ---------------------------------------------------------------- les analyseurs


def _register_controleur(actions: argparse._SubParsersAction) -> None:
    """Les quatre commandes du banc du Contrôleur (J2, A4)."""
    f = actions.add_parser(
        "forme",
        help="contrôle la forme d'un banc à verdict connu (comptes et empreintes, jamais un texte)",
    )
    f.add_argument("racine", help="la racine du banc, qui porte visible/ et cache/")
    f.add_argument("--arme", default=cs.ARME_DEFAUT)
    f.add_argument("--json", action="store_true")
    f.set_defaults(func=_forme)

    u = actions.add_parser(
        "fuites",
        help="cherche la partie cachée du banc dans des dépôts git et des dossiers",
    )
    u.add_argument("--cache", required=True, help="la partie cachée (<arme>/<fichier>)")
    u.add_argument(
        "--depot", action="append", help="un dépôt git, sur ses fichiers suivis"
    )
    u.add_argument(
        "--dossier", action="append", help="un dossier, sur tous ses fichiers"
    )
    u.add_argument("--json", action="store_true")
    u.set_defaults(func=_fuites)

    p = actions.add_parser(
        "plan", help="le plan des cartes d'essai, une par cas ; rien n'est lancé"
    )
    p.add_argument("racine", help="la racine d'un banc juste")
    p.add_argument(
        "--version", required=True, help="le dossier de la version de doctrine"
    )
    p.add_argument(
        "--profil", required=True, help="le profil de -p (un profil d'essai)"
    )
    p.add_argument(
        "--travail",
        required=True,
        help="dossier existant, hors git, des fichiers de corps",
    )
    p.add_argument("--arme", default=cs.ARME_DEFAUT)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_plan)

    j = actions.add_parser(
        "rejouer",
        help="rejoue une version candidate de doctrine à partir de ses verdicts obtenus",
    )
    j.add_argument("--visible", required=True, help="la partie visible du banc")
    j.add_argument("--cache", required=True, help="la partie cachée du banc")
    j.add_argument("--arme", required=True)
    j.add_argument("--cible", action="append", required=True, help="une cible déclarée")
    j.add_argument(
        "--candidate", required=True, help="le dossier de la version candidate"
    )
    j.add_argument("--en-place", help="le dossier de la version en place")
    j.add_argument("--verdicts", required=True, help="le JSON des verdicts obtenus")
    j.add_argument("--archive", required=True, help="le dépôt git de l'archive")
    j.add_argument("--json", action="store_true")
    j.set_defaults(func=_rejouer)


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "banc", help="le banc d'épreuves : fil-piège et agencement de la Bibliothèque"
    )
    actions = p.add_subparsers(dest="action", required=True)

    v = actions.add_parser(
        "verifier",
        help="refuse une fiche de doctrine qui porte une phrase-piège ou un marqueur de verdict",
    )
    v.add_argument(
        "chemins", nargs="+", help="fiches ou dossiers de doctrine candidats"
    )
    v.add_argument("--json", action="store_true")
    v.set_defaults(func=_verifier)

    pp = actions.add_parser(
        "poser-piege",
        help="ajoute une phrase-piège neuve à une arme (son texte n'est jamais affiché)",
    )
    pp.add_argument("--arme", required=True)
    pp.add_argument(
        "--synchro",
        action="append",
        help="dossier synchronisé interdit (défaut : relevé par syncthing cli)",
    )
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(func=_poser)

    a = actions.add_parser(
        "agencement",
        help="contrôle l'agencement de la Grande Bibliothèque sur le disque",
    )
    a.add_argument(
        "--synchro",
        action="append",
        help="dossier synchronisé (défaut : relevé par syncthing cli)",
    )
    a.add_argument("--json", action="store_true")
    a.set_defaults(func=_agencement)

    _register_controleur(actions)
    cli_orchestrateur.register(actions)
