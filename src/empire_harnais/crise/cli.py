"""`empire crise <sous-commande>` (K-15) : état, échéances, déclarer, redescendre,
main-courante, verifier ; V2-5 : attente, previens, logistique, router, silence ; H3 :
periode ouvrir et clore, previens revoir, horizon designer et suites, --depart."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import Any, TextIO

from empire_harnais import config
from empire_harnais.crise import (
    _temps,
    attente,
    ecrits,
    horizon,
    horloges,
    logistique,
    main_courante,
    periodes,
    personnelle,
    previens,
    registre,
    silence,
)
from empire_harnais.crise.modes import ActeRefuse


class _Parseur(argparse.ArgumentParser):
    def error(self, message: str):  # noqa: ANN201
        raise ValueError(message)


def _heure(texte: str) -> datetime:
    moment = _temps.lire_iso(texte)
    if moment is None:
        raise ValueError(f"heure ISO 8601 à fuseau attendue, reçu {texte!r}")
    return moment


def _departs(valeurs: list[str]) -> dict[str, datetime] | None:
    """`--depart <régime>=<heure ISO à fuseau>`, répétable ; une forme fautive lève ValueError."""
    departs: dict[str, datetime] = {}
    for valeur in valeurs:
        regime, egal, heure = valeur.partition("=")
        if not egal or not regime.strip():
            raise ValueError(
                f"--depart : <régime>=<heure ISO à fuseau> attendu, reçu {valeur!r}"
            )
        if regime in departs:
            raise ValueError(f"--depart : régime {regime!r} donné deux fois")
        departs[regime] = _heure(heure)
    return departs or None


def _pieces(chemin: str, forme: type) -> Any:
    """Le fichier JSON de `--pieces` ; une forme autre que `forme` lève ValueError."""
    with open(chemin, encoding="utf-8") as f:
        try:
            objet = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"--pieces {chemin} : JSON illisible ({e})") from e
    if not isinstance(objet, forme):
        nom = "un objet" if forme is dict else "une liste"
        raise ValueError(f"--pieces {chemin} : {nom} JSON est attendu")
    return objet


def _exercice(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    p.add_argument("--exercice", action="store_true")
    return p


def _parseur_v2_5(sous: Any) -> None:
    """Les sous-commandes de V2-5 : attente, previens, logistique, router, silence."""
    a = sous.add_parser("attente").add_subparsers(
        dest="acte", required=True, parser_class=_Parseur
    )
    ap = _exercice(a.add_parser("poser"))
    ap.add_argument("identifiant")
    ap.add_argument("--decision", required=True)
    ap.add_argument("--reversibilite", required=True)
    ap.add_argument("--delai-dommage", required=True)
    ap.add_argument("--demi-vie", required=True)
    ap.add_argument("--heure-limite", required=True, type=_heure)
    ap.add_argument("--auteur", required=True)
    ad = _exercice(a.add_parser("decider"))
    ad.add_argument("identifiant")
    ad.add_argument("--auteur", required=True)
    _exercice(a.add_parser("classer"))
    v = sous.add_parser("previens").add_subparsers(
        dest="acte", required=True, parser_class=_Parseur
    )
    vp = _exercice(v.add_parser("poser"))
    vp.add_argument("identifiant")
    vp.add_argument("--condition", required=True)
    vp.add_argument("--decision", required=True)
    vp.add_argument("--auteur", required=True)
    vc = _exercice(v.add_parser("clore"))
    vc.add_argument("identifiant")
    vc.add_argument("--auteur", required=True)
    vc.add_argument("--raison", required=True)
    _exercice(v.add_parser("liste"))
    vr = _exercice(v.add_parser("revoir"))
    vr.add_argument("numero", type=int)
    vr.add_argument("identifiants", nargs="+")
    vr.add_argument("--auteur", required=True)
    lg = sous.add_parser("logistique").add_subparsers(
        dest="acte", required=True, parser_class=_Parseur
    )
    ln = _exercice(lg.add_parser("noter"))
    ln.add_argument("quoi")
    ln.add_argument("--qui", required=True)
    lb = _exercice(lg.add_parser("bilan"))
    lb.add_argument("--qui", required=True)
    ro = _exercice(sous.add_parser("router"))
    ro.add_argument("--niveau", required=True)
    ro.add_argument("--crise", action="store_true")
    ro.add_argument("--previens")
    _exercice(sous.add_parser("silence"))


def _parseur_h3(sous: Any) -> None:
    """Les sous-commandes de H3 : periode ouvrir et clore, horizon designer et suites."""
    pe = sous.add_parser("periode").add_subparsers(
        dest="acte", required=True, parser_class=_Parseur
    )
    po = _exercice(pe.add_parser("ouvrir"))
    po.add_argument("--tempo", required=True)
    po.add_argument("--duree", required=True)
    po.add_argument("--personnelle", action="store_true")
    pc = _exercice(pe.add_parser("clore"))
    pc.add_argument("numero", type=int)
    pc.add_argument("--pieces", required=True)
    pc.add_argument("--personnelle", action="store_true")
    h = sous.add_parser("horizon").add_subparsers(
        dest="acte", required=True, parser_class=_Parseur
    )
    hd = _exercice(h.add_parser("designer"))
    hd.add_argument("qui")
    hd.add_argument("--auteur", required=True)
    hs = _exercice(h.add_parser("suites"))
    hs.add_argument("numero", type=int)
    hs.add_argument("--auteur", required=True)
    hs.add_argument("--pieces", required=True)


def _parseur() -> argparse.ArgumentParser:
    p = _Parseur(prog="empire crise", add_help=False)
    sous = p.add_subparsers(dest="commande", required=True, parser_class=_Parseur)
    et = sous.add_parser("etat")
    et.add_argument("--personnelle", action="store_true")
    et.add_argument("--exercice", action="store_true")
    e = sous.add_parser("echeances")
    e.add_argument("regime")
    e.add_argument("depart", type=_heure)
    m = sous.add_parser("main-courante")
    m.add_argument("--debut", required=True, type=_heure)
    m.add_argument("--fin", required=True, type=_heure)
    m.add_argument("--exercice", action="store_true")
    m.add_argument("--personnelle", action="store_true")
    v = sous.add_parser("verifier")
    v.add_argument("dossier")
    d = sous.add_parser("declarer")
    d.add_argument("mode")
    d.add_argument("--auteur", required=True)
    d.add_argument("--chef", required=True)
    d.add_argument("--objectif", action="append", default=[])
    d.add_argument("--declencheur", action="append", default=[])
    d.add_argument("--scenario")
    d.add_argument("--suppleant")
    d.add_argument("--depart", action="append", default=[])
    d.add_argument("--exercice", action="store_true")
    d.add_argument("--personnelle", action="store_true")
    r = sous.add_parser("redescendre")
    r.add_argument("mode")
    r.add_argument("--auteur", required=True)
    r.add_argument("--raison", required=True)
    r.add_argument("--critere", action="append", default=[])
    r.add_argument("--accord")
    r.add_argument("--exercice", action="store_true")
    r.add_argument("--personnelle", action="store_true")
    _parseur_v2_5(sous)
    _parseur_h3(sous)
    return p


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _executer(
    args: argparse.Namespace, reglages: dict[str, Any], sortie: TextIO
) -> int:
    def ecrire(texte: str) -> None:
        sortie.write(texte + "\n")

    if getattr(args, "personnelle", False):
        reglages = personnelle.contexte(reglages)
    commande = args.commande
    if commande == "etat":
        e = registre.etat(reglages, args.exercice)
        ecrire(f"mode : {e['mode']} (rang {e['rang']})")
        ecrire(f"depuis : {e['depuis'] or '-'}")
        ecrire(f"chef de cellule : {e['chef_cellule'] or '-'}")
        ecrire(f"suppleant : {e['suppleant'] or '-'}")
        ecrire(f"allume : {', '.join(e['allume']) or '-'}")
        ecrire(f"documents : {', '.join(e['documents']) or '-'}")
    elif commande == "echeances":
        for jalon, moment in horloges.echeances(args.regime, args.depart, reglages):
            ecrire(f"{jalon} {_temps.iso(moment)}")
    elif commande == "main-courante":
        for ligne in main_courante.produire(
            debut=args.debut,
            fin=args.fin,
            reglages=reglages,
            exercice=args.exercice,
        ):
            ecrire(ligne)
    elif commande == "verifier":
        manques = ecrits.verifier_dossier(
            args.dossier, reglages, maintenant=_maintenant()
        )
        lignes = [f"ÉCHEC {nom} : {m}" for nom, ms in manques.items() for m in ms]
        for ligne in lignes:
            ecrire(ligne)
        return 1 if lignes else 0
    elif commande == "declarer":
        entree = registre.declarer(
            args.mode, auteur=args.auteur, chef_cellule=args.chef,
            objectifs=args.objectif, declencheurs=args.declencheur,
            reglages=reglages, horloge=_maintenant, scenario=args.scenario,
            suppleant=args.suppleant, exercice=args.exercice,
            departs=_departs(args.depart),
        )  # fmt: skip
        ecrire(f"mode : {entree['mode']} depuis {entree['ts']}")
    elif commande == "redescendre":
        entree = registre.redescendre(
            args.mode, auteur=args.auteur, raison=args.raison, reglages=reglages,
            horloge=_maintenant, exercice=args.exercice,
            criteres_sortie=dict.fromkeys(args.critere, True) or None,
            accord=args.accord,
        )  # fmt: skip
        ecrire(f"mode : {entree['mode']} depuis {entree['ts']}")
    elif commande in ("attente", "previens", "logistique", "router", "silence"):
        _executer_v2_5(args, reglages, ecrire)
    elif commande in ("periode", "horizon"):
        _executer_h3(args, reglages, ecrire)
    return 0


def _executer_h3(args: argparse.Namespace, reglages: dict[str, Any], ecrire) -> None:
    commun = {"reglages": reglages, "horloge": _maintenant, "exercice": args.exercice}
    commande, acte = args.commande, args.acte
    if (commande, acte) == ("periode", "ouvrir"):
        e = periodes.ouvrir(tempo=args.tempo, duree=args.duree, **commun)
        ecrire(f"période {e['numero']} ouverte, fin_prevue {e['fin_prevue']}")
    elif (commande, acte) == ("periode", "clore"):
        pieces = _pieces(args.pieces, dict)
        e = periodes.clore(
            args.numero, temps=pieces.get("temps"),
            decisions=pieces.get("decisions") or [],
            reflexion=pieces.get("reflexion"), **commun,
        )  # fmt: skip
        ecrire(f"période {e['numero']} close à {e['ts']}")
    elif (commande, acte) == ("horizon", "designer"):
        e = horizon.designer(args.qui, auteur=args.auteur, **commun)
        ecrire(f"anticipation : {e['qui']} depuis {e['ts']}")
    elif (commande, acte) == ("horizon", "suites"):
        e = horizon.poser_suites(
            args.numero, _pieces(args.pieces, list), auteur=args.auteur, **commun
        )
        ecrire(f"suites de la période {e['numero']} : {len(e['suites'])} posées")


def _executer_v2_5(args: argparse.Namespace, reglages: dict[str, Any], ecrire) -> None:
    ex = args.exercice
    commun = {"reglages": reglages, "horloge": _maintenant, "exercice": ex}
    commande, acte = args.commande, getattr(args, "acte", None)
    if (commande, acte) == ("attente", "poser"):
        attente.poser(
            args.identifiant, decision=args.decision,
            reversibilite=args.reversibilite, delai_dommage=args.delai_dommage,
            demi_vie=args.demi_vie, heure_limite=args.heure_limite,
            auteur=args.auteur, **commun,
        )  # fmt: skip
    elif (commande, acte) == ("attente", "decider"):
        attente.decider(args.identifiant, auteur=args.auteur, **commun)
    elif (commande, acte) == ("attente", "classer"):
        for d in attente.classer(reglages, _maintenant(), ex):
            fin = " ÉCHUE" if d["echue"] else ""
            ecrire(f"{d['identifiant']} {d['reversibilite']} {d['echeance']}{fin}")
    elif (commande, acte) == ("previens", "poser"):
        previens.poser(
            args.identifiant, condition=args.condition, decision=args.decision,
            auteur=args.auteur, **commun,
        )  # fmt: skip
    elif (commande, acte) == ("previens", "clore"):
        previens.clore(
            args.identifiant, auteur=args.auteur, raison=args.raison, **commun
        )
    elif (commande, acte) == ("previens", "revoir"):
        previens.revoir(args.numero, args.identifiants, auteur=args.auteur, **commun)
    elif (commande, acte) == ("previens", "liste"):
        for o in previens.ouverts(reglages, ex):
            ecrire(f"{o['identifiant']} {o['decision']} {o['condition']}")
    elif (commande, acte) == ("logistique", "noter"):
        logistique.noter(args.quoi, qui=args.qui, **commun)
    elif (commande, acte) == ("logistique", "bilan"):
        b = logistique.bilan(args.qui, reglages, _maintenant(), ex)
        ecrire(f"eveil : {b['eveil']}")
        ecrire(f"depuis le repas : {b['depuis_repas']}")
        ecrire(f"endormi : {'oui' if b['endormi'] else 'non'}")
        ecrire(f"propositions : {', '.join(b['propositions']) or '-'}")
        ecrire(f"a reporter : {', '.join(b['a_reporter']) or '-'}")
    elif commande == "router":
        alerte = {
            "niveau": args.niveau,
            "crise": args.crise,
            "previens": args.previens,
        }
        ecrire(silence.router(alerte, reglages, ex))
    elif commande == "silence":
        for r in silence.routines(reglages, ex):
            ecrire(f"{r['geste']} {r['profil']} {r['routine']}")


def principal(
    argv: list[str],
    reglages: dict[str, Any] | None = None,
    sortie: TextIO | None = None,
) -> int:
    """Rend un code : 0 ; 1 pour des manques d'écrits ; 2 pour un argument mal formé ou un
    acte refusé (chaque raison écrite)."""
    sortie = sortie if sortie is not None else sys.stdout
    try:
        args = _parseur().parse_args(argv)
    except ValueError as e:
        sortie.write(f"argument mal formé : {e}\n")
        return 2
    try:
        if reglages is None:
            reglages = config.charger()
        return _executer(args, reglages, sortie)
    except ActeRefuse as e:
        for raison in e.raisons:
            sortie.write(f"REFUS : {raison}\n")
        return 2
    except (ValueError, OSError) as e:
        sortie.write(f"ERREUR : {e}\n")
        return 2
