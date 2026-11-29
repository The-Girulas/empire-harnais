"""Les montages de V2-12 : une vraie base SQLite en WAL, l'espion des ouvertures, les empreintes.

Spécification : `[source privée]` de la campagne. Ce fichier ne porte aucun
test ; `tests/routines/test_v2_12_tableau.py` le charge par son chemin.

La base se bâtit dans un atelier, puis sa base et son `-wal` sont recopiés à leur lieu, dans
trois états : `sans_shm` (le `-wal` seul, comme une copie d'une base vivante sans son `-shm`),
`shm_perime` (un `-shm` pris avant la dernière écriture), `ecrivain_ouvert` (la connexion qui
écrit reste ouverte sur la base, comme Hermes la tient). La dernière ligne n'est que dans le
`-wal` : une lecture qui la voit a bien lu le `-wal`.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import sqlite3
import sys
import urllib.parse
from pathlib import Path

import pytest

CAS_WAL = ("sans_shm", "shm_perime", "ecrivain_ouvert")
PLAFOND_DEFAUT = 67108864
CLE_PLAFOND = "bases.copie.plafond_octets"
CLE_CLONAGE = "bases.copie.clonage"


def voisin(base: Path, suffixe: str) -> Path:
    return base.with_name(base.name + suffixe)


def base_wal(
    cible: Path,
    atelier: Path,
    cas: str,
    schema: str,
    lignes: list[tuple[str, tuple]],
) -> sqlite3.Connection | None:
    """Bâtit la base en WAL à `cible`. Toutes les lignes sauf la dernière sont écrites, le `-shm`
    est pris, puis la dernière est écrite. Rend la connexion qui écrit pour `ecrivain_ouvert`
    (à fermer par l'appelant), sinon None."""
    assert cas in CAS_WAL
    cible.parent.mkdir(parents=True, exist_ok=True)
    lieu = cible if cas == "ecrivain_ouvert" else atelier / cible.name
    lieu.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(lieu)
    con.executescript(schema)
    con.commit()
    assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    con.execute("PRAGMA wal_autocheckpoint=0")
    for requete, valeurs in lignes[:-1]:
        con.execute(requete, valeurs)
    con.commit()
    shm_ancien = voisin(lieu, "-shm").read_bytes()
    con.execute(*lignes[-1])
    con.commit()
    if cas == "ecrivain_ouvert":
        return con
    shutil.copyfile(lieu, cible)
    shutil.copyfile(voisin(lieu, "-wal"), voisin(cible, "-wal"))
    if cas == "shm_perime":
        voisin(cible, "-shm").write_bytes(shm_ancien)
    con.close()
    assert voisin(cible, "-wal").stat().st_size > 0
    assert voisin(cible, "-shm").exists() == (cas == "shm_perime")
    return None


def base_simple(cible: Path, schema: str, lignes: list[tuple[str, tuple]]) -> None:
    """Une base sans WAL (journal ordinaire), pour les essais de taille."""
    cible.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(cible)
    try:
        con.executescript(schema)
        for requete, valeurs in lignes:
            con.execute(requete, valeurs)
        con.commit()
    finally:
        con.close()


def taille_totale(base: Path) -> int:
    """La base plus ses `-wal` et `-journal` présents, par stat."""
    total = base.stat().st_size
    for suffixe in ("-wal", "-journal"):
        if voisin(base, suffixe).is_file():
            total += voisin(base, suffixe).stat().st_size
    return total


def empreintes(dossier: Path) -> dict[str, tuple[int, str, int]]:
    """Pour chaque fichier du dossier : taille, SHA-256, date de modification en ns."""
    rendu = {}
    for p in sorted(dossier.iterdir()):
        if p.is_file():
            s = p.stat()
            rendu[p.name] = (
                s.st_size,
                hashlib.sha256(p.read_bytes()).hexdigest(),
                s.st_mtime_ns,
            )
    return rendu


class Espion:
    """Remplace `sqlite3.connect` : chaque ouverture est notée (chemin, requête de l'adresse,
    fichiers voisins au moment de l'ouverture), puis faite pour de vrai."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.ouvertures: list[tuple[Path, str, list[str]]] = []
        vrai = sqlite3.connect

        def connect(base, *args, **kwargs):
            texte = os.fspath(base) if not isinstance(base, str) else base
            if texte.startswith("file:"):
                adresse = urllib.parse.urlparse(texte)
                chemin = Path(urllib.parse.unquote(adresse.path))
                requete = adresse.query
            else:
                chemin, requete = Path(texte), ""
            dossier = chemin.parent
            voisins = (
                sorted(p.name for p in dossier.iterdir()) if dossier.is_dir() else []
            )
            self.ouvertures.append((chemin, requete, voisins))
            return vrai(base, *args, **kwargs)

        monkeypatch.setattr(sqlite3, "connect", connect)


def verifier_ouvertures(espion: Espion, hermes: Path, prive: Path) -> None:
    """V212-1 et V212-2 : chaque ouverture vise une copie, dans un sous-dossier neuf du dossier
    temporaire, hors de `chemins.hermes`, en `mode=ro`, sans `-shm` à côté."""
    assert espion.ouvertures, "aucune ouverture de base notée"
    racine_hermes, racine_prive = hermes.resolve(), prive.resolve()
    for chemin, requete, voisins in espion.ouvertures:
        reel = chemin.resolve()
        assert not reel.is_relative_to(racine_hermes), (
            f"base ouverte sous chemins.hermes : {reel}"
        )
        assert reel.is_relative_to(racine_prive), (
            f"base ouverte hors du dossier temporaire : {reel}"
        )
        assert reel.parent != racine_prive, (
            "la copie doit vivre dans un sous-dossier neuf"
        )
        assert "mode=ro" in requete.split("&"), f"adresse sans mode=ro : {requete!r}"
        assert not [n for n in voisins if n.endswith("-shm")], (
            f"un -shm est à côté de la copie : {voisins}"
        )


def dossier_prive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Le dossier temporaire du système, détourné vers un dossier de l'essai."""
    prive = tmp_path / "tmp-prive"
    prive.mkdir(parents=True, exist_ok=True)
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(prive))
    return prive


def clonage_possible(source_dossier: Path, cible_dossier: Path) -> bool:
    """Vrai si `clonefile` (macOS) clone un fichier du premier dossier vers le second."""
    if sys.platform != "darwin":
        return False
    try:
        fonction = ctypes.CDLL("libc.dylib", use_errno=True).clonefile
    except (OSError, AttributeError):
        return False
    source = source_dossier / "sonde-clone-a"
    cible = cible_dossier / "sonde-clone-b"
    source.write_bytes(b"sonde")
    try:
        return fonction(os.fsencode(source), os.fsencode(cible), 0) == 0
    finally:
        source.unlink(missing_ok=True)
        cible.unlink(missing_ok=True)


def avec_copie(plafond=None, clonage=None) -> dict:
    """Le dessus de réglages qui porte les clés de V2-12 (une clé à None est omise)."""
    copie = {}
    if plafond is not None:
        copie["plafond_octets"] = plafond
    if clonage is not None:
        copie["clonage"] = clonage
    return {"bases": {"copie": copie}}
