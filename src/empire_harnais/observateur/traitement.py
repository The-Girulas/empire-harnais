"""Ce que l'observateur fait d'une clôture et d'un « stale » (R60 ; essai de liveness du 28/10).

Une clôture d'agent d'une carte du patron sans son artefact : une carte fille assignée au même
profil (clé d'idempotence, jamais en triage, assignation jugée par le garde, A4), une fiche au
registre des problèmes (A10) et une ligne au flux (A3). Une fille close à son tour sans
artefact a sa fille, jusqu'à la borne de boucle du patron (`patron.boucle_max_tours`, EX-058) ;
au-delà, plus de fille, la fiche le dit. Une clôture hors agent (Desktop,
terminal) : une ligne au flux, rien d'autre ; une carte close par le Monarque reste son droit.
Un « stale » au-delà du seuil : la carte bloquée (avec un type quand un blocage sans type
partirait en triage, voir `stale`), une fiche, une ligne au flux.
Chaque geste est noté dans l'état du board, sous son verrou : rien ne se fait deux fois.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from empire_harnais import config
from empire_harnais.flux import ecrire as ecrire_flux
from empire_harnais.garde.adaptateurs import verifier_carte
from empire_harnais.observateur import actions, etat, fiches, kanban
from empire_harnais.observateur import reglages as R
from empire_harnais.observateur.cloture import VOIE_HORS_OUTIL, Jugement, juger
from empire_harnais.observateur.stale import (
    LIMITE_RECIDIVE,
    STATUTS_BLOCABLES,
    serie_stale,
    type_de_blocage,
)

SOURCE = "observateur"


class CarteIntrouvable(LookupError):
    """La carte n'est pas dans la base du board."""


@dataclass(frozen=True)
class Resultat:
    action: str
    board: str
    carte: str
    fiche: str | None = None
    fille: str | None = None
    manques: tuple[str, ...] = ()


def _lire(reglages: dict, board: str, carte: str, run_id: int | None):
    con = kanban.ouvrir(kanban.chemin_db(reglages, board), reglages)
    try:
        lue = kanban.lire_carte(con, carte)
        if lue is None:
            raise CarteIntrouvable(f"carte {carte} absente du board {board}")
        return lue, kanban.lire_run(con, run_id), kanban.runs_de(con, carte)
    finally:
        con.close()


def _flux(reglages: dict, **champs: Any) -> None:
    ecrire_flux(
        {k: v for k, v in {**champs, "source": SOURCE}.items() if v is not None},
        reglages,
    )


# ---------------------------------------------------------------- la clôture


def traiter_cloture(
    reglages: dict,
    board: str,
    carte: str,
    run_id: int | None,
    environ: Mapping[str, str] | None = None,
) -> Resultat:
    """Revérifie la carte close par l'API du patron, puis agit selon qui l'a close."""
    lue, run, _ = _lire(reglages, board, carte, run_id)
    j = juger(lue, run, environ or {}, reglages)
    if not j.agent:
        return _journaliser(reglages, board, j, run_id)
    if not j.patron:
        return Resultat("hors_patron", board, carte)
    if not j.manques:
        return Resultat("conforme", board, carte)
    return _reprendre(reglages, board, j)


def _journaliser(
    reglages: dict, board: str, j: Jugement, run_id: int | None
) -> Resultat:
    cle = f"humaine:{run_id if run_id is not None else 'sans-run'}"
    statut = "cloture_humaine_sans_artefact" if j.manques else "cloture_humaine"
    with etat.tenir(reglages, board) as e:
        if e.note(j.carte.id, cle):
            return Resultat("deja_journalisee", board, j.carte.id, manques=j.manques)
        _flux(
            reglages,
            type="cloture",
            statut=statut,
            board=board,
            carte=j.carte.id,
            etape=j.etape,
        )
        e.noter(j.carte.id, cle, True)
    return Resultat("journalisee", board, j.carte.id, manques=j.manques)


def _assigne(j: Jugement) -> str | None:
    return j.carte.assigne or (j.run.profil if j.run else None)


def _corps_fille(board: str, j: Jugement, fiche: str) -> str:
    quoi = f"l'artefact de l'étape {j.etape}" if j.etape else "l'artefact de son étape"
    lignes = [
        (j.carte.corps or "").rstrip(),
        "",
        "## Reprise (observateur de fin de carte)",
        "",
        f"Cette carte reprend {j.carte.id} (board {board}) : sa clôture n'a pas laissé {quoi}.",
        "Ce que le patron relève :",
        *[f"- {m}" for m in j.manques],
        "",
        f"Fiche {fiche} au registre des problèmes.",
    ]
    return "\n".join(lignes) + "\n"


def _borne_de_boucle(reglages: dict) -> int:
    """La borne de la boucle de retour du patron (EX-058) : une fille close sans artefact a sa
    fille, jusqu'à cette borne ; au-delà, plus de fille, la fiche le dit."""
    return int(config.valeur(reglages, "patron.boucle_max_tours"))


def _reprises(reglages: dict, board: str, carte: str) -> int:
    con = kanban.ouvrir(kanban.chemin_db(reglages, board), reglages)
    try:
        return kanban.reprises_en_amont(con, carte, actions.CREATEUR)
    finally:
        con.close()


def bornes_de_fille(reglages: dict, board: str, mere: str) -> kanban.Bornes:
    """Les bornes de la mère (durée, reprises, modèle et fournisseur épinglés) ; à défaut, la
    durée et les reprises de `observateur.fille` : aucune fille ne tourne sans borne (W2)."""
    con = kanban.ouvrir(kanban.chemin_db(reglages, board), reglages)
    try:
        b = kanban.lire_bornes(con, mere)
    finally:
        con.close()
    return kanban.Bornes(
        max_runtime=b.max_runtime or R.fille_max_runtime_s(reglages),
        max_retries=b.max_retries or R.fille_max_retries(reglages),
        modele=b.modele,
        fournisseur=b.fournisseur if b.modele else None,  # --provider exige --model
    )


def _dire_bornes(b: kanban.Bornes) -> str:
    morceaux = [f"max_runtime {b.max_runtime} s", f"max_retries {b.max_retries}"]
    if b.modele:
        morceaux.append(
            f"modèle {b.modele}" + (f" ({b.fournisseur})" if b.fournisseur else "")
        )
    return ", ".join(morceaux)


def _ouvrir_fille(reglages: dict, board: str, j: Jugement, fiche: str):
    """(identifiant, None) ou (None, motif du refus)."""
    assigne = _assigne(j)
    if not assigne:
        return None, "la carte close n'a pas d'assigné"
    borne, tentees = _borne_de_boucle(reglages), _reprises(reglages, board, j.carte.id)
    if tentees >= borne:
        return None, (
            f"reprise déjà tentée {tentees} fois (borne patron.boucle_max_tours = {borne}), "
            "la suite revient à l'orchestrateur"
        )
    verdict = verifier_carte(board, assigne, reglages)
    if not verdict.accepte:
        return None, "; ".join(m.message for m in verdict.motifs) or "refus du garde"
    titre = f"Reprise : {j.carte.titre}"[:200]
    corps = _corps_fille(board, j, fiche)
    bornes = bornes_de_fille(reglages, board, j.carte.id)
    return actions.creer_fille(
        reglages, board, titre=titre, corps=corps, assigne=assigne, parent=j.carte.id,
        bornes=bornes,
    ), None  # fmt: skip


def _fiche_cloture(
    reglages: dict, board: str, j: Jugement, fille: str | None, refus: str | None
):
    quoi = f"l'artefact de l'étape {j.etape}" if j.etape else "l'artefact de son étape"
    profil = j.run.profil if j.run and j.run.profil else "?"
    run = j.run.id if j.run else "?"
    suite = f" Aucune carte fille : {refus}." if refus else ""
    voie = (
        " Close hors de l'outil kanban_complete pendant le run d'un worker (script, requête "
        "HTTP au tableau de bord ou Desktop sur une carte en cours)."
        if j.voie == VOIE_HORS_OUTIL
        else ""
    )
    attenuation = ()
    if fille:
        bornes = _dire_bornes(bornes_de_fille(reglages, board, j.carte.id))
        attenuation = (
            f"Carte fille {fille} ouverte pour reprendre le travail, assignée à {_assigne(j)}, "
            f"bornée ({bornes}).",
        )
    return fiches.Fiche(
        ident=fiches.ident_cloture(board, j.carte.id),
        titre=f"La carte {j.carte.id} (board {board}) a été close sans {quoi}",
        ecart=(
            f"La clôture de la carte {j.carte.id} par {profil} (run {run}) devait laisser {quoi} ; "
            f"le patron relève : {' ; '.join(j.manques)}.{suite}{voie}"
        ),
        attenuations=attenuation,
        liens=tuple(f"kanban:{board}/{x}" for x in (j.carte.id, fille) if x),
    )


def _reprendre(reglages: dict, board: str, j: Jugement) -> Resultat:
    carte = j.carte.id
    ident = fiches.ident_cloture(board, carte)
    with etat.tenir(reglages, board) as e:
        if e.note(carte, "flux_reprise"):
            return Resultat("deja_traitee", board, carte, e.note(carte, "fiche"),
                            e.note(carte, "fille"), j.manques)  # fmt: skip
        fille, refus = e.note(carte, "fille"), e.note(carte, "fille_refusee")
        if fille is None and refus is None:
            fille, refus = _ouvrir_fille(reglages, board, j, ident)
            e.noter(carte, "fille" if fille else "fille_refusee", fille or refus)
        if not e.note(carte, "fiche"):
            fiches.inscrire(reglages, _fiche_cloture(reglages, board, j, fille, refus))
            e.noter(carte, "fiche", ident)
        profil = (j.run.profil if j.run else None) or j.carte.assigne
        _flux(reglages, type="cloture", statut="sans_artefact", board=board, carte=carte,
              etape=j.etape, profil=profil)  # fmt: skip
        e.noter(carte, "flux_reprise", True)
    return Resultat("reprise", board, carte, ident, fille, j.manques)


# ---------------------------------------------------------------- le « stale »


def _fiche_stale(
    board: str, carte: kanban.Carte, serie: list, seuil: int, kind: str | None
):
    ident = fiches.ident_stale(board, carte.id, serie[0].id)
    runs = ", ".join(str(r.id) for r in serie)
    suite, geste = "Bloquée par l'observateur.", "hermes kanban block"
    if kind is not None:
        suite = (
            f"Bloquée par l'observateur avec le type {kind} : un blocage sans type l'aurait "
            f"envoyée en triage (récidive {carte.block_recurrences + 1}, limite "
            f"{LIMITE_RECIDIVE} de Hermes), où le décomposeur automatique la prendrait."
        )
        geste = f"hermes kanban block --kind {kind}"
    return fiches.Fiche(
        ident=ident,
        titre=f"La carte {carte.id} (board {board}) tourne en « stale » sans fin",
        ecart=(
            f"La carte {carte.id} a fini {len(serie)} runs de suite en « stale » (runs {runs}), "
            "sans battement ; Hermes la relance sans fin, le « stale » ne comptant pas comme "
            f"échec. Seuil observateur.stale_max = {seuil}. {suite}"
        ),
        attenuations=(f"Carte bloquée par {geste}.",),
        liens=(f"kanban:{board}/{carte.id}",),
    )


def traiter_stale(reglages: dict, board: str, carte: str) -> Resultat:
    """Compte les « stale » de suite ; au-delà du seuil, bloque (jamais en triage), écrit la
    fiche et le flux."""
    lue, _, runs = _lire(reglages, board, carte, None)
    serie, seuil = serie_stale(runs), R.stale_max(reglages)
    if len(serie) <= seuil:
        return Resultat("sous_le_seuil", board, carte)
    cle = f"stale:{serie[0].id}"
    with etat.tenir(reglages, board) as e:
        if e.note(carte, cle):
            return Resultat("deja_traitee", board, carte, e.note(carte, cle))
        if lue.statut not in STATUTS_BLOCABLES:
            return Resultat("hors_boucle", board, carte)
        kind = type_de_blocage(lue)
        fiche = _fiche_stale(board, lue, serie, seuil, kind)
        fiches.inscrire(reglages, fiche)
        raison = (f"observateur : {len(serie)} runs stale de suite (seuil "
                  f"observateur.stale_max = {seuil}) ; fiche {fiche.ident}")  # fmt: skip
        actions.bloquer(reglages, board, carte, raison, kind)
        _flux(
            reglages,
            type="stale",
            statut="bloquee",
            board=board,
            carte=carte,
            profil=lue.assigne,
        )
        e.noter(carte, cle, fiche.ident)
    return Resultat("bloquee", board, carte, fiche.ident)
