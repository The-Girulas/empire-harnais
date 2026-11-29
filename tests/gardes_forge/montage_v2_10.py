"""Le montage des tests du paquet V2-10 : une fausse racine de Hermes sous `tmp_path`, un atelier
hors d'elle, des réglages complets, un flux qui enregistre, et le filtre `approvals.deny` du
Hermes installé, chargé par son chemin sans rien écrire.

Les noms de profils sont quelconques (`forge`, `atelier`, `orch`) : le rappel doit les lire dans
les réglages, jamais les supposer (V210-13).
"""

from __future__ import annotations

import fnmatch
import importlib
import importlib.util
import os
import pwd
import sys
import types
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FORGE = "forge"
ATELIER = "atelier"
ORCH = "orch"
CTRL = "ctrl"
SUFFIXE = "-essai"

MARQUE = "CONTENU-SECRET-DE-TEST-0042"
TETE = "Garde de l'Empire (config_hermes) : "
TETE_PANNE = "Garde de l'Empire (config_hermes) en panne : "

SOUS_COMMANDES = [
    "config",
    "profile",
    "gateway",
    "cron",
    "skills",
    "plugins",
    "update",
    "setup",
]

_ABSENT = object()


def module():
    """Le paquet sous test ; absent aujourd'hui, d'où le rouge."""
    return importlib.import_module("empire_harnais.gardes_forge")


@dataclass
class Lieux:
    """La fausse racine de Hermes et un atelier hors d'elle."""

    hermes: Path
    atelier: Path

    @classmethod
    def poser(cls, base: Path) -> Lieux:
        hermes = base / "maison" / "hh"
        for sous in (
            "profiles/forge/skills",
            "kanban/workspaces/t_1",
            "kanban/boards/b/workspaces/t_2",
            "kanban/boards/b/c/workspaces",
            "cron",
        ):
            (hermes / sous).mkdir(parents=True, exist_ok=True)
        (hermes / "config.yaml").write_text("model: x\n", encoding="utf-8")
        (hermes / "profiles" / "forge" / "config.yaml").write_text(
            "model: y\n", encoding="utf-8"
        )
        atelier = base / "atelier"
        atelier.mkdir(parents=True, exist_ok=True)
        return cls(hermes=hermes, atelier=atelier)


def reglages_base(
    lieux: Lieux | None,
    gardes: Mapping[str, Any] | None = None,
    **ailleurs: Any,
) -> dict[str, Any]:
    """Des réglages complets ; `ailleurs` remplace une table entière (`chemins=...`)."""
    base: dict[str, Any] = {
        "chemins": {"hermes": str(lieux.hermes) if lieux else None},
        "profils": {
            "orchestrateur": ORCH,
            "controleur": CTRL,
            "suffixe_essai": SUFFIXE,
        },
        "generaux": {FORGE: {}, ATELIER: {}},
        "commandes": {"hermes": ["hermes"]},
    }
    base.update(ailleurs)
    if gardes is not None:
        base["gardes_forge"] = dict(gardes)
    return base


@dataclass
class Flux:
    """L'écrivain du flux : enregistre chaque événement."""

    evenements: list[dict[str, Any]] = field(default_factory=list)

    def __call__(self, evenement: dict[str, Any]) -> None:
        self.evenements.append(dict(evenement))


def garde(
    reglages: Any,
    *,
    profil: Any = FORGE,
    environ: Mapping[str, str] | None = None,
    flux: Any = None,
):
    """Un `GardeConfig` ; `profil` est un nom, un appelable, ou None (pas de lecteur)."""
    m = module()
    lecteur = profil if (profil is None or callable(profil)) else (lambda: profil)
    return m.GardeConfig(
        reglages,
        profil=lecteur,
        environ={} if environ is None else environ,
        ecrire_flux=flux,
    )


def ecrire(g, chemin: Any = _ABSENT, *, outil: str = "write_file", **args: Any):
    """Un appel de `write_file` (ou d'un autre outil) vers `chemin`, contenu marqué."""
    charge_args: dict[str, Any] = dict(args)
    if chemin is not _ABSENT:
        charge_args["path"] = chemin if not isinstance(chemin, Path) else str(chemin)
    if outil == "write_file":
        charge_args.setdefault("content", MARQUE)
    return g.pre_tool_call(
        tool_name=outil, args=charge_args, task_id="x", session_id="s", tool_call_id="c"
    )


def v4a(*lignes: str) -> str:
    """Un corps de patch V4A, marqué."""
    return "\n".join(["*** Begin Patch", *lignes, f"+{MARQUE}", "*** End Patch"])


def refuse(r: Any, *, panne: bool | None = False) -> str:
    """Le refus attendu ; `panne=None` admet les deux têtes. Rend le message."""
    assert isinstance(r, dict), f"refus attendu, reçu {r!r}"
    assert r.get("action") == "block", r
    message = r.get("message")
    assert isinstance(message, str) and message.strip(), r
    if panne is None:
        assert message.startswith((TETE, TETE_PANNE)), message
    elif panne:
        assert message.startswith(TETE_PANNE), message
    else:
        assert message.startswith(TETE), message
    assert MARQUE not in message, "le message recopie le contenu écrit"
    return message


def permis(r: Any) -> None:
    assert r is None, f"appel permis attendu, reçu {r!r}"


# ------------------------------------------------------------------ le filtre de Hermes

RACINE_HERMES = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".hermes" / "hermes-agent"
DETECTION = RACINE_HERMES / "tools" / "approval_detection.py"
PLANCHERS = RACINE_HERMES / "tools" / "approval_floors.py"
# La boucle de `_match_user_deny_rule` (tools/approval_floors.py:34-42), recopiée par `bloque`.
BOUCLE = (
    "candidate = command_variant.lower().strip()",
    "fnmatch.fnmatchcase(candidate, pattern.lower())",
    "globs = [p.strip() for p in deny_patterns if isinstance(p, str) and p.strip()]",
)


def hermes_present() -> bool:
    return DETECTION.is_file() and PLANCHERS.is_file()


def charger_detection(monkeypatch):
    """`tools/approval_detection.py` du Hermes installé, chargé par son chemin.

    Le paquet `tools` est un espace vide qui pointe sur son dossier (pour l'import paresseux de
    `tools.ansi_strip`) ; `hermes_constants` et `cron` sont rendus inimportables (leurs imports
    sont sous `try`). Rien n'est écrit : `-B` et `PYTHONDONTWRITEBYTECODE` sur la ligne de test.
    """
    texte = PLANCHERS.read_text(encoding="utf-8")
    for ligne in BOUCLE:
        assert ligne in texte, f"la boucle de Hermes a changé : {ligne!r} absente"
    paquet = types.ModuleType("tools")
    paquet.__path__ = [str(DETECTION.parent)]
    monkeypatch.setitem(sys.modules, "tools", paquet)
    monkeypatch.setitem(sys.modules, "hermes_constants", None)
    monkeypatch.setitem(sys.modules, "cron", None)
    monkeypatch.delitem(sys.modules, "tools.ansi_strip", raising=False)
    spec = importlib.util.spec_from_file_location("tools.approval_detection", DETECTION)
    detection = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "tools.approval_detection", detection)
    spec.loader.exec_module(detection)
    return detection


def bloque(detection, commande: str, motifs: list[str]) -> str | None:
    """Le motif qui bloque `commande` selon Hermes (approval_floors.py:34-42), ou None."""
    globs = [p.strip() for p in motifs if isinstance(p, str) and p.strip()]
    for variante in detection._deny_command_variants(commande):
        candidat = variante.lower().strip()
        for motif in globs:
            if fnmatch.fnmatchcase(candidat, motif.lower()):
                return motif
    return None


def bloque_texte_entier(commande: str, motifs: list[str]) -> str | None:
    """Le cœur du filtre, sans Hermes : le texte entier seul."""
    candidat = commande.lower().strip()
    for motif in motifs:
        if fnmatch.fnmatchcase(candidat, motif.strip().lower()):
            return motif
    return None
