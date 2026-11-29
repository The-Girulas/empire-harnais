"""Paquet HS, critère HS-3 ([source privée]) : `empire garde etat` n'ouvre jamais un
élément qui n'est pas un fichier ordinaire. Il le relève par son type et son mode, sans contenu,
sans taille ni date, comme l'empreinte de la relève (HS-1).

Une file nommée à la place d'un élément bloquerait son ouverture sans fin. L'ouverture du chemin
spécial est donc gardée dans les deux modules qui hachent : elle fait un rouge immédiat, jamais
un blocage. Le bac refuse de lier un socket Unix : la file nommée tient le cas.
"""

from __future__ import annotations

import builtins
import os
from pathlib import Path

from empire_harnais.garde import etat
from empire_harnais.garde.etat import comparer, relever
from empire_harnais.releve import empreinte as module_empreinte

# Ce qu'une fiche de fichier spécial ne porte jamais.
INTERDITES = {"sha256", "taille", "mtime_ns", "cible", "lien", "secret"}
TYPES_ORDINAIRES = {"fichier", "lien", "secret", "dossier", "absent"}


def _garder(monkeypatch, interdits: list[Path]) -> None:
    """Toute ouverture d'un chemin interdit lève, dans le garde comme dans l'empreinte."""
    vrai = builtins.open
    noms = {os.path.realpath(p) for p in interdits}

    def ouvrir(fichier, *args, **kwargs):
        if (
            isinstance(fichier, (str, os.PathLike))
            and os.path.realpath(fichier) in noms
        ):
            raise AssertionError(f"fichier spécial ouvert : {fichier}")
        return vrai(fichier, *args, **kwargs)

    monkeypatch.setattr(etat, "open", ouvrir, raising=False)
    monkeypatch.setattr(module_empreinte, "open", ouvrir, raising=False)


def _file_nommee(chemin: Path, mode: int) -> Path:
    if chemin.exists():
        chemin.unlink()
    os.mkfifo(chemin)
    os.chmod(chemin, mode)
    return chemin


def test_un_element_file_nommee_est_releve_par_son_type_et_son_mode(
    hermes, reglages, monkeypatch
):
    soul = _file_nommee(hermes / "SOUL.md", 0o600)
    _garder(monkeypatch, [soul])
    avant = relever(reglages)
    fiche = avant["profils"]["default"]["elements"]["SOUL.md"]
    assert fiche.get("type") not in TYPES_ORDINAIRES, fiche
    assert not set(fiche) & INTERDITES, fiche
    assert fiche.get("mode") == oct(0o600)

    # Sans date : une date changée ne fait pas d'écart.
    st = os.lstat(soul)
    os.utime(soul, ns=(st.st_atime_ns + 10**10, st.st_mtime_ns + 10**10))
    assert comparer(avant, relever(reglages)) == []

    # Par son mode : un mode changé fait un écart, sur ce seul élément.
    soul.chmod(0o640)
    assert comparer(avant, relever(reglages)) == ["default : SOUL.md a changé"]


def test_une_file_nommee_dans_un_dossier_releve_ne_bloque_pas(
    hermes, reglages, monkeypatch
):
    (hermes / "skills" / "a").mkdir(parents=True)
    (hermes / "skills" / "a" / "SKILL.md").write_text("# a\n")
    tube = _file_nommee(hermes / "skills" / "a" / "tube", 0o644)
    _garder(monkeypatch, [tube])
    avant = relever(reglages, detail=True)
    skills = avant["profils"]["default"]["elements"]["skills"]
    assert skills["type"] == "dossier"
    assert skills["fichiers"] == 2
    assert not set(skills["detail"]["a/tube"]) & INTERDITES, skills["detail"]
    assert comparer(avant, relever(reglages, detail=True)) == []
