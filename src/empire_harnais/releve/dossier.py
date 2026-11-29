"""Le dossier d'une relève : `<releve.dossier>/<profil>/` (droits 700).

plan.json                 ce que `preparer` a arrêté (source, empreinte de la source, cibles)
etat.json                 la phase (preparee, appliquee, interrompue, defaite, cloturee),
                          les commits, les routines ajoutées, les points cochés
journal.jsonl             une ligne par opération, chronométrée
autorisation-modele.yaml  l'autorisation que le Monarque dépose dans le dossier du garde
sauvegarde/               l'archive de `hermes backup` (elle porte les secrets)
jobs-avant.json           les routines relevées avant la mise à jour
depot.git/                le point de retour git
empreinte-avant.json      l'empreinte du profil avant la mise à jour
comparaison.json          l'écart, octet pour octet, après le retour arrière
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Any

PHASES_EN_COURS = ("appliquee", "interrompue")


def maintenant() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


class DossierReleve:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)

    def __truediv__(self, nom: str) -> Path:
        return self.chemin / nom

    def existe(self) -> bool:
        return (self.chemin / "etat.json").is_file()

    def creer(self) -> None:
        self.chemin.mkdir(parents=True, exist_ok=True)
        os.chmod(self.chemin, 0o700)

    def archiver(self) -> Path:
        """Range une relève finie sous archives/<profil>-<horodatage>/ avant une nouvelle."""
        horodatage = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        cible = self.chemin.parent / "archives" / f"{self.chemin.name}-{horodatage}"
        cible.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(cible.parent, 0o700)
        self.chemin.rename(cible)
        return cible

    def _lire(self, nom: str) -> dict[str, Any] | None:
        try:
            return json.loads((self.chemin / nom).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def _ecrire(self, nom: str, donnees: Any) -> None:
        cible = self.chemin / nom
        tmp = cible.with_name(f".{nom}.tmp")
        tmp.write_text(
            json.dumps(donnees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(tmp, cible)

    def etat(self) -> dict[str, Any] | None:
        return self._lire("etat.json")

    def ecrire_etat(self, etat: dict[str, Any]) -> None:
        self._ecrire("etat.json", etat)

    def plan(self) -> dict[str, Any] | None:
        return self._lire("plan.json")

    def ecrire_plan(self, plan: dict[str, Any]) -> None:
        self._ecrire("plan.json", plan)

    def ecrire_json(self, nom: str, donnees: Any) -> None:
        self._ecrire(nom, donnees)

    def lire_json(self, nom: str) -> Any:
        return self._lire(nom)

    def journaliser(self, ligne: dict[str, Any]) -> None:
        with open(self.chemin / "journal.jsonl", "a", encoding="utf-8") as f:
            f.write(
                json.dumps({"ts": maintenant(), **ligne}, ensure_ascii=False) + "\n"
            )
