"""La lecture d'une boîte, en lecture seule (C13-3) ; seul code de l'Empire qui parle IMAP.

La connexion s'ouvre par `imaplib.IMAP4_SSL(hote, port, ...)`, nommé à l'appel. Un dossier
s'ouvre par `EXAMINE` (`select(..., readonly=True)`), jamais par `SELECT` ; un mail se lit par
`BODY.PEEK[...]`, qui ne pose pas le drapeau `\\Seen` (RFC 3501, § 6.4.5). Aucune commande
d'écriture n'est envoyée. Une panne lève `Panne`, son motif sans aucune valeur ni réponse du
serveur ; `fatale` dit que la connexion est perdue.
"""

from __future__ import annotations

import base64
import imaplib
import re
import ssl
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from .reglages import Boite

DELAI_S = 60
LOT = 100
MOIS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)  # fmt: skip
CHAMPS = "(FROM SUBJECT DATE MESSAGE-ID)"
ATTRIBUTS_SAUTES = frozenset({"\\noselect", "\\nonexistent"})
LISTE = re.compile(
    rb'^\((?P<attributs>[^)]*)\)\s+(?:NIL|"(?:[^"\\]|\\.)*")\s+(?P<nom>.*)$',
    re.IGNORECASE | re.DOTALL,
)
UID = re.compile(rb"\bUID (\d+)")
INTERNE = re.compile(rb'INTERNALDATE "([^"]+)"')
JOUR_S = 86400


class Panne(Exception):
    """Une boîte ou un dossier illisible ; le motif ne porte ni valeur ni texte du serveur."""

    def __init__(self, motif: str, fatale: bool = True):
        self.motif = motif
        self.fatale = fatale
        super().__init__(motif)


@dataclass(frozen=True)
class Brut:
    """Un mail tel que l'en-tête le donne : son UID, ses champs d'en-tête, sa date interne."""

    uid: int
    entete: bytes
    interne: float | None


def fermer(conn: Any) -> None:
    try:
        conn.logout()
    except Exception:  # noqa: BLE001 (une déconnexion ratée ne change rien)
        pass


def ouvrir(boite: Boite, utilisateur: str, mot_de_passe: str) -> imaplib.IMAP4:
    """La connexion ouverte et authentifiée ; Panne sinon, sans rien de la réponse."""
    try:
        conn = imaplib.IMAP4_SSL(
            boite.hote,
            boite.port,
            ssl_context=ssl.create_default_context(),
            timeout=DELAI_S,
        )
    except (OSError, EOFError, imaplib.IMAP4.error) as e:
        raise Panne(f"injoignable ({type(e).__name__})") from None
    try:
        conn.login(utilisateur, mot_de_passe)
    except imaplib.IMAP4.error:
        fermer(conn)
        raise Panne("connexion refusée") from None
    except (OSError, EOFError) as e:
        fermer(conn)
        raise Panne(f"connexion coupée ({type(e).__name__})") from None
    return conn


def _appel(fonction: Callable[..., tuple[str, list]], *args: Any) -> list:
    """Les données d'une commande réussie ; Panne pour une réponse NO ou BAD, fatale pour une
    connexion perdue."""
    try:
        typ, data = fonction(*args)
    except (imaplib.IMAP4.abort, OSError, EOFError) as e:
        raise Panne(f"connexion perdue ({type(e).__name__})") from None
    except imaplib.IMAP4.error:
        raise Panne("commande refusée", fatale=False) from None
    if typ != "OK":
        raise Panne(f"réponse {typ}", fatale=False)
    return list(data or [])


def citer(nom: str) -> str:
    """Le nom entre guillemets, échappé (RFC 3501, § 4.3) : un nom à espace se lit."""
    return '"' + nom.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _nom(brut: bytes) -> str:
    texte = brut.strip()
    if len(texte) >= 2 and texte.startswith(b'"') and texte.endswith(b'"'):
        texte = re.sub(rb"\\(.)", rb"\1", texte[1:-1])
    return texte.decode("utf-8", "replace")


def lisible(nom: str) -> str:
    """Le nom d'un dossier en UTF-7 modifié (RFC 3501, § 5.1.3), décodé pour l'œil."""

    def un(m: re.Match[str]) -> str:
        corps = m.group(1)
        if not corps:
            return "&"
        brut = corps.replace(",", "/")
        brut += "=" * (-len(brut) % 4)
        try:
            return base64.b64decode(brut).decode("utf-16-be")
        except (ValueError, UnicodeDecodeError):
            return m.group(0)

    return re.sub(r"&([A-Za-z0-9+,]*)-", un, nom)


def dossiers(conn: imaplib.IMAP4, exclus: Iterable[str]) -> list[str]:
    """Chaque dossier que rend `LIST`, sauf ceux de `exclus` (casse ignorée) et ceux qui ne
    s'ouvrent pas (`\\Noselect`)."""
    ecartes = {e.casefold() for e in exclus}
    noms: list[str] = []
    for item in _appel(conn.list, '""', "*"):
        if isinstance(item, tuple):
            tete, nom_brut = item[0], item[1]
            forme = LISTE.match(tete.rstrip())
            nom = _nom(nom_brut) if forme else None
        else:
            forme = LISTE.match(bytes(item).rstrip())
            nom = _nom(forme.group("nom")) if forme else None
        if forme is None or not nom:
            continue
        attributs = {a.casefold() for a in forme.group("attributs").decode().split()}
        if attributs & ATTRIBUTS_SAUTES:
            continue
        if nom.casefold() in ecartes or lisible(nom).casefold() in ecartes:
            continue
        if nom not in noms:
            noms.append(nom)
    return noms


def _code(conn: imaplib.IMAP4, nom: str) -> int | None:
    _, valeurs = conn.response(nom)
    try:
        return int((valeurs or [None])[-1])
    except (TypeError, ValueError):
        return None


def examiner(conn: imaplib.IMAP4, nom: str) -> tuple[int, int | None]:
    """Ouvre le dossier en lecture seule (EXAMINE) ; rend (UIDVALIDITY, UIDNEXT), UIDNEXT tiré
    du plus grand UID si le serveur ne le dit pas."""
    _appel(conn.select, citer(nom), True)
    uidvalidity, uidnext = _code(conn, "UIDVALIDITY"), _code(conn, "UIDNEXT")
    if uidnext is None:
        plus_grand = _uids(_appel(conn.uid, "SEARCH", "UID", "*"))
        uidnext = max(plus_grand) + 1 if plus_grand else None
    return uidvalidity or 0, uidnext


def _uids(data: list) -> list[int]:
    trouves: list[int] = []
    for item in data:
        if isinstance(item, bytes):
            trouves += [int(x) for x in item.split() if x.isdigit()]
    return sorted(set(trouves))


def date_imap(instant: float) -> str:
    """`17-Nov-2026`, sans dépendre de la langue du système."""
    t = time.gmtime(instant)
    return f"{t.tm_mday:02d}-{MOIS[t.tm_mon - 1]}-{t.tm_year}"


def chercher_depuis(conn: imaplib.IMAP4, instant: float) -> list[int]:
    """Les UID des mails depuis la veille du jour d'`instant` : `SINCE` ne compte que des
    jours (RFC 3501, § 6.4.4) ; la seconde se juge ensuite sur la date du mail."""
    return _uids(_appel(conn.uid, "SEARCH", "SINCE", date_imap(instant - JOUR_S)))


def chercher_apres(conn: imaplib.IMAP4, curseur: int) -> list[int]:
    """Les UID au-delà du curseur (`n:*` rend toujours le plus grand, RFC 3501, § 9)."""
    data = _appel(conn.uid, "SEARCH", "UID", f"{curseur + 1}:*")
    return [u for u in _uids(data) if u > curseur]


def _interne(texte: bytes) -> float | None:
    forme = INTERNE.search(texte)
    if forme is None:
        return None
    t = imaplib.Internaldate2tuple(b'INTERNALDATE "' + forme.group(1) + b'"')
    return time.mktime(t) if t is not None else None


def _records(data: list) -> list[tuple[bytes, bytes]]:
    """(texte de la réponse, littéral) de chaque mail d'une réponse FETCH."""
    records: list[list[bytes]] = []
    for item in data:
        if isinstance(item, tuple):
            records.append([bytes(item[0]), bytes(item[1] or b"")])
        elif isinstance(item, bytes) and records:
            records[-1][0] += b" " + item
    return [(r[0], r[1]) for r in records]


def entetes(conn: imaplib.IMAP4, uids: list[int]) -> dict[int, Brut]:
    """Les champs d'en-tête et la date interne de chaque UID, par lots."""
    trouves: dict[int, Brut] = {}
    for i in range(0, len(uids), LOT):
        lot = uids[i : i + LOT]
        items = f"(UID INTERNALDATE BODY.PEEK[HEADER.FIELDS {CHAMPS}])"
        data = _appel(conn.uid, "FETCH", ",".join(map(str, lot)), items)
        for texte, litteral in _records(data):
            forme = UID.search(texte)
            if forme is not None:
                uid = int(forme.group(1))
                trouves[uid] = Brut(uid, litteral, _interne(texte))
    return trouves


def message(conn: imaplib.IMAP4, uid: int) -> bytes | None:
    """Le mail entier, sans le marquer lu (`BODY.PEEK[]`) ; None s'il a disparu."""
    data = _appel(conn.uid, "FETCH", str(uid), "(UID BODY.PEEK[])")
    for texte, litteral in _records(data):
        forme = UID.search(texte)
        if forme is None or int(forme.group(1)) == uid:
            return litteral
    return None
