"""Le journal du garde : une ligne JSON par verdict, sans contenu de commande.

On y écrit l'adaptateur, l'outil, le verdict, les motifs (code, cible, chemin protégé),
les fiches d'autorisation utilisées, un résumé sans contenu (`hermes -p x cron create`,
noms des programmes Bash) et l'empreinte SHA-256 de la commande pour la retrouver.
Le résumé et les cibles ne portent que des mots connus, tout autre devient « ? »
(`hermes_argv.resume`, `adaptateurs._noms_bash`, `hermes_vocabulaire.nom`).
Jamais la commande elle-même, ni un prompt, ni un argument libre, ni le contenu d'un fichier.
Une ligne entière par écriture, sous verrou exclusif (plusieurs sessions en même temps).
"""

from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import sys
from typing import Any

from empire_harnais.garde.reglages import Reglages
from empire_harnais.garde.regles import Verdict


def empreinte(texte: str) -> str:
    return "sha256:" + hashlib.sha256(texte.encode("utf-8", "replace")).hexdigest()[:16]


def entree(
    adaptateur: str,
    verdict: Verdict,
    outil: str = "",
    resume: str = "",
    texte: str | None = None,
) -> dict[str, Any]:
    ligne: dict[str, Any] = {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "garde",
        "adaptateur": adaptateur,
        "verdict": "accepte" if verdict.accepte else "refuse",
    }
    if outil:
        ligne["outil"] = outil
    if resume:
        ligne["resume"] = resume
    if verdict.motifs:
        ligne["motifs"] = [_motif(m.code, m.cible, m.chemin) for m in verdict.motifs]
    if verdict.autorisations:
        ligne["autorisations"] = list(verdict.autorisations)
    if texte is not None:
        ligne["empreinte"] = empreinte(texte)
    return ligne


def _motif(code: str, cible: str, chemin: str | None) -> dict[str, str]:
    m = {"code": code, "cible": cible}
    if chemin:
        m["chemin"] = chemin
    return m


def consigner(reg: Reglages, ligne: dict[str, Any]) -> bool:
    """Ajoute une ligne au journal ; rend False (et le dit sur stderr) si l'écriture échoue."""
    if reg.avertissement:
        ligne = {**ligne, "avertissement": reg.avertissement}
    try:
        os.makedirs(os.path.dirname(reg.journal) or ".", exist_ok=True)
        donnees = (json.dumps(ligne, ensure_ascii=False) + "\n").encode("utf-8")
        with open(reg.journal, "ab") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                f.write(donnees)
                f.flush()
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
        return True
    except OSError as e:
        print(f"Garde : journal non écrit ({e}).", file=sys.stderr)
        return False


def lire(reg: Reglages) -> list[dict[str, Any]]:
    if not os.path.exists(reg.journal):
        return []
    with open(reg.journal, encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]
