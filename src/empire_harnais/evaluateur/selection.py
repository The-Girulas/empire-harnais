"""L'évaluateur à une sortie de modèle, réelle ou simulée (paquet E, R46 ; EX-252, EX-347).

À partir d'un index (un fichier JSON posé par un humain, dérivé de l'outil d'Artificial
Analysis, hors de git) et du rapport d'usage réel, il note chaque modèle par type de tâche, pèse
les types par l'usage, trace la frontière note contre coût, recommande par type et planifie le
rejeu du banc. Il ne fait que recommander : aucune configuration ne change, et les empreintes
des `config.yaml` de Hermes, relevées avant et après, le montrent. Rien ne se lance ici : le
rejeu est planifié, jamais joué.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.evaluateur import usage as us
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import MODELE

CLE_CRITERE = "modeles.selection.critere"
CLE_ORIGINE = "modeles.selection.origine"
CLE_PONDERE = "modeles.selection.index.pondere_par_usage"
CLE_FICHIER = "modeles.selection.index.fichier"
CLE_POIDS_PAR = "evaluateur.index.poids_par"
CLE_SUFFIXE = "profils.suffixe_essai"
CLE_ARMES = "banc.armes"
SUFFIXE_ESSAI = "-essai"
CRITERES = ("qualite_prix", "qualite_d_abord", "prix_d_abord")
MESURES = ("appels", "jetons", "cout")
COUT_NUL = 1e-9
UN_MILLION = Decimal(1_000_000)
HUIT_DECIMALES = Decimal("0.00000001")


def _nombre_fini(valeur: Any) -> bool:
    return (
        isinstance(valeur, (int, float))
        and not isinstance(valeur, bool)
        and math.isfinite(valeur)
    )


# ------------------------------------------------------------------ E-9


def _modele_d_index(identifiant: Any, brut: Any, fichier: Any) -> dict[str, Any]:
    ou = f"{fichier} : modèle {identifiant!r}"
    if not isinstance(identifiant, str) or not MODELE.fullmatch(identifiant):
        raise ValueError(f"{ou} : identifiant hors de la forme du champ `modele`")
    if not isinstance(brut, dict):
        raise ValueError(f"{ou} : un objet est attendu")
    signaux = brut.get("signaux") or {}
    prix = brut.get("prix") or {}
    for nom, table, genre in (("signaux", signaux, "signal"), ("prix", prix, "prix")):
        if not isinstance(table, dict):
            raise ValueError(f"{ou} : `{nom}` doit être un objet")
        for cle, valeur in table.items():
            if not _nombre_fini(valeur):
                raise ValueError(f"{ou} : {genre} {cle!r} : un nombre fini est attendu")
            if genre == "prix" and valeur < 0:
                raise ValueError(f"{ou} : prix {cle!r} négatif")
    contexte = brut.get("contexte")
    if contexte is not None and (
        isinstance(contexte, bool) or not isinstance(contexte, int) or contexte <= 0
    ):
        raise ValueError(f"{ou} : `contexte` doit être un entier positif ou null")
    origine = brut.get("origine")
    if origine is not None and not isinstance(origine, str):
        raise ValueError(f"{ou} : `origine` doit être un texte ou null")
    return {
        "signaux": dict(signaux),
        "prix": dict(prix),
        "contexte": contexte,
        "origine": origine,
    }


def charger_index(
    reglages: dict[str, Any], chemin: str | Path | None = None
) -> dict[str, Any]:
    """Lit l'index des modèles ; sans `chemin`, le fichier de `modeles.selection.index.fichier`."""
    if chemin is None:
        chemin = config.valeur(reglages, CLE_FICHIER, None)
        if chemin is None:
            raise ValueError(f"{CLE_FICHIER} : aucun fichier d'index n'est nommé")
    fichier = Path(str(chemin)).expanduser()
    try:
        donnees = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{fichier} : index illisible ({exc})") from exc
    if not isinstance(donnees, dict):
        raise ValueError(f"{fichier} : un objet JSON est attendu")
    releve = donnees.get("releve")
    if not isinstance(releve, str):
        raise ValueError(f"{fichier} : `releve` doit être un texte")
    modeles = donnees.get("modeles")
    if not isinstance(modeles, dict) or not modeles:
        raise ValueError(f"{fichier} : `modeles` est absent ou vide")
    return {
        "releve": releve,
        "modeles": {
            identifiant: _modele_d_index(identifiant, brut, fichier)
            for identifiant, brut in modeles.items()
        },
    }


# ------------------------------------------------------------------ E-10


def sorties(avant: dict[str, Any], apres: dict[str, Any]) -> list[str]:
    """Les modèles de l'index `apres` absents de l'index `avant`, triés."""
    return sorted(set(apres["modeles"]) - set(avant["modeles"]))


# ------------------------------------------------------------------ E-11


def _candidats(index: dict[str, Any], reglages: dict[str, Any]) -> dict[str, Any]:
    origine = config.valeur(reglages, CLE_ORIGINE, "toute")
    return {
        nom: modele
        for nom, modele in index["modeles"].items()
        if origine == "toute" or modele.get("origine") == origine
    }


def _signaux_du_type(genre: str, reglages: dict[str, Any]) -> list[str]:
    par_type = us.reglage(reglages, "evaluateur.index.signaux") or {}
    if isinstance(par_type, dict) and par_type.get(genre):
        return list(par_type[genre])
    return list(us.reglage(reglages, "evaluateur.index.signaux_defaut"))


def _bornes(candidats: dict[str, Any], signal: str) -> tuple[float, float] | None:
    valeurs = [
        m["signaux"][signal]
        for m in candidats.values()
        if signal in m.get("signaux", {})
    ]
    return (min(valeurs), max(valeurs)) if valeurs else None


def _normalise(valeur: float, bornes: tuple[float, float]) -> float:
    bas, haut = bornes
    return 1.0 if haut == bas else (valeur - bas) / (haut - bas)


def _cout_du_type(modele: dict[str, Any], agregat: dict[str, Any]) -> float | None:
    prix = modele.get("prix") or {}
    if "entree" not in prix or "sortie" not in prix:
        return None
    cout = (
        Decimal(agregat.get("tokens_entree", 0)) * Decimal(str(prix["entree"]))
        + Decimal(agregat.get("tokens_sortie", 0)) * Decimal(str(prix["sortie"]))
    ) / UN_MILLION
    return float(cout.quantize(HUIT_DECIMALES, rounding=ROUND_HALF_EVEN))


def notes(
    index: dict[str, Any], rapport: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, dict[str, dict[str, Any]]]:
    """Par type de l'usage, par modèle candidat : note, coût du mois rejoué, éligibilité, raisons."""
    candidats = _candidats(index, reglages)
    rendu: dict[str, dict[str, dict[str, Any]]] = {}
    for genre, agregat in rapport["usage"]["par_type"].items():
        signaux = _signaux_du_type(genre, reglages)
        bornes = {s: _bornes(candidats, s) for s in signaux}
        entree_max = agregat.get("entree_max", 0)
        rendu[genre] = {
            nom: _note_du_modele(modele, signaux, bornes, agregat, entree_max)
            for nom, modele in candidats.items()
        }
    return rendu


def _note_du_modele(
    modele: dict[str, Any],
    signaux: list[str],
    bornes: dict[str, Any],
    agregat: dict[str, Any],
    entree_max: int,
) -> dict[str, Any]:
    raisons: list[str] = []
    parts: list[float] = []
    for signal in signaux:
        valeur = modele.get("signaux", {}).get(signal)
        if valeur is None:
            raisons.append(f"signal absent : {signal}")
        else:
            parts.append(_normalise(valeur, bornes[signal]))
    note = None
    if signaux and len(parts) == len(signaux):
        note = round(100 * sum(parts) / len(parts), 4)
    cout = _cout_du_type(modele, agregat)
    if cout is None:
        raisons.append("prix absent")
    contexte = modele.get("contexte")
    if contexte is None:
        raisons.append("contexte inconnu")
    elif contexte < entree_max:
        raisons.append(f"contexte insuffisant : {contexte} pour {entree_max}")
    return {
        "note": note,
        "cout_usd": cout,
        "eligible": not raisons,
        "raisons": raisons,
    }


# ------------------------------------------------------------------ E-12


def _mesure(agregat: dict[str, Any], par: str) -> float:
    if par == "appels":
        return float(agregat.get("appels", 0))
    if par == "jetons":
        return float(agregat.get("tokens_entree", 0) + agregat.get("tokens_sortie", 0))
    return float(agregat.get("cout_usd", 0))


def poids(rapport: dict[str, Any], reglages: dict[str, Any]) -> dict[str, float]:
    """Le poids de chaque type : sa part de l'usage réel, ou des poids égaux."""
    par = us.reglage(reglages, CLE_POIDS_PAR)
    if par not in MESURES:
        raise ValueError(
            f"{CLE_POIDS_PAR} : appels, jetons ou cout attendus, pas {par!r}"
        )
    par_type = rapport["usage"]["par_type"]
    if not par_type:
        return {}
    mesures = {t: _mesure(a, par) for t, a in par_type.items()}
    total = sum(mesures.values())
    if not config.valeur(reglages, CLE_PONDERE, True) or total <= 0:
        return {t: 1 / len(par_type) for t in par_type}
    return {t: m / total for t, m in mesures.items()}


# ------------------------------------------------------------------ E-13


def score_pondere(
    notes_par_type: dict[str, dict[str, dict[str, Any]]],
    poids_par_type: dict[str, float],
) -> dict[str, float | None]:
    """Par modèle, la somme des poids fois les notes ; None si un type pesant l'écarte."""
    modeles = sorted({m for par_modele in notes_par_type.values() for m in par_modele})
    scores: dict[str, float | None] = {}
    for modele in modeles:
        somme, ecarte = 0.0, False
        for genre, par_modele in notes_par_type.items():
            poids_du_type = poids_par_type.get(genre, 0)
            if not poids_du_type:
                continue
            fiche = par_modele.get(modele)
            if not fiche or not fiche["eligible"] or fiche["note"] is None:
                ecarte = True
                break
            somme += poids_du_type * fiche["note"]
        scores[modele] = None if ecarte else round(somme, 4)
    return scores


# ------------------------------------------------------------------ E-14


def _domine(autre: dict[str, Any], fiche: dict[str, Any]) -> bool:
    pas_pire = autre["cout_usd"] <= fiche["cout_usd"] and autre["note"] >= fiche["note"]
    mieux = autre["cout_usd"] < fiche["cout_usd"] or autre["note"] > fiche["note"]
    return pas_pire and mieux


def frontiere(notes_d_un_type: dict[str, dict[str, Any]]) -> list[str]:
    """Les modèles éligibles qu'aucun autre éligible ne domine, triés."""
    eligibles = {m: f for m, f in notes_d_un_type.items() if f["eligible"]}
    return sorted(
        m
        for m, fiche in eligibles.items()
        if not any(_domine(a, fiche) for n, a in eligibles.items() if n != m)
    )


# ------------------------------------------------------------------ E-15


def _en_place(agregat: dict[str, Any] | None) -> str | None:
    modeles = (agregat or {}).get("modeles") or {}
    if not modeles:
        return None
    return sorted(modeles, key=lambda m: (-modeles[m], m))[0]


def _ordre(fiches: dict[str, dict[str, Any]], nom: str) -> tuple[float, float, str]:
    """Les égalités : le coût le plus bas, puis la note la plus haute, puis l'ordre alphabétique."""
    return (fiches[nom]["cout_usd"], -fiches[nom]["note"], nom)


def _taux(banc: dict[str, Any] | None, modele: str | None) -> float | None:
    valeur = (banc or {}).get(modele) if modele else None
    return valeur if _nombre_fini(valeur) else None


def _choisir(
    critere: str,
    eligibles: dict[str, dict[str, Any]],
    limite: list[str],
    note_en_place: float | None,
    marge: float,
) -> str:
    if critere == "qualite_prix":
        return min(
            limite,
            key=lambda m: (
                -eligibles[m]["note"] / max(eligibles[m]["cout_usd"], COUT_NUL),
                *_ordre(eligibles, m),
            ),
        )
    if critere == "qualite_d_abord":
        return min(
            eligibles,
            key=lambda m: (-eligibles[m]["note"], eligibles[m]["cout_usd"], m),
        )
    seuil = None if note_en_place is None else note_en_place - marge
    admis = [m for m in eligibles if seuil is None or eligibles[m]["note"] >= seuil]
    return min(admis or list(eligibles), key=lambda m: _ordre(eligibles, m))


def recommander(
    notes_par_type: dict[str, dict[str, dict[str, Any]]],
    rapport: dict[str, Any],
    reglages: dict[str, Any],
    *,
    banc: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """Par type : le modèle en place, la frontière et le modèle recommandé selon le critère."""
    critere = config.valeur(reglages, CLE_CRITERE, "qualite_prix")
    if critere not in CRITERES:
        raise ValueError(
            f"{CLE_CRITERE} : {', '.join(CRITERES)} attendus, pas {critere!r}"
        )
    marge = us.reglage(reglages, "evaluateur.recommandation.marge_note")
    par_type = rapport["usage"]["par_type"]
    rendu: dict[str, dict[str, Any]] = {}
    for genre, fiches in notes_par_type.items():
        en_place = _en_place(par_type.get(genre))
        taux_en_place = _taux(banc, en_place)
        eligibles = {
            m: f
            for m, f in fiches.items()
            if f["eligible"] and not _regresse(banc, m, taux_en_place)
        }
        limite = frontiere(eligibles)
        recommande, raison = None, None
        if eligibles:
            pivot = fiches.get(en_place) if en_place else None
            recommande = _choisir(
                critere, eligibles, limite, pivot["note"] if pivot else None, marge
            )
        else:
            raison = "aucun modèle éligible pour ce type"
        rendu[genre] = {
            "en_place": en_place,
            "recommande": recommande,
            "frontiere": limite,
            "critere": critere,
            "raison": raison,
        }
    return rendu


def _regresse(
    banc: dict[str, Any] | None, modele: str, taux_en_place: float | None
) -> bool:
    """Vrai si le banc donne au candidat un taux inférieur à celui du modèle en place."""
    taux = _taux(banc, modele)
    return taux is not None and taux_en_place is not None and taux < taux_en_place


# ------------------------------------------------------------------ E-16


def _nom_de_fichier(modele: str) -> str:
    return modele.replace("/", "_").replace(":", "_")


def planifier_rejeu(
    modele: str, reglages: dict[str, Any], *, maintenant: datetime
) -> dict[str, Any]:
    """Le rejeu du banc, planifié et jamais lancé : une arme et son profil d'essai chacune."""
    if not isinstance(modele, str) or not MODELE.fullmatch(modele):
        raise ValueError(f"modèle hors de la forme du champ `modele` : {modele!r}")
    if not isinstance(maintenant, datetime) or maintenant.tzinfo is None:
        raise ValueError("maintenant : une date avec fuseau horaire est attendue")
    suffixe = config.valeur(reglages, CLE_SUFFIXE, config.du_socle(CLE_SUFFIXE))
    armes = config.valeur(reglages, CLE_ARMES, [])
    return {
        "modele": modele,
        "genere": maintenant.isoformat(),
        "statut": "planifie",
        "lance": False,
        "armes": [{"arme": str(a), "profil": f"{a}{suffixe}"} for a in armes],
    }


def ecrire_plan_rejeu(plan: dict[str, Any], reglages: dict[str, Any]) -> Path:
    """Écrit `rejeu-<modele>-<AAAAMMJJ>T<HHMMSS>Z.json` ; ne l'écrase jamais."""
    nom = (
        f"rejeu-{_nom_de_fichier(plan['modele'])}-{us.horodatage(plan['genere'])}.json"
    )
    return us.ecrire_sans_ecraser(us.dossier_rapports(reglages) / nom, plan)


# ------------------------------------------------------------------ E-17


def empreintes_config(reglages: dict[str, Any]) -> dict[str, str]:
    """SHA-256 de `config.yaml` et de chaque `profiles/<nom>/config.yaml` de Hermes, en lecture seule."""
    racine = rg.dossier_hermes(reglages)
    if not racine.is_dir():
        return {}
    cibles = [racine / "config.yaml"]
    profils = racine / "profiles"
    if profils.is_dir():
        cibles += [p / "config.yaml" for p in sorted(profils.iterdir()) if p.is_dir()]
    return {
        cible.relative_to(racine).as_posix(): hashlib.sha256(
            cible.read_bytes()
        ).hexdigest()
        for cible in cibles
        if cible.is_file()
    }


# ------------------------------------------------------------------ E-18


def evaluer(
    *,
    sortie: str,
    index: dict[str, Any],
    rapport: dict[str, Any],
    reglages: dict[str, Any],
    maintenant: datetime,
    banc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Le rapport d'évaluation d'une sortie de modèle. Il recommande seulement."""
    if sortie not in index["modeles"]:
        raise ValueError(f"sortie {sortie!r} : absente de l'index")
    avant = empreintes_config(reglages)
    par_type = notes(index, rapport, reglages)
    pesees = poids(rapport, reglages)
    rendu = {
        "sortie": sortie,
        "genere": maintenant.isoformat(),
        "releve_index": index["releve"],
        "semaine_complete": rapport["semaine_complete"],
        "poids": pesees,
        "notes": par_type,
        "scores": score_pondere(par_type, pesees),
        "recommandations": recommander(par_type, rapport, reglages, banc=banc),
        "rejeu": planifier_rejeu(sortie, reglages, maintenant=maintenant),
        "recommandation_seulement": True,
    }
    apres = empreintes_config(reglages)
    rendu["configs"] = {"avant": avant, "apres": apres, "inchangees": avant == apres}
    return rendu


def ecrire_rapport_evaluation(
    rapport: dict[str, Any], reglages: dict[str, Any]
) -> Path:
    """Écrit `evaluation-<sortie>-<AAAAMMJJ>T<HHMMSS>Z.json` ; ne l'écrase jamais."""
    nom = f"evaluation-{_nom_de_fichier(rapport['sortie'])}-{us.horodatage(rapport['genere'])}.json"
    return us.ecrire_sans_ecraser(us.dossier_rapports(reglages) / nom, rapport)


# ------------------------------------------------------------------ E-19


def evenement_evaluation(rapport: dict[str, Any]) -> dict[str, Any]:
    """L'événement du flux : la sortie et son statut, ni montant ni note."""
    retenu = any(
        r["recommande"] == rapport["sortie"]
        for r in rapport["recommandations"].values()
    )
    return {
        "type": "evaluation_modele",
        "statut": "retenu" if retenu else "ecarte",
        "modele": rapport["sortie"],
        "source": "evaluateur",
    }
