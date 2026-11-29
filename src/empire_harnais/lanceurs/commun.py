"""Ce que partagent les deux lanceurs : le foyer, les réglages, le board, la garde (M2-1 à M2-5).

Le foyer est le dossier deux crans au-dessus du script (`<foyer>/scripts/<sous-dossier>/<script>`) ;
son profil est `<nom>` pour `<racine>/profiles/<nom>`, `default` sinon (forme de
`routines/etat.py`). Un foyer sans `config.yaml` n'est pas un foyer de Hermes : code 2. Les
réglages viennent de `config.charger()` (empire.yaml aux lieux par défaut), le dossier d'état
de `routines.etat.dossier_etat`.

Codes : 0 accepté, 1 refusé ou commande ratée, 2 erreur d'usage ou d'environnement.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from empire_harnais import config
from empire_harnais.controle._commun import masquer, motifs
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.routines.etat import dossier_etat

REFUS = 1
USAGE = 2
DELAI_COMMANDE_S = 120
# Le code des refus de la garde des cartes d'essai, celui du journal du garde (M1-2).
CODE_GARDE = "carte_essai_vers_service"


class Arret(Exception):
    """Un arrêt du lanceur : son code de sortie et son message, sans valeur secrète."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Contexte:
    """Ce que le lanceur tire de son chemin et de `empire.yaml`."""

    foyer: Path
    profil: str
    reglages: dict[str, Any]
    etat: Path


def foyer_du_script(fichier: str | Path) -> Path:
    """`<foyer>/scripts/<sous-dossier>/<script>` donne `<foyer>`."""
    return Path(fichier).resolve().parents[2]


def profil_du_foyer(foyer: Path) -> str:
    """`<nom>` pour `<racine>/profiles/<nom>`, `default` sinon."""
    return foyer.name if foyer.parent.name == "profiles" else "default"


def contexte(fichier: str | Path) -> Contexte:
    """Le foyer, son profil, les réglages et le dossier d'état ; rien n'est créé."""
    foyer = foyer_du_script(fichier)
    if not (foyer / "config.yaml").is_file():
        raise Arret(
            USAGE,
            f"foyer {foyer} : aucun config.yaml ; ce script ne tourne que copié sous "
            "<foyer de Hermes>/scripts/",
        )
    try:
        reglages = config.charger()
    except (ValueError, OSError) as e:
        raise Arret(USAGE, f"empire.yaml : {e}") from None
    try:
        etat = dossier_etat(reglages, foyer)
    except ValueError as e:
        raise Arret(USAGE, str(e)) from None
    return Contexte(foyer, profil_du_foyer(foyer), reglages, etat)


def board_de_campagne(reglages: dict[str, Any]) -> str:
    """`boards.campagne`, jamais nul ni de production (forme de `banc/plan.py`)."""
    board = config.valeur(reglages, "boards.campagne", None)
    production = config.valeur(
        reglages, "boards.production", config.du_socle("boards.production")
    )
    if not board:
        raise Arret(USAGE, "boards.campagne est nul : aucun board de campagne")
    if board in (production or ()):
        raise Arret(
            USAGE,
            f"boards.campagne « {board} » est un board de production (boards.production)",
        )
    return str(board)


def garder(profil: str, vise: str, reglages: dict[str, Any]) -> None:
    """La garde des cartes d'essai (M2-4, règle de M1-1) : un profil hors de
    `garde.profils_en_service` ne crée aucune carte pour un profil qui y est."""
    en_service = {
        normaliser_profil(p)
        for p in config.valeur(reglages, "garde.profils_en_service") or ()
    }
    if (
        normaliser_profil(profil) in en_service
        or normaliser_profil(vise) not in en_service
    ):
        return
    raise Arret(
        REFUS,
        f"porte garde, refusé ({CODE_GARDE}) : le profil appelant {profil}, profil du foyer, "
        f"n'est pas dans garde.profils_en_service ; le profil visé {vise} y est. Aucune "
        "commande n'est lancée.",
    )


def assigne_du_signal(profil: str, reglages: dict[str, Any]) -> str:
    """M2-3 : le profil du foyer s'il vaut `<profils.orchestrateur><profils.suffixe_essai>`
    (Amadeus en essai tient le rôle d'Amadeus), sinon `profils.orchestrateur`."""
    orchestrateur = str(config.valeur(reglages, "profils.orchestrateur"))
    essai = orchestrateur + str(config.valeur(reglages, "profils.suffixe_essai"))
    if normaliser_profil(profil) == normaliser_profil(essai):
        return profil
    return orchestrateur


def dire(
    texte: str, reglages: dict[str, Any] | None, canal: TextIO | None = None
) -> None:
    """Écrit une ligne sur `canal` (la sortie standard par défaut), chaque valeur à forme de
    secret masquée (`secrets.motifs`)."""
    print(masquer(texte, motifs(reglages or {})), file=canal or sys.stdout, flush=True)
