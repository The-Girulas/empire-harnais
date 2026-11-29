"""Les essais du soldat de C5, en plus des tests d'acceptation de l'auteur.

Ils portent sur ce que la spécification laisse au code : la casse d'un disque insensible, le
lien dur, le tube nommé, la lecture unique d'une source, l'en-tête, la forme du texte.
"""

from __future__ import annotations

import os
import signal
from pathlib import Path

import pytest

from empire_harnais.citations import sources as module_sources

from .montage import (
    CHAUDIERE,
    CITATION_ENTRETIEN,
    ecrire,
    empire_yaml,
    fait,
    lancer,
    module,
    raisons,
    registre,
    verifier,
)

MARQUE = "MARQUE-ENTETE-4R6"


def _insensible_a_la_casse(dossier: Path) -> bool:
    sonde = ecrire(dossier / "Sonde-Casse.txt", "x")
    resultat = (dossier / "sonde-casse.txt").exists()
    sonde.unlink()
    return resultat


def _un_fait(dossier: Path, source: str, **options) -> list[str]:
    reg = registre(dossier / "faits.md", [fait("f", source, CITATION_ENTRETIEN)])
    return raisons(verifier(reg, **options))["f"]


def test_une_zone_sous_une_autre_casse_reste_interdite(tmp_path):
    if not _insensible_a_la_casse(tmp_path):
        pytest.skip("disque sensible à la casse")
    ecrire(tmp_path / "Prive" / "note.md", CHAUDIERE)
    zones = [str(tmp_path / "Prive")]
    assert _un_fait(tmp_path, "prive/note.md", interdits=zones) == [
        "source_interdite"
    ]


def test_le_registre_sous_un_autre_nom_reste_le_registre(tmp_path):
    reg = registre(tmp_path / "faits.md", [])
    os.link(reg, tmp_path / "copie.md")
    assert _un_fait(tmp_path, "copie.md") == ["source_registre"]
    if _insensible_a_la_casse(tmp_path):
        assert _un_fait(tmp_path, "FAITS.md") == ["source_registre"]


def _trop_long(signum, frame):
    raise AssertionError("la lecture d'un tube nommé a bloqué")


@pytest.mark.parametrize(
    "cas", ["un tube nommé", "une boucle de liens", "un caractère nul"]
)
def test_les_chemins_etranges_sont_refuses_sans_attente(tmp_path, cas):
    if cas == "un tube nommé":
        os.mkfifo(tmp_path / "tube.md")
        source, attendu = "tube.md", "source_illisible"
    elif cas == "une boucle de liens":
        os.symlink(tmp_path / "a.md", tmp_path / "b.md")
        os.symlink(tmp_path / "b.md", tmp_path / "a.md")
        source, attendu = "a.md", "source_illisible"
    else:
        source, attendu = "a\0b.md", "source_introuvable"
    ancien = signal.signal(signal.SIGALRM, _trop_long)
    signal.alarm(5)
    try:
        assert _un_fait(tmp_path, source) == [attendu]
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, ancien)


def test_chaque_source_se_lit_une_fois(tmp_path, monkeypatch):
    ecrire(tmp_path / "sources" / "chaudiere.md", CHAUDIERE)
    reg = registre(
        tmp_path / "faits.md",
        [fait(f"f{i}", "sources/chaudiere.md", CITATION_ENTRETIEN) for i in range(5)],
    )
    lus: list[Path] = []
    vraie = module_sources.lire_octets

    def comptee(chemin):
        lus.append(chemin)
        return vraie(chemin)

    # Seul le lecteur des sources passe par ce nom ; le registre se lit par le sien.
    monkeypatch.setattr(module_sources, "lire_octets", comptee)
    assert verifier(reg)["verifies"] == [f"f{i}" for i in range(5)]
    assert lus == [(tmp_path / "sources" / "chaudiere.md").resolve()]


def test_une_racine_relative_part_du_registre(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    ecrire(tmp_path / "ailleurs" / "chaudiere.md", CHAUDIERE)
    # Depuis le dossier courant, `..` serait `courant`, et la source hors de la racine.
    (tmp_path / "courant" / "profond").mkdir(parents=True)
    monkeypatch.chdir(tmp_path / "courant" / "profond")
    assert _un_fait(vault, "../ailleurs/chaudiere.md", racine="..") == []


def test_le_registre_se_donne_aussi_en_path(tmp_path):
    reg = registre(tmp_path / "faits.md", [])
    assert module().verifier(reg)["registre"] == str(reg)


def test_une_zone_seule_en_texte_vaut_une_zone(tmp_path):
    ecrire(tmp_path / "zone" / "note.md", CHAUDIERE)
    ecrire(tmp_path / "libre" / "note.md", CHAUDIERE)
    zone = str(tmp_path / "zone")
    assert _un_fait(tmp_path, "zone/note.md", interdits=zone) == ["source_interdite"]
    assert _un_fait(tmp_path, "libre/note.md", interdits=zone) == []


@pytest.mark.parametrize(
    "entete, accepte",
    [
        ("registre: faits\nredacteur: default\n", True),
        ("registre: faits\n", False),
        ("redacteur: default\n", False),
        ("registre: faits\nredacteur: '  '\n", False),
        (f"registre: [{MARQUE}\nredacteur: default\n", False),
    ],
)
def test_l_en_tete_porte_registre_et_redacteur(tmp_path, entete, accepte):
    reg = ecrire(tmp_path / "faits.md", f"---\n{entete}---\n\n# Des faits\n")
    if accepte:
        assert verifier(reg)["faits"] == 0
        return
    with pytest.raises(module().ErreurUsage) as e:
        verifier(reg)
    assert MARQUE not in str(e.value), "le texte du fichier ne sort pas"


def test_un_registre_qui_est_un_dossier(tmp_path):
    (tmp_path / "faits.md").mkdir()
    with pytest.raises(ValueError):
        verifier(tmp_path / "faits.md")


def test_le_texte_tient_un_refus_par_ligne(tmp_path, capsys):
    vault = tmp_path / "vault"
    reg = registre(
        vault / "faits.md",
        [
            fait("deux\nlignes", "absente.md", CITATION_ENTRETIEN),
            fait("echap\x1b[31m", "absente.md", CITATION_ENTRETIEN),
        ],
    )
    capsys.readouterr()
    assert lancer("verifier", str(reg), "--config", str(empire_yaml(tmp_path))) == 1
    lignes = capsys.readouterr().out.splitlines()
    assert len(lignes) == 3, lignes
    assert all("source_introuvable" in x for x in lignes[:2])
    assert "\x1b" not in "".join(lignes)


def test_les_zones_des_reglages():
    citations = module()
    attendues = tuple(
        Path(p).expanduser()
        for p in ("~/.hermes", "~/empire/Prive", "~/empire/Banc-secret")
    )
    assert citations.zones_interdites({}) == attendues
    reglages = {"chemins": {"personnel": "/ailleurs/Perso"}}
    assert citations.zones_interdites(reglages)[1] == Path("/ailleurs/Perso")
