"""instancier-playbook : le plan des commandes `hermes kanban create` (rien n'est lancé ici).

Faits Hermes v0.22.5 (~/.hermes/hermes-agent) sur lesquels repose ce plan :
- `hermes kanban --board <slug> create <titre> …` : le board se choisit au niveau de
  `kanban`, pas de `create` (hermes_cli/kanban_parser.py:470 ; kanban.py:161-176) ; sans
  `--board`, Hermes prend le board courant, qui peut être `default` (kanban_db.py:423-460).
  Le plan nomme donc toujours son board.
- `--idempotency-key` : une carte non archivée qui porte déjà la clé est rendue au lieu
  d'un doublon (kanban_db.py:1175-1176, 1224-1232) ; la base est propre à chaque board
  (kanban_db.py:1-12). Une carte archivée ne compte plus : relancer en crée une neuve.
  L'exécution (verrou compris) est dans executer.py.
- Jamais `--triage` : le décomposeur automatique ne prend que les cartes en triage
  (config_defaults.py:1953-1955) ; sans `--triage` ni `--initial-status`, une carte naît
  `ready` ou `todo` (kanban_db_graph.py:45-51).
- `--initial-status blocked` écrit un événement `blocked` (kanban_db.py:1304-1310) qui rend
  le blocage collant : `recompute_ready` ne la promeut pas (kanban_db.py:1977-1995,
  2058-2060) ; seul un `unblock` la libère. C'est la porte du Monarque. On n'ajoute jamais
  `kanban block --kind needs_input` : un même blocage répété après déblocage envoie la
  carte en triage (kanban_db.py:864-876, 3238-3243 ; BLOCK_RECURRENCE_LIMIT = 2, ligne 114).
- Écart à la section XX, à trancher en vague 2 (R64) : `monarque: true` y vaut un
  `kanban_block` de type `needs_input`. La carte naît ici bloquée sans type : `create` ne
  peut pas typer (`block_kind` est absent de l'INSERT, kanban_db.py:1260-1281), ce qui
  évite toute course avec le dispatcher et laisse le compteur de récidive à 0. Typer
  ensuite une carte bloquée sans type est possible (block_task, kanban_db.py:3135-3171),
  mais le compteur passe à 1.
- Le plan s'affiche partout ; seul `--executer` exige d'être hors d'un worker Kanban
  (executer.py).
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.marechale import instance as jetons
from empire_harnais.playbooks import reglages as R
from empire_harnais.playbooks.forme import cartes_de, cartes_de_branche
from empire_harnais.playbooks.graphe import ordre_topologique, parents_connus
from empire_harnais.playbooks.profils import normaliser
from empire_harnais.playbooks.roles import resoudre
from empire_harnais.playbooks.valider import JETON, valider

# Grammaire d'un slug de board, hermes_cli/kanban_db.py:373.
BOARD = re.compile(r"^[a-z0-9][a-z0-9\-_]{0,63}$")
INSTANCE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
PARTIES_CLE = ("playbook", "instance", "carte")


class Refus(Exception):
    """Instanciation refusée ; `manques` dit pourquoi, une ligne par manque."""

    def __init__(self, manques: Iterable[str]):
        self.manques = list(manques)
        super().__init__("\n".join(self.manques))


@dataclass(frozen=True)
class Commande:
    """Une commande `hermes kanban create` ; les `--parent` viennent à la résolution."""

    carte: str
    cle: str
    parents: tuple[str, ...]
    argv: tuple[str, ...]

    def resoudre(self, ids: Mapping[str, str]) -> list[str]:
        return [*self.argv, *(x for p in self.parents for x in ("--parent", ids[p]))]

    def afficher(self) -> str:
        return shlex.join(self.resoudre({p: f"<id de {p}>" for p in self.parents}))


@dataclass(frozen=True)
class Plan:
    playbook: str
    version: int
    instance: str
    board: str
    commandes: tuple[Commande, ...]


def planifier(
    playbook: Mapping[str, Any],
    *,
    instance: str,
    board: str,
    profils: Iterable[str],
    parametres: Mapping[str, str] | None = None,
    branches: Iterable[str] = (),
    production: bool = False,
    bloquees: bool = False,
    reglages: dict[str, Any] | None = None,
) -> Plan:
    """Le plan de création des cartes, dans l'ordre des dépendances. N'exécute rien."""
    manques = valider(playbook, profils, reglages)
    if manques:
        raise Refus(manques)
    slug = str(board).strip().lower()
    valeurs, m_valeurs = _valeurs(playbook, parametres or {})
    choisies, m_branches = _branches_choisies(playbook, list(branches))
    manques = [
        *_controle_board(board, slug, production, reglages),
        *_controle_instance(instance),
        *_controle_cle(reglages),
        *m_valeurs,
        *m_branches,
    ]
    if manques:
        raise Refus(manques)
    de_branche = cartes_de_branche(playbook)
    retenues = [
        c
        for c in cartes_de(playbook)
        if c["id"] not in de_branche or c["id"] in choisies
    ]
    contexte = {
        "pb": playbook,
        "instance": instance,
        "board": slug,
        "valeurs": valeurs,
        "bloquees": bloquees,
        "reglages": reglages,
        "branches": de_branche,
    }
    commandes = tuple(_commande(c, contexte) for c in ordre_topologique(retenues))
    return Plan(playbook["playbook"], playbook["version"], instance, slug, commandes)


def _controle_board(
    board: str, slug: str, production: bool, reglages: dict | None
) -> list[str]:
    if not BOARD.match(slug):
        return [f"board « {board} » : slug invalide (minuscules, chiffres, - et _)"]
    # La clé unique du socle, partagée avec le garde (docs/INTERFACES.md, § 2).
    cle = config.CLE_BOARDS_PRODUCTION
    boards = config.valeur(reglages or {}, cle, config.du_socle(cle))
    proteges = {str(b).strip().lower() for b in boards or []}
    if slug in proteges and not production:
        return [f"board « {slug} » : board de production, --production requis"]
    return []


def _controle_instance(instance: str) -> list[str]:
    if isinstance(instance, str) and INSTANCE.match(instance):
        return []
    return [f"instance « {instance} » invalide (minuscules, chiffres, ., - et _)"]


def _controle_cle(reglages: dict | None) -> list[str]:
    """Une clé qui perdrait une partie ferait partager leurs cartes à deux instances."""
    parties = list(R.lire(reglages, "cle_idempotence") or [])
    if sorted(parties) == sorted(PARTIES_CLE):
        return []
    return [
        "réglage playbooks.cle_idempotence : playbook, instance et carte attendus, une fois chacun"
    ]


def _cle(
    pb: Mapping[str, Any],
    instance: str,
    carte: Mapping[str, Any],
    reglages: dict | None,
) -> str:
    """`<prefixe>:` puis les parties dans l'ordre du réglage `cle_idempotence`."""
    valeurs = {"playbook": pb["playbook"], "instance": instance, "carte": carte["id"]}
    parties = [valeurs[p] for p in R.lire(reglages, "cle_idempotence")]
    return ":".join([str(R.lire(reglages, "prefixe_cle")), *parties])


def _valeurs(
    pb: Mapping[str, Any], donnees: Mapping[str, str]
) -> tuple[dict[str, str], list[str]]:
    """Seuls les paramètres déclarés varient : défaut, sinon requis."""
    declares = pb.get("parametres") or {}
    manques = [f"paramètre « {k} » non déclaré" for k in donnees if k not in declares]
    valeurs: dict[str, str] = {}
    for nom, spec in declares.items():
        spec = spec or {}
        if nom in donnees:
            valeurs[nom] = str(donnees[nom])
        elif "defaut" in spec:
            valeurs[nom] = str(spec["defaut"])
        elif spec.get("requis") is True:
            manques.append(f"paramètre « {nom} » requis")
    return valeurs, manques


def _branches_choisies(
    pb: Mapping[str, Any], demandees: list[str]
) -> tuple[set[str], list[str]]:
    de_branche = cartes_de_branche(pb)
    manques = [
        f"branche « {b} » : aucune branche n'ajoute cette carte"
        for b in demandees
        if b not in de_branche
    ]
    index = {c["id"]: c for c in cartes_de(pb)}
    for b in demandees:
        manques += [
            f"branche « {b} » : sa carte parente « {p} » est une branche non choisie"
            for p in parents_connus(index.get(b, {}), index)
            if p in de_branche and p not in demandees
        ]
    return set(demandees), manques


def _remplir(texte: str, valeurs: Mapping[str, str]) -> str:
    def un(m: re.Match[str]) -> str:
        if m.group(1) not in valeurs:
            raise Refus(
                [f"paramètre « {m.group(1)} » sans valeur (ni donné, ni défaut)"]
            )
        return valeurs[m.group(1)]

    return JETON.sub(un, texte)


def _commande(carte: Mapping[str, Any], ctx: Mapping[str, Any]) -> Commande:
    pb, reglages = ctx["pb"], ctx["reglages"]
    cle = _cle(pb, ctx["instance"], carte, reglages)
    assignee = resoudre(carte["assignee"], reglages)
    titre = _remplir(
        _jetons(
            carte.get("titre")
            or f"{pb['playbook']} · {carte['id']} · {ctx['instance']}",
            reglages,
            assignee,
        ),
        ctx["valeurs"],
    )
    if titre.startswith("-") or "\n" in titre or not titre.strip():
        raise Refus(
            [f"carte « {carte['id']} » : titre « {titre} » invalide après remplissage"]
        )
    argv = [
        *R.commande_hermes(reglages),
        "-p",
        normaliser(R.profil(reglages)),
        "kanban",
        "--board",
        ctx["board"],
        "create",
        titre,
        "--assignee",
        normaliser(assignee),
        "--idempotency-key",
        cle,
        "--created-by",
        str(R.lire(reglages, "auteur")),
        "--body=" + _corps(carte, ctx, cle, assignee),
        *_options(carte, ctx["valeurs"]),
    ]
    if carte.get("monarque") is True or ctx["bloquees"]:
        argv += ["--initial-status", "blocked"]
    argv.append("--json")
    # La validation a garanti que chaque parent existe et qu'il est dans le plan.
    return Commande(carte["id"], cle, tuple(carte.get("parents") or ()), tuple(argv))


def _options(carte: Mapping[str, Any], valeurs: Mapping[str, str]) -> list[str]:
    """Les champs du playbook vers les options de `kanban create` (architecture, section XX)."""
    argv: list[str] = []
    for skill in carte.get("skills") or []:
        argv += ["--skill", skill]
    if carte.get("goal_mode") is True:
        argv.append("--goal")
        if carte.get("goal_max_turns"):
            argv += ["--goal-max-turns", str(carte["goal_max_turns"])]
    if carte.get("modele"):
        argv += ["--model", carte["modele"]]
    if carte.get("provider"):
        argv += ["--provider", carte["provider"]]
    if carte.get("duree_max") is not None:
        argv += ["--max-runtime", str(carte["duree_max"]).strip().lower()]
    if carte.get("dossier"):
        argv += ["--workspace", "dir:" + _dossier(carte, valeurs)]
    return argv


def _dossier(carte: Mapping[str, Any], valeurs: Mapping[str, str]) -> str:
    """Le dossier rempli. Validé absolu et sans « .. » (forme.py) ; seul un paramètre
    pourrait encore le faire remonter hors de sa base : refusé."""
    rempli = _remplir(carte["dossier"], valeurs)
    if ".." in Path(rempli).parts:
        raise Refus(
            [
                f"carte « {carte['id']} » : dossier « {rempli} » remonte (« .. ») "
                "après remplissage"
            ]
        )
    return str(Path(rempli).expanduser())


def _jetons(texte: str, reglages: dict[str, Any] | None, assignee: str) -> str:
    """Rend `{{appel}}` et `{{nom}}` pour l'assignee, avant les paramètres (V2-8, V28-13). Un
    jeton qui ne se rend pas est un refus, la clé absente nommée."""
    rendu = jetons.rendre(texte, reglages or {}, assignee)
    if rendu.texte is None:
        raise Refus(list(rendu.motifs))
    return rendu.texte


def _corps(
    carte: Mapping[str, Any], ctx: Mapping[str, Any], cle: str, assignee: str
) -> str:
    """Le corps porte le playbook et l'étape, en en-tête YAML (architecture, section XX)."""
    pb = ctx["pb"]
    meta = {
        "playbook": pb["playbook"],
        "version": pb["version"],
        "instance": ctx["instance"],
        "carte": carte["id"],
        "etape": carte["etape"],
        "porte": carte.get("porte"),
        "monarque": carte.get("monarque") is True,
        "emergente": carte.get("emergente") is True,
        "cle": cle,
        "parametres": dict(ctx["valeurs"]),
    }
    if carte["id"] in ctx["branches"]:
        meta["branche"] = ctx["branches"][carte["id"]]
    entete = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).rstrip()
    lignes = [
        "---",
        entete,
        "---",
        f"Carte « {carte['id']} » du playbook « {pb['playbook']} » "
        f"(version {pb['version']}), instance « {ctx['instance']} ».",
    ]
    criteres = [
        _remplir(_jetons(c, ctx["reglages"], assignee), ctx["valeurs"])
        for c in carte.get("criteres") or []
    ]
    if criteres:
        lignes += ["", "Critères :", *(f"- {c}" for c in criteres)]
    return "\n".join(lignes) + "\n"
