"""La garde de la suite : aucun test n'écrit dans les dossiers réels de l'Empire (S1).

Pendant la vague 2, des tests ont écrit 14 lignes dans le vrai flux (`~/empire/Bibliotheque/Flux`) :
des réglages illisibles, donc les chemins par défaut. La garde relève l'état des dossiers réels
de l'Empire au début de la session, avant même la collecte, puis à sa toute fin, une fois chaque
montage démonté : `~/empire/Bibliotheque` sans son `.git` (tenu par le pilote) et `~/.config/empire` (le
lieu par défaut d'`empire.yaml`, docs/INTERFACES.md, § 2, règle 3). Tout fichier ou dossier
créé, modifié ou supprimé fait échouer la session, nommé.

Elle ne lit aucun contenu : noms, types, tailles et dates (`os.lstat`), rien d'autre.
Le dossier personnel se lit une fois, au début (`Path.home()`, donc `$HOME`) : les tests qui
redirigent HOME pour eux-mêmes (monkeypatch) ne déplacent pas la garde.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable
from pathlib import Path

import pytest

Empreinte = tuple
Etat = dict[str, Empreinte]

_AVANT = pytest.StashKey[tuple[tuple[Path, ...], Etat]]()
_ECARTS = pytest.StashKey[list[str]]()


def dossiers_surveilles(maison: Path) -> tuple[Path, ...]:
    """Les dossiers réels de l'Empire sous ce dossier personnel."""
    return (maison / "Empire" / "Bibliotheque", maison / ".config" / "empire")


def _empreinte(chemin: str) -> Empreinte | None:
    """Type, taille, dates et inode d'une entrée, par `lstat` ; None si elle vient de partir.
    Un dossier compte par sa date : elle bouge quand une entrée y est créée, retirée ou
    renommée, même si elle est partie avant la fin (un test qui efface sa trace)."""
    try:
        st = os.lstat(chemin)
    except FileNotFoundError:
        return None
    if stat.S_ISDIR(st.st_mode):
        return ("dossier", st.st_mtime_ns)
    genre = "lien" if stat.S_ISLNK(st.st_mode) else "fichier"
    return (genre, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)


def _parcourir(racine: Path, etat: Etat) -> None:
    """Ajoute à `etat` chaque entrée sous `racine`, sans son `.git` ; un dossier illisible est
    noté comme tel, jamais sauté en silence."""

    def illisible(erreur: OSError) -> None:
        etat[str(erreur.filename)] = ("illisible", erreur.errno)

    for dossier, sous, fichiers in os.walk(racine, onerror=illisible):
        if Path(dossier) == racine:
            sous[:] = [nom for nom in sous if nom != ".git"]
        for nom in (*sous, *fichiers):
            chemin = os.path.join(dossier, nom)
            empreinte = _empreinte(chemin)
            if empreinte is not None:
                etat[chemin] = empreinte


def releve(dossiers: Iterable[Path]) -> Etat:
    """L'état de `dossiers` (chemin vers empreinte) ; un dossier absent ne donne rien."""
    etat: Etat = {}
    for racine in map(Path, dossiers):
        empreinte = _empreinte(str(racine))
        if empreinte is None:
            continue
        etat[str(racine)] = empreinte
        if empreinte[0] == "dossier":
            _parcourir(racine, etat)
    return etat


def _montrer(chemin: str, empreinte: Empreinte) -> str:
    return chemin + "/" if empreinte[0] == "dossier" else chemin


def _detail(avant: Empreinte, apres: Empreinte) -> str:
    if avant[0] != apres[0]:
        return f" ({avant[0]} → {apres[0]})"
    if avant[0] == "dossier":
        return " (une entrée y a été créée ou retirée)"
    if avant[0] in ("fichier", "lien") and avant[1] != apres[1]:
        return f" (taille {avant[1]} → {apres[1]} octets)"
    return ""


def _explique(chemin: str, nommes: list[str]) -> bool:
    """Vrai si un dossier dont seule la date a bougé contient une entrée déjà nommée."""
    return any(autre.startswith(chemin + os.sep) for autre in nommes)


def comparer(avant: Etat, apres: Etat) -> list[str]:
    """Une ligne par entrée créée, modifiée ou supprimée, dans l'ordre des chemins. La date
    d'un dossier n'est nommée que si aucune entrée qu'il contient ne l'explique déjà."""
    changes = [
        c for c in sorted(avant.keys() | apres.keys()) if avant.get(c) != apres.get(c)
    ]
    dates_seules = {
        c
        for c in changes
        if avant.get(c) and apres.get(c) and avant[c][0] == apres[c][0] == "dossier"
    }
    nommes = [c for c in changes if c not in dates_seules]
    lignes = []
    for chemin in changes:
        a, b = avant.get(chemin), apres.get(chemin)
        if a is None:
            lignes.append(f"créé : {_montrer(chemin, b)}")
        elif b is None:
            lignes.append(f"supprimé : {_montrer(chemin, a)}")
        elif chemin not in dates_seules or not _explique(chemin, nommes):
            lignes.append(f"modifié : {_montrer(chemin, b)}{_detail(a, b)}")
    return lignes


# ---------------------------------------------------------------- les crochets de pytest


def pytest_configure(config: pytest.Config) -> None:
    """Le relevé d'avant, une fois par session, avant la collecte (crochet historique : il
    part aussi pour un conftest chargé tard)."""
    if _AVANT not in config.stash:
        dossiers = dossiers_surveilles(Path.home())
        config.stash[_AVANT] = (dossiers, releve(dossiers))


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Le relevé d'après, tout démonté : un écart fait échouer une session qui passait."""
    dossiers, avant = session.config.stash[_AVANT]
    ecarts = comparer(avant, releve(dossiers))
    session.config.stash[_ECARTS] = ecarts
    if ecarts and session.exitstatus in (
        pytest.ExitCode.OK,
        pytest.ExitCode.NO_TESTS_COLLECTED,
    ):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(
    terminalreporter, exitstatus, config: pytest.Config
) -> None:
    """Les écarts, nommés un par ligne, juste avant le bilan."""
    ecarts = config.stash.get(_ECARTS, [])
    if not ecarts:
        return
    terminalreporter.section(
        "la garde de la suite : la session échoue", sep="=", red=True, bold=True
    )
    terminalreporter.line(
        "Des dossiers réels de l'Empire ont bougé pendant la session : un test a écrit "
        "hors de son dossier temporaire (tests/conftest.py, S1).",
        red=True,
    )
    for ligne in ecarts:
        terminalreporter.line(f"  {ligne}", red=True)
