"""Montages des essais des portes : réglages réels pointés vers un dossier temporaire, un Tableau
au schéma de Hermes, et l'adaptateur des quatre appels natifs que fait le plugin.

L'adaptateur d'essai remplace Hermes seul (jamais le harnais) : chemin de la base comme
`kanban_db_path` (hermes_cli/kanban_db.py:539-565 : `HERMES_KANBAN_DB` épinglée gagne sans
`board=`, et toujours en worker ; sinon `default` à la racine, ou `kanban/boards/<slug>/kanban.db`),
commentaire comme `add_comment` (1670-1685). Le vrai adaptateur est éprouvé dans le vrai Hermes
(test_hermes_reel.py).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import pytest

from empire_harnais.portes import Portes, longcours

from . import kanban_hermes as kh

MONARQUE = "Monarque"


@dataclass
class HermesEssai:
    racine: Path
    profil_nom: str = "redacteur-essai"
    cwd: str = ""
    board: str = "default"
    inscriptions: list = field(default_factory=list)
    # L'environnement de la séance, partagé avec l'`Espace` (celui que lit le vrai Hermes).
    environ: dict = field(default_factory=dict)

    def chemin_db(self, board: str | None) -> Path:
        """Comme `_board_path` (kanban_db.py:553) : l'épingle gagne sans `board=` ; en worker
        (`HERMES_KANBAN_TASK`), elle gagne même sur un `board=` explicite
        (`explicit_board_intent_is_pinned`, agent/delegation_context.py:76-93)."""
        epingle = (self.environ.get("HERMES_KANBAN_DB") or "").strip()
        en_worker = bool((self.environ.get("HERMES_KANBAN_TASK") or "").strip())
        if epingle and (board is None or en_worker):
            return Path(epingle).expanduser()
        slug = (board or self.board).strip().lower()
        if slug == "default":
            return self.racine / "kanban.db"
        return self.racine / "kanban" / "boards" / slug / "kanban.db"

    def board_courant(self) -> str:
        return self.board

    def inscrire(self, board: str | None, carte: str, auteur: str, texte: str) -> None:
        self.inscriptions.append((carte, auteur))
        kh.commenter(self.chemin_db(board), carte, auteur, texte)

    def profil(self) -> str:
        return self.profil_nom

    def dossier(self) -> str:
        return self.cwd


def reglages_pour(racine: Path) -> dict:
    (racine / "Empire").mkdir(parents=True, exist_ok=True)
    (racine / "garde" / "autorisations").mkdir(parents=True, exist_ok=True)
    return {
        "monarque": MONARQUE,
        "chemins": {
            "empire": str(racine / "Empire"),
            "flux": str(racine / "Empire" / "Flux"),
            "personnel": str(racine / "Prive"),
            "hermes": str(racine / "hermes"),
        },
        "boards": {"production": ["default"]},
        "garde": {
            "journal": str(racine / "garde" / "journal.jsonl"),
            "dossier_autorisations": str(racine / "garde" / "autorisations"),
            "dossier_alias": str(racine / "bin"),
            "profils_en_service": ["default"],
        },
    }


@dataclass
class Espace:
    racine: Path
    reglages: dict
    hermes: HermesEssai
    environ: dict

    @property
    def db(self) -> Path:
        return self.hermes.chemin_db("default")

    def portes(self) -> Portes:
        return Portes(self.hermes, lambda: self.reglages, environ=self.environ)

    def appeler(self, outil: str, args: dict) -> dict | None:
        """Comme Hermes : `pre_tool_call` avec les mots de `_get_pre_tool_call_directive_details`
        (hermes_cli/plugins.py:1941-1961)."""
        return self.portes().pre_tool_call(
            tool_name=outil,
            args=args,
            task_id="session-1",
            session_id="s-1",
            tool_call_id="c-1",
            turn_id="t-1",
            api_request_id="",
            middleware_trace=[],
            telemetry_schema_version="hermes.observer.v1",
        )

    def flux(self) -> list[dict]:
        dossier = Path(self.reglages["chemins"]["flux"])
        lignes = []
        for f in sorted(dossier.glob("*.jsonl")):
            lignes += [
                json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()
            ]
        return lignes

    def flux_brut(self) -> str:
        dossier = Path(self.reglages["chemins"]["flux"])
        return "".join(
            f.read_text(encoding="utf-8") for f in sorted(dossier.glob("*.jsonl"))
        )


@pytest.fixture
def espace(tmp_path: Path) -> Espace:
    reglages = reglages_pour(tmp_path)
    environ: dict = {}
    hermes = HermesEssai(
        racine=tmp_path / "hermes", cwd=str(tmp_path / "travail"), environ=environ
    )
    (tmp_path / "travail").mkdir()
    kh.creer_base(hermes.chemin_db("default"))
    return Espace(tmp_path, reglages, hermes, environ=environ)


def poser_socle_vert(espace: Espace) -> Path:
    """Un rapport vert du socle (R79, fin L2), écrit par le harnais là où la porte de clôture le
    lit (`long_cours.socle_rapports`, sinon `<chemins.empire>/Socle`). Les essais d'avant L2
    closent des cartes de niveau operation : sans ce rapport, la porte du socle vert les refuse."""
    rapport = longcours.rapport_socle(
        jalon="essai",
        controles=[{"nom": "suite", "statut": "vert"}],
        acquis=[],
        maintenant=datetime(2026, 11, 18, 10, tzinfo=timezone.utc),
        reglages=espace.reglages,
    )
    return longcours.ecrire_rapport_socle(rapport, espace.reglages)


@pytest.fixture
def socle_vert(espace: Espace) -> Espace:
    """L'espace avec un socle vert : la porte du socle reste active et passe."""
    poser_socle_vert(espace)
    return espace


@pytest.fixture
def worker(espace: Espace) -> Espace:
    """Une séance de worker : les variables que pose `bind_worker_context`
    (gateway/session_kanban.py:163-166) pour la carte t_w1 du board default.

    Le dossier des relevés de la dorsale est celui de l'essai (`HERMES_GATEWAY_LOCK_DIR`, que
    Hermes lit avant tout, gateway/status.py:321-337) : aucun essai ne lit le vrai dossier."""
    kh.carte(espace.db, "t_w1", "Une carte ordinaire.\n")
    verrous = espace.racine / "verrous"
    verrous.mkdir(mode=0o700)
    espace.environ.update(
        {
            "HERMES_KANBAN_TASK": "t_w1",
            "HERMES_KANBAN_BOARD": "default",
            "HERMES_KANBAN_DB": str(espace.db),
            "HERMES_KANBAN_RUN_ID": "1",
            "HERMES_PROFILE": "redacteur-essai",
            "HERMES_GATEWAY_LOCK_DIR": str(verrous),
        }
    )
    return espace


def publier_dorsale(
    espace: Espace, port: int, jeton: str, role: str = "desktop-serve"
) -> Path:
    """Le relevé de la dorsale, écrit comme `publish_record` l'écrit
    (gateway/host_rendezvous.py:597-635) : `host-<role>.json` (`HostRecord.to_json`, 114-130,
    avec l'empreinte `sha256(jeton)[:16]`, 229-231) et le jeton à part, `host-<role>.token`
    en 0600 (225-226, 634). Rend le chemin du jeton."""
    dossier = Path(espace.environ["HERMES_GATEWAY_LOCK_DIR"])
    releve = {
        "role": role,
        "home": "",
        "pid": 4242,
        "createTime": 1.0,
        "startTime": 1,
        "bootEpoch": "",
        "host": "127.0.0.1",
        "port": port,
        "protocolVersion": 1,
        "tokenFingerprint": hashlib.sha256(jeton.encode()).hexdigest()[:16],
        "profiles": ["default"],
        "updatedAt": "2026-10-29T11:20:40+00:00",
    }
    (dossier / f"host-{role}.json").write_text(json.dumps(releve), encoding="utf-8")
    fichier = dossier / f"host-{role}.token"
    fichier.write_text(jeton, encoding="utf-8")
    fichier.chmod(0o600)
    return fichier
