"""Les parties de l'essai à blanc qui n'ont besoin ni de Hermes ni de uv.

Porté de [source privée] (mêmes cas), plus `empire dependances essayer`, qui
refuse avant de lancer quoi que ce soit."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from empire_harnais.dependances import essai

from .conftest import Foyer, ecrire, lancer_cli

SCRIPT = Path(essai.__file__)


def test_comparer_ajouts_retraits_changements():
    avant = {"numpy": "2.4.3", "pillow": "13.0.0", "zipp": "4.1.0"}
    apres = {"numpy": "2.4.3", "pillow": "12.3.0", "sqlite-vec": "0.1.9"}
    assert essai.comparer(avant, apres) == {
        "ajoutes": {"sqlite-vec": "0.1.9"},
        "retires": ["zipp"],
        "changes": {"pillow": ["13.0.0", "12.3.0"]},
    }


def test_versions_lues_dans_un_verrou(tmp_path):
    verrou = ecrire(
        tmp_path / "uv.lock",
        """
        version = 1
        [[package]]
        name = "Memoire_Tierce"
        version = "3.15.1"
        [[package]]
        name = "hermes-plugin-memoire-c5d2dbae3e649883"
        version = "0.5.0"
        """,
    )
    assert essai.versions(verrou) == {
        "memoire-tierce": "3.15.1",
        "hermes-plugin-memoire-c5d2dbae3e649883": "0.5.0",
    }


def test_candidat_mal_forme_refuse(capsys):
    with pytest.raises(SystemExit) as sortie:
        essai.lire_candidats(["sans-egal"])
    assert sortie.value.code == 2
    assert "mal formé" in capsys.readouterr().err


def test_candidat_introuvable_refuse(tmp_path):
    with pytest.raises(SystemExit) as sortie:
        essai.lire_candidats([f"/x/plugins/m={tmp_path / 'absent'}"])
    assert sortie.value.code == 2


def test_candidat_lu(tmp_path):
    (tmp_path / "m").mkdir()
    assert essai.lire_candidats([f"/x/plugins/m={tmp_path / 'm'}"]) == {
        Path("/x/plugins/m"): (tmp_path / "m").resolve()
    }


def test_sortie_sous_hermes_refusee(tmp_path):
    hermes = tmp_path / "hermes"
    hermes.mkdir()
    with pytest.raises(SystemExit) as sortie:
        essai.verifier_sortie(hermes / "essai", hermes, None)
    assert sortie.value.code == 2
    with pytest.raises(SystemExit):
        essai.verifier_sortie(tmp_path / "essai", hermes, hermes / "cache")


def test_sortie_deja_remplie_refusee(tmp_path):
    ecrire(tmp_path / "essai" / "reste.txt", "x")
    with pytest.raises(SystemExit) as sortie:
        essai.verifier_sortie(tmp_path / "essai", tmp_path / "hermes", None)
    assert sortie.value.code == 2


# --- Le script entier en ligne de commande, contre un ~/.hermes factice -----------------------
# Jamais contre le vrai ~/.hermes : si verifier_sortie régressait, l'outil écrirait son dossier,
# son espace uv et son cache là où pointe --hermes. Ici, tout reste dans tmp_path.


def lancer_essai(hermes: Path, *options: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), "--hermes", str(hermes), *options],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def options_interdites(hermes_factice: Path, tmp_path: Path, cas: str):
    interdit = hermes_factice / "essai-interdit"
    if cas == "sortie":
        return ["--sortie", str(interdit)], interdit, interdit
    if cas == "cache":
        cible = tmp_path / "essai-hors-hermes"
        return ["--sortie", str(cible), "--cache", str(interdit)], cible, interdit
    (tmp_path / "lien").symlink_to(hermes_factice, target_is_directory=True)
    cible = interdit.parent / "essai"
    return ["--sortie", str(tmp_path / "lien" / "essai")], cible, interdit


@pytest.mark.parametrize("cas", ["sortie", "cache", "lien"])
def test_essai_refuse_d_ecrire_sous_un_hermes_factice(hermes_factice, tmp_path, cas):
    options, cible, interdit = options_interdites(hermes_factice, tmp_path, cas)
    sortie = lancer_essai(hermes_factice, *options)
    assert sortie.returncode == 2
    assert "refusé" in sortie.stderr
    assert not cible.exists()
    assert not interdit.exists()


@pytest.mark.parametrize("cas", ["sortie", "cache", "lien"])
def test_essayer_refuse_avant_de_lancer_l_interpreteur(
    hermes_factice, tmp_path, reglages, capsys, cas
):
    """`empire dependances essayer` refuse lui-même, sans chercher l'interpréteur de la
    passerelle (le faux ~/.hermes n'en a pas : l'atteindre donnerait une autre erreur)."""
    options, cible, interdit = options_interdites(hermes_factice, tmp_path, cas)
    code = lancer_cli(reglages, "essayer", "--hermes", str(hermes_factice), *options)
    assert code == 2
    assert "refusé" in capsys.readouterr().err
    assert not cible.exists()
    assert not interdit.exists()


def test_essayer_sans_interpreteur_de_passerelle_erreur_d_usage(
    tmp_path, reglages, capsys
):
    code = lancer_cli(
        reglages,
        "essayer",
        "--hermes",
        str(tmp_path / "rien"),
        "--sortie",
        str(tmp_path / "s"),
    )
    assert code == 2
    assert "interpréteur de la passerelle" in capsys.readouterr().err


def test_essayer_lance_le_script_avec_l_interpreteur_choisi(tmp_path, reglages, capsys):
    """L'interpréteur réglé (`--python`) lance le script porté en -I -B ; le faux ~/.hermes n'a
    pas de code PM, le script s'arrête en code 2 et l'arrêt remonte tel quel."""
    foyer = Foyer(tmp_path / "hermes")
    code = lancer_cli(
        reglages, "essayer", "--hermes", str(foyer.racine), "--python", sys.executable,
        "--sortie", str(tmp_path / "sortie"),
    )  # fmt: skip
    assert code == 2
    assert "code de Hermes introuvable" in capsys.readouterr().err
