"""La porte `gel` (J2, A6-4) : les critères gelés d'une carte du patron.

L'en-tête `patron:` d'une carte nomme ses critères par deux clés, l'une avec l'autre : `criteres`,
le chemin absolu de leur fichier, écrit par un autre que l'exécutant, et `criteres_empreinte`,
le SHA-256 de ses octets (`patron.passation.entete_de_carte` refuse toute autre forme). Aucun
outil du Tableau ne réécrit le corps d'une carte (tools/kanban_tools.py:1295-1310 du Hermes
installé) : c'est donc le fichier que la porte garde.

- En séance de worker de la carte, `write_file` et `patch` (les outils de `portes.fichiers`) qui
  touchent ce fichier, sous les formes que juge `portes/fichiers.py`, sont refusés. Une base du
  Tableau qui ne se lit pas lève, et la panne ferme la porte (`portes/crochet.py`).
- À la clôture (`kanban_complete`, `kanban_request_review`), un fichier absent ou dont le SHA-256
  diffère de `criteres_empreinte` refuse la clôture, en worker ou non.

Hors séance de worker, l'écriture n'est pas jugée : une voie que la porte ne voit pas (le
terminal, une séance hors worker) n'est vue qu'à la clôture, par l'empreinte.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from empire_harnais.patron.passation import EnteteCarte, EnteteInvalide, entete_de_carte
from empire_harnais.registres import resolution

from .appel import Appel
from .carte import lire_carte
from .refus import Refus
from .reglages import delai_ms

PORTE = "gel"


def _cibles(criteres: str) -> set[Path]:
    """Les formes du fichier des critères, telles que Hermes résout un chemin."""
    return set(resolution.formes(criteres))


def juger_ecriture(
    appel: Appel, chemins: list[str], base: resolution.Resolveur
) -> list[Refus]:
    """En séance de worker, l'écriture du fichier des critères de sa carte est refusée."""
    tid = appel.carte_worker
    if tid is None:
        return []
    carte = lire_carte(
        appel.hermes.chemin_db(appel.board_arg), tid, delai_ms(appel.reglages)
    )
    if carte is None:
        return []
    commun = {"carte": tid, "board": appel.board_lu()}
    try:
        entete = entete_de_carte(carte.corps)
    except EnteteInvalide as e:  # une carte illisible ferme la porte
        return [
            Refus(
                PORTE,
                (f"{e} : la porte gel ne sait pas quels critères garder",),
                **commun,
            )
        ]
    if entete is None or entete.criteres is None:
        return []
    cibles = _cibles(entete.criteres)
    touches = [brut for brut in chemins if cibles & set(base.formes(brut))]
    if not touches:
        return []
    manques = tuple(
        f"écriture refusée : {brut.strip()} est le fichier des critères gelés "
        f"{entete.criteres} de la carte {tid} ; il s'écrit par un autre que l'exécutant"
        for brut in touches
    )
    return [Refus(PORTE, manques, etape=entete.etape, **commun)]


def juger_cloture(entete: EnteteCarte, commun: dict) -> list[Refus]:
    """À la clôture, le fichier des critères existe et garde son empreinte."""
    if entete.criteres is None:
        return []
    chemin = Path(entete.criteres)
    try:
        lu = hashlib.sha256(chemin.read_bytes()).hexdigest()
    except FileNotFoundError:
        manque = f"critères gelés absents : {entete.criteres} est introuvable"
    except OSError as e:
        manque = f"critères gelés illisibles : {entete.criteres} ({type(e).__name__})"
    else:
        if lu == entete.criteres_empreinte:
            return []
        manque = (
            f"critères gelés modifiés : l'empreinte sha256 de {entete.criteres} est {lu}, "
            f"l'en-tête dit {entete.criteres_empreinte}"
        )
    return [Refus(PORTE, (manque,), etape=entete.etape, **commun)]
