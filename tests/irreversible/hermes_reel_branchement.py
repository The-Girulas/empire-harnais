"""Essai R64b dans le vrai Hermes : le branchement de la carte née du classement (B7). Exécuté
par l'interpréteur de la passerelle, jamais par pytest (test_hermes_reel.py le lance sous
sandbox-exec).

Usage : python -I -B hermes_reel_branchement.py <racine hermes-agent>
Variables : HERMES_HOME et HERMES_KANBAN_HOME temporaires ; le plugin `empire` du dépôt y est
copié tel quel et activé dans config.yaml, avec ses réglages `harnais_src` (le harnais entier)
et `empire_config` (test_hermes_reel.py, `preparer_empire`).

Le chemin du crochet, par le vrai code de Hermes v0.22.5 :
- le plugin `empire` est chargé par le chargeur réel (`discover_plugins`), qui lance son
  `register()` ;
- une carte d'étape 1 est créée par `create_task` (hermes_cli/kanban_db.py:1156), puis close
  par `complete_task` (2639-2742) : la fiche de classement est nommée dans les métadonnées du
  run de clôture (`metadata.patron.sortie` ; carte jamais prise, run fabriqué,
  `_synthesize_ended_run`, 1938-1972), et `kanban_task_completed` part vers les rappels du
  plugin (`_fire_task_hook`, 164-170, 2741 ; `hermes_cli.lifecycle.invoke_hook`,
  lifecycle.py:30-37) ;
- les cartes nées sont relues par `get_task` et dans `task_events` (kanban_db.py:893-900) ; le
  filtre du répartiteur est le vrai `_has_spawnable` (kanban_db_dispatch.py:1792-1804) ;
- un second passage : le même crochet, réémis par `invoke_hook` avec la même charge ;
- une carte d'une autre étape, puis une carte d'étape 1 dont la fiche manque, closes de même.
Imprime une ligne JSON. Aucun modèle n'est appelé.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

BOARD = "default"
CROCHET = "kanban_task_completed"
ACTES = (
    "[go:message_agent] écrire à l'avocat",
    "déposer la candidature par submit_external",
)
CLASSEMENT = (
    "---\ntitre: essai R64b\nirreversibles:\n"
    '  - "[go:message_agent] écrire à l\'avocat"\n'
    "  - déposer la candidature par submit_external\n---\nNotes.\n"
)
ENTETE_1 = "---\npatron:\n  etape: 1\n---\n\nClasser la demande.\n"
ENTETE_3 = "---\npatron:\n  etape: 3\n  niveau: operation\n---\n\nInventorier.\n"


def reglages_du_plugin() -> dict:
    import yaml

    fichier = Path(os.environ["HERMES_HOME"]) / "config.yaml"
    brut = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    return brut["plugins"]["entries"]["empire"]["settings"]


def etat_du_plugin(gestionnaire) -> dict:
    """Ce que le gestionnaire de plugins sait du plugin `empire` et de ses rappels de fin de
    carte (comme tests/portes/branchement_reel.py, `liste`)."""
    (plugin,) = [p for p in gestionnaire.list_plugins() if p.get("name") == "empire"]
    rappels = [
        f"{getattr(cb, '__module__', '?')}.{getattr(cb, '__qualname__', '?')}"
        for cb in gestionnaire._hooks.get(CROCHET, [])
    ]
    return {
        "enabled": plugin.get("enabled"),
        "error": plugin.get("error"),
        "rappels": rappels,
    }


def creer_et_clore(kb, kbc, titre: str, corps: str, fiche: Path) -> dict:
    """Une carte de `default`, close par le vrai `complete_task` : le crochet part de là."""
    with kbc.connect_closing(board=BOARD) as conn:
        carte = kb.create_task(
            conn, title=titre, body=corps, assignee="default", board=BOARD
        )
        clos = kb.complete_task(
            conn, carte, summary="fait", metadata={"patron": {"sortie": str(fiche)}}
        )
        run = conn.execute(
            "SELECT id FROM task_runs WHERE task_id = ? ORDER BY id DESC LIMIT 1",
            (carte,),
        ).fetchone()
    return {"carte": carte, "clos": bool(clos), "run": int(run[0]) if run else None}


def _acte(corps: str | None) -> int | None:
    trouves = [i for i, acte in enumerate(ACTES) if acte in (corps or "")]
    return trouves[0] if len(trouves) == 1 else None


def nees(kb, kbc, connues: set[str], prefixe: str) -> list[dict]:
    """Les cartes du board que l'essai n'a pas créées lui-même, telles que Hermes les rend."""
    vues = []
    with kbc.connect_closing(board=BOARD) as conn:
        lignes = conn.execute("SELECT id FROM tasks ORDER BY created_at, id").fetchall()
        for ident in [x[0] for x in lignes if x[0] not in connues]:
            tache = kb.get_task(conn, ident)
            evts = conn.execute(
                "SELECT kind, payload FROM task_events WHERE task_id = ? ORDER BY id",
                (ident,),
            ).fetchall()
            charges = [e[1] for e in evts if e[0] == "blocked"]
            bloques = [json.loads(brute) if brute else {} for brute in charges]
            vues.append(
                {
                    "acte": _acte(tache.body),
                    "statut": tache.status,
                    "assigne": tache.assignee,
                    "genre": tache.block_kind,
                    "cle_du_classement": str(tache.idempotency_key or "").startswith(
                        prefixe
                    ),
                    "nee_bloquee": bool(bloques)
                    and bloques[0].get("reason") == "initial_status",
                }
            )
    return vues


def main(racine: str) -> None:
    sys.path.insert(0, racine)
    from hermes_cli import plugins

    plugins.discover_plugins()
    plugin = etat_du_plugin(plugins.get_plugin_manager())
    # Le harnais entier, là où le plugin l'a déjà rendu importable (`harnais_src`).
    src = reglages_du_plugin()["harnais_src"]
    if src not in sys.path:
        sys.path.append(src)
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import kanban_db_dispatch as dispatch
    from hermes_cli.lifecycle import invoke_hook

    from empire_harnais.irreversible.classement import PREFIXE_CLE

    fiche = Path.cwd() / "classement.md"
    fiche.write_text(CLASSEMENT, encoding="utf-8")
    etape_1 = creer_et_clore(kb, kbc, "R64b étape 1", ENTETE_1, fiche)
    connues = {etape_1["carte"]}
    premier = nees(kb, kbc, connues, PREFIXE_CLE)
    invoke_hook(
        CROCHET, task_id=etape_1["carte"], profile_name="default", board=BOARD,
        assignee="default", run_id=etape_1["run"], summary="fait",
    )  # fmt: skip
    second = len(nees(kb, kbc, connues, PREFIXE_CLE))
    autre = creer_et_clore(kb, kbc, "R64b étape 3", ENTETE_3, fiche)
    connues.add(autre["carte"])
    apres_autre = len(nees(kb, kbc, connues, PREFIXE_CLE))
    absente = Path.cwd() / "absente" / "classement.md"
    sans = creer_et_clore(kb, kbc, "R64b fiche absente", ENTETE_1, absente)
    connues.add(sans["carte"])
    apres_sans = len(nees(kb, kbc, connues, PREFIXE_CLE))
    with kbc.connect_closing(board=BOARD) as conn:
        reclamees = bool(dispatch._has_spawnable(conn, "blocked"))
    print(json.dumps({
        "plugin": plugin,
        "clos": [etape_1["clos"], autre["clos"], sans["clos"]],
        "nees": premier,
        "comptes": {"second": second, "autre_etape": apres_autre, "fiche_absente": apres_sans},
        "reclamees": reclamees,
    }, default=str, ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1])
