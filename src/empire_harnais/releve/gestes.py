"""Les gestes du pilote (points « pilote » de la liste cochée), rappelés en clair.

La commande ne les fait pas : elle dit quoi faire, avec les commandes exactes quand il y en a.
Essayer une routine à agent appelle un modèle : c'est un geste du pilote, jamais du harnais.
Aucun geste ne porte une valeur à forme de secret : une variable se nomme, sa valeur reste à
le Monarque (docs/releve.md, « Les secrets »).
"""

from __future__ import annotations

import datetime as dt

from empire_harnais.releve import cles_hermes, secrets_reglages
from empire_harnais.releve.liste import charger_liste
from empire_harnais.releve.operations import Contexte
from empire_harnais.releve.routines import lire_jobs


def _actives(ctx: Contexte) -> list[dict]:
    jobs = lire_jobs(ctx.dossier_profil / "cron" / "jobs.json")[1]
    return [j for j in jobs if j.get("enabled", True) and j.get("state") != "paused"]


def _variables(ctx: Contexte) -> list[str]:
    """Les variables des références ${VAR} du manifeste, puis celles de hermes.environnement.
    Un manifeste tiré d'un relevé (J2, A7-9 (b)) nomme chaque variable ; un autre (J1) n'en écrit
    que le nombre, comme la règle de B3b le veut (aucune trace d'une référence en sortie)."""
    m, lignes = ctx.manifeste, []
    references = [
        (cle, valeur)
        for cle, valeur in (m.reglages if m else {}).items()
        if secrets_reglages.est_reference(valeur)
    ]
    if references and not ctx.tiree_d_un_releve:
        lignes.append(
            f"{len(references)} référence(s) ${{VAR}} au manifeste : leurs variables sont à poser "
            f"dans le .env de {ctx.nom_origine} avant la relève (noms au manifeste)"
        )
    for cle, valeur in references if ctx.tiree_d_un_releve else []:
        lignes.append(
            f"{valeur[2:-1]} : à poser dans le .env de {ctx.nom_origine} avant sa relève à blanc "
            f"(B1 pour default ; référence de {cle}) ; le clone d'essai reçoit le .env (F-B3) ; "
            "la valeur n'est écrite nulle part"
        )
    lignes += cles_hermes.gestes_environnement(
        ctx.empire, ctx.nom_origine, ctx.R.regles_secrets
    )
    return lignes or ["aucune variable à poser"]


def _details(point: str, ctx: Contexte) -> list[str]:
    m = ctx.manifeste
    if point == "memoire_retraits":
        return (
            [f"retrait demandé : {r}" for r in m.retraits]
            if m and m.retraits
            else ["aucun retrait demandé"]
        )
    if point == "rebranchements":
        return (
            list(m.rebranchements)
            if m and m.rebranchements
            else ["aucun rebranchement déclaré"]
        )
    if point == "variables_env":
        return _variables(ctx)
    if point == "gestes_manifeste":
        return list(m.gestes) if m and m.gestes else ["aucun geste déclaré"]
    if point == "essai_routines":
        return [
            f"hermes -p {ctx.profil} cron run {j.get('id')}   # {j.get('name') or ''}"
            for j in _actives(ctx)
        ] or ["aucune routine active"]
    if point == "observation" and ctx.etat.get("reprise_le"):
        fin = dt.datetime.fromisoformat(ctx.etat["reprise_le"]) + ctx.R.observation
        return [
            f"jusqu'au {fin.isoformat(timespec='minutes')}, puis : empire releve cloturer {ctx.profil} --executer"
        ]
    return []


def gestes(commande: str, ctx: Contexte) -> list[str]:
    lignes: list[str] = []
    for etape in charger_liste():
        if etape.commande != commande:
            continue
        for p in etape.points:
            if p.fait_par == "pilote":
                lignes.append(f"  [ ] {p.texte}")
                lignes += [f"        {x}" for x in _details(p.id, ctx)]
    return (["Gestes du pilote :"] + lignes) if lignes else []
