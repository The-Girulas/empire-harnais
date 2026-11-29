"""Le scan gitleaks avant chaque commit et chaque envoi. Fermé par défaut : tout ce qui
empêche de savoir (gitleaks absent, en erreur, réglé par la cible, ou qui n'a rien lu) est
un refus, jamais un « rien trouvé ».

Deux pièges relevés sur gitleaks 8.30.1 le 28 octobre 2026 :
- `gitleaks git` sur une plage que git refuse rend 0 et « no leaks found », « 0 commits
  scanned » : le nombre de commits lus est donc comparé à `git rev-list --count` ;
- un `.gitleaks.toml` à la racine de la cible remplace les règles par défaut, un
  `.gitleaksignore` en fait taire : le premier est refusé, le second neutralisé (`-i` vers un
  dossier vide), et `--ignore-gitleaks-allow` fait lire les lignes marquées `gitleaks:allow`.
Seuls la règle, le fichier, la ligne et le commit sortent d'ici, jamais la valeur (`--redact`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.depot import reglages as rg

CODE_FUITE = 99
REGLAGES_CIBLE = (".gitleaks.toml",)
COMMITS_LUS = re.compile(r"(\d+) commits scanned")


class ScanImpossible(RuntimeError):
    """Le scan n'a pas pu conclure : on refuse, comme pour une fuite."""


@dataclass(frozen=True)
class Fuite:
    regle: str
    fichier: str
    ligne: int
    commit: str = ""

    def ligne_texte(self) -> str:
        ou = f"{self.fichier}:{self.ligne}"
        return f"fuite ({self.regle}) : {ou}" + (
            f", commit {self.commit[:12]}" if self.commit else ""
        )


def _env() -> dict[str, str]:
    """Sans réglage gitleaks hérité : seules les règles par défaut de gitleaks valent."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GITLEAKS_")}


def _lancer(argv: list[str], reglages: dict[str, Any], env: dict[str, str], cwd: Path):
    try:
        return subprocess.run(
            argv, capture_output=True, text=True, env=env, cwd=cwd,
            timeout=rg.v(reglages, "delai_s"), check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ScanImpossible(
            f"gitleaks n'a pas pu tourner : {type(exc).__name__}"
        ) from exc


def _rapport(chemin: Path, racine: Path | None) -> list[Fuite]:
    try:
        brut = json.loads(chemin.read_text(encoding="utf-8") or "[]")
    except (OSError, ValueError) as exc:
        raise ScanImpossible("rapport gitleaks illisible") from exc
    fuites = []
    for f in brut:
        fichier = str(f.get("File", ""))
        if racine is not None and fichier.startswith(str(racine) + "/"):
            fichier = fichier[len(str(racine)) + 1 :]
        fuites.append(Fuite(str(f.get("RuleID", "")), fichier, int(f.get("StartLine", 0)),
                            str(f.get("Commit", ""))))  # fmt: skip
    return sorted(fuites, key=lambda x: (x.fichier, x.ligne, x.regle))


def _arguments(rapport: Path, vide: Path) -> list[str]:
    return [
        "--no-banner", "--no-color", "--redact", "--report-format", "json",
        "--report-path", str(rapport),
        "--exit-code", str(CODE_FUITE), "-i", str(vide), "--ignore-gitleaks-allow",
    ]  # fmt: skip


def _conclure(fini, rapport: Path, racine: Path | None) -> list[Fuite]:
    if fini.returncode not in (0, CODE_FUITE):
        raise ScanImpossible(f"gitleaks en erreur (code {fini.returncode})")
    fuites = _rapport(rapport, racine)
    if fini.returncode == CODE_FUITE and not fuites:
        raise ScanImpossible("gitleaks signale une fuite sans la nommer")
    return fuites


def scanner_dossier(dossier: Path, reglages: dict[str, Any]) -> list[Fuite]:
    """Les fuites d'un dossier (l'export de ce qui va être commis). Chemins relatifs au dossier."""
    dossier = Path(dossier).resolve()
    if not dossier.is_dir():
        raise ScanImpossible(f"rien à scanner : {dossier} n'est pas un dossier")
    for nom in REGLAGES_CIBLE:
        if (dossier / nom).exists():
            raise ScanImpossible(
                f"{nom} dans la cible : il remplacerait les règles de gitleaks"
            )
    with tempfile.TemporaryDirectory(prefix="empire-depot-scan-") as tmp:
        rapport, vide = Path(tmp) / "rapport.json", Path(tmp) / "vide"
        vide.mkdir()
        argv = [
            rg.v(reglages, "gitleaks"),
            "dir",
            str(dossier),
            *_arguments(rapport, vide),
        ]
        fini = _lancer(argv, reglages, _env(), Path(tmp))
        return _conclure(fini, rapport, dossier)


def scanner_historique(git, plage: str, reglages: dict[str, Any]) -> list[Fuite]:
    """Les fuites des commits d'une plage (`HEAD`, `origin/main..HEAD`). Refus si gitleaks n'a
    pas lu exactement les commits que git y compte."""
    attendus = git.run("rev-list", "--count", plage, check=False)
    if attendus.returncode != 0:
        raise ScanImpossible(f"plage illisible pour git : {plage}")
    for nom in REGLAGES_CIBLE:
        if (git.work_tree / nom).exists():
            raise ScanImpossible(
                f"{nom} dans l'arbre : il remplacerait les règles de gitleaks"
            )
    with tempfile.TemporaryDirectory(prefix="empire-depot-scan-") as tmp:
        rapport, vide = Path(tmp) / "rapport.json", Path(tmp) / "vide"
        vide.mkdir()
        argv = [rg.v(reglages, "gitleaks"), "git", f"--log-opts={plage}", "--log-level", "info",
                *_arguments(rapport, vide), str(git.work_tree)]  # fmt: skip
        fini = _lancer(argv, reglages, {**_env(), **git.env()}, Path(tmp))
        lus = COMMITS_LUS.findall(fini.stdout + fini.stderr)
        if not lus or int(lus[-1]) != int(attendus.stdout.strip()):
            raise ScanImpossible(
                f"gitleaks a lu {lus[-1] if lus else '?'} commits sur {attendus.stdout.strip()}"
            )
        return _conclure(fini, rapport, None)
