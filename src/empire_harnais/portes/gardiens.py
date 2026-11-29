"""Les gardiens des portes (J2, A6-13, R94) : qui peut fermer P4, P7 et P8.

La table vient de `patron.gardiens`. Le crochet ne juge que les gardiens qu'un profil d'agent
peut être, `controleur`, ou ne peut jamais être, `monarque` : P4 et P7 (`[controleur]`) ne se
closent par `kanban_complete` que sous le profil du Contrôleur (`profils.controleur`, sinon
`controleur`) ; P8 (`[monarque]`) jamais, car un appel d'outil vient toujours d'un agent. Le
profil qui appelle est celui de l'adaptateur (`hermes.profil()`). `kanban_request_review` n'est
pas jugé ici : c'est la voie de P4 et P7 vers le Contrôleur.

Limite : la fermeture de P8 par le Monarque passe hors des outils d'agent ; la façon dont Hermes
nomme son auteur s'établit dans B1.
"""

from __future__ import annotations

from typing import Any

from empire_harnais.patron.reglages import lire as lire_patron

from .appel import Appel
from .refus import Refus
from .reglages import lire

PORTE = "gardien"
JUGES = ("controleur", "monarque")


def _profil_du(jeton: str, reglages: Any) -> str | None:
    """Le profil d'agent d'un gardien ; None pour le Monarque, qui n'en a aucun."""
    if jeton == "monarque":
        return None
    return str(lire(reglages, "profils.controleur") or jeton)


def juger(appel: Appel, porte: str | None, commun: dict, etape: int) -> list[Refus]:
    """Le refus de `kanban_complete` d'une carte dont la porte se ferme par un autre profil."""
    if appel.outil != "kanban_complete" or not porte:
        return []
    table = lire_patron(appel.reglages, "patron.gardiens") or {}
    jetons = [str(j) for j in table.get(porte) or []]
    if not jetons or any(j not in JUGES for j in jetons):
        return []
    qui = appel.hermes.profil()
    profils = {_profil_du(j, appel.reglages) for j in jetons} - {None}
    if qui in profils:
        return []
    attendu = ", ".join(jetons)
    if profils:
        manque = (
            f"{porte} se ferme par son gardien, {attendu} (profil {', '.join(sorted(profils))}) : "
            f"le profil {qui} ne la ferme pas ; demander la revue (kanban_request_review)"
        )
    else:
        manque = (
            f"{porte} se ferme par son gardien, {attendu} : un appel d'outil vient d'un agent "
            f"(profil {qui}), jamais du Monarque"
        )
    return [Refus(PORTE, (manque,), etape=etape, **commun)]
