"""Le texte en attente d'un processus ouvert, pour `process_manage` (W3, R64, reprise).

`process_manage` écrit dans l'entrée d'un processus lancé par `terminal(background=true)` :
`write` envoie les octets tels quels, sans fin de ligne, `submit` ajoute la fin de ligne
(tools/process_registry.py:2306-2330, 2685-2686). Un agent peut donc écrire `hermes kanban unbl`
puis `ock <carte>` en deux appels : chaque morceau, jugé seul, ne nomme rien. Le crochet juge
donc le texte en attente de la séance (ce qui suit sa dernière fin de ligne exécutée, une
continuation `\\` puis fin de ligne n'en étant pas une) suivi du morceau neuf.

Une séance se nomme par son id ou par un préfixe unique (`4dae` pour `proc_4dae56ca81f6`,
process_registry.py:1887-1913) : deux noms dont l'un prolonge l'autre sont la même séance.
Seuls les morceaux permis entrent au texte en attente ; une séance dont la ligne est close n'y
garde rien. La mémoire est celle du processus qui juge (la passerelle, ou le worker d'une
carte), celui-là même qui tient les séances (process_registry). Limites écrites : un redémarrage
de ce processus l'efface ; au-delà de SEANCES_MAX séances à ligne ouverte, la plus ancienne
est oubliée.
"""

from __future__ import annotations

import re
import threading
from collections import OrderedDict
from typing import Any

OUTIL = "process_manage"  # tools/process_registry.py:2575
FINS = {"write": "", "submit": "\n"}  # process_registry.py:2685-2686
PREFIXE = "proc_"  # process_registry.py:1904-1905
SEANCES_MAX = 4096
ATTENTE_MAX = 16384
FIN_DE_LIGNE = re.compile(r"\r\n|\r|\n")

_verrou = threading.Lock()
_attente: OrderedDict[str, str] = OrderedDict()


def _cle(seance: Any) -> str | None:
    if seance is None:
        return None
    nom = str(seance).strip()
    if not nom:
        return None
    return nom if nom.startswith(PREFIXE) else PREFIXE + nom


def _parentes(cle: str) -> list[str]:
    """Les clés retenues qui nomment la même séance (l'une prolonge l'autre)."""
    return [s for s in _attente if s.startswith(cle) or cle.startswith(s)]


def reste_de_ligne(texte: str) -> str:
    """Ce qui suit la dernière fin de ligne que le shell exécute."""
    fin = 0
    for trouve in FIN_DE_LIGNE.finditer(texte):
        if trouve.start() > 0 and texte[trouve.start() - 1] == "\\":
            continue  # une continuation : la ligne n'est pas finie
        fin = trouve.end()
    return texte[fin:][-ATTENTE_MAX:]


def _morceau(outil: str, args: dict[str, Any]) -> tuple[str, str] | None:
    """(clé de la séance, octets que l'appel écrit), ou None hors de write et submit."""
    action = args.get("action")
    cle = _cle(args.get("session_id")) if outil == OUTIL else None
    if action not in FINS or cle is None:
        return None
    donnees = args.get("data")
    return cle, ("" if donnees is None else str(donnees)) + FINS[action]


def en_attente(seance: Any) -> str:
    """Le texte en attente de cette séance (ses morceaux permis, depuis sa dernière ligne)."""
    cle = _cle(seance)
    if cle is None:
        return ""
    with _verrou:
        return "".join(_attente[s] for s in _parentes(cle))


def texte_juge(outil: str, args: dict[str, Any]) -> str | None:
    """Pour process_manage write ou submit : le texte en attente suivi du morceau neuf."""
    morceau = _morceau(outil, args)
    if morceau is None:
        return None
    return en_attente(morceau[0]) + morceau[1]


def retenir(outil: str, args: dict[str, Any]) -> None:
    """Un morceau permis entre au texte en attente de sa séance."""
    morceau = _morceau(outil, args)
    if morceau is None:
        return
    cle, octets = morceau
    with _verrou:
        parentes = _parentes(cle)
        texte = "".join(_attente.pop(s) for s in parentes) + octets
        reste = reste_de_ligne(texte)
        if reste:
            _attente[min(parentes + [cle], key=len)] = reste
        while len(_attente) > SEANCES_MAX:
            _attente.popitem(last=False)


def oublier() -> None:
    """Vide la mémoire (essais)."""
    with _verrou:
        _attente.clear()
