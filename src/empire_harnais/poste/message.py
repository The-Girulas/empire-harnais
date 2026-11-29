"""Un mail lu : son en-tête, sa clé, son expéditeur surveillé, son texte et ses pièces.

- La clé (C13-8) : `courrier-<identifiant>`, l'identifiant fait de 32 chiffres hexadécimaux, tiré
  du nom de la boîte et du Message-ID (sans Message-ID : boîte, dossier, UIDVALIDITY, UID). Il ne
  porte ni adresse ni nom. Le même mail copié dans deux dossiers a une seule clé.
- Un motif (C13-4) est un domaine (celui de l'adresse, ou l'un de ses parents) ou une adresse
  entière, la casse ignorée ; il juge l'adresse de l'en-tête `From`, jamais le nom affiché.
- La date : l'en-tête `Date`, sinon la date interne.
- Une pièce prend un nom nu : ni `/`, ni `\\`, ni `..`.
"""

from __future__ import annotations

import email
import email.policy
import email.utils
import hashlib
import html
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import timezone
from email.message import EmailMessage, Message
from typing import Any

from .reglages import Expediteur

PREFIXE_CLE = "courrier-"
LONGUEUR_IDENTIFIANT = 32
SANS_OBJET = "(sans objet)"
PIECE_SANS_NOM = "piece"
NOM_MAX = 120
BALISES = re.compile(r"<[^>]+>")
BLOCS = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
SAUTS = re.compile(r"<\s*(br|/p|/div|/tr|/li|/h[1-6])\b[^>]*>", re.IGNORECASE)
CONTROLE = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class Entete:
    adresse: str
    objet: str
    date: float | None
    message_id: str


@dataclass
class Contenu:
    texte: str
    pieces: list[tuple[str, bytes]] = field(default_factory=list)


def _analyser(octets: bytes) -> EmailMessage:
    return email.message_from_bytes(octets, policy=email.policy.default)  # type: ignore[return-value]


def _champ(msg: Message, nom: str) -> str:
    try:
        brut = msg.get(nom)
    except Exception:  # noqa: BLE001 (un en-tête mal formé ne casse pas la lecture)
        brut = None
    return " ".join(str(brut).split()) if brut is not None else ""


def _adresse(msg: Message) -> str:
    """L'adresse de l'en-tête From, jamais le nom affiché ; vide si illisible."""
    try:
        entete = msg.get("From")
        adresses = getattr(entete, "addresses", ()) or ()
        if adresses and adresses[0].addr_spec and "@" in adresses[0].addr_spec:
            return adresses[0].addr_spec.strip().casefold()
    except Exception:  # noqa: BLE001
        pass
    _, adresse = email.utils.parseaddr(_champ(msg, "From"))
    return adresse.strip().casefold() if "@" in adresse else ""


def _date(msg: Message, interne: float | None) -> float | None:
    texte = _champ(msg, "Date")
    if texte:
        try:
            quand = email.utils.parsedate_to_datetime(texte)
            if quand.tzinfo is None:
                quand = quand.replace(tzinfo=timezone.utc)
            return quand.timestamp()
        except (TypeError, ValueError, IndexError, OverflowError):
            pass
    return interne


def lire_entete(octets: bytes, interne: float | None) -> Entete:
    msg = _analyser(octets)
    return Entete(
        adresse=_adresse(msg),
        objet=_champ(msg, "Subject") or SANS_OBJET,
        date=_date(msg, interne),
        message_id=_champ(msg, "Message-ID"),
    )


def identifiant(
    boite: str, message_id: str, dossier: str, uidvalidity: int, uid: int
) -> str:
    """L'identifiant d'un mail : une empreinte, sans adresse ni nom."""
    if message_id.strip():
        graine = f"boite\x1f{boite}\x1fmessage\x1f{message_id.strip()}"
    else:
        graine = f"boite\x1f{boite}\x1fdossier\x1f{dossier}\x1f{uidvalidity}\x1f{uid}"
    return hashlib.sha256(graine.encode("utf-8")).hexdigest()[:LONGUEUR_IDENTIFIANT]


def cle(ident: str) -> str:
    return f"{PREFIXE_CLE}{ident}"


def surveille(adresse: str, expediteurs: Iterable[Expediteur]) -> Expediteur | None:
    """Le premier motif qui juge l'adresse : l'adresse entière, ou son domaine (ou un parent)."""
    if "@" not in adresse:
        return None
    adresse = adresse.casefold()
    domaine = adresse.rsplit("@", 1)[1]
    for e in expediteurs:
        motif = e.motif.casefold()
        if "@" in motif:
            if adresse == motif:
                return e
        elif domaine == motif or domaine.endswith("." + motif):
            return e
    return None


# ---------------------------------------------------------------- le texte et les pièces


def _decoder(part: Message) -> str:
    try:
        contenu = part.get_content()  # type: ignore[attr-defined]
        if isinstance(contenu, str):
            return contenu
    except (LookupError, ValueError, AttributeError, KeyError):
        pass
    brut = part.get_payload(decode=True) or b""
    return brut.decode("utf-8", "replace") if isinstance(brut, bytes) else ""


def _sans_balises(texte: str) -> str:
    texte = BLOCS.sub("", texte)
    texte = SAUTS.sub("\n", texte)
    texte = html.unescape(BALISES.sub("", texte))
    lignes = [" ".join(x.split()) for x in texte.splitlines()]
    return "\n".join(x for x in lignes if x)


def _texte(msg: EmailMessage) -> tuple[str, Any]:
    try:
        corps = msg.get_body(preferencelist=("plain", "html"))
    except Exception:  # noqa: BLE001
        corps = None
    if corps is None:
        return "", None
    texte = _decoder(corps)
    if corps.get_content_subtype() == "html":
        texte = _sans_balises(texte)
    return texte.replace("\r\n", "\n").strip("\n"), corps


def nom_nu(brut: str | None, rang: int) -> str:
    """Un nom de pièce sans chemin : le dernier segment, sans `..` ni signe de contrôle."""
    texte = CONTROLE.sub("", str(brut or "")).replace("\\", "/")
    texte = texte.rsplit("/", 1)[-1]
    while ".." in texte:
        texte = texte.replace("..", ".")
    texte = texte.strip().lstrip(".").strip()
    if not texte:
        texte = f"{PIECE_SANS_NOM}-{rang}"
    if len(texte) > NOM_MAX:
        racine, point, ext = texte.rpartition(".")
        texte = (
            (racine[: NOM_MAX - len(ext) - 1] + "." + ext) if point else texte[:NOM_MAX]
        )
    return texte


def unique(nom: str, pris: set[str]) -> str:
    """Le nom, ou `<racine>-<n>.<ext>` s'il est déjà pris."""
    if nom not in pris:
        return nom
    racine, point, ext = nom.rpartition(".")
    if not point:
        racine, ext = nom, ""
    n = 2
    while True:
        essai = f"{racine}-{n}.{ext}" if ext else f"{racine}-{n}"
        if essai not in pris:
            return essai
        n += 1


def _feuilles(part: Message, corps: Any) -> Iterable[Message]:
    """Les pièces jointes : les parties feuilles nommées ou en pièce, et chaque message joint
    entier ; jamais la partie du texte."""
    principal = part.get_content_maintype()
    if principal == "multipart":
        for sous in part.iter_parts():  # type: ignore[attr-defined]
            yield from _feuilles(sous, corps)
    elif principal == "message":
        yield part
    elif part is not corps:
        disposition = (part.get_content_disposition() or "").lower()
        if part.get_filename() or disposition == "attachment" or principal != "text":
            yield part


def _octets(part: Message) -> bytes:
    if part.get_content_maintype() == "message":
        charge = part.get_payload()
        if isinstance(charge, list) and charge:
            return charge[0].as_bytes()
    brut = part.get_payload(decode=True)
    return brut if isinstance(brut, bytes) else b""


def lire_contenu(octets: bytes) -> Contenu:
    """Le texte du mail (la partie texte, sinon le HTML sans balises) et ses pièces, chacune
    sous un nom nu, unique dans le mail."""
    msg = _analyser(octets)
    texte, corps = _texte(msg)
    pieces: list[tuple[str, bytes]] = []
    pris: set[str] = set()
    for rang, part in enumerate(_feuilles(msg, corps), start=1):
        nom = part.get_filename()
        if not nom and part.get_content_maintype() == "message":
            nom = f"message-{rang}.eml"
        nom = unique(nom_nu(nom, rang), pris)
        pris.add(nom)
        pieces.append((nom, _octets(part)))
    return Contenu(texte, pieces)
