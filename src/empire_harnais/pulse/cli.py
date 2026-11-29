"""`empire pulse <action>` : recenser, releve, ecarts (docs/INTERFACES.md, § 3), chiffrer
(J3, C4, R50).

Codes de sortie : 0 accepté, 1 refusé, 2 erreur d'usage. Une ligne par manque ; `--json`
rend la même chose en JSON. Tout se fait en lecture seule, sauf les fichiers de `--sortie`.
`chiffrer` rend 1 dès qu'un déclencheur est signalé, muet ou en double.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.cartes import commun as cartes_commun
from empire_harnais.evaluateur.cout import charger_table
from empire_harnais.flux import reglages as flux_rg
from empire_harnais.pulse import base as base_mod
from empire_harnais.pulse import chiffrage as chiffrage_mod
from empire_harnais.pulse import couts as couts_mod
from empire_harnais.pulse import diagnostics
from empire_harnais.pulse import ecarts as ecarts_mod
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse import releve as releve_mod
from empire_harnais.pulse import suivi as suivi_mod
from empire_harnais.pulse.recenser import (
    CatalogueRefuse,
    ecrire_catalogue,
    recenser,
    verifier_sans_secret,
)
from empire_harnais.pulse.rendu import rendre_chiffrage, rendre_ecarts

ACCEPTE, REFUSE, USAGE = 0, 1, 2


def _reglages(args: argparse.Namespace) -> dict[str, Any] | None:
    deja = getattr(args, "reglages", None)
    if deja is not None:
        return deja
    try:
        return config.charger(args.config)
    except (OSError, ValueError) as exc:
        print(f"réglages illisibles : {exc}")
        return None


def _sortir(args: argparse.Namespace, donnees: Any, lignes: list[str]) -> None:
    if args.json:
        print(json.dumps(donnees, ensure_ascii=False))
    else:
        print("\n".join(lignes))


def _fichier(nom: str | None) -> Path | None:
    if not nom:
        return None
    chemin = rg.developper(nom)
    if not chemin.exists():
        raise FileNotFoundError(f"introuvable : {chemin}")
    return chemin


def _catalogue(args: argparse.Namespace, reglages: dict[str, Any]) -> dict[str, Any]:
    crontab = _fichier(getattr(args, "crontab", None))
    texte = crontab.read_text(encoding="utf-8") if crontab else None
    return recenser(reglages, crontab_texte=texte)


def cmd_recenser(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        explications = rg.lire_explications(reglages, args.explications)
        catalogue = _catalogue(args, reglages)
        base = _fichier(args.base)
        if base:
            changements = base_mod.comparer(
                base_mod.lire_base(base), catalogue, explications["changements"]
            )
            catalogue = {
                **catalogue,
                "changements": {**changements, "notes": explications["notes"]},
            }
            verifier_sans_secret(catalogue, rg.motifs_secrets(reglages))
    except (OSError, ValueError) as exc:
        print(f"recensement impossible : {exc}")
        return REFUSE if isinstance(exc, CatalogueRefuse) else USAGE
    json_, md = ecrire_catalogue(catalogue, rg.developper(args.sortie))
    r = catalogue["resume"]
    lignes = [f"{r['total']} déclencheurs recensés : {json_} et {md}"]
    lignes += [f"{cat} : {x['total']}" for cat, x in r["par_categorie"].items()]
    lignes += [f"à qualifier : {i}" for i in r["a_qualifier"]]
    if catalogue.get("changements"):
        lignes.append(
            f"changements depuis la base : {len(catalogue['changements']['changements'])}"
        )
    _sortir(args, {"accepte": True, "catalogue": str(json_), "resume": r}, lignes)
    return ACCEPTE


def cmd_releve(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    textes = releve_mod.capturer(reglages)
    dossier = releve_mod.enregistrer(textes, rg.developper(args.sortie))
    fichiers = sorted(p.name for p in dossier.glob("*.txt"))
    resume = diagnostics.resumer(releve_mod.analyser(textes))
    _sortir(
        args,
        {
            "accepte": True,
            "dossier": str(dossier),
            "fichiers": fichiers,
            "diagnostics": resume,
        },
        [
            f"relevé enregistré : {dossier} ({len(fichiers)} fichiers)",
            diagnostics.ligne(resume),
        ],
    )
    return ACCEPTE


def _ecrire_flux(args: argparse.Namespace, rapport: dict[str, Any]) -> str | None:
    """Une ligne au flux de l'Empire, par sa porte unique (EX-075). Rend le refus éventuel."""
    try:
        from empire_harnais.flux import ecrire

        statut = "ok" if rapport["resume"]["non_expliques"] == 0 else "ecarts"
        ecrire(
            {"type": "pulse_ecarts", "statut": statut, "source": "pulse"},
            config.charger(args.config),
        )
    except (ImportError, OSError, ValueError) as exc:
        # le flux est un ajout : son refus est dit, il ne masque pas le résultat
        return f"flux non écrit : {exc}"
    return None


def cmd_ecarts(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        regles = rg.lire_explications(reglages, args.explications)["regles"]
        cat_fichier = _fichier(args.catalogue)
        catalogue = (
            json.loads(cat_fichier.read_text(encoding="utf-8"))
            if cat_fichier
            else _catalogue(args, reglages)
        )
        dossier_releve = _fichier(args.releve)
    except (OSError, ValueError) as exc:
        print(f"comparaison impossible : {exc}")
        return USAGE
    textes = (
        releve_mod.lire(dossier_releve)
        if dossier_releve
        else releve_mod.capturer(reglages)
    )
    # les fichiers attendus suivent pulse.sources : un relevé incomplet est refusé
    rapport = ecarts_mod.comparer(
        catalogue, releve_mod.analyser(textes), regles, rg.sources(reglages)
    )
    rapport["releve_du"] = releve_mod.date_du_releve(dossier_releve)
    if args.sortie:
        _ecrire_rapport(args, rapport, textes, dossier_releve is None)
    lignes = [
        f"{e['categorie']} {e['cle']} : {e['type']} ({e['detail']})"
        for e in rapport["ecarts"]
        if not e["explique"]
    ]
    r = rapport["resume"]
    lignes.append(
        f"{r['total']} écarts, {r['expliques']} expliqués, {r['non_expliques']} non expliqués"
    )
    lignes.append(diagnostics.ligne(rapport["diagnostics"]))  # W2 (R62), une note
    if args.flux and (refus := _ecrire_flux(args, rapport)):
        lignes.append(refus)
    _sortir(args, rapport, lignes)
    return REFUSE if r["non_expliques"] else ACCEPTE


def _ecrire_rapport(
    args: argparse.Namespace,
    rapport: dict[str, Any],
    textes: dict[str, str],
    capture: bool,
) -> None:
    dossier = rg.developper(args.sortie)
    dossier.mkdir(parents=True, exist_ok=True)
    if capture:
        releve_mod.enregistrer(textes, dossier / "releve")
    (dossier / "ecarts.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (dossier / "ecarts.md").write_text(rendre_ecarts(rapport), encoding="utf-8")


# ---------------------------------------------------------------- chiffrer (J3, C4, R50)

CLE_SEUIL = "hermes_defauts.intervalle_ticker_s"


def _date(texte: str, option: str) -> datetime:
    try:
        return datetime.fromisoformat(texte)
    except ValueError as exc:
        raise ValueError(f"{option} : date ISO 8601 illisible ({texte})") from exc


def _seuil_double(reglages: dict[str, Any]) -> int:
    """Le seuil du double par écart : le ticker des routines, `pulse.hermes_defauts`."""
    valeur = rg.v(reglages, CLE_SEUIL)
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        raise ValueError(
            f"réglages illisibles : pulse.{CLE_SEUIL}, un entier positif est attendu"
        )
    return valeur


def _bases(reglages: dict[str, Any]) -> dict[str, Path]:
    """La state.db de chaque profil des réglages de Pulse (la racine est `default`)."""
    return {
        profil: dossier / "state.db" for profil, dossier in rg.profils(reglages).items()
    }


def _lignes_chiffrage(rapport: dict[str, Any]) -> list[str]:
    lignes = []
    for s in rapport["signaux"]:
        sessions = f" (sessions : {', '.join(s['sessions'])})" if s["sessions"] else ""
        lignes.append(f"{s['type']} {s['raison']} : {s['declencheur']}{sessions}")
    r = rapport["resume"]
    resume = (
        f"{r['tirs']} tirs de cron du {rapport['depuis']} au {rapport['jusqu_a']}, "
        f"coût connu {r['cout_usd']:.8f} $, {r['sans_cout']} sans coût ; "
        f"{r['signaux']} signaux ; {r['non_chiffres']} déclencheurs non chiffrés"
    )
    if rapport["bases_absentes"]:
        resume += f" ; bases absentes : {', '.join(rapport['bases_absentes'])}"
    return lignes + [resume]


def _ecrire_chiffrage(dossier: Path, rapport: dict[str, Any]) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "chiffrage.json").write_text(
        json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (dossier / "chiffrage.md").write_text(rendre_chiffrage(rapport), encoding="utf-8")


def cmd_chiffrer(args: argparse.Namespace) -> int:
    """Chaque déclenchement de la fenêtre, tracé et chiffré ; le muet et le double signalés."""
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        depuis, jusqu_a = chiffrage_mod.fenetre(
            _date(args.depuis, "--depuis"), _date(args.jusqu_a, "--jusqu-a")
        )
        seuil = _seuil_double(reglages)
        table = charger_table(args.prix)  # None : la table de l'évaluateur
        cat_fichier = _fichier(args.catalogue)
        catalogue = (
            json.loads(cat_fichier.read_text(encoding="utf-8"))
            if cat_fichier
            else _catalogue(args, reglages)
        )
        rapport = chiffrage_mod.chiffrer(
            catalogue,
            _bases(reglages),
            depuis=depuis,
            jusqu_a=jusqu_a,
            table=table,
            intervalle_ticker_s=seuil,
            attente_ms=flux_rg.attente_verrou_ms(reglages),
        )
        if args.sortie:
            _ecrire_chiffrage(rg.developper(args.sortie), rapport)
    except (OSError, ValueError, sqlite3.Error, yaml.YAMLError) as exc:
        print(f"chiffrage impossible : {exc}")
        return USAGE
    _sortir(args, rapport, _lignes_chiffrage(rapport))
    return REFUSE if rapport["signaux"] else ACCEPTE


# ---------------------------------------------------------------- couts (V2-3, R45, R46)


def _jsonl(chemin: str, option: str) -> list[dict[str, Any]]:
    """Un fichier JSONL ; absent ou illisible : ValueError ou OSError nommant l'option."""
    p = rg.developper(chemin)
    if not p.is_file():
        raise FileNotFoundError(f"{option} : fichier introuvable : {p}")
    lignes = []
    for numero, brut in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        if not brut.strip():
            continue
        try:
            lignes.append(json.loads(brut))
        except ValueError:
            raise ValueError(f"{option} : ligne {numero} illisible") from None
    return lignes


def _lancer(argv: list[str], delai: int) -> int:
    """Lance une commande sans shell, bornée par `delai` secondes."""
    try:
        return subprocess.run(
            argv, check=False, timeout=delai, capture_output=True
        ).returncode
    except subprocess.TimeoutExpired:
        return 124
    except OSError:
        return 127


def _lignes_couts(doc: dict[str, Any]) -> list[str]:
    lignes = [
        f"{profil} : {g['cout_usd']:.4f} USD"
        for profil, g in doc["rapport"]["generaux"].items()
    ]
    return lignes + [
        f"dépassement : {d['profil']} {d['periode']}" for d in doc["depassements"]
    ]


def _rendre_couts(doc: dict[str, Any]) -> str:
    r = doc["rapport"]
    lignes = [
        "# Le coût par général",
        "",
        f"Fenêtre : {r['depuis']} à {r['jusqu_a']}. Total : {r['total_usd']:.4f} USD.",
        "",
        "| Général | Coût (USD) | Sans coût | Appels | Admissions |",
        "| --- | --- | --- | --- | --- |",
    ]
    for profil, g in r["generaux"].items():
        lignes.append(
            f"| {profil} | {g['cout_usd']:.4f} | {g['sans_cout']} | {g['appels']} "
            f"| {g['admissions']} |"
        )
    lignes += ["", "## Dépassements", ""]
    lignes += [
        f"- {d['profil']} ({d['periode']}) : {d['depense_usd']:.4f} USD pour un plafond de "
        f"{d['plafond_usd']:.4f} USD"
        for d in doc["depassements"]
    ] or ["Aucun."]
    return "\n".join(lignes) + "\n"


def _ecrire_couts(dossier: Path, doc: dict[str, Any]) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "couts.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (dossier / "couts.md").write_text(_rendre_couts(doc), encoding="utf-8")


def _document_couts(
    args: argparse.Namespace,
    reglages: dict[str, Any],
    depuis: datetime,
    jusqu_a: datetime,
) -> dict[str, Any]:
    previsions = _jsonl(args.previsions, "--previsions") if args.previsions else None
    retours = _jsonl(args.retours, "--retours") if args.retours else None
    maintenant = _date(args.maintenant, "--maintenant") if args.maintenant else jusqu_a
    debut = min(depuis, jusqu_a - timedelta(days=7))
    collecte = couts_mod.collecter(reglages, depuis=debut, jusqu_a=jusqu_a)
    flux = couts_mod.lire_flux(reglages, depuis=debut, jusqu_a=jusqu_a)
    rapport = couts_mod.agreger(
        collecte, flux, reglages, depuis=depuis, jusqu_a=jusqu_a
    )
    deps = couts_mod.depassements(collecte, flux, reglages, jusqu_a=jusqu_a)
    cartes = []
    if args.cartes:
        for d in deps:
            carte = couts_mod.carte_depassement(d, reglages)
            cartes.append(
                {
                    "profil": carte["profil"],
                    "titre": carte["titre"],
                    "cle": carte["cle"],
                    "argv": couts_mod.argv_carte(carte, reglages),
                }
            )
    if args.envoyer:
        delai = int(rg.v(reglages, "commandes.delai_s", 120))
        for entree in cartes:
            entree["code"] = _lancer(entree["argv"], delai)
    doc: dict[str, Any] = {
        "accepte": not deps,
        "rapport": rapport,
        "depassements": deps,
        "cartes": cartes,
    }
    if previsions is not None:
        doc["brier"] = suivi_mod.brier_par_general(previsions, reglages)
    if retours is not None:
        doc["retours"] = suivi_mod.mesurer_retours(
            retours, reglages, maintenant=maintenant
        )
    return doc


def cmd_couts(args: argparse.Namespace) -> int:
    """Le coût par général d'une fenêtre, les dépassements de plafond, leurs cartes."""
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        if args.envoyer and not args.cartes:
            raise ValueError("--envoyer demande --cartes")
        depuis = _date(args.depuis, "--depuis")
        jusqu_a = _date(args.jusqu_a, "--jusqu-a")
        if depuis.tzinfo is None or jusqu_a.tzinfo is None:
            raise ValueError("--depuis et --jusqu-a : le fuseau horaire manque")
        if depuis >= jusqu_a:
            raise ValueError("--depuis doit précéder --jusqu-a")
        if args.sortie:
            cartes_commun.refuser_sous_hermes(
                rg.developper(args.sortie), "--sortie", reglages
            )
        doc = _document_couts(args, reglages, depuis, jusqu_a)
        if args.sortie:
            _ecrire_couts(rg.developper(args.sortie), doc)
        if args.flux:
            from empire_harnais.flux.ecrire import ecrire

            for ev in couts_mod.evenements_cout(doc["rapport"], doc["depassements"]):
                ecrire(ev, reglages)
    except (OSError, ValueError, sqlite3.Error, cartes_commun.ErreurUsage) as exc:
        print(f"coût impossible : {exc}", file=sys.stderr)
        return USAGE
    _sortir(args, doc, _lignes_couts(doc))
    return ACCEPTE if doc["accepte"] else REFUSE


def _commun(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--config", help="empire.yaml à lire (défaut : résolution du harnais)"
    )
    p.add_argument("--json", action="store_true", help="sortie JSON")
    p.add_argument(
        "--explications",
        help="fichier YAML d'explications (défaut : pulse.explications)",
    )


def register(subparsers: Any) -> None:
    pulse = subparsers.add_parser(
        "pulse", help="Pulse : le recensement des déclencheurs de l'Empire"
    )
    actions = pulse.add_subparsers(dest="action", required=True)

    p = actions.add_parser("recenser", help="écrire catalogue.json et catalogue.md")
    p.add_argument("--sortie", required=True, help="dossier où écrire le catalogue")
    p.add_argument(
        "--base", help="catalogue.json antérieur ou inventaire de J0 (inventaire-pulse.md)"
    )
    p.add_argument(
        "--crontab", help="texte de crontab enregistré, au lieu de `crontab -l`"
    )
    _commun(p)
    p.set_defaults(func=cmd_recenser)

    p = actions.add_parser(
        "releve", help="enregistrer le relevé brut indépendant (lecture seule)"
    )
    p.add_argument("--sortie", required=True, help="dossier du relevé")
    _commun(p)
    p.set_defaults(func=cmd_releve)

    p = actions.add_parser("ecarts", help="comparer le catalogue au relevé brut")
    p.add_argument("--catalogue", help="catalogue.json (défaut : recensé à l'instant)")
    p.add_argument(
        "--releve", help="dossier d'un relevé enregistré (défaut : relevé à l'instant)"
    )
    p.add_argument(
        "--crontab",
        help="texte de crontab enregistré, si le catalogue est recensé à l'instant",
    )
    p.add_argument(
        "--sortie", help="dossier où écrire ecarts.json, ecarts.md et le relevé capturé"
    )
    p.add_argument(
        "--flux", action="store_true", help="écrire une ligne au flux de l'Empire"
    )
    _commun(p)
    p.set_defaults(func=cmd_ecarts)

    p = actions.add_parser(
        "chiffrer",
        help="tracer et chiffrer chaque déclenchement d'une fenêtre (lecture seule)",
    )
    p.add_argument(
        "--depuis", required=True, help="début de la fenêtre, ISO 8601 avec fuseau"
    )
    p.add_argument(
        "--jusqu-a",
        dest="jusqu_a",
        required=True,
        help="fin de la fenêtre, exclue, ISO 8601 avec fuseau",
    )
    p.add_argument("--catalogue", help="catalogue.json (défaut : recensé à l'instant)")
    p.add_argument(
        "--crontab",
        help="texte de crontab enregistré, si le catalogue est recensé à l'instant",
    )
    p.add_argument(
        "--prix", help="table des prix YAML (défaut : celle de l'évaluateur)"
    )
    p.add_argument("--sortie", help="dossier où écrire chiffrage.json et chiffrage.md")
    p.add_argument(
        "--config", help="empire.yaml à lire (défaut : résolution du harnais)"
    )
    p.add_argument("--json", action="store_true", help="sortie JSON")
    p.set_defaults(func=cmd_chiffrer)

    p = actions.add_parser(
        "couts", help="le coût par général, ses dépassements de plafond (lecture seule)"
    )
    p.add_argument(
        "--depuis", required=True, help="début de la fenêtre, ISO 8601 avec fuseau"
    )
    p.add_argument(
        "--jusqu-a",
        dest="jusqu_a",
        required=True,
        help="fin de la fenêtre, exclue, ISO 8601 avec fuseau",
    )
    p.add_argument("--sortie", help="dossier où écrire couts.json et couts.md")
    p.add_argument(
        "--flux", action="store_true", help="écrire les lignes de coût au flux"
    )
    p.add_argument(
        "--cartes", action="store_true", help="composer une carte par dépassement"
    )
    p.add_argument(
        "--envoyer", action="store_true", help="lancer la création de chaque carte"
    )
    p.add_argument("--previsions", help="JSONL des prévisions, pour le score de Brier")
    p.add_argument("--retours", help="JSONL des retours, pour leur mesure")
    p.add_argument("--maintenant", help="heure de la mesure des retours, ISO 8601")
    p.add_argument(
        "--config", help="empire.yaml à lire (défaut : résolution du harnais)"
    )
    p.add_argument("--json", action="store_true", help="sortie JSON")
    p.set_defaults(func=cmd_couts)
