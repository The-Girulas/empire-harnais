"""Les opérations de `appliquer` : conditions, point de retour, mise à jour, reprise (étapes 1 à 4).

Faits Hermes v0.22.5 :
- `hermes backup -o <dossier>` écrit `hermes-backup-<horodatage>.zip` de toute la racine ;
  `--keep 0` n'efface aucune archive plus ancienne (hermes_cli/subcommands/backup.py:23-35,
  hermes_cli/backup.py:550-568, 669-677) ;
- `hermes -p <profil> config set <a.b> <valeur>` écrit config.yaml, valeur convertie
  (bool, nombre, liste ou table YAML) (hermes_cli/config.py:3207-3241, 3398-3480) ; une clé
  sans point irait au .env selon sa forme (config.py:871-881, 3416-3436) : le manifeste la refuse ;
- `hermes profile describe <profil> --text` écrit profile.yaml (hermes_cli/profiles.py:959-972) ;
- `hermes -p <profil> cron create … --paused` crée une routine en pause d'une seule écriture
  (hermes_cli/subcommands/cron.py:91-93 ; cron/jobs.py:1886-1891) ;
- `hermes -p <profil> cron remove <id>` retire une routine (hermes_cli/subcommands/cron.py:168-170) ;
  `cron list` la liste, sans rien écrire au sens du garde (garde/hermes_argv.py, LECTURE_ACTIONS) ;
- `hermes -p <profil> curator restore|pin <skill>` rend un skill archivé, épingle un skill
  (hermes_cli/curator.py:647-662 ; F-B1) ;
- `hermes -p <profil> gateway restart` relit la configuration du profil servi par le
  multiplexeur (website/docs/user-guide/multi-profile-gateways.md:192-216).

Ajouts de J2 (A7). Sur le profil d'essai (`ctx.essai`, A7-8) : ni preuve d'examen, ni preuve de
démonstration, ni profil d'essai de l'essai ; les décisions sur les routines du profil relevé sont
« sans objet » (un clone ne reçoit aucune routine, F-B3) ; un ajout naît en pause et n'est jamais
repris. Pour un manifeste tiré d'un relevé (A7-2) : `cron list` aux étapes 2 et 4, sa sortie dans
le dossier de la relève (R49) ; les skills rendus et épinglés après la pose (A7-4). Pour `default` :
les copies de la config racine retirées après le dernier `config set`, jamais ouvertes (A7-7 (c)).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from empire_harnais import chemins
from empire_harnais.releve import (
    approbations,
    cles_hermes,
    interpreteur,
    juge_goal,
    terminal,
)
from empire_harnais.releve.depot_git import PointDeRetour
from empire_harnais.releve.dossier import maintenant
from empire_harnais.releve.empreinte import comparer, dans_les_suivis
from empire_harnais.releve.manifeste import CONDITION_A_BLANC
from empire_harnais.releve.operations import (
    empreinte_profil,
    Contexte,
    Echec,
    Operation,
    actions_de,
    ecriture,
    juger_ecriture,
    lancer_hermes,
    poser_fichier,
    titre_hermes,
)
from empire_harnais.releve.releve_neuf import (
    ReleveImpossible,
    copies,
    lire_config,
    reglages_plats,
)
from empire_harnais.releve.routines import argv_decision, argv_reprise, lire_jobs
from empire_harnais.releve.source import LienRefuse, fichiers, lire

PROFIL_RACINE = "default"


def point_de_retour(ctx: Contexte) -> PointDeRetour:
    fichiers = (
        ctx.manifeste.fichiers if ctx.manifeste else tuple(ctx.etat.get("fichiers", ()))
    )
    return PointDeRetour(
        ctx.dossier / "depot.git",
        ctx.dossier_profil,
        ctx.R.suivis + tuple(fichiers),
        ctx.R.delai_s,
        secrets=ctx.R.secrets,
    )


def _jobs(ctx: Contexte) -> Path:
    return ctx.dossier_profil / "cron" / "jobs.json"


def sans_objet(
    etape: int, point: str, titre: str, prealable: bool = False
) -> Operation:
    return Operation(
        etape, point, titre, faire=lambda: "sans objet", prealable=prealable
    )


def cron_list(ctx: Contexte, etape: int, point: str, nom: str) -> Operation:
    """`hermes -p <profil> cron list`, sa sortie gardée dans le dossier de la relève (R49)."""
    argv = ["-p", ctx.profil, "cron", "list"]
    cible = ctx.dossier / nom

    def faire() -> str:
        sortie = lancer_hermes(ctx, argv, toute=True)
        cible.write_text(sortie, encoding="utf-8")
        os.chmod(cible, 0o600)
        return f"sortie dans {nom} ({len(sortie.splitlines())} lignes)"

    ecritures = (*actions_de(ctx, argv), ecriture(cible))
    return Operation(etape, point, titre_hermes(argv), ecritures, faire)


# ---------------------------------------------------------------- étape 1 : les conditions


def op_autorisation(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        return "fiche : " + (", ".join(ctx.fiches) or "aucune écriture protégée")

    titre = "autorisation du garde sur chaque écriture"
    return [Operation(1, "autorisation", titre, faire=faire, prealable=True)]


def _preuve(nom: str):
    def construire(ctx: Contexte) -> list[Operation]:
        if ctx.essai:
            titre = (
                f"preuve {nom} : sans objet sur le profil d'essai {ctx.profil} (A7-8)"
            )
            return [sans_objet(1, nom, titre, prealable=True)]
        chemin = ctx.manifeste.conditions.get(nom) if ctx.manifeste else None

        def faire() -> str:
            if chemin is None or not chemin.is_file():
                raise Echec(f"conditions.{nom} : preuve introuvable ({chemin})")
            return str(chemin)

        return [Operation(1, nom, f"preuve : {chemin}", faire=faire, prealable=True)]

    return construire


op_examen_entree = _preuve("examen_entree")
op_demonstration = _preuve("demonstration")


def verifier_a_blanc(chemin: Path) -> str:
    """La preuve d'une relève à blanc appliquée, défaite et chronométrée : son journal.jsonl."""
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
        lignes = [json.loads(x) for x in texte.splitlines() if x.strip()]
    except (OSError, ValueError):
        raise Echec(
            f"conditions.{CONDITION_A_BLANC} : journal illisible ({chemin})"
        ) from None
    appliquee = any(x.get("action") == "appliquer" for x in lignes)
    defaite = any(
        x.get("action") == "defaire"
        and x.get("point") == "identite"
        and x.get("statut") == "fait"
        for x in lignes
    )
    chronometree = all(
        "duree_ms" in x for x in lignes if x.get("statut") in ("fait", "verifie")
    )
    if not (appliquee and defaite and chronometree):
        raise Echec(
            f"conditions.{CONDITION_A_BLANC} : le journal ne prouve pas une relève à blanc "
            f"appliquée, défaite et chronométrée ({chemin})"
        )
    return Path(chemin).name


def op_profil_essai(ctx: Contexte) -> list[Operation]:
    if ctx.essai:
        titre = (
            f"profil d'essai : sans objet, la relève se joue à blanc sur {ctx.profil}"
        )
        return [sans_objet(1, "profil_essai", titre, prealable=True)]
    essai = ctx.R.profil_essai(ctx.profil)
    preuve = ctx.manifeste.conditions.get(CONDITION_A_BLANC) if ctx.manifeste else None

    def faire() -> str:
        if ctx.R.dossier_profil(essai).is_dir():
            return essai
        if preuve is not None:
            return f"{essai} supprimé après sa relève à blanc ; preuve : {verifier_a_blanc(preuve)}"
        raise Echec(
            f"profil d'essai {essai} introuvable : la mise à jour s'éprouve d'abord sur lui "
            f"(la spécification J1 § 2), ou la preuve de sa relève à blanc défaite se joint "
            f"(conditions.{CONDITION_A_BLANC}, A7-8)"
        )

    titre = f"profil d'essai {essai}" + (
        f", ou la preuve de sa relève à blanc ({preuve.name})" if preuve else ""
    )
    return [Operation(1, "profil_essai", titre, faire=faire, prealable=True)]


# ---------------------------------------------------------------- étape 2 : le point de retour


def op_sauvegarde(ctx: Contexte) -> list[Operation]:
    dossier = ctx.dossier / "sauvegarde"
    argv = ["backup", "-o", str(dossier), "--keep", "0"]

    def faire() -> str:
        dossier.mkdir(exist_ok=True)
        os.chmod(dossier, 0o700)
        derniere = lancer_hermes(ctx, argv)
        archives = sorted(dossier.glob("hermes-backup-*.zip"))
        if not archives:
            raise Echec(f"aucune archive dans {dossier} ({derniere})")
        ctx.etat["sauvegarde"] = str(archives[-1])
        return archives[-1].name

    return [
        Operation(
            2,
            "sauvegarde",
            titre_hermes(argv),
            (*actions_de(ctx, argv), ecriture(dossier)),
            faire,
        )
    ]


def op_routines_avant(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        octets, jobs = lire_jobs(_jobs(ctx))
        if octets is not None:
            (ctx.dossier / "jobs-avant.json").write_bytes(octets)
        ctx.etat["routines_avant"] = {
            "present": octets is not None,
            "ids": [j.get("id") for j in jobs],
        }
        return f"{len(jobs)} routine(s)"

    ecrit = (ecriture(ctx.dossier / "jobs-avant.json"),)
    ops = [Operation(2, "routines_avant", f"relevé de {_jobs(ctx)}", ecrit, faire)]
    if ctx.tiree_d_un_releve:
        ops.append(cron_list(ctx, 2, "routines_avant", "cron-list-avant.txt"))
    return ops


def op_commit_avant(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        pdr = point_de_retour(ctx)
        pdr.initialiser()
        ctx.etat["commit_avant"] = pdr.commit(f"relève de {ctx.profil} : état d'avant")
        ctx.etat["imbriques"] = pdr.depots_imbriques()
        return ctx.etat["commit_avant"][:12]

    return [
        Operation(
            2,
            "commit_avant",
            "git (équivalent du dépôt de B2) : commit de l'état d'avant",
            (ecriture(ctx.dossier / "depot.git"),),
            faire,
        )
    ]


def op_empreinte_avant(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        e = empreinte_profil(ctx)
        # Le commit d'avant va sur le disque avant l'empreinte, dernier geste de l'étape 2 : une
        # relève tuée pendant l'étape 3 (premier point d'écriture dans le profil) se défait donc
        # toujours depuis lui, et une empreinte absente prouve que rien n'a été écrit.
        ctx.dossier.ecrire_etat(ctx.etat)
        ctx.dossier.ecrire_json("empreinte-avant.json", e)
        return f"{len(e['fichiers'])} fichiers"

    return [
        Operation(
            2,
            "empreinte_avant",
            f"empreinte de {ctx.dossier_profil}",
            (ecriture(ctx.dossier / "empreinte-avant.json"),),
            faire,
        )  # fmt: skip
    ]


# ---------------------------------------------------------------- étape 3 : la mise à jour


def _lien(entree: str, e: LienRefuse) -> Operation:
    """Un lien apparu dans la source après le contrôle du manifeste : un manque préalable."""

    def faire() -> str:
        raise Echec(f"fichiers : {e}")

    return Operation(3, "fichiers", f"pose {entree}", faire=faire, prealable=True)


def _curateur(ctx: Contexte, action: str, nom: str, note: str) -> Operation:
    argv = ["-p", ctx.profil, "curator", action, nom]

    def faire() -> str:
        sortie = lancer_hermes(ctx, argv)
        ctx.etat.setdefault(note, []).append(nom)
        return sortie

    return Operation(3, "fichiers", titre_hermes(argv), actions_de(ctx, argv), faire)


def op_skills(ctx: Contexte) -> list[Operation]:
    """A7-4 : après la pose, chaque skill rendu (`curator restore`), puis chaque skill de l'Empire
    posé (`curator pin`). Les listes sont calculées à la préparation (preparation.py)."""
    ops = [
        _curateur(ctx, "restore", nom, "skills_restaures")
        for nom in ctx.etat.get("rendus", [])
    ]
    return ops + [
        _curateur(ctx, "pin", nom, "skills_epingles")
        for nom in ctx.etat.get("epingles", [])
    ]


def op_fichiers(ctx: Contexte) -> list[Operation]:
    """La pose ne suit aucun lien de la source : ni pour lister, ni pour lire (source.py)."""
    ops, source = [], ctx.manifeste.source
    for entree in ctx.manifeste.fichiers:
        try:
            rels = fichiers(source, entree)
        except LienRefuse as e:
            ops.append(_lien(entree, e))
            continue

        def faire(rels=rels) -> str:
            for rel in rels:
                try:
                    octets, mode = lire(source, rel)
                except LienRefuse as e:
                    raise Echec(f"fichiers : {e}") from None
                poser_fichier(ctx, ctx.dossier_profil / rel, octets, mode)
            return f"{len(rels)} fichier(s)"

        ecritures = tuple(ecriture(ctx.dossier_profil / r) for r in rels)
        ops.append(Operation(3, "fichiers", f"pose {entree}", ecritures, faire))
    return ops + op_skills(ctx)


def valeur_hermes(v: object) -> str:
    """La valeur passée à `hermes config set`, qu'il reconvertit (hermes_cli/config.py:3207-3241)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def _commande(ctx: Contexte, etape: int, point: str, argv: list[str]) -> Operation:
    return Operation(
        etape,
        point,
        titre_hermes(argv),
        actions_de(ctx, argv),
        lambda: lancer_hermes(ctx, argv),
    )


def config_du_releve(ctx: Contexte) -> dict[str, Any]:
    """La config du profil relevé, à plat, sans secret ; vide si elle ne se lit pas (le relevé de
    la préparation le dit alors, A7-2)."""
    try:
        return reglages_plats(lire_config(ctx.dossier_origine), ctx.R.regles_secrets)
    except ReleveImpossible:
        return {}


def plateformes(ctx: Contexte) -> dict[str, list[str]]:
    """A7-6 (b) : `platform_toolsets.<plateforme>` du relevé, sauf `sauf`, sans `retirer` et avec
    `ajouter` (`outils_par_plateforme` du manifeste)."""
    outils = ctx.manifeste.outils_par_plateforme
    if not outils:
        return {}
    sortie: dict[str, list[str]] = {}
    for cle, liste in config_du_releve(ctx).items():
        if not cle.startswith("platform_toolsets.") or not isinstance(liste, list):
            continue
        if cle.split(".", 1)[1] in outils.get("sauf", ()):
            continue
        neuve = [x for x in liste if x not in outils.get("retirer", ())]
        sortie[cle] = neuve + [x for x in outils.get("ajouter", ()) if x not in neuve]
    return sortie


def reglages_du_plan(ctx: Contexte) -> dict[str, Any]:
    """Les réglages que l'étape 3 pose : ceux du manifeste, puis la sélection par plateforme
    (A7-6 (b)), puis les feuilles poussées par empire.yaml (A7-10), puis le juge du goal mode
    (R15, C1-2 de J3, juge_goal.py). Une clé du manifeste l'emporte ; un désaccord avec
    empire.yaml est refusé à la préparation (cles_hermes.conflits, juge_goal.juger), et un juge
    refusé ne pose rien."""
    plan = dict(ctx.manifeste.reglages)
    for cle, valeur in plateformes(ctx).items():
        plan.setdefault(cle, valeur)
    for cle, (valeur, _source) in cles_hermes.poussees(
        ctx.empire, ctx.nom_origine
    ).items():
        plan.setdefault(cle, valeur)
    juge = juge_goal.juger(
        ctx.empire, ctx.nom_origine, config_du_releve(ctx), ctx.manifeste.reglages
    )
    for cle, valeur in juge.poses.items():
        plan.setdefault(cle, valeur)
    return plan


def _retirer_copies(ctx: Contexte, rels: list[str]) -> str:
    """Chaque copie retirée par son nom, jugée par le garde ; jamais ouverte (lstat, unlink)."""
    faites = []
    for rel in rels:
        chemin = ctx.dossier_profil / rel
        if not (chemin.is_symlink() or chemin.exists()):
            continue
        juger_ecriture(ctx, chemin)
        chemin.unlink()
        faites.append(rel)
    ctx.etat.setdefault("copies_retirees", []).extend(faites)
    return f"{len(faites)} copie(s) retirée(s), jamais ouvertes"


def op_copies(ctx: Contexte) -> list[Operation]:
    """A7-7 (c), pour default : après le dernier `config set`, chaque copie de la config racine
    présente part ; le retour arrière ne les remet pas (docs/releve.md, « La relève de default :
    le retour arrière »)."""
    if ctx.nom_origine != PROFIL_RACINE:
        return []
    ops = [
        Operation(
            3,
            "reglages",
            f"retrait de la copie {rel} de la config, jamais ouverte (A7-7)",
            (ecriture(ctx.dossier_profil / rel),),
            lambda rel=rel: _retirer_copies(ctx, [rel]),
        )
        for rel in copies(ctx.dossier_profil)
    ]
    titre = (
        "retrait des copies que les config set de l'étape 3 ont faites "
        "(backups/config/config.yaml.good.*), jamais ouvertes (A7-7)"
    )
    ops.append(
        Operation(
            3,
            "reglages",
            titre,
            faire=lambda: _retirer_copies(ctx, copies(ctx.dossier_profil)),
        )
    )
    return ops


def op_reglages(ctx: Contexte) -> list[Operation]:
    ops = [
        _commande(
            ctx, 3, "reglages", ["-p", ctx.profil, "config", "set", k, valeur_hermes(v)]
        )
        for k, v in reglages_du_plan(ctx).items()
    ]
    # Arbitrages 6 et 7 de l'intégration de la vague 2 : approvals.deny fusionné dans config.yaml.
    poses = terminal.operations(ctx) + approbations.operations(ctx)
    return ops + poses + op_copies(ctx)


def op_description(ctx: Contexte) -> list[Operation]:
    if not ctx.manifeste.description:
        return []
    argv = ["profile", "describe", ctx.profil, "--text", ctx.manifeste.description]
    return [_commande(ctx, 3, "description", argv)]


def _ajouter(ctx: Contexte, d, argv: list[str]):
    def faire() -> str:
        avant = {j.get("id") for j in lire_jobs(_jobs(ctx))[1]}
        lancer_hermes(ctx, argv)
        nouvelles = [
            j.get("id") for j in lire_jobs(_jobs(ctx))[1] if j.get("id") not in avant
        ]
        if len(nouvelles) != 1:
            raise Echec(
                f"routine {d.ajout['nom']} : {len(nouvelles)} routine(s) nouvelle(s), une attendue"
            )
        ctx.etat.setdefault("ajoutees", []).append(
            {"id": nouvelles[0], "nom": d.ajout["nom"], "reprendre": d.reprendre}
        )
        return f"{d.ajout['nom']} = {nouvelles[0]} (en pause)"

    return faire


def op_routines(ctx: Contexte) -> list[Operation]:
    # Le motif de pause nomme la relève (l'opération est arrêtée avant de connaître la fiche).
    fiche = f"de {ctx.profil}"
    ops = []
    for d in ctx.manifeste.routines:
        if ctx.essai and d.decision != "ajouter":
            titre = (
                f"routine {d.id} : décision {d.decision} sans objet sur {ctx.profil} "
                "(un clone ne reçoit aucune routine, F-B3)"
            )
            ops.append(sans_objet(3, "routines", titre))
            continue
        # M8-3 : une routine à script `.py` reçoit l'interpréteur et le dossier de la relève.
        argv = argv_decision(
            ctx.profil, interpreteur.completer(d, ctx.champs_routines), fiche
        )
        if argv is None:
            ops.append(
                Operation(
                    3,
                    "routines",
                    f"routine {d.id} gardée telle quelle",
                    faire=lambda: "gardée",
                )
            )
        elif d.decision == "ajouter":
            ops.append(
                Operation(
                    3,
                    "routines",
                    titre_hermes(argv),
                    actions_de(ctx, argv),
                    _ajouter(ctx, d, argv),
                )
            )
        else:
            ops.append(_commande(ctx, 3, "routines", argv))
    return ops


def op_memoire(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        avant = ctx.dossier.lire_json("empreinte-avant.json")
        apres = empreinte_profil(ctx)
        regle = chemins.regle(ctx.dossier_profil)
        ecarts = [
            e
            for e in comparer(avant, apres, (), (), regle=regle)
            if dans_les_suivis(e.chemin, ("memories/",), regle)
        ]
        if ecarts:
            raise Echec(
                "la mise à jour a changé la mémoire : "
                + ", ".join(e.chemin for e in ecarts)
            )
        return "inchangée"

    return [
        Operation(
            3, "memoire", "contrôle : la mémoire (memories/) est inchangée", faire=faire
        )
    ]


def op_commit_apres(ctx: Contexte) -> list[Operation]:
    def faire() -> str:
        ctx.etat["commit_apres"] = point_de_retour(ctx).commit(
            f"relève de {ctx.profil} : état d'après"
        )
        return ctx.etat["commit_apres"][:12]

    return [
        Operation(
            3,
            "commit_apres",
            "git (équivalent du dépôt de B2) : commit de l'état d'après",
            (ecriture(ctx.dossier / "depot.git"),),
            faire,
        )
    ]


# ---------------------------------------------------------------- étape 4 : la reprise


def redemarrage(ctx: Contexte, etape: int, point: str) -> Operation:
    argv = ["-p", ctx.profil, "gateway", "restart"]
    if not ctx.redemarrer:
        return Operation(
            etape, point, titre_hermes(argv) + " (témoin)", temoin=titre_hermes(argv)
        )
    return _commande(ctx, etape, point, argv)


def op_redemarrage(ctx: Contexte) -> list[Operation]:
    return [redemarrage(ctx, 4, "redemarrage")]


def _reprises(ctx: Contexte) -> list[Operation]:
    if ctx.essai:
        titre = f"routines ajoutées laissées en pause sur {ctx.profil}, jamais reprises (A7-8)"
        return [sans_objet(4, "routines_reprises", titre)]
    ops = []
    for d in ctx.manifeste.routines:
        if d.decision != "ajouter" or not d.reprendre:
            continue
        nom = d.ajout["nom"]

        def faire(nom=nom) -> str:
            ident = next(
                a["id"] for a in ctx.etat.get("ajoutees", []) if a["nom"] == nom
            )
            argv = argv_reprise(ctx.profil, ident)
            lancer_hermes(ctx, argv)
            return (
                f"{titre_hermes(argv)} : {nom} reprise"  # la commande jouée, au journal
            )

        # L'identifiant n'existe qu'après l'ajout (étape 3) : le titre le dit, le détail le donne.
        argv = argv_reprise(ctx.profil, f"<{nom}>")
        titre = f"{titre_hermes(argv[:-1])} <id de la routine ajoutée {nom}>"
        ops.append(
            Operation(4, "routines_reprises", titre, actions_de(ctx, argv), faire)
        )
    return ops


def op_routines_reprises(ctx: Contexte) -> list[Operation]:
    ops = _reprises(ctx)

    def fin() -> str:
        ctx.etat["reprise_le"] = maintenant()
        return ctx.etat["reprise_le"]

    ops.append(
        Operation(4, "routines_reprises", "heure de la reprise notée", faire=fin)
    )
    if ctx.tiree_d_un_releve:
        ops.append(cron_list(ctx, 4, "routines_reprises", "cron-list-apres.txt"))
    return ops
