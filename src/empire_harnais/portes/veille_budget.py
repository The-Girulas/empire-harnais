"""La veille du budget d'une carte (intégration de la fin, paquet L2, R81) : `post_api_request`.

Enregistrée par le plugin `empire` (docs/INTERFACES.md, § 8). Après chaque appel de modèle d'un
worker (sa carte : `HERMES_KANBAN_TASK`), elle lit le budget de la carte (la clé `budget` de son
en-tête, `longcours.budget_de_carte`), sa dépense au flux (`longcours.depense_de_carte`) et ses
commentaires ; au seuil d'avertissement, elle pose une seule fois le commentaire natif
d'avertissement sur la carte (l'adaptateur des portes, `inscrire`, auteur `portes.carte.auteur`)
et écrit `budget_avertissement` au flux (`longcours.evenement_avertissement`).

Sans plafond de carte ni `budget.campagne`, le flux n'est pas lu. La ligne `appel_modele` de
l'appel en cours est écrite par le plugin `empire-observateur` : selon l'ordre des plugins, elle
peut ne compter qu'à l'appel suivant. La veille ne bloque rien et ne lève jamais ; une panne se
dit une fois au journal.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import ecrire
from empire_harnais.flux.kanban import chemin_board
from empire_harnais.flux.reglages import dossier_hermes
from empire_harnais.flux.sessions import ouvrir_lecture_seule

from . import longcours
from .cloture import reglages_du_budget
from .crochet import SourceReglages
from .reglages import delai_ms, lire

logger = logging.getLogger(__name__)


def base_du_worker(reglages: dict[str, Any], environ: Mapping[str, str]) -> Path:
    """La base du Tableau d'un worker, comme `irreversible.carte.base_du_worker` :
    `HERMES_KANBAN_DB` (posé par le répartiteur), sinon celle de son board. Reprise ici pour que
    `portes` ne tire pas `irreversible` (la copie réduite des essais du vrai Hermes, C12)."""
    epinglee = (environ.get("HERMES_KANBAN_DB") or "").strip()
    if epinglee:
        return Path(epinglee)
    racine = (environ.get("HERMES_KANBAN_HOME") or "").strip()
    racine_p = Path(os.path.expanduser(racine)) if racine else dossier_hermes(reglages)
    board = (environ.get("HERMES_KANBAN_BOARD") or "default").strip()
    return chemin_board(racine_p, board)


def lire_carte(
    base: Path | None, carte: str, attente_ms: int
) -> tuple[str | None, list[str]]:
    """(corps, commentaires) de la carte, lus en lecture seule ; (None, []) si elle manque."""
    if base is None or not Path(base).is_file():
        return None, []
    with closing(ouvrir_lecture_seule(Path(base), attente_ms)) as con:
        ligne = con.execute("SELECT body FROM tasks WHERE id = ?", (carte,)).fetchone()
        if ligne is None:
            return None, []
        commentaires = [
            str(corps or "")
            for (corps,) in con.execute(
                "SELECT body FROM task_comments WHERE task_id = ? ORDER BY created_at, id",
                (carte,),
            )
        ]
    return str(ligne[0] or ""), commentaires


class Veille:
    """La veille du budget, réglée par `chemin` (un empire.yaml absolu, ou None)."""

    def __init__(
        self,
        chemin: str | None = None,
        ctx: Any = None,
        hermes: Any = None,
        environ: Mapping[str, str] | None = None,
    ):
        self.source = SourceReglages(chemin)
        if hermes is None:
            from .hermes import AdaptateurHermes

            hermes = AdaptateurHermes(ctx)
        self.hermes = hermes
        self._environ = environ
        self._vues: set[str] = set()

    @property
    def environ(self) -> Mapping[str, str]:
        return os.environ if self._environ is None else self._environ

    def post_api_request(self, **_charge: Any) -> None:
        try:
            self.veiller()
        except Exception as e:  # noqa: BLE001 (un crochet ne lève jamais)
            cle = f"{type(e).__name__}:{e}"
            if cle not in self._vues:
                self._vues.add(cle)
                logger.warning("empire : veille du budget en panne (%s)", cle[:300])
        return None

    def veiller(self) -> str | None:
        """Le commentaire posé à cet appel, ou None."""
        carte = (self.environ.get("HERMES_KANBAN_TASK") or "").strip()
        if not carte:
            return None
        reglages = reglages_du_budget(self.source())
        base = base_du_worker(reglages, self.environ)
        corps, commentaires = lire_carte(base, carte, delai_ms(reglages))
        if corps is None:
            return None
        plafond = longcours.budget_de_carte(corps)["plafond_usd"]
        if plafond is None and config.valeur(reglages, "budget.campagne", None) is None:
            return None
        texte = longcours.avertissement_budget(
            depense=longcours.depense_de_carte(carte, reglages),
            plafond=plafond,
            reglages=reglages,
            commentaires=commentaires,
        )
        if texte is None:
            return None
        auteur = str(lire(reglages, "portes.carte.auteur"))
        self.hermes.inscrire(None, carte, auteur, texte)
        ecrire(longcours.evenement_avertissement(carte), reglages)
        return texte
