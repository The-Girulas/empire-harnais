"""Le disjoncteur de « stale » : les faits de Hermes v0.22.5 qu'il suit.

- Un run « stale » se clôt `outcome='stale'` et rend la carte à sa phase d'origine ; il ne
  compte pas comme échec (`_record_task_failure` n'est pas appelé) : le disjoncteur de Hermes
  (`failure_limit`) ne le voit jamais (hermes_cli/kanban_db_dispatch.py:752-852, docstring 763-766).
  Essai du 28/10 : 34 « stale » de suite sur une carte, jamais bloquée ([source privée]).
- Bloquer (`block_task`, kanban_db.py:3124-3215) fait passer une carte `running` ou `ready` en
  `blocked` (garde 3197) : le run en cours se clôt en `blocked`, ou un run est fabriqué quand la
  carte attend (une raison est donnée) ; la série est rompue. Seule autre voie : une carte déjà
  `blocked`, garée sans type par le disjoncteur d'échecs (block_kind NULL, sans run vivant), est
  classée sur place quand un type est donné (3150-3171). L'observateur ne bloque qu'une carte
  `running` ou `ready` : une carte du disjoncteur d'échecs n'est plus dans la boucle.
- Un même blocage après un déblocage (même type, `None` compris) compte une récidive ; à
  `BLOCK_RECURRENCE_LIMIT` (2, kanban_db.py:114) la carte part en triage (3238-3243), où le
  décomposeur automatique de la production la prendrait (appel de modèle). Un autre type que
  celui gardé par la carte remet la récidive à 1 (3238) : l'observateur bloque alors avec un type
  de blocage humain (`--kind`, kanban_parser.py:315-325), la carte va en `blocked`, jamais en triage.
"""

from __future__ import annotations

from empire_harnais.observateur.kanban import Carte, Run

LIMITE_RECIDIVE = 2  # BLOCK_RECURRENCE_LIMIT, hermes_cli/kanban_db.py:114
TYPE_DE_BLOCAGE = (
    None  # `hermes kanban block` sans --kind (hermes_cli/kanban_parser.py:315-325)
)
# Les types qui vont en `blocked` pour un humain (kanban_parser.py:319-325). `capability` d'abord :
# le notificateur de la passerelle tient tout blocage autre que `needs_input` pour une attention
# d'infrastructure, `needs_input` pour une décision du maître (gateway/kanban_watchers_notifier.py:
# 53-59) ; une carte figée relève de l'infrastructure.
TYPES_DE_REPLI = ("capability", "needs_input")
STATUTS_BLOCABLES = ("running", "ready")  # block_task, kanban_db.py:3197


def serie_stale(runs: list[Run]) -> list[Run]:
    """Les runs clos « stale » à la suite, en fin d'historique ; le run en cours ne compte pas,
    tout autre run clos (fini, planté, bloqué…) rompt la série."""
    clos = [r for r in runs if r.fin is not None]
    serie: list[Run] = []
    for run in reversed(clos):
        if run.outcome != "stale":
            break
        serie.append(run)
    return list(reversed(serie))


def bloquerait_en_triage(carte: Carte, kind: str | None = TYPE_DE_BLOCAGE) -> bool:
    """Vrai si un blocage de ce type enverrait la carte en triage (`_route_block`)."""
    recidive = carte.block_recurrences + 1 if carte.block_kind == kind else 1
    return recidive >= LIMITE_RECIDIVE


def type_de_blocage(carte: Carte) -> str | None:
    """Sans type tant que cela ne part pas en triage ; sinon le premier type de repli autre que
    celui de la carte (sa récidive repart à 1). Des deux types de repli, l'un au moins diffère
    du type gardé : avec une limite de 2, un blocage hors triage existe toujours."""
    return next(
        kind
        for kind in (TYPE_DE_BLOCAGE, *TYPES_DE_REPLI)
        if not bloquerait_en_triage(carte, kind)
    )
