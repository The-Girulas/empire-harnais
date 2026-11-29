"""La procédure de relève : `preparer`, `appliquer`, `defaire`, `cloturer` (la spécification J1 § 2).

À blanc par défaut : sans `executer=True`, rien n'est écrit, ni dans Hermes ni dans le dossier
de la relève ; la commande dit ce qu'elle ferait et ce que le garde en pense. Pour de bon :
chaque écriture passe par le garde (A4) avec l'autorisation de la relève ; sans elle, la
commande refuse avant de rien toucher.

Depuis J2 (A7) : `releve=` donne le relevé neuf dont le manifeste porte l'empreinte (A7-2) ;
`essai=True` joue la relève de <profil> sur <profil><profils.suffixe_essai>, dans le dossier de
relève de l'essai, sans copie du manifeste (A7-8) ; son `defaire` finit par l'étape 6, la
suppression de l'essai, sans attendre l'observation.

Depuis B1 (M8) : `preparer` prend `interpreteur_routines=` et `dossier_routines=`, jugés avant
toute écriture et posés au plan ; `appliquer` les relit du plan (interpreteur.py).

Depuis J3 (paquet C1) : `appliquer` rejoue les refus du juge du goal mode et des livraisons sur
une plateforme coupée (preparation.refus_rejoues) ; `appliquer_bloc` joue plusieurs relèves dans
un même bloc, jugées toutes avant la première écriture, arrêtées au premier échec avec le retour
du seul profil en échec.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from empire_harnais import chemins
from empire_harnais.releve import etapes, interpreteur, preparation, retour
from empire_harnais.releve.gestes import gestes
from empire_harnais.releve.dossier import PHASES_EN_COURS, DossierReleve, maintenant
from empire_harnais.releve.liste import charger_liste, en_texte
from empire_harnais.releve.manifeste import (
    ManifesteInvalide,
    lire_manifeste,
    verifier_decisions,
)
from empire_harnais.releve.operations import (
    Contexte,
    Resultat,
    cibles_requises,
    consigner,
    jouer,
    juger,
    lignes_journal,
    lignes_plan,
    verifier_prealables,
)
from empire_harnais.garde.regles import verifier
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.releve.operations import ecriture
from empire_harnais.releve.reglages import construire
from empire_harnais.releve.routines import lire_jobs

# Un point « harnais » de la liste cochée -> ses opérations (liste.yaml).
OPERATIONS = {
    "autorisation": etapes.op_autorisation, "examen_entree": etapes.op_examen_entree,
    "demonstration": etapes.op_demonstration, "profil_essai": etapes.op_profil_essai,
    "sauvegarde": etapes.op_sauvegarde, "routines_avant": etapes.op_routines_avant,
    "commit_avant": etapes.op_commit_avant, "empreinte_avant": etapes.op_empreinte_avant,
    "fichiers": etapes.op_fichiers, "reglages": etapes.op_reglages,
    "description": etapes.op_description, "routines": etapes.op_routines,
    "memoire": etapes.op_memoire, "commit_apres": etapes.op_commit_apres,
    "redemarrage": etapes.op_redemarrage, "routines_reprises": etapes.op_routines_reprises,
    "restaurer_commit": retour.op_restaurer_commit,
    "routines_comme_avant": retour.op_routines_comme_avant,
    "redemarrage_retour": retour.op_redemarrage_retour, "identite": retour.op_identite,
    "delai_observation": retour.op_delai_observation,
    "suppression_essai": retour.op_suppression_essai,
}  # fmt: skip
# Ce que la préparation calcule et que les commandes suivantes relisent dans etat.json.
_CALCULES = ("rendus", "epingles", "releve_a_blanc")


class ErreurUsage(ValueError):
    """Code 2 : la commande ne peut même pas commencer."""


def _contexte(
    profil: str, reglages: dict, action: str, essai: bool = False, **kw
) -> Contexte:
    R = construire(reglages)
    nom = profil.strip().lower()
    if chemins.sous(R.dossier, R.racine, si_doute=True):  # volume réel (V2)
        raise ErreurUsage(
            f"releve.dossier ({R.dossier}) doit vivre hors de chemins.hermes ({R.racine})"
        )
    cible = R.profil_essai(nom) if essai else nom
    dossier = DossierReleve(R.dossier_releve(cible))
    ctx = Contexte(cible, R, dossier, action, origine=nom, empire=reglages, **kw)
    ctx.etat = ctx.dossier.etat() or {}
    return ctx


def _operations(ctx: Contexte, commande: str) -> list:
    ops = []
    for etape in charger_liste():
        if etape.commande != commande:
            continue
        for point in etape.points:
            if point.fait_par == "harnais":
                ops += OPERATIONS[point.id](ctx)
    return ops


def _lire_source(ctx: Contexte, source: Path) -> list[str]:
    """Charge le manifeste dans le contexte ; rend les manques. Les décisions de routines se
    jugent sur le profil relevé (sur l'essai aussi : un clone n'a pas de routines, F-B3)."""
    try:
        ctx.manifeste = lire_manifeste(
            source,
            ctx.R.secrets,
            destination=ctx.dossier_profil,
            conditions=not ctx.essai,
            regles=ctx.R.regles_secrets,
        )
    except ManifesteInvalide as e:
        return e.lignes
    manques = []
    if ctx.manifeste.profil != ctx.nom_origine:
        manques.append(
            f"profil : le manifeste vise {ctx.manifeste.profil}, pas {ctx.nom_origine}"
        )
    ids = [
        j.get("id") for j in lire_jobs(ctx.dossier_origine / "cron" / "jobs.json")[1]
    ]
    return manques + verifier_decisions(ctx.manifeste, ids)


def _controles(ctx: Contexte, ops: list) -> list[str]:
    manques = (
        []
        if ctx.dossier_profil.is_dir()
        else [f"profil {ctx.profil} introuvable ({ctx.dossier_profil})"]
    )
    manques += verifier_prealables(ops)
    imbriques = etapes.point_de_retour(ctx).depots_imbriques()
    profil = ctx.dossier_profil
    for f in ctx.manifeste.fichiers:
        manques += [f"fichiers : {f} tombe dans le dépôt imbriqué {i}, que git ne suit pas"
                    for i in imbriques
                    if chemins.sous(profil / f.rstrip("/"), profil / i, si_doute=True)]  # fmt: skip
    return manques


def preparer(
    profil: str,
    source: str | Path,
    reglages: dict,
    executer: bool = False,
    releve: str | Path | None = None,
    essai: bool = False,
    interpreteur_routines: str | None = None,
    dossier_routines: str | None = None,
) -> Resultat:
    ctx = _contexte(profil, reglages, "preparer", essai=essai, executer=executer)
    source = Path(source).expanduser().resolve()
    if not (source / "releve.yaml").is_file():
        return Resultat(
            2, [f"aucune mise à jour préparée : {source}/releve.yaml introuvable"]
        )
    # M8-2 : les deux valeurs se jugent avant toute écriture ; une refusée, rien n'est écrit.
    refus_valeurs = interpreteur.juger(interpreteur_routines, dossier_routines)
    if refus_valeurs:
        return Resultat(1, refus_valeurs)
    ctx.champs_routines = interpreteur.champs(interpreteur_routines, dossier_routines)
    if ctx.etat.get("phase") in PHASES_EN_COURS:
        return Resultat(
            1,
            [
                f"une relève de {ctx.profil} est {ctx.etat['phase']} : la défaire ou la clôturer d'abord"
            ],
        )
    ctx.etat = {}  # une relève neuve : rien de la précédente n'entre dans son plan
    manques = _lire_source(ctx, source)
    if ctx.manifeste is None:
        return Resultat(1, manques)
    refus_j2, infos = preparation.controler(ctx, releve)
    manques += refus_j2
    ops = _operations(ctx, "appliquer")
    manques += _controles(ctx, ops)  # tous les manques d'un coup, pas le premier seul
    cibles, refus = cibles_requises(ops, ctx)
    if manques or refus:
        return Resultat(1, manques + refus)
    donnees = {"profil": ctx.profil, "source": str(source), "cibles_requises": cibles,
               "empreinte_source": ctx.manifeste.empreinte_source}  # fmt: skip
    if ctx.essai:
        donnees["origine"] = ctx.nom_origine
    # M8-2 : les valeurs admises, au plan et en --json ; appliquer les relit du plan.
    donnees.update(interpreteur.au_plan(ctx.champs_routines))
    routines_py = interpreteur.lignes(
        ctx.manifeste.routines, ctx.champs_routines, ctx.essai
    )
    lignes = [f"Relève de {ctx.profil} : plan ({'pour de bon' if executer else 'à blanc'})",
              f"Cibles que l'autorisation de la relève doit ouvrir : {', '.join(cibles) or 'aucune'}",
              *lignes_plan(ops), *routines_py, *infos, en_texte(charger_liste())]  # fmt: skip
    if not executer:
        return Resultat(
            0,
            lignes
            + [
                f"à blanc : rien n'est écrit ; --executer pose le plan dans {ctx.dossier.chemin}"
            ],
            donnees,
        )
    action = ecriture(ctx.dossier.chemin)
    verdict = verifier(
        action, ctx.R.garde
    )  # le dossier aussi, noté au journal du garde
    consigner(ctx, action, verdict)
    if not verdict.accepte:
        return Resultat(
            1,
            [
                f"dossier de relève refusé par le garde ({ctx.dossier.chemin}) :",
                *verdict.lignes(),
            ],
        )
    if ctx.dossier.existe():
        lignes.append(f"relève précédente archivée : {ctx.dossier.archiver()}")
    ctx.dossier.creer()
    ctx.dossier.ecrire_plan({**donnees, "prepare_le": maintenant()})
    calcules = {k: ctx.etat[k] for k in _CALCULES if k in ctx.etat}
    ctx.dossier.ecrire_etat({"profil": ctx.profil, "phase": "preparee", "prepare_le": maintenant(),
                             "fichiers": list(ctx.manifeste.fichiers), "coches": [],
                             **calcules})  # fmt: skip
    _modele_autorisation(ctx, cibles)
    return Resultat(0, lignes + [f"plan posé dans {ctx.dossier.chemin}"], donnees)


def _modele_autorisation(ctx: Contexte, cibles: list[str]) -> None:
    modele = {"fiche": f"C3-{maintenant()[:10]}-releve-{ctx.profil}", "cibles": cibles,
              "echeance": "à fixer par le Monarque", "motif": f"relève de {ctx.profil}"}  # fmt: skip
    entete = ("# Autorisation de la relève, à déposer par le Monarque (jamais par l'agent gardé) dans\n"
              f"# {ctx.R.garde.dossier_autorisations}, échéance fixée (garde/autorisations.py).\n")  # fmt: skip
    (ctx.dossier / "autorisation-modele.yaml").write_text(
        entete + yaml.safe_dump(modele, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def _refus(ctx: Contexte, ops: list) -> list[str]:
    manques = verifier_prealables(ops)
    refus = juger(ops, ctx)
    if refus:
        cibles, _ = cibles_requises(ops, ctx)
        refus.append(
            f"Cibles requises : {', '.join(cibles)} ; modèle : {ctx.dossier / 'autorisation-modele.yaml'}"
        )
    return manques + refus


def _conclure(
    ctx: Contexte, ops: list, phase_ok: str, phase_ko: str | None
) -> Resultat:
    """Joue les opérations pour de bon, coche la liste, note la phase."""
    faites, echec = jouer(ctx, ops)
    coches = set(ctx.etat.get("coches", []))
    coches |= {x["point"] for x in faites if x["statut"] in ("fait", "verifie")}
    ctx.etat["coches"] = sorted(coches)
    # Un témoin (commande écrite, non jouée) n'est pas un point fait : il se marque à part.
    temoins = set(ctx.etat.get("temoins", [])) | {
        x["point"] for x in faites if x["statut"] == "temoin"
    }
    ctx.etat["temoins"] = sorted(temoins)
    titre = f"Relève de {ctx.profil} : {ctx.action} (pour de bon)"
    lignes = [titre, *lignes_journal(faites)]
    if echec:
        if phase_ko:
            ctx.etat["phase"] = phase_ko
        ctx.dossier.ecrire_etat(ctx.etat)
        return Resultat(1, lignes + [f"Arrêt : {echec}", _suite(ctx)])
    ctx.etat["phase"] = phase_ok
    ctx.etat[f"{ctx.action}_le"] = maintenant()
    ctx.dossier.ecrire_etat(ctx.etat)
    return Resultat(
        0, lignes + gestes(ctx.action, ctx), {"etat": ctx.etat, "journal": faites}
    )


def _option_essai(ctx: Contexte) -> str:
    return " --essai" if ctx.essai else ""


def _suite(ctx: Contexte) -> str:
    """Ce qu'il faut faire après un arrêt."""
    commande = f"empire releve defaire {ctx.nom_origine}{_option_essai(ctx)} --executer"
    if ctx.action == "appliquer" and not retour.mise_a_jour_commencee(ctx):
        return (f"Rien n'a été écrit dans le profil (arrêt avant l'étape 3). Pour clore cette "
                f"relève : {commande}, puis la préparer de nouveau.")  # fmt: skip
    return f"Pour revenir à l'état d'avant : {commande}"


def appliquer(
    profil: str,
    reglages: dict,
    executer: bool = False,
    redemarrer: bool = True,
    essai: bool = False,
) -> Resultat:
    ctx = _contexte(
        profil,
        reglages,
        "appliquer",
        essai=essai,
        executer=executer,
        redemarrer=redemarrer,
    )
    plan = ctx.dossier.plan()
    if ctx.etat.get("phase") != "preparee" or plan is None:
        return Resultat(1, [f"aucune relève préparée pour {ctx.profil} (phase : {ctx.etat.get('phase', 'aucune')}) : "
                            f"empire releve preparer {ctx.nom_origine}{_option_essai(ctx)} --source <dossier> --executer"])  # fmt: skip
    manques = _lire_source(ctx, Path(plan["source"]))
    if not manques and ctx.manifeste.empreinte_source != plan["empreinte_source"]:
        manques.append(
            "la source a changé depuis la préparation : relancer empire releve preparer"
        )
    if not manques:  # C1 (J3) : le juge et les livraisons, rejugés avant toute écriture
        manques += preparation.refus_rejoues(ctx)
    if manques:
        return Resultat(1, manques)
    # M8-4 : appliquer ne prend pas les options ; il rejoue les valeurs du plan.
    ctx.champs_routines = interpreteur.du_plan(plan)
    ops = _operations(ctx, "appliquer")
    refus = _refus(ctx, ops)
    if refus:
        return Resultat(1, [f"Relève de {ctx.profil} refusée :", *refus])
    if not executer:
        return Resultat(0, [f"Relève de {ctx.profil} : appliquer (à blanc, rien n'est fait)",
                            *lignes_plan(ops), *gestes("appliquer", ctx)])  # fmt: skip
    ctx.etat["phase"] = "interrompue"  # tant que la relève n'est pas allée au bout
    ctx.dossier.ecrire_etat(ctx.etat)
    return _conclure(ctx, ops, "appliquee", "interrompue")


def defaire(
    profil: str,
    reglages: dict,
    executer: bool = False,
    redemarrer: bool = True,
    essai: bool = False,
) -> Resultat:
    ctx = _contexte(
        profil,
        reglages,
        "defaire",
        essai=essai,
        executer=executer,
        redemarrer=redemarrer,
    )
    phase = ctx.etat.get("phase")
    # Arrêtée avant l'étape 3 : rien n'a été écrit dans le profil, le retour n'est qu'un constat.
    sans_ecriture = phase == "interrompue" and not retour.mise_a_jour_commencee(ctx)
    if phase not in PHASES_EN_COURS:
        return Resultat(1, [f"rien à défaire : aucune relève appliquée pour {ctx.profil} "
                            f"(phase : {phase or 'aucune'})"])  # fmt: skip
    if not (sans_ecriture or ctx.etat.get("commit_avant")):
        return Resultat(1, [f"retour impossible : aucun commit d'avant noté pour {ctx.profil} "
                            f"(voir {ctx.dossier / 'depot.git'})"])  # fmt: skip
    ops = retour.op_constat(ctx) if sans_ecriture else _operations(ctx, "defaire")
    if ctx.essai and not sans_ecriture:
        # A7-8 (b) : l'essai part juste après son retour, sans attendre l'observation.
        ops += retour.op_suppression_essai(ctx)
    refus = _refus(ctx, ops)
    if refus:
        return Resultat(1, [f"Retour arrière de {ctx.profil} refusé :", *refus])
    if not executer:
        return Resultat(
            0,
            [
                f"Relève de {ctx.profil} : defaire (à blanc, rien n'est fait)",
                *lignes_plan(ops),
            ],
        )
    r = _conclure(ctx, ops, "defaite", None)
    donnees = {**r.donnees, "ecarts": ctx.etat.get("ecarts", [])}
    return Resultat(r.code, r.lignes, donnees)


def cloturer(profil: str, reglages: dict, executer: bool = False) -> Resultat:
    ctx = _contexte(profil, reglages, "cloturer", executer=executer)
    if ctx.etat.get("phase") != "appliquee":
        return Resultat(
            1,
            [
                f"rien à clôturer : la relève de {ctx.profil} est {ctx.etat.get('phase', 'absente')}"
            ],
        )
    ops = _operations(ctx, "cloturer")
    refus = _refus(ctx, ops)
    if refus:
        return Resultat(1, [f"Clôture de {ctx.profil} refusée :", *refus])
    if not executer:
        return Resultat(
            0,
            [
                f"Relève de {ctx.profil} : cloturer (à blanc, rien n'est fait)",
                *lignes_plan(ops),
            ],
        )
    return _conclure(ctx, ops, "cloturee", None)


def etat_liste(profil: str, reglages: dict) -> Resultat:
    """La liste cochée de la relève en cours (ou vierge)."""
    ctx = _contexte(profil, reglages, "liste")
    phase = ctx.etat.get("phase", "aucune relève")
    texte = en_texte(
        charger_liste(), ctx.etat.get("coches", []), ctx.etat.get("temoins", [])
    )
    donnees: dict[str, Any] = {"phase": phase, "coches": ctx.etat.get("coches", [])}
    return Resultat(0, [f"Relève de {ctx.profil} : {phase}", texte], donnees)


# ---------------------------------------------------------------- C1 (J3) : le bloc


def _noms_du_bloc(profils: list[str]) -> list[str]:
    """Les profils du bloc, dans l'ordre, au nom canonique ; ErreurUsage si la liste est vide, si
    un nom est vide ou nommé deux fois."""
    noms = [normaliser_profil(p) for p in profils]
    if not noms:
        raise ErreurUsage("bloc : aucun profil nommé")
    if any(not n for n in noms):
        raise ErreurUsage("bloc : un nom de profil est vide")
    doubles = sorted({n for n in noms if noms.count(n) > 1})
    if doubles:
        raise ErreurUsage(f"bloc : profil nommé deux fois : {', '.join(doubles)}")
    return noms


def _phase(profil: str, reglages: dict) -> str | None:
    dossier = DossierReleve(construire(reglages).dossier_releve(profil))
    return (dossier.etat() or {}).get("phase")


def _entrees(noms: list[str], reglages: dict) -> list[dict[str, Any]]:
    return [{"profil": n, "phase": _phase(n, reglages)} for n in noms]


def _retour_du_seul(nom: str, reglages: dict, redemarrer: bool) -> list[str]:
    """Le profil en échec, défait comme par `defaire --executer` ; rien à défaire s'il a été
    refusé avant d'écrire (phase `preparee`)."""
    if _phase(nom, reglages) not in PHASES_EN_COURS:
        return [
            f"La relève de {nom} a été refusée avant toute écriture dans son profil : rien "
            "à défaire"
        ]
    r = defaire(nom, reglages, executer=True, redemarrer=redemarrer)
    if r.code != 0:
        return [
            *r.lignes,
            f"Le retour de {nom} a échoué : empire releve defaire {nom} --executer, à reprendre",
        ]
    return [*r.lignes, f"La relève de {nom} est défaite : son état d'avant est rendu"]


def appliquer_bloc(
    profils: list[str],
    reglages: dict,
    executer: bool = False,
    redemarrer: bool = True,
) -> Resultat:
    """Plusieurs relèves dans un même bloc (C1-6, J3 ; [source privée]).

    Avant toute écriture, chaque relève est jugée comme `appliquer` la juge (préparée, source
    inchangée, garde, refus de C1) : un seul refus, et rien n'est écrit pour aucun profil. Puis les
    relèves se jouent une à une, dans l'ordre des arguments. Au premier échec, arrêt : le profil
    en échec est défait comme par `defaire --executer`, avec le même redémarrage ou le même
    témoin ; les profils déjà relevés le restent, les suivants ne sont pas touchés. À blanc,
    aucune commande Hermes. `donnees["profils"]` : une entrée par profil, dans l'ordre du bloc."""
    noms = _noms_du_bloc(profils)
    lignes = [f"Bloc de relèves, dans l'ordre : {', '.join(noms)}"]
    refuses: list[str] = []
    for nom in noms:
        r = appliquer(nom, reglages, executer=False, redemarrer=redemarrer)
        if r.code != 0:
            refuses.append(nom)
            lignes += [f"Relève de {nom} refusée par le bloc :", *r.lignes]
        elif not executer:
            lignes += r.lignes
    if refuses:
        lignes.append(
            f"Bloc refusé avant toute écriture : {', '.join(refuses)} ; rien n'est écrit "
            "pour aucun profil"
        )
        return Resultat(1, lignes, {"profils": _entrees(noms, reglages)})
    if not executer:
        lignes.append(
            "à blanc : rien n'est fait ; --executer joue les relèves dans cet ordre"
        )
        return Resultat(0, lignes, {"profils": _entrees(noms, reglages)})
    for i, nom in enumerate(noms):
        r = appliquer(nom, reglages, executer=True, redemarrer=redemarrer)
        lignes += r.lignes
        if r.code == 0:
            continue
        lignes.append(
            f"Arrêt du bloc : la relève de {nom} a échoué ; retour de {nom} seul"
        )
        lignes += _retour_du_seul(nom, reglages, redemarrer)
        if noms[:i]:
            lignes.append(f"Relevés, et laissés tels : {', '.join(noms[:i])}")
        if noms[i + 1 :]:
            lignes.append(f"Non touchés : {', '.join(noms[i + 1 :])}")
        donnees = {"profils": _entrees(noms, reglages), "echec": nom}
        return Resultat(1, lignes, donnees)
    lignes.append(f"Bloc joué : {', '.join(noms)} relevés")
    return Resultat(0, lignes, {"profils": _entrees(noms, reglages)})
