"""Ce que `preparer` contrôle et écrit en plus, depuis J2 (A7).

- Le relevé (A7-2) : un manifeste qui porte `releve_sha256` exige le relevé de cette empreinte ;
  le profil relevé (`default`, même quand la relève se joue sur son essai) est relevé de nouveau
  (`releve_neuf.relever`) et toute différence fait refuser, une ligne par différence.
- Les skills (A7-4) : ceux que cite l'index de la SOUL (« - `nom` : rôle ») ou le champ `skills`
  d'une routine gardée ou d'une entrée « ajouter », et qui sont archivés au relevé, sont rendus ;
  les skills de l'Empire posés (`skills/empire/*`, `skills/patron/`) sont épinglés ; un skill cité
  ni actif ni archivé est un manque. `skills/patron/` de la source doit égaler, fichier par
  fichier, la génération du harnais, `empire_harnais.patron.skill.rendre()` (A7-3).
- Les routines (A7-5) : un ajout au nom d'une routine gardée active est refusé ; le plan écrit
  les routines actives avant et après.
- Les clés d'empire.yaml (A7-10, A7-11, cles_hermes.py) : conflits avec le manifeste, version,
  constats, terminal, environnement ; le plan écrit chaque feuille poussée, inchangée ou de quoi à
  quoi, et les gestes de l'environnement.

Depuis J3 (paquet C1) :
- un skill cité par son chemin sous `skills/` (« freelance/freelance-pipeline ») est actif s'il y
  est (C1-1) ;
- le juge du goal mode (R15, C1-2, juge_goal.py) : ses refus, et sa ligne au plan ;
- une routine qui livre encore sur une plateforme que le manifeste coupe est refusée (C1-3,
  livraisons.py). `appliquer` rejoue ces deux refus (`refus_rejoues`).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from empire_harnais.patron import skill as skill_patron
from empire_harnais.releve import (
    approbations,
    cles_hermes,
    juge_goal,
    livraisons,
    terminal,
)
from empire_harnais.releve.etapes import config_du_releve
from empire_harnais.releve.manifeste import CONDITION_A_BLANC
from empire_harnais.releve.operations import Contexte, lancer_hermes
from empire_harnais.releve.releve_neuf import (
    ReleveImpossible,
    differences,
    etat_routine,
    relever,
)
from empire_harnais.releve.routines import lire_jobs
from empire_harnais.releve.source import LienRefuse, lire, parcourir

# L'index des skills de la SOUL (arbitrage A1) : « - `nom` : rôle ».
INDEX_SOUL = re.compile(r"^\s*-\s+`([^`]+)`\s*:", re.MULTILINE)
RESTENT = ("garder", "modifier")


def _version(ctx: Contexte) -> str:
    return lancer_hermes(ctx, ["--version"], toute=True)


# ---------------------------------------------------------------- A7-2 : le relevé


def _releve(ctx: Contexte, chemin: str | Path | None) -> tuple[list[str], dict | None]:
    sha_manifeste = ctx.manifeste.releve_sha256
    if chemin is None:
        return [
            "releve_sha256 : le manifeste est tiré d'un relevé ; donner ce relevé (releve=, "
            "--releve), dont il porte l'empreinte"
        ], None
    chemin = Path(chemin).expanduser()
    try:
        octets = chemin.read_bytes()
    except OSError:
        return [f"relevé introuvable ({chemin})"], None
    sha = hashlib.sha256(octets).hexdigest()
    if sha_manifeste and sha != sha_manifeste:
        return [
            f"relevé : empreinte sha256 {sha}, le manifeste porte releve_sha256 {sha_manifeste} : "
            "ce n'est pas le relevé dont il est tiré"
        ], None
    try:
        attendu = json.loads(octets.decode("utf-8"))
    except ValueError:
        return [f"relevé illisible, JSON attendu ({chemin})"], None
    try:
        neuf = relever(ctx.dossier_origine, ctx.nom_origine, ctx.R.regles_secrets)
    except ReleveImpossible as e:
        return [f"relevé neuf de {ctx.nom_origine} impossible : {e}"], None
    return differences(attendu, neuf), neuf


# ---------------------------------------------------------------- A7-3, A7-4 : les skills


def _patron(ctx: Contexte) -> list[str]:
    """skills/patron/ de la source, fichier par fichier, contre la génération du harnais
    (`skill.rendre()`, des données du paquet : aucune ressource lue hors du paquet)."""
    if not any(f.rstrip("/") == "skills/patron" for f in ctx.manifeste.fichiers):
        return []
    source = ctx.manifeste.source / "skills" / "patron"
    try:
        rendus = skill_patron.rendre()
    except skill_patron.ErreurSkill as e:
        return [
            f"fichiers : skills/patron/ : la génération du harnais est refusée ({e})"
        ]
    attendus = {rel: texte.encode("utf-8") for rel, texte in rendus.items()}
    ici, la = parcourir(source)[0], sorted(attendus)
    manques = [
        f"fichiers : skills/patron/{rel} : absent de skills/patron/ du harnais"
        for rel in sorted(set(ici) - set(la))
    ]
    manques += [
        f"fichiers : skills/patron/{rel} : absent de la source, présent au harnais"
        for rel in sorted(set(la) - set(ici))
    ]
    manques += [
        f"fichiers : skills/patron/{rel} : diffère de skills/patron/ du harnais (A6, rendu par "
        "la commande du patron)"
        for rel in sorted(set(ici) & set(la))
        if not skill_patron.conforme(
            rendus[rel], (source / rel).read_bytes().decode("utf-8", "replace")
        )
    ]
    return manques


def poses(fichiers: tuple[str, ...]) -> list[str]:
    """Les skills de l'Empire que la relève pose : skills/empire/<nom>/ et skills/patron/."""
    noms = set()
    for f in fichiers:
        parties = Path(f.rstrip("/")).parts
        if len(parties) == 3 and parties[:2] == ("skills", "empire"):
            noms.add(parties[2])
        elif parties == ("skills", "patron"):
            noms.add("patron")
    return sorted(noms)


def _cites(ctx: Contexte, neuf: dict[str, Any]) -> dict[str, list[str]]:
    """Nom -> qui le cite : la SOUL, une routine gardée, une entrée « ajouter »."""
    m, cites = ctx.manifeste, {}
    if "SOUL.md" in m.fichiers:
        try:
            texte = lire(m.source, "SOUL.md")[0].decode("utf-8", errors="replace")
        except (LienRefuse, OSError):
            texte = ""
        for nom in INDEX_SOUL.findall(texte):
            cites.setdefault(nom.strip(), []).append("la SOUL")
    gardees = {d.id for d in m.routines if d.decision == "garder"}
    for r in neuf.get("routines", []):
        if r.get("id") in gardees:
            for nom in r.get("skills") or []:
                cites.setdefault(nom, []).append(f"la routine {r['id']}")
    for d in m.routines:
        if d.decision == "ajouter":
            skills = d.ajout.get("skills") or []
            for nom in [skills] if isinstance(skills, str) else skills:
                cites.setdefault(str(nom), []).append(f"l'ajout {d.ajout['nom']}")
    return cites


def noms_actifs(actifs: list[str]) -> set[str]:
    """Les noms sous lesquels un skill actif se cite : le nom de son dossier, et son chemin sous
    `skills/` (« freelance/freelance-pipeline »), que Hermes admet aussi, le chemin relatif levant
    l'ambiguïté d'un nom nu (tools/skills_tool.py:513-551 de Hermes v0.22.5). C1-1 : la routine
    5585eb74d3fa du Chasseur cite un skill par son chemin à catégorie."""
    noms = set()
    for p in actifs:
        dossier = Path(p).parent
        noms.add(dossier.name)
        if len(dossier.parts) > 1 and dossier.parts[0] == "skills":
            noms.add(Path(*dossier.parts[1:]).as_posix())
    return noms


def _skills(
    ctx: Contexte, neuf: dict[str, Any]
) -> tuple[list[str], list[str], list[str]]:
    """(rendus, épinglés, manques). Un skill archivé se rend par son nom nu : l'archive de Hermes
    est à plat (`skills/.archive/<nom>`)."""
    epingles = poses(ctx.manifeste.fichiers)
    actifs = noms_actifs(neuf["skills"]["actifs"])
    archives = set(neuf["skills"]["archives"])
    rendus, manques = [], []
    for nom, qui in sorted(_cites(ctx, neuf).items()):
        if nom in epingles or nom in actifs:
            continue
        if nom in archives:
            rendus.append(nom)
        else:
            manques.append(
                f"skills : {nom}, cité par {', '.join(qui)}, n'est ni actif ni archivé au relevé"
            )
    return rendus, epingles, manques


# ---------------------------------------------------------------- A7-5 : les routines


def _jobs(dossier: Path) -> list[dict]:
    return lire_jobs(dossier / "cron" / "jobs.json")[1]


def _ajouts_au_nom_d_une_active(ctx: Contexte) -> list[str]:
    m = ctx.manifeste
    restent = {d.id for d in m.routines if d.decision in RESTENT}
    actives = {
        j.get("name"): j.get("id")
        for j in _jobs(ctx.dossier_origine)
        if j.get("id") in restent and etat_routine(j) == "active"
    }
    return [
        f"routines : l'ajout {d.ajout['nom']} porte le nom de la routine gardée active "
        f"{actives[d.ajout['nom']]} ; deux routines du même nom"
        for d in m.routines
        if d.decision == "ajouter" and d.ajout.get("nom") in actives
    ]


def lignes_routines(ctx: Contexte) -> list[str]:
    """Les routines actives avant et après la relève, par identifiant et nom (A7-5)."""
    actives = [j for j in _jobs(ctx.dossier_profil) if etat_routine(j) == "active"]
    decisions = {d.id: d.decision for d in ctx.manifeste.routines if d.id}
    restent = [j for j in actives if decisions.get(j.get("id"), "garder") in RESTENT]
    ajouts = (
        []
        if ctx.essai
        else [
            d for d in ctx.manifeste.routines if d.decision == "ajouter" and d.reprendre
        ]
    )
    lignes = [f"Routines actives avant la relève, sur {ctx.profil} ({len(actives)}) :"]
    lignes += [f"  {j.get('id')} {j.get('name') or ''}" for j in actives] or [
        "  aucune"
    ]
    lignes.append(
        f"Routines actives après la relève, sur {ctx.profil} ({len(restent) + len(ajouts)}) :"
    )
    lignes += [f"  {j.get('id')} {j.get('name') or ''}" for j in restent]
    lignes += [
        f"  <id à la création> {d.ajout['nom']} (ajoutée en pause, reprise à l'étape 4)"
        for d in ajouts
    ]
    if not restent and not ajouts:
        lignes.append(
            "  aucune" + (" : les ajouts restent en pause (A7-8)" if ctx.essai else "")
        )
    return lignes


# ---------------------------------------------------------------- C1 (J3) : le juge, les livraisons


def juge_du_profil(ctx: Contexte) -> juge_goal.Juge:
    """Le juge du goal mode du profil relevé (R15, juge_goal.py), sur la config du relevé."""
    return juge_goal.juger(
        ctx.empire, ctx.nom_origine, config_du_releve(ctx), ctx.manifeste.reglages
    )


def refus_rejoues(ctx: Contexte) -> list[str]:
    """Les refus de C1 que `appliquer` rejoue avant d'écrire : empire.yaml, la config ou les
    routines du profil ont pu changer depuis la préparation (le juge, C1-2 ; une routine qui livre
    sur une plateforme coupée, C1-3)."""
    return [
        *juge_du_profil(ctx).refus,
        *livraisons.refus(ctx.manifeste, _jobs(ctx.dossier_origine)),
        *terminal.refus(ctx),
        *approbations.refus(ctx),
    ]


# ---------------------------------------------------------------- l'ensemble


def controler(ctx: Contexte, releve: str | Path | None) -> tuple[list[str], list[str]]:
    """(manques, lignes à joindre au plan). Pose dans `ctx.etat` les skills rendus et épinglés,
    et la preuve de la relève à blanc, que `appliquer`, `defaire` et `cloturer` relisent."""
    m = ctx.manifeste
    manques: list[str] = []
    neuf = None
    if ctx.tiree_d_un_releve or releve is not None:
        refus, neuf = _releve(ctx, releve)
        manques += refus
    if ctx.tiree_d_un_releve and neuf is not None:
        rendus, epingles, refus = _skills(ctx, neuf)
        manques += refus + _patron(ctx)
        ctx.etat.update(rendus=rendus, epingles=epingles)
    if m.conditions.get(CONDITION_A_BLANC):
        ctx.etat["releve_a_blanc"] = str(m.conditions[CONDITION_A_BLANC])
    manques += _ajouts_au_nom_d_une_active(ctx)
    pousses = cles_hermes.poussees(ctx.empire, ctx.nom_origine)
    manques += cles_hermes.conflits(pousses, m.reglages)
    juge = juge_du_profil(ctx)
    manques += [*juge.refus, *livraisons.refus(m, _jobs(ctx.dossier_origine))]
    # I-13 : generaux.<profil>.terminal, posé dans config.yaml ; arbitrages 6 et 7 de
    # l'intégration de la vague 2 : approvals.deny, dont les réglages gardes_forge doivent tenir
    manques += terminal.refus(ctx) + approbations.refus(ctx)
    refus, gestes = cles_hermes.controler(
        ctx.empire,
        ctx.nom_origine,
        ctx.R.racine / "hermes-agent",
        lambda: _version(ctx),
        ctx.R.regles_secrets,
    )
    manques += refus
    lignes = lignes_routines(ctx)
    lignes += cles_hermes.lignes_poussees(pousses, config_du_releve(ctx))
    lignes += juge.lignes
    if gestes:
        lignes += ["Gestes du pilote, hors de la relève (hermes.environnement) :"]
        lignes += [f"  {g}" for g in gestes]
    return manques, lignes
