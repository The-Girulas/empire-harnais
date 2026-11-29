"""Le contrôle des fiches de problème : pas de rustine (EX-085, R65 ; architecture XVI).

Une fiche ne se ferme qu'avec la cause traitée, les cas semblables cherchés et l'efficacité
constatée. Atténuation et correction sont des champs distincts : une « correction » qui ne
traite aucune cause, recopie une atténuation ou s'en dit une (provisoire, contournement…) est
refusée, fiche ouverte ou close. Le contrôle porte sur la forme, par du code ; il ne juge
pas la justesse d'une cause.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import reglages as R
from .champs import (
    CLES_ATTENUATION,
    CLES_CORRECTION,
    CLES_FICHE,
    cles_inconnues,
    liste_de_tables,
    normal,
    quand,
    requis,
    vide,
)
from .cloture import cloture
from .entrees import Entree, entrees
from .redacteur import EnteteIllisible, extraire_entete

FICHE = "probleme"  # la valeur de `fiche:` dans l'en-tête d'une fiche autonome


@dataclass(frozen=True)
class Verdict:
    """Le verdict d'une fiche : son identifiant, son statut, la liste de ses manques."""

    ident: str
    statut: Any
    manques: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- forme (toujours)


def _forme(fiche: dict, p: dict) -> list[str]:
    manques = cles_inconnues(fiche, CLES_FICHE, "")
    for cle in ("id", "titre", "ecart"):
        manques += requis(fiche, cle, "", "absent")
    if fiche.get("statut") not in p["statuts"]:
        permis = ", ".join(p["statuts"])
        manques.append(
            f"statut : une valeur parmi {permis} (reçu : {fiche.get('statut')!r})"
        )
    if quand(fiche.get("ouverte_le")) is None:
        manques.append("ouverte_le : date attendue (AAAA-MM-JJ)")
    attenuations, refus = liste_de_tables(fiche, "attenuation")
    manques += refus
    for i, a in enumerate(attenuations):
        manques += cles_inconnues(a, CLES_ATTENUATION, f"attenuation.{i}.")
        manques += requis(
            a, "action", f"attenuation.{i}.", "absente (le geste qui contient)"
        )
    return manques


# ---------------------------------------------------------------- correction ≠ atténuation (toujours)


def _ids_des_causes(fiche: dict) -> set[str]:
    causes = fiche.get("causes")
    if not isinstance(causes, list):
        return set()
    return {
        str(c["id"]) for c in causes if isinstance(c, dict) and not vide(c.get("id"))
    }


def _signe_attenuation(texte: str, racines: list[str]) -> str | None:
    """La racine d'atténuation que contient le texte, ou None."""
    mots = normal(texte)
    for racine in racines:
        r = normal(racine)
        # Un mot qui commence par la racine : rien de lettre ou chiffre juste avant.
        if r and re.search(rf"(?<![a-z0-9]){re.escape(r)}", mots):
            return racine
    return None


def _traite(k: dict, chemin: str, causes: set[str]) -> list[str]:
    traite = k.get("traite")
    if vide(traite) or not isinstance(traite, list):
        return [
            f"{chemin}traite : ne traite aucune cause : c'est une atténuation, "
            "à écrire sous « attenuation », jamais sous « corrections »"
        ]
    return [
        f"{chemin}traite : cause « {c} » inconnue"
        for c in traite
        if str(c) not in causes
    ]


def _texte_de_correction(
    k: dict, chemin: str, fiche: dict, racines: list[str]
) -> list[str]:
    description = k.get("description")
    if vide(description):
        return [f"{chemin}description : absente (ce qui change)"]
    attenuations = (
        fiche.get("attenuation") if isinstance(fiche.get("attenuation"), list) else []
    )
    for j, a in enumerate(attenuations):
        if isinstance(a, dict) and normal(a.get("action")) == normal(description):
            return [
                f"{chemin}description : copie de l'atténuation attenuation.{j} : "
                "une atténuation n'est pas une correction"
            ]
    racine = _signe_attenuation(description, racines)
    if racine:
        return [
            f"{chemin}description : « {racine} » signe une atténuation ; une atténuation "
            "s'écrit sous « attenuation », jamais sous « corrections »"
        ]
    return []


def _corrections(fiche: dict, p: dict) -> list[str]:
    corrections, manques = liste_de_tables(fiche, "corrections")
    causes = _ids_des_causes(fiche)
    for i, k in enumerate(corrections):
        chemin = f"corrections.{i}."
        manques += cles_inconnues(k, CLES_CORRECTION, chemin)
        manques += _traite(k, chemin, causes)
        if k.get("niveau") not in p["niveaux"]:
            permis = ", ".join(p["niveaux"])
            manques.append(
                f"{chemin}niveau : une valeur parmi {permis} (reçu : {k.get('niveau')!r})"
            )
        manques += _texte_de_correction(k, chemin, fiche, p["racines_attenuation"])
    return manques


# ---------------------------------------------------------------- entrée publique


def controler(fiche: Any, reglages: dict | None) -> list[str]:
    """Les manques d'une fiche (vide si acceptée) : forme, correction ≠ atténuation, clôture."""
    if not isinstance(fiche, dict):
        return ["fiche : une table de champs attendue"]
    p = R.lire(reglages, "registres.probleme")
    manques = _forme(fiche, p) + _corrections(fiche, p)
    if fiche.get("statut") == p["statut_clos"]:
        manques += cloture(fiche, p)
    return manques


# ---------------------------------------------------------------- fichiers : fiche autonome ou registre


def _verdict_entree(e: Entree, reglages: dict | None) -> Verdict:
    if e.donnees is None:
        return Verdict(e.ident, None, [f"ligne {e.ligne} : {e.erreur}"])
    return Verdict(e.ident, e.donnees.get("statut"), controler(e.donnees, reglages))


def _marquer_doublons(verdicts: list[Verdict]) -> list[Verdict]:
    vus = [v.ident for v in verdicts]
    return [
        Verdict(
            v.ident,
            v.statut,
            v.manques + [f"id : « {v.ident} » en double dans le registre"],
        )
        if vus.count(v.ident) > 1
        else v
        for v in verdicts
    ]


def _verdicts(contenu: str, reglages: dict | None) -> list[Verdict]:
    try:
        entete = extraire_entete(contenu)
    except EnteteIllisible as e:
        return [Verdict("fiche", None, [str(e)])]
    if entete is not None and entete.get("fiche") == FICHE:
        tete = {k: v for k, v in entete.items() if k != "fiche"}
        return [
            Verdict(
                str(entete.get("id") or "fiche"),
                entete.get("statut"),
                controler(tete, reglages),
            )
        ]
    liste = entrees(contenu)
    if not liste and not (entete and "registre" in entete):
        return [
            Verdict(
                "document",
                None,
                [
                    "aucune fiche de problème lisible (gabarit : empire registre gabarit fiche-probleme)"
                ],
            )
        ]
    return _marquer_doublons([_verdict_entree(e, reglages) for e in liste])


def controler_texte(
    contenu: str, reglages: dict | None, ident: str | None = None
) -> list[Verdict]:
    """Un verdict par fiche : la fiche autonome (en-tête `fiche: probleme`) ou chaque entrée
    du registre. `ident` ne garde que la fiche de cet identifiant."""
    verdicts = _verdicts(contenu, reglages)
    return [v for v in verdicts if ident is None or v.ident == ident]


def controler_fichier(
    chemin: str | Path, reglages: dict | None, ident: str | None = None
) -> list[Verdict]:
    """Comme `controler_texte`, depuis un fichier ; un `.yaml` est une fiche à lui seul."""
    chemin = Path(chemin)
    texte = chemin.read_text(encoding="utf-8")
    if chemin.suffix in (".yaml", ".yml"):
        try:
            fiche = yaml.safe_load(texte)
        except yaml.YAMLError as e:
            return [Verdict(chemin.name, None, [f"YAML illisible : {e}"])]
        table = fiche if isinstance(fiche, dict) else {}
        nom = str(table.get("id") or chemin.name)
        verdicts = [Verdict(nom, table.get("statut"), controler(fiche, reglages))]
        return [v for v in verdicts if ident is None or v.ident == ident]
    return controler_texte(texte, reglages, ident)


def _est_registre_des_problemes(entete: dict, p: dict) -> bool:
    nom = entete.get("registre")
    return isinstance(nom, str) and any(
        fnmatch.fnmatchcase(nom, m) for m in p["registres"]
    )


def controle_ecriture(
    ancien: str | None, nouveau: str, entete: dict, reglages: dict | None
) -> list[str]:
    """Les refus qu'une écriture ancrée doit opposer : chaque fiche ajoutée ou modifiée d'un
    registre des problèmes (ou la fiche autonome) passe le contrôle."""
    p = R.lire(reglages, "registres.probleme")
    if not p["controle_a_l_ecriture"]:
        return []
    if entete.get("fiche") == FICHE:
        verdicts = controler_texte(nouveau, reglages)
    elif _est_registre_des_problemes(entete, p):
        avant = {e.ident: e.donnees for e in entrees(ancien or "")}
        changees = {
            e.ident
            for e in entrees(nouveau)
            if e.donnees is None or avant.get(e.ident) != e.donnees
        }
        verdicts = [
            v for v in controler_texte(nouveau, reglages) if v.ident in changees
        ]
    else:
        return []
    return [f"{v.ident} : {m}" for v in verdicts for m in v.manques]
