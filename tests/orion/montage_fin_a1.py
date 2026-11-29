"""Le montage des tests d'A1, orion, le dos (R51, R52, R53).

Spécification : `[source privée]` de la campagne. Les modules du paquet sont
importés à l'appel (`module`) : tant qu'ils manquent, chaque test le dit, un par un. Les
réglages passent par un dictionnaire, jamais par `config.charger()`. Tout chemin est sous
`tmp_path`. Les doublures de `fastapi` et de `hermes_cli` sont posées par `monkeypatch` dans
`sys.modules` : le harnais n'a ni l'un ni l'autre.

Les chemins du paquet et du plugin se lisent par les noms du module (`M.MODULE`, `M.PLUGIN`),
à l'appel.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import importlib
import importlib.util
import inspect
import json
import os
import sqlite3
import sys
import types
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from empire_harnais import config

HARNAIS = Path(__file__).resolve().parents[2]
MODULE = HARNAIS / "src" / "empire_harnais" / "orion"
PLUGIN = HARNAIS / "plugins" / "orion"
SCHEMA_TABLEAU = HARNAIS / "tests" / "routines" / "donnees" / "tableau.sql"

# L'heure des essais : le 18 novembre 2026 à midi, heure locale de la machine.
MAINTENANT = datetime(2026, 11, 18, 12, 0, 0).astimezone()
JOUR = MAINTENANT.date()
VEILLE = JOUR - timedelta(days=1)

DEFAUTS: dict[str, Any] = {
    "flux": {"jours": 1},
    "prix": None,
    "peremption_s": {
        "flux": 3600,
        "tableau": None,
        "couts": 7200,
        "pulse": 172800,
        "armurerie": 172800,
    },
    "boards": None,
    "tableau": {"titre_max": 120, "max_cartes": 200},
    "couts": {"fichier": None, "champs": None},
    "catalogues": {"pulse": None, "armurerie": None},
    "demande": {"board": None, "titre_max": 200, "corps_max": 4000},
}


def faux_secret() -> str:
    """Une valeur à forme de secret, bâtie à l'exécution (aucune liste blanche de gitleaks)."""
    return "sk" + "-" + "Q" * 24


def module(nom: str) -> types.ModuleType:
    return importlib.import_module(f"empire_harnais.orion.{nom}")


def fusion(base: dict[str, Any], ajout: dict[str, Any]) -> dict[str, Any]:
    neuf = copy.deepcopy(base)
    for cle, val in ajout.items():
        if isinstance(val, dict) and isinstance(neuf.get(cle), dict):
            neuf[cle] = fusion(neuf[cle], val)
        else:
            neuf[cle] = copy.deepcopy(val)
    return neuf


def reglages(tmp_path: Path, orion: dict[str, Any] | None = None, **autres) -> dict:
    """Le socle aux chemins de l'essai, les défauts d'A1, puis les changements demandés."""
    reg = copy.deepcopy(config.SOCLE)
    reg["chemins"].update(
        {
            "empire": str(tmp_path / "empire"),
            "flux": None,
            "hermes": str(tmp_path / "hermes"),
            "personnel": str(tmp_path / "personnel"),
            "banc_cache": str(tmp_path / "banc"),
        }
    )
    reg["personnel"] = {"actif": True}
    reg["orion"] = fusion(DEFAUTS, orion or {})
    for cle, val in autres.items():
        reg[cle] = fusion(reg.get(cle, {}), val) if isinstance(val, dict) else val
    return reg


def dossier_flux(tmp_path: Path) -> Path:
    return tmp_path / "empire" / "Flux"


def ts(minutes_avant: float, base: datetime = MAINTENANT) -> str:
    return (base - timedelta(minutes=minutes_avant)).isoformat(timespec="milliseconds")


def ecrire_flux(tmp_path: Path, jour: date, lignes: list[Any]) -> Path:
    """Le fichier du jour ; une ligne est un dict (écrit en JSON) ou un texte brut."""
    dossier = dossier_flux(tmp_path)
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / f"{jour.isoformat()}.jsonl"
    with fichier.open("a", encoding="utf-8") as f:
        for ligne in lignes:
            texte = (
                ligne
                if isinstance(ligne, str)
                else json.dumps(ligne, ensure_ascii=False)
            )
            f.write(texte + "\n")
    return fichier


def base_du_board(tmp_path: Path, board: str) -> Path:
    hermes = tmp_path / "hermes"
    if board == "default":
        return hermes / "kanban.db"
    return hermes / "kanban" / "boards" / board / "kanban.db"


def board(tmp_path: Path, nom: str = "default") -> Path:
    """Une base de board vide, au schéma réduit de Hermes v0.22.5."""
    chemin = base_du_board(tmp_path, nom)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(chemin)) as con:
        con.executescript(SCHEMA_TABLEAU.read_text(encoding="utf-8"))
        con.commit()
    return chemin


def epoque(minutes_avant: float) -> int:
    return int((MAINTENANT - timedelta(minutes=minutes_avant)).timestamp())


def carte(
    chemin: Path,
    ident: str,
    *,
    statut: str = "running",
    titre: str = "Une carte",
    corps: str | None = None,
    assigne: str | None = "default",
    cree: int | None = None,
    debut: int | None = None,
    fin: int | None = None,
    projet: str | None = None,
    tenant: str | None = None,
    genre_blocage: str | None = None,
) -> None:
    with closing(sqlite3.connect(chemin)) as con:
        con.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_at, started_at, "
            "completed_at, project_id, tenant, block_kind, result) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ident, titre, corps, assigne, statut,
                cree if cree is not None else epoque(600),
                debut, fin, projet, tenant, genre_blocage, "RESULTAT-JAMAIS-LU",
            ),
        )  # fmt: skip
        con.commit()


def evenement_carte(chemin: Path, ident: str, sorte: str, cree: int) -> None:
    with closing(sqlite3.connect(chemin)) as con:
        con.execute(
            "INSERT INTO task_events (task_id, kind, payload, created_at) VALUES (?, ?, ?, ?)",
            (ident, sorte, json.dumps({"note": "CHARGE-JAMAIS-LUE"}), cree),
        )
        con.commit()


def ecrire_json(chemin: Path, donnees: Any) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return chemin


def catalogue_pulse(genere_le: str | None = None) -> dict[str, Any]:
    cat: dict[str, Any] = {
        "version": 1,
        "outil": "empire pulse recenser",
        "declencheurs": [],
        "resume": {
            "total": 7,
            "par_categorie": {
                "cron_hermes": {"total": 4, "par_etat": {}, "par_appel_modele": {}},
                "launchagents": {"total": 3, "par_etat": {}, "par_appel_modele": {}},
            },
            "a_qualifier": ["cron_hermes:x", "launchagents:y"],
        },
    }
    if genere_le is not None:
        cat["genere_le"] = genere_le
    return cat


def catalogue_armurerie() -> dict[str, Any]:
    return {
        "format": 1,
        "racine": "~/h",
        "profils": ["default", "p1", "p2"],
        "resume": {
            "skill": {"default": 5, "p1": 2},
            "outil": {"default": 3, "p2": 1},
        },
        "armes": [],
        "anomalies": [{"fichier": "~/h/x"}],
    }


def lieu_pulse(tmp_path: Path) -> Path:
    return tmp_path / "empire" / "orion" / "pulse" / "catalogue.json"


def lieu_armurerie(tmp_path: Path) -> Path:
    return tmp_path / "empire" / "orion" / "armurerie" / "catalogue.json"


def date_fichier(chemin: Path, minutes_avant: float) -> float:
    t = (MAINTENANT - timedelta(minutes=minutes_avant)).timestamp()
    os.utime(chemin, (t, t))
    return t


def registre_personnel(tmp_path: Path, lignes: list[dict[str, Any]]) -> Path:
    dossier = tmp_path / "personnel"
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / "registre.jsonl"
    fichier.write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes) + "\n",
        encoding="utf-8",
    )
    return fichier


def instant(reg: dict, maintenant: datetime = MAINTENANT) -> dict[str, Any]:
    return module("sources").instantane(reg, maintenant=maintenant)


def heure(texte: str | None) -> datetime | None:
    if texte is None:
        return None
    moment = datetime.fromisoformat(texte)
    assert moment.tzinfo is not None, f"heure sans fuseau : {texte}"
    return moment


# ---------------------------------------------------------------- doublure de fastapi


class HTTPException(Exception):
    def __init__(self, status_code: int, detail: Any = None, headers: Any = None):
        super().__init__(status_code, detail)
        self.status_code = status_code
        self.detail = detail


class APIRouter:
    def __init__(self, *args: Any, **kwargs: Any):
        self.routes: list[tuple[str, str, Any]] = []

    def _decor(self, methode: str, chemin: str):
        def poser(fn):
            self.routes.append((methode, chemin, fn))
            return fn

        return poser

    def get(self, chemin: str, *a: Any, **k: Any):
        return self._decor("GET", chemin)

    def post(self, chemin: str, *a: Any, **k: Any):
        return self._decor("POST", chemin)

    def put(self, chemin: str, *a: Any, **k: Any):
        return self._decor("PUT", chemin)

    def patch(self, chemin: str, *a: Any, **k: Any):
        return self._decor("PATCH", chemin)

    def delete(self, chemin: str, *a: Any, **k: Any):
        return self._decor("DELETE", chemin)

    def websocket(self, chemin: str, *a: Any, **k: Any):
        return self._decor("WEBSOCKET", chemin)

    def api_route(self, chemin: str, *a: Any, methods: Any = None, **k: Any):
        return self._decor(",".join(methods or ["GET"]), chemin)


def installer_fastapi(monkeypatch) -> types.ModuleType:
    faux = types.ModuleType("fastapi")
    faux.APIRouter = APIRouter
    faux.HTTPException = HTTPException
    monkeypatch.setitem(sys.modules, "fastapi", faux)
    return faux


def charger_plugin_api(monkeypatch) -> types.ModuleType:
    """`plugin_api.py` chargé par son chemin de fichier, comme Hermes le charge."""
    installer_fastapi(monkeypatch)
    chemin = PLUGIN / "dashboard" / "plugin_api.py"
    spec = importlib.util.spec_from_file_location("orion_plugin_api_essai", chemin)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "orion_plugin_api_essai", mod)
    spec.loader.exec_module(mod)
    return mod


def route(mod: types.ModuleType, methode: str, chemin: str):
    for m, c, fn in mod.router.routes:
        if m == methode and c == chemin:
            return fn
    raise AssertionError(f"route absente : {methode} {chemin}")


def appeler(fn, *args: Any) -> Any:
    if inspect.iscoroutinefunction(fn):
        return asyncio.run(fn(*args))
    return fn(*args)


# ---------------------------------------------------------------- doublure de hermes_cli


class Kanban:
    """Ce que la voie native reçoit : les connexions ouvertes et les cartes créées. Comme
    Hermes, une clé d'idempotence déjà posée rend la carte qui la porte."""

    def __init__(self, panne: Exception | None = None):
        self.connexions: list[dict[str, Any]] = []
        self.creations: list[dict[str, Any]] = []
        self.par_cle: dict[str, str] = {}
        self.panne = panne


def installer_hermes(monkeypatch, panne: Exception | None = None) -> Kanban:
    etat = Kanban(panne)
    paquet = types.ModuleType("hermes_cli")
    paquet.__path__ = []  # un paquet
    kdb = types.ModuleType("hermes_cli.kanban_db")
    kconn = types.ModuleType("hermes_cli.kanban_db_connect")

    @contextlib.contextmanager
    def connect_closing(db_path: Any = None, *, board: Any = None):
        conn = types.SimpleNamespace(board=board, ferme=False)
        etat.connexions.append({"db_path": db_path, "board": board, "conn": conn})
        try:
            yield conn
        finally:
            conn.ferme = True

    def create_task(conn: Any, **kw: Any) -> str:
        if etat.panne is not None:
            raise etat.panne
        assert not conn.ferme, "create_task appelé hors de la connexion"
        etat.creations.append(dict(kw, _conn_board=conn.board))
        cle = kw.get("idempotency_key")
        if cle and cle in etat.par_cle:
            return etat.par_cle[cle]
        ident = f"t_{len(etat.par_cle) + 1:04d}"
        if cle:
            etat.par_cle[cle] = ident
        return ident

    kconn.connect_closing = connect_closing
    kdb.create_task = create_task
    paquet.kanban_db = kdb
    paquet.kanban_db_connect = kconn
    monkeypatch.setitem(sys.modules, "hermes_cli", paquet)
    monkeypatch.setitem(sys.modules, "hermes_cli.kanban_db", kdb)
    monkeypatch.setitem(sys.modules, "hermes_cli.kanban_db_connect", kconn)
    return etat


def cle_attendue(titre: str, texte: str = "", jeton: str = "") -> str:
    import hashlib

    brut = json.dumps(
        {"titre": titre, "texte": texte, "jeton": jeton},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return "orion:" + hashlib.sha256(brut).hexdigest()[:32]
