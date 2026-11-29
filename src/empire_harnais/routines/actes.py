"""Le jeu des actes de V2-6 : la mécanique que partagent la relève de contexte, la relance et
les cartes datées (mêmes règles que `enlisement`, dont il reprend les types).

Chaque acte a une clé stable. `enlisement.agir: false` : rien n'est appelé, l'acte est rendu avec
`fait` faux et son alerte commence par `À blanc`, une fois par clé. Un code non nul, ou un
`create` sans `id`, est un acte non fait : une alerte N2 `acte_echoue` une fois par clé, et le
passage suivant refait l'acte sous la même clé. Un acte fait ne se refait pas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .enlisement import ECHEC, Acte, Executer, _Passe


@dataclass(frozen=True)
class Prevu:
    """Un acte décidé : ses commandes dans l'ordre, et l'alerte qu'il porte une fois fait."""

    sorte: str
    board: str
    carte: str
    lieu: str
    cle: str
    commandes: tuple[tuple[str, ...], ...]
    niveau: str
    texte: str
    cible: str | None = None
    cree: bool = False


class Jeu(_Passe):
    """La passe de l'enlisement (préfixe des commandes, exécutant, mémoire, `a_faire`,
    enchaînement), avec la source d'alerte du module qui l'emploie."""

    def __init__(
        self,
        reglages: dict[str, Any],
        memoire: dict[str, Any] | None,
        executer: Executer | None,
        source: str,
    ):
        super().__init__(reglages, {}, memoire, executer)
        self.source = source

    def sections(self) -> dict[str, list[str]]:
        """La mémoire des actes : faits, à blanc, échoués."""
        return {
            "faits": sorted(self.faits),
            "a_blanc": sorted(self.blancs),
            "echecs": sorted(self.echecs),
        }

    def commande(self, board: str, verbe: str, *reste: str) -> tuple[str, ...]:
        return (*self.prefixe, board, verbe, *reste)

    def creer(
        self, board: str, titre: str, corps: str, cle: str, assigne: str | None
    ) -> tuple[str, ...]:
        qui = ["--assignee", assigne] if assigne else ["--triage"]
        return self.commande(
            board,
            "create",
            titre,
            "--body",
            corps,
            *qui,
            "--idempotency-key",
            cle,
            "--json",
        )

    def alerter(self, alerte: dict[str, Any]) -> None:
        self.alertes.append(alerte | {"source": self.source})

    def jouer(self, prevu: Prevu) -> Acte:
        """Joue l'acte, le note, rend ce qu'il a fait."""
        self.tentees.add(prevu.cle)
        base = (prevu.sorte, prevu.board, prevu.carte, prevu.lieu, prevu.cle)
        base += (prevu.commandes,)
        alerte = {"niveau": prevu.niveau, "carte": prevu.cible, "board": prevu.board}
        alerte |= {"sorte": prevu.sorte}
        if not self.agit:
            self.blancs.add(prevu.cle)
            acte = Acte(*base, False)
            self.actes.append(acte)
            self.alerter(alerte | {"texte": "À blanc : " + prevu.texte})
            return acte
        neuve, code = self._enchainer(prevu)
        if code != 0 or (prevu.cree and neuve is None):
            acte = Acte(*base, False)
            self.actes.append(acte)
            if prevu.cle not in self.echecs:
                self.echecs.add(prevu.cle)
                texte = f"Acte échoué : {prevu.texte[:60]}, code {code}."
                self.alerter(alerte | {"niveau": "N2", "sorte": ECHEC, "texte": texte})
            return acte
        self.faits.add(prevu.cle)
        texte = prevu.texte + (f", carte {neuve}" if neuve else "")
        acte = Acte(*base, True, neuve)
        self.actes.append(acte)
        self.alerter(alerte | {"texte": texte + "."})
        return acte
