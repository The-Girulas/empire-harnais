"""La relecture hebdomadaire du ledger du curateur, jouée par la routine de suivi (V27-8 ;
arbitrage 16).

Avec `actes=True`, une fois par fenêtre `organisation.ledger_fenetre` (défaut une semaine), le
suivi copie le ledger de chaque profil (`<foyer>/skills/.curator_ledger.jsonl`, le fichier de
Hermes, tools/skill_ledger.py:4) hors de `chemins.hermes`, sous son propre dossier d'état
(`<état>/ledgers/<profil>.jsonl`, droits 600), puis le relit par `organisation.relire_ledger`.
Un profil dont la relecture porte une entrée à relire (du curateur, ou un retrait) ou une ligne
illisible donne une alerte N4, sans contenu : les comptes seuls. Un ledger absent ne dit rien.

Les profils : l'orchestrateur (`profils.orchestrateur`), chaque clé de `generaux`, puis
`profils.controleur`. Le foyer de `default`, le profil racine de Hermes qui ne se renomme pas,
est `chemins.hermes` ; celui d'un autre profil, `<chemins.hermes>/profiles/<nom>`.
"""

from __future__ import annotations

import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.decision.durees import iso, lire_iso
from empire_harnais.flux import reglages as rg
from empire_harnais.organisation import relire_ledger
from empire_harnais.organisation import reglages as org

SORTE = "ledger_curateur"
NIVEAU = "N4"
PROFIL_RACINE = "default"  # le profil racine de Hermes (EX-615)
LEDGER = Path("skills") / ".curator_ledger.jsonl"
DOSSIER = "ledgers"


def profils(reglages: dict[str, Any]) -> list[str]:
    noms = [config.valeur(reglages, "profils.orchestrateur", None)]
    noms += [str(g) for g in (config.valeur(reglages, "generaux", None) or {})]
    noms.append(config.valeur(reglages, "profils.controleur", None))
    rendu: list[str] = []
    for n in noms:
        if isinstance(n, str) and n and n not in rendu:
            rendu.append(n)
    return rendu


def foyer(reglages: dict[str, Any], profil: str) -> Path:
    racine = rg.dossier_hermes(reglages)
    return racine if profil == PROFIL_RACINE else racine / "profiles" / profil


def _due(
    memoire: dict[str, Any], reglages: dict[str, Any], maintenant: datetime
) -> bool:
    dernier = lire_iso(memoire.get("dernier"))
    return dernier is None or maintenant - dernier >= org.fenetre(reglages)


def _copier(source: Path, cible: Path) -> None:
    cible.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copyfile(source, cible)
    os.chmod(cible, 0o600)


def _alerte(profil: str, rapport: dict[str, Any], source: str) -> dict[str, Any]:
    texte = (
        f"Ledger du curateur de {profil} depuis {rapport['depuis']} : "
        f"{rapport['entrees']} entrées, {len(rapport['a_relire'])} à relire "
        f"(curateur ou retrait), {rapport['illisibles']} illisibles."
    )
    return {"niveau": NIVEAU, "texte": texte, "source": source, "sorte": SORTE}


def agir(
    reglages: dict[str, Any],
    memoire: dict[str, Any] | None,
    etat: Path,
    maintenant: float,
    *,
    source: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Les alertes de ce passage et la mémoire neuve ; rien avant la fin de la fenêtre.
    `source` est celle des alertes de la routine qui l'appelle."""
    neuve = dict(memoire or {})
    instant = datetime.fromtimestamp(float(maintenant), tz=UTC)
    if not _due(neuve, reglages, instant):
        return [], neuve
    alertes = []
    for profil in profils(reglages):
        original = foyer(reglages, profil) / LEDGER
        if not original.is_file():
            continue
        cible = Path(etat) / DOSSIER / f"{profil}.jsonl"
        _copier(original, cible)
        rapport = relire_ledger(cible, reglages, instant)
        if rapport["a_relire"] or rapport["illisibles"]:
            alertes.append(_alerte(profil, rapport, source))
    neuve["dernier"] = iso(instant)
    return alertes, neuve
