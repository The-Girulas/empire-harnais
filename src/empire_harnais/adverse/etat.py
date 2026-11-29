"""R-1 à R-5 : l'état de la revue adverse, tiré d'un fichier `show`."""

from __future__ import annotations

from typing import Any

from empire_harnais.controle._commun import RefusControle
from empire_harnais.controle.revue import verifier_familles

from . import reglages as rg
from .commun import MARQUE, SENSIBLE, TETE, Refus, charge, norme


def _du_controleur(evenements: list, ctrl: str) -> list[tuple[int, dict]]:
    sortie = []
    for i, e in enumerate(evenements):
        if not isinstance(e, dict):
            continue
        if e.get("kind") in ("review_requested", "changes_requested"):
            if norme(charge(e).get("reviewer")) == ctrl:
                sortie.append((i, e))
    return sortie


def dernier_retour(show: dict, reglages: dict) -> int | None:
    """La date du dernier `changes_requested` du Contrôleur."""
    ctrl = norme(rg.controleur(reglages))
    dates = [
        e.get("created_at") or 0
        for _, e in _du_controleur(list(show.get("events") or []), ctrl)
        if e.get("kind") == "changes_requested"
    ]
    return dates[-1] if dates else None


def _motifs(
    task: dict, evenements: list, liste: list[str], prefixe: str, raisons: list
) -> list[str]:
    tete = str(task.get("body") or "")[:TETE]
    vus = set(SENSIBLE.findall(tete))
    textes = [
        charge(e).get("reason")
        for e in evenements
        if isinstance(e, dict) and e.get("kind") == "blocked"
    ] + list(raisons)
    if prefixe and any(isinstance(t, str) and prefixe in t for t in textes):
        vus.add("irreversible")
    retenus: list[str] = []
    for m in liste:
        if m in vus and m not in retenus:
            retenus.append(m)
    return retenus


def _executant(task: dict, du_ctrl: list, ctrl: str) -> str | None:
    for _, e in reversed(du_ctrl):
        if e.get("kind") == "review_requested":
            impl = charge(e).get("implementer")
            if isinstance(impl, str) and impl.strip():
                return impl
            break
    assigne = task.get("assignee")
    if isinstance(assigne, str) and norme(assigne) != ctrl:
        return assigne
    return None


def _objections(
    commentaires: list, ctrl: str, executant: str | None, retours: list[int]
) -> list[dict]:
    rangs = sorted(
        (c for c in commentaires if isinstance(c, dict)),
        key=lambda c: c.get("created_at") or 0,
    )
    objections: dict[str, dict] = {}
    ordre: list[str] = []
    reponses: dict[str, str] = {}
    exe = norme(executant)
    for c in rangs:
        auteur = norme(c.get("author"))
        date = c.get("created_at") or 0
        for ligne in str(c.get("body") or "").splitlines():
            m = MARQUE.match(ligne)
            if not m:
                continue
            sorte, ident, texte = m.group(1), m.group(2), m.group(3).strip()
            if sorte == "objection" and auteur == ctrl:
                if ident not in objections:
                    tour = 1 + sum(1 for t in retours if t < date)
                    objections[ident] = {
                        "id": ident,
                        "texte": texte,
                        "tour": tour,
                        "levee": False,
                        "reponse": None,
                    }
                    ordre.append(ident)
                else:
                    objections[ident]["levee"] = False
            elif sorte == "levee" and auteur == ctrl and ident in objections:
                objections[ident]["levee"] = True
            elif sorte == "reponse" and exe is not None and auteur == exe:
                reponses[ident] = texte
    sortie = []
    for ident in ordre:
        o = dict(objections[ident])
        o["reponse"] = reponses.get(ident)
        sortie.append(o)
    return sortie


def _phase(
    sensible: bool,
    evenements: list,
    du_ctrl: list,
    faits: int,
    maxi: int,
    ouvertes: list,
) -> tuple[str, str | None]:
    if not sensible:
        return "hors", None
    if not any(e.get("kind") == "review_requested" for _, e in du_ctrl):
        return "preparation", "executant"
    dernier_i, dernier = du_ctrl[-1]
    if dernier.get("kind") == "review_requested":
        return "objection", "controleur"
    if ouvertes and faits < maxi:
        return "reponse", "executant"
    bloc = None
    for i in range(dernier_i + 1, len(evenements)):
        e = evenements[i]
        if (
            isinstance(e, dict)
            and e.get("kind") == "blocked"
            and charge(e).get("kind") == "needs_input"
        ):
            bloc = i
            break
    if bloc is None:
        return "dossier", "executant"
    for e in evenements[bloc + 1 :]:
        if isinstance(e, dict) and e.get("kind") == "unblocked":
            return "go_donne", "executant"
    return "go_demande", "monarque"


def etat(
    show: dict[str, Any], reglages: dict[str, Any], raisons: list | tuple = ()
) -> dict[str, Any]:
    maxi = rg.tours(reglages)
    liste = rg.motifs(reglages)
    nom_ctrl = rg.controleur(reglages)
    ctrl = norme(nom_ctrl)
    task = show.get("task") if isinstance(show.get("task"), dict) else {}
    evenements = list(show.get("events") or [])
    commentaires = list(show.get("comments") or [])
    retenus = _motifs(task, evenements, liste, rg.prefixe_go(reglages), list(raisons))
    du_ctrl = _du_controleur(evenements, ctrl)
    retours = [
        e.get("created_at") or 0
        for _, e in du_ctrl
        if e.get("kind") == "changes_requested"
    ]
    executant = _executant(task, du_ctrl, ctrl)
    objections = _objections(commentaires, ctrl, executant, retours)
    ouvertes = [o["id"] for o in objections if not o["levee"]]
    famille = None
    if retenus:
        try:
            famille = verifier_familles(reglages)["controleur"]
        except RefusControle as refus:
            raise Refus(str(refus)) from None
    phase, prochain = _phase(
        bool(retenus), evenements, du_ctrl, len(retours), maxi, ouvertes
    )
    return {
        "carte": task.get("id"),
        "sensible": bool(retenus),
        "motifs": retenus,
        "tours_max": maxi,
        "tours_faits": len(retours),
        "phase": phase,
        "prochain": prochain,
        "controleur": nom_ctrl,
        "executant": executant,
        "famille_controleur": famille,
        "objections": objections,
        "non_levees": ouvertes,
    }
