"""Le registre des ajouts de l'Armurerie et l'audit de deux catalogues (C3-13 à C3-16 ; R44).

Le registre est un registre Markdown du vault : l'en-tête de docs/INTERFACES.md, § 5 (au moins
`registre` et `redacteur`), puis des entrées `## <id> · <titre>` suivies d'un bloc YAML, lues par
`registres.entrees`. Les champs d'une entrée, tous exigés :
- `id` et `date` ;
- `arme` : `<type>:<profil>:<nom>`, son type parmi les sept ;
- `justification` : `registre`, `entree` et `motif`, l'entrée du registre des manques ou des
  problèmes que l'ajout comble ([source privée]) ;
- `issue` : une étape de `extensions.armurerie.regle` ; `regle` : chaque étape, jusqu'à `issue`
  comprise et dans l'ordre de la liste, porte un texte non vide ;
- `examen` : `source`, `licence` et `acces` ;
- `essai` : `mode` (`ombre` ou `banc`) et `preuve` ;
- `statut` : une valeur de `STATUTS`.

Un manque se nomme par le chemin pointé du champ (`examen.licence`, `regle.chercher`).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.registres.entrees import Entree, entrees
from empire_harnais.registres.redacteur import EnteteIllisible, extraire_entete

from .commun import TYPES, ErreurUsage, Illisible, lire_texte, texte_non_vide

STATUTS = ("en_service", "en_essai", "en_ombre", "a_retirer", "retiree")
MODES_ESSAI = ("ombre", "banc")
CHAMPS_JUSTIFICATION = ("registre", "entree", "motif")
CHAMPS_EXAMEN = ("source", "licence", "acces")
ENTETE_EXIGEE = ("registre", "redacteur")


@dataclass(frozen=True)
class Jugee:
    """Une entrée du registre et ses manques : `(champ, detail)`."""

    ident: str
    arme: str | None
    manques: tuple[tuple[str, str], ...]


# ---------------------------------------------------------------- la lecture


def lire_registre(fichier: Path) -> list[Entree]:
    """Les entrées d'un registre ; un fichier sans en-tête de registre est une erreur d'usage."""
    try:
        contenu = lire_texte(fichier)
    except Illisible as e:
        raise ErreurUsage(f"--registre : {e}") from e
    try:
        entete = extraire_entete(contenu)
    except EnteteIllisible as e:
        raise ErreurUsage(f"--registre : {fichier} : {e}") from e
    if entete is None or any(not entete.get(c) for c in ENTETE_EXIGEE):
        raise ErreurUsage(
            f"--registre : {fichier} n'a pas d'en-tête de registre "
            "(docs/INTERFACES.md, § 5 : registre et redacteur au moins)"
        )
    return entrees(contenu)


# ---------------------------------------------------------------- le jugement d'une entrée


def _date(valeur: Any) -> bool:
    if isinstance(valeur, dt.date):
        return True
    if not isinstance(valeur, str):
        return False
    try:
        dt.date.fromisoformat(valeur.strip())
    except ValueError:
        return False
    return True


def _arme(valeur: Any) -> str | None:
    """Le défaut d'un `id` d'arme, ou None s'il est bien formé."""
    if not texte_non_vide(valeur):
        return "absente"
    parties = valeur.strip().split(":", 2)
    if len(parties) != 3 or not all(p.strip() for p in parties):
        return f"« {valeur} » : <type>:<profil>:<nom> attendu"
    if parties[0] not in TYPES:
        return f"« {valeur} » : type parmi {', '.join(TYPES)}"
    return None


def _table(
    donnees: dict[str, Any], champ: str, sous_champs: tuple[str, ...]
) -> list[tuple[str, str]]:
    table = donnees.get(champ)
    if not isinstance(table, dict):
        return [(champ, f"une table {', '.join(sous_champs)} est attendue")]
    return [
        (f"{champ}.{c}", "texte absent")
        for c in sous_champs
        if not texte_non_vide(table.get(c))
    ]


def _regle(donnees: dict[str, Any], regle: tuple[str, ...]) -> list[tuple[str, str]]:
    issue = donnees.get("issue")
    if not texte_non_vide(issue):
        return [("issue", "absente")]
    if issue.strip() not in regle:
        return [("issue", f"« {issue} » hors de la règle ({', '.join(regle)})")]
    table = donnees.get("regle")
    if not isinstance(table, dict):
        return [("regle", f"une table des étapes ({', '.join(regle)}) est attendue")]
    etapes = regle[: regle.index(issue.strip()) + 1]
    return [
        (f"regle.{e}", "texte absent")
        for e in etapes
        if not texte_non_vide(table.get(e))
    ]


def _essai(donnees: dict[str, Any]) -> list[tuple[str, str]]:
    essai = donnees.get("essai")
    if not isinstance(essai, dict):
        return [("essai", "une table mode, preuve est attendue")]
    manques = []
    if essai.get("mode") not in MODES_ESSAI:
        manques.append(
            (
                "essai.mode",
                f"parmi {', '.join(MODES_ESSAI)} (reçu : {essai.get('mode')!r})",
            )
        )
    if not texte_non_vide(essai.get("preuve")):
        manques.append(("essai.preuve", "texte absent"))
    return manques


def manques_entree(
    donnees: dict[str, Any], regle: tuple[str, ...]
) -> list[tuple[str, str]]:
    """Les manques d'une entrée, dans l'ordre des champs."""
    manques: list[tuple[str, str]] = []
    if donnees.get("id") in (None, "") or not isinstance(donnees.get("id"), str | int):
        manques.append(("id", "absent"))
    if not _date(donnees.get("date")):
        manques.append(("date", "absente ou hors de la forme AAAA-MM-JJ"))
    defaut = _arme(donnees.get("arme"))
    if defaut:
        manques.append(("arme", defaut))
    manques += _table(donnees, "justification", CHAMPS_JUSTIFICATION)
    manques += _regle(donnees, regle)
    manques += _table(donnees, "examen", CHAMPS_EXAMEN)
    manques += _essai(donnees)
    if donnees.get("statut") not in STATUTS:
        manques.append(
            ("statut", f"parmi {', '.join(STATUTS)} (reçu : {donnees.get('statut')!r})")
        )
    return manques


def juger(liste: list[Entree], regle: tuple[str, ...]) -> list[Jugee]:
    """Chaque entrée jugée ; un identifiant en double est un manque de la seconde."""
    jugees: list[Jugee] = []
    vus: dict[str, int] = {}
    for e in liste:
        if e.donnees is None:
            jugees.append(
                Jugee(e.ident, None, (("bloc", e.erreur or "bloc YAML illisible"),))
            )
            continue
        manques = manques_entree(e.donnees, regle)
        if e.ident in vus:
            manques.append(("id", f"identifiant en double (déjà ligne {vus[e.ident]})"))
        vus.setdefault(e.ident, e.ligne)
        arme = e.donnees.get("arme")
        jugees.append(
            Jugee(
                e.ident, arme.strip() if texte_non_vide(arme) else None, tuple(manques)
            )
        )
    return jugees


def manques_json(jugees: list[Jugee]) -> list[dict[str, str]]:
    return [
        {"entree": j.ident, "champ": c, "detail": d}
        for j in jugees
        for c, d in j.manques
    ]


def lignes_manques(manques: list[dict[str, str]]) -> list[str]:
    return [f"{m['entree']} : {m['champ']} : {m['detail']}" for m in manques]


# ---------------------------------------------------------------- controle-ajouts et audit


def controle(fichier: Path, regle: tuple[str, ...]) -> dict[str, Any]:
    """Le document de `controle-ajouts --json`."""
    jugees = juger(lire_registre(fichier), regle)
    return {"entrees": len(jugees), "manques": manques_json(jugees)}


def audit(
    avant: dict[str, Any], apres: dict[str, Any], fichier: Path, regle: tuple[str, ...]
) -> dict[str, Any]:
    """Le document de `audit --json` : un ajout est tracé si une entrée complète le nomme."""
    ids_avant = {a["id"] for a in avant["armes"]}
    ids_apres = {a["id"] for a in apres["armes"]}
    jugees = juger(lire_registre(fichier), regle)
    ajouts = sorted(ids_apres - ids_avant)
    non_traces = []
    fautives: list[Jugee] = []
    for ident in ajouts:
        nommantes = [j for j in jugees if j.arme == ident]
        if not any(not j.manques for j in nommantes):
            non_traces.append(ident)
            fautives += [j for j in nommantes if j not in fautives]
    return {
        "ajouts": ajouts,
        "retraits": sorted(ids_avant - ids_apres),
        "non_traces": non_traces,
        "manques": manques_json(fautives),
    }


def lignes_audit(document: dict[str, Any]) -> list[str]:
    lignes = [f"ajout non tracé : {i}" for i in document["non_traces"]]
    lignes += lignes_manques(document["manques"])
    traces = [i for i in document["ajouts"] if i not in document["non_traces"]]
    lignes += [f"ajout tracé : {i}" for i in traces]
    lignes += [f"retrait : {i}" for i in document["retraits"]]
    lignes.append(
        f"{len(document['ajouts'])} ajouts, {len(document['non_traces'])} non tracés, "
        f"{len(document['retraits'])} retraits"
    )
    return lignes
