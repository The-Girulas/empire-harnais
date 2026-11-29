"""Le chiffrage de Pulse : chaque déclenchement tracé et chiffré, le déclencheur muet ou en
double signalé (J3, R50, paquet C4).

`chiffrer(catalogue, bases, depuis=, jusqu_a=)` joint le catalogue de Pulse (`recenser`) aux
sessions de cron de chaque profil, lues dans sa state.db en lecture seule par
`evaluateur.sessions_cron` : dix colonnes de `sessions`, trois de `session_admissions`, jamais
le prompt, le titre, les messages ni la charge. Une session est un tir du déclencheur
`cron_hermes:<profil de la base>:<routine>` quand son `debut` tombe dans la fenêtre
`[depuis, jusqu_a)`.

Le rapport a une ligne par déclencheur du catalogue. Une routine de Hermes à agent est chiffrée :
ses tirs, leur durée, leurs jetons, leur coût par la table d'A4-8, et ses sessions. Les autres
catégories et les routines sans agent ne le sont pas : aucune trace d'exécution n'est lue pour
elles, et leur ligne le dit. Les signaux :

- muet, `sans_sortie` : un tir que Hermes a fini sans réponse finale de l'agent
  (`end_reason = cron_incomplete_no_output`, cron/scheduler.py:2182-2203) ;
- muet, `sans_tir` : une routine active, à agent sans garde, planifiée toutes les N minutes, dont
  la base est présente, sans aucun tir dans une fenêtre d'au moins 2 N minutes ;
- double, `ecart` : deux tirs consécutifs dont les débuts sont écartés de moins de
  `intervalle_ticker_s` secondes, au sens strict (le ticker de Hermes, cron/jobs.py:100) ;
- double, `chevauchement` : sinon, le second tir commence avant la fin du premier.

Les heures comparées sont celles que rend `sessions_cron`, à la seconde. Les limites : `sans_tir`
ne juge que les routines à intervalle ; une routine créée pendant la fenêtre peut sortir muette à
tort ; un tir gardé par un script (`wakeAgent: false`, cron/scheduler.py:2290-2309) n'ouvre pas
de session et n'est donc pas compté.
"""

from __future__ import annotations

import math
import os
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any

from empire_harnais.evaluateur.cout import Table, charger_table
from empire_harnais.evaluateur.cron import COMPTES, sessions_cron

CATEGORIE_ROUTINE = "cron_hermes"
SANS_SORTIE = "cron_incomplete_no_output"
MILLIEME = Decimal("0.001")
HUIT_DECIMALES = Decimal("0.00000001")


# ---------------------------------------------------------------- les entrées


def _utc(valeur: Any, nom: str) -> datetime:
    if not isinstance(valeur, datetime) or valeur.utcoffset() is None:
        raise ValueError(f"{nom} : une date avec fuseau est attendue")
    return valeur.astimezone(UTC)


def fenetre(depuis: Any, jusqu_a: Any) -> tuple[datetime, datetime]:
    """La fenêtre `[depuis, jusqu_a)`, ramenée en UTC (C4-10). Lève ValueError pour une date
    sans fuseau, ou si `depuis` n'est pas antérieure à `jusqu_a`."""
    debut, fin = _utc(depuis, "depuis"), _utc(jusqu_a, "jusqu_a")
    if debut >= fin:
        raise ValueError(
            f"fenêtre vide : depuis ({debut.isoformat()}) doit précéder "
            f"jusqu_a ({fin.isoformat()})"
        )
    return debut, fin


class CatalogueIllisible(ValueError):
    """Le catalogue de Pulse ne se lit pas : aucun chiffrage n'en sort."""


def _seuil(valeur: Any) -> float:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise TypeError("intervalle_ticker_s : un nombre est attendu")
    if not math.isfinite(valeur) or valeur < 0:
        raise ValueError("intervalle_ticker_s : un nombre positif ou nul est attendu")
    return float(valeur)


def _declencheurs(catalogue: Any) -> list[Mapping[str, Any]]:
    """Les déclencheurs du catalogue. Lève CatalogueIllisible si sa forme ne se lit pas, ou si
    un identifiant y figure deux fois (ses tirs seraient comptés deux fois)."""
    liste = catalogue.get("declencheurs") if isinstance(catalogue, Mapping) else None
    if not isinstance(liste, list):
        raise CatalogueIllisible("catalogue : la liste `declencheurs` manque")
    vus: set[str] = set()
    for entree in liste:
        if not isinstance(entree, Mapping) or not isinstance(entree.get("id"), str):
            raise CatalogueIllisible(
                "catalogue : chaque déclencheur porte un `id` texte"
            )
        if entree["id"] in vus:
            raise CatalogueIllisible(
                f"catalogue : l'identifiant {entree['id']} figure deux fois"
            )
        vus.add(entree["id"])
    return liste


def est_chiffre(entree: Mapping[str, Any]) -> bool:
    """Une routine de Hermes à agent : ses tirs ouvrent des sessions, lues dans la state.db."""
    return (
        entree.get("categorie") == CATEGORIE_ROUTINE
        and entree.get("appel_modele") != "non"
    )


def _raison(entree: Mapping[str, Any]) -> str:
    if entree.get("categorie") == CATEGORIE_ROUTINE:
        return "routine sans agent : elle n'ouvre aucune session de Hermes à lire"
    return f"aucune trace d'exécution n'est lue pour la catégorie {entree.get('categorie')}"


# ---------------------------------------------------------------- les sessions


def _heure(session: Mapping[str, Any], cle: str) -> datetime | None:
    texte = session.get(cle)
    if not isinstance(texte, str):
        return None
    try:
        return datetime.fromisoformat(texte)
    except ValueError:
        return None


def _lire_bases(
    bases: Mapping[str, str | os.PathLike],
    debut: datetime,
    fin: datetime,
    table: Table,
    attente_ms: int | None,
) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    """Les sessions de cron de la fenêtre, chacune avec son profil, et les profils dont la base
    manque. Une base absente n'est pas créée (`sessions_cron` lève avant d'ouvrir)."""
    lues: list[tuple[str, dict[str, Any]]] = []
    absentes: list[str] = []
    for profil in sorted(bases):
        try:
            sessions = sessions_cron(
                Path(bases[profil]).expanduser(), table, attente_ms=attente_ms
            )
        except FileNotFoundError:
            absentes.append(profil)
            continue
        for session in sessions:
            heure = _heure(session, "debut")
            if heure is not None and debut <= heure < fin:
                lues.append((profil, session))
    return lues, absentes


def _somme(valeurs: Iterable[Any], pas: Decimal) -> float:
    total = sum((Decimal(str(v)) for v in valeurs), Decimal(0))
    return float(total.quantize(pas, rounding=ROUND_HALF_EVEN))


def _total(valeurs: Iterable[Any]) -> int:
    """La somme des comptes entiers ; un compte nul ou illisible ne compte pas."""
    return sum(v for v in valeurs if isinstance(v, int) and not isinstance(v, bool))


def _ligne_chiffree(tete: dict[str, Any], tirs: list[dict[str, Any]]) -> dict[str, Any]:
    couts = [s["cout_usd"] for s in tirs if "cout_usd" in s]
    return {
        **tete,
        "tirs": len(tirs),
        "duree_s": _somme((s["duree_s"] for s in tirs if "duree_s" in s), MILLIEME),
        **{compte: _total(s.get(compte) for s in tirs) for compte in COMPTES},
        "cout_usd": _somme(couts, HUIT_DECIMALES),
        "sans_cout": len(tirs) - len(couts),
        "sessions": tirs,
    }


# ---------------------------------------------------------------- les signaux


def _signal(
    genre: str, raison: str, declencheur: str, sessions: list[str]
) -> dict[str, Any]:
    return {
        "type": genre,
        "raison": raison,
        "declencheur": declencheur,
        "sessions": sessions,
    }


def _juge_sans_tir(
    entree: Mapping[str, Any], presentes: set[str], duree_fenetre_s: float
) -> bool:
    """C4-7 : une routine active, à agent sans garde, à intervalle de N minutes, dont la base est
    présente, et une fenêtre d'au moins 2 N minutes."""
    if entree.get("etat") != "actif" or entree.get("appel_modele") != "oui":
        return False
    if entree.get("profil") not in presentes:
        return False
    plan = entree.get("planification")
    if not isinstance(plan, Mapping) or plan.get("genre") != "interval":
        return False
    minutes = plan.get("minutes")
    if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes <= 0:
        return False
    return duree_fenetre_s >= 2 * minutes * 60


def _doubles(
    ident: str, tirs: list[dict[str, Any]], seuil_s: float
) -> list[dict[str, Any]]:
    """C4-8 : deux tirs consécutifs, triés par `debut`, trop proches ou qui se chevauchent."""
    signaux = []
    for premier, second in pairwise(tirs):
        debut_1, debut_2 = _heure(premier, "debut"), _heure(second, "debut")
        fin_1 = _heure(premier, "fin")
        if (debut_2 - debut_1).total_seconds() < seuil_s:
            raison = "ecart"
        elif fin_1 is not None and debut_2 < fin_1:
            raison = "chevauchement"
        else:
            continue
        signaux.append(_signal("double", raison, ident, [premier["id"], second["id"]]))
    return signaux


def _signaux(
    entree: Mapping[str, Any],
    tirs: list[dict[str, Any]],
    presentes: set[str],
    duree_fenetre_s: float,
    seuil_s: float,
) -> list[dict[str, Any]]:
    ident = entree["id"]
    signaux = [
        _signal("muet", "sans_sortie", ident, [s["id"]])
        for s in tirs
        if s.get("raison_fin") == SANS_SORTIE
    ]
    if not tirs and _juge_sans_tir(entree, presentes, duree_fenetre_s):
        signaux.append(_signal("muet", "sans_tir", ident, []))
    return signaux + _doubles(ident, tirs, seuil_s)


# ---------------------------------------------------------------- le rapport


def chiffrer(
    catalogue: Mapping[str, Any],
    bases: Mapping[str, str | os.PathLike],
    *,
    depuis: datetime,
    jusqu_a: datetime,
    table: Table | None = None,
    intervalle_ticker_s: float = 60,
    attente_ms: int | None = None,
) -> dict[str, Any]:
    """Le rapport du chiffrage sur la fenêtre `[depuis, jusqu_a)`. `bases` : profil vers le
    chemin de sa state.db ; `table=None` : la table des prix du module ; `intervalle_ticker_s` :
    le seuil du double par écart ; `attente_ms=None` : le socle `bases.attente_verrou_ms`.
    Lève ValueError pour une fenêtre ou un seuil invalides, CatalogueIllisible (une
    ValueError) pour un catalogue qui ne se lit pas, TypeError pour un seuil qui n'est pas un
    nombre."""
    debut, fin = fenetre(depuis, jusqu_a)
    seuil_s = _seuil(intervalle_ticker_s)
    declencheurs = _declencheurs(catalogue)
    prix = table if table is not None else charger_table()
    lues, absentes = _lire_bases(bases, debut, fin, prix, attente_ms)
    presentes = set(bases) - set(absentes)
    chiffres = {d["id"] for d in declencheurs if est_chiffre(d)}

    # Une session dont la routine ne mène à aucune routine chiffrée du catalogue est gardée à
    # part, avec son profil : elle n'est jamais tue.
    par_declencheur: dict[str, list[dict[str, Any]]] = {}
    sans_declencheur: list[dict[str, Any]] = []
    for profil, session in lues:
        routine = session.get("routine")
        ident = f"{CATEGORIE_ROUTINE}:{profil}:{routine}" if routine else None
        if ident in chiffres:
            par_declencheur.setdefault(ident, []).append(session)
        else:
            sans_declencheur.append({"profil": profil, **session})

    duree_fenetre_s = (fin - debut).total_seconds()
    lignes: list[dict[str, Any]] = []
    signaux: list[dict[str, Any]] = []
    for entree in declencheurs:
        tete = {
            "id": entree["id"],
            "categorie": entree.get("categorie"),
            "profil": entree.get("profil"),
            "chiffre": est_chiffre(entree),
        }
        if not tete["chiffre"]:
            lignes.append({**tete, "raison": _raison(entree)})
            continue
        tirs = sorted(
            par_declencheur.get(entree["id"], []), key=lambda s: _heure(s, "debut")
        )
        lignes.append(_ligne_chiffree(tete, tirs))
        signaux += _signaux(entree, tirs, presentes, duree_fenetre_s, seuil_s)

    toutes = [session for _, session in lues]
    couts = [s["cout_usd"] for s in toutes if "cout_usd" in s]
    return {
        "depuis": debut.isoformat(timespec="seconds"),
        "jusqu_a": fin.isoformat(timespec="seconds"),
        "intervalle_ticker_s": intervalle_ticker_s,
        "declencheurs": lignes,
        "sessions_sans_declencheur": sorted(
            sans_declencheur,
            key=lambda s: (_heure(s, "debut"), s["profil"], str(s["id"])),
        ),
        "signaux": signaux,
        "bases_absentes": sorted(absentes),
        "resume": {
            "tirs": len(toutes),
            "cout_usd": _somme(couts, HUIT_DECIMALES),
            "sans_cout": len(toutes) - len(couts),
            "signaux": len(signaux),
            "non_chiffres": sum(1 for ligne in lignes if not ligne["chiffre"]),
        },
    }
