"""Le dossier des verrous de la dorsale, désigné par un chemin, glob compris (W1, R02).

La dorsale publie son relevé et son jeton de session dans le dossier des verrous
(gateway/host_rendezvous.py:217-231, 597-635), résolu par Hermes : `HERMES_GATEWAY_LOCK_DIR`,
sinon `$XDG_STATE_HOME/hermes/gateway-locks`, sinon `~/.local/state/hermes/gateway-locks`
(gateway/status.py:321-337). Hermes dit lui-même que lire ce jeton est un indice, et non une
preuve, d'être le même utilisateur du système (« evidence of, not proof of, same-OS-user
authority », host_rendezvous.py:441-448) : un worker, même utilisateur, le lit.

Un nom littéral ne suffit pas à le reconnaître : `~/.local/state/hermes/*/*.token` ne nomme
ni `gateway-locks` ni `host-desktop-serve`. Un chemin le désigne donc s'il est, une fois `~`
développé et son glob déployé sur le vrai disque (comme bash, fichiers cachés exclus d'un
`*`), ce dossier ou ce qui est dessous, ou un dossier qui le contient strictement sous la
maison (`~/.local/state` : une lecture récursive y atteint le jeton). Les chemins se comparent
sur le volume réel, liens résolus (V2, `empire_harnais.chemins`). La maison elle-même, ou plus
haut, n'est pas refusée comme chemin : `ls ~` est ordinaire. Mais ses dossiers cachés ne sont
pas lus que nommés : une lecture récursive lancée de la maison ou plus haut y entre et lit le
jeton (`grep -r`, `rg --hidden`, `-uu` ou un `--glob` qui les désigne, `find -exec`, et
`search_files` avec `file_glob`). Corrigé à la seconde reprise de W1b, preuve par les vrais
outils sur une fausse maison (`[source privée]`). `fouille` en juge pour
`search_files`, `portes.fouilles` pour le terminal ; tous deux par `atteint`.
"""

from __future__ import annotations

import fnmatch
import glob
import itertools
import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from empire_harnais import chemins

from .rendu import ACCOLADES_MAX as GLOB_MOTIFS_MAX
from .rendu import accolades

DOSSIER_VERROUS = Path("hermes") / "gateway-locks"
GLOB_MAX = 4096  # chemins déployés au plus par motif ; au-delà, le doute refuse
# Ce que publient les hôtes de Hermes : `host-<role>.json` et `.token`, rôles `gateway`, `serve`
# et `desktop-serve` (gateway/host_rendezvous.py:64-72, 217-226).
NOMS_PUBLIES = tuple(
    f"host-{role}.{ext}"
    for role in ("gateway", "serve", "desktop-serve")
    for ext in ("json", "token")
)
SEPARATEURS = re.compile(r"[\s=@,;:]+")
CHEMIN_MAX = 1024


def dossier_verrous(environ: Mapping[str, str]) -> Path:
    """Le dossier des relevés, résolu comme Hermes le résout (gateway/status.py:321-337)."""
    surcharge = environ.get("HERMES_GATEWAY_LOCK_DIR")
    if surcharge:
        return Path(surcharge)
    etat = environ.get("XDG_STATE_HOME") or ""
    if os.path.isabs(etat):
        return Path(etat) / DOSSIER_VERROUS
    return maison(environ) / ".local" / "state" / DOSSIER_VERROUS


def maison(environ: Mapping[str, str]) -> Path:
    return Path(environ.get("HOME") or os.path.expanduser("~"))


def developper_maison(texte: str, environ: Mapping[str, str]) -> str:
    """`~` et `~/…` par la maison de la séance ; `~utilisateur/…` par celle de l'utilisateur
    nommé, comme le shell que Hermes lance pour un outil de fichier
    (tools/file_operations.py:524-533)."""
    if texte == "~" or texte.startswith("~/"):
        return str(maison(environ)) + texte[1:]
    if texte.startswith("~"):
        return os.path.expanduser(texte)
    return texte


def _deployer(chemin: str) -> tuple[list[str], bool]:
    """Les chemins que le glob désigne sur le disque, et vrai s'il en désigne trop."""
    if not glob.has_magic(chemin):
        return [chemin], False
    trouves = list(itertools.islice(glob.iglob(chemin), GLOB_MAX + 1))
    return trouves[:GLOB_MAX], len(trouves) > GLOB_MAX


def _designe(chemin: str, verrous: Path, foyer: Path) -> bool:
    if chemins.sous(chemin, verrous, si_doute=True):
        return True
    ancetre = chemins.sous(verrous, chemin, si_doute=True)
    return (
        ancetre
        and chemins.sous(chemin, foyer, si_doute=True)
        and not chemins.meme(chemin, foyer, si_doute=False)
    )


def vise(
    candidat: str, bases: Iterable[Path], environ: Mapping[str, str]
) -> str | None:
    """Pourquoi `candidat` désigne le dossier des verrous ; None sinon."""
    texte = developper_maison(candidat, environ)
    if not texte or len(texte) > CHEMIN_MAX or "\0" in texte:
        return None
    verrous, foyer = dossier_verrous(environ), maison(environ)
    magique = glob.has_magic(texte)
    if os.path.isabs(texte):
        motifs = [texte]
    else:  # le dossier de base est un nom, pas un motif
        motifs = [
            os.path.join(glob.escape(str(b)) if magique else str(b), texte)
            for b in bases
        ]
    for c in motifs:
        trouves, trop = _deployer(c)
        if trop:
            return f"motif {candidat} trop large pour être jugé ({GLOB_MAX} chemins et plus)"
        if any(_designe(t, verrous, foyer) for t in trouves):
            return f"{candidat} désigne le dossier des verrous de la dorsale, où dort son jeton"
    return None


def candidats(mot: str) -> list[str]:
    """Le mot, et ses morceaux qui peuvent être un chemin (`--fichier=…`, `@…`, `a:b`)."""
    morceaux = [mot] + [m for m in SEPARATEURS.split(mot) if m and m != mot]
    return [m for m in dict.fromkeys(morceaux) if _chemin_possible(m)]


def _chemin_possible(m: str) -> bool:
    return m.startswith(("/", "~", ".")) or "/" in m or glob.has_magic(m)


def parties_du_chemin(chemin: str) -> list[str]:
    """Le chemin, et les chemins que Hermes y fouille quand il n'existe pas : coupé aux
    virgules, sinon aux blancs (`_try_multi_path_search`, tools/file_operations_search.py:
    552-559). Le doute lit les deux coupes."""
    morceaux = [chemin, *(p.strip() for p in chemin.split(",")), *chemin.split()]
    return [m for m in dict.fromkeys(morceaux) if m]


def _absolu(candidat: str, bases: list[Path], environ: Mapping[str, str]) -> Path:
    texte = developper_maison(candidat, environ)
    if os.path.isabs(texte) or not bases:
        return Path(texte)
    return bases[0] / texte


def _noms_des_verrous(verrous: Path) -> list[str]:
    """Les noms des fichiers du dossier des verrous (jamais leur contenu), sinon ceux que la
    dorsale y publie (gateway/host_rendezvous.py:68-73)."""
    try:
        with os.scandir(verrous) as entrees:
            noms = [e.name for e in itertools.islice(entrees, GLOB_MAX)]
    except OSError:
        noms = []
    return noms or list(NOMS_PUBLIES)


def _touche(motifs: list[tuple[str, bool]], nom: str, relatif: str) -> bool:
    """Un motif sans `/` se lit contre le nom, à toute profondeur ; avec `/`, contre le chemin
    relatif à la racine de la recherche (règles de gitignore, que suivent les globs de rg)."""
    return any(
        fnmatch.fnmatchcase((relatif if ancre else nom).casefold(), m)
        for m, ancre in motifs
    )


def _motifs(file_glob: str) -> list[tuple[str, bool]] | None:
    """Les motifs de rg tirés d'un `file_glob` : accolades déployées, `**/` de tête ôté en plus
    (il vaut zéro dossier), casse repliée et `*` qui passe les `/` (le doute élargit) ; chacun
    avec vrai s'il porte un `/`. None si le doute refuse (échappement, trop de motifs)."""
    if "\\" in file_glob:
        return None
    deployes = accolades(file_glob)
    if len(deployes) >= GLOB_MOTIFS_MAX:
        return None
    motifs: list[tuple[str, bool]] = []
    for d in deployes:
        d = d.casefold().replace("[^", "[!")
        sans = re.sub(r"^(\*\*/)+", "", d)
        motifs += [(d.lstrip("/"), "/" in d), (sans.lstrip("/"), "/" in sans)]
    return list(dict.fromkeys(motifs))


def chemin_vers_les_verrous(
    candidat: str, bases: list[Path], environ: Mapping[str, str]
) -> list[str] | None:
    """Les dossiers à traverser depuis `candidat` jusqu'au dossier des verrous, s'il le
    contient strictement ; None sinon (le dossier lui-même : `vise` en juge)."""
    verrous = dossier_verrous(environ)
    parties = chemins.relatif(verrous, _absolu(candidat, bases, environ), si_doute=True)
    return parties or None


def caches(parties: list[str]) -> bool:
    """Vrai si un dossier caché sépare la racine fouillée du dossier des verrous."""
    return any(p.startswith(".") for p in parties)


def noms_des_verrous(environ: Mapping[str, str]) -> list[str]:
    return _noms_des_verrous(dossier_verrous(environ))


def atteint(
    parties: list[str], file_glob: str | None, environ: Mapping[str, str]
) -> bool:
    """Vrai si rg, lancé d'un dossier dont `parties` mène aux verrous, y lit un fichier : aucun
    dossier caché entre eux (rg y descend sans option), ou un glob qui désigne chaque dossier
    caché du chemin et l'un des fichiers des verrous (jeton ou relevé)."""
    rangs = [i for i, p in enumerate(parties) if p.startswith(".")]
    if not rangs:
        return True
    if not file_glob or file_glob.startswith("!"):
        return False  # sans glob, ou une négation seule : les dossiers cachés restent sautés
    motifs = _motifs(file_glob)
    relatif = "/".join(parties)
    return motifs is None or (
        all(_touche(motifs, parties[i], "/".join(parties[: i + 1])) for i in rangs)
        and any(_touche(motifs, n, f"{relatif}/{n}") for n in noms_des_verrous(environ))
    )


def fouille(
    candidat: str, file_glob: str | None, bases: list[Path], environ: Mapping[str, str]
) -> str | None:
    """Pourquoi `search_files` depuis `candidat`, un dossier qui contient le dossier des
    verrous, en rendrait le contenu ; None sinon.

    rg saute les dossiers cachés (tools/file_operations_search.py:614), mais Hermes lui passe
    `file_glob` en `--glob` (1066-1067) : un glob qui désigne un dossier caché le fait entrer
    dedans, et un glob qui désigne aussi un fichier des verrous l'y fait lire. Le doute compare
    chaque motif au nom et au chemin relatif (casse repliée, `*` qui passe les `/`)."""
    parties = chemin_vers_les_verrous(candidat, bases, environ)
    if parties is None or not atteint(parties, file_glob, environ):
        return None
    if not caches(parties):
        return f"search_files depuis {candidat} descend jusqu'au dossier des verrous de la dorsale"
    return (
        f"file_glob {file_glob} fait entrer search_files dans les dossiers cachés jusqu'au "
        "dossier des verrous de la dorsale, où dort son jeton"
    )


def juger_lecture(
    chemin: str,
    file_glob: str | None,
    recherche: bool,
    bases: list[Path],
    environ: Mapping[str, str],
) -> list[str]:
    """`read_file` et `search_files` en worker : chaque chemin lu (`parties_du_chemin`) ne
    désigne pas le dossier des verrous ; une recherche ne l'atteint pas par un glob."""
    for c in parties_du_chemin(chemin):
        raison = vise(c, bases, environ) or (
            fouille(c, file_glob, bases, environ) if recherche else None
        )
        if raison:
            return [raison]
    return []


def juger(
    mots: Iterable[str], bases: Iterable[Path], environ: Mapping[str, str]
) -> list[str]:
    bases = list(dict.fromkeys(bases))
    manques: list[str] = []
    for mot in dict.fromkeys(mots):
        for c in candidats(mot):
            raison = vise(c, bases, environ)
            if raison:
                manques.append(raison)
                break
    return manques
