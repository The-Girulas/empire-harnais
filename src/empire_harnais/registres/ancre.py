"""L'écriture ancrée (EX-088, R63) et le rédacteur unique à l'écriture (EX-032).

`lire(chemin)` rend le contenu et l'empreinte de la version lue : le SHA-256 des octets du
fichier entier (docs/INTERFACES.md, § 5). `ecrire(chemin, contenu, empreinte_lue, auteur)`
écrit seulement si le fichier n'a pas changé depuis cette lecture et si l'auteur est le
rédacteur déclaré dans l'en-tête du fichier en place ; sinon l'écriture est refusée et
l'agent relit. La comparaison et le remplacement se font sous un verrou entre processus
(`flock` sur le dossier), et le remplacement est atomique (fichier temporaire du même
dossier, `fsync`, `os.replace`) : un lecteur voit l'ancienne version ou la nouvelle, jamais
un mélange.

Ce que Hermes v0.22.5 fait déjà, et ce qu'il ne fait pas : son outil `write_file` refuse
d'écraser un fichier que la tâche n'a pas lu en entier ou qui a changé depuis (date de
modification, registre en mémoire du processus ; tools/file_tools_write_guards.py:557-596),
mais `patch` ne fait qu'avertir (tools/file_tools.py:991, 1015-1016), le verrou est un
verrou de fil d'un seul processus (tools/file_state.py:77-95) et rien n'y déclare de
rédacteur. Ce module ajoute l'empreinte du contenu, le verrou entre processus et le
rédacteur unique.
"""

from __future__ import annotations

import errno
import fcntl
import hashlib
import os
import re
import stat
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import reglages as R
from .probleme import controle_ecriture
from .redacteur import EnteteIllisible, extraire_entete, manques_auteur, manques_entete

EMPREINTE = re.compile(r"^[0-9a-f]{64}$")
PAS_D_ATTENTE_S = 0.01


class EcritureRefusee(Exception):
    """Une écriture refusée ; `motifs` porte une ligne par raison."""

    genre = "refus"

    def __init__(self, motifs: list[str]):
        self.motifs = list(motifs)
        super().__init__("\n".join(self.motifs))


class AuteurRefuse(EcritureRefusee):
    """L'auteur n'est pas le rédacteur déclaré : relire n'y changerait rien."""

    genre = "auteur"


class EnteteInvalide(EcritureRefusee):
    """L'en-tête du fichier en place ou du nouveau contenu ne déclare pas son rédacteur."""

    genre = "entete"


class VersionPerimee(EcritureRefusee):
    """Le fichier a changé depuis la lecture : relire, puis réécrire sur la version actuelle."""

    genre = "version"

    def __init__(self, motifs: list[str], actuelle: str | None):
        self.actuelle = actuelle
        super().__init__(motifs)


class VerrouOccupe(EcritureRefusee):
    """Le verrou d'écriture du dossier n'a pas été obtenu à temps."""

    genre = "verrou"


class FicheRefusee(EcritureRefusee):
    """Le nouveau contenu ferme ou corrige une fiche de problème hors des règles, ou ajoute
    ou modifie une leçon hors des règles du registre des leçons (docs/lecons.md)."""

    genre = "fiche"


@dataclass(frozen=True)
class Ecrit:
    """Le résultat d'une écriture : la version remplacée et la nouvelle."""

    chemin: Path
    avant: str | None
    apres: str
    auteur: str

    @property
    def change(self) -> bool:
        return self.avant != self.apres


def empreinte(octets: bytes) -> str:
    """L'empreinte d'une version : SHA-256 des octets du fichier entier, en hexadécimal."""
    return hashlib.sha256(octets).hexdigest()


def lire(chemin: str | os.PathLike) -> tuple[str, str]:
    """(contenu, empreinte) de la version actuelle du fichier."""
    octets = Path(chemin).expanduser().read_bytes()
    return octets.decode("utf-8"), empreinte(octets)


@contextmanager
def verrou(dossier: str | os.PathLike, attente_s: float) -> Iterator[int]:
    """Verrou exclusif entre processus sur le dossier ; rend son descripteur (pour `fsync`)."""
    fd = os.open(dossier, os.O_RDONLY)
    try:
        limite = time.monotonic() + max(0.0, float(attente_s))
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as e:
                if e.errno not in (errno.EWOULDBLOCK, errno.EAGAIN):
                    raise
                if time.monotonic() >= limite:
                    raise VerrouOccupe(
                        [
                            f"verrou occupé : {dossier} (attente de {attente_s} s dépassée)"
                        ]
                    ) from None
                time.sleep(PAS_D_ATTENTE_S)
        yield fd
    finally:
        os.close(fd)  # fermer le descripteur relâche le verrou


def _droits(cible: Path, dossier: Path) -> int:
    """Les droits du fichier en place ; pour un fichier neuf, privé si le dossier l'est."""
    if cible.exists():
        return stat.S_IMODE(cible.stat().st_mode)
    return 0o600 if stat.S_IMODE(dossier.stat().st_mode) & 0o077 == 0 else 0o644


def _remplacer(cible: Path, octets: bytes, fd_dossier: int) -> None:
    """Remplacement atomique : temporaire du même dossier, fsync, os.replace, fsync du dossier."""
    droits = _droits(cible, cible.parent)
    fd, temporaire = tempfile.mkstemp(
        dir=cible.parent, prefix=f".{cible.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(octets)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporaire, droits)
        os.replace(temporaire, cible)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise
    try:
        os.fsync(fd_dossier)
    except OSError:
        pass  # le nom est en place ; la durabilité du dossier est au mieux


def _entete_sure(contenu: str, ou: str) -> tuple[dict | None, list[str]]:
    try:
        return extraire_entete(contenu), []
    except EnteteIllisible as e:
        return None, [f"{ou} : {e}"]


def _redacteur_declare(
    actuel: str | None, nouvelle: dict | None, refus: list[str]
) -> str:
    """Le rédacteur qui fait foi : celui du fichier en place, sinon celui du contenu neuf."""
    if actuel is None:
        if refus:
            raise EnteteInvalide(refus)
        redacteur = (nouvelle or {}).get("redacteur")
        if not redacteur:
            raise EnteteInvalide(
                ["nouveau contenu : aucun rédacteur déclaré dans l'en-tête YAML"]
            )
        return redacteur
    entete, illisible = _entete_sure(actuel, "fichier en place")
    if illisible:
        raise EnteteInvalide(illisible)
    if entete is None or not entete.get("redacteur"):
        raise EnteteInvalide(
            [
                "fichier en place : aucun rédacteur déclaré ; l'en-tête se répare à la main"
            ]
        )
    return entete["redacteur"]


def _controle_auteur(
    actuel: str | None, nouvelle: dict | None, refus: list[str], auteur: str
) -> None:
    """EX-032 : seul le rédacteur déclaré écrit ; ce refus prime, relire n'y changerait rien."""
    redacteur = _redacteur_declare(actuel, nouvelle, refus)
    motifs = manques_auteur({"redacteur": redacteur}, auteur)
    if motifs:
        raise AuteurRefuse(motifs)


def _controle_entete(
    actuel: str | None, nouvelle: dict | None, reglages: dict | None
) -> None:
    motifs = [f"nouveau contenu : {m}" for m in manques_entete(nouvelle, reglages)]
    ancienne = extraire_entete(actuel) if actuel is not None else None
    for cle in ("registre", "redacteur"):
        if ancienne and nouvelle and ancienne.get(cle) != nouvelle.get(cle):
            motifs.append(
                f"{cle} : « {ancienne.get(cle)} » ne change pas par une écriture ancrée "
                f"(reçu : « {nouvelle.get(cle)} ») ; ce changement se fait à la main"
            )
    if motifs:
        raise EnteteInvalide(motifs)


def _controle_version(actuelle: str | None, empreinte_lue: str | None) -> None:
    if empreinte_lue is None and actuelle is not None:
        raise VersionPerimee(
            [
                f"version périmée : le fichier existe déjà (empreinte {actuelle}) ; relis-le"
            ],
            actuelle,
        )
    if empreinte_lue is not None and actuelle != empreinte_lue:
        etat = (
            f"empreinte actuelle {actuelle}" if actuelle else "le fichier n'existe plus"
        )
        raise VersionPerimee(
            [f"version périmée : lue {empreinte_lue}, {etat} ; relis, puis réécris"],
            actuelle,
        )


def _valider_arguments(contenu: str, empreinte_lue: str | None, auteur: str) -> None:
    if not isinstance(contenu, str):
        raise TypeError("contenu : du texte attendu")
    if empreinte_lue is not None and not EMPREINTE.match(str(empreinte_lue)):
        raise ValueError(
            f"empreinte_lue : 64 caractères hexadécimaux attendus (reçu : {empreinte_lue!r})"
        )
    if not isinstance(auteur, str) or not auteur.strip():
        raise ValueError("auteur : un nom de profil attendu")


def ecrire(
    chemin: str | os.PathLike,
    contenu: str,
    empreinte_lue: str | None,
    auteur: str,
    *,
    reglages: dict | None = None,
) -> Ecrit:
    """Écrit `contenu` si la version lue est toujours la version en place et si `auteur` est
    le rédacteur déclaré. `empreinte_lue=None` crée un fichier qui ne doit pas exister.

    Refus (dans cet ordre) : `AuteurRefuse`, `EnteteInvalide`, `VersionPerimee` (porte
    l'empreinte actuelle), `FicheRefusee` ; `VerrouOccupe` si le verrou ne vient pas.
    """
    _valider_arguments(contenu, empreinte_lue, auteur)
    if reglages is None:
        reglages = R.charger()
    cible = Path(os.path.realpath(Path(chemin).expanduser()))
    if not cible.parent.is_dir():
        raise EcritureRefusee([f"dossier absent : {cible.parent}"])
    octets = contenu.encode("utf-8")
    nouvelle, refus = _entete_sure(contenu, "nouveau contenu")
    with verrou(cible.parent, R.lire(reglages, "registres.verrou_attente_s")) as fd:
        actuel_octets = cible.read_bytes() if cible.exists() else None
        actuel = actuel_octets.decode("utf-8") if actuel_octets is not None else None
        actuelle = empreinte(actuel_octets) if actuel_octets is not None else None
        _controle_auteur(actuel, nouvelle, refus, auteur)
        if refus:
            raise EnteteInvalide(refus)
        _controle_entete(actuel, nouvelle, reglages)
        _controle_version(actuelle, empreinte_lue)
        _controle_fiches(actuel, contenu, nouvelle, reglages)
        if actuel_octets != octets:
            _remplacer(cible, octets, fd)
    return Ecrit(cible, actuelle, empreinte(octets), auteur)


def _controle_fiches(
    actuel: str | None, contenu: str, nouvelle: dict | None, reglages
) -> None:
    # Import tardif : le module des leçons lit les entrées et l'en-tête de ce paquet.
    from empire_harnais.lecons import controle_ecriture as controle_lecons

    motifs = controle_ecriture(actuel, contenu, nouvelle or {}, reglages)
    motifs += controle_lecons(actuel, contenu, nouvelle or {}, reglages)
    if motifs:
        raise FicheRefusee(motifs)
