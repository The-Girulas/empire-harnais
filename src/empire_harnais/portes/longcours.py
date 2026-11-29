"""Les portes de clôture du long cours (paquet L2, R79 et R81).

Le socle vert a son cliquet : une clôture au rouge est refusée, et les acquis hors code sont
revérifiés à chaque jalon (EX-237). Une carte qui atteint son budget avertit à 90 % et rend un
rapport partiel, lacunes marquées, jamais une clôture « finie » (EX-241). Le module ne lance
rien : ni Hermes, ni processus, ni réseau. Les réglages passent par un dictionnaire, lu par
`config.valeur`. La dépense et l'état du budget viennent de `evaluateur.budget`, tel quel.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.evaluateur import budget as ev_budget
from empire_harnais.flux import reglages as rg
from empire_harnais.patron.documents import ErreurDocument, extraire_frontmatter
from empire_harnais.patron.passation import BLANCS_DE_TETE
from empire_harnais.patron.seuils import NIVEAUX
from empire_harnais.portes.refus import Refus

MARQUE_AVERTISSEMENT = "Avertissement de budget"
MARQUE_PARTIEL = "Rapport partiel"

STATUTS = ("vert", "rouge", "instable")
CLOTURES = ("kanban_complete", "kanban_request_review")
_JALON = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_CLE_NIVEAU = "long_cours.socle_niveau_min"
_CLE_INSTABILITE = "long_cours.socle_instabilite_max"


# --- Le socle vert -------------------------------------------------------------------------


def _noms(liste: list[dict[str, Any]], quoi: str) -> list[str]:
    """Les noms d'une liste, refusés vides ou en double."""
    vus: list[str] = []
    for element in liste:
        nom = element.get("nom") if isinstance(element, dict) else None
        if not isinstance(nom, str) or not nom.strip():
            raise ValueError(f"{quoi} : un nom vide est refusé")
        if nom in vus:
            raise ValueError(f"{quoi} : nom en double, {nom}")
        vus.append(nom)
    return vus


def _calculer(
    controles: list[dict[str, Any]],
    acquis: list[dict[str, Any]],
    precedent: dict[str, Any] | None,
    reglages: dict[str, Any],
) -> dict[str, Any]:
    """Tout ce que le rapport affirme, recalculé depuis les listes."""
    noms_controles = _noms(controles, "contrôle")
    noms_acquis = _noms(acquis, "acquis")
    for controle in controles:
        if controle.get("statut") not in STATUTS:
            raise ValueError(f"statut inconnu : {controle.get('statut')!r}")
    for element in acquis:
        if not isinstance(element.get("reverifie"), bool):
            raise ValueError(
                f"acquis {element['nom']} : reverifie doit être un booléen"
            )
    rouges = [c["nom"] for c in controles if c["statut"] == "rouge"]
    instables = [c["nom"] for c in controles if c["statut"] == "instable"]
    non_reverifies = [a["nom"] for a in acquis if not a["reverifie"]]
    retires: list[str] = []
    if precedent:
        presents = set(noms_controles) | set(noms_acquis)
        avant = [c["nom"] for c in precedent.get("controles", [])] + [
            a["nom"] for a in precedent.get("acquis", [])
        ]
        retires = [nom for nom in avant if nom not in presents]
    part = len(instables) / len(controles) if controles else 0
    seuil = config.valeur(reglages, _CLE_INSTABILITE, 0.01)
    vert = (
        bool(controles)
        and not rouges
        and not retires
        and not non_reverifies
        and part <= seuil
    )
    return {
        "vert": vert,
        "vide": not controles,
        "rouges": rouges,
        "instables": instables,
        "retires": retires,
        "acquis_non_reverifies": non_reverifies,
        "instabilite": part,
        "seuil": seuil,
    }


def rapport_socle(
    *,
    jalon: str,
    controles: list[dict[str, Any]],
    acquis: list[dict[str, Any]],
    maintenant: datetime,
    reglages: dict[str, Any],
    precedent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Le rapport du socle d'un jalon : un dictionnaire neuf, les entrées intactes."""
    if not isinstance(jalon, str) or not _JALON.fullmatch(jalon):
        raise ValueError(f"jalon refusé : {jalon!r}")
    if not isinstance(maintenant, datetime) or maintenant.tzinfo is None:
        raise ValueError("maintenant : un moment avec fuseau est attendu")
    copie_controles = json.loads(json.dumps(list(controles)))
    copie_acquis = json.loads(json.dumps(list(acquis)))
    calcul = _calculer(copie_controles, copie_acquis, precedent, reglages)
    return {
        "jalon": jalon,
        "date": maintenant.isoformat(),
        "vert": calcul["vert"],
        "controles": copie_controles,
        "acquis": copie_acquis,
        "rouges": calcul["rouges"],
        "instables": calcul["instables"],
        "retires": calcul["retires"],
        "acquis_non_reverifies": calcul["acquis_non_reverifies"],
        "instabilite": calcul["instabilite"],
    }


def _dossier_socle(reglages: dict[str, Any]) -> Path:
    nomme = config.valeur(reglages, "long_cours.socle_rapports", None)
    if nomme:
        return Path(os.path.expanduser(str(nomme)))
    return rg.dossier_empire(reglages) / "Socle"


def ecrire_rapport_socle(rapport: dict[str, Any], reglages: dict[str, Any]) -> Path:
    """Écrit le rapport daté ; un rapport déjà écrit n'est jamais écrasé."""
    dossier = _dossier_socle(reglages)
    dossier.mkdir(parents=True, exist_ok=True)
    moment = datetime.fromisoformat(rapport["date"]).astimezone(timezone.utc)
    nom = f"socle-{rapport['jalon']}-{moment.strftime('%Y%m%dT%H%M%SZ')}.json"
    chemin = dossier / nom
    with open(chemin, "x", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False)
    return chemin


def rapports_socle(
    reglages: dict[str, Any], jalon: str | None = None
) -> list[dict[str, Any]]:
    """Les rapports du dossier, triés par leur date, jamais par celle du fichier."""
    dossier = _dossier_socle(reglages)
    if not dossier.is_dir():
        return []
    lus: list[tuple[datetime, dict[str, Any]]] = []
    for fichier in sorted(dossier.glob("socle-*.json")):
        try:
            rapport = json.loads(fichier.read_text(encoding="utf-8"))
            if (
                not isinstance(rapport, dict)
                or "date" not in rapport
                or "controles" not in rapport
            ):
                raise ValueError("date ou contrôles absents")
            moment = datetime.fromisoformat(rapport["date"])
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError(f"rapport du socle illisible : {fichier}") from exc
        if jalon is None or rapport.get("jalon") == jalon:
            lus.append((moment, rapport))
    lus.sort(key=lambda paire: paire[0])
    return [rapport for _, rapport in lus]


def dernier_rapport(
    reglages: dict[str, Any], jalon: str | None = None
) -> dict[str, Any] | None:
    """Le rapport le plus récent, ou None."""
    rapports = rapports_socle(reglages, jalon)
    return rapports[-1] if rapports else None


def _niveau_juge(niveau: str | None, reglages: dict[str, Any]) -> bool:
    """Vrai si la carte est de niveau assez haut pour que le socle la juge."""
    minimum = config.valeur(reglages, _CLE_NIVEAU, "operation")
    if minimum not in NIVEAUX:
        raise ValueError(f"{_CLE_NIVEAU} : {minimum!r} hors des niveaux {NIVEAUX}")
    return niveau in NIVEAUX and NIVEAUX.index(niveau) >= NIVEAUX.index(minimum)


def juger_socle(
    rapport: dict[str, Any] | None,
    *,
    niveau: str | None,
    reglages: dict[str, Any],
    precedent: dict[str, Any] | None = None,
) -> list[str]:
    """Ce qui manque au socle pour clore une carte ; vide si la clôture passe."""
    if not _niveau_juge(niveau, reglages):
        return []
    if rapport is None:
        return ["socle vert absent : aucun rapport ; lancer empire socle rapport"]
    calcul = _calculer(
        rapport.get("controles", []),
        rapport.get("acquis", []),
        precedent,
        reglages,
    )
    retires = list(
        dict.fromkeys(calcul["retires"] + list(rapport.get("retires") or []))
    )
    manques: list[str] = []
    if calcul["vide"]:
        manques.append("socle vert : aucun contrôle")
    if calcul["rouges"]:
        manques.append("socle rouge, contrôles rouges : " + ", ".join(calcul["rouges"]))
    if retires:
        manques.append("socle rouge, cliquet, retirés : " + ", ".join(retires))
    if calcul["acquis_non_reverifies"]:
        manques.append(
            "socle rouge, acquis non revérifiés : "
            + ", ".join(calcul["acquis_non_reverifies"])
        )
    if calcul["instabilite"] > calcul["seuil"]:
        manques.append(
            f"socle rouge, instabilité {calcul['instabilite']} au-delà de {_CLE_INSTABILITE}"
        )
    return manques


# --- Le budget de carte --------------------------------------------------------------------


def _montant(valeur: Any, cle: str) -> float | None:
    if valeur is None:
        return None
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or valeur < 0:
        raise ValueError(f"budget.{cle} : un nombre positif ou nul est attendu")
    return float(valeur)


def budget_de_carte(corps: str | None) -> dict[str, float | None]:
    """Le plafond et l'estimation de la clé `budget` du frontmatter d'une carte."""
    vide: dict[str, float | None] = {"plafond_usd": None, "estimation_usd": None}
    texte = BLANCS_DE_TETE.sub("", corps or "")
    try:
        tete = extraire_frontmatter(texte)
    except ErreurDocument as exc:
        raise ValueError(f"budget de la carte : {exc}") from exc
    budget = tete.get("budget") if tete else None
    if budget is None:
        return vide
    if not isinstance(budget, dict):
        raise ValueError("budget de la carte : un dictionnaire est attendu")
    return {cle: _montant(budget.get(cle), cle) for cle in vide}


def depense_de_carte(carte: str, reglages: dict[str, Any]) -> Any:
    """La dépense en dollars des lignes `appel_modele` de cette carte, au flux."""
    dossier = rg.dossier_flux(reglages)
    if not dossier.is_dir():
        return 0
    fichiers = sorted(dossier.glob("*.jsonl"))
    return ev_budget.depense(fichiers=fichiers, carte=carte)["depense_usd"]


def _pourcent(reglages: dict[str, Any]) -> str:
    ratio = Decimal(str(config.valeur(reglages, "budget.avertissement")))
    return f"{int((ratio * 100).to_integral_value())} %"


def _plafond_effectif(plafond: float | None, reglages: dict[str, Any]) -> Any:
    return (
        plafond if plafond is not None else config.valeur(reglages, "budget.campagne")
    )


def avertissement_budget(
    *,
    depense: Any,
    plafond: float | None,
    reglages: dict[str, Any],
    commentaires: Any = (),
) -> str | None:
    """Le commentaire d'avertissement à poser sur la carte, ou None ; un seul par carte."""
    etat = ev_budget.etat_budget(depense=depense, plafond=plafond, reglages=reglages)
    if not etat["avertissement"]:
        return None
    for commentaire in commentaires:
        if isinstance(commentaire, str) and commentaire.lstrip().startswith(
            MARQUE_AVERTISSEMENT
        ):
            return None
    effectif = _plafond_effectif(plafond, reglages)
    return (
        f"{MARQUE_AVERTISSEMENT} : {_pourcent(reglages)} du plafond atteint, "
        f"{float(depense):.2f} USD sur {float(effectif):.2f} USD. Au plafond, rendre un "
        "rapport partiel, lacunes marquées ; jamais une clôture « finie »."
    )


def _texte_juge(outil: str, arguments: dict[str, Any]) -> str:
    """Le texte que lit le juge du goal mode (kanban_tools.py, lignes 748 et 900)."""
    if outil == "kanban_complete":
        return (arguments.get("summary") or arguments.get("result") or "").strip()
    return (arguments.get("summary") or "").strip()


def juger_budget(
    *,
    outil: str,
    arguments: dict[str, Any],
    depense: Any,
    plafond: float | None,
    reglages: dict[str, Any],
    estimation: float | None = None,
) -> list[str]:
    """Au plafond, seule une clôture en rapport partiel, lacunes marquées, passe."""
    if outil not in CLOTURES:
        return []
    etat = ev_budget.etat_budget(
        depense=depense, plafond=plafond, estimation=estimation, reglages=reglages
    )
    if etat["issue"] is None:
        return []
    effectif = _plafond_effectif(plafond, reglages)
    fenetre = int(
        config.valeur(reglages, "hermes.constats.juge_fenetre_caracteres", 4000)
    )
    tete = _texte_juge(outil, arguments)[:fenetre]
    meta = arguments.get("metadata")
    meta = meta if isinstance(meta, dict) else {}
    lacunes = meta.get("lacunes")
    lacunes_ok = (
        isinstance(lacunes, list)
        and bool(lacunes)
        and all(isinstance(x, str) and x.strip() for x in lacunes)
    )
    base = (
        f"budget de la carte atteint : {float(depense):.2f} USD sur {float(effectif):.2f} USD ; "
        "rendre un rapport partiel, lacunes marquées (metadata.rapport_partiel, "
        f"metadata.lacunes, {MARQUE_PARTIEL} et chaque lacune en tête du résumé)"
    )
    manques: list[str] = []
    if meta.get("rapport_partiel") is not True or not lacunes_ok:
        manques.append(base)
    if MARQUE_PARTIEL.lower() not in tete.lower():
        manques.append(f"{base} : marque absente de la tête")
    if lacunes_ok:
        for lacune in lacunes:
            if lacune.strip() not in tete:
                manques.append(f"{base} : lacune absente de la tête, {lacune.strip()}")
    return manques


# --- La porte et le flux -------------------------------------------------------------------


def juger_cloture(
    *,
    outil: str,
    carte: str,
    corps: str,
    niveau: str | None,
    arguments: dict[str, Any],
    reglages: dict[str, Any],
    commun: dict[str, Any] | None = None,
    etape: int | None = None,
) -> list[Refus]:
    """Les refus de clôture : au plus un du socle et un du budget. Échoue fermée."""
    commun = commun or {"carte": carte}
    refus: list[Refus] = []
    try:
        if _niveau_juge(niveau, reglages):
            rapports = rapports_socle(reglages)
        else:
            rapports = []
        dernier = rapports[-1] if rapports else None
        precedent = rapports[-2] if len(rapports) > 1 else None
        manques_socle = juger_socle(
            dernier, niveau=niveau, reglages=reglages, precedent=precedent
        )
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        manques_socle = [f"socle : jugement impossible ({exc})"]
    if manques_socle:
        refus.append(Refus("socle", tuple(manques_socle), etape=etape, **commun))
    try:
        budget = budget_de_carte(corps)
        manques_budget = juger_budget(
            outil=outil,
            arguments=arguments,
            depense=depense_de_carte(carte, reglages),
            plafond=budget["plafond_usd"],
            estimation=budget["estimation_usd"],
            reglages=reglages,
        )
    except (ValueError, TypeError, OSError) as exc:
        manques_budget = [f"budget : jugement impossible ({exc})"]
    if manques_budget:
        refus.append(Refus("budget", tuple(manques_budget), etape=etape, **commun))
    return refus


def evenement_socle(rapport: dict[str, Any]) -> dict[str, str]:
    """La ligne du flux d'un rapport du socle : un statut, jamais un nom de contrôle."""
    controles = rapport.get("controles", [])
    acquis = rapport.get("acquis", [])
    vert = (
        bool(controles)
        and not any(c.get("statut") == "rouge" for c in controles)
        and not rapport.get("retires")
        and all(a.get("reverifie") is True for a in acquis)
        and rapport.get("vert") is True
    )
    return {
        "type": "socle_rapport",
        "statut": "vert" if vert else "rouge",
        "source": "longcours",
    }


def evenement_avertissement(carte: str) -> dict[str, str]:
    """La ligne du flux d'un avertissement de budget : la carte, aucun montant."""
    return {
        "type": "budget_avertissement",
        "statut": "avertissement",
        "carte": carte,
        "source": "longcours",
    }
