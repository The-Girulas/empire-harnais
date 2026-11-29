"""La note du banc de l'orchestrateur, en k essais sur k, et la comparaison (V2-8, V28-4, V28-5, V28-8).

Les résultats : `<resultats>/<cas>/<k>/classement.md`, `k` un entier, la fiche de classement de
l'étape 1 (frontmatter YAML) ; un `usage.json` facultatif à côté, `{"jetons": <entier>}`. Un cas
n'est réussi que si chacun de ses essais lus l'est et s'il en a au moins `banc.orchestrateur.essais`
(la fiabilité se rapporte en k sur k, jamais en un sur k ; P14).

Les champs se comparent après normalisation : casse, accents et blancs des bouts ne comptent pas.
Une valeur nulle de l'attendu n'est pas jugée. Le rapport ne porte que des identifiants de cas,
des noms de champs et des comptes : aucune valeur d'attendu ni de fiche.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.patron.documents import ErreurDocument, lire_document

from . import orchestrateur_base as ob


def _norme(valeur: Any) -> str:
    texte = unicodedata.normalize("NFD", str(valeur).strip())
    return "".join(c for c in texte if unicodedata.category(c) != "Mn").casefold()


def nombre_d_essais(reglages: dict[str, Any], essais: Any = None) -> int:
    """L'argument, sinon `banc.orchestrateur.essais`, sinon 3 ; un entier au moins égal à 1."""
    if essais is None:
        essais = config.valeur(reglages, "banc.orchestrateur.essais", ob.ESSAIS_DEFAUT)
        return ob.entier_au_moins(essais, "banc.orchestrateur.essais", 1)
    return ob.entier_au_moins(essais, "essais", 1)


def champs_juges(reglages: dict[str, Any]) -> tuple[str, ...]:
    champs = config.valeur(reglages, "banc.orchestrateur.champs", None)
    if champs is None:
        return ob.CHAMPS_DEFAUT
    if not isinstance(champs, (list, tuple)) or not all(
        isinstance(c, str) for c in champs
    ):
        raise ValueError(
            "banc.orchestrateur.champs : une liste de noms de champs est attendue"
        )
    inconnus = [c for c in champs if c not in ob.ATTENDU]
    if inconnus:
        raise ValueError(
            f"banc.orchestrateur.champs : champ inconnu parmi {len(inconnus)} nom(s) "
            f"(permis : {', '.join(ob.ATTENDU)})"
        )
    return tuple(champs)


def _proprietaire(valeur: Any, role: str) -> str:
    nom = _norme(valeur) if valeur is not None else ""
    return _norme(role) if nom == ob.ROLE_ORCHESTRATEUR else nom


def _valeur_obtenue(champ: str, fiche: dict[str, Any], role: str) -> Any:
    if champ == "porte_monarque":
        return bool(fiche.get("irreversibles"))
    if champ == "playbook":
        brut = fiche.get("playbook")
        return (
            _norme(brut)
            if brut not in (None, "") and _norme(brut)
            else ob.SANS_PLAYBOOK
        )
    if champ == "proprietaire":
        return _proprietaire(fiche.get("proprietaire"), role)
    if champ == "contributeurs":
        liste = fiche.get("contributeurs")
        liste = liste if isinstance(liste, list) else []
        return sorted(_proprietaire(n, role) for n in liste)
    brut = fiche.get(champ)
    return brut if isinstance(brut, (bool, int)) or brut is None else _norme(brut)


def _valeur_attendue(champ: str, attendu: dict[str, Any], role: str) -> Any:
    valeur = attendu.get(champ)
    if champ == "proprietaire":
        return _proprietaire(valeur, role)
    if champ == "contributeurs":
        return sorted(_proprietaire(n, role) for n in valeur or [])
    if champ == "playbook":
        return _norme(valeur)
    return (
        valeur if isinstance(valeur, (bool, int)) or valeur is None else _norme(valeur)
    )


def ecarts_d_une_fiche(
    attendu: dict[str, Any], fiche: dict[str, Any], champs: Sequence[str], role: str
) -> list[str]:
    """Les champs jugés où la fiche s'écarte de l'attendu ; un attendu nul n'est pas jugé."""
    ecarts = []
    for champ in champs:
        if attendu.get(champ) is None:
            continue
        obtenu = _valeur_obtenue(champ, fiche, role)
        voulu = _valeur_attendue(champ, attendu, role)
        meme_type = isinstance(obtenu, bool) == isinstance(voulu, bool)
        if obtenu != voulu or not meme_type:
            ecarts.append(champ)
    return ecarts


def _essais_lus(dossier: Path) -> list[Path]:
    """Les dossiers d'essai (`<k>` entier) qui portent une fiche, dans l'ordre de k."""
    if not dossier.is_dir():
        return []
    essais = [d for d in dossier.iterdir() if d.is_dir() and d.name.isdigit()]
    essais = [d for d in essais if (d / "classement.md").is_file()]
    return sorted(essais, key=lambda d: int(d.name))


def _jetons_de(essai: Path) -> int | None:
    try:
        donnees = json.loads((essai / "usage.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    jetons = donnees.get("jetons") if isinstance(donnees, dict) else None
    ok = isinstance(jetons, int) and not isinstance(jetons, bool) and jetons >= 0
    return jetons if ok else None


def _noter_un_cas(
    un: ob.CasClassement, dossier: Path, k: int, champs: Sequence[str], role: str
) -> tuple[dict[str, Any], list[int | None]]:
    essais = _essais_lus(dossier)
    ecarts: set[str] = set()
    illisible = False
    reussis = 0
    for essai in essais:
        try:
            fiche = lire_document(essai / "classement.md")
        except (ErreurDocument, OSError, UnicodeDecodeError):
            illisible = True
            continue
        faux = ecarts_d_une_fiche(un.attendu, fiche, champs, role)
        ecarts.update(faux)
        reussis += not faux
    liste = [c for c in champs if c in ecarts]
    if illisible:
        liste.append("fiche illisible")
    if len(essais) < k:
        liste.append("essai manquant")
    reussi = len(essais) >= k and reussis == len(essais)
    entree = {
        "cas": un.ident,
        "reussi": reussi,
        "essais_lus": len(essais),
        "essais_reussis": reussis,
        "ecarts": liste,
    }
    return entree, [_jetons_de(e) for e in essais]


def noter(
    reglages: dict[str, Any],
    resultats: Path | str,
    *,
    cas: Sequence[ob.CasClassement] | None = None,
    essais: Any = None,
) -> dict[str, Any]:
    """Le rapport de note de fiches obtenues contre l'attendu des cas, en k essais sur k."""
    k = nombre_d_essais(reglages, essais)
    champs = champs_juges(reglages)
    cas = ob.charger_cas(reglages) if cas is None else tuple(cas)
    role = ob.role_orchestrateur(reglages)
    racine = Path(resultats).expanduser()
    par_cas, jetons = [], []
    for un in cas:
        entree, usages = _noter_un_cas(un, racine / un.ident, k, champs, role)
        par_cas.append(entree)
        jetons += usages
    reussis = sorted(e["cas"] for e in par_cas if e["reussi"])
    total = sum(jetons) if jetons and all(j is not None for j in jetons) else None
    return {
        "cas_reussis": len(reussis),
        "cas_echoues": len(par_cas) - len(reussis),
        "taux_reussite": len(reussis) / len(par_cas) if par_cas else 0.0,
        "essais": k,
        "jetons": total,
        "reussis": reussis,
        "par_cas": par_cas,
    }


def comparer(avant: dict[str, Any], apres: dict[str, Any]) -> dict[str, Any]:
    """Les régressions (réussis avant, plus après), les gains, les taux et les jetons."""
    a, b = set(avant.get("reussis") or ()), set(apres.get("reussis") or ())
    ja, jb = avant.get("jetons"), apres.get("jetons")
    return {
        "regressions": sorted(a - b),
        "gains": sorted(b - a),
        "taux_avant": avant.get("taux_reussite"),
        "taux_apres": apres.get("taux_reussite"),
        "jetons_avant": ja,
        "jetons_apres": jb,
        "delta_jetons": jb - ja if ja is not None and jb is not None else None,
    }
