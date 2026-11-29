"""Le serveur IMAP simulé des tests de C13 : le protocole IMAP4rev1 (RFC 3501), sans chiffrement.

Le bac refuse toute écoute, en TCP comme en AF_UNIX (essai du 19/11 : `bind` rend EPERM). Le
client et le serveur parlent donc par une paire de sockets (`socket.socketpair`). Le temps d'un
test, `imaplib.IMAP4_SSL` devient une sous-classe d'`imaplib.IMAP4` dont la socket est un bout de
la paire ; l'autre bout est servi par un fil du test. Seul le chiffrement manque : imaplib parle
au serveur comme à un vrai, commandes, réponses et littéraux compris. Le code testé doit donc
ouvrir sa connexion par `imaplib.IMAP4_SSL(hote, port, ...)`, nommé à l'appel.

Ce que le serveur sert : CAPABILITY, NOOP, CHECK, LOGIN, LIST, STATUS, EXAMINE, SELECT (noté
comme écriture : il ouvre le dossier en lecture et écriture), CLOSE, UNSELECT, SEARCH et UID
SEARCH (ALL, UID, SINCE, BEFORE, ON, SENTSINCE, SENTBEFORE, SENTON, SEEN, UNSEEN, DELETED,
UNDELETED, NOT, OR, listes, ensembles de numéros), FETCH et UID FETCH (UID, FLAGS, INTERNALDATE,
RFC822.SIZE, RFC822, RFC822.HEADER, RFC822.TEXT, BODY[...] et BODY.PEEK[...] aux sections vide,
HEADER, TEXT, HEADER.FIELDS et HEADER.FIELDS.NOT, partiel <o.l> compris), LOGOUT.

Comme un vrai serveur, `n:*` contient toujours le plus grand numéro, même quand n le dépasse
(RFC 3501, § 9, seq-range). Toute écriture (STORE, COPY, MOVE, APPEND, EXPUNGE, CREATE, DELETE,
RENAME, SUBSCRIBE, UNSUBSCRIBE) est notée et refusée (NO). Un FETCH sans PEEK de BODY[...],
RFC822 ou RFC822.TEXT pose le drapeau Seen, comme un vrai serveur, et il est noté comme écriture.
"""

from __future__ import annotations

import imaplib
import re
import socket
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

MOIS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)  # fmt: skip
ECRITURES = frozenset(
    {
        "STORE", "COPY", "MOVE", "APPEND", "EXPUNGE", "CREATE", "DELETE",
        "RENAME", "SUBSCRIBE", "UNSUBSCRIBE", "SETACL", "DELETEACL",
    }
)  # fmt: skip
VU = "\\Seen"
ENSEMBLE = re.compile(r"^[0-9*:,]+$")
SECTION = re.compile(
    r"^(BODY(?:\.PEEK)?)\[([^\]]*)\](?:<(\d+)(?:\.(\d+))?>)?$", re.IGNORECASE
)
CHAMPS = re.compile(r"^HEADER\.FIELDS(\.NOT)?\s*\(([^)]*)\)$", re.IGNORECASE)


class Refus(Exception):
    """Une commande que le simulateur ne sert pas : rendue BAD, avec son motif."""


@dataclass
class Message:
    uid: int
    octets: bytes
    quand: datetime
    drapeaux: set[str] = field(default_factory=set)

    def _coupure(self) -> int:
        i = self.octets.find(b"\r\n\r\n")
        return len(self.octets) if i < 0 else i + 4

    @property
    def entete(self) -> bytes:
        return self.octets[: self._coupure()]

    @property
    def texte(self) -> bytes:
        return self.octets[self._coupure() :]


@dataclass
class Dossier:
    nom: str
    uidvalidity: int = 1
    messages: list[Message] = field(default_factory=list)
    prochain: int = 1

    def plus_grand(self) -> int:
        return max((m.uid for m in self.messages), default=0)


def date_imap(texte: str) -> date:
    """`17-Nov-2026` donne la date ; la casse du mois est ignorée."""
    jour, mois, an = str(texte).split("-")
    return date(int(an), MOIS.index(mois.capitalize()) + 1, int(jour))


def date_interne(quand: datetime) -> str:
    q = quand.astimezone(timezone.utc)
    return f'"{q.day:02d}-{MOIS[q.month - 1]}-{q.year} {q:%H:%M:%S} +0000"'


def jetons(texte: str) -> list:
    """Atomes, chaînes entre guillemets et listes entre parenthèses, imbriquées. Un atome garde
    ses crochets entiers : `BODY.PEEK[HEADER.FIELDS (FROM DATE)]<0.512>` est un seul atome."""
    pile: list[list] = [[]]
    i, n = 0, len(texte)
    while i < n:
        c = texte[i]
        if c == " ":
            i += 1
        elif c == "(":
            pile.append([])
            i += 1
        elif c == ")":
            if len(pile) == 1:
                raise Refus("parenthèse fermante sans ouvrante")
            fini = pile.pop()
            pile[-1].append(fini)
            i += 1
        elif c == '"':
            i += 1
            morceau = []
            while i < n and texte[i] != '"':
                if texte[i] == "\\" and i + 1 < n:
                    i += 1
                morceau.append(texte[i])
                i += 1
            i += 1
            pile[-1].append("".join(morceau))
        else:
            debut, profondeur = i, 0
            while i < n:
                c = texte[i]
                if c == "[":
                    profondeur += 1
                elif c == "]":
                    profondeur -= 1
                elif profondeur == 0 and c in " ()":
                    break
                i += 1
            pile[-1].append(texte[debut:i])
    if len(pile) != 1:
        raise Refus("parenthèse ouvrante sans fermante")
    return pile[0]


def dans(ensemble: str, nombre: int, maximum: int) -> bool:
    """`nombre` est-il dans l'ensemble IMAP (`1,4:7,9:*`) ; `*` vaut le plus grand numéro."""
    if not ENSEMBLE.match(ensemble):
        raise Refus(f"ensemble illisible : {ensemble}")
    for morceau in ensemble.split(","):
        if ":" in morceau:
            a, b = (maximum if x == "*" else int(x) for x in morceau.split(":", 1))
            if min(a, b) <= nombre <= max(a, b):
                return True
        elif (maximum if morceau == "*" else int(morceau)) == nombre:
            return True
    return False


def _champs(entete: bytes, noms: set[str], garder: bool) -> bytes:
    """Les champs d'en-tête nommés (ou les autres), lignes repliées comprises."""
    groupes: list[list[bytes]] = []
    for ligne in entete.split(b"\r\n"):
        if not ligne:
            continue
        if ligne[:1] in (b" ", b"\t") and groupes:
            groupes[-1].append(ligne)
        else:
            groupes.append([ligne])
    retenus = []
    for groupe in groupes:
        nom = groupe[0].split(b":", 1)[0].strip().decode("ascii", "replace").upper()
        if (nom in noms) == garder:
            retenus.append(b"\r\n".join(groupe) + b"\r\n")
    return b"".join(retenus) + b"\r\n"


def _litteral(etiquette: str, donnees: bytes) -> bytes:
    return f"{etiquette} {{{len(donnees)}}}\r\n".encode("ascii") + donnees


class _Session:
    """Une connexion : l'accueil, puis une commande par ligne jusqu'à LOGOUT."""

    def __init__(self, serveur: ServeurImap, sock: socket.socket) -> None:
        self.s = serveur
        self.sock = sock
        self.lecteur = sock.makefile("rb")
        self.auth = False
        self.courant: Dossier | None = None

    def ecrire(self, octets: bytes) -> None:
        self.sock.sendall(octets)

    def dire(self, texte: str) -> None:
        self.ecrire(texte.encode("utf-8") + b"\r\n")

    def boucle(self) -> None:
        self.dire("* OK [CAPABILITY IMAP4rev1] serveur IMAP simulé prêt")
        while True:
            brut = self.lecteur.readline()
            if not brut:
                return
            texte = brut.rstrip(b"\r\n").decode("utf-8", "replace")
            tag, _, reste = texte.partition(" ")
            if not tag or not reste:
                self.dire(f"{tag or '*'} BAD ligne illisible")
                continue
            verbe, _, args = reste.partition(" ")
            verbe = verbe.upper()
            if verbe == "UID":
                sous, _, suite = args.partition(" ")
                self.s.noter(f"UID {sous.upper()}", suite)
            else:
                self.s.noter(verbe, "<masqué>" if verbe == "LOGIN" else args)
            try:
                if self.traiter(tag, verbe, args):
                    return
            except Refus as e:
                self.dire(f"{tag} BAD {e}")

    # ------------------------------------------------------------ les commandes

    def traiter(self, tag: str, verbe: str, args: str) -> bool:
        """Rend vrai quand la connexion se termine."""
        if verbe == "CAPABILITY":
            self.dire("* CAPABILITY IMAP4rev1")
            self.dire(f"{tag} OK CAPABILITY fini")
            return False
        if verbe in ("NOOP", "CHECK"):
            self.dire(f"{tag} OK {verbe} fini")
            return False
        if verbe == "LOGOUT":
            self.dire("* BYE au revoir")
            self.dire(f"{tag} OK LOGOUT fini")
            return True
        if verbe == "LOGIN":
            self._login(tag, args)
            return False
        if not self.auth:
            self.dire(f"{tag} NO non authentifié")
            return False
        if verbe in ECRITURES:
            self._ecriture_refusee(tag, f"{verbe} {args}")
            return False
        if verbe == "LIST":
            self._list(tag, args)
        elif verbe == "STATUS":
            self._status(tag, args)
        elif verbe in ("EXAMINE", "SELECT"):
            self._ouvrir(tag, verbe, args)
        elif verbe in ("CLOSE", "UNSELECT"):
            self.courant = None
            self.dire(f"{tag} OK {verbe} fini")
        elif verbe == "SEARCH":
            self._search(tag, args, uid=False)
        elif verbe == "FETCH":
            self._fetch(tag, args, uid=False)
        elif verbe == "UID":
            sous, _, suite = args.partition(" ")
            sous = sous.upper()
            if sous in ECRITURES:
                self._ecriture_refusee(tag, f"UID {sous} {suite}")
            elif sous == "SEARCH":
                self._search(tag, suite, uid=True)
            elif sous == "FETCH":
                self._fetch(tag, suite, uid=True)
            else:
                raise Refus(f"UID {sous} non servi par le simulateur")
        else:
            raise Refus(f"commande non servie par le simulateur : {verbe}")
        return False

    def _ecriture_refusee(self, tag: str, texte: str) -> None:
        self.s.noter_ecriture(texte)
        self.dire(f"{tag} NO écriture refusée par le simulateur")

    def _login(self, tag: str, args: str) -> None:
        js = jetons(args)
        if len(js) != 2 or not all(isinstance(x, str) for x in js):
            raise Refus("LOGIN attend un utilisateur et un mot de passe")
        utilisateur, mot = js
        with self.s.verrou:
            self.s.logins.append((utilisateur, mot))
        if (utilisateur, mot) == (self.s.utilisateur, self.s.mot_de_passe):
            self.auth = True
            self.dire(f"{tag} OK LOGIN fini")
        else:
            self.dire(f"{tag} NO [AUTHENTICATIONFAILED] identifiants refusés")

    def _dossier(self, nom: str) -> Dossier | None:
        if nom.upper() == "INBOX":
            nom = next((n for n in self.s.dossiers if n.upper() == "INBOX"), nom)
        return self.s.dossiers.get(nom)

    def _list(self, tag: str, args: str) -> None:
        js = jetons(args)
        if len(js) != 2:
            raise Refus("LIST attend une référence et un motif")
        motif = js[1]
        for nom in self.s.dossiers:
            if motif in ("*", "%") or motif == nom:
                self.dire(f'* LIST (\\HasNoChildren) "/" "{nom}"')
        self.dire(f"{tag} OK LIST fini")

    def _status(self, tag: str, args: str) -> None:
        js = jetons(args)
        if len(js) != 2 or not isinstance(js[1], list):
            raise Refus("STATUS attend un dossier et une liste")
        d = self._dossier(js[0])
        if d is None:
            self.dire(f"{tag} NO [NONEXISTENT] dossier inconnu")
            return
        valeurs = {
            "MESSAGES": len(d.messages),
            "UIDNEXT": d.prochain,
            "UIDVALIDITY": d.uidvalidity,
            "UNSEEN": sum(VU not in m.drapeaux for m in d.messages),
            "RECENT": 0,
        }
        try:
            corps = " ".join(f"{k.upper()} {valeurs[k.upper()]}" for k in js[1])
        except KeyError as e:
            raise Refus(f"élément de STATUS non servi : {e}") from None
        self.dire(f'* STATUS "{d.nom}" ({corps})')
        self.dire(f"{tag} OK STATUS fini")

    def _ouvrir(self, tag: str, verbe: str, args: str) -> None:
        js = jetons(args)
        d = self._dossier(js[0]) if js and isinstance(js[0], str) else None
        if d is None:
            self.dire(f"{tag} NO [NONEXISTENT] dossier inconnu")
            return
        if verbe == "SELECT":
            self.s.noter_ecriture(f"SELECT {d.nom} (ouvert en lecture et écriture)")
        self.courant = d
        self.dire("* FLAGS (\\Answered \\Flagged \\Deleted \\Seen \\Draft)")
        self.dire(f"* {len(d.messages)} EXISTS")
        self.dire("* 0 RECENT")
        self.dire(f"* OK [UIDVALIDITY {d.uidvalidity}] UID valides")
        self.dire(f"* OK [UIDNEXT {d.prochain}] UID suivant")
        mode = "READ-ONLY" if verbe == "EXAMINE" else "READ-WRITE"
        self.dire(f"{tag} OK [{mode}] {verbe} fini")

    def _ouvert(self) -> Dossier:
        if self.courant is None:
            raise Refus("aucun dossier ouvert")
        return self.courant

    # ------------------------------------------------------------ SEARCH

    def _critere(
        self, js: list, i: int, m: Message, seq: int, d: Dossier
    ) -> tuple[bool, int]:
        j = js[i]
        if isinstance(j, list):
            return self._tous(j, m, seq, d), i + 1
        mot = j.upper()
        if mot == "ALL":
            return True, i + 1
        if mot == "UID":
            return dans(js[i + 1], m.uid, d.plus_grand()), i + 2
        if mot in ("SINCE", "BEFORE", "ON", "SENTSINCE", "SENTBEFORE", "SENTON"):
            jour = date_imap(js[i + 1])
            q = m.quand.astimezone(timezone.utc).date()
            base = mot.removeprefix("SENT")
            return {"SINCE": q >= jour, "BEFORE": q < jour, "ON": q == jour}[
                base
            ], i + 2
        if mot in ("SEEN", "UNSEEN"):
            return (VU in m.drapeaux) == (mot == "SEEN"), i + 1
        if mot in ("DELETED", "UNDELETED"):
            return mot == "UNDELETED", i + 1
        if mot == "NOT":
            ok, k = self._critere(js, i + 1, m, seq, d)
            return not ok, k
        if mot == "OR":
            a, k = self._critere(js, i + 1, m, seq, d)
            b, k = self._critere(js, k, m, seq, d)
            return a or b, k
        if ENSEMBLE.match(j):
            return dans(j, seq, len(d.messages)), i + 1
        raise Refus(f"critère de recherche non servi par le simulateur : {j}")

    def _tous(self, js: list, m: Message, seq: int, d: Dossier) -> bool:
        i, ok = 0, True
        while i < len(js):
            r, i = self._critere(js, i, m, seq, d)
            ok = ok and r
        return ok

    def _search(self, tag: str, args: str, uid: bool) -> None:
        d = self._ouvert()
        js = jetons(args)
        if js and isinstance(js[0], str) and js[0].upper() == "CHARSET":
            js = js[2:]
        if not js:
            raise Refus("SEARCH sans critère")
        trouves = [
            m.uid if uid else seq
            for seq, m in enumerate(d.messages, 1)
            if self._tous(js, m, seq, d)
        ]
        self.dire("* SEARCH" + "".join(f" {x}" for x in trouves))
        self.dire(f"{tag} OK SEARCH fini")

    # ------------------------------------------------------------ FETCH

    def _lu(self, m: Message, item: str) -> None:
        m.drapeaux.add(VU)
        self.s.noter_ecriture(f"FETCH sans PEEK ({item}) : Seen posé sur l'UID {m.uid}")

    def _section(self, m: Message, section: str) -> bytes:
        s = section.strip()
        haut = s.upper()
        if haut == "":
            return m.octets
        if haut == "HEADER":
            return m.entete
        if haut == "TEXT":
            return m.texte
        r = CHAMPS.match(s)
        if r:
            noms = {n.upper() for n in r.group(2).split()}
            return _champs(m.entete, noms, garder=r.group(1) is None)
        raise Refus(
            f"section non servie par le simulateur : [{section}] "
            "(servies : [], HEADER, TEXT, HEADER.FIELDS)"
        )

    def _item(self, item: str, m: Message) -> bytes:
        haut = item.upper()
        if haut == "UID":
            return f"UID {m.uid}".encode("ascii")
        if haut == "FLAGS":
            return f"FLAGS ({' '.join(sorted(m.drapeaux))})".encode("ascii")
        if haut == "INTERNALDATE":
            return f"INTERNALDATE {date_interne(m.quand)}".encode("ascii")
        if haut == "RFC822.SIZE":
            return f"RFC822.SIZE {len(m.octets)}".encode("ascii")
        if haut == "RFC822.HEADER":
            return _litteral("RFC822.HEADER", m.entete)
        if haut in ("RFC822", "RFC822.TEXT"):
            self._lu(m, item)
            return _litteral(haut, m.octets if haut == "RFC822" else m.texte)
        r = SECTION.match(item)
        if not r:
            raise Refus(f"élément de FETCH non servi par le simulateur : {item}")
        nom, section, debut, longueur = r.groups()
        donnees = self._section(m, section)
        if debut is not None:
            o = int(debut)
            donnees = donnees[o : o + int(longueur)] if longueur else donnees[o:]
        if nom.upper() == "BODY":
            self._lu(m, item)
        etiquette = f"BODY[{section}]" + (f"<{debut}>" if debut is not None else "")
        return _litteral(etiquette, donnees)

    def _fetch(self, tag: str, args: str, uid: bool) -> None:
        d = self._ouvert()
        ensemble, _, reste = args.partition(" ")
        js = jetons(reste)
        items = js[0] if len(js) == 1 and isinstance(js[0], list) else js
        items = [str(x) for x in items]
        if not items:
            raise Refus("FETCH sans élément")
        servis_ailleurs = {"ALL", "FAST", "FULL", "ENVELOPE", "BODYSTRUCTURE", "BODY"}
        if any(x.upper() in servis_ailleurs for x in items):
            raise Refus(
                "élément de FETCH non servi par le simulateur : ALL, FAST, FULL, ENVELOPE, "
                "BODY et BODYSTRUCTURE ; lire le message par BODY.PEEK[] et le décoder"
            )
        if uid and not any(x.upper() == "UID" for x in items):
            items = ["UID", *items]
        maximum = d.plus_grand() if uid else len(d.messages)
        for seq, m in enumerate(d.messages, 1):
            if not dans(ensemble, m.uid if uid else seq, maximum):
                continue
            morceaux = [self._item(x, m) for x in items]
            self.ecrire(
                f"* {seq} FETCH (".encode("ascii") + b" ".join(morceaux) + b")\r\n"
            )
        self.dire(f"{tag} OK FETCH fini")


class ServeurImap:
    """Une boîte : ses dossiers, ses identifiants, et le journal de ce qu'on lui a demandé."""

    def __init__(
        self, hote: str, port: int, utilisateur: str, mot_de_passe: str
    ) -> None:
        self.hote = hote
        self.port = int(port)
        self.utilisateur = utilisateur
        self.mot_de_passe = mot_de_passe
        self.dossiers: dict[str, Dossier] = {}
        self.journal: list[tuple[str, str]] = []
        self.logins: list[tuple[str, str]] = []
        self.ecritures: list[str] = []
        self.connexions = 0
        self.injoignable = False
        self.verrou = threading.Lock()

    def dossier(self, nom: str, uidvalidity: int = 1) -> Dossier:
        if nom not in self.dossiers:
            self.dossiers[nom] = Dossier(nom, uidvalidity)
        return self.dossiers[nom]

    def deposer(self, nom: str, octets: bytes, quand: datetime) -> int:
        d = self.dossier(nom)
        uid = d.prochain
        d.prochain += 1
        d.messages.append(Message(uid, octets, quand))
        return uid

    def renumeroter(self, nom: str, uidvalidity: int) -> None:
        """Un changement d'UIDVALIDITY : les mêmes messages, des UID neufs, plus grands."""
        d = self.dossiers[nom]
        d.uidvalidity = uidvalidity
        base = d.prochain + 1000
        for k, m in enumerate(d.messages):
            m.uid = base + k
        d.prochain = base + len(d.messages)

    def verbes(self) -> list[str]:
        with self.verrou:
            return [v for v, _ in self.journal]

    def noter(self, verbe: str, args: str) -> None:
        with self.verrou:
            self.journal.append((verbe, args))

    def noter_ecriture(self, texte: str) -> None:
        with self.verrou:
            self.ecritures.append(texte)

    def accepter(self, sock: socket.socket) -> None:
        with self.verrou:
            self.connexions += 1
        threading.Thread(target=self._servir, args=(sock,), daemon=True).start()

    def _servir(self, sock: socket.socket) -> None:
        sock.settimeout(60)
        try:
            _Session(self, sock).boucle()
        except (OSError, ValueError):
            pass
        finally:
            try:
                sock.close()
            except OSError:
                pass


class Reseau:
    """Les boîtes joignables d'un test, par (hôte, port) ; toute autre adresse est refusée."""

    def __init__(self) -> None:
        self.serveurs: dict[tuple[str, int], ServeurImap] = {}
        self.tentatives: list[tuple[str, int]] = []

    def serveur(
        self, hote: str, utilisateur: str, mot_de_passe: str, port: int = 993
    ) -> ServeurImap:
        s = ServeurImap(hote, port, utilisateur, mot_de_passe)
        self.serveurs[(hote, int(port))] = s
        return s

    def joindre(self, hote: str, port: int) -> ServeurImap:
        self.tentatives.append((str(hote), int(port)))
        s = self.serveurs.get((str(hote), int(port)))
        if s is None or s.injoignable:
            raise ConnectionRefusedError(
                f"{hote}:{port} : injoignable (serveur simulé)"
            )
        return s

    def hotes_tentes(self) -> set[str]:
        return {h for h, _ in self.tentatives}

    def classe(self) -> type:
        reseau = self

        class IMAP4SSLSimule(imaplib.IMAP4):
            """`imaplib.IMAP4_SSL` du test : la même signature, une paire de sockets."""

            def __init__(
                self,
                host: str = "",
                port: int = imaplib.IMAP4_SSL_PORT,
                *,
                ssl_context=None,
                timeout: float | None = None,
            ) -> None:
                self._simule = reseau.joindre(host, port)
                super().__init__(host, port, timeout=timeout)

            def _create_socket(self, timeout):
                client, serveur = socket.socketpair()
                self._simule.accepter(serveur)
                if timeout is not None:
                    client.settimeout(timeout)
                return client

        return IMAP4SSLSimule

    def installer(self, monkeypatch) -> None:
        monkeypatch.setattr(imaplib, "IMAP4_SSL", self.classe())
