"""La lecture et l'écriture ancrées du carnet (EX-234 : un statut réécrit d'un seul tenant).

Un fichier JSON par carte. `ecrire` remplace le fichier entier (temporaire du même dossier,
puis remplacement), refuse une version périmée par l'empreinte lue, et garde les journaux en
ajout seul : une entrée passée ne se retire, ne change et ne se déplace pas. Un fait ne
disparaît pas, son énoncé ne change pas, un fait vérifié ne redevient pas rapporté.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.ecrire import ecrire as ecrire_flux

from . import reglages as R
from .forme import JOURNAUX, controler


class CarnetRefuse(ValueError):
    """Carnet refusé : la liste des raisons, une par manque."""

    def __init__(self, raisons: list[str]):
        self.raisons = list(raisons)
        super().__init__("carnet refusé : " + " ; ".join(self.raisons))


class VersionPerimee(CarnetRefuse):
    """Le fichier en place n'est pas la version que l'appelant a lue."""


def empreinte(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def lire(chemin: str | os.PathLike) -> tuple[dict[str, Any], str]:
    """Le carnet et l'empreinte SHA-256 des octets du fichier."""
    octets = Path(chemin).read_bytes()
    try:
        carnet = json.loads(octets.decode("utf-8"))
    except ValueError as e:
        raise CarnetRefuse([f"{Path(chemin).name} : JSON illisible ({e})"]) from e
    return carnet, empreinte(octets)


def chemin_carnet(carte: str, reglages: dict[str, Any] | None) -> Path:
    """`<carnet.dossier>/<carte>.json`, sinon `<chemins.empire>/Carnets/<carte>.json`."""
    if not isinstance(carte, str) or not IDENTIFIANT.fullmatch(carte):
        raise CarnetRefuse(
            ["carte : un identifiant court sans espace ni barre est attendu"]
        )
    dossier = R.lire(reglages, "carnet.dossier")
    if dossier:
        return Path(os.path.expanduser(str(dossier))) / f"{carte}.json"
    return rg.dossier_empire(reglages or {}) / "Carnets" / f"{carte}.json"


@contextmanager
def _verrou(dossier: Path) -> Iterator[None]:
    """Verrou exclusif entre processus sur le dossier ; relâché à la fermeture."""
    fd = os.open(dossier, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _remplacer(cible: Path, octets: bytes) -> None:
    droits = stat.S_IMODE(cible.stat().st_mode) if cible.exists() else 0o644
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


def _version(cible: Path, empreinte_lue: str | None) -> bytes | None:
    """Les octets en place ; lève VersionPerimee si l'empreinte lue n'est pas la leur."""
    en_place = cible.read_bytes() if cible.exists() else None
    if empreinte_lue is None and en_place is not None:
        raise VersionPerimee([f"{cible.name} : existe déjà, une empreinte est requise"])
    if empreinte_lue is not None and en_place is None:
        raise VersionPerimee(
            [f"{cible.name} : absent, une empreinte ne s'applique pas"]
        )
    if en_place is not None and empreinte(en_place) != empreinte_lue:
        raise VersionPerimee(
            [f"{cible.name} : la version en place n'est pas celle qui a été lue"]
        )
    return en_place


def _ajout_seul(ancien: Any, nouveau: dict[str, Any]) -> list[str]:
    """Les raisons si `nouveau` retire, change ou réordonne ce que `ancien` a écrit."""
    if not isinstance(ancien, dict):
        return ["version en place : un objet est attendu"]
    raisons: list[str] = []
    for nom in JOURNAUX:
        avant, apres = ancien.get(nom), nouveau.get(nom)
        if (
            isinstance(avant, list)
            and isinstance(apres, list)
            and apres[: len(avant)] != avant
        ):
            raisons.append(
                f"{nom} : une entrée passée est retirée, changée ou déplacée"
            )
    anciens = [f for f in ancien.get("faits") or [] if isinstance(f, dict)]
    actuels = {f.get("id"): f for f in nouveau.get("faits", []) if isinstance(f, dict)}
    for fait in anciens:
        ident, courant = fait.get("id"), actuels.get(fait.get("id"))
        if courant is None:
            raisons.append(f"faits[{ident}] : un fait ne disparaît pas")
        elif courant.get("enonce") != fait.get("enonce"):
            raisons.append(f"faits[{ident}].enonce : l'énoncé d'un fait ne change pas")
        elif fait.get("marque") == "verifie" and courant.get("marque") != "verifie":
            raisons.append(
                f"faits[{ident}].marque : un fait vérifié ne redevient pas rapporté"
            )
    return raisons


def _ancien(en_place: bytes | None) -> Any:
    if en_place is None:
        return None
    try:
        return json.loads(en_place.decode("utf-8"))
    except ValueError:
        return "illisible"


def _flux(reglages: dict[str, Any] | None, evenement: dict[str, Any]) -> None:
    """Un événement au flux, sans texte du carnet ; une panne du flux ne change rien."""
    if not R.lire(reglages, "carnet.flux"):
        return
    try:
        ecrire_flux({**evenement, "source": "carnet"}, reglages)
    except Exception:  # frontière : le flux ne doit jamais défaire une écriture
        pass


def _refus(
    reglages: dict[str, Any] | None, carnet: Any, erreur: CarnetRefuse
) -> CarnetRefuse:
    evenement: dict[str, Any] = {"type": "carnet_refuse"}
    carte = carnet.get("carte") if isinstance(carnet, dict) else None
    if isinstance(carte, str) and IDENTIFIANT.fullmatch(carte):
        evenement["carte"] = carte
    _flux(reglages, evenement)
    return erreur


def _verifier(cible: Path, carnet: Any, en_place: bytes | None, reglages) -> None:
    raisons: list[str] = []
    if not isinstance(carnet, dict) or carnet.get("carte") != cible.name.removesuffix(
        ".json"
    ):
        raisons.append("carte : doit être le nom du fichier sans .json")
    raisons += controler(carnet, base=cible.parent, reglages=reglages)
    if not raisons and en_place is not None:
        raisons += _ajout_seul(_ancien(en_place), carnet)
    if raisons:
        raise CarnetRefuse(raisons)


def ecrire(
    chemin: str | os.PathLike,
    carnet: dict[str, Any],
    empreinte_lue: str | None,
    *,
    reglages: dict[str, Any] | None = None,
) -> str:
    """Remplace le fichier entier ; rend l'empreinte de la version écrite."""
    cible = Path(chemin)
    try:
        if cible.parent.is_dir():
            with _verrou(cible.parent):
                return _ecrire_verrouille(cible, carnet, empreinte_lue, reglages)
        return _ecrire_verrouille(cible, carnet, empreinte_lue, reglages)
    except CarnetRefuse as e:
        raise _refus(reglages, carnet, e)


def _ecrire_verrouille(cible: Path, carnet, empreinte_lue, reglages) -> str:
    en_place = _version(cible, empreinte_lue)
    _verifier(cible, carnet, en_place, reglages)
    cible.parent.mkdir(exist_ok=True)
    octets = (json.dumps(carnet, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    _remplacer(cible, octets)
    statut = carnet["statut"]
    _flux(
        reglages,
        {
            "type": "carnet_ecrit",
            "carte": carnet["carte"],
            "statut": statut["etat"],
            "etape": statut["etape"],
        },
    )
    return empreinte(octets)
