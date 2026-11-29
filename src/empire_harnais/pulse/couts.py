"""Le coût par général, lu par Pulse (V2-3 ; R45, R46 ; EX-535 à EX-539, EX-541, EX-152, EX-400).

Trois sources de Hermes, chacune lue par copie hors de `chemins.hermes`, jamais en place :
- `session_model_usage` de la `state.db` : une ligne par session, modèle, route de facturation et
  tâche (hermes_state_schema.py:78-98) ; un appel auxiliaire en session y est déjà
  (`record_auxiliary_usage`), avec un statut de coût nul ;
- `executions` de `cron/executions.db` : une exécution par ligne, sans coût
  (cron/executions.py:60-90) ;
- `cron/usage_audit.jsonl` : une ligne par tir de routine (cron/scheduler.py:1255-1276,
  :2537-2556).
Le flux apporte l'appel auxiliaire hors session et les admissions (crochets.py).

Le coût d'un général est celui de sa base, plus l'auxiliaire hors session du flux. Une ligne
`appel_modele` du flux n'est jamais ajoutée (elle est déjà dans la base), ni un auxiliaire en
session. Un coût inconnu reste inconnu : il compte dans `sans_cout`, jamais pour zéro. Pulse
signale seulement : aucun réglage n'est changé, aucun profil coupé, aucun fichier de Hermes écrit.

Toute date est un `datetime` à fuseau ou un texte ISO 8601 à fuseau ; une date sans fuseau lève
`ValueError`. Une heure rendue s'écrit en ISO 8601 UTC, suffixe `Z`, à la seconde.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.cartes import commun
from empire_harnais.flux import reglages as flux_rg
from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.pulse import reglages as rg

DEFAUTS: dict[str, Any] = {
    "pulse.cout.sources": [
        "session_model_usage",
        "executions",
        "usage_audit",
        "auxiliaires",
        "admissions",
    ],
    "pulse.cout.plafonds": {},
    "pulse.cout.preuve_sessions_max": 5,
    "pulse.cout.board": None,
    "pulse.retours.minimum": 10,
    "pulse.retours.hausse_semaines": 3,
}

STATUTS_COUT = {"actual": "reel", "estimated": "estime", "included": "inclus"}
FICHIER_BASE = "state.db"
FICHIER_EXECUTIONS = "cron/executions.db"
FICHIER_AUDIT = "cron/usage_audit.jsonl"
JOUR = timedelta(days=1)
SEMAINE = timedelta(days=7)
_FICHIER_DU_JOUR = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl$")


def reglage(reglages: dict[str, Any] | None, cle: str) -> Any:
    """Une clé de V2-3 ; son défaut (`DEFAUTS`) tant que la clé manque."""
    if cle not in DEFAUTS:
        raise KeyError(cle)
    valeur = config.valeur(reglages or {}, cle, None)
    return copy.deepcopy(DEFAUTS[cle]) if valeur is None else valeur


# ---------------------------------------------------------------- les dates


def moment(valeur: Any, nom: str = "date") -> datetime:
    """Un instant à fuseau, en UTC. Une date sans fuseau ou illisible lève ValueError."""
    if isinstance(valeur, datetime):
        lu = valeur
    elif isinstance(valeur, str):
        try:
            lu = datetime.fromisoformat(valeur)
        except ValueError:
            raise ValueError(f"{nom} : date ISO 8601 illisible") from None
    else:
        raise ValueError(f"{nom} : une date est attendue")
    if lu.tzinfo is None:
        raise ValueError(f"{nom} : le fuseau horaire manque")
    return lu.astimezone(UTC)


def _fenetre(depuis: Any, jusqu_a: Any) -> tuple[datetime | None, datetime | None]:
    d = None if depuis is None else moment(depuis, "depuis")
    j = None if jusqu_a is None else moment(jusqu_a, "jusqu_a")
    return d, j


def _dans(instant: datetime | None, d: datetime | None, j: datetime | None) -> bool:
    if instant is None:
        return d is None and j is None
    return (d is None or instant >= d) and (j is None or instant < j)


def iso(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lire_iso(texte: Any) -> datetime | None:
    try:
        return moment(texte)
    except ValueError:
        return None


def _epoch(valeur: Any) -> datetime | None:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(valeur, UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _iso_ou_none(instant: datetime | None) -> str | None:
    return None if instant is None else iso(instant)


def _r(x: float) -> float:
    return round(x, 8)


# ---------------------------------------------------------------- la lecture d'une copie


def _copie(chemin: Any, reglages: dict[str, Any]) -> Path:
    """Refuse un chemin sous `chemins.hermes`, puis un fichier absent."""
    commun.refuser_sous_hermes(chemin, "copie", reglages)
    p = Path(chemin)
    if not p.is_file():
        raise FileNotFoundError(f"copie introuvable : {p}")
    return p


def _requete(copie: Path, reglages: dict[str, Any], table: str, requete: str) -> list:
    with commun.ouvrir_copie(copie, reglages) as con:
        present = commun.lire_base(
            con,
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        )
        if not present:
            raise ValueError(f"la table {table} manque dans {copie.name}")
        return commun.lire_base(con, requete)


def _cout(statut: Any, estime: Any, reel: Any) -> tuple[float | None, str]:
    """La règle du coût d'une ligne de `session_model_usage` (fait 2 : statut nul)."""
    estime = estime if isinstance(estime, (int, float)) else 0.0
    reel = reel if isinstance(reel, (int, float)) else 0.0
    if statut == "actual":
        return _r(reel), STATUTS_COUT[statut]
    if statut == "estimated":
        return _r(estime), STATUTS_COUT[statut]
    if statut == "included":
        return 0.0, STATUTS_COUT[statut]
    if statut == "unknown":
        return None, "inconnu"
    if estime > 0:
        return _r(estime), "estime"
    return None, "inconnu"


def lire_usage_modeles(
    copie: Any, reglages: dict[str, Any], *, depuis: Any = None, jusqu_a: Any = None
) -> list[dict[str, Any]]:
    """Les lignes de `session_model_usage` d'une copie de `state.db` (EX-537). Rien d'autre
    n'est lu : ni `sessions`, ni titre, ni message, ni invite."""
    d, j = _fenetre(depuis, jusqu_a)
    p = _copie(copie, reglages)
    rangees = _requete(
        p,
        reglages,
        "session_model_usage",
        "SELECT session_id, model, billing_provider, task, api_call_count, input_tokens, "
        "output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens, "
        "estimated_cost_usd, actual_cost_usd, cost_status, first_seen, last_seen "
        "FROM session_model_usage",
    )
    lignes = []
    for r in rangees:
        premier, dernier = _epoch(r[13]), _epoch(r[14])
        if not _dans(dernier or premier, d, j):
            continue
        cout, statut = _cout(r[12], r[10], r[11])
        lignes.append(
            {
                "session": str(r[0]),
                "modele": str(r[1]),
                "fournisseur": str(r[2] or ""),
                "tache": str(r[3] or "") or "principal",
                "appels": int(r[4] or 0),
                "tokens_entree": int(r[5] or 0),
                "tokens_sortie": int(r[6] or 0),
                "tokens_cache_lu": int(r[7] or 0),
                "tokens_cache_ecrit": int(r[8] or 0),
                "tokens_raisonnement": int(r[9] or 0),
                "cout_usd": cout,
                "statut_cout": statut,
                "premier": _iso_ou_none(premier),
                "dernier": _iso_ou_none(dernier),
            }
        )
    return sorted(lignes, key=lambda x: (x["session"], x["modele"], x["tache"]))


def lire_executions(
    copie: Any, reglages: dict[str, Any], *, depuis: Any = None, jusqu_a: Any = None
) -> list[dict[str, Any]]:
    """Les exécutions d'une copie de `cron/executions.db` (EX-535). Le texte de `error` ne
    sort jamais : seul `en_erreur` dit s'il y en a un."""
    d, j = _fenetre(depuis, jusqu_a)
    p = _copie(copie, reglages)
    rangees = _requete(
        p,
        reglages,
        "executions",
        "SELECT id, job_id, status, claimed_at, started_at, finished_at, "
        "delivery_outcome, error FROM executions",
    )
    lues = []
    for r in rangees:
        reclame = _lire_iso(r[3])
        if reclame is None or not _dans(reclame, d, j):
            continue
        debut = _lire_iso(r[4]) or reclame
        livraison = (
            r[6] if isinstance(r[6], str) and IDENTIFIANT.fullmatch(r[6]) else None
        )
        lues.append(
            (
                reclame,
                {
                    "execution": str(r[0]),
                    "routine": str(r[1]),
                    "statut": str(r[2]),
                    "debut": iso(debut),
                    "fin": _iso_ou_none(_lire_iso(r[5])),
                    "livraison": livraison,
                    "en_erreur": bool(isinstance(r[7], str) and r[7].strip()),
                },
            )
        )
    lues.sort(key=lambda x: (x[0], x[1]["execution"]))
    return [x[1] for x in lues]


def _entier(valeur: Any) -> int:
    return valeur if isinstance(valeur, int) and not isinstance(valeur, bool) else 0


def lire_audit_cron(
    copie: Any, reglages: dict[str, Any], *, depuis: Any = None, jusqu_a: Any = None
) -> dict[str, list]:
    """Les tirs d'une copie de `cron/usage_audit.jsonl` (EX-536). Ni `deliver_target`, ni le
    texte de `error`. Une ligne illisible donne `<fichier>:<numéro>`, jamais un silence."""
    d, j = _fenetre(depuis, jusqu_a)
    p = _copie(copie, reglages)
    tirs: list[dict[str, Any]] = []
    illisibles: list[str] = []
    texte = p.read_text(encoding="utf-8", errors="replace")
    for numero, brut in enumerate(texte.splitlines(), start=1):
        if not brut.strip():
            continue
        try:
            ligne = json.loads(brut)
        except ValueError:
            ligne = None
        instant = _lire_iso(ligne.get("ts")) if isinstance(ligne, dict) else None
        if instant is None:
            illisibles.append(f"{p.name}:{numero}")
            continue
        if not _dans(instant, d, j):
            continue
        tirs.append(
            {
                "ts": iso(instant),
                "routine": str(ligne.get("job_id") or "")[:128],
                "tir": str(ligne.get("fire_id") or "")[:128],
                "tokens_entree": _entier(ligne.get("prompt_tokens")),
                "tokens_sortie": _entier(ligne.get("completion_tokens")),
                "tokens_total": _entier(ligne.get("total_tokens")),
                "modele": str(ligne.get("model") or "")[:160],
                "duree_ms": _entier(ligne.get("duration_ms")),
                "silencieux": bool(ligne.get("response_silent")),
                "en_erreur": bool(ligne.get("error")),
            }
        )
    return {"tirs": tirs, "illisibles": illisibles}


# ---------------------------------------------------------------- la collecte par profil


def _empreinte(chemin: Path) -> str:
    h = hashlib.sha256()
    with chemin.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _recopier(origine: Path, destination: Path, voisins: bool) -> None:
    """La base et ses `-wal` et `-journal`, jamais un `-shm` (SQLite le rebâtit)."""
    shutil.copyfile(origine, destination)
    if voisins:
        for suffixe in ("-wal", "-journal"):
            voisin = origine.with_name(origine.name + suffixe)
            if voisin.is_file():
                shutil.copyfile(
                    voisin, destination.with_name(destination.name + suffixe)
                )


def _collecter_profil(
    dossier: Path, reglages: dict[str, Any], sources: set[str], d: datetime, j: datetime
) -> dict[str, Any]:
    res: dict[str, Any] = {
        "usage": [],
        "executions": [],
        "tirs": [],
        "illisibles": [],
        "empreintes": {},
        "manques": [],
    }
    plan = []
    if "session_model_usage" in sources:
        plan.append((FICHIER_BASE, "state.db", True))
    if "executions" in sources:
        plan.append((FICHIER_EXECUTIONS, "executions.db", True))
    if "usage_audit" in sources:
        plan.append((FICHIER_AUDIT, "usage_audit.jsonl", False))
    with tempfile.TemporaryDirectory(prefix="empire-couts-") as prive:
        for relatif, nom, voisins in plan:
            origine = dossier / relatif
            if not origine.is_file():
                res["manques"].append(f"{relatif} : fichier absent")
                continue
            copie = Path(prive) / nom
            try:
                _recopier(origine, copie, voisins)
                res["empreintes"][relatif] = _empreinte(copie)
                if relatif == FICHIER_BASE:
                    res["usage"] = lire_usage_modeles(
                        copie, reglages, depuis=d, jusqu_a=j
                    )
                elif relatif == FICHIER_EXECUTIONS:
                    res["executions"] = lire_executions(
                        copie, reglages, depuis=d, jusqu_a=j
                    )
                else:
                    lu = lire_audit_cron(copie, reglages, depuis=d, jusqu_a=j)
                    res["tirs"], res["illisibles"] = lu["tirs"], lu["illisibles"]
            except (commun.ErreurUsage, ValueError, OSError) as exc:
                res["manques"].append(f"{relatif} : {exc}")
    return res


def collecter(reglages: dict[str, Any], *, depuis: Any, jusqu_a: Any) -> dict[str, Any]:
    """Les sources de chaque profil de `pulse.profils`, lues par copie (V23-4). Un fichier
    absent ou une table manquante devient une ligne de `manques`, jamais une erreur qui tait
    les autres profils."""
    d, j = _fenetre(depuis, jusqu_a)
    if d is None or j is None:
        raise ValueError("collecter : depuis et jusqu_a sont requis")
    sources = set(reglage(reglages, "pulse.cout.sources"))
    profils = {
        nom: _collecter_profil(dossier, reglages, sources, d, j)
        for nom, dossier in rg.profils(reglages).items()
    }
    return {"profils": profils, "depuis": iso(d), "jusqu_a": iso(j)}


def lire_flux(
    reglages: dict[str, Any], *, depuis: Any, jusqu_a: Any
) -> list[dict[str, Any]]:
    """Les événements du flux dont `ts` tombe dans `[depuis, jusqu_a)`, dans l'ordre des
    heures. Une ligne illisible est écartée."""
    d, j = _fenetre(depuis, jusqu_a)
    dossier = flux_rg.dossier_flux(reglages)
    if not dossier.is_dir():
        return []
    gardes = []
    for chemin in sorted(dossier.iterdir()):
        m = _FICHIER_DU_JOUR.match(chemin.name)
        if not (m and chemin.is_file()):
            continue
        try:
            jour = datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            continue
        if (d is None or jour >= d.date() - JOUR) and (
            j is None or jour <= j.date() + JOUR
        ):
            gardes.append(chemin)
    lus: list[tuple[datetime, int, dict[str, Any]]] = []
    ordre = 0
    for chemin in gardes:
        for brut in chemin.read_text(encoding="utf-8", errors="replace").splitlines():
            if not brut.strip():
                continue
            try:
                ev = json.loads(brut)
            except ValueError:
                continue
            instant = _lire_iso(ev.get("ts")) if isinstance(ev, dict) else None
            if instant is not None and _dans(instant, d, j):
                ordre += 1
                lus.append((instant, ordre, ev))
    lus.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in lus]


# ---------------------------------------------------------------- l'agrégat par général


def _vide() -> dict[str, Any]:
    return {
        "cout_usd": 0.0,
        "sans_cout": 0,
        "appels": 0,
        "tokens_entree": 0,
        "tokens_sortie": 0,
        "modeles": set(),
        "principal_usd": 0.0,
        "auxiliaire_usd": 0.0,
        "hors_session_usd": 0.0,
        "par_tache": {},
        "routines": {},
        "admissions": 0,
    }


def _routine(p: dict[str, Any], nom: str) -> dict[str, Any]:
    return p["routines"].setdefault(
        nom, {"tirs": 0, "tokens_entree": 0, "tokens_sortie": 0, "statuts": {}}
    )


def _ajouter_usage(p: dict[str, Any], x: dict[str, Any]) -> None:
    p["appels"] += x["appels"]
    p["tokens_entree"] += x["tokens_entree"]
    p["tokens_sortie"] += x["tokens_sortie"]
    p["modeles"].add(x["modele"])
    if x["cout_usd"] is None:
        p["sans_cout"] += 1
        return
    p["cout_usd"] += x["cout_usd"]
    cle = "principal_usd" if x["tache"] == "principal" else "auxiliaire_usd"
    p[cle] += x["cout_usd"]
    p["par_tache"][x["tache"]] = p["par_tache"].get(x["tache"], 0.0) + x["cout_usd"]


def _ajouter_hors_session(p: dict[str, Any], ev: dict[str, Any]) -> None:
    p["appels"] += 1
    for cle, champ in (
        ("tokens_entree", "tokens_entree"),
        ("tokens_sortie", "tokens_sortie"),
    ):
        valeur = ev.get(champ)
        if isinstance(valeur, int) and not isinstance(valeur, bool):
            p[cle] += valeur
    if isinstance(ev.get("modele"), str):
        p["modeles"].add(ev["modele"])
    cout = ev.get("cout_usd")
    if isinstance(cout, (int, float)) and not isinstance(cout, bool):
        p["cout_usd"] += cout
        p["hors_session_usd"] += cout
    else:
        p["sans_cout"] += 1


def _lignes(collecte: dict[str, Any], profil: str, cle: str, champ: str, d, j) -> list:
    brut = collecte.get("profils", {}).get(profil, {}).get(cle, [])
    return [x for x in brut if _dans(_lire_iso(x.get(champ)), d, j)]


def agreger(
    collecte: dict[str, Any],
    evenements: list[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    depuis: Any,
    jusqu_a: Any,
) -> dict[str, Any]:
    """Le coût par général sur `[depuis, jusqu_a)`, sans double compte (V23-7). Chaque ligne
    est filtrée par sa propre date."""
    d, j = _fenetre(depuis, jusqu_a)
    controleur = config.valeur(reglages or {}, "profils.controleur", None)
    generaux: dict[str, dict[str, Any]] = {}
    for nom in collecte.get("profils", {}):
        p = generaux.setdefault(nom, _vide())
        for x in _lignes(collecte, nom, "usage", "dernier", d, j):
            _ajouter_usage(p, x)
        for x in _lignes(collecte, nom, "tirs", "ts", d, j):
            r = _routine(p, x["routine"])
            r["tirs"] += 1
            r["tokens_entree"] += x["tokens_entree"]
            r["tokens_sortie"] += x["tokens_sortie"]
        for x in _lignes(collecte, nom, "executions", "debut", d, j):
            statuts = _routine(p, x["routine"])["statuts"]
            statuts[x["statut"]] = statuts.get(x["statut"], 0) + 1
    for ev in evenements:
        if ev.get("type") not in ("appel_modele", "appel_auxiliaire", "admission"):
            continue
        if not _dans(_lire_iso(ev.get("ts")), d, j):
            continue
        p = generaux.setdefault(str(ev.get("profil") or "inconnu"), _vide())
        if ev["type"] == "admission":
            p["admissions"] += 1
        elif ev["type"] == "appel_auxiliaire" and ev.get("statut") == "hors_session":
            _ajouter_hors_session(p, ev)
    rendus = {}
    for nom in sorted(generaux):
        p = generaux[nom]
        rendus[nom] = {
            "cout_usd": _r(p["cout_usd"]),
            "sans_cout": p["sans_cout"],
            "appels": p["appels"],
            "tokens_entree": p["tokens_entree"],
            "tokens_sortie": p["tokens_sortie"],
            "modeles": sorted(p["modeles"]),
            "principal_usd": _r(p["principal_usd"]),
            "auxiliaire_usd": _r(p["auxiliaire_usd"]),
            "hors_session_usd": _r(p["hors_session_usd"]),
            "par_tache": {k: _r(v) for k, v in p["par_tache"].items()},
            "routines": p["routines"],
            "admissions": p["admissions"],
            "controleur": nom == controleur,
        }
    return {
        "depuis": _iso_ou_none(d),
        "jusqu_a": _iso_ou_none(j),
        "generaux": rendus,
        "total_usd": _r(sum(x["cout_usd"] for x in rendus.values())),
    }


def cout_par_carte(
    evenements: list[dict[str, Any]], reglages: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Par carte : la dépense d'exécution, celle du Contrôleur (son budget propre, jamais pris
    sur la carte contrôlée) et les appels sans coût (V23-8)."""
    controleur = config.valeur(reglages or {}, "profils.controleur", None)
    cartes: dict[str, dict[str, Any]] = {}
    for ev in evenements:
        if ev.get("type") not in ("appel_modele", "appel_auxiliaire") or not ev.get(
            "carte"
        ):
            continue
        c = cartes.setdefault(
            str(ev["carte"]),
            {"execution_usd": 0.0, "controle_usd": 0.0, "sans_cout": 0},
        )
        cout = ev.get("cout_usd")
        if not isinstance(cout, (int, float)) or isinstance(cout, bool):
            c["sans_cout"] += 1
            continue
        cle = "controle_usd" if ev.get("profil") == controleur else "execution_usd"
        c[cle] = _r(c[cle] + cout)
    return cartes


# ---------------------------------------------------------------- le dépassement et sa carte


def _plafonds(reglages: dict[str, Any]) -> dict[str, dict[str, float]]:
    brut = reglage(reglages, "pulse.cout.plafonds")
    if not isinstance(brut, dict):
        raise ValueError("pulse.cout.plafonds : une table par profil est attendue")
    sortie: dict[str, dict[str, float]] = {}
    for profil, bornes in brut.items():
        if not isinstance(bornes, dict):
            raise ValueError(f"pulse.cout.plafonds.{profil} : une table est attendue")
        sortie[str(profil)] = {}
        for cle in ("jour_usd", "semaine_usd"):
            valeur = bornes.get(cle)
            if valeur is None:
                continue
            if (
                isinstance(valeur, bool)
                or not isinstance(valeur, (int, float))
                or valeur < 0
            ):
                raise ValueError(
                    f"pulse.cout.plafonds.{profil}.{cle} : un montant est attendu"
                )
            sortie[str(profil)][cle] = valeur
    return sortie


def _preuve(
    collecte: dict[str, Any], profil: str, depense: dict[str, Any], d, j, maximum: int
) -> dict[str, Any]:
    par_session: dict[str, float] = {}
    for x in _lignes(collecte, profil, "usage", "dernier", d, j):
        if x["cout_usd"] is not None:
            par_session[x["session"]] = (
                par_session.get(x["session"], 0.0) + x["cout_usd"]
            )
    classees = sorted(par_session.items(), key=lambda kv: (-kv[1], kv[0]))
    return {
        "sources": dict(
            collecte.get("profils", {}).get(profil, {}).get("empreintes", {})
        ),
        "sessions": [
            {"session": s, "cout_usd": _r(c)}
            for s, c in classees[: max(int(maximum), 0)]
        ],
        "hors_session_usd": depense["hors_session_usd"],
        "sans_cout": depense["sans_cout"],
    }


def depassements(
    collecte: dict[str, Any],
    evenements: list[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    jusqu_a: Any,
) -> list[dict[str, Any]]:
    """Les profils dont la dépense du jour ou de la semaine glissants dépasse strictement leur
    plafond (V23-9). Sans plafond, aucun dépassement."""
    fin = moment(jusqu_a, "jusqu_a")
    plafonds = _plafonds(reglages)
    maximum = reglage(reglages, "pulse.cout.preuve_sessions_max")
    controleur = config.valeur(reglages or {}, "profils.controleur", None)
    rapports = {}
    trouves = []
    for periode, duree in (("jour", JOUR), ("semaine", SEMAINE)):
        debut = fin - duree
        rapports[periode] = (
            debut,
            agreger(collecte, evenements, reglages, depuis=debut, jusqu_a=fin),
        )
    for profil in sorted(plafonds):
        for periode in ("jour", "semaine"):
            plafond = plafonds[profil].get(f"{periode}_usd")
            if plafond is None:
                continue
            debut, rapport = rapports[periode]
            depense = rapport["generaux"].get(profil)
            if depense is None or not depense["cout_usd"] > plafond:
                continue
            trouves.append(
                {
                    "profil": profil,
                    "periode": periode,
                    "plafond_usd": plafond,
                    "depense_usd": depense["cout_usd"],
                    "depuis": iso(debut),
                    "jusqu_a": iso(fin),
                    "controleur": profil == controleur,
                    "preuve": _preuve(collecte, profil, depense, debut, fin, maximum),
                }
            )
    return trouves


def carte_depassement(
    depassement: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    """La carte ouverte à l'orchestrateur (V23-10). Pulse signale seulement."""
    orchestrateur = config.valeur(reglages or {}, "profils.orchestrateur", None)
    if not orchestrateur:
        raise ValueError("profils.orchestrateur : le profil de l'orchestrateur manque")
    profil, periode = depassement["profil"], depassement["periode"]
    preuve = depassement.get("preuve", {})
    corps = [
        f"Dépense : {depassement['depense_usd']:.4f} USD",
        f"Plafond : {depassement['plafond_usd']:.4f} USD",
        f"Fenêtre : {depassement['depuis']} à {depassement['jusqu_a']}",
    ]
    corps += [f"{c} sha256:{h}" for c, h in sorted(preuve.get("sources", {}).items())]
    corps += [
        f"{s['session']} : {s['cout_usd']:.4f} USD" for s in preuve.get("sessions", [])
    ]
    if depassement.get("controleur"):
        corps.append("Budget propre du Contrôleur, hors des cartes contrôlées.")
    corps.append("Pulse signale seulement : aucun réglage n'a changé.")
    jour = moment(depassement["jusqu_a"], "jusqu_a").strftime("%Y%m%d")
    return {
        "profil": orchestrateur,
        "titre": f"Pulse · dépassement · {profil} · {periode}",
        "corps": "\n".join(corps),
        "cle": f"pulse-cout-{profil}-{periode}-{jour}",
    }


def argv_carte(carte: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    """La commande exacte qui crée la carte (hermes_cli/kanban_parser.py:160-183, :470)."""
    profil = carte["profil"]
    argv = [*config.commande_hermes(reglages), "-p", profil, "kanban"]
    board = reglage(reglages, "pulse.cout.board")
    if board:
        argv += ["--board", str(board)]
    return [
        *argv,
        "create",
        carte["titre"],
        "--body",
        carte["corps"],
        "--assignee",
        profil,
        "--idempotency-key",
        carte["cle"],
        "--created-by",
        "pulse",
    ]


# ---------------------------------------------------------------- la main courante


def evenements_cout(
    rapport: dict[str, Any], depassements: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Un événement `cout` par profil du rapport, à écrire au flux (V23-11)."""
    en_depassement = {x["profil"] for x in depassements}
    return [
        {
            "ts": rapport["jusqu_a"],
            "type": "cout",
            "statut": "depassement" if profil in en_depassement else "releve",
            "profil": profil,
            "cout_usd": g["cout_usd"],
            "tokens_entree": g["tokens_entree"],
            "tokens_sortie": g["tokens_sortie"],
            "source": "pulse",
        }
        for profil, g in rapport["generaux"].items()
    ]


def main_courante(reglages: dict[str, Any], *, debut: Any, fin: Any) -> list[str]:
    """Les lignes `cout` du flux dans `[debut, fin)`, par heure puis par profil."""
    lignes = []
    for ev in lire_flux(reglages, depuis=debut, jusqu_a=fin):
        if ev.get("type") != "cout":
            continue
        cout = ev.get("cout_usd")
        montant = f"{cout:.4f} USD" if isinstance(cout, (int, float)) else "-"
        instant = iso(moment(ev["ts"]))
        profil = str(ev.get("profil") or "-")
        lignes.append(
            (
                instant,
                profil,
                f"{instant} | {profil} | cout | {ev.get('statut') or '-'} | {montant}",
            )
        )
    return [x[2] for x in sorted(lignes, key=lambda x: (x[0], x[1]))]
