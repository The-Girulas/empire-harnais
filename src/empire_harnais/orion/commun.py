"""Réglages d'orion, chemins, masque des secrets et lecture des heures (A1-1, A1-8, A1-9)."""

from __future__ import annotations

import copy
import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg

DEFAUTS: dict[str, Any] = {
    "complet": False,
    "flux": {"jours": 1},
    "prix": None,
    "peremption_s": {
        "flux": 3600,
        "tableau": None,
        "couts": 7200,
        "pulse": 172800,
        "armurerie": 172800,
        "routines": None,
        "effet": None,
        "projets": None,
    },
    "boards": None,
    "tableau": {"titre_max": 120, "max_cartes": 200},
    "couts": {"fichier": None, "champs": None},
    "catalogues": {"pulse": None, "armurerie": None},
    "projets": {"dossier": None},
    "demande": {"board": None, "titre_max": 200, "corps_max": 4000, "souhaits_max": 20},
}
MASQUE = "[masqué]"
ENTIERS = ("flux.jours", "tableau.titre_max", "tableau.max_cartes")
PEREMPTIONS = (
    "flux", "tableau", "couts", "pulse", "armurerie", "routines", "effet", "projets",
)  # fmt: skip


class Coupee(Exception):
    """Une source qui ne se lit pas ; le message est la raison."""


def lire(reg: dict, cle: str) -> Any:
    return config.valeur(
        reg, "orion." + cle, copy.deepcopy(config.valeur(DEFAUTS, cle))
    )


def refus(cle: str, valeur: Any, attendu: str) -> config.ReglagesInvalides:
    return config.ReglagesInvalides([config.Erreur("orion." + cle, valeur, attendu)])


def entier(reg: dict, cle: str, nul: bool = False) -> int | None:
    v = lire(reg, cle)
    if v is None and nul:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise refus(cle, v, "un entier d'au moins 1" + (", ou null" if nul else ""))
    return v


def complet(reg: dict) -> bool:
    """L'instantané complet (format 2) est un choix de l'instance : `orion.complet`."""
    v = lire(reg, "complet")
    if not isinstance(v, bool):
        raise refus("complet", v, "un booléen")
    return v


def dossier_projets(reg: dict) -> Path:
    v = lire(reg, "projets.dossier")
    if v is None:
        return rg.dossier_empire(reg) / "Projets"
    if not isinstance(v, str) or not v.strip():
        raise refus("projets.dossier", v, "un chemin non vide, ou null")
    return Path(v).expanduser()


def valider(reg: dict) -> None:
    complet(reg)
    dossier_projets(reg)
    for cle in ENTIERS:
        entier(reg, cle)
    for nom in PEREMPTIONS:
        entier(reg, f"peremption_s.{nom}", nul=True)


def motifs(reg: dict) -> list[re.Pattern]:
    brut = config.valeur(reg, "secrets.motifs", config.du_socle("secrets.motifs")) or []
    return [re.compile(str(m)) for m in brut]


def masquer(texte: str, mots: list[re.Pattern]) -> str:
    for m in mots:
        texte = m.sub(MASQUE, texte)
    return texte


def masquer_arbre(obj: Any, mots: list[re.Pattern]) -> Any:
    if isinstance(obj, str):
        return masquer(obj, mots)
    if isinstance(obj, dict):
        return {masquer(str(k), mots): masquer_arbre(v, mots) for k, v in obj.items()}
    if isinstance(obj, list):
        return [masquer_arbre(v, mots) for v in obj]
    return obj


def boards(reg: dict) -> list[str]:
    v = lire(reg, "boards")
    if v:
        return [str(b) for b in v]
    return [
        str(b)
        for b in config.valeur(
            reg, "boards.production", config.du_socle("boards.production")
        )
    ]


def chemin_catalogue(reg: dict, nom: str) -> Path:
    v = lire(reg, f"catalogues.{nom}")
    return (
        Path(str(v)).expanduser()
        if v
        else rg.dossier_empire(reg) / "orion" / nom / "catalogue.json"
    )


def chemin_couts(reg: dict) -> Path | None:
    v = lire(reg, "couts.fichier")
    return Path(str(v)).expanduser() if v else None


def personnel_actif(reg: dict) -> bool:
    return config.valeur(reg, "personnel.actif", True) is not False


def noms(reg: dict) -> list[str]:
    liste = ["flux"] + [f"tableau:{b}" for b in boards(reg)]
    if chemin_couts(reg) is not None:
        liste.append("couts")
    liste += ["pulse", "armurerie"]
    if complet(reg):
        liste += ["routines", "effet", "projets"]
    if personnel_actif(reg):
        liste.append("personnel")
    return liste


@contextmanager
def ouvrir_copie(chemin: Path, reg: dict) -> Iterator[sqlite3.Connection]:
    """La base de Hermes lue sur une copie privée (EX-463, fait 20, `cartes.commun.ouvrir_copie`).

    Même en `mode=ro`, SQLite crée ou récrit le `-shm` d'une base en WAL : l'original n'est
    jamais ouvert. La base et ses `-wal` et `-journal` sont recopiés dans un dossier temporaire
    privé, sans le `-shm` que SQLite rebâtit là ; la copie disparaît à la sortie."""
    attente = max(int(rg.attente_verrou_ms(reg)), 0)
    with tempfile.TemporaryDirectory(prefix="empire-orion-") as dossier:
        privee = Path(dossier).resolve() / chemin.name
        shutil.copyfile(chemin, privee)
        for suffixe in ("-wal", "-journal"):
            voisin = chemin.with_name(chemin.name + suffixe)
            if voisin.is_file():
                shutil.copyfile(voisin, privee.with_name(privee.name + suffixe))
        con = sqlite3.connect(
            f"{privee.as_uri()}?mode=ro", uri=True, timeout=attente / 1000
        )
        try:
            yield con
        finally:
            con.close()


def depuis_epoque(s: float) -> datetime:
    return datetime.fromtimestamp(s).astimezone()


def lire_heure(brut: Any) -> datetime | None:
    if isinstance(brut, bool):
        return None
    if isinstance(brut, (int, float)):
        try:
            return depuis_epoque(float(brut))
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(brut, str):
        try:
            m = datetime.fromisoformat(brut.strip())
        except ValueError:
            return None
        return m if m.tzinfo else m.astimezone()
    return None


def est_nombre(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def lire_json(chemin: Path) -> Any:
    import json

    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise Coupee(f"fichier illisible ({type(exc).__name__})") from exc
