"""La boucle de liens aux zones et au registre du lecteur.

`lecteur` (`src/empire_harnais/citations/sources.py`) résout les zones et le registre comme
`resoudre`, par `os.path.realpath`. Une boucle de liens à cet endroit rend une source
illisible, jamais `RuntimeError`, sous Python 3.11 comme sous 3.14.

La cause : sous Python 3.11 et 3.12, `Path.resolve()` lève `RuntimeError` sur une boucle de
liens ; depuis 3.13, il passe par `os.path.realpath` et rend le chemin. `resoudre` le fait
déjà sous chaque version (le cas « une boucle de liens » de `test_soldat.py`) ; ces essais
jouent la même boucle là où `lecteur` résout ses zones et son registre.

Trois montages, chacun avec une zone ordinaire liée par un lien symbolique :
- une zone en boucle : la zone est l'un de deux liens qui se visent l'un l'autre ;
- une zone sous une boucle : un dossier parent de la zone est en boucle ;
- un registre en boucle : le chemin du registre donné au lecteur est en boucle.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.citations import sources

from .montage import (
    CHAUDIERE,
    CITATION_ENTRETIEN,
    ecrire,
    fait,
    raisons,
    registre,
    verifier,
)

CAS = ("une zone en boucle", "une zone sous une boucle", "un registre en boucle")
CAS_DES_ZONES = CAS[:2]


def _boucle(dossier: Path, nom: str) -> Path:
    """Deux liens qui se visent l'un l'autre : `<nom>` et `<nom>-retour`. Rend `<nom>`."""
    aller, retour = dossier / nom, dossier / f"{nom}-retour"
    os.symlink(retour, aller)
    os.symlink(aller, retour)
    return aller


def _montage(dossier: Path, cas: str) -> tuple[Path, list[Path]]:
    """(le registre donné au lecteur, les zones) d'un cas. Le dossier porte aussi une source
    lisible (`sources/chaudiere.md`) et une source en boucle (`sources/boucle.md`)."""
    ecrire(dossier / "sources" / "chaudiere.md", CHAUDIERE)
    _boucle(dossier / "sources", "boucle.md")
    ecrire(dossier / "Prive" / "note.md", CHAUDIERE)
    os.symlink(dossier / "Prive", dossier / "lien-personnel")
    zones = [dossier / "lien-personnel"]
    reg = registre(
        dossier / "faits.md",
        [
            fait("lisible", "sources/chaudiere.md", CITATION_ENTRETIEN),
            fait("boucle", "sources/boucle.md", CITATION_ENTRETIEN),
        ],
    )
    if cas == "une zone en boucle":
        zones.append(_boucle(dossier, "zone-hermes"))
    elif cas == "une zone sous une boucle":
        zones.append(_boucle(dossier, "parent-en-boucle") / "Banc-secret")
    else:
        reg = _boucle(dossier, "registre-en-boucle.md")
    return reg, zones


def _lecteur(dossier: Path, cas: str) -> tuple[sources.Lecteur, Path, list[Path]]:
    reg, zones = _montage(dossier, cas)
    try:
        juge = sources.lecteur(reg, dossier, zones)
    except RuntimeError as erreur:
        pytest.fail(f"lecteur lève RuntimeError ({cas}) : {erreur}")
    return juge, reg, zones


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    return Path(os.path.realpath(tmp_path))


@pytest.mark.parametrize("cas", CAS)
def test_le_lecteur_resout_zones_et_registre_comme_resoudre(dossier, cas):
    juge, reg, zones = _lecteur(dossier, cas)
    assert juge.zones == tuple(sources.resoudre(z, dossier) for z in zones)
    assert juge.registre == sources.resoudre(reg, dossier)
    assert juge.zones[0] == dossier / "Prive"


@pytest.mark.parametrize("cas", CAS)
def test_une_boucle_au_lecteur_rend_la_source_illisible(dossier, cas):
    juge, _, _ = _lecteur(dossier, cas)
    try:
        boucle = juge.juger("sources/boucle.md")
        lisible = juge.juger("sources/chaudiere.md")
    except RuntimeError as erreur:
        pytest.fail(f"juger lève RuntimeError ({cas}) : {erreur}")
    assert boucle == ("source_illisible", "")
    assert lisible[0] is None
    assert juge.juger("lien-personnel/note.md")[0] == "source_interdite"


@pytest.mark.parametrize("cas", CAS_DES_ZONES)
def test_verifier_rend_la_source_illisible_sans_lever(dossier, cas):
    reg, zones = _montage(dossier, cas)
    try:
        rapport = verifier(reg, racine=str(dossier), interdits=[str(z) for z in zones])
    except RuntimeError as erreur:
        pytest.fail(f"verifier lève RuntimeError ({cas}) : {erreur}")
    assert raisons(rapport) == {"lisible": [], "boucle": ["source_illisible"]}
