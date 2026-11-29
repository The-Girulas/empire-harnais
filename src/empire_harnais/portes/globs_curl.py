"""Le globbing des URL de curl, déployé sans rien lancer (seconde reprise de W1b, manque 2).

curl calcule lui-même ses URL : `{a,b}` (liste) et `[a-b]` (suite de nombres, avec les zéros de
tête de la borne basse, ou de lettres, avec un pas `:n`), sauf `-g`/`--globoff` (curl(1), URL).
Une barre inverse rend ces caractères à la lettre ; une adresse IPv6 entre crochets n'est pas un
glob. Ainsi `http://127.0.0.1:[47900-47999]/api/plugins/kanba[n-n]/…` vise l'API du Tableau sans
écrire ni son chemin ni son port. Le glob s'applique aussi aux URL d'un fichier de configuration
(`-K`). Preuves par curl 8.7.1 sur des URL `file://` : `[source privée]`.

Ce module déploie un glob (borné) et dit où il commence ; `portes.reseau` compte une URL globbée
comme calculée, `portes.dorsale` cherche le chemin et le port dans chaque URL déployée.
"""

from __future__ import annotations

import ipaddress
import itertools
import re

NOMBRES = re.compile(r"^(\d+)-(\d+)(?::(\d+))?$")
LETTRES = re.compile(r"^([a-z])-([a-z])(?::(\d+))?$|^([A-Z])-([A-Z])(?::(\d+))?$")
ECHAPPES = "[]{},\\"
# URL déployées au plus par texte jugé, comme `portes.verrous.GLOB_MAX` pour les chemins.
DEPLOIEMENTS_MAX = 4096
# Un mot qui porte un glob possible, dans un texte quelconque (commande, code, configuration).
MOT_GLOB = re.compile(r"[^\s\"'<>`|;()]*[\[{][^\s\"'<>`|;()]*")


class _Malforme(ValueError):
    """curl refuse ce glob (« bad range », accolade sans fin) : il ne part pas."""


class _Trop(ValueError):
    """Le glob désigne plus d'URL que la borne : il n'est pas déployé."""


def _ipv6(texte: str, i: int) -> int | None:
    """Si `texte[i]` ouvre une adresse IPv6 entre crochets (zone `%25…` permise), l'indice
    après le `]` ; curl ne la déploie pas."""
    fin = texte.find("]", i)
    if fin < 0:
        return None
    adresse = re.sub(r"%.*$", "", texte[i + 1 : fin])
    try:
        ipaddress.IPv6Address(adresse)
    except ValueError:
        return None
    return fin + 1


def _suite(corps: str, borne: int) -> list[str]:
    """Les mots d'une suite `[a-b]` ou `[a-b:n]` ; lève si curl la refuse ou si elle dépasse la
    borne (jamais déployée au-delà)."""
    m = NOMBRES.match(corps)
    if m:
        debut, fin, pas = int(m.group(1)), int(m.group(2)), int(m.group(3) or 1)
        largeur = len(m.group(1)) if m.group(1).startswith("0") else 0
        valeurs = range(debut, fin + 1, pas) if pas and fin >= debut else None
        rendre = (lambda x: str(x).zfill(largeur)) if largeur else str
    else:
        m = LETTRES.match(corps)
        if not m:
            raise _Malforme(corps)
        a, b, p = (
            (m.group(1), m.group(2), m.group(3)) if m.group(1) else m.group(4, 5, 6)
        )
        pas = int(p or 1)
        valeurs = range(ord(a), ord(b) + 1, pas) if pas and b >= a else None
        rendre = chr
    if valeurs is None:
        raise _Malforme(corps)
    if len(valeurs) > borne:
        raise _Trop(corps)
    return [rendre(x) for x in valeurs]


def _morceaux(texte: str, borne: int) -> list[list[str]]:
    """Les choix de chaque morceau du mot, dans l'ordre : un littéral a un seul choix."""
    morceaux: list[list[str]] = []
    litteral: list[str] = []
    i = 0
    while i < len(texte):
        c = texte[i]
        if c == "\\" and texte[i + 1 : i + 2] and texte[i + 1] in ECHAPPES:
            litteral.append(texte[i + 1])
            i += 2
            continue
        fin6 = _ipv6(texte, i) if c == "[" else None
        if fin6 is not None:
            litteral.append(texte[i:fin6])
            i = fin6
            continue
        if c in "]}":
            raise _Malforme(c)
        if c not in "[{":
            litteral.append(c)
            i += 1
            continue
        fin = texte.find("]" if c == "[" else "}", i)
        if fin < 0 or (c == "{" and "{" in texte[i + 1 : fin]):
            raise _Malforme(texte[i:])
        corps = texte[i + 1 : fin]
        choix = _suite(corps, borne) if c == "[" else corps.split(",")
        morceaux += [["".join(litteral)], choix]
        litteral = []
        i = fin + 1
    return morceaux + [["".join(litteral)]]


def debut_glob(texte: str) -> int | None:
    """L'indice où curl commence à calculer le mot (premier `[` hors IPv6, `{`, ou fin mal
    formée) ; None s'il n'y a rien à déployer."""
    i = 0
    while i < len(texte):
        c = texte[i]
        if c == "\\" and texte[i + 1 : i + 2] and texte[i + 1] in ECHAPPES:
            i += 2
            continue
        fin6 = _ipv6(texte, i) if c == "[" else None
        if fin6 is not None:
            i = fin6
            continue
        if c in "[]{}":
            return i
        i += 1
    return None


def a_un_glob(texte: str) -> bool:
    """Vrai si curl calcule ce mot par son globbing (ou le refuse, mal formé)."""
    return debut_glob(texte) is not None


def deployer(texte: str, borne: int) -> list[str] | None:
    """Les URL que curl tire du mot, au plus `borne` ; None si le glob est mal formé ou trop
    large (le mot sans glob se rend tel quel, échappements ôtés)."""
    try:
        morceaux = _morceaux(texte, borne)
    except ValueError:
        return None
    total = 1
    for choix in morceaux:
        total *= len(choix)
        if total > borne:
            return None
    return ["".join(p) for p in itertools.product(*morceaux)]


def deploiements(texte: str, borne: int) -> list[str]:
    """Chaque mot globbé d'un texte, déployé, dans la limite de `borne` URL au total : de quoi
    chercher le chemin et le port que le glob cache. Un glob mal formé ou trop large est
    laissé (la porte réseau juge la ligne de commande)."""
    sortie: list[str] = []
    for mot in dict.fromkeys(MOT_GLOB.findall(texte)):
        reste = borne - len(sortie)
        if reste <= 0:
            break
        deployes = deployer(mot, reste)
        if deployes and deployes != [mot]:
            sortie += deployes
    return sortie


# --- les options de curl qui touchent au glob ---

# Les options courtes de curl qui prennent une valeur (curl(1)) : dans une grappe (`-sXg`), ce
# qui suit l'une d'elles est sa valeur, pas une option.
COURTES_A_VALEUR = frozenset("AbcCdDeEFHKmoPQrtTuUwxXyYz")


def globbing_actif(textes: list[str]) -> bool:
    """Faux si `-g`/`--globoff` coupe le globbing (le dernier de `--globoff`, `--no-globoff`
    gagne) ; une grappe courte qui porte `g` avant une option à valeur le coupe aussi."""
    actif = True
    for a in textes:
        if a == "--":
            break
        if a in ("--globoff", "--no-globoff"):
            actif = a == "--no-globoff"
        elif a.startswith("-") and not a.startswith("--"):
            for lettre in a[1:]:
                if lettre == "g":
                    actif = False
                if lettre in COURTES_A_VALEUR:
                    break
    return actif


def _valeur_de_config(brut: str) -> str:
    """La valeur d'une ligne de configuration : entre guillemets, avec `\\\\`, `\\"`, `\\t`,
    `\\n`, `\\r`, `\\v` ; sinon jusqu'au premier blanc (curl(1), `-K, --config`)."""
    if not brut.startswith('"'):
        return brut.split()[0] if brut.split() else ""
    sortie, i = [], 1
    while i < len(brut) and brut[i] != '"':
        if brut[i] == "\\" and i + 1 < len(brut):
            sortie.append(
                {"t": "\t", "n": "\n", "r": "\r", "v": "\v"}.get(
                    brut[i + 1], brut[i + 1]
                )
            )
            i += 2
            continue
        sortie.append(brut[i])
        i += 1
    return "".join(sortie)


LIGNE_CONFIG = re.compile(r"^(-{0,2}[A-Za-z0-9:][\w-]*)(?:\s*[=:]\s*|\s+|$)(.*)$")


def lire_config(texte: str) -> list[str]:
    """Les arguments que porte un fichier de configuration de curl : une option par ligne,
    `--` facultatif, valeur après `=`, `:` ou un blanc ; `#` en tête commente la ligne."""
    args: list[str] = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        m = LIGNE_CONFIG.match(ligne) if ligne and not ligne.startswith("#") else None
        if not m:
            continue
        nom, valeur = m.group(1), m.group(2).strip()
        args.append(nom if nom.startswith("-") else "--" + nom)
        if valeur:
            args.append(_valeur_de_config(valeur))
    return args
