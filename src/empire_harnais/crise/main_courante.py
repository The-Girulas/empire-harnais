"""La main courante, produite depuis le flux seul, sans effacement (K-8, K-9).

Une ligne : `<ts ISO Z> | profil | type | statut | carte | outil | coût`, un champ absent écrit
`-`. Le coût est `cout_usd` de l'événement, à quatre décimales suivies de `USD` (V23-11, la forme
de `pulse.couts.main_courante` ; arbitrage 28) : un coût inconnu reste `-`, jamais zéro.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from empire_harnais.crise import _journal, _temps
from empire_harnais.crise.modes import ActeRefuse
from empire_harnais.flux import reglages as flux_reglages

_FICHIER_DU_JOUR = re.compile(r"^(\d{4}-\d{2}-\d{2})\.jsonl$")
_CHAMPS = ("profil", "type", "statut", "carte", "outil")
_COUT = "cout_usd"  # en fin de ligne (V23-11)
_NOM = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")


def _fichiers(dossier: Path, debut: datetime, fin: datetime) -> list[Path]:
    """Les fichiers du jour dont la date est à un jour près dans la fenêtre."""
    if not dossier.is_dir():
        return []
    bas = debut.date() - timedelta(days=1)
    haut = fin.date() + timedelta(days=1)
    gardes = []
    for chemin in sorted(dossier.iterdir()):
        m = _FICHIER_DU_JOUR.match(chemin.name)
        if not (m and chemin.is_file()):
            continue
        try:
            jour = datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            continue
        if bas <= jour <= haut:
            gardes.append(chemin)
    return gardes


def _cout(valeur: Any) -> str:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return "-"
    return f"{valeur:.4f} USD"


def _ligne(ev: dict[str, Any], moment: datetime) -> str:
    champs = [str(ev[c]) if ev.get(c) not in (None, "") else "-" for c in _CHAMPS]
    return " | ".join([_temps.iso(moment), *champs, _cout(ev.get(_COUT))])


def produire(
    *,
    debut: datetime,
    fin: datetime,
    reglages: dict[str, Any],
    exercice: bool = False,
) -> list[str]:
    """Une ligne par événement du flux, de `debut` inclus à `fin` exclue, triée par heure.

    Une ligne illisible donne `<fichier>:<n> | ligne illisible`, jamais un silence. Hors
    exercice, les événements de la source `crise-exercice` sont écartés."""
    if debut.tzinfo is None or fin.tzinfo is None:
        raise ActeRefuse(
            ["fenêtre sans fuseau : debut et fin doivent porter un fuseau"]
        )
    evenements: list[tuple[datetime, int, str]] = []
    illisibles: list[str] = []
    ordre = 0
    for chemin in _fichiers(flux_reglages.dossier_flux(reglages), debut, fin):
        texte = chemin.read_text(encoding="utf-8", errors="replace")
        for numero, brut in enumerate(texte.splitlines(), 1):
            if not brut.strip():
                continue
            try:
                ev = json.loads(brut)
                moment = _temps.lire_iso(ev.get("ts")) if isinstance(ev, dict) else None
            except ValueError:
                moment = None
            if moment is None:
                illisibles.append(f"{chemin.name}:{numero} | ligne illisible")
                continue
            if not exercice and ev.get("source") == _journal.SOURCE_EXERCICE:
                continue
            if debut <= moment < fin:
                ordre += 1
                evenements.append((moment, ordre, _ligne(ev, moment)))
    evenements.sort(key=lambda x: (x[0], x[1]))
    return [ligne for _, _, ligne in evenements] + illisibles


def ecrire(
    *,
    nom: str,
    debut: datetime,
    fin: datetime,
    reglages: dict[str, Any],
    exercice: bool = False,
) -> Path:
    """Écrit `<dossier>/main-courante/<nom>.md` ; sur un fichier existant, seules les lignes
    neuves s'ajoutent, en fin, et le contenu d'avant reste octet pour octet."""
    if not _NOM.match(nom):
        raise ActeRefuse([f"nom : {nom!r} n'est pas un nom de fichier simple"])
    lignes = produire(debut=debut, fin=fin, reglages=reglages, exercice=exercice)
    chemin = _journal.dossier(reglages) / "main-courante" / f"{nom}.md"
    if not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        entete = "# Main courante" + (" · EXERCICE" if exercice else "")
        corps = "\n".join([entete, "", *lignes]) + "\n"
        chemin.write_bytes(corps.encode("utf-8"))
        return chemin
    existant = chemin.read_bytes()
    presentes = Counter(existant.decode("utf-8", errors="replace").splitlines())
    neuves = []
    for ligne in lignes:
        if presentes[ligne] > 0:
            presentes[ligne] -= 1
        else:
            neuves.append(ligne)
    if neuves:
        ajout = (
            ("" if existant.endswith(b"\n") or not existant else "\n")
            + "\n".join(neuves)
            + "\n"
        )
        with chemin.open("ab") as f:
            f.write(ajout.encode("utf-8"))
    return chemin
