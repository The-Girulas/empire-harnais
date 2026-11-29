"""Le branchement de la carte née du classement (R64b ; J1-cloture.md, critères B1 à B4).

Écrit avant le code : au commit 4624af8, aucun code hors des tests n'appelle `classement.poser`.
Les essais tournent sous le bac, sans le vrai Hermes ; le test frère sur son vrai code (B7) est
dans test_hermes_reel.py, avec hermes_reel_branchement.py (part hors du bac).

L'INTERFACE EXIGÉE, la plus petite. Aucun module neuf, aucune fonction neuve n'est nommé : ce
fichier ne tient que ce que Hermes voit du plugin `empire`.

1. L'entrée : `register(ctx)` de plugins/empire/__init__.py. Elle enregistre, par
   `ctx.register_hook("kanban_task_completed", rappel)`, un rappel ou plusieurs : celui de
   l'observateur, inchangé (B5), et le branchement, dans un rappel à lui ou dans le même.
   Du contexte, seuls servent `get_config(cle, defaut)` et `register_hook(nom, rappel)` ;
   `empire_config` nomme l'empire.yaml, comme pour les trois crochets d'aujourd'hui.
2. L'appel : chaque rappel enregistré sous `kanban_task_completed`, dans l'ordre, avec la charge
   de Hermes v0.22.5 (hermes_cli/kanban_db.py:152-170, 2741) : `task_id`, `profile_name`,
   `board`, `assignee`, `run_id`, `summary`, et `telemetry_schema_version` que le répartiteur
   ajoute (plugins_dispatch.py:272-273). Un rappel à `**kwargs` reçoit tout, un autre les seuls
   noms qu'il déclare (plugins_dispatch.py:231-244). Il rend None, valeur que Hermes ignore, et
   ne lève jamais (B4) : ici aucun appel n'est protégé.
3. Ce que le branchement lit, comme l'observateur relie une carte close à son étape et à
   l'artefact de son étape (observateur/traitement.py:50-58 ; observateur/cloture.py:80-130) :
   - la carte close, table `tasks` de la base du board : `<chemins.hermes>/kanban.db` pour
     `default`, la même base par `observateur.kanban.chemin_db` et par le faux
     `connect_closing` ; son étape est l'en-tête `patron: {etape: N}` de son corps
     (`patron.passation.entete_de_carte`) ;
   - le run de clôture, table `task_runs`, ligne `run_id` de la charge ; la fiche de classement
     est le fichier que nomment ses métadonnées : `metadata.patron.sortie`, sinon le premier
     `.md` de `metadata.artifacts` (`observateur.cloture.arguments_de_cloture`, puis
     `patron.passation.chemin_sortie`) ;
   - les actes : le champ `irreversibles` de cette fiche (`classement.cartes_du_fichier`).
4. Ce qu'il écrit : les cartes, par `classement.poser(kanban, conn, nees)`, rien d'autre.
   `kanban` est le module `hermes_cli.kanban_db` ; `conn` vient de
   `hermes_cli.kanban_db_connect.connect_closing(board=<le board de la carte>)`, ou de
   `connect`. Ces imports sont différés : au plus tôt dans `register()`, jamais à l'import d'un
   module (le plugin se charge sans Hermes, tests/portes/test_reglages_du_plugin.py). Sous le
   bac, ce fichier pose de faux modules `hermes_cli` qui n'offrent que : `kanban_db.create_task`,
   `block_task`, `get_task`, `kanban_db_path`, `get_current_board` ;
   `kanban_db_connect.connect`, `connect_closing`. Rien d'autre de Hermes n'existe ici.
5. Ce qu'il dit (B4) : pour une fiche absente ou illisible, un enregistrement de journal de
   niveau WARNING au moins, qui nomme la carte, émis hors des journaux de l'observateur
   (`empire_harnais.observateur.*`) : le journal du plugin, ou celui d'un module qu'il appelle.

Ce que ce fichier ne fixe pas : le nom et la place du code neuf, le nombre de rappels, l'origine
de la clé (la carte ou la fiche), l'auteur des cartes nées, le texte du journal.

Les critères et leurs tests : B1, `test_la_fin_d_une_carte_d_etape_1_...` ; B2,
`test_un_second_passage_...` et `test_ni_le_oui_ni_le_non_du_monarque_...` ; B3,
`test_sans_etape_1_ou_sans_irreversible_...` ; B4, `test_une_fiche_absente_ou_illisible_...`.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import inspect
import json
import logging
import sqlite3
import sys
import time
import types
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.irreversible import classement
from empire_harnais.observateur import crochets as observateur
from empire_harnais.patron.passation import verifier_passation

from . import kanban_hermes as kh
from .conftest import ecrire_empire

DEPOT = Path(__file__).resolve().parents[2]
PLUGIN = DEPOT / "plugins" / "empire"
NOM_DU_MODULE = "plugin_empire_r64b"
CROCHET = "kanban_task_completed"
MANQUE = (
    "aucun rappel du plugin `empire` ne pose les cartes du classement : "
    "le branchement manque"
)

ACTE_GO = "[go:message_agent] écrire à un fournisseur"
ACTE_ATS = "déposer la candidature chez Natan par submit_external"
ACTES = [ACTE_GO, ACTE_ATS]
ENTETE_1 = "---\npatron:\n  etape: 1\n---\n\nClasser la demande de Natan.\n"
ENTETE_2 = "---\npatron:\n  etape: 2\n  niveau: quete\n---\n\nCadrer la demande.\n"
# Une fiche de classement qui passe le contrat de l'étape 1 (patron/contrats.yaml:187-211) :
# l'observateur, appelé lui aussi, la juge conforme et n'ouvre aucune reprise.
FICHE = {
    "etape": 1,
    "niveau": "quete",
    "sources": ["la demande de Natan"],
    "outils": {
        "classement": "les huit questions posées",
        "cynefin": "terrain compliqué",
    },
    "titre": "Le dossier Natan",
    "urgence": False,
    "playbook": "aucun",
    "terrain": "complique",
    "proprietaire": "default",
    "contributeurs": [],
    "irreversibles": ACTES,
    "tolerances": {
        "delai": "une semaine",
        "appetit": "deux jours",
        "perimetre": "le dossier seul",
        "qualite": "relu",
    },
    "intensite_controle": 1,
    "echeance": dt.date(2026, 11, 30),
    "confiance": 0.9,
    "tranche_par": "default",
    # V2-1 (V21-7) : la forme du classement, les portes du niveau Quête, les rôles de décision.
    "forme": "sequentielle",
    "moteur": "expert",
    "portes": ["P1", "P6", "P7", "P8"],
    "roles_decision": {"recommande": "default", "consent": [], "decide": "default"},
}
# Les colonnes de `task_runs` (hermes_cli/kanban_db.py:909-933), que kanban_hermes.py n'a pas :
# l'observateur y lit le run de clôture (observateur/kanban.py:117-120, 148-154).
RUNS = """
CREATE TABLE IF NOT EXISTS task_runs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id             TEXT NOT NULL,
    profile             TEXT,
    step_key            TEXT,
    status              TEXT NOT NULL,
    claim_lock          TEXT,
    claim_expires       INTEGER,
    worker_pid          INTEGER,
    worker_started_at   INTEGER,
    max_runtime_seconds INTEGER,
    last_heartbeat_at   INTEGER,
    started_at          INTEGER NOT NULL,
    ended_at            INTEGER,
    outcome             TEXT,
    summary             TEXT,
    metadata            TEXT,
    error               TEXT
);
"""


# ---------------------------------------------------------------- le faux Hermes


def ouvrir(chemin: Path) -> sqlite3.Connection:
    """La base du board à la forme de Hermes (kanban_hermes.py), avec `task_runs`."""
    conn = kh.ouvrir(chemin)
    conn.executescript(RUNS)
    return conn


def poser_le_faux_hermes(monkeypatch, racine: Path, tableau: kh.Tableau) -> None:
    """De faux modules `hermes_cli.kanban_db` et `hermes_cli.kanban_db_connect`, le temps du
    test : la voie d'écriture de `classement.poser` (create_task, block_task) sur le faux
    Tableau, et la connexion du board (`connect_closing`, kanban_db_connect.py:787-801)."""

    def chemin_db(db_path=None, board=None) -> Path:
        if db_path is not None:
            return Path(db_path)
        if board in (None, "", "default"):
            return racine / "hermes" / "kanban.db"
        return racine / "hermes" / "kanban" / "boards" / str(board) / "kanban.db"

    def connect(db_path=None, *, board=None) -> sqlite3.Connection:
        return ouvrir(chemin_db(db_path, board))

    @contextlib.contextmanager
    def connect_closing(db_path=None, *, board=None):
        conn = connect(db_path, board=board)
        try:
            yield conn
        finally:
            conn.close()

    def get_task(conn, task_id):
        ligne = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return types.SimpleNamespace(**dict(ligne)) if ligne else None

    kanban_db = types.ModuleType("hermes_cli.kanban_db")
    kanban_db.create_task = tableau.create_task
    kanban_db.block_task = tableau.block_task
    kanban_db.get_task = get_task
    kanban_db.kanban_db_path = lambda board=None: chemin_db(None, board)
    kanban_db.get_current_board = lambda: "default"
    kanban_db_connect = types.ModuleType("hermes_cli.kanban_db_connect")
    kanban_db_connect.connect = connect
    kanban_db_connect.connect_closing = connect_closing
    paquet = types.ModuleType("hermes_cli")
    paquet.__path__ = []
    paquet.kanban_db = kanban_db
    paquet.kanban_db_connect = kanban_db_connect
    for module in (paquet, kanban_db, kanban_db_connect):
        monkeypatch.setitem(sys.modules, module.__name__, module)


class Contexte:
    """Ce que `register()` emploie du contexte de Hermes : `get_config`
    (hermes_cli/plugins.py:265-275) et `register_hook` (plugins.py:943-945)."""

    def __init__(self, reglages: dict) -> None:
        self._reglages = reglages
        self.crochets: dict[str, list] = {}

    def get_config(self, cle: str, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom: str, rappel) -> None:
        self.crochets.setdefault(nom, []).append(rappel)

    def session_cwd(self) -> str:
        return ""


def evincer_le_plugin() -> None:
    for nom in [n for n in sys.modules if n.split(".")[0] == NOM_DU_MODULE]:
        del sys.modules[nom]


def charger_le_plugin():
    """Le module du plugin, chargé par son chemin comme le fait Hermes : un paquet, ses imports
    relatifs résolus dans son dossier (hermes_cli/plugins_loader.py:719-740)."""
    evincer_le_plugin()
    spec = importlib.util.spec_from_file_location(
        NOM_DU_MODULE, PLUGIN / "__init__.py", submodule_search_locations=[str(PLUGIN)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[NOM_DU_MODULE] = module
    spec.loader.exec_module(module)
    return module


def appeler(rappel, charge: dict):
    """Un rappel appelé comme par le répartiteur de Hermes (plugins_dispatch.py:231-254), sans
    son filet : une exception sort telle quelle."""
    try:
        parametres = inspect.signature(rappel).parameters
    except (TypeError, ValueError):
        return rappel(**charge)
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parametres.values()):
        return rappel(**charge)
    nommes = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    return rappel(
        **{
            nom: valeur
            for nom, valeur in charge.items()
            if nom in parametres and parametres[nom].kind in nommes
        }
    )


# ---------------------------------------------------------------- la scène


@dataclass
class Scene:
    """Le montage d'un essai. `tableau` est celui du faux hermes_cli : ses `appels` ne gardent
    que ce que le plugin demande à Hermes. `hermes` fait les gestes hors de notre code : la
    carte close, le oui et le non du Monarque. `closes` : les cartes créées par l'essai."""

    racine: Path
    base: Path
    tableau: kh.Tableau
    plugin: types.ModuleType
    fichier: Path
    reglages: dict
    rappels: list = field(default_factory=list)
    closes: set = field(default_factory=set)
    hermes: kh.Tableau = field(default_factory=kh.Tableau)

    def enregistrer(self) -> list:
        """Les rappels que `register()` pose sous `kanban_task_completed`, dans l'ordre."""
        ctx = Contexte({"empire_config": str(self.fichier)})
        self.plugin.register(ctx)
        rappels = list(ctx.crochets.get(CROCHET, []))
        assert rappels, "register() n'enregistre rien sous kanban_task_completed"
        noms = [getattr(r, "__qualname__", "") for r in rappels]
        assert not any("Panne" in n for n in noms), f"plugin en panne : {noms}"
        return rappels

    def fiche(self, irreversibles: list, nom: str = "classement.md") -> Path:
        chemin = self.racine / "sorties" / nom
        chemin.parent.mkdir(exist_ok=True)
        entete = yaml.safe_dump(
            {**FICHE, "irreversibles": irreversibles},
            allow_unicode=True,
            sort_keys=False,
        )
        chemin.write_text(f"---\n{entete}---\nNotes libres.\n", encoding="utf-8")
        return chemin

    def clore(
        self, corps: str | None, metadata: dict | None, voie: str = "humaine"
    ) -> tuple[str, int]:
        """Une carte de `default`, puis sa clôture rejouée (complete_task,
        hermes_cli/kanban_db.py:2639-2742) : carte `done`, run clos avec ses métadonnées,
        événement `completed`. Voie « humaine » : carte jamais prise, run fabriqué sans verrou
        (_synthesize_ended_run, 1938-1972). Voie « outil » : run ouvert par une prise, verrou
        gardé (_end_run, 1856-1887), et la marque de l'outil kanban_complete
        (worker_session_id, tools/kanban_tools.py:247). Rend (carte, run)."""
        outil = voie == "outil"
        if outil:
            metadata = {**(metadata or {}), "worker_session_id": "seance-r64b"}
        brut = json.dumps(metadata) if metadata is not None else None
        maintenant = int(time.time())
        conn = ouvrir(self.base)
        try:
            carte = self.hermes.create_task(
                conn, title="Classer la demande", body=corps, assignee="default",
                created_by="default",
            )  # fmt: skip
            conn.execute("UPDATE tasks SET status = 'done' WHERE id = ?", (carte,))
            run = conn.execute(
                "INSERT INTO task_runs (task_id, profile, status, claim_lock, started_at, "
                "ended_at, outcome, summary, metadata) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (carte, "default", "done" if outil else "completed",
                 "essai" if outil else None, maintenant, maintenant, "completed", "CONTENU",
                 brut),
            ).lastrowid  # fmt: skip
            conn.execute(
                "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
                "VALUES (?, ?, 'completed', NULL, ?)",
                (carte, run, maintenant),
            )
            conn.commit()
        finally:
            conn.close()
        self.closes.add(carte)
        return carte, int(run)

    def passer(self, carte: str, run: int, rappels: list | None = None) -> None:
        """La fin de la carte, dite au plugin comme Hermes la dit (_fire_task_hook,
        hermes_cli/kanban_db.py:164-170). Aucune exception n'est retenue."""
        charge = {
            "task_id": carte,
            "profile_name": "default",
            "board": "default",
            "assignee": "default",
            "run_id": run,
            "summary": "CONTENU",
            "telemetry_schema_version": "hermes.observer.v1",
        }
        for rappel in self.rappels if rappels is None else rappels:
            appeler(rappel, dict(charge))

    def nees(self) -> list[dict]:
        """Les cartes du board que l'essai n'a pas créées lui-même, archivées comprises."""
        conn = ouvrir(self.base)
        try:
            lignes = conn.execute("SELECT * FROM tasks ORDER BY rowid").fetchall()
        finally:
            conn.close()
        return [dict(x) for x in lignes if x["id"] not in self.closes]

    def lire(self, ident: str) -> tuple[dict, list]:
        conn = ouvrir(self.base)
        try:
            return kh.carte(conn, ident), kh.evenements(conn, ident)
        finally:
            conn.close()

    def reclamables(self, statut: str) -> list[str]:
        conn = ouvrir(self.base)
        try:
            return kh.reclamables(conn, statut)
        finally:
            conn.close()

    def monarque(self, geste: str, ident: str) -> None:
        """Un geste du Monarque hors de tout agent : `unblock_task` (oui), `archiver` (non)."""
        conn = ouvrir(self.base)
        try:
            getattr(self.hermes, geste)(conn, ident)
        finally:
            conn.close()


@pytest.fixture
def scene(racine, monkeypatch) -> Iterator[Scene]:
    """Le plugin `empire` chargé et enregistré sur un faux Hermes : son empire.yaml d'essai, le
    board `default` là où le harnais le cherche (chemins.hermes), le faux Tableau. La commande
    hermes des réglages est inoffensive : aucun `hermes` ne part d'ici."""
    fichier = ecrire_empire(racine, {"commandes": {"hermes": ["/usr/bin/false"]}})
    tableau = kh.Tableau()
    poser_le_faux_hermes(monkeypatch, racine, tableau)
    s = Scene(
        racine=racine,
        base=racine / "hermes" / "kanban.db",
        tableau=tableau,
        plugin=charger_le_plugin(),
        fichier=fichier,
        reglages=config.charger(fichier),
    )
    s.rappels = s.enregistrer()
    yield s
    # Le réglage que `register()` a posé pour l'observateur ne survit pas au test.
    observateur.configurer(None)
    evincer_le_plugin()


def nommer(chemin: Path, par: str = "sortie") -> dict:
    """Les métadonnées de clôture qui nomment la fiche (patron/passation.py:9-12)."""
    if par == "artifacts":
        return {"artifacts": [str(chemin)]}
    return {"patron": {"sortie": str(chemin)}}


# ---------------------------------------------------------------- le témoin du montage


def test_temoin_la_fiche_d_essai_passe_le_contrat_de_l_etape_1(scene):
    """Un témoin, pas un critère : la fiche de l'essai est une vraie sortie d'étape 1."""
    arguments = {"metadata": nommer(scene.fiche(ACTES))}
    assert verifier_passation(ENTETE_1, arguments, scene.reglages) == []


# ---------------------------------------------------------------- B1


@pytest.mark.parametrize(
    ("voie", "nommee_par"),
    [("humaine", "sortie"), ("outil", "sortie"), ("outil", "artifacts")],
)
def test_la_fin_d_une_carte_d_etape_1_donne_une_carte_par_irreversible(
    scene, voie, nommee_par
):
    """B1 : du crochet du plugin jusqu'à `classement.poser`. Chaque acte de la fiche a sa
    carte, née bloquée, `needs_input`, sans assigné ; aucun worker ne la réclame."""
    carte, run = scene.clore(ENTETE_1, nommer(scene.fiche(ACTES), nommee_par), voie)
    scene.passer(carte, run)
    nees = scene.nees()
    assert len(nees) == len(ACTES), MANQUE
    for acte in ACTES:
        (nee,) = [n for n in nees if acte in (n["body"] or "")]
        assert (nee["status"], nee["block_kind"]) == ("blocked", "needs_input")
        assert nee["assignee"] is None
        assert nee["idempotency_key"].startswith(classement.PREFIXE_CLE)
        _, evts = scene.lire(nee["id"])
        assert [e[0] for e in evts] == ["created", "blocked", "blocked"]
        assert evts[1][1]["reason"] == "initial_status"  # née bloquée, jamais prête
        assert evts[2][1]["kind"] == "needs_input"
    assert len({n["idempotency_key"] for n in nees}) == len(ACTES)
    # La voie de classement.poser, et elle seule : create_task puis block_task, par carte.
    appels = scene.tableau.appels
    assert [a[0] for a in appels] == ["create_task", "block_task"] * len(ACTES)
    assert all(a[2] is None and a[3] == "blocked" for a in appels[0::2])
    assert all(a[2] == "needs_input" for a in appels[1::2])
    assert scene.reclamables("blocked") == []
    assert scene.lire(carte)[0]["status"] == "done"  # la carte close n'est pas touchée


# ---------------------------------------------------------------- B2


def test_un_second_passage_sur_la_meme_carte_ne_cree_aucune_carte_de_plus(scene):
    """B2 : la même fin de carte dite deux fois, puis par un autre enregistrement du plugin
    (un autre processus de Hermes, ou un rattrapage)."""
    carte, run = scene.clore(ENTETE_1, nommer(scene.fiche(ACTES)))
    scene.passer(carte, run)
    premieres = [n["id"] for n in scene.nees()]
    assert len(premieres) == len(ACTES), MANQUE
    scene.passer(carte, run)
    scene.passer(carte, run, scene.enregistrer())
    assert [n["id"] for n in scene.nees()] == premieres


def test_ni_le_oui_ni_le_non_du_monarque_ne_font_renaitre_une_carte(scene):
    """B2 : la carte levée par le Monarque (oui) et la carte archivée par lui (non) ne
    renaissent pas à un second passage. Hermes seul rendrait une carte neuve après un
    archivage (kanban_db.py:1226-1232) : `classement.poser` relit toutes les cartes."""
    carte, run = scene.clore(ENTETE_1, nommer(scene.fiche(ACTES)))
    scene.passer(carte, run)
    nees = [n["id"] for n in scene.nees()]
    assert len(nees) == len(ACTES), MANQUE
    oui, non = nees
    scene.monarque("unblock_task", oui)
    scene.monarque("archiver", non)
    scene.passer(carte, run)
    apres = scene.nees()
    assert [n["id"] for n in apres] == [oui, non]
    assert [n["status"] for n in apres] == ["ready", "archived"]


# ---------------------------------------------------------------- B3


@pytest.mark.parametrize(
    ("corps", "irreversibles"),
    [
        ("Une carte ordinaire, sans en-tête.\n", ACTES),
        (None, ACTES),
        (ENTETE_2, ACTES),
        (ENTETE_1, []),
    ],
    ids=["sans_etape", "sans_corps", "autre_etape", "aucun_irreversible"],
)
def test_sans_etape_1_ou_sans_irreversible_aucune_carte_n_est_posee(
    scene, corps, irreversibles
):
    """B3 : une carte sans étape, d'une autre étape, ou dont la fiche n'a aucun irréversible ne
    pose rien. Le témoin : sur le même Tableau, par les mêmes rappels, une carte d'étape 1 à
    deux actes a ses deux cartes."""
    carte, run = scene.clore(corps, nommer(scene.fiche(irreversibles, "autre.md")))
    scene.passer(carte, run)
    assert scene.nees() == [] and scene.tableau.appels == []
    temoin, run_temoin = scene.clore(ENTETE_1, nommer(scene.fiche(ACTES)))
    scene.passer(temoin, run_temoin)
    assert len(scene.nees()) == len(ACTES), MANQUE
    scene.passer(carte, run)
    assert len(scene.nees()) == len(ACTES)


# ---------------------------------------------------------------- B4


def _introuvable(scene: Scene) -> dict | None:
    return nommer(scene.racine / "sorties" / "partie" / "classement.md")


def _non_nommee(scene: Scene) -> dict | None:
    return None  # une clôture sans métadonnées : aucune fiche n'est nommée


def _ecrite(texte: str):
    def fabrique(scene: Scene) -> dict | None:
        chemin = scene.fiche(ACTES, "cassee.md")
        chemin.write_text(texte, encoding="utf-8")
        return nommer(chemin)

    return fabrique


FICHES_EN_DEFAUT = {
    "introuvable": _introuvable,
    "non_nommee": _non_nommee,
    "sans_frontmatter": _ecrite("Rien qu'un texte, sans en-tête.\n"),
    "yaml_invalide": _ecrite("---\nirreversibles: [écrire à X\n---\nNotes.\n"),
    "pas_une_liste": _ecrite("---\ntitre: x\nirreversibles: écrire à X\n---\nNotes.\n"),
}


@pytest.mark.parametrize("cas", sorted(FICHES_EN_DEFAUT))
def test_une_fiche_absente_ou_illisible_ne_leve_rien_et_le_journal_le_dit(
    scene, caplog, cas
):
    """B4 : aucune exception ne sort du crochet, aucune carte n'est posée, et le journal du
    plugin nomme la carte dont la fiche manque ou ne se lit pas."""
    carte, run = scene.clore(ENTETE_1, FICHES_EN_DEFAUT[cas](scene))
    caplog.set_level(logging.INFO)
    caplog.clear()
    try:
        scene.passer(carte, run)
    except Exception as exc:  # noqa: BLE001 : toute exception sortie du crochet est le défaut
        pytest.fail(f"une exception sort du crochet : {exc!r}")
    assert scene.nees() == [] and scene.tableau.appels == []
    dits = [
        r
        for r in caplog.records
        if r.levelno >= logging.WARNING
        and not r.name.startswith("empire_harnais.observateur")
        and carte in r.getMessage()
    ]
    assert dits, (
        f"le journal du plugin ne dit rien de la fiche de {carte} ({cas}) : "
        "le branchement manque, ou il se tait"
    )
