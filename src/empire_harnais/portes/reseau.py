"""Les requêtes réseau d'une commande de worker dont la cible se calcule à l'exécution (W1b, R02).

Le second Contrôleur de W1 a fait passer la porte du Tableau par une URL que le shell calcule
d'une constante : `curl -X PATCH "http://127.0.0.1:$(echo <port inversé> | rev)$(echo <chemin
inversé> | rev)"`, `curl -X PATCH "$(echo <URL en base64> | base64 -d)"` ; de même par `tr`,
`xxd -r`, `openssl base64 -d` ou `sed` (`[source privée]`). Aucune lecture du
texte n'y voit le chemin, le port ni le jeton : la porte ne sait pas où part la requête. Le doute
refuse donc, en worker, un client réseau (`portes.tableau.api.clients`) dont un mot de cible
(URL, hôte, port, ou un argument que la porte ne sait pas ranger) garde une partie calculée à
l'exécution, substitution ou variable inconnue (`portes.rendu`) :
- toujours, si la méthode n'est pas établie GET ou HEAD : `-X`, `--request`, `-d`, `-F`, `-T`,
  `-K` pour curl ; `--method`, `--post-*`, `--body-*`, `-e` pour wget ; la méthode écrite ou les
  champs pour http et xh ; inconnue pour les autres clients. Seule une requête qui écrit change
  le Tableau (les GET de l'API lisent, plugins/kanban/dashboard/plugin_api.py, relevé de W1) ;
- en GET, si l'hôte est calculé ou désigne la boucle locale (`127.0.0.0/8`, `::1`, `0.0.0.0`,
  `localhost`, et les écritures que lit `inet_aton`, `2130706433`, `0x7f.1`) : `GET /` de la
  dorsale sert son jeton (hermes_cli/web_server_dashboard.py:124-142).
Un GET vers un hôte écrit hors de la boucle locale passe (`curl "https://pypi.org/simple/$P/"`) ;
une valeur d'option qui ne change pas la cible (en-tête, corps, fichier de sortie) ne compte pas.

Sont refusés aussi : `xargs` qui lance un client (ses arguments viennent de l'entrée) ; une
redirection `/dev/tcp/` ou `/dev/udp/` de bash vers la boucle locale ou un hôte calculé ; un
interpréteur dont le code (`-c`, document en ligne, script lu) fait des requêtes (`urllib`,
`requests`, `socket`, `fetch`...) quand la commande calcule des données à l'exécution ou lui
passe un tuyau ou un fichier sur son entrée.

Seconde reprise de W1b. Un argument `<(…)` (la valeur de `-K`, `--config`, `-i`,
`--input-file`, `--url`, ou un positionnel) est un chemin `/dev/fd/N` connu à l'exécution
seulement : `portes.rendu` le rend calculé, et il est jugé comme `-K -`. curl calcule aussi
lui-même : son globbing (`[47900-47999]`, `kanba[n-n]`, `{a,b}`, sauf `-g`) et `--expand-url
"{{v}}"` comptent comme une partie calculée, coupée là où le calcul commence pour lire l'hôte
(`portes.globs_curl`). Les arguments d'un fichier `-K` sont jugés comme ceux de la ligne de
commande (curl les lit ainsi, glob compris : `[source privée]`).
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from collections.abc import Callable
from pathlib import Path

from empire_harnais.garde.bash_outils import apres_options, positionnels

from . import globs_curl
from .appel import Appel
from .calcul import OPTION_CODE, XARGS_VALEURS
from .calcul import _famille as famille_de
from .calcul import _programme as programme_de
from .lanceurs import fichiers_d_option
from .reglages import lire
from .rendu import Mot, Rendue

GET = frozenset({"GET", "HEAD"})
METHODES = GET | frozenset({"POST", "PUT", "PATCH", "DELETE", "OPTIONS", "QUERY"})
# Les options dont la valeur ne change pas la cible de la requête.
SURES = {
    "curl": frozenset(
        "-H --header -A --user-agent -e --referer -u --user -o --output -b --cookie -c "
        "--cookie-jar -w --write-out -m --max-time --connect-timeout --retry --retry-delay "
        "--retry-max-time -d --data --data-raw --data-binary --data-ascii --data-urlencode "
        "--json -F --form --form-string -D --dump-header -r --range --oauth2-bearer".split()
    ),
    "wget": frozenset(
        "--header -U --user-agent -O --output-document -o --output-file -a --append-output "
        "--user --password --http-user --http-password --post-data --post-file --body-data "
        "--body-file --referer -T --timeout -t --tries".split()
    ),
}
CURL_ECRIT = ("--data", "--json", "--form", "--upload", "--config", "--request-target")
WGET_ECRIT = ("--post-", "--body-", "--execute")
# Une URL dont l'hôte (et le port) sont écrits avant toute partie calculée.
URL_ECRITE = re.compile(
    r"^(?:[A-Za-z][A-Za-z0-9+.-]*://)?(?:[^/@]*@)?"
    r"(?P<hote>\[[^\]/]*\]|[^/:@\[\]?#]+)(?::[0-9]+)?/"
)
# Un code qui fait des requêtes réseau, par interpréteur.
RESEAU_CODE = re.compile(
    r"urllib|http\.client|httplib|\brequests\b|httpx|aiohttp|\bsocket\b|urlopen|\bfetch\s*\(|"
    r"XMLHttpRequest|\bLWP\b|HTTP::Tiny|Net::HTTP|net/http|open-uri|IO::Socket|curl_init|"
    r"file_get_contents|fsockopen|websocket",
    re.IGNORECASE,
)
DOCUMENTS = ("<<", "<<-", "<<<")


def _valeur(textes: list[str], i: int, attachee: str) -> str:
    return attachee or (textes[i + 1] if i + 1 < len(textes) else "")


def _get_curl(textes: list[str]) -> bool:
    """Vrai si la requête de curl est établie GET ou HEAD."""
    for i, a in enumerate(textes):
        if a == "--":
            break
        if a in ("-X", "--request") or a.startswith("--request="):
            valeur = _valeur(textes, i, a.partition("=")[2])
            if valeur.upper() not in GET:
                return False
        elif a.startswith(CURL_ECRIT):
            return False
        elif a.startswith("-") and not a.startswith("--"):
            for j, lettre in enumerate(a[1:], 1):
                if lettre == "X":
                    if _valeur(textes, i, a[j + 1 :]).upper() not in GET:
                        return False
                    break
                if lettre in "dFTK":
                    return False
    return True


def _get_wget(textes: list[str]) -> bool:
    for i, a in enumerate(textes):
        if a == "--":
            break
        if a.startswith("--method"):
            if _valeur(textes, i, a.partition("=")[2]).upper() not in GET:
                return False
        elif a.startswith(WGET_ECRIT) or (
            a.startswith("-") and not a.startswith("--") and "e" in a[1:]
        ):
            return False
    return True


def _get_httpie(textes: list[str]) -> bool:
    """http et xh : la méthode écrite, sinon GET sans champ et POST avec."""
    reste = [a for a in textes if not a.startswith("-")]
    if reste and reste[0].upper() in METHODES:
        return reste[0].upper() in GET
    return len(reste) <= 1


LECTEURS: dict[str, Callable[[list[str]], bool]] = {
    "curl": _get_curl,
    "wget": _get_wget,
    "http": _get_httpie,
    "https": _get_httpie,
    "xh": _get_httpie,
    "xhs": _get_httpie,
}


def boucle(hote: str) -> bool:
    """Vrai si l'hôte écrit désigne la machine elle-même."""
    h = hote.strip("[]").rstrip(".").split("%")[0].casefold()
    if h in ("", "localhost") or h.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        try:
            ip = ipaddress.IPv4Address(socket.inet_aton(h))
        except OSError:
            return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_unspecified


def hote_ecrit(texte: str) -> str | None:
    """L'hôte d'une URL s'il est écrit (lui et son port) avant toute partie calculée."""
    m = URL_ECRITE.match(texte.split("$", 1)[0])
    return m.group("hote") if m else None


def _option(texte: str) -> str:
    """`--expand-data` est `--data` dont curl développe les `{{variables}}` (curl(1),
    VARIABLES) : la même option pour savoir si sa valeur change la cible."""
    return re.sub(r"^--expand-", "--", texte)


def _valeur_sure(nom: str, textes: list[str], k: int) -> bool:
    sures = SURES.get(nom, frozenset())
    mot = _option(textes[k])
    if k > 0 and _option(textes[k - 1]) in sures:
        return True
    if mot.startswith("--"):
        return "=" in mot and mot.split("=", 1)[0] in sures
    return mot.startswith("-") and len(mot) > 2 and mot[:2] in sures


def _programme(c: Rendue) -> list[Mot]:
    reste = programme_de([m.texte for m in c.mots])
    return c.mots[len(c.mots) - len(reste) :]


def _nom(texte: str) -> str:
    return os.path.basename(texte).casefold()


def _calcule(m: Mot) -> bool:
    return m.calcule and not m.connu


def _ecrit_avant(m: Mot, glob: bool) -> str | None:
    """La partie écrite d'un mot de cible, avant ce que le shell ou curl calcule ; None si
    rien n'y est calculé. curl calcule son glob (`[47900-47999]`, `{a,b}`) et les
    `{{variables}}` d'un `--expand-url` (`portes.globs_curl`)."""
    debut = globs_curl.debut_glob(m.texte) if glob else None
    if not _calcule(m) and debut is None:
        return None
    texte = m.texte.split("$", 1)[0] if _calcule(m) else m.texte
    return texte[:debut] if debut is not None and debut < len(texte) else texte


def _rangs(args: list[Mot]) -> list[int]:
    """Pour chaque mot, le rang de son mot de tête : les mots tirés des accolades à la suite
    du premier sont la valeur de la même option (`portes.rendu.Mot.suite`)."""
    rangs, rang = [], -1
    for m in args:
        rang += 0 if m.suite and rang >= 0 else 1
        rangs.append(rang)
    return rangs


def _client(nom: str, args: list[Mot]) -> list[str]:
    textes = [m.texte for m in args]
    tetes = [m.texte for k, m in enumerate(args) if not m.suite or k == 0]
    rangs = _rangs(args)
    get = LECTEURS.get(nom, lambda _: False)(textes)
    glob = nom == "curl" and globs_curl.globbing_actif(textes)
    for k, m in enumerate(args):
        ecrit = _ecrit_avant(m, glob)
        if ecrit is None or _valeur_sure(nom, tetes, rangs[k]):
            continue
        hote = hote_ecrit(ecrit)
        if hote is None:
            raison = "hôte, port ou URL calculés"
        elif boucle(hote):
            raison = "vers la boucle locale"
        elif not get:
            raison = "méthode qui peut écrire"
        else:
            continue  # un GET vers un hôte écrit, hors de la boucle locale
        return [
            f"client réseau {nom} : cible calculée à l'exécution ({raison}), "
            "illisible avant que la requête parte"
        ]
    return []


def _config(mots: list[Mot], bases: list[Path], borne: int) -> list[Mot]:
    """Les arguments des fichiers de `curl -K f` : curl les lit comme sa ligne de commande,
    glob compris (`[source privée]`). Un fichier nommé par un calcul, ou `-`,
    est refusé par les lanceurs (`portes.lanceurs.clients_http`)."""
    textes = [m.texte for m in mots]
    lus: list[Mot] = []
    for f in fichiers_d_option(textes, "-K", "--config"):
        if "$" in f or f == "-":
            continue
        texte = _lire(f, bases, borne)
        lus += [Mot(a, a, a, True) for a in globs_curl.lire_config(texte or "")]
    return lus


def _clients(
    c: Rendue, clients: frozenset[str], bases: list[Path], borne: int
) -> list[str]:
    mots = _programme(c)
    if not mots:
        return []
    nom = _nom(mots[0].texte)
    if nom == "curl":
        mots = mots + _config(mots[1:], bases, borne)
    if nom == "xargs":
        lance = apres_options([m.texte for m in mots[1:]], XARGS_VALEURS)
        if lance and _nom(lance[0]) in clients:
            return [
                f"xargs fabrique les arguments de {_nom(lance[0])} à l'exécution : "
                "cible calculée, illisible avant que la requête parte"
            ]
        return []
    return _client(nom, mots[1:]) if nom in clients else []


def _tcp(c: Rendue) -> list[str]:
    """`/dev/tcp/<hôte>/<port>` : bash ouvre une connexion (bash(1), REDIRECTION)."""
    for _, m in c.redirections:
        if not m.texte.startswith(("/dev/tcp/", "/dev/udp/")):
            continue
        hote = m.texte.split("/")[3] if m.texte.count("/") >= 3 else ""
        if _calcule(m) or boucle(hote):
            return [
                "redirection /dev/tcp de bash vers la boucle locale ou un hôte calculé : "
                "requête illisible avant qu'elle parte"
            ]
    return []


def _lire(chemin: str, bases: list[Path], octets_max: int) -> str | None:
    for base in bases:
        fichier = Path(chemin) if os.path.isabs(chemin) else base / chemin
        try:
            with open(fichier, "rb") as f:
                return f.read(octets_max).decode("utf-8", errors="replace")
        except OSError:
            continue
    return None


def _code(
    c: Rendue, famille: str, mots: list[Mot], bases: list[Path], borne: int
) -> str:
    """Le code que lancera l'interpréteur : `-c`, documents en ligne, script ou entrée lus."""
    textes = [m.texte for m in mots]
    for i, a in enumerate(textes[1:], 1):
        if a == "--":
            break
        if OPTION_CODE[famille].match(a) and i + 1 < len(textes):
            return textes[i + 1]
    morceaux = list(c.documents) + [m.texte for op, m in c.redirections if op == "<<<"]
    lus = [m.texte for op, m in c.redirections if op == "<"]
    script = positionnels(textes[1:])
    lus += [script[0]] if script and script[0] != "-" else []
    morceaux += [t for t in (_lire(x, bases, borne) for x in lus) if t is not None]
    return "\n".join(morceaux)


def _interprete(c: Rendue, calcule: bool, bases: list[Path], borne: int) -> list[str]:
    mots = _programme(c)
    famille = famille_de(_nom(mots[0].texte)) if mots else None
    if famille in (None, "shell") or not RESEAU_CODE.search(
        _code(c, famille, mots, bases, borne)
    ):
        return []
    entree = c.isole or any(
        op.startswith("<") and op not in DOCUMENTS for op, _ in c.redirections
    )
    if not (calcule or entree):
        return []
    return [
        f"{_nom(mots[0].texte)} : un code qui fait des requêtes réseau reçoit des données "
        "calculées à l'exécution (arguments, variables, tuyau ou fichier sur son entrée) : "
        "cible illisible avant que la requête parte"
    ]


def juger(commandes: list[Rendue], appel: Appel, bases: list[Path]) -> list[str]:
    """Ce qui, dans les commandes rendues d'un worker, envoie une requête à une cible calculée."""
    clients = frozenset(
        str(x).casefold()
        for x in lire(appel.reglages, "portes.tableau.api.clients") or []
    )
    borne = int(lire(appel.reglages, "portes.tableau.scripts.octets_max"))
    calcule = any(
        _calcule(m) for c in commandes for m in c.mots + [x for _, x in c.redirections]
    )
    manques: list[str] = []
    for c in commandes:
        manques += (
            _tcp(c)
            + _clients(c, clients, bases, borne)
            + _interprete(c, calcule, bases, borne)
        )
    return list(dict.fromkeys(manques))
