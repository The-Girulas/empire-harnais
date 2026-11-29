"""Le suivi d'Amadeus (`amadeus-suivi`) : un passage sur les boards du suivi, ses signaux à la
boîte de la Vigie, chacun une seule fois.

Les boards sont ceux de `boards.production` et de `boards.campagne` (`tableau.lire_board`).

Par événement neuf (après le curseur du board), A2-3 et A2-4 :
- `completed` d'une carte abonnée : fin de carte, déjà portée par Hermes, N5 ;
- `block_loop_detected` : enlisement, la carte attend au triage, N3 ;
- `skipped_nonspawnable` : assigné inconnu, la carte ne partira pas, N3 ;
- sur une carte sans ligne dans `kanban_notify_subs`, qui ne réveille personne
  (kanban.md:1251, :1291-1293) : `created` donne « carte à suivre », N4, et chaque
  événement de `REVEILLENT` donne « personne ne l'a reçu », N3.
Deux signaux au même événement n'en font qu'un, au plus haut des deux niveaux.

Par carte ouverte (ni `done` ni `archived`), une fois par carte, A2-3, A2-11 et A2-12 :
- au statut `triage` sans aucun `block_loop_detected` : triage à classer, N3 ;
- le délai : écoulé > prévu × (1 + `tolerances.ecart_delai_exception`), le prévu allant de la
  création à l'`echeance` de la fiche de classement, en jours : N3 ;
- l'enlisement, sur toute l'histoire de la carte : ses `blocked`, ses `changes_requested` et
  ses refus du flux (`type: outil`, `statut: bloque` ; un `ok` coupe la suite).

Fin, paquet L3 (R34, R80) : la routine de production passe `actes=True` ; l'enlisement agit
alors sur les boards de production (`routines/enlisement.py`), et ses alertes remplacent celles
du suivi pour la redirection, l'arrêt, la relève et la reconception.

Fin, paquet V2-6 (le long cours et le suivi) : toujours, l'alerte N1 ou N2 d'un général
(`remontees`), les cartes garées sans départ (`cartes_datees.garees`) et les coordinations
entre généraux (`coordination`) ; avec `actes=True`, après l'enlisement, la relève au seuil de
contexte (`contexte`), la relance unique (`relance`) et les cartes datées (`cartes_datees`).

Correction de la vague 2 (V2-7, arbitrage 16) : avec `actes=True`, après les cartes datées, la
règle de la Maréchale joue ses propositions (`propositions`), puis, une fois par
`organisation.ledger_fenetre`, le ledger du curateur de chaque profil est copié et relu
(`ledger`).
"""

from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg

from . import cartes_datees, contexte, coordination, enlisement, relance, remontees
from . import ledger, propositions
from . import etat as E
from . import reglages as R
from .tableau import Board, Carte, date_locale, echeance, lire_board

SOURCE_SUIVI = "amadeus_suivi"
REVEILLENT = (
    "completed",
    "blocked",
    "gave_up",
    "crashed",
    "timed_out",
    "review_requested",
    "block_loop_detected",
)
JOUR = 86400


def _rang(niveau: str) -> int:
    return R.NIVEAUX.index(niveau)


def _alerte(board: str, carte: str, niveau: str, sorte: str, texte: str) -> dict:
    return {
        "niveau": niveau,
        "texte": texte,
        "source": SOURCE_SUIVI,
        "carte": carte,
        "board": board,
        "sorte": sorte,
    }


# ---------------------------------------------------------------- par événement


def _signaux_d_evenement(board: Board, carte: str, sorte: str) -> list[tuple[str, str]]:
    """(niveau, texte) de chaque règle d'A2-3 et d'A2-4 que l'événement touche."""
    ici = f"la carte {carte} ({board.nom})"
    abonnee = carte in board.abonnees
    signaux = []
    if sorte == "completed" and abonnee:
        signaux.append(("N5", f"Fin de {ici}, déjà portée par Hermes."))
    if sorte == "block_loop_detected":
        signaux.append(
            ("N3", f"Enlisement : {ici} attend au triage (block_loop_detected).")
        )
    if sorte == "skipped_nonspawnable":
        signaux.append(("N3", f"Assigné inconnu : {ici} ne partira pas."))
    if not abonnee and sorte == "created":
        signaux.append(("N4", f"Carte à suivre : {ici} ne réveille personne."))
    if not abonnee and sorte in REVEILLENT:
        signaux.append(("N3", f"Personne ne l'a reçu : {sorte} de {ici}."))
    return signaux


def _par_evenement(board: Board) -> list[dict]:
    alertes = []
    for _ident, carte, sorte in board.evenements:
        signaux = _signaux_d_evenement(board, carte, sorte)
        if signaux:
            niveau = min((n for n, _ in signaux), key=_rang)
            texte = " ".join(t for _, t in signaux)
            alertes.append(_alerte(board.nom, carte, niveau, sorte, texte))
    return alertes


# ---------------------------------------------------------------- par carte


def _refus_du_flux(
    reglages: dict[str, Any], cartes: dict[str, str], depuis: dt.date | None
) -> dict[str, tuple[int, int]]:
    """carte -> (refus de suite au plus long, refus au total), lus au flux (un fichier par
    jour, `AAAA-MM-JJ.jsonl`, à partir du jour de la plus ancienne carte ouverte)."""
    dossier = rg.dossier_flux(reglages)
    suites: dict[str, list[int]] = {}
    if not cartes or not dossier.is_dir():
        return {}
    for fichier in sorted(dossier.glob("*.jsonl")):
        jour = _jour(fichier)
        if depuis is not None and jour is not None and jour < depuis:
            continue
        for brute in fichier.read_text(encoding="utf-8").splitlines():
            ligne = _ligne(brute)
            carte = ligne.get("carte")
            if ligne.get("type") != "outil" or not isinstance(carte, str):
                continue
            if carte not in cartes:
                continue
            if ligne.get("board") not in (None, cartes[carte]):
                continue
            plus_long, suite, total = suites.setdefault(carte, [0, 0, 0])
            if ligne.get("statut") == "bloque":
                suite, total = suite + 1, total + 1
            elif ligne.get("statut") == "ok":
                suite = 0
            suites[carte] = [max(plus_long, suite), suite, total]
    return {c: (v[0], v[2]) for c, v in suites.items()}


def _jour(fichier: Path) -> dt.date | None:
    try:
        return dt.date.fromisoformat(fichier.stem)
    except ValueError:
        return None


def _ligne(brute: str) -> dict:
    try:
        ligne = json.loads(brute)
    except ValueError:
        return {}
    return ligne if isinstance(ligne, dict) else {}


def _enlisement(
    board: Board,
    carte: Carte,
    campagne: bool,
    seuils: dict[str, int],
    refus: tuple[int, int],
) -> list[tuple[str, str, str]]:
    """(sorte, niveau, texte) des signaux d'enlisement de la carte (A2-12)."""
    ici = f"la carte {carte.ident} ({board.nom})"
    blocages = board.comptes[(carte.ident, "blocked")]
    ratees = board.comptes[(carte.ident, "changes_requested")]
    suite, total = refus
    de_blocages = f"{blocages} blocages de {ici}"
    de_ratees = f"{ratees} corrections ratées de {ici}"
    if campagne:
        regles = [
            ("pilote_gestes", "N3", blocages >= seuils["pilote_gestes"],
             f"Règle du pilote : {de_blocages}, changer d'approche."),
            ("pilote_corrections", "N2", ratees >= seuils["pilote_corrections"],
             f"Règle du pilote : {de_ratees}, arrêt et fiche d'exception."),
        ]  # fmt: skip
    else:
        regles = [
            ("redirection", "N3", blocages >= seuils["repetitions"],
             f"Enlisement : {de_blocages}, redirection."),
            ("arret", "N2", blocages > seuils["repetitions"],
             f"Enlisement : {de_blocages}, au-delà du seuil : arrêt."),
            ("releve", "N3", ratees >= seuils["echecs"],
             f"Enlisement : {de_ratees}, relève par un exécutant neuf."),
            ("reconception", "N2", ratees >= seuils["reconception"],
             f"Enlisement : {de_ratees}, reconception."),
        ]  # fmt: skip
    regles.append(
        (
            "escalade",
            "N2",
            suite >= seuils["refus_consecutifs"] or total >= seuils["refus_total"],
            f"Enlisement : {suite} refus de suite, {total} au total, pour {ici} : escalade.",
        )
    )
    return [(sorte, niveau, texte) for sorte, niveau, vrai, texte in regles if vrai]


def _delai(
    board: Board, carte: Carte, fraction: float, instant: float
) -> tuple[str, str, str] | None:
    """La fiche d'exception de délai (A2-11), ou None ; une carte sans fiche ne donne rien."""
    fin = echeance(board, carte.ident)
    if fin is None:
        return None
    prevu = max((fin - date_locale(carte.creee_a)).days, 1)
    ecoule = (instant - carte.creee_a) / JOUR
    if ecoule <= prevu * (1 + fraction):
        return None
    texte = (
        f"Fiche d'exception de délai : la carte {carte.ident} ({board.nom}) en est à "
        f"{ecoule:.1f} jours pour {prevu} prévus (échéance {fin.isoformat()})."
    )
    return ("delai", "N3", texte)


def _par_carte(
    board: Board,
    campagne: bool,
    seuils: dict[str, int],
    fraction: float,
    refus: dict[str, tuple[int, int]],
    instant: float,
) -> list[tuple[str, dict]]:
    """(clé une fois par carte, alerte) de chaque signal de carte ouverte."""
    signaux = []
    for carte in board.ouvertes():
        trouves = _enlisement(
            board, carte, campagne, seuils, refus.get(carte.ident, (0, 0))
        )
        boucle = board.comptes[(carte.ident, "block_loop_detected")]
        if carte.statut == "triage" and not boucle:
            texte = f"Triage à classer : la carte {carte.ident} ({board.nom})."
            trouves.append(("triage", "N3", texte))
        if (retard := _delai(board, carte, fraction, instant)) is not None:
            trouves.append(retard)
        for sorte, niveau, texte in trouves:
            cle = f"{board.nom}:{carte.ident}:{sorte}"
            signaux.append((cle, _alerte(board.nom, carte.ident, niveau, sorte, texte)))
    return signaux


# ---------------------------------------------------------------- le passage V2-6


def _une_fois(emis: set[str], rendues: list[tuple[str, dict]]) -> list[dict]:
    """Les alertes dont la clé n'a pas encore été émise ; la clé entre dans `emis`."""
    neuves = []
    for cle, alerte in rendues:
        if cle not in emis:
            emis.add(cle)
            neuves.append(E.alerte_valide(alerte))
    return neuves


def _toujours(
    reglages: dict[str, Any], lus: list, suivi: dict[str, Any], emis: set[str]
) -> list[dict]:
    """Sans actes ni commande : les remontées des généraux, les cartes garées, les
    coordinations."""
    alertes, suivi["remontees"] = remontees.porter(
        reglages, lus, suivi.get("remontees", {})
    )
    comptes = coordination.compter(reglages, lus)
    suivi["coordination"] = coordination.en_memoire(comptes)
    neuves = [E.alerte_valide(a) for a in alertes]
    neuves += _une_fois(emis, cartes_datees.garees(reglages, lus))
    return neuves + _une_fois(emis, coordination.alertes(reglages, comptes))


def _releve_de_contexte(suivi: dict[str, Any], passage: enlisement.Passage) -> None:
    """Une relève par carte, quel que soit son motif : la carte relevée par le contexte compte
    pour l'enlisement comme relevée, et sa carte neuve compte au lieu de la relevée."""
    enl = suivi["enlisement"]
    faits, releves = set(enl.get("faits", [])), dict(enl.get("releves", {}))
    for acte in passage.actes:
        if acte.sorte != contexte.SORTE_RELEVE or not acte.fait or not acte.carte_neuve:
            continue
        faits.add(f"enlisement-releve:{acte.board}:{acte.carte}")
        lieu = releves.get(f"{acte.board}:{acte.carte}", acte.carte)
        releves[f"{acte.board}:{acte.carte_neuve}"] = lieu
    suivi["enlisement"] = enl | {"faits": sorted(faits), "releves": releves}


def _actes_v26(
    reglages: dict[str, Any],
    lus: list,
    suivi: dict[str, Any],
    instant: float,
    executer: Any,
    etat: Path,
) -> list[dict]:
    """Après l'enlisement : la relève de contexte, la relance, les cartes datées, les
    propositions de la Maréchale, le ledger du curateur."""
    alertes: list[dict] = []
    passage = contexte.agir(
        reglages, lus, suivi.get("contexte", {}), memoire_suivi=suivi, executer=executer
    )
    suivi["contexte"] = passage.memoire
    _releve_de_contexte(suivi, passage)
    alertes += passage.alertes
    passage = relance.agir(
        reglages, lus, suivi.get("relance", {}), memoire_suivi=suivi, executer=executer
    )
    suivi["relance"] = passage.memoire
    alertes += passage.alertes
    passage = cartes_datees.creer(
        reglages, suivi.get("cartes_datees", {}), instant, executer
    )
    suivi["cartes_datees"] = passage.memoire
    alertes += passage.alertes
    passage = propositions.agir(
        reglages, suivi.get("propositions", {}), source=SOURCE_SUIVI, executer=executer
    )
    suivi["propositions"] = passage.memoire
    alertes += passage.alertes
    lues, suivi["ledger"] = ledger.agir(
        reglages, suivi.get("ledger", {}), etat, instant, source=SOURCE_SUIVI
    )
    alertes += lues
    return [E.alerte_valide(a) for a in alertes]


# ---------------------------------------------------------------- le passage


def suivre(
    reglages: dict[str, Any],
    etat: Path,
    maintenant: float | None = None,
    *,
    actes: bool = False,
    executer: Any = None,
) -> list[dict]:
    """Un passage du suivi ; rend les alertes déposées. `maintenant` : secondes depuis
    l'époque (UTC), l'heure courante par défaut.

    `actes` (fin, paquet L3) : vrai pour la routine de production (`lancement`), l'enlisement
    agit (`enlisement.agir`), sous le verrou, après le calcul des refus ; ses alertes entrent
    dans la boîte et sa mémoire sous `suivi.enlisement`. Le suivi n'émet plus alors ses propres
    signaux de redirection, d'arrêt, de relève et de reconception des boards de production :
    l'enlisement les porte. Faux par défaut, le suivi reste celui d'A2, sans aucune commande.
    `executer` est l'exécutant des commandes de l'enlisement (None : le sien)."""
    instant = time.time() if maintenant is None else float(maintenant)
    seuils = R.enlisement(reglages)
    fraction = R.ecart_delai(reglages)
    with E.tenu(etat):
        memoire = E.lire_memoire(etat)
        suivi = memoire.setdefault("suivi", {})
        curseurs = suivi.setdefault("curseurs", {})
        emis = set(suivi.get("emis", []))
        lus = []
        for nom, campagne in R.boards(reglages):
            board = lire_board(reglages, nom, depuis=int(curseurs.get(nom, 0)))
            if board is not None:
                lus.append((board, campagne))
        ouvertes = {c.ident: b.nom for b, _ in lus for c in b.ouvertes()}
        premiere = min((c.creee_a for b, _ in lus for c in b.ouvertes()), default=None)
        depuis = (
            None if premiere is None else date_locale(premiere) - dt.timedelta(days=1)
        )
        refus = _refus_du_flux(reglages, ouvertes, depuis)
        nouvelles = []
        for board, campagne in lus:
            nouvelles += [E.alerte_valide(a) for a in _par_evenement(board)]
            for cle, alerte in _par_carte(
                board, campagne, seuils, fraction, refus, instant
            ):
                if (
                    actes
                    and not campagne
                    and cle.rsplit(":", 1)[-1] in enlisement.SORTES
                ):
                    continue  # l'enlisement qui agit porte ces signaux (paquet L3)
                if cle not in emis:
                    emis.add(cle)
                    nouvelles.append(E.alerte_valide(alerte))
            if board.evenements:
                curseurs[board.nom] = board.evenements[-1][0]
        nouvelles += _toujours(reglages, lus, suivi, emis)
        if actes:
            passage = enlisement.agir(
                reglages, lus, refus, suivi.get("enlisement", {}), executer
            )
            nouvelles += [E.alerte_valide(a) for a in passage.alertes]
            suivi["enlisement"] = passage.memoire
            nouvelles += _actes_v26(reglages, lus, suivi, instant, executer, etat)
        E.ajouter(etat, nouvelles)
        suivi["emis"] = sorted(emis)
        E.sauver_memoire(etat, memoire)
    return nouvelles
