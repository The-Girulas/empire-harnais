"""La carte née d'un irréversible relevé au classement (X64, R64 ; EX-107).

La fiche de classement (étape 1 du patron, `classement.md`, lue par patron/documents.py) porte
le champ `irreversibles`, « chaque acte sans retour » (patron/contrats.yaml:197). Chaque acte y
devient une carte pour le Monarque, une seule fois (« chaque irréversible a sa carte »,
carte.py:13-15) :
- la clé de l'acte est stable : l'origine (la carte ou la fiche du classement) et l'acte, ses
  blancs réduits. Elle est la clé d'idempotence de Hermes, et elle se relit dans toutes les
  cartes du board, archivées comprises : Hermes, lui, rendrait une carte neuve après un
  archivage (kanban_db.py:1226-1232). Un second passage ne crée donc rien ;
- la classe de l'acte est nommée d'après la table (table.py) : le marqueur du go
  (`irreversible.marqueur_go`, `[go:<classe>]`), sinon un mot de l'acte qui nomme une classe
  gardée par le Monarque, un de ses outils ou un de ses scripts ; sinon « non classé ». Les
  mots ne cherchent que les classes du Monarque : « commande », « script » ou « terminal »
  sont des mots courants, que le marqueur seul fait valoir ;
- aucun assigné : le répartiteur ne réclame que les cartes à assigné non nul (_has_spawnable,
  hermes_cli/kanban_db_dispatch.py:1792-1804). Ce module n'assigne jamais.

La voie native de création, Hermes v0.22.5, appelée par `poser` avec le module
`hermes_cli.kanban_db` (le plugin `empire`, ou le test frère sur le vrai code) :
1. `create_task` (hermes_cli/kanban_db.py:1156), sans assigné, avec la clé d'idempotence et
   `initial_status="blocked"` : la carte naît bloquée (kanban_db_graph.py:45-46), événements
   `created` puis `blocked` {reason: "initial_status"} (kanban_db.py:1284-1310) ;
2. `block_task(..., kind="needs_input")` (kanban_db.py:3124) : une carte bloquée sans type et
   sans run se classe sur place (3157-3171), `block_kind` needs_input, raison marquée
   `[go:<classe>]` quand la classe est connue.
Ce qui la montre au Monarque dans le Desktop : la colonne « Blocked » du Tableau
(hermes_cli/kanban_workflow.py:121 ; GET /board range chaque carte par statut,
plugins/kanban/dashboard/plugin_api.py:290-334, route 359), avec la pastille de son genre et l'aide
« The worker asked for human input. » (apps/desktop/src/plugins/kanban/board.tsx:208-214,
i18n.ts:352-354). La passerelle tient un blocage needs_input pour une décision du propriétaire,
pas pour un diagnostic (gateway/kanban_watchers_notifier.py:53-58) ; elle n'avertit que les
abonnés d'une carte (kanban_notify_subs, kanban_db.py:956) : la carte née n'en a aucun.

Aucun agent ne la lève : needs_input est toujours réservé au Monarque (attente.py,
deblocage.py). Levée par lui, ses événements portent le go de sa classe au sens de
carte.go_accorde. Limite : relier ce go à l'acte d'un worker demande qu'on lui confie la carte ;
ce module ne le fait pas (aucune assignation), l'essai isolé est en J2.

Le branchement (R64b). Hors des tests, `poser` a un seul appelant :
`branchement.kanban_task_completed`, que le plugin `empire` appelle à chaque fin de carte, après
l'observateur, dans son rappel de `kanban_task_completed`. À la fin d'une carte d'étape 1 du
patron, la fiche que nomme sa clôture est lue par `cartes_du_fichier` ; l'origine de la clé est
la carte close (`kanban:<board>/<carte>`). Une fiche absente ou illisible ne pose rien et se dit
au journal. Limite : le plugin `empire` n'est en service sur aucun profil avant les relèves ;
d'ici là, aucune clôture de production ne pose de carte. Et rien ne rattrape une clôture dont le
crochet n'est pas parti (branchement.py, « Limites » ; docs/irreversible.md).
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import yaml

from empire_harnais.irreversible import carte
from empire_harnais.irreversible.table import Classe, Table
from empire_harnais.patron.documents import ErreurDocument, lire_document

CHAMP = "irreversibles"  # patron/contrats.yaml:197
AUTEUR = "empire-irreversible"  # created_by de la carte, et acteur de sa naissance
PREFIXE_CLE = "empire:irreversible:"
GENRE = "needs_input"  # hermes_cli/kanban_db.py:110
TITRE_MAX = 120
LOT = 500  # paramètres par requête, sous la limite de SQLite
MOT = re.compile(r"[A-Za-z0-9_]+")


class ErreurClassement(ValueError):
    """La fiche de classement ne se lit pas comme une liste d'actes ; le message nomme le manque."""


class Kanban(Protocol):
    """Ce que `poser` emploie de hermes_cli.kanban_db (signatures de la v0.22.5)."""

    def create_task(self, conn: Any, **champs: Any) -> str: ...

    def block_task(self, conn: Any, task_id: str, **champs: Any) -> bool: ...


@dataclass(frozen=True)
class CarteNee:
    origine: str
    acte: str
    cle: str
    classe: str | None
    approbateur: str | None
    trouvee_par: str  # marqueur, nom, outil, script, aucune
    titre: str
    raison: str
    corps: str


@dataclass(frozen=True)
class Posee:
    cle: str
    carte: str
    classee: bool  # le blocage needs_input a pris (sinon la carte reste née bloquée, sans type)


# ---------------------------------------------------------------- la fiche


def _normal(acte: str) -> str:
    return " ".join(acte.split())


def actes(sortie: Any) -> list[str]:
    """Les actes sans retour d'une sortie d'étape 1, blancs réduits, sans doublon ;
    lève ErreurClassement si le champ manque ou n'est pas une liste de textes non vides."""
    if not isinstance(sortie, Mapping):
        raise ErreurClassement("sortie d'étape 1 attendue : un dictionnaire")
    if CHAMP not in sortie:
        raise ErreurClassement(f"champ {CHAMP} absent de la fiche de classement")
    brut = sortie[CHAMP]
    if brut is None:
        return []
    if not isinstance(brut, list):
        raise ErreurClassement(f"{CHAMP} : une liste de textes est attendue")
    vus: dict[str, None] = {}
    for i, element in enumerate(brut):
        texte = _normal(element) if isinstance(element, str) else ""
        if not texte:
            raise ErreurClassement(f"{CHAMP}[{i}] : un texte non vide est attendu")
        vus.setdefault(texte)
    return list(vus)


def cle(origine: str, acte: str) -> str:
    """La clé d'idempotence de l'acte : stable pour une origine et un acte, blancs réduits."""
    graine = f"{_normal(origine)}\n{_normal(acte)}".encode()
    return PREFIXE_CLE + hashlib.sha256(graine).hexdigest()[:32]


# ---------------------------------------------------------------- la classe


def _par_marqueur(acte: str, table: Table, reglages: dict) -> Classe | None:
    for classe in sorted(table.classes, key=lambda c: c.nom):
        if carte.marqueur(reglages, classe.nom) in acte:
            return classe
    return None


def _nommees(
    acte: str, classes: Iterable[Classe], table: Table
) -> list[tuple[Classe, str]]:
    """Les classes du Monarque qu'un mot de l'acte nomme : son nom, un outil, un script."""
    mots = set(MOT.findall(acte))
    trouvees = []
    for classe in classes:
        if classe.nom in mots:
            trouvees.append((classe, "nom"))
        elif any(table.classer(m) is classe for m in mots):
            trouvees.append((classe, "outil"))
        elif classe.script_nomme(acte):
            trouvees.append((classe, "script"))
    return trouvees


def classer(acte: str, table: Table, reglages: dict) -> tuple[Classe | None, str]:
    """La classe de l'acte d'après la table, et comment elle a été trouvée."""
    marquee = _par_marqueur(acte, table, reglages)
    if marquee is not None:
        return marquee, "marqueur"
    gardees = sorted(
        (c for c in table.classes if c.approbateur == "monarque"), key=lambda c: c.nom
    )
    trouvees = _nommees(acte, gardees, table)
    return trouvees[0] if trouvees else (None, "aucune")


# ---------------------------------------------------------------- la carte


def _titre(classe: Classe | None, acte: str) -> str:
    titre = f"Irréversible · {classe.nom if classe else 'non classé'} · {acte}"
    return titre if len(titre) <= TITRE_MAX else titre[: TITRE_MAX - 1].rstrip() + "…"


def _corps(champs: dict[str, Any], classe: Classe | None) -> str:
    """Le corps : un en-tête YAML (comme les cartes des playbooks), l'acte, sa classe."""
    entete = yaml.safe_dump(
        {
            k: champs[k]
            for k in ("origine", "cle", "classe", "approbateur", "trouvee_par")
        },
        sort_keys=False,
        allow_unicode=True,
    ).rstrip()
    if classe is None:
        portee = "Aucune classe de la table ne le nomme : le Monarque la nomme."
    else:
        portee = f"Classe « {classe.nom} » ({classe.nature}), approbateur : {classe.approbateur}."
    return "\n".join(
        [
            "---",
            "empire: irreversible-classement",
            entete,
            "---",
            "Acte sans retour relevé au classement :",
            "",
            champs["acte"],
            "",
            portee,
            "Cette carte n'est confiée à aucun worker. Aucun agent ne la lève : le Monarque "
            "la lève (oui) ou l'archive (non), depuis le Desktop ou son shell.",
        ]
    )


def nee(acte: str, origine: str, table: Table, reglages: dict) -> CarteNee:
    """La carte d'un acte : clé, classe, titre, raison du blocage needs_input, corps."""
    classe, par = classer(acte, table, reglages)
    marque = carte.marqueur(reglages, classe.nom) if classe else ""
    raison = acte if marque in acte else f"{marque} {acte}"  # le marqueur, une fois
    champs = {
        "origine": origine,
        "acte": acte,
        "cle": cle(origine, acte),
        "classe": classe.nom if classe else None,
        "approbateur": classe.approbateur if classe else None,
        "trouvee_par": par,
    }
    return CarteNee(
        **champs,
        titre=_titre(classe, acte),
        raison=raison,
        corps=_corps(champs, classe),
    )


def _origine(origine: Any) -> str:
    texte = _normal(origine) if isinstance(origine, str) else ""
    if not texte:
        raise ErreurClassement("origine du classement absente (la carte ou la fiche)")
    return texte


def cartes(
    sortie: Any, origine: Any, reglages: dict, table: Table | None = None
) -> list[CarteNee]:
    """Une carte par acte sans retour de la sortie d'étape 1 ; rien n'est écrit."""
    source = _origine(origine)
    table = table or Table.depuis_reglages(reglages)
    return [nee(a, source, table, reglages) for a in actes(sortie)]


def cartes_du_fichier(
    chemin: str | os.PathLike, origine: Any, reglages: dict, table: Table | None = None
) -> list[CarteNee]:
    """Les cartes d'une fiche `classement.md`, lue par patron/documents.py."""
    try:
        sortie = lire_document(chemin)
    except ErreurDocument as exc:
        raise ErreurClassement(str(exc)) from exc
    return cartes(sortie, origine, reglages, table)


# ---------------------------------------------------------------- le Tableau


def cles_presentes(conn: Any, cles: Iterable[str]) -> set[str]:
    """Les clés qu'une carte du board porte déjà, archivée ou non (lecture seule)."""
    voulues = list(dict.fromkeys(cles))
    trouvees: set[str] = set()
    for debut in range(0, len(voulues), LOT):
        lot = voulues[debut : debut + LOT]
        trous = ", ".join("?" * len(lot))
        sql = f"SELECT idempotency_key FROM tasks WHERE idempotency_key IN ({trous})"
        trouvees |= {str(r[0]) for r in conn.execute(sql, lot).fetchall()}
    return trouvees


def creer(kanban: Kanban, conn: Any, nee_: CarteNee, auteur: str = AUTEUR) -> Posee:
    """La carte par la voie native : née bloquée, sans assigné, puis classée needs_input."""
    ident = kanban.create_task(
        conn,
        title=nee_.titre,
        body=nee_.corps,
        assignee=None,
        created_by=auteur,
        idempotency_key=nee_.cle,
        initial_status="blocked",
    )
    classee = bool(kanban.block_task(conn, ident, reason=nee_.raison, kind=GENRE))
    return Posee(nee_.cle, str(ident), classee)


def poser(
    kanban: Kanban, conn: Any, nees: Iterable[CarteNee], auteur: str = AUTEUR
) -> list[Posee]:
    """Les cartes qui manquent au board, créées ; celles dont la clé y est déjà, sautées."""
    a_faire = list(nees)
    deja = cles_presentes(conn, (n.cle for n in a_faire))
    return [creer(kanban, conn, n, auteur) for n in a_faire if n.cle not in deja]


__all__ = [
    "AUTEUR",
    "CarteNee",
    "ErreurClassement",
    "Posee",
    "actes",
    "cartes",
    "cartes_du_fichier",
    "classer",
    "cle",
    "cles_presentes",
    "creer",
    "poser",
]
