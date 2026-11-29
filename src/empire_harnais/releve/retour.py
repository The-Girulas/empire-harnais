"""Les opérations de `defaire` (étape 5, le retour arrière) et de `cloturer` (étape 6).

Le retour arrière : chaque fichier suivi reprend ses octets du commit d'avant (et le mode
relevé dans l'empreinte d'avant), les fichiers ajoutés partent, les dossiers laissés vides
aussi ; les routines reviennent comme avant sous le verrou de Hermes (routines.py) ; puis
l'empreinte du profil est comparée, octet pour octet, à celle d'avant.

Une relève arrêtée avant l'étape 3 n'a rien écrit dans le profil : son retour n'est qu'un
constat d'empreinte (op_constat), sans écriture ni redémarrage.

Ajouts de J2 (A7). Avant le retour git, chaque épingle posée part (`curator unpin`) et chaque
skill rendu retourne à l'archive (`curator archive`) : `skills/.archive/` n'est pas suivi par git,
qui sinon retirerait le skill rendu sans le remettre. Un dossier `cron/` né pendant la relève (un
clone n'en a pas, F-B3) part avec ce que Hermes y réécrit seul. Les copies de la config retirées
à l'étape 3 (A7-7 (c)) ne reviennent pas : la comparaison les explique. Sur l'essai, l'étape 6
suit le retour sans attendre l'observation, et la relève réelle qui joint sa preuve ne supprime
plus rien (règle : « retiré à la fin du bloc »).
"""

from __future__ import annotations

import datetime as dt
import fnmatch
import os
from pathlib import Path

from empire_harnais import chemins

from empire_harnais.releve.dossier import maintenant
from empire_harnais.releve.empreinte import Ecart, comparer
from empire_harnais.releve.etapes import point_de_retour, redemarrage
from empire_harnais.releve.operations import (
    empreinte_profil,
    Contexte,
    Echec,
    Operation,
    actions_de,
    ecriture,
    juge,
    juger_ecriture,
    lancer_hermes,
    prejuger,
    titre_hermes,
)
from empire_harnais.releve.routines import remettre_comme_avant

JOBS = "cron/jobs.json"
REPONSE_3 = "règle : « retiré à la fin du bloc »"


def _modes(ctx: Contexte) -> dict[str, int]:
    avant = ctx.dossier.lire_json("empreinte-avant.json") or {"fichiers": {}}
    return {c: int(f["mode"], 8) for c, f in avant["fichiers"].items() if "mode" in f}


def _curateur(ctx: Contexte, action: str, nom: str) -> Operation:
    argv = ["-p", ctx.profil, "curator", action, nom]
    return Operation(
        5,
        "restaurer_commit",
        titre_hermes(argv),
        actions_de(ctx, argv),
        lambda: lancer_hermes(ctx, argv),
    )


def op_skills_comme_avant(ctx: Contexte) -> list[Operation]:
    """A7-4 : `curator unpin` pour chaque épingle posée, `curator archive` pour chaque skill rendu,
    tels que l'étape 3 les a faits (etat.json)."""
    ops = [_curateur(ctx, "unpin", n) for n in ctx.etat.get("skills_epingles", [])]
    return ops + [
        _curateur(ctx, "archive", n) for n in ctx.etat.get("skills_restaures", [])
    ]


def op_restaurer_commit(ctx: Contexte) -> list[Operation]:
    pdr = point_de_retour(ctx)
    plan = pdr.plan_restauration(ctx.etat["commit_avant"], exclus=(JOBS,))
    chemins = [*plan.a_ecrire, *plan.a_retirer]
    ecritures = tuple(ecriture(ctx.dossier_profil / c) for c in chemins)

    def faire() -> str:
        pdr.commit(f"relève de {ctx.profil} : état avant le retour arrière")
        neuf = pdr.plan_restauration(ctx.etat["commit_avant"], exclus=(JOBS,))
        # Tout ou rien, puis chaque écriture (fichier, mkdir, rmdir) rejugée juste avant.
        prejuger(
            ctx, [ctx.dossier_profil / c for c in [*neuf.a_ecrire, *neuf.a_retirer]]
        )
        pdr.restaurer(neuf, _modes(ctx), juger=juge(ctx))
        avant = ctx.dossier.lire_json("empreinte-avant.json") or {"dossiers": []}
        vides = pdr.retirer_dossiers_neufs(avant["dossiers"], juger=juge(ctx))
        return f"{len(neuf.a_ecrire)} repris, {len(neuf.a_retirer)} retirés, {len(vides)} dossier(s) vide(s) retiré(s)"

    titre = f"git : retour au commit d'avant ({len(plan.a_ecrire)} à reprendre, {len(plan.a_retirer)} à retirer)"
    return [
        *op_skills_comme_avant(ctx),
        Operation(5, "restaurer_commit", titre, ecritures, faire),
    ]


def _cron_ne_de_la_releve(ctx: Contexte) -> list[str]:
    """`cron/` n'existait pas avant la relève : ce que Hermes y réécrit seul
    (`releve.reecrits_par_hermes`, dont le verrou `cron/.jobs.lock`) part, puis les dossiers
    vides ; chaque retrait jugé. Le reste y demeure, et la comparaison le dira."""
    avant = ctx.dossier.lire_json("empreinte-avant.json") or {"dossiers": []}
    base = ctx.dossier_profil / "cron"
    if "cron" in avant.get("dossiers", []) or not base.is_dir() or base.is_symlink():
        return []
    retires: list[str] = []
    for chemin, _sous, noms in sorted(os.walk(base), key=lambda x: -len(x[0])):
        for nom in noms:
            plein = Path(chemin) / nom
            rel = plein.relative_to(ctx.dossier_profil).as_posix()
            if any(fnmatch.fnmatchcase(rel, m) for m in ctx.R.reecrits):
                juger_ecriture(ctx, plein)
                plein.unlink()
                retires.append(rel)
        if not os.listdir(chemin):
            juger_ecriture(ctx, Path(chemin))
            os.rmdir(chemin)
            retires.append(
                Path(chemin).relative_to(ctx.dossier_profil).as_posix() + "/"
            )
    return retires


def op_routines_comme_avant(ctx: Contexte) -> list[Operation]:
    chemin = ctx.dossier_profil / JOBS

    def faire() -> str:
        present = ctx.etat.get("routines_avant", {}).get("present", False)
        octets = (ctx.dossier / "jobs-avant.json").read_bytes() if present else None
        juger_ecriture(ctx, chemin)
        identique, retirees = remettre_comme_avant(
            chemin, octets, ctx.R.verrou_routines_s
        )
        ctx.etat["routines_retour_identique"] = identique
        ne = _cron_ne_de_la_releve(ctx) if not present else []
        suite = f" ; cron/ né de la relève retiré ({len(ne)})" if ne else ""
        if identique:
            return (
                f"octets d'avant ; retirées : {', '.join(retirees) or 'aucune'}{suite}"
            )
        return "fusion : définitions et pauses d'avant, avancement et réclamations gardés pour celles qui ont tourné ou tournent"

    titre = f"routines remises comme avant, sous le verrou de Hermes ({JOBS})"
    return [Operation(5, "routines_comme_avant", titre, (ecriture(chemin),), faire)]


def mise_a_jour_commencee(ctx: Contexte) -> bool:
    """L'étape 3, premier point d'écriture dans le profil, ne commence qu'après l'empreinte
    d'avant, elle-même écrite après le commit d'avant noté sur le disque (op_empreinte_avant).
    Sans empreinte d'avant, la relève n'a rien écrit dans le profil."""
    return (ctx.dossier / "empreinte-avant.json").is_file()


def op_constat(ctx: Contexte) -> list[Operation]:
    """Le retour d'une relève arrêtée avant l'étape 3 : rien à remettre, un constat d'empreinte.
    Ni fichier, ni routine, ni redémarrage : seul le dossier de la relève est écrit."""

    def faire() -> str:
        e = empreinte_profil(ctx)
        ecarts: list[str] = []
        if ctx.etat.get(
            "commit_avant"
        ):  # lu sans rien écrire dans le dépôt (index temporaire)
            plan = point_de_retour(ctx).plan_restauration(ctx.etat["commit_avant"])
            ecarts = sorted([*plan.a_ecrire, *plan.a_retirer])
        ctx.dossier.ecrire_json("constat.json", {
            "constat": "relève arrêtée avant l'étape 3 : rien n'a été écrit dans le profil",
            "fichiers": len(e["fichiers"]), "ecarts_au_commit_d_avant": ecarts, "empreinte": e,
        })  # fmt: skip
        ctx.etat["ecarts"] = [f"{c} : modifie (hors_releve)" for c in ecarts]
        return f"rien à remettre ; constat : {len(e['fichiers'])} fichiers, {len(ecarts)} écart(s) au commit d'avant"

    titre = "constat : la relève s'est arrêtée avant l'étape 3, rien n'a été écrit dans le profil"
    ecrit = (ecriture(ctx.dossier / "constat.json"),)
    return [Operation(5, "identite", titre, ecrit, faire)]


def op_redemarrage_retour(ctx: Contexte) -> list[Operation]:
    return [redemarrage(ctx, 5, "redemarrage_retour")]


def _expliques(ctx: Contexte, ecarts: list[Ecart]) -> tuple[list[Ecart], list[dict]]:
    """(écarts restants, écarts expliqués avec leur raison)."""
    copies = set(ctx.etat.get("copies_retirees", []))
    routines = not ctx.etat.get("routines_retour_identique", True)
    restants, expliques = [], []
    for e in ecarts:
        if routines and e.chemin == JOBS:
            raison = "routines qui ont tourné : avancement gardé"
        elif e.chemin in copies and e.nature == "retire":
            raison = "copie de la config retirée par la relève (A7-7), jamais remise"
        else:
            restants.append(e)
            continue
        expliques.append({**e.__dict__, "raison": raison})
    return restants, expliques


def op_identite(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        avant = ctx.dossier.lire_json("empreinte-avant.json")
        if avant is None:
            raise Echec(
                "aucune empreinte d'avant : la relève s'est arrêtée avant de la prendre"
            )
        apres = empreinte_profil(ctx)
        suivis = ctx.R.suivis + tuple(ctx.etat.get("fichiers", ()))
        regle = chemins.regle(ctx.dossier_profil)
        ecarts, expliques = _expliques(
            ctx, comparer(avant, apres, ctx.R.reecrits, suivis, regle=regle)
        )
        ctx.dossier.ecrire_json("comparaison.json", {
            "ecarts": [e.__dict__ for e in ecarts], "expliques": expliques,
            "reecrits_par_hermes": list(ctx.R.reecrits),
        })  # fmt: skip
        ctx.etat["ecarts"] = [e.ligne() for e in ecarts]
        de_la_releve = [e.ligne() for e in ecarts if e.domaine == "releve"]
        if de_la_releve:
            raise Echec(
                "le retour n'a pas rendu l'état d'avant : " + " ; ".join(de_la_releve)
            )
        if ecarts:
            return (
                f"{len(ecarts)} écart(s) hors de la relève (vie du profil, non défaite)"
            )
        return "identique octet pour octet (hors fichiers que Hermes réécrit seul)"

    ecrit = (ecriture(ctx.dossier / "comparaison.json"),)
    return [Operation(5, "identite", "comparaison à l'empreinte d'avant", ecrit, faire)]


def op_delai_observation(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        reprise = ctx.etat.get("reprise_le")
        if not reprise:
            raise Echec("aucune reprise notée : la relève n'est pas allée au bout")
        fin = dt.datetime.fromisoformat(reprise) + ctx.R.observation
        if dt.datetime.now().astimezone() < fin:
            raise Echec(
                f"observation en cours jusqu'au {fin.isoformat(timespec='seconds')} "
                f"(controle.observation.apres_releve.duree = {ctx.R.observation_texte})"
            )
        return f"écoulée depuis {fin.isoformat(timespec='seconds')}"

    return [
        Operation(
            6,
            "delai_observation",
            "durée d'observation écoulée",
            faire=faire,
            prealable=True,
        )
    ]


def op_suppression_essai(ctx: Contexte) -> list[Operation]:
    """Étape 6. Sur l'essai (A7-8 (b)), le profil d'essai lui-même, juste après son retour. Pour la
    relève réelle qui a joint la preuve de sa relève à blanc, rien : l'essai est déjà parti."""
    if not ctx.essai and ctx.etat.get("releve_a_blanc"):
        essai = ctx.R.profil_essai(ctx.profil)
        titre = (
            f"profil d'essai {essai} : parti à la fin de sa relève à blanc, rien à supprimer "
            f"({REPONSE_3})"
        )
        return [
            Operation(6, "suppression_essai", titre, faire=lambda: "rien à supprimer")
        ]
    essai = ctx.profil if ctx.essai else ctx.R.profil_essai(ctx.profil)
    argv = ["profile", "delete", essai, "-y"]

    def faire() -> str:
        if not ctx.R.dossier_profil(essai).is_dir():
            return f"{essai} déjà absent"
        lancer_hermes(ctx, argv)
        ctx.etat["cloture_le"] = maintenant()
        return f"{essai} supprimé"

    return [
        Operation(
            6, "suppression_essai", titre_hermes(argv), actions_de(ctx, argv), faire
        )
    ]
