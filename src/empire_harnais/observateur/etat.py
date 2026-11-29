"""L'état de l'observateur : ce qui est déjà fait, carte par carte, et le verrou d'un board.

Un fichier JSON par board (`etat-<board>.json`) dans `observateur.etat`, réécrit d'un coup à
chaque note (remplacement atomique du flux, `flux.kanban.sauver_curseur`), sous le verrou du
board (`flux.kanban.verrou`) : le crochet d'un worker et le lecteur de task_events ne traitent
jamais la même carte en même temps. Hermes vérifie la clé d'idempotence hors de son verrou
d'écriture (kanban_db.py:1224-1232) : sans ce verrou, deux créations simultanées doubleraient.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from empire_harnais.flux.kanban import lire_curseur, sauver_curseur, verrou
from empire_harnais.observateur import reglages as R


class Etat:
    """Les notes d'un board : `cartes[carte][cle] = valeur`."""

    def __init__(self, fichier: Path):
        self.fichier = fichier
        self._donnees = lire_curseur(fichier) or {"cartes": {}}

    def note(self, carte: str, cle: str) -> Any:
        return self._donnees["cartes"].get(carte, {}).get(cle)

    def noter(self, carte: str, cle: str, valeur: Any) -> None:
        cartes = dict(self._donnees["cartes"])
        cartes[carte] = {**cartes.get(carte, {}), cle: valeur}
        self._donnees = {**self._donnees, "cartes": cartes}
        sauver_curseur(self.fichier, self._donnees)


@contextmanager
def tenir(reglages: dict[str, Any], board: str) -> Iterator[Etat]:
    dossier = R.dossier_etat(reglages)
    dossier.mkdir(parents=True, exist_ok=True)
    with verrou(dossier / f"etat-{board}.verrou"):
        yield Etat(dossier / f"etat-{board}.json")
