"""Les règles du registre des leçons (A8 ; [source privée] de la campagne).

Un registre des leçons est un registre de docs/INTERFACES.md, § 5, dont `registre` vaut
`lecons` ou finit par `-lecons`. Chaque entrée suit `registres/entrees.py` et porte `id`,
`mission`, `lecon`, `verdict` et `preuve`. Une leçon sans verdict, ou sans preuve, est
refusée. Une mission porte au plus `lecons.max_par_mission` leçons, ou une seule entrée
« pas de leçon », qui n'exige ni verdict ni preuve et ne compte pas au plafond.

Aucune valeur n'est en dur : sans l'une des deux clés dans les réglages, la lecture lève
`ReglageRefuse`, qui la nomme. Les trois voies (`verifier_texte`, `empire registre
controle-lecons`, l'écriture ancrée) jugent les mêmes règles ; docs/lecons.md les dit.
"""

from __future__ import annotations

import datetime as dt
import fnmatch
import re
from dataclasses import dataclass
from typing import Any

from empire_harnais import config
from empire_harnais.registres.champs import vide
from empire_harnais.registres.entrees import Entree, entrees
from empire_harnais.registres.redacteur import (
    EnteteIllisible,
    extraire_entete,
    manques_entete,
)

CLE_MAX_PAR_MISSION = "lecons.max_par_mission"
CLE_VERDICTS = "lecons.verdicts"
# V2-4 : trois clés facultatives ; absentes, la règle est éteinte et A8 reste tel quel.
CLE_LISTES = "lecons.listes"
CLE_MOTIFS_DOSSIER = "lecons.motifs_dossier"
CLE_REMPLACEMENT_SEUL = "lecons.remplacement_seul"
# Les noms d'un registre des leçons, sur la forme de `registres.probleme.registres`.
REGISTRES = ("lecons", "*-lecons")
# La valeur exacte de `lecon` qui dit qu'une mission n'a rien appris.
PAS_DE_LECON = "pas de leçon"
CHAMPS_DE_TOUTE_ENTREE = ("id", "mission", "lecon")
CHAMPS_D_UNE_LECON = ("verdict", "preuve")


class ReglageRefuse(ValueError):
    """Une clé des leçons absente des réglages, ou d'un type refusé ; le texte la nomme."""

    def __init__(self, cle: str, raison: str):
        self.cle = cle
        super().__init__(f"réglage {cle} : {raison}")


@dataclass(frozen=True)
class Reglages:
    """Les deux réglages des leçons, lus et vérifiés."""

    max_par_mission: int
    verdicts: tuple[str, ...]
    listes: tuple[str, ...] | None = None
    motifs_dossier: tuple[re.Pattern, ...] = ()
    remplacement_seul: bool = False


def _valeur(reglages: dict | None, cle: str) -> Any:
    try:
        return config.valeur(reglages or {}, cle)
    except KeyError:
        raise ReglageRefuse(
            cle, "absent ; aucune valeur par défaut, à poser dans empire.yaml"
        ) from None


def lire_reglages(reglages: dict | None) -> Reglages:
    """Les deux clés, par leur nom pointé entier ; lève `ReglageRefuse` si l'une manque."""
    plafond = _valeur(reglages, CLE_MAX_PAR_MISSION)
    if isinstance(plafond, bool) or not isinstance(plafond, int) or plafond < 0:
        raise ReglageRefuse(
            CLE_MAX_PAR_MISSION, f"un entier positif ou nul (reçu : {plafond!r})"
        )
    verdicts = _valeur(reglages, CLE_VERDICTS)
    if not isinstance(verdicts, list) or not all(isinstance(v, str) for v in verdicts):
        raise ReglageRefuse(CLE_VERDICTS, f"une liste de textes (reçu : {verdicts!r})")
    listes, motifs = _listes(reglages)
    return Reglages(
        plafond, tuple(verdicts), listes, motifs, _remplacement_seul(reglages)
    )


def _listes(
    reglages: dict | None,
) -> tuple[tuple[str, ...] | None, tuple[re.Pattern, ...]]:
    """`lecons.listes` et, si elle est posée, `lecons.motifs_dossier` (exigée alors)."""
    listes = config.valeur(reglages or {}, CLE_LISTES, None)
    if listes is None:
        return None, ()
    if not isinstance(listes, list) or not all(isinstance(v, str) for v in listes):
        raise ReglageRefuse(CLE_LISTES, f"une liste de textes (reçu : {listes!r})")
    brut = config.valeur(reglages or {}, CLE_MOTIFS_DOSSIER, None)
    if brut is None:
        raise ReglageRefuse(
            CLE_MOTIFS_DOSSIER,
            f"absent alors que {CLE_LISTES} est posée ; à poser dans empire.yaml",
        )
    if not isinstance(brut, list) or not all(isinstance(v, str) for v in brut):
        raise ReglageRefuse(
            CLE_MOTIFS_DOSSIER, f"une liste d'expressions régulières (reçu : {brut!r})"
        )
    try:
        return tuple(listes), tuple(re.compile(m) for m in brut)
    except re.error as e:
        raise ReglageRefuse(CLE_MOTIFS_DOSSIER, f"expression illisible ({e})") from None


def _remplacement_seul(reglages: dict | None) -> bool:
    valeur = config.valeur(reglages or {}, CLE_REMPLACEMENT_SEUL, None)
    if valeur is None:
        return False
    if not isinstance(valeur, bool):
        raise ReglageRefuse(CLE_REMPLACEMENT_SEUL, f"vrai ou faux (reçu : {valeur!r})")
    return valeur


def est_registre_des_lecons(entete: dict | None) -> bool:
    """Vrai si l'en-tête nomme un registre `lecons` ou `<nom>-lecons`."""
    nom = (entete or {}).get("registre")
    return isinstance(nom, str) and any(fnmatch.fnmatchcase(nom, m) for m in REGISTRES)


# ---------------------------------------------------------------- une entrée


def _absent_ou_vide(donnees: dict, champ: str) -> str:
    return "absent" if champ not in donnees else "vide"


def _manques_de_texte(e: Entree, champ: str) -> list[str]:
    valeur = e.donnees.get(champ)
    if vide(valeur):
        return [f"{e.ident} : {champ} : {_absent_ou_vide(e.donnees, champ)}"]
    if champ != "id" and not isinstance(valeur, str):
        return [f"{e.ident} : {champ} : un texte attendu (reçu : {valeur!r})"]
    return []


def _manques_de_lecon(e: Entree, r: Reglages) -> list[str]:
    manques = []
    verdict = e.donnees.get("verdict")
    if vide(verdict):
        permis = ", ".join(r.verdicts)
        etat = _absent_ou_vide(e.donnees, "verdict")
        manques.append(f"{e.ident} : verdict : {etat} (une valeur parmi {permis})")
    elif verdict not in r.verdicts:
        permis = ", ".join(r.verdicts)
        manques.append(
            f"{e.ident} : verdict : « {verdict} » n'est pas une valeur de "
            f"{CLE_VERDICTS} ({permis})"
        )
    if vide(e.donnees.get("preuve")):
        manques.append(f"{e.ident} : preuve : {_absent_ou_vide(e.donnees, 'preuve')}")
    return manques + _manques_de_liste(e, r)


def _manques_de_liste(e: Entree, r: Reglages) -> list[str]:
    """V24-9 : la liste d'une leçon, et sa situation, qui ne nomme jamais un dossier."""
    if r.listes is None:
        return []
    manques = []
    liste = e.donnees.get("liste")
    if vide(liste):
        permis = ", ".join(r.listes)
        etat = _absent_ou_vide(e.donnees, "liste")
        manques.append(f"{e.ident} : liste : {etat} (une valeur parmi {permis})")
    elif liste not in r.listes:
        permis = ", ".join(r.listes)
        manques.append(
            f"{e.ident} : liste : « {liste} » n'est pas une valeur de "
            f"{CLE_LISTES} ({permis})"
        )
    situation = e.donnees.get("situation")
    if vide(situation):
        manques.append(
            f"{e.ident} : situation : {_absent_ou_vide(e.donnees, 'situation')}"
        )
    elif not isinstance(situation, str):
        manques.append(
            f"{e.ident} : situation : un texte attendu (reçu : {situation!r})"
        )
    elif any(m.search(situation) for m in r.motifs_dossier):
        manques.append(
            f"{e.ident} : situation : nomme un dossier ({CLE_MOTIFS_DOSSIER}) ; "
            "une leçon se conditionne sur la structure de la situation"
        )
    return manques


def manques_entree(e: Entree, r: Reglages) -> list[str]:
    """Les manques d'une entrée ; chacun nomme son id et le champ."""
    if e.donnees is None:
        return [f"{e.ident} : ligne {e.ligne} : {e.erreur}"]
    manques = [
        m for champ in CHAMPS_DE_TOUTE_ENTREE for m in _manques_de_texte(e, champ)
    ]
    if e.donnees.get("lecon") == PAS_DE_LECON:
        return manques
    return manques + _manques_de_lecon(e, r)


# ---------------------------------------------------------------- les missions


def remplacees(liste: list[Entree], r: Reglages) -> set[str]:
    """V24-10 : les ids des leçons qu'une autre entrée remplace (`remplace`), règle posée."""
    if not r.remplacement_seul:
        return set()
    return {
        e.donnees["remplace"]
        for e in liste
        if e.donnees and isinstance(e.donnees.get("remplace"), str)
    }


def _missions(
    liste: list[Entree], ecartees: set[str]
) -> dict[str, tuple[list[str], list[str]]]:
    """Pour chaque mission (valeur exacte) : (ids des leçons, ids des « pas de leçon »),
    sans les leçons remplacées."""
    par_mission: dict[str, tuple[list[str], list[str]]] = {}
    for e in liste:
        if e.ident in ecartees:
            continue
        d = e.donnees or {}
        mission, lecon = d.get("mission"), d.get("lecon")
        if not isinstance(mission, str) or vide(mission) or vide(lecon):
            continue
        avec, sans = par_mission.setdefault(mission, ([], []))
        (sans if lecon == PAS_DE_LECON else avec).append(e.ident)
    return par_mission


def manques_missions(
    liste: list[Entree], r: Reglages, jugees: set[str] | None = None
) -> list[str]:
    """Le plafond par mission et « pas de leçon » seule ; `jugees` borne les missions."""
    manques = []
    for mission, (avec, sans) in _missions(liste, remplacees(liste, r)).items():
        if jugees is not None and mission not in jugees:
            continue
        if len(avec) > r.max_par_mission:
            manques.append(
                f"mission « {mission} » : {len(avec)} leçons, au plus "
                f"{r.max_par_mission} ({CLE_MAX_PAR_MISSION}) : {', '.join(avec)}"
            )
        if avec and sans:
            manques.append(
                f"mission « {mission} » : « {PAS_DE_LECON} » ({', '.join(sans)}) et des "
                f"leçons ({', '.join(avec)}) à la fois ; l'une ou l'autre"
            )
    return manques


# ---------------------------------------------------------------- les deux entrées publiques


def _manques_de_l_entete(texte: str, reglages: dict | None) -> list[str]:
    try:
        entete = extraire_entete(texte)
    except EnteteIllisible as e:
        return [f"en-tête : {e}"]
    if not est_registre_des_lecons(entete):
        nom = (entete or {}).get("registre")
        return [
            f"registre : « {nom} » n'est pas un registre des leçons (lecons ou <nom>-lecons)"
        ]
    return [f"en-tête : {m}" for m in manques_entete(entete, reglages)]


def verifier_texte(texte: str, reglages: dict) -> list[str]:
    """Les manques d'un registre des leçons, une ligne chacun ; vide : accepté.

    Lève `ReglageRefuse` si `lecons.max_par_mission` ou `lecons.verdicts` manque."""
    r = lire_reglages(reglages)
    liste = entrees(texte)
    manques = _manques_de_l_entete(texte, reglages)
    manques += [m for e in liste for m in manques_entree(e, r)]
    if r.remplacement_seul:
        connus = {e.ident for e in liste}
        manques += [
            m for e in liste for m in manques_remplacement(e, connus - {e.ident})
        ]
    return manques + manques_missions(liste, r)


def controle_ecriture(
    ancien: str | None, nouveau: str, entete: dict | None, reglages: dict | None
) -> list[str]:
    """Les refus qu'une écriture ancrée oppose dans un registre des leçons : chaque entrée
    ajoutée ou modifiée, et la mission de chacune. Une entrée ancienne non touchée ne bloque
    pas. Un autre registre n'est pas jugé ici."""
    if not est_registre_des_lecons(entete):
        return []
    r = lire_reglages(reglages)
    avant = {e.ident: e.donnees for e in entrees(ancien or "")}
    liste = entrees(nouveau)
    changees = [
        e for e in liste if e.donnees is None or avant.get(e.ident) != e.donnees
    ]
    missions = {
        e.donnees["mission"]
        for e in changees
        if e.donnees and isinstance(e.donnees.get("mission"), str)
    }
    manques = [m for e in changees for m in manques_entree(e, r)]
    if r.remplacement_seul:
        manques += _manques_de_remplacement_seul(avant, liste)
    return manques + manques_missions(liste, r, missions)


def _manques_de_remplacement_seul(
    avant: dict[str, Any], liste: list[Entree]
) -> list[str]:
    """V24-10 : une entrée existante n'est ni modifiée ni retirée ; une entrée neuve qui
    remplace porte une date ISO et l'id d'une entrée existante."""
    manques = []
    apres = {e.ident: e.donnees for e in liste}
    for ident, donnees in avant.items():
        if ident not in apres:
            manques.append(
                f"{ident} : retirée ; une leçon se remplace par une entrée datée "
                f"({CLE_REMPLACEMENT_SEUL})"
            )
        elif apres[ident] != donnees:
            manques.append(
                f"{ident} : modifiée en place ; une leçon se remplace par une entrée "
                f"datée, jamais en place ({CLE_REMPLACEMENT_SEUL})"
            )
    for e in liste:
        if e.ident not in avant:
            manques += manques_remplacement(e, set(avant))
    return manques


def manques_remplacement(e: Entree, existantes: set[str]) -> list[str]:
    """V24-10 : `remplace` exige une date ISO (`date`) et l'id d'une entrée existante."""
    cible = (e.donnees or {}).get("remplace")
    if cible is None:
        return []
    manques = []
    date = e.donnees.get("date")
    if date is None or (isinstance(date, str) and not date.strip()):
        manques.append(
            f"{e.ident} : date : absente (une date ISO exigée avec remplace)"
        )
    elif not _date_iso(date):
        manques.append(
            f"{e.ident} : date : « {date} » n'est pas une date ISO (AAAA-MM-JJ)"
        )
    if not isinstance(cible, str) or cible not in existantes:
        manques.append(
            f"{e.ident} : remplace : « {cible} » n'est pas une entrée existante"
        )
    return manques


def _date_iso(date: Any) -> bool:
    if isinstance(date, dt.date):
        return True
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return False
    try:
        dt.date.fromisoformat(date)
    except ValueError:
        return False
    return True


# ---------------------------------------------------------------- V24-9, deux listes


def deux_listes(texte: str, reglages: dict) -> dict[str, list[dict[str, Any]]]:
    """Une liste par nom de `lecons.listes`, dans l'ordre du texte, sans « pas de leçon » ni
    leçon remplacée. Lève `ReglageRefuse` si `lecons.listes` est absente ou nulle."""
    r = lire_reglages(reglages)
    if r.listes is None:
        raise ReglageRefuse(
            CLE_LISTES, "absent ou nul : la règle des deux listes est éteinte"
        )
    liste = entrees(texte)
    ecartees = remplacees(liste, r)
    rendu: dict[str, list[dict[str, Any]]] = {nom: [] for nom in r.listes}
    for e in liste:
        d = e.donnees or {}
        if e.ident in ecartees or d.get("lecon") == PAS_DE_LECON:
            continue
        if d.get("liste") not in rendu:
            continue
        element = {c: d.get(c) for c in ("mission", "situation", "lecon")}
        element = {"id": e.ident, **element}
        element |= {c: d[c] for c in ("consigne", "gabarit") if c in d}
        rendu[d["liste"]].append(element)
    return rendu
