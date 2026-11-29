"""La sonde par défaut d'une URL (C6-9) : `vivant`, `mort` ou `injoignable`.

Le réseau du module ne passe que par elle. `urllib.request.urlopen` est lue à chaque appel,
pour qu'un test puisse la remplacer.
"""

from __future__ import annotations

import http.client
import socket
import urllib.error
import urllib.parse
import urllib.request

DELAI_S = 5.0
MORTS = (404, 410)
HEAD_REFUSE = (405, 501)


def _issue_du_statut(statut: int) -> str:
    if statut < 400:
        return "vivant"
    return "mort" if statut in MORTS else "injoignable"


def _requete(url: str, methode: str, delai_s: float) -> int:
    """Le statut d'une requête ; une erreur HTTP rend son statut, les autres erreurs lèvent."""
    requete = urllib.request.Request(url, method=methode)
    try:
        with urllib.request.urlopen(requete, timeout=delai_s) as reponse:
            statut = getattr(reponse, "status", None)
            return int(statut if statut is not None else reponse.getcode())
    except urllib.error.HTTPError as e:
        return int(e.code)


def sonde_http(url: str, delai_s: float = DELAI_S) -> str:
    """Une requête `HEAD`, puis une seule `GET` si le serveur refuse `HEAD` (405 ou 501).

    404 et 410 : `mort`. Un nom qui ne se résout pas : `mort`. Tout autre échec : `injoignable`,
    sans lever. Un autre schéma que `http` ou `https` lève `ValueError`, sans réseau.
    """
    if urllib.parse.urlsplit(url).scheme.lower() not in ("http", "https"):
        raise ValueError(f"la sonde ne juge que http et https : {url}")
    try:
        statut = _requete(url, "HEAD", delai_s)
        if statut in HEAD_REFUSE:
            statut = _requete(url, "GET", delai_s)
    except urllib.error.URLError as e:
        return "mort" if isinstance(e.reason, socket.gaierror) else "injoignable"
    except (OSError, http.client.HTTPException, ValueError):
        # TimeoutError et les erreurs de connexion sont des OSError. Une réponse mal formée
        # (HTTPException) ou une URL refusée par urllib (ValueError) ne se joint pas non plus.
        return "injoignable"
    return _issue_du_statut(statut)
