"""La dorsale vue de la porte du Tableau : son API, son port, son jeton (W1, R02).

La dorsale est le serveur web de Hermes v0.22.5 que le Desktop lance (`hermes serve`, rôle
`desktop-serve`, ou `serve`). Elle porte l'API du Tableau sous `/api/plugins/kanban/`
(plugins/kanban/dashboard/plugin_api.py:1 ; hermes_cli/web_server_dashboard.py:1185-1190) :
`PATCH /tasks/{id}` avec `status: done` appelle `complete_task(..., force=True)`
(plugin_api.py:594-596, 692-702), qui passe outre la prise vivante d'un worker
(hermes_cli/kanban_db.py:2639-2700) sans aucun crochet d'outil. D'autres routes y bloquent,
réassignent, commentent, archivent (plugin_api.py:692-1039, `@router.*`).

Comment un agent la joint. Elle publie son relevé `host-<role>.json` (port, empreinte du jeton)
et son jeton `host-<role>.token` (0600) dans le dossier des verrous, celui de l'utilisateur
(gateway/host_rendezvous.py:217-231, 597-635 ; hermes_cli/web_server.py:1081-1127 ;
`portes.verrous`). Un worker tourne sous le même utilisateur : il lit ce jeton par le terminal,
`execute_code` ou `read_file` (la liste des lectures refusées de Hermes ne le couvre pas,
agent/file_safety.py:333-411). La dorsale non gardée le sert aussi dans la page de `GET /`
(hermes_cli/web_server_dashboard.py:124-142, 169-172 ; seule la passerelle le retient,
gateway/run_api.py:63-67). Le jeton s'envoie en `X-Hermes-Session-Token` ou
`Authorization: Bearer` (hermes_cli/web_server.py:226, 292-303).

Ce que juge la porte, dans une commande ou un code de worker :
1. le chemin de l'API (`portes.tableau.api.chemins`), décodé (`%xx` en deux passes, `\\/` du
   JSON, barres doublées, casse), cherché dans le texte brut, dans le texte privé de ses `"`,
   `'` et `\\`, dans chaque mot tel que le shell le rend (`portes.rendu`) et dans les chaînes
   d'un code (jointes par `ast` pour Python) ;
2. un mot que le shell calcule à l'exécution (substitution ou variable inconnue) collé à un
   morceau de ce chemin (`http://h$(…)/kanban/…`) ;
3. le port de la dorsale et son jeton reconnu par l'empreinte publiée (sha256 sur 16 caractères,
   host_rendezvous.py:229-231), tirés des relevés à chaque jugement (le Desktop change de port à
   chaque connexion). Le fichier du jeton n'est jamais lu ;
4. ce qui nomme le relevé ou le jeton (`portes.tableau.api.marqueurs`) ;
5. un chemin, glob compris, qui désigne le dossier des verrous (`portes.verrous`).
Un relevé illisible est ignoré, comme Hermes l'ignore (`read_record`, host_rendezvous.py:423-438) :
le chemin et les marqueurs jugent encore.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from . import fouilles, globs_curl, rendu, reseau, verrous
from .appel import Appel
from .calcul import AFFECTATION
from .langues import chaines
from .reglages import lire
from .verrous import dossier_verrous

RELEVES = "host-*.json"
EMPREINTE = re.compile(r"^[0-9a-f]{16}$")
MOT_JETON = re.compile(r"[A-Za-z0-9_-]{16,}")
# Les longueurs des jetons de Hermes : `secrets.token_urlsafe(32)` (hermes_cli/web_server.py:222)
# et le jeton du Desktop en SSH, 64 caractères hexadécimaux (hermes_cli/main_dashboard.py:814).
# Un jeton collé à d'autres caractères de mot se cherche par fenêtres de ces longueurs.
LONGUEURS_JETON = (43, 64)
MOT_LONG_MAX = 256
GUILLEMETS = str.maketrans("", "", "\"'\\")
FORMES = ("commande", "code", "texte")


@dataclass(frozen=True)
class Releve:
    ports: frozenset[int] = frozenset()
    empreintes: frozenset[str] = frozenset()


def _port(valeur: object) -> int | None:
    ok = (
        isinstance(valeur, int) and not isinstance(valeur, bool) and 0 < valeur <= 65535
    )
    return valeur if ok else None


def lire_releves(environ: Mapping[str, str]) -> Releve:
    """Les ports et les empreintes de jeton publiés ; jamais un fichier `.token`."""
    ports: set[int] = set()
    empreintes: set[str] = set()
    try:
        fichiers = sorted(dossier_verrous(environ).glob(RELEVES))
    except OSError:
        return Releve()
    for fichier in fichiers:
        try:
            donnees = json.loads(fichier.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, UnicodeDecodeError):
            continue  # illisible : ignoré, comme read_record
        if not isinstance(donnees, dict):
            continue
        port = _port(donnees.get("port"))
        if port:
            ports.add(port)
        empreinte = str(donnees.get("tokenFingerprint") or "")
        if EMPREINTE.match(empreinte):
            empreintes.add(empreinte)
    return Releve(frozenset(ports), frozenset(empreintes))


POINT = re.compile(r"/\.(?=/|$|\s)")
POINT_POINT = re.compile(r"/(?!\.\.(?:/|$|\s))[^/\s]+/\.\.(?=/|$|\s)")


def normaliser(texte: str) -> str:
    """Le texte comme un client ou un serveur le ramène : `%xx` (deux passes), `\\/`, barres
    doublées, segments `.` et `..` (RFC 3986, 5.2.4), casse."""
    for _ in range(2):
        texte = unquote(texte)
    texte = re.sub(r"\\+/", "/", texte)
    texte = re.sub(r"/{2,}", "/", texte)
    avant = None
    while avant != texte:
        avant = texte
        texte = POINT_POINT.sub("", POINT.sub("", texte))
    return texte.casefold()


def _cles(appel: Appel) -> list[tuple[str, str]]:
    """(chemin tel que réglé, sa clé normalisée) pour chaque chemin de l'API."""
    brut = lire(appel.reglages, "portes.tableau.api.chemins") or []
    return [(str(c), normaliser(str(c)).strip("/")) for c in brut if str(c).strip("/")]


def _chemins(normal: str, appel: Appel) -> list[str]:
    return [
        f"requête vers l'API du Tableau ({chemin})"
        for chemin, cle in _cles(appel)
        if cle in normal
    ]


def _marqueurs(normal: str, appel: Appel) -> list[str]:
    return [
        f"le texte nomme le relevé ou le jeton de la dorsale ({m})"
        for m in (
            str(x) for x in lire(appel.reglages, "portes.tableau.api.marqueurs") or []
        )
        if m.casefold() in normal
    ]


def _motifs_morceaux(appel: Appel) -> list[tuple[str, re.Pattern, re.Pattern]]:
    """Par morceau d'un chemin de l'API : collé à une partie calculée (`}kanban`, `api$`), ou
    segment de chemin (`/kanban/`)."""
    motifs = []
    for chemin, cle in _cles(appel):
        for seg in (re.escape(s) for s in cle.split("/") if s):
            colle = re.compile(rf"\}}{seg}(?![a-z0-9_])|(?<![a-z0-9_]){seg}\$")
            motifs.append((chemin, colle, re.compile(rf"(?:^|/){seg}(?:/|$)")))
    return motifs


def _morceaux(mots: Iterable[rendu.Mot], appel: Appel) -> list[str]:
    """Un mot calculé à l'exécution (substitution ou variable inconnue) collé à un morceau d'un
    chemin de l'API, ou qui porte ce morceau en segment de chemin à côté d'une partie écrite.
    La partie écrite d'une affectation (`X=$(…)`) ne compte pas : la valeur seule est le mot."""
    motifs = _motifs_morceaux(appel)
    manques = []
    for m in mots:
        if not m.calcule or m.connu:
            continue
        texte, composite = normaliser(m.texte), normaliser(m.composite)
        ecrit = AFFECTATION.sub("", m.litteral, count=1).strip()
        for chemin, colle, segment in motifs:
            if colle.search(texte) or (ecrit and segment.search(composite)):
                manques.append(
                    f"un mot calculé à l'exécution touche un morceau de l'API du Tableau "
                    f"({chemin}) : illisible avant qu'il parte"
                )
                break
    return manques


def _candidats_jeton(brut: str) -> set[str]:
    """Chaque mot, et dans un mot plus long, chaque fenêtre de la longueur d'un jeton."""
    candidats: set[str] = set()
    for mot in set(MOT_JETON.findall(brut)):
        candidats.add(mot)
        if len(mot) > MOT_LONG_MAX:
            continue
        for n in LONGUEURS_JETON:
            candidats.update(mot[i : i + n] for i in range(len(mot) - n + 1))
    return candidats


def _jeton(brut: str, empreintes: frozenset[str]) -> bool:
    return any(
        hashlib.sha256(c.encode()).hexdigest()[:16] in empreintes
        for c in _candidats_jeton(brut)
    )


def _releve(brut: str, normal: str, releve: Releve) -> list[str]:
    manques = [
        f"le port de la dorsale de Hermes ({port}), dont l'API écrit le Tableau"
        for port in sorted(releve.ports)
        if re.search(rf"(?<![0-9])0*{port}(?![0-9])", normal)  # `:0058062` est le même
    ]
    if releve.empreintes and _jeton(brut, releve.empreintes):
        manques.append("le jeton de session de la dorsale (reconnu par son empreinte)")
    return manques


@dataclass(frozen=True)
class _Lu:
    """Ce que la porte lit d'une commande ou d'un code : textes à fouiller, mots, bases."""

    textes: list[str]
    mots: list[rendu.Mot]
    chemins: list[str]
    bases: list[Path]
    commandes: list[rendu.Rendue] = field(default_factory=list)


def _lire_code(texte: str, bases: list[Path]) -> _Lu:
    cordes = list(chaines(texte))
    return _Lu([texte, texte.translate(GUILLEMETS), *cordes], [], cordes, bases)


def _prefixe_ecrit(mot: rendu.Mot) -> list[str]:
    """Le dossier écrit avant la partie calculée d'un mot (`~/.local/state/hermes/$(…)/x` :
    `~/.local/state/hermes/`), où le shell cherchera quoi qu'il calcule."""
    debut = mot.texte.split("$", 1)[0]
    return [debut[: debut.rfind("/") + 1]] if "/" in debut else []


def _lire_commande(texte: str, appel: Appel, bases: list[Path]) -> _Lu:
    r = rendu.rendre(texte, appel.environ)
    textes = [texte, texte.translate(GUILLEMETS)]
    textes += [x for m in r.mots for x in (m.texte, m.composite)]
    connus = [m.composite for m in r.mots if not m.calcule or m.connu]
    connus += [
        p for m in r.mots if m.calcule and not m.connu for p in _prefixe_ecrit(m)
    ]
    cd = [
        Path(verrous.developper_maison(b, appel.environ))
        for b in r.bases
        if "$" not in b
    ]
    autres = [x for b in bases for x in [b, *(b / c for c in cd)]]
    lu = _Lu(textes, r.mots, connus, list(dict.fromkeys(autres)), r.commandes)
    for code in r.codes:  # `python3 -c`, `node -e`... : lus comme un code
        sous = _lire_code(code, lu.bases)
        lu.textes.extend(sous.textes)
        lu.chemins.extend(sous.chemins)
    return lu


def juger(
    texte: str,
    appel: Appel,
    forme: str = "commande",
    bases: Iterable[Path] = (),
) -> list[str]:
    """Ce qui, dans une commande, un code ou un texte de worker, vise l'API du Tableau, son port,
    son jeton ou le dossier des verrous ; vide sinon. `bases` : les dossiers d'où partent les
    chemins relatifs (celui de la séance d'abord)."""
    if not texte:
        return []
    bases = list(bases) or [appel.dossier()]
    if forme == "commande":
        lu = _lire_commande(texte, appel, bases)
    elif forme == "code":
        lu = _lire_code(texte, bases + [verrous.maison(appel.environ)])
    else:
        lu = _Lu([texte, texte.translate(GUILLEMETS)], [], [], bases)
    # Le globbing de curl déployé (`[47900-47999]`, `kanba[n-n]`) : le chemin et le port que
    # le glob cache se cherchent dans chaque URL qu'il désigne (seconde reprise de W1b).
    lu.textes.extend(
        globs_curl.deploiements("\n".join(lu.textes), globs_curl.DEPLOIEMENTS_MAX)
    )
    brut = "\n".join(lu.textes)
    normal = normaliser(brut)
    manques = _chemins(normal, appel) + _marqueurs(normal, appel)
    manques += _morceaux(lu.mots, appel)
    manques += reseau.juger(lu.commandes, appel, lu.bases)
    if lire(appel.reglages, "portes.tableau.api.releve") is True:
        manques += _releve(brut, normal, lire_releves(appel.environ))
    manques += verrous.juger(lu.chemins, lu.bases, appel.environ)
    manques += fouilles.juger(lu.commandes, lu.bases, appel.environ)
    return list(dict.fromkeys(manques))
