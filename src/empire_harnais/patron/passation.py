"""La passation Kanban : où une carte porte son étape et sa sortie (préparation de R02).

Une carte n'a pas de champ « étape » écrivable dans Hermes v0.22.5 (`create_task` n'accepte
pas `current_step_key`, hermes_cli/kanban_db.py:1156-1170). Convention de l'Empire :

- l'étape et le niveau vivent dans le corps de la carte, écrit par l'orchestrateur à la
  création, en tête : un frontmatter `patron: {etape: N, niveau: ...}`. Le niveau est exigé
  dès l'étape 2 ; l'étape 1 le fixe (classement), sa carte peut ne pas le porter ;
- la sortie est un fichier Markdown à frontmatter, nommé par l'exécutant dans
  `kanban_complete` ou `kanban_request_review` : `metadata.patron.sortie`, sinon le premier
  `.md` de `artifacts` (Hermes replie `artifacts` dans `metadata["artifacts"]`,
  tools/kanban_tools.py:383-395).

Une seule forme de clôture, la même dans le skill du patron et `docs/portes.md` :
`artifacts: [<chemin de la sortie>]` et `metadata: {patron: {etape: N, sortie: <chemin>}}`, au
même chemin. Hermes efface l'espace de travail jetable à la clôture et n'en garde que ce que
nomme `artifacts`, copié à plat sous son seul nom : la porte de clôture refuse une sortie laissée
là sans y figurer (HQ-1, `portes/cloture.py`). Les fichiers que la sortie cite sous cet espace se
joignent aussi, chacun sous un nom distinct (HQ-11, `patron/jointes.py`).

L'étape et le niveau de la carte priment sur ce que dit la sortie : l'exécutant ne choisit
pas son contrôle. Un en-tête malformé (YAML illisible, clé `patron` sans étape entière de
1 à 12 ou sans niveau permis, clé `patron` hors de l'en-tête de tête) refuse la clôture :
il n'est jamais lu comme « hors patron » (R02). Hermes garde le corps tel quel
(hermes_cli/kanban_db.py:1273) : les lignes blanches de tête sont retirées avant lecture.
Le plugin `empire` (vague 2) appellera `verifier_passation` depuis un `pre_tool_call`.

J2 (A6-4) : l'en-tête peut nommer ses critères gelés, `criteres` (un chemin absolu) avec
`criteres_empreinte` (le SHA-256 du fichier, 64 caractères hexadécimaux) ; l'une sans l'autre, ou
d'une autre forme, lève EnteteInvalide. La porte `gel` les garde (`portes/gel.py`). Une sortie qui
porte `impossible: {raison, preuve}` (A6-5) se reconnaît par `sortie_impossible`.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from .controle_etape import controler_fichier, verifier_sortie
from .documents import ErreurDocument, extraire_frontmatter, lire_document
from .formes import g
from .seuils import NIVEAUX

ATTENDU = "un entier de 1 à 12 attendu"
NIVEAU_ATTENDU = f"un de {', '.join(NIVEAUX)} attendu"
# Lignes blanches et BOM avant l'en-tête : Hermes ne les retire pas.
BLANCS_DE_TETE = re.compile(r"\A[\s\ufeff]+")
# Une clé `patron` en début de ligne (citée ou non), hors de l'en-tête de tête.
CLE_EGAREE = re.compile(r"""^[ \t]*["']?patron["']?[ \t]*:""", re.MULTILINE)
# Le SHA-256 des critères gelés, en hexadécimal.
EMPREINTE = re.compile(r"[0-9a-fA-F]{64}")


class EnteteInvalide(ErreurDocument):
    """L'en-tête du corps de carte ne se lit pas, ou sa clé `patron` est mal formée ou égarée."""

    def __init__(self, raison: str) -> None:
        super().__init__(f"en-tête patron invalide : {raison}")


@dataclass(frozen=True)
class EnteteCarte:
    """Ce que la carte impose au contrôle : l'étape, le niveau (None à l'étape 1 seule), et ses
    critères gelés s'il y en a (le chemin absolu de leur fichier et son SHA-256)."""

    etape: int
    niveau: str | None
    criteres: str | None = None
    criteres_empreinte: str | None = None


def entete_de_carte(corps: str | None) -> EnteteCarte | None:
    """L'en-tête patron du corps de carte, ou None si la carte est hors patron.

    Hors patron : pas d'en-tête et aucune clé `patron` dans le corps, ou un en-tête sans
    clé `patron` ni clé égarée plus bas. Tout autre défaut lève EnteteInvalide.
    """
    corps = corps or ""
    texte = BLANCS_DE_TETE.sub("", corps)
    try:
        entete = extraire_frontmatter(texte)
    except ErreurDocument as e:
        raise EnteteInvalide(str(e)) from e
    if not entete or "patron" not in entete:
        _refuser_cle_egaree(corps)
        return None
    patron = entete["patron"]
    if not isinstance(patron, dict):
        raise EnteteInvalide(f"patron = {g(patron)}, un objet {{etape: N}} attendu")
    if "etape" not in patron:
        raise EnteteInvalide(f"patron.etape absent, {ATTENDU}")
    etape = _etape_valide(patron["etape"])
    return EnteteCarte(etape, _niveau_valide(patron, etape), *_gel_valide(patron))


def etape_de_carte(corps: str | None) -> int | None:
    """L'étape déclarée en tête du corps de carte, ou None si la carte est hors patron."""
    entete = entete_de_carte(corps)
    return entete.etape if entete else None


def _refuser_cle_egaree(corps: str) -> None:
    """Une clé `patron` hors de l'en-tête de tête : la carte se croit au patron, refusée."""
    m = CLE_EGAREE.search(corps)
    if m:
        ligne = corps.count("\n", 0, m.start()) + 1
        raise EnteteInvalide(
            f"clé patron hors de l'en-tête de tête (ligne {ligne}), "
            "l'en-tête doit ouvrir le corps"
        )


def _etape_valide(etape: object) -> int:
    """L'étape si c'est un entier de 1 à 12 ; sinon EnteteInvalide, avec le type en cause."""
    if isinstance(etape, int) and not isinstance(etape, bool) and 1 <= etape <= 12:
        return etape
    nature = {bool: "booléen", str: "texte", float: "nombre décimal"}.get(type(etape))
    quoi = f"{g(etape)} ({nature})" if nature else g(etape)
    raise EnteteInvalide(f"patron.etape = {quoi}, {ATTENDU}")


def _niveau_valide(patron: dict, etape: int) -> str | None:
    """Le niveau de la carte ; absent, permis à l'étape 1 seule (elle le fixe)."""
    if "niveau" not in patron or patron["niveau"] is None:
        if etape == 1:
            return None
        raise EnteteInvalide(f"patron.niveau absent, {NIVEAU_ATTENDU}")
    if patron["niveau"] not in NIVEAUX:
        raise EnteteInvalide(f"patron.niveau = {g(patron['niveau'])}, {NIVEAU_ATTENDU}")
    return patron["niveau"]


def _gel_valide(patron: dict) -> tuple[str | None, str | None]:
    """Les critères gelés (A6-4) : `criteres`, chemin absolu, avec `criteres_empreinte`, 64
    caractères hexadécimaux ; l'une sans l'autre, ou d'une autre forme, lève EnteteInvalide."""
    chemin, empreinte = patron.get("criteres"), patron.get("criteres_empreinte")
    if chemin is None and empreinte is None:
        return None, None
    if chemin is None or empreinte is None:
        manque = "criteres" if chemin is None else "criteres_empreinte"
        raise EnteteInvalide(
            f"patron.{manque} absent : criteres et criteres_empreinte vont ensemble"
        )
    if not isinstance(chemin, str) or not os.path.isabs(chemin):
        raise EnteteInvalide(f"patron.criteres = {g(chemin)}, un chemin absolu attendu")
    if not isinstance(empreinte, str) or not EMPREINTE.fullmatch(empreinte):
        raise EnteteInvalide(
            f"patron.criteres_empreinte = {g(empreinte)}, un SHA-256 de 64 caractères "
            "hexadécimaux attendu"
        )
    return chemin, empreinte.lower()


def sortie_impossible(arguments: dict[str, Any]) -> bool:
    """La sortie nommée dans les arguments de clôture dit-elle « impossible, voici pourquoi » ?"""
    chemin = chemin_sortie(arguments)
    if chemin is None:
        return False
    try:
        donnees = lire_document(chemin)
    except ErreurDocument:
        return False
    return isinstance(donnees, dict) and "impossible" in donnees


def chemin_sortie(arguments: dict[str, Any]) -> str | None:
    """Le chemin de la sortie nommé dans les arguments de clôture, ou None."""
    meta = (
        arguments.get("metadata") if isinstance(arguments.get("metadata"), dict) else {}
    )
    patron = meta.get("patron")
    if (
        isinstance(patron, dict)
        and isinstance(patron.get("sortie"), str)
        and patron["sortie"].strip()
    ):
        return patron["sortie"].strip()
    for artefacts in (arguments.get("artifacts"), meta.get("artifacts")):
        for a in artefacts if isinstance(artefacts, list) else []:
            if isinstance(a, str) and a.strip().lower().endswith(".md"):
                return a.strip()
    return None


def verifier_passation(
    corps: str | None, arguments: dict[str, Any], reglages: Any = None
) -> list[str]:
    """Les manques d'une clôture : vide si la carte est hors patron ou si sa sortie passe."""
    try:
        entete = entete_de_carte(corps)
    except EnteteInvalide as e:
        return [str(e)]
    if entete is None:
        return []
    chemin = chemin_sortie(arguments)
    if chemin is None:
        return [
            f"sortie absente : l'étape {entete.etape} exige son artefact "
            "(metadata.patron.sortie ou artifacts)"
        ]
    try:
        return controler_fichier(
            chemin, reglages, etape=entete.etape, niveau=entete.niveau
        ).manques
    except ErreurDocument as e:
        return [f"sortie illisible : {e}"]


def fille_permise(
    fiche: dict[str, Any] | None,
    reglages: Any = None,
    base: str | os.PathLike | None = None,
) -> list[str]:
    """V21-8, EX-105 : les manques qui interdisent une carte fille ; vide si la fiche de
    classement (étape 1) est complète. Aucune carte fille avant une fiche complète.

    `base` : le dossier d'origine de la fiche, contre lequel ses chemins relatifs se résolvent
    (le crochet du patron le passe ; sans lui, le répertoire courant)."""
    if fiche is None:
        return [
            "fiche de classement absente : aucune carte fille avant une fiche complète"
        ]
    return verifier_sortie(1, fiche, reglages, base=base)
