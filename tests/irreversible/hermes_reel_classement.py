"""Essai X64 dans le vrai Hermes : la carte née du classement. Exécuté par l'interpréteur de la
passerelle, jamais par pytest (test_hermes_reel.py le lance sous sandbox-exec).

Usage : python -I -B hermes_reel_classement.py <racine hermes-agent>
Variables : HERMES_HOME temporaire, dont config.yaml porte les réglages du plugin d'essai
(`harnais_src`, `empire_config`, test_hermes_reel.py, `preparer`).

- La fiche `classement.md` est lue par patron/documents.py, les cartes posées par
  irreversible/classement.py avec le vrai module `hermes_cli.kanban_db` : create_task
  (kanban_db.py:1156), block_task (3124, classement sur place 3157-3171), puis unblock_task
  (3560-3600, le Monarque hors de tout agent) et archive_task (3792).
- Le Tableau est une base à part (connect_closing avec db_path, kanban_db_connect.py:716-736,
  788-801), pour que le filtre du répartiteur ne voie que ces cartes : _has_spawnable
  (kanban_db_dispatch.py:1792-1804).
Imprime une ligne JSON. Aucun modèle n'est appelé, aucun crochet, aucune ligne de flux.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ORIGINE = "t_c1a55e01"
CLASSEMENT = (
    "---\ntitre: essai X64\nirreversibles:\n"
    '  - "[go:message_agent] écrire à l\'avocat"\n'
    "  - déposer la candidature par submit_external\n---\nNotes.\n"
)


def reglages_du_plugin() -> dict:
    import yaml

    fichier = Path(os.environ["HERMES_HOME"]) / "config.yaml"
    brut = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    return brut["plugins"]["entries"]["essai-irreversible"]["settings"]


def poser_et_relire(kb, kbc, base: Path, nees, vides) -> dict:
    from hermes_cli import kanban_db_dispatch as dispatch

    from empire_harnais.irreversible import classement

    with kbc.connect_closing(db_path=base) as conn:
        premier = classement.poser(kb, conn, nees)
        second = classement.poser(kb, conn, nees)
        vide = classement.poser(kb, conn, vides)
        cartes = [kb.get_task(conn, p.carte) for p in premier]
        bloquees = dispatch._has_spawnable(conn, "blocked")
    return {
        "premier": premier,
        "comptes": [len(second), len(vide)],
        "cartes": [{"statut": t.status, "assigne": t.assignee, "genre": t.block_kind,
                    "cle": t.idempotency_key, "auteur": t.created_by} for t in cartes],
        "bloquees": bloquees,
    }  # fmt: skip


def lever_et_archiver(kb, kbc, base: Path, ids: list[str], nees) -> dict:
    """Le Monarque lève la première carte et archive la seconde ; un passage de plus."""
    from hermes_cli import kanban_db_dispatch as dispatch

    from empire_harnais.irreversible import classement

    with kbc.connect_closing(db_path=base) as conn:
        leve = kb.unblock_task(conn, ids[0])
        pretes = dispatch._has_spawnable(conn, "ready")
        archive = kb.archive_task(conn, ids[1])
        apres = classement.poser(kb, conn, nees)
        total = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    return {"leve": leve, "pretes": pretes, "archive": archive, "apres_archive": len(apres),
            "total": total}  # fmt: skip


def main(racine: str) -> None:
    sys.path.insert(0, racine)
    reglages_plugin = reglages_du_plugin()
    # La copie réduite du harnais (test_hermes_reel.py, harnais_reduit), avant tout autre.
    sys.path.insert(0, reglages_plugin["harnais_src"])
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    from empire_harnais import config
    from empire_harnais.irreversible import attente, carte, classement

    reglages = config.charger(reglages_plugin["empire_config"])
    fiche = Path.cwd() / "classement.md"
    fiche.write_text(CLASSEMENT, encoding="utf-8")
    nees = classement.cartes_du_fichier(fiche, ORIGINE, reglages)
    vides = classement.cartes({"irreversibles": []}, ORIGINE, reglages)
    base = Path.cwd() / "x64" / "kanban.db"
    pose = poser_et_relire(kb, kbc, base, nees, vides)
    ids = [p.carte for p in pose["premier"]]
    attendues, _ = attente.etat(reglages, {"HERMES_KANBAN_DB": str(base)}, ids)
    raisons = [
        next(c.get("reason") for s, c, _ in reversed(carte.evenements(base, t, 200)) if s == "blocked")
        for t in ids
    ]  # fmt: skip
    suite = lever_et_archiver(kb, kbc, base, ids, nees)
    evts = carte.evenements(base, ids[0], 200)
    maintenant = int(time.time())
    go = [
        carte.go_accorde(evts, carte.marqueur(reglages, nom), maintenant, None)
        for nom in ("message_agent", "depot_ats")
    ]
    print(json.dumps({
        "premier": [[p.cle, p.classee] for p in pose["premier"]],
        "cles": [n.cle for n in nees],
        "comptes": pose["comptes"],
        "cartes": pose["cartes"],
        "raisons": raisons,
        "reclamees": [pose["bloquees"], suite["pretes"]],
        "attendues": attendues == sorted(ids),
        "suite": suite,
        "go": go,
    }, default=str, ensure_ascii=False))  # fmt: skip


if __name__ == "__main__":
    main(sys.argv[1])
