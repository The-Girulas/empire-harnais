"""L'usage réel de l'Empire, par type de tâche et par profil, recoupé avec costtrack (paquet E,
R45 ; EX-075, EX-252).

Ce module lit le flux (les lignes `appel_modele`) et, s'il est nommé, le journal de costtrack
(`ts` et `key_usage` seulement). Il rend un rapport : appels, jetons, coût et modèle, par type et
par profil. Rien ne se lance ici : ni Hermes, ni modèle, ni réseau.

Les réglages passent par un dictionnaire, lus par `config.valeur(reglages, cle, DEFAUTS[cle])`.
`DEFAUTS` recopie la table « Déclaré pour l'intégration » de la spécification ; l'intégration
pose le fichier `defauts.yaml` et le schéma.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

DEFAUTS: dict[str, Any] = {
    "evaluateur.usage.types": [{"type": "carte", "avec_carte": True}],
    "evaluateur.usage.type_defaut": "autres",
    "evaluateur.usage.jours_min": 7,
    "evaluateur.usage.costtrack": None,
    "evaluateur.usage.ecart_max": 0.1,
    "evaluateur.rapports": None,
    "evaluateur.index.poids_par": "jetons",
    "evaluateur.index.signaux": {},
    "evaluateur.index.signaux_defaut": ["artificial_analysis_intelligence_index"],
    "evaluateur.recommandation.marge_note": 5,
}

CLE_TYPES = "evaluateur.usage.types"
CLE_TYPE_DEFAUT = "evaluateur.usage.type_defaut"
FORME_TYPE = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
CLES_REGLE = {"type", "profils", "boards", "avec_carte"}
INCONNU = "inconnu"
HUIT_DECIMALES = Decimal("0.00000001")
SECONDES_PAR_JOUR = 86400


def reglage(reglages: dict[str, Any], cle: str) -> Any:
    """Une clé de réglage de l'évaluateur, sa valeur par défaut si elle manque."""
    return config.valeur(reglages, cle, DEFAUTS[cle])


# ------------------------------------------------------------------ dates


def _date_avec_fuseau(valeur: Any, nom: str) -> datetime:
    if not isinstance(valeur, datetime) or valeur.tzinfo is None:
        raise ValueError(f"{nom} : une date avec fuseau horaire est attendue")
    return valeur


def _fenetre(debut: Any, fin: Any) -> tuple[datetime, datetime]:
    debut = _date_avec_fuseau(debut, "debut")
    fin = _date_avec_fuseau(fin, "fin")
    if not debut < fin:
        raise ValueError("debut doit précéder fin")
    return debut, fin


def _est_nombre(valeur: Any) -> bool:
    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and math.isfinite(valeur)
    )


def _huit(valeur: Decimal) -> float:
    return float(valeur.quantize(HUIT_DECIMALES, rounding=ROUND_HALF_EVEN))


# ------------------------------------------------------------------ E-2


def _regles(reglages: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """Les règles de type et le type par défaut, contrôlés, ou ValueError qui nomme la clé."""
    regles = reglage(reglages, CLE_TYPES)
    defaut = reglage(reglages, CLE_TYPE_DEFAUT)
    if not isinstance(defaut, str) or not FORME_TYPE.fullmatch(defaut):
        raise ValueError(
            f"{CLE_TYPE_DEFAUT} : un nom de type [a-z0-9][a-z0-9_-]{{0,39}} est attendu"
        )
    if not isinstance(regles, list):
        raise ValueError(f"{CLE_TYPES} : une liste de règles est attendue")
    for rang, regle in enumerate(regles):
        _controler_regle(regle, rang)
    return regles, defaut


def _controler_regle(regle: Any, rang: int) -> None:
    ou = f"{CLE_TYPES}[{rang}]"
    if not isinstance(regle, dict):
        raise ValueError(f"{CLE_TYPES} : {ou} doit être un dictionnaire")
    inconnues = sorted(str(c) for c in regle if c not in CLES_REGLE)
    if inconnues:
        raise ValueError(f"{CLE_TYPES} : {ou} clé inconnue : {', '.join(inconnues)}")
    nom = regle.get("type")
    if not isinstance(nom, str) or not FORME_TYPE.fullmatch(nom):
        raise ValueError(f"{CLE_TYPES} : {ou} : `type` absent ou hors forme")
    for liste in ("profils", "boards"):
        if liste in regle:
            valeurs = regle[liste]
            if not isinstance(valeurs, list) or not all(
                isinstance(v, str) and v for v in valeurs
            ):
                raise ValueError(
                    f"{CLE_TYPES} : {ou} : `{liste}` doit être une liste de textes non vides"
                )
    if "avec_carte" in regle and not isinstance(regle["avec_carte"], bool):
        raise ValueError(f"{CLE_TYPES} : {ou} : `avec_carte` doit être un booléen")


def _satisfait(ligne: dict[str, Any], regle: dict[str, Any]) -> bool:
    if "profils" in regle and ligne.get("profil") not in regle["profils"]:
        return False
    if "boards" in regle and ligne.get("board") not in regle["boards"]:
        return False
    if "avec_carte" in regle and bool(ligne.get("carte")) is not regle["avec_carte"]:
        return False
    return True


def _type_par(ligne: dict[str, Any], regles: list[dict[str, Any]], defaut: str) -> str:
    for regle in regles:
        if _satisfait(ligne, regle):
            return regle["type"]
    return defaut


def type_de_tache(ligne: dict[str, Any], reglages: dict[str, Any]) -> str:
    """Le type de la première règle que la ligne satisfait, sinon le type par défaut."""
    regles, defaut = _regles(reglages)
    return _type_par(ligne, regles, defaut)


# ------------------------------------------------------------------ E-3


def _dossier_flux(reglages: dict[str, Any]) -> Path:
    return rg.dossier_flux(reglages)


def _ts_ligne(ligne: dict[str, Any]) -> datetime | None:
    brut = ligne.get("ts")
    if not isinstance(brut, str):
        return None
    try:
        moment = datetime.fromisoformat(brut)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def _lignes_json(fichier: Path) -> Iterable[tuple[int, dict[str, Any]]]:
    """Les lignes JSON d'un fichier, numérotées ; une ligne vide est sautée."""
    with open(fichier, encoding="utf-8") as f:
        for numero, brute in enumerate(f, start=1):
            if not brute.strip():
                continue
            try:
                ligne = json.loads(brute)
            except ValueError as exc:
                raise ValueError(
                    f"{fichier}:{numero} : ligne illisible ({exc})"
                ) from exc
            if not isinstance(ligne, dict):
                raise ValueError(f"{fichier}:{numero} : un objet JSON est attendu")
            yield numero, ligne


def lire_appels(
    reglages: dict[str, Any], *, debut: datetime, fin: datetime
) -> list[dict[str, Any]]:
    """Les lignes `appel_modele` du flux dont `debut <= ts < fin`, triées par `ts`."""
    debut, fin = _fenetre(debut, fin)
    dossier = _dossier_flux(reglages)
    if not dossier.is_dir():
        return []
    gardes: list[tuple[datetime, dict[str, Any]]] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        for numero, ligne in _lignes_json(fichier):
            if ligne.get("type") != "appel_modele":
                continue
            moment = _ts_ligne(ligne)
            if moment is None:
                raise ValueError(
                    f"{fichier}:{numero} : un appel_modele sans `ts` lisible avec fuseau"
                )
            if debut <= moment < fin:
                gardes.append((moment, ligne))
    gardes.sort(key=lambda paire: paire[0])
    return [ligne for _, ligne in gardes]


# ------------------------------------------------------------------ E-4


class _Agregat:
    """Un agrégat en cours : les sommes se font en décimal, le rendu en nombres à 8 décimales."""

    def __init__(self) -> None:
        self.appels = 0
        self.entree = 0
        self.sortie = 0
        self.sans_tokens = 0
        self.cout = Decimal(0)
        self.sans_cout = 0
        self.entree_max = 0
        self.modeles: dict[str, int] = {}

    def ajouter(self, ligne: dict[str, Any]) -> None:
        self.appels += 1
        entree = _compte(ligne.get("tokens_entree"))
        sortie = _compte(ligne.get("tokens_sortie"))
        if entree is None or sortie is None:
            self.sans_tokens += 1
        if entree is not None:
            self.entree += entree
            self.entree_max = max(self.entree_max, entree)
        if sortie is not None:
            self.sortie += sortie
        cout = ligne.get("cout_usd")
        if _est_nombre(cout) and cout >= 0:
            self.cout += Decimal(str(cout))
        else:
            self.sans_cout += 1
        modele = ligne.get("modele")
        nom = modele if isinstance(modele, str) and modele else INCONNU
        self.modeles[nom] = self.modeles.get(nom, 0) + 1

    def rendre(self) -> dict[str, Any]:
        return {
            "appels": self.appels,
            "tokens_entree": self.entree,
            "tokens_sortie": self.sortie,
            "appels_sans_tokens": self.sans_tokens,
            "cout_usd": _huit(self.cout),
            "appels_sans_cout": self.sans_cout,
            "entree_max": self.entree_max,
            "modeles": dict(self.modeles),
        }


def _compte(valeur: Any) -> int | None:
    if isinstance(valeur, int) and not isinstance(valeur, bool) and valeur >= 0:
        return valeur
    return None


def _profil(ligne: dict[str, Any]) -> str:
    profil = ligne.get("profil")
    return profil if isinstance(profil, str) and profil else INCONNU


def usage_reel(
    appels: Iterable[dict[str, Any]], reglages: dict[str, Any]
) -> dict[str, Any]:
    """L'agrégat du total, par type, par profil et par type puis profil. Les entrées ne changent pas."""
    regles, defaut = _regles(reglages)
    total = _Agregat()
    par_type: dict[str, _Agregat] = {}
    par_profil: dict[str, _Agregat] = {}
    par_type_profil: dict[str, dict[str, _Agregat]] = {}
    for ligne in appels:
        genre = _type_par(ligne, regles, defaut)
        profil = _profil(ligne)
        total.ajouter(ligne)
        par_type.setdefault(genre, _Agregat()).ajouter(ligne)
        par_profil.setdefault(profil, _Agregat()).ajouter(ligne)
        par_type_profil.setdefault(genre, {}).setdefault(profil, _Agregat()).ajouter(
            ligne
        )
    return {
        "total": total.rendre(),
        "par_type": {k: v.rendre() for k, v in par_type.items()},
        "par_profil": {k: v.rendre() for k, v in par_profil.items()},
        "par_type_profil": {
            t: {p: a.rendre() for p, a in profils.items()}
            for t, profils in par_type_profil.items()
        },
    }


# ------------------------------------------------------------------ E-5


def lire_costtrack(
    reglages: dict[str, Any], *, debut: datetime, fin: datetime
) -> dict[str, Any] | None:
    """La dépense de la clé sur la fenêtre, d'après le journal de costtrack ; None si non nommé.

    Seuls `ts` (secondes depuis l'époque) et `key_usage` sont lus.
    """
    debut, fin = _fenetre(debut, fin)
    nomme = reglage(reglages, "evaluateur.usage.costtrack")
    if nomme is None:
        return None
    fichier = Path(str(nomme)).expanduser()
    if not fichier.is_file():
        raise FileNotFoundError(f"journal de costtrack absent : {fichier}")
    releves: list[tuple[float, Decimal]] = []
    for _numero, ligne in _lignes_json(fichier):
        ts, cle = ligne.get("ts"), ligne.get("key_usage")
        if not (_est_nombre(ts) and _est_nombre(cle)):
            continue
        if debut.timestamp() <= ts < fin.timestamp():
            releves.append((float(ts), Decimal(str(cle))))
    releves.sort(key=lambda r: r[0])
    depense: float | None = None
    if len(releves) >= 2 and releves[-1][1] >= releves[0][1]:
        depense = _huit(releves[-1][1] - releves[0][1])
    return {
        "source": str(fichier),
        "releves": len(releves),
        "premier": _iso_utc(releves[0][0]) if releves else None,
        "dernier": _iso_utc(releves[-1][0]) if releves else None,
        "depense_usd": depense,
    }


def _iso_utc(secondes: float) -> str:
    return datetime.fromtimestamp(secondes, UTC).isoformat()


# ------------------------------------------------------------------ E-6


def recouper(
    usage: dict[str, Any], costtrack: dict[str, Any] | None, reglages: dict[str, Any]
) -> dict[str, Any]:
    """Le coût du flux contre la dépense de costtrack ; `concorde` est None sans les deux."""
    flux = usage["total"]["cout_usd"]
    seuil = reglage(reglages, "evaluateur.usage.ecart_max")
    rendu: dict[str, Any] = {
        "flux_usd": flux,
        "costtrack_usd": None,
        "ecart_usd": None,
        "ecart_relatif": None,
        "seuil": seuil,
        "concorde": None,
        "raison": None,
    }
    if costtrack is None:
        rendu["raison"] = (
            "costtrack non nommé : la clé evaluateur.usage.costtrack est null"
        )
        return rendu
    depense = costtrack.get("depense_usd")
    if depense is None:
        rendu["raison"] = "dépense inconnue : moins de deux relevés dans la fenêtre"
        return rendu
    flux_d, ct_d = Decimal(str(flux)), Decimal(str(depense))
    ecart = abs(flux_d - ct_d)
    rendu["costtrack_usd"] = depense
    rendu["ecart_usd"] = float(ecart)
    if ct_d == 0:
        if flux_d == 0:
            rendu["ecart_relatif"], rendu["concorde"] = 0, True
        else:
            rendu["concorde"] = False
            rendu["raison"] = "dépense de costtrack nulle : écart relatif indéfini"
        return rendu
    relatif = ecart / ct_d
    rendu["ecart_relatif"] = float(relatif)
    rendu["concorde"] = relatif <= Decimal(str(seuil))
    return rendu


# ------------------------------------------------------------------ E-7


def dossier_rapports(reglages: dict[str, Any]) -> Path:
    """`evaluateur.rapports`, sinon `<chemins.empire>/Evaluateur`."""
    nomme = reglage(reglages, "evaluateur.rapports")
    if nomme:
        return Path(str(nomme)).expanduser()
    return rg.dossier_empire(reglages) / "Evaluateur"


def horodatage(genere: str) -> str:
    """AAAAMMJJTHHMMSSZ, en temps universel, d'une date ISO avec fuseau."""
    moment = _date_avec_fuseau(datetime.fromisoformat(genere), "genere")
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def ecrire_sans_ecraser(chemin: Path, document: dict[str, Any]) -> Path:
    """Écrit un document JSON ; un fichier déjà là lève FileExistsError."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "x", encoding="utf-8") as f:
        json.dump(document, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return chemin


def rapport_usage(
    reglages: dict[str, Any], *, debut: datetime, fin: datetime, maintenant: datetime
) -> dict[str, Any]:
    """Le rapport d'usage de la fenêtre : l'agrégat du flux et son recoupement avec costtrack."""
    debut, fin = _fenetre(debut, fin)
    maintenant = _date_avec_fuseau(maintenant, "maintenant")
    jours = (fin - debut).total_seconds() / SECONDES_PAR_JOUR
    usage = usage_reel(lire_appels(reglages, debut=debut, fin=fin), reglages)
    costtrack = lire_costtrack(reglages, debut=debut, fin=fin)
    return {
        "debut": debut.isoformat(),
        "fin": fin.isoformat(),
        "genere": maintenant.isoformat(),
        "jours": jours,
        "semaine_complete": jours >= reglage(reglages, "evaluateur.usage.jours_min"),
        "usage": usage,
        "recoupement": recouper(usage, costtrack, reglages),
    }


def ecrire_rapport_usage(rapport: dict[str, Any], reglages: dict[str, Any]) -> Path:
    """Écrit `usage-<AAAAMMJJ>T<HHMMSS>Z.json` ; ne l'écrase jamais."""
    nom = f"usage-{horodatage(rapport['genere'])}.json"
    return ecrire_sans_ecraser(dossier_rapports(reglages) / nom, rapport)


# ------------------------------------------------------------------ E-8


def evenement_usage(rapport: dict[str, Any]) -> dict[str, Any]:
    """L'événement du flux : le statut seul, ni montant ni nom de profil."""
    concorde = rapport["recoupement"]["concorde"]
    statut = (
        "non_recoupe" if concorde is None else ("concorde" if concorde else "ecart")
    )
    return {"type": "usage_rapport", "statut": statut, "source": "evaluateur"}
