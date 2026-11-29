"""A3-4 · La routine d'échantillonnage sur default : tirer, consigner, créer les cartes de revue.

Le script `profils/default/scripts/controle/echantillonner.py` appelle `principal()`. Il lit
les cartes finies (`status = 'done'`) d'un board dans sa `kanban.db`, lue par une copie hors
de `chemins.hermes`, ouverte en lecture seule (`mode=ro`), jamais en place (intégration de la
fin), depuis un curseur ; d'une carte, il ne lit que `id`, `assignee`, `status`, `body`
et `completed_at`. Il tire l'échantillon (A3-3) et rend son plan en JSON sur sa sortie.

À blanc par défaut : il rend le plan (graine, cartes tirées, paquets, commandes) et n'écrit
rien. Avec `--executer`, il consigne chaque paquet (A3-6), lance pour chaque carte tirée
`hermes kanban --board <b> create <titre> --body-file <paquet> --assignee <profils.controleur>
--skill <grille> --idempotency-key revue-<id>`, puis avance le curseur. Une carte neuve, et non
`request-review`, qui ne prend qu'une carte `running` ou `ready` (kanban_db.py:3267).

Celui qui fait ne juge pas : une carte tenue par `profils.controleur` ne lui est jamais confiée.
`--verdict <fichier>` lit un verdict (A3-8) et ajoute son lot à l'historique (A3-2), une seule
fois par carte de revue.

C10 (R68) : le tirage lit l'intensité de chaque général dans l'historique (A3-2) et la passe à
`tirer`. Avec `--executer`, chaque tirage ajoute à `--historique` une ligne par général dont
une carte est lue (`controle/historique.py`), pour les seules cartes que le curseur dépasse ;
le plan les porte sous `historique`. À blanc, rien n'est écrit, et le plan porte les lignes
que `--executer` écrirait. La simulation (`controle/simulation.py`) joue le même chemin,
`tirer_le_passage`, sans base, sans commande et sans modèle.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.garde import profil_hermes

from . import historique
from ._commun import RefusControle, masquer, motifs, reglage
from .echantillon import assigne, tirer
from .generaux_commun import ErreurUsage
from .generaux_echanges import copier_base
from .paquet import consigner, paquet_revue, serialiser
from .passage import ajouter_lot, horodatage, lire_historique
from .observation import intensite_observee, lire_releves
from .pieces import skills_du_controleur
from .rapport import rapport_harnais
from .jugement import skills_de_la_revue
from .revue import COUCHE_ADVERSE, couches_actives
from .verdict import lot_du_verdict

COLONNES = ("id", "assignee", "status", "body", "completed_at")
REQUETE = (
    "SELECT id, assignee, status, body, completed_at FROM tasks "
    "WHERE status = 'done' AND completed_at IS NOT NULL "
    "AND (completed_at > ? OR (completed_at = ? AND id > ?)) "
    "ORDER BY completed_at, id"
)
CURSEUR_VIDE = {"completed_at": -1, "id": ""}
PREFIXE_COPIE = "empire-routine-"
DELAI_COMMANDE_S = 120
CHAMPS_DU_VERDICT = ("revue", "carte", "general")


# ---------------------------------------------------------------- la base et le curseur


def ouvrir_lecture_seule(chemin: Path, delai_ms: int) -> sqlite3.Connection:
    """La `kanban.db` en mode `ro` : elle n'est jamais ouverte en écriture."""
    if not chemin.is_file():
        raise RefusControle(f"base introuvable : {chemin}")
    uri = f"{chemin.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True, timeout=max(delai_ms, 0) / 1000)


def lire_cartes(
    base: Path,
    curseur: dict[str, Any],
    delai_ms: int,
    hermes: Path | None = None,
) -> list[dict[str, Any]]:
    """Les cartes finies après le curseur, dans l'ordre (completed_at, id).

    La base n'est jamais ouverte là où elle est : en WAL, même en `mode=ro`, SQLite ferait
    naître ses fichiers `-wal` et `-shm` à côté d'elle, sous `chemins.hermes`. Elle se copie,
    avec ses fichiers `-wal` et `-shm`, dans un dossier temporaire hors de `hermes`, comme
    `generaux_echanges.copier_base` ; la copie s'ouvre en `mode=ro`, puis s'efface."""
    if not base.is_file():
        raise RefusControle(f"base introuvable : {base}")
    racine = Path(tempfile.gettempdir()).resolve()
    if hermes is not None and racine.is_relative_to(
        Path(hermes).expanduser().resolve()
    ):
        raise RefusControle(f"le dossier temporaire {racine} est sous chemins.hermes")
    with tempfile.TemporaryDirectory(prefix=PREFIXE_COPIE) as dossier:
        try:
            copie = copier_base(base, Path(dossier))
        except ErreurUsage as e:
            raise RefusControle(f"base illisible : {base} ({e})") from None
        con = ouvrir_lecture_seule(copie, delai_ms)
        try:
            rangees = con.execute(
                REQUETE,
                (curseur["completed_at"], curseur["completed_at"], curseur["id"]),
            ).fetchall()
        finally:
            con.close()
    return [dict(zip(COLONNES, rangee)) for rangee in rangees]


def lire_curseur(chemin: Path) -> dict[str, Any]:
    if not chemin.exists():
        return dict(CURSEUR_VIDE)
    try:
        curseur = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise RefusControle(f"curseur illisible : {chemin}") from None
    if (
        not isinstance(curseur, dict)
        or not isinstance(curseur.get("completed_at"), int)
        or not isinstance(curseur.get("id"), str)
    ):
        raise RefusControle(f"curseur {chemin} : completed_at (entier) et id attendus")
    return {"completed_at": curseur["completed_at"], "id": curseur["id"]}


def ecrire_curseur(chemin: Path, curseur: dict[str, Any]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_name(f".{chemin.name}.part")
    provisoire.write_text(
        json.dumps(curseur, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(provisoire, chemin)


# ---------------------------------------------------------------- le passage


def _entree(
    carte: dict[str, Any],
    niveau: int | None,
    couches: list[int],
    grille: dict[str, Any],
) -> dict[str, Any]:
    ident = carte["id"]
    return {
        "revue": {"id": f"revue-{ident}", "intensite": niveau, "couches": couches},
        "carte": {"id": ident, "titre": f"Carte {ident}", "corps": carte["body"] or ""},
        "artefact": [],
        "preuves": [],
        "grille": grille,
    }


def _commande(
    hermes: list[str],
    board: str,
    ident: str,
    chemin: Path,
    controleur: str,
    skills: list[str],
) -> list[str]:
    argv = [*hermes, "kanban", "--board", board, "create", f"Revue de {ident}"]
    argv += ["--body-file", str(chemin), "--assignee", controleur]
    for nom in skills:
        argv += ["--skill", nom]
    return argv + ["--idempotency-key", f"revue-{ident}"]


def preparer(
    cartes: list[dict[str, Any]],
    tirage: dict[str, Any],
    reglages: dict[str, Any],
    harnais: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Les cartes tirées et leurs paquets de revue, sans rien écrire ni lancer. Une carte tenue
    par `profils.controleur` est écartée ; un paquet à forme de secret est refusé. Les skills
    de chaque carte sont ceux de la revue de son général (V24-8) ; avec `harnais` (V24-6),
    chaque paquet porte le commit du harnais et le modèle juge."""
    controleur = reglage(reglages, "profils.controleur")
    skills = skills_du_controleur(reglages)
    couches = [c for c in couches_actives(reglages) if c != COUCHE_ADVERSE]
    par_id = {c["id"]: c for c in cartes}
    tirees: list[str] = []
    ecartees: dict[str, str] = {}
    refusees: dict[str, str] = {}
    prets: list[dict[str, Any]] = []
    for ident in tirage["tirees"]:
        carte = par_id[ident]
        if carte["assignee"] == controleur:
            ecartees[ident] = (
                f"tenue par profils.controleur ({controleur}) : celui qui fait ne juge pas, "
                "humain_requis"
            )
            continue
        tirees.append(ident)
        skills_carte = skills_de_la_revue(reglages, assigne(carte))
        grille = {
            "skills": skills_carte,
            "statuts": reglage(reglages, "revue.statuts"),
            "severites": reglage(reglages, "revue.severites"),
        }
        paquet = paquet_revue(
            _entree(carte, tirage["intensites"][ident], couches, grille)
        )
        if harnais is not None:
            paquet["harnais"] = dict(harnais)
        try:
            _, empreinte, nom = serialiser(paquet, reglages)
        except RefusControle as refus:
            refusees[ident] = str(refus)
            continue
        prets.append(
            {
                "carte": ident,
                "paquet": paquet,
                "sha256": empreinte,
                "nom": nom,
                "skills": skills_carte,
            }
        )
    return {
        "controleur": controleur,
        "skills": skills,
        "tirees": tirees,
        "ecartees": ecartees,
        "refusees": refusees,
        "prets": prets,
    }


def tirer_le_passage(
    cartes: list[dict[str, Any]],
    anciennes: list[dict[str, Any]],
    reglages: dict[str, Any],
    graine: int | None,
    *,
    releves: list[dict[str, str]] | None = None,
    maintenant: dt.datetime | None = None,
    harnais: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Le tirage d'un passage, de l'intensité de chaque général (C10-3) aux paquets, sans rien
    écrire ni lancer : le chemin commun de la routine et de la simulation (C10-9).

    Avec `releves` (V24-4), l'état rejoué de chaque général passe par `intensite_observee` avant
    le tirage ; `bases` garde l'état rejoué, `etats` porte l'état appliqué."""
    etats = historique.intensites(anciennes, historique.generaux(cartes), reglages)
    bases = None
    if releves is not None:
        if maintenant is None:
            raise RefusControle("maintenant : requis avec les relèves")
        bases = {g: e for g, (e, _) in etats.items()}
        etats = {
            g: _observee(g, e, r, releves, reglages, maintenant)
            for g, (e, r) in etats.items()
        }
    tirage = tirer(
        cartes, reglages, graine=graine, etats={g: e for g, (e, _) in etats.items()}
    )
    prepare = preparer(cartes, tirage, reglages, harnais)
    sorts = historique.sorts(cartes, tirage, prepare["ecartees"], prepare["refusees"])
    return {
        **prepare,
        "tirage": tirage,
        "etats": etats,
        "sorts": sorts,
        "bases": bases,
    }


def _observee(
    general: str,
    etat: str,
    raison: str,
    releves: list[dict[str, str]],
    reglages: dict[str, Any],
    maintenant: dt.datetime,
) -> tuple[str, str]:
    """L'état appliqué d'un général et sa raison : celle de l'observation, puis celle du rejeu."""
    monte, regle = intensite_observee(general, etat, releves, reglages, maintenant)
    if regle is None:
        return etat, raison
    return monte, f"{regle} ; état rejoué : {raison}"


def lignes_du_passage(
    cartes: list[dict[str, Any]],
    tire: dict[str, Any],
    anciennes: list[dict[str, Any]],
    reglages: dict[str, Any],
) -> list[dict[str, Any]]:
    """Les lignes de tirage des `cartes`, masquées, sans les cartes qu'un tirage a déjà
    écrites à l'historique (C10-6)."""
    deja = historique.cartes_ecrites(anciennes)
    neuves = [c for c in cartes if c["id"] not in deja]
    lignes = historique.lignes(
        neuves,
        tire["tirage"],
        tire["etats"],
        tire["sorts"],
        horodatage(),
        tire.get("bases"),
    )
    return historique.masquer_lignes(lignes, motifs(reglages))


def passage(
    args: argparse.Namespace, reglages: dict[str, Any]
) -> tuple[dict[str, Any], int]:
    """Le plan du passage ; avec `--executer`, consigne, lance, écrit le tirage à l'historique
    et avance le curseur."""
    chemin_curseur = Path(args.curseur)
    curseur = lire_curseur(chemin_curseur)
    hermes = config.valeur(
        reglages, "chemins.hermes", config.du_socle("chemins.hermes")
    )
    cartes = lire_cartes(
        Path(args.db),
        curseur,
        reglage(reglages, "bases.attente_verrou_ms"),
        hermes=Path(str(hermes)).expanduser(),
    )
    chemin_historique = Path(args.historique)
    anciennes = lire_historique(chemin_historique)
    rapport = rapport_harnais(reglages)
    observation: dict[str, Any] = {}
    if getattr(args, "releves", None):
        observation = {
            "releves": lire_releves(Path(args.releves), reglages),
            "maintenant": dt.datetime.now().astimezone(),
        }
    tire = tirer_le_passage(
        cartes, anciennes, reglages, args.graine, harnais=rapport, **observation
    )
    tirage = tire["tirage"]
    hermes = config.commande_hermes(reglages)
    consignes = Path(args.consignes)
    plan: dict[str, Any] = {
        "executer": bool(args.executer),
        "board": args.board,
        "graine": tirage["graine"],
        "rapport": rapport,
        "lues": len(cartes),
        "tirees": tire["tirees"],
        "porte_p7": tirage["porte_p7"],
        "nommees": tirage["nommees"],
        "ecartees": tire["ecartees"],
        "refusees": tire["refusees"],
        "paquets": [],
        "commandes": [],
        "notes": tirage.get("notes", []),
    }
    a_lancer = []
    for pret in tire["prets"]:
        ident, chemin = pret["carte"], consignes / pret["nom"]
        argv = _commande(
            hermes, args.board, ident, chemin, tire["controleur"], pret["skills"]
        )
        plan["paquets"].append(
            {"carte": ident, "chemin": str(chemin), "sha256": pret["sha256"]}
        )
        plan["commandes"].append(argv)
        a_lancer.append((ident, pret["paquet"], argv))
    if not args.executer:
        plan["historique"] = lignes_du_passage(cartes, tire, anciennes, reglages)
        return plan, 0
    echec = _lancer(plan, a_lancer, consignes, reglages)
    fait = cartes
    if echec is not None:
        fait = cartes[: next(i for i, c in enumerate(cartes) if c["id"] == echec)]
    # L'historique avant le curseur : une carte déjà écrite ne l'est pas deux fois.
    plan["historique"] = lignes_du_passage(fait, tire, anciennes, reglages)
    historique.ecrire(chemin_historique, plan["historique"])
    if fait:
        curseur = {"completed_at": fait[-1]["completed_at"], "id": fait[-1]["id"]}
        ecrire_curseur(chemin_curseur, curseur)
    plan["curseur"] = curseur
    return plan, 0 if echec is None else 1


def _lancer(
    plan: dict[str, Any],
    a_lancer: list[tuple[str, dict[str, Any], list[str]]],
    consignes: Path,
    reglages: dict[str, Any],
) -> str | None:
    """Consigne et lance dans l'ordre ; rend la carte de la première commande ratée, ou None."""
    plan["lancees"] = []
    echec = None
    racine = Path(
        config.valeur(reglages, "chemins.hermes", config.du_socle("chemins.hermes"))
    ).expanduser()
    for ident, paquet, argv in a_lancer:
        consigner(paquet, consignes, reglages)
        try:
            sortie = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=DELAI_COMMANDE_S,
                check=False,
                env=profil_hermes.environnement(argv, racine, os.environ),
            )
            code = sortie.returncode
            # M10 : les deux flux, quel que soit le code de retour.
            profil_hermes.verifier(
                profil_hermes.profil_nomme(argv), sortie.stdout, sortie.stderr
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            code = type(e).__name__
        except profil_hermes.ProfilIncertain as e:
            code = f"un refus ({e})"
        if code != 0:
            echec = ident
            plan["echecs"] = {ident: f"kanban create a rendu {code}"}
            break
        plan["lancees"].append(ident)
    return echec


# ---------------------------------------------------------------- le verdict


def compter_verdict(
    chemin: Path, historique: Path, reglages: dict[str, Any], executer: bool
) -> dict[str, Any]:
    """Le lot du verdict ajouté à l'historique, une seule fois par carte de revue."""
    try:
        verdict = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise RefusControle(f"verdict illisible : {chemin}") from None
    if not isinstance(verdict, dict):
        raise RefusControle("verdict : une table JSON attendue")
    for champ in CHAMPS_DU_VERDICT:
        if not isinstance(verdict.get(champ), str) or not verdict[champ].strip():
            raise RefusControle(f"verdict.{champ} absent : un texte attendu")
    lot = lot_du_verdict(verdict, reglages)
    rendu = {c: verdict[c] for c in CHAMPS_DU_VERDICT} | {"lot": lot}
    if lot is None:
        return rendu | {"ajout": "aucun lot"}
    if any(x.get("revue") == verdict["revue"] for x in lire_historique(historique)):
        return rendu | {"ajout": "déjà compté, une seule fois par carte de revue"}
    if not executer:
        return rendu | {"ajout": "à blanc, rien d'écrit"}
    ligne = ajouter_lot(
        historique,
        verdict["general"],
        verdict["carte"],
        lot,
        reglages,
        revue=verdict["revue"],
    )
    return rendu | {"ajout": "ajouté", "ligne": ligne}


# ---------------------------------------------------------------- la commande


def analyser(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="echantillonner",
        description="La routine d'échantillonnage du Contrôleur (A3-4) ; à blanc par défaut.",
    )
    p.add_argument(
        "--config", help="empire.yaml ; sans lui, config.charger() le cherche"
    )
    p.add_argument(
        "--db", required=True, help="la kanban.db du board, lue en lecture seule"
    )
    p.add_argument("--board", required=True, help="le board des cartes de revue")
    p.add_argument("--curseur", required=True, help="le fichier du curseur (JSON)")
    p.add_argument(
        "--historique", required=True, help="l'historique d'intensité (JSONL)"
    )
    p.add_argument(
        "--consignes", required=True, help="le dossier des paquets consignés"
    )
    p.add_argument(
        "--graine", type=int, help="la graine du tirage ; sans elle, le système"
    )
    p.add_argument(
        "--releves",
        help="le dossier des relèves : l'intensité de chaque général monte après une relève (V24-4)",
    )
    p.add_argument("--executer", action="store_true", help="consigner, lancer, avancer")
    p.add_argument("--verdict", help="un verdict JSON dont le lot va à l'historique")
    return p.parse_args(argv)


def principal(argv: list[str] | None = None) -> int:
    """Codes : 0 accepté, 1 refusé ou commande ratée, 2 erreur d'usage."""
    args = analyser(argv)
    compiles = motifs({})
    try:
        reglages = config.charger(args.config)
        compiles = motifs(reglages)
        plan, code = passage(args, reglages)
        if args.verdict:
            plan["verdict"] = compter_verdict(
                Path(args.verdict), Path(args.historique), reglages, bool(args.executer)
            )
    except (ValueError, OSError, sqlite3.Error) as e:
        message = json.dumps({"erreur": str(e)}, ensure_ascii=False)
        print(masquer(message, compiles), file=sys.stderr)
        return 1
    print(masquer(json.dumps(plan, ensure_ascii=False, indent=2), compiles))
    return code
