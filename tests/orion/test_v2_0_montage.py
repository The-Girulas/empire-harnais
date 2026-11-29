"""Le montage des tests de V2-0 : orion lit une copie et sert un instantané complet.

Spécification : `[source privée]` de la campagne. Ce fichier ne porte aucun
test : il bâtit les scènes. Tout chemin est sous `tmp_path` ; l'état des routines aussi
(`XDG_STATE_HOME` posé par `poser_etat`). Les modules du paquet sont importés à l'appel
(`M.module`), comme dans les tests d'A1.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from empire_harnais.patron import contrats

from . import montage_fin_a1 as M

SENTINELLE = "SENTINELLE-V20"
ECHEANCE = "2026-11-25"
LIENS_SQL = (
    "CREATE TABLE IF NOT EXISTS task_links ("
    "parent_id TEXT NOT NULL, child_id TEXT NOT NULL, PRIMARY KEY (parent_id, child_id));"
)
CLES_SOURCE = {"statut", "lu_a", "heure", "age_s", "valeur", "raison"}
CLES_LISTE_A1 = {"id", "titre", "statut", "assigne", "projet", "tenant", "porte"}
CLES_ATTENTE_A1 = {"id", "titre", "statut", "raison"}
CLES_TABLEAU_A1 = {
    "cartes",
    "ouvertes",
    "par_statut",
    "par_assigne",
    "attente",
    "liste",
}
NEUVES = ("routines", "effet", "projets")


def reglages(
    tmp_path: Path,
    orion: dict[str, Any] | None = None,
    complet: bool | None = True,
    **autres,
) -> dict:
    """Les réglages d'A1 (`M.reglages`), `orion.complet` posé sauf s'il vaut None."""
    ajout: dict[str, Any] = {} if complet is None else {"complet": complet}
    return M.reglages(tmp_path, M.fusion(ajout, orion or {}), **autres)


def poser_etat(monkeypatch, tmp_path: Path) -> Path:
    """L'état des routines sous `tmp_path`, jamais sous `~/.local/state`."""
    dossier = tmp_path / "etat-xdg"
    dossier.mkdir(exist_ok=True)
    monkeypatch.setenv("XDG_STATE_HOME", str(dossier))
    return dossier


def epoque(minutes_avant: float, base: datetime = M.MAINTENANT) -> int:
    return int((base - timedelta(minutes=minutes_avant)).timestamp())


# ---------------------------------------------------------------- le Tableau


def board(tmp_path: Path, nom: str = "default") -> Path:
    chemin = M.board(tmp_path, nom)
    with closing(sqlite3.connect(chemin)) as con:
        con.executescript(LIENS_SQL)
        con.commit()
    return chemin


def lien(db: Path, parent: str, enfant: str) -> None:
    with closing(sqlite3.connect(db)) as con:
        con.execute(
            "INSERT INTO task_links (parent_id, child_id) VALUES (?, ?)",
            (parent, enfant),
        )
        con.commit()


def run(db: Path, carte: str, fin: int, metadata: dict[str, Any]) -> None:
    with closing(sqlite3.connect(db)) as con:
        con.execute(
            "INSERT INTO task_runs (task_id, profile, status, started_at, ended_at, metadata, "
            "summary, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (carte, "default", "done", fin - 60, fin, json.dumps(metadata),
             SENTINELLE + "-RESUME", SENTINELLE + "-ERREUR"),
        )  # fmt: skip
        con.commit()


def entete(niveau: str, etape: int = 2) -> str:
    return f"---\npatron: {{etape: {etape}, niveau: {niveau}}}\n---\n{SENTINELLE}-CORPS {niveau}\n"


def fiche_classement(tmp_path: Path, echeance: str = ECHEANCE) -> Path:
    chemin = tmp_path / "sorties" / "classement.md"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        "---\netape: 1\nniveau: quete\n"
        f"titre: {SENTINELLE}-FICHE\necheance: {echeance}\n---\n{SENTINELLE}-FICHE-CORPS\n",
        encoding="utf-8",
    )
    return chemin


def scene_tableau(tmp_path: Path, base: datetime = M.MAINTENANT) -> Path:
    """Le board `default` : deux quêtes racines, des descendants, des projets, des portes."""
    db = board(tmp_path)

    def c(ident, minutes, **k):
        M.carte(db, ident, cree=epoque(minutes, base), **k)

    c("q1", 900, statut="running", titre="Quête du courrier", corps=entete("quete", 7))
    c(
        "k1",
        800,
        statut="todo",
        titre="Campagne de printemps",
        corps=entete("campagne", 1),
    )
    c("e1", 700, statut="todo", titre="Un éclair", corps=entete("eclair"))
    c("qa", 690, statut="archived", titre="Quête rangée", corps=entete("quete"))
    c(
        "qx",
        680,
        statut="todo",
        titre="En-tête égaré",
        corps=f"{SENTINELLE}\npatron: {{etape: 2}}\n",
    )
    c(
        "c1",
        600,
        statut="running",
        titre="Enfant ouvert",
        corps=entete("quete", 5),
        projet="proj-a",
    )
    c(
        "c2",
        590,
        statut="done",
        titre="Enfant fini",
        corps=entete("quete", 9),
        projet="proj-a",
    )
    c("c3", 580, statut="archived", titre="Enfant rangé", corps=entete("quete", 9))
    c("c4", 570, statut="todo", titre="Petit-enfant", corps=entete("quete", 8))
    c("c5", 560, statut="done", titre="Enfant de campagne", corps=entete("campagne", 9))
    c(
        "t_att",
        500,
        statut="blocked",
        titre="Choisir la date",
        genre_blocage="needs_input",
    )
    c("t_p4", 400, statut="running", titre="Le plan attend")
    c("t_g", 300, statut="running", titre="Le socle attend", projet="proj-b")
    for parent, enfant in (("q1", "c1"), ("q1", "c2"), ("q1", "c3"), ("c1", "c4"),
                           ("c4", "c1"), ("k1", "c5")):  # fmt: skip
        lien(db, parent, enfant)
    run(
        db,
        "t_att",
        epoque(450, base),
        {"patron": {"sortie": str(fiche_classement(tmp_path))}},
    )
    M.evenement_carte(db, "t_g", "created", epoque(5, base))
    return db


QUETES = [
    {"id": "q1", "nature": "quete", "titre": "Quête du courrier", "statut": "running",
     "cartes_ouvertes": 2, "cartes_finies": 1},
    {"id": "k1", "nature": "campagne", "titre": "Campagne de printemps", "statut": "todo",
     "cartes_ouvertes": 0, "cartes_finies": 1},
]  # fmt: skip
PAR_PROJET = {
    "proj-a": {"ouvertes": 1, "finies": 1},
    "proj-b": {"ouvertes": 1, "finies": 0},
}


def condition(porte: str) -> str:
    return contrats.porte(porte)["condition"]


# ---------------------------------------------------------------- le flux, Pulse, les routines


def scene_flux(tmp_path: Path, base: datetime = M.MAINTENANT) -> Path:
    def ts(minutes):
        return M.ts(minutes, base)

    return M.ecrire_flux(
        tmp_path,
        base.astimezone().date(),
        [
            {"type": "appel_modele", "ts": ts(30), "profil": "p1", "tokens_entree": 1200,
             "tokens_sortie": 340, "cout_usd": 0.5},
            {"type": "appel_modele", "ts": ts(20), "profil": "p1", "tokens_entree": 800,
             "tokens_sortie": 60, "cout_usd": 0.25},
            {"type": "appel_modele", "ts": ts(10), "profil": "p2", "tokens_entree": 4000,
             "tokens_sortie": 900, "cout_usd": 1.75},
            {"type": "porte", "ts": ts(9), "board": "default", "carte": "t_p4", "porte": "P4"},
            {"type": "porte", "ts": ts(8), "board": "default", "carte": "t_g", "porte": "socle"},
            {"type": "verdict", "statut": "accepte", "ts": ts(7)},
            {"type": "verdict", "statut": "refuse", "ts": ts(6)},
        ],
    )  # fmt: skip


def catalogue_pulse(genere_le: str | None = None) -> dict[str, Any]:
    cat = M.catalogue_pulse(genere_le)
    par = cat["resume"]["par_categorie"]
    par["cron_hermes"]["par_etat"] = {"actif": 3, "en_pause": 1}
    par["launchagents"]["par_etat"] = {"actif": 2, "desactive": 1}
    return cat


def jobs(tmp_path: Path) -> list[Path]:
    """Deux magasins de routines de Hermes : la racine (`default`) et le profil `p1`."""
    racine = tmp_path / "hermes" / "cron" / "jobs.json"
    profil = tmp_path / "hermes" / "profiles" / "p1" / "cron" / "jobs.json"
    nom = {"name": SENTINELLE + "-NOM", "prompt": SENTINELLE + "-CONSIGNE"}
    M.ecrire_json(racine, {"jobs": [
        {"id": "j1", "enabled": True, "last_status": "ok", **nom},
        {"id": "j2", "enabled": True, "last_status": "error",
         "last_error": SENTINELLE + "-ERREUR", **nom},
        {"id": "j3", "enabled": False, "last_status": "error", **nom},
    ]})  # fmt: skip
    M.ecrire_json(profil, [
        {"id": "j4", "enabled": True, "last_status": "delivery_failed", **nom},
        {"id": "j5", "enabled": True, "state": "completed", "last_status": "error", **nom},
    ])  # fmt: skip
    return [racine, profil]


ROUTINES = {
    "total": 5,
    "actives": 3,
    "en_echec": 2,
    "par_profil": {
        "default": {"total": 3, "actives": 2, "en_echec": 1},
        "p1": {"total": 2, "actives": 1, "en_echec": 1},
    },
}


# ---------------------------------------------------------------- l'effet


def recette(tmp_path: Path) -> Path:
    chemin = tmp_path / "recette.md"
    chemin.write_text(
        "# La recette\n\n"
        "| ID | Exigence | Statut |\n| --- | --- | --- |\n"
        f"| R1 | {SENTINELLE}-EXIGENCE | au vert |\n"
        "| R2 | b | au vert (rejouée) |\n"
        "| R3 | c | en échec |\n"
        "| R4 | d | à faire |\n",
        encoding="utf-8",
    )
    return chemin


JOURS = {
    "2026-11-13": 0,
    "2026-11-14": 1,
    "2026-11-16": 1,
    "2026-11-17": 2,
    "2026-11-18": 2,
}


def foyer(reg: dict, orchestrateur: str = "default") -> Path:
    racine = Path(reg["chemins"]["hermes"])
    return racine if orchestrateur == "default" else racine / "profiles" / orchestrateur


def memoire(
    reg: dict, jours: dict[str, int] = JOURS, orchestrateur: str = "default"
) -> Path:
    """`memoire.json` de l'état des routines de l'orchestrateur, au dossier qu'en donne
    `routines.etat.dossier_etat` (XDG_STATE_HOME doit être posé)."""
    from empire_harnais.routines import etat

    dossier = etat.dossier_etat(reg, foyer(reg, orchestrateur))
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / "memoire.json"
    contenu = {"effet": {"ts": 1.0, "jours": jours, "verifies": 2}, "briefings": 4,
               "note": SENTINELLE + "-MEMOIRE"}  # fmt: skip
    chemin.write_text(json.dumps(contenu), encoding="utf-8")
    return chemin


EFFET = {
    "parcours_verifies": 2,
    "parcours_total": 4,
    "elements_verifies": 2,
    "depense_usd": 2.5,
    "appels_sans_cout": 0,
    "cout_par_element_usd": 1.25,
    "burnup": [
        {"jour": "2026-11-16", "verifies": 1, "prevus": 4},
        {"jour": "2026-11-17", "verifies": 2, "prevus": 4},
        {"jour": "2026-11-18", "verifies": 2, "prevus": 4},
    ],
}


# ---------------------------------------------------------------- les projets


def dossier_projets(tmp_path: Path) -> Path:
    return tmp_path / "empire" / "Projets"


def projets(tmp_path: Path, dossier: Path | None = None) -> Path:
    d = dossier or dossier_projets(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    notes = {
        "proj-a.md": "---\nid: proj-a\ntitre: Le projet A\n---\nNotes.\n",
        "b.md": f"---\nid: proj-b\ntitre: Le projet B\n---\n{SENTINELLE}-NOTE\n",
        "sans-entete.md": f"{SENTINELLE}-SANS-ENTETE\n",
        "casse.md": "---\nid: [\n---\n",
        "zz-doublon.md": "---\nid: proj-a\ntitre: Doublon\n---\n",
    }
    for nom, texte in notes.items():
        (d / nom).write_text(texte, encoding="utf-8")
    (d / "sous").mkdir(exist_ok=True)
    (d / "sous" / "profond.md").write_text("---\nid: profond\n---\n", encoding="utf-8")
    vieil_etat = {
        "projets": [{"id": SENTINELLE + "-JSON", "titre": SENTINELLE + "-JSON"}]
    }
    M.ecrire_json(d / "empire.json", vieil_etat)
    M.ecrire_json(tmp_path / "empire" / "orion" / "empire.json", vieil_etat)
    return d


PROJETS = {
    "total": 3,
    "illisibles": 2,
    "liste": [
        {"id": "proj-a", "titre": "Le projet A"},
        {"id": "proj-b", "titre": "Le projet B"},
        {"id": "sans-entete", "titre": "sans-entete"},
    ],
}


# ---------------------------------------------------------------- la scène entière


def scene(tmp_path: Path, monkeypatch, base: datetime = M.MAINTENANT, **kw) -> dict:
    """Toutes les sources lisibles ; rend les réglages de l'instantané complet."""
    poser_etat(monkeypatch, tmp_path)
    scene_flux(tmp_path, base)
    scene_tableau(tmp_path, base)
    M.ecrire_json(M.lieu_pulse(tmp_path), catalogue_pulse(M.ts(60, base)))
    M.ecrire_json(M.lieu_armurerie(tmp_path), M.catalogue_armurerie())
    jobs(tmp_path)
    projets(tmp_path)
    M.registre_personnel(tmp_path, [{"cas": SENTINELLE + "-PERSONNEL"}])
    reg = reglages(
        tmp_path,
        kw.pop("orion", None),
        effet={"recette": str(recette(tmp_path)), "burnup_points": 3},
        **kw,
    )
    memoire(reg)
    return reg


def par_id(elements: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in elements}


# ---------------------------------------------------------------- la copie (V20-1)


CARTES_WAL = 5


def board_wal(tmp_path: Path, cas: str) -> tuple[Path, sqlite3.Connection | None]:
    """Le board `default` en WAL, ses cartes au `-wal` seul. `cas` : `sans_shm`, `shm_perime`
    (un `-shm` recopié d'un autre instant), `ecrivain_ouvert` (la connexion qui écrit reste
    ouverte et est rendue ; à fermer par l'appelant)."""
    cible = M.base_du_board(tmp_path, "default")
    cible.parent.mkdir(parents=True, exist_ok=True)
    lieu = cible if cas == "ecrivain_ouvert" else tmp_path / "atelier" / "kanban.db"
    lieu.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(lieu)
    con.executescript(M.SCHEMA_TABLEAU.read_text(encoding="utf-8") + LIENS_SQL)
    con.commit()
    assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    con.execute("PRAGMA wal_autocheckpoint=0")
    lignes = [
        ("w1", "Quête au wal", entete("quete"), "running"),
        ("w2", "Enfant au wal", entete("quete", 5), "todo"),
        ("w3", "Fini au wal", None, "done"),
        ("w4", "Attente au wal", None, "triage"),
        ("w5", "Autre au wal", None, "todo"),
    ]
    for i, (ident, titre, corps, statut) in enumerate(lignes):
        con.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ident, titre, corps, "default", statut, epoque(100 - i)),
        )
    con.execute("INSERT INTO task_links (parent_id, child_id) VALUES ('w1', 'w2')")
    con.commit()
    if cas == "ecrivain_ouvert":
        return cible, con
    shutil.copyfile(lieu, cible)
    shutil.copyfile(
        lieu.with_name(lieu.name + "-wal"), cible.with_name(cible.name + "-wal")
    )
    if cas == "shm_perime":
        shutil.copyfile(
            lieu.with_name(lieu.name + "-shm"), cible.with_name(cible.name + "-shm")
        )
    con.close()
    return cible, None


def cartes_du_seul_fichier_principal(cible: Path, ailleurs: Path) -> int:
    """Le nombre de cartes que voit le fichier principal seul, recopié ailleurs."""
    ailleurs.mkdir(parents=True, exist_ok=True)
    seul = ailleurs / "principal.db"
    shutil.copyfile(cible, seul)
    with closing(sqlite3.connect(seul)) as con:
        return con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]


def empreintes(dossier: Path) -> dict[str, tuple[int, str, int]]:
    """Pour chaque fichier du dossier : taille, SHA-256, date de modification en ns."""
    rendu = {}
    for p in sorted(dossier.iterdir()):
        if p.is_file():
            s = p.stat()
            rendu[p.name] = (
                s.st_size,
                hashlib.sha256(p.read_bytes()).hexdigest(),
                s.st_mtime_ns,
            )
    return rendu


def chemin_de_connexion(cible: Any) -> Path | None:
    """Le fichier qu'ouvre `sqlite3.connect` : un chemin, ou une URI `file:`."""
    if isinstance(cible, bytes):
        cible = cible.decode()
    texte = str(cible)
    if texte in (":memory:", ""):
        return None
    if texte.startswith("file:"):
        morceaux = urlsplit(texte)
        texte = unquote(morceaux.path or morceaux.netloc)
    return Path(texte)


def espion_connexions(monkeypatch) -> list[Path]:
    vues: list[Path] = []
    vraie = sqlite3.connect

    def connect(database, *args, **kwargs):
        chemin = chemin_de_connexion(database)
        if chemin is not None:
            vues.append(chemin)
        return vraie(database, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", connect)
    return vues


def sous(chemin: Path, racine: Path) -> bool:
    try:
        return chemin.resolve().is_relative_to(racine.resolve())
    except OSError:
        return True
