"""Le gabarit de compaction et la relecture du carnet après une compaction (EX-240).

La compaction native de Hermes écrit un journal détaillé et un index d'ancres extrait sans
modèle (`agent/context_compressor.py:986-1077`) ; elle ne porte ni l'identifiant de la carte,
ni le chemin du carnet, ni la prochaine action. `index` extrait du carnet ce qui doit survivre
à une compaction ; `rappel` en fait un texte court qui tient dans `carnet.rappel_max`
caractères ; `Relecture` le rend une fois par compaction, au premier appel qui suit : le
crochet `post_compaction` marque la séance, le suivant (`transform_tool_result` ou
`pre_llm_call`) ajoute le rappel.
"""

from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any

from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.ecrire import ecrire as ecrire_flux

from . import reglages as R
from .ancre import CarnetRefuse, chemin_carnet, lire

MARQUE = "Après compaction :"
KINDS_QUI_MARQUENT = ("summarize", "micro_summarize", "provider_native")
ERREUR = re.compile(r"\b(?:[A-Z][A-Za-z]*(?:Error|Exception)|Traceback)\b[^\n]{0,90}")
SECTIONS = (
    ("decisions", "Décisions :"),
    ("artefacts", "Artefacts :"),
    ("identifiants", "Identifiants :"),
    ("erreurs", "Erreurs :"),
)


def _sans_doublon(valeurs: list[str]) -> list[str]:
    return list(dict.fromkeys(valeurs))


def _preuves(carnet: dict[str, Any]) -> list[dict[str, Any]]:
    entrees = [*carnet.get("resultats", []), *carnet.get("faits", [])]
    preuves = [e.get("preuve") for e in entrees if isinstance(e, dict)]
    return [p for p in preuves if isinstance(p, dict)]


def _erreurs(carnet: dict[str, Any]) -> list[str]:
    textes = [
        e.get("texte")
        for nom in ("surprises", "progression")
        for e in carnet.get(nom, [])
    ]
    trouvees = [
        m.group(0).rstrip(" .,;:!?")
        for texte in textes
        if isinstance(texte, str)
        for m in ERREUR.finditer(texte)
    ]
    return _sans_doublon(trouvees)


def index(carnet: dict[str, Any]) -> dict[str, Any]:
    """Ce qui doit survivre à une compaction : la carte, la prochaine étape, les décisions, les
    artefacts, les identifiants et les chaînes d'erreur."""
    preuves = _preuves(carnet)
    artefacts = [
        p.get("chemin") if p.get("nature") == "fichier" else p.get("url")
        for p in preuves
        if p.get("nature") in ("fichier", "url")
    ]
    identifiants = [f.get("id") for f in carnet.get("faits", []) if isinstance(f, dict)]
    identifiants += [p["sha256"] for p in preuves if isinstance(p.get("sha256"), str)]
    decisions = [
        d.get("decision") for d in carnet.get("decisions", []) if isinstance(d, dict)
    ]
    return {
        "carte": carnet.get("carte"),
        "prochaines_etapes": [carnet.get("statut", {}).get("prochaine_action")],
        "decisions": _sans_doublon([x for x in decisions if isinstance(x, str)]),
        "artefacts": _sans_doublon([x for x in artefacts if isinstance(x, str)]),
        "identifiants": _sans_doublon([x for x in identifiants if isinstance(x, str)]),
        "erreurs": _erreurs(carnet),
    }


def _tete(carnet: Any, chemin: Path | str) -> tuple[str, str]:
    """Les deux premières lignes du rappel ; `CarnetRefuse` si la carte ou la prochaine action
    manque."""
    statut = carnet.get("statut") if isinstance(carnet, dict) else None
    carte = carnet.get("carte") if isinstance(carnet, dict) else None
    prochaine = statut.get("prochaine_action") if isinstance(statut, dict) else None
    if not isinstance(carte, str) or not carte.strip():
        raise CarnetRefuse(["carte : absente du carnet"])
    if not isinstance(prochaine, str) or not prochaine.strip():
        raise CarnetRefuse(["statut.prochaine_action : absente du carnet"])
    return _amorce(carte, chemin), f"Prochaine action : {prochaine}"


def _amorce(carte: str, chemin: Path | str) -> str:
    return f"{MARQUE} relis la carte {carte} (kanban_show) et le carnet {chemin} avant toute action."


def rappel(
    carnet: dict[str, Any],
    *,
    chemin: Path | str,
    reglages: dict[str, Any] | None = None,
) -> str:
    """Le rappel : deux lignes de tête, puis l'index. Il tient dans `carnet.rappel_max`
    caractères : les dernières lignes d'éléments tombent, la dernière ligne le dit."""
    maximum = R.entier(reglages, "carnet.rappel_max")
    tete = list(_tete(carnet, chemin))
    lu = index(carnet)
    corps: list[tuple[str, bool]] = []
    for cle, titre in SECTIONS:
        if lu[cle]:
            corps.append((titre, True))
            corps += [(f"- {x}", False) for x in lu[cle]]
    complet = "\n".join(tete + [ligne for ligne, _ in corps])
    if len(complet) <= maximum:
        return complet
    fin = f"(index tronqué : voir le carnet {chemin})"
    gardees: list[tuple[str, bool]] = []
    for ligne, titre in corps:
        essai = "\n".join([*tete, *(x for x, _ in gardees), ligne, fin])
        if len(essai) > maximum:
            break
        gardees.append((ligne, titre))
    while gardees and gardees[-1][1]:
        gardees.pop()
    return "\n".join([*tete, *(x for x, _ in gardees), fin])


def _identifiant(valeur: Any) -> bool:
    return isinstance(valeur, str) and IDENTIFIANT.fullmatch(valeur) is not None


class Relecture:
    """Les séances dont le contexte vient d'être compacté, et le rappel à leur rendre."""

    def __init__(self, reglages: dict[str, Any] | None = None) -> None:
        self.reglages = reglages
        self._marquees: dict[str, str] = {}
        self._verrou = threading.Lock()

    def compactee(
        self,
        session_id: str,
        carte: str,
        *,
        kind: str,
        before_tokens: int | None = None,
    ) -> None:
        """Note la compaction au flux, et marque la séance pour un rappel."""
        self._flux(carte, kind, before_tokens)
        if (
            kind in KINDS_QUI_MARQUENT
            and _identifiant(session_id)
            and _identifiant(carte)
        ):
            with self._verrou:
                self._marquees[session_id] = carte

    def suffixe(self, session_id: str) -> str | None:
        """Le rappel, une fois par séance marquée ; None sinon."""
        with self._verrou:
            carte = (
                self._marquees.pop(session_id, None)
                if _identifiant(session_id)
                else None
            )
        if carte is None:
            return None
        try:
            chemin = chemin_carnet(carte, self.reglages)
        except CarnetRefuse:
            return None
        try:
            return rappel(lire(chemin)[0], chemin=chemin, reglages=self.reglages)
        except (
            Exception
        ):  # frontière : un crochet ne lève jamais ; le rappel minimal suffit
            return _amorce(carte, chemin)

    def _flux(self, carte: Any, kind: Any, before_tokens: Any) -> None:
        if self.reglages is None or not R.lire(self.reglages, "carnet.flux"):
            return
        evenement = {
            "type": "compaction",
            "source": "carnet",
            "carte": carte,
            "statut": kind,
        }
        if isinstance(before_tokens, int) and not isinstance(before_tokens, bool):
            evenement["tokens_entree"] = before_tokens
        try:
            ecrire_flux(evenement, self.reglages)
        except Exception:  # frontière : le flux ne doit jamais défaire une compaction
            pass
