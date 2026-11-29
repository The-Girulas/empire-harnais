"""A1-1 et A1-2 : la commande `python -m empire_harnais.marechale`, ses codes, le rendu de la
SOUL et sa mesure en pages ([source privée])."""

from __future__ import annotations

import subprocess
import sys

import pytest

from empire_harnais import config

from .conftest import (
    CLES_DU_RENDU,
    DESCRIPTION,
    DOC,
    EMPIRE,
    MODULE,
    SKILL,
    SOUL,
    allongee,
    module_marechale,
    mots,
    mots_wc,
)

_ABSENTE = object()


def _fichiers_sous(dossier):
    return sorted(
        p for p in dossier.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    )


def _gabarits():
    """Le gabarit de la SOUL : un fichier du module qui n'est pas du Python."""
    return [p for p in _fichiers_sous(MODULE) if p.suffix != ".py"]


# ---------------------------------------------------------------- A1-1 : les codes


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["inconnue"],
        ["rendre"],
        ["verifier", "--config", str(EMPIRE)],
        ["verifier", "--soul", str(SOUL)],
        ["skills"],
    ],
    ids=["sans-sous-commande", "inconnue", "rendre-sans-config", "verifier-sans-soul",
         "verifier-sans-config", "skills-sans-soul"],
)  # fmt: skip
def test_a1_1_erreur_d_usage_rend_2(jouer, argv):
    """A1-1, la commande : une erreur d'usage rend le code 2."""
    code, _, _ = jouer(*argv)
    assert code == 2


def test_a1_1_python_m_lance_main(tmp_path):
    """A1-1, la commande : `python -m empire_harnais.marechale` lance `main` ; ses codes sont
    ceux du processus."""
    soul = tmp_path / "SOUL-index.md"
    soul.write_text(
        "# Essai\n\n## L'index de mes skills\n\n- `alpha` : le premier.\n"
        "- `beta` : le second.\n",
        encoding="utf-8",
    )
    lancer = [sys.executable, "-m", "empire_harnais.marechale"]
    usage = subprocess.run(lancer, capture_output=True, text=True, timeout=60)
    assert usage.returncode == 2
    skills = subprocess.run(
        [*lancer, "skills", "--soul", str(soul)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert skills.returncode == 0, skills.stderr
    assert skills.stdout.splitlines() == ["alpha", "beta"]


def test_a1_1_main_rend_un_entier(jouer):
    """A1-1, la commande : `main(argv) -> int`, 0 pour un rendu accepté."""
    code, _, _ = jouer("rendre", "--config", EMPIRE)
    assert type(code) is int and code == 0


# ---------------------------------------------------------------- A1-1 : le rendu


def test_a1_1_rendre_ecrit_la_soul_sur_la_sortie_standard(jouer):
    """A1-1 : `rendre` écrit la SOUL sur la sortie standard, sans `--sortie`."""
    code, out, err = jouer("rendre", "--config", EMPIRE)
    assert code == 0, err
    assert out.rstrip("\n") == SOUL.read_text(encoding="utf-8").rstrip("\n")


def test_a1_1_soul_livree_egale_au_rendu_octet_pour_octet(jouer, tmp_path):
    """A1-1 : profils/default/SOUL.md est, octet pour octet, le rendu avec empire.yaml du
    harnais, nommé par --config."""
    sortie = tmp_path / "SOUL.md"
    code, _, err = jouer("rendre", "--config", EMPIRE, "--sortie", sortie)
    assert code == 0, err
    assert sortie.read_bytes() == SOUL.read_bytes()


@pytest.mark.parametrize(
    "cle", [c for c in CLES_DU_RENDU if config.valeur(config.SOCLE, c, None) is None
            and c != "boards.campagne"],
)  # fmt: skip
def test_a1_1_cle_absente_refusee_nommee_sans_fichier(
    jouer, copie_empire, tmp_path, cle
):
    """A1-1 : une clé que le rendu lit et que les réglages chargés n'ont pas donne le code 1,
    le nom pointé de la clé à la sortie d'erreur, et aucun fichier écrit. Le code ne porte
    aucune valeur par défaut pour ces clés."""
    copie = copie_empire(cle, retirer=True)
    reglages = config.charger(copie)
    assert config.valeur(reglages, cle, _ABSENTE) is _ABSENTE
    sortie = tmp_path / "jamais.md"
    code, _, err = jouer("rendre", "--config", copie, "--sortie", sortie)
    assert code == 1
    assert cle in err
    assert not sortie.exists()


def test_a1_1_le_gabarit_vit_sous_le_module_sans_nom_propre():
    """A1-1 : le gabarit vit sous src/empire_harnais/marechale/ ; ni lui, ni les pièces d'A1
    sous profils/default/, ni docs/marechale.md ne nomment « dupont »."""
    gabarits = _gabarits()
    assert gabarits, "aucun gabarit (fichier non Python) sous le module"
    pieces = [*gabarits, SOUL, DESCRIPTION, *_fichiers_sous(SKILL), DOC]
    for chemin in pieces:
        assert "dupont" not in chemin.read_text(encoding="utf-8").lower(), chemin


def test_a1_1_le_gabarit_ne_porte_pas_la_soul_rendue():
    """A1-1 : la SOUL est rendue d'un gabarit, elle n'en est pas une copie figée."""
    soul = SOUL.read_text(encoding="utf-8")
    assert all(p.read_text(encoding="utf-8") != soul for p in _gabarits())


def test_a1_1_docs_disent_les_commandes_les_codes_la_page_et_les_cles():
    """A1-1 : docs/marechale.md dit les trois sous-commandes, leurs codes, la mesure de la page
    (A1-2) et les clés que le rendu exige."""
    texte = DOC.read_text(encoding="utf-8")
    bas = texte.lower()
    for mot in ("rendre", "verifier", "skills"):
        assert mot in texte, mot
    for mot in ("code", "accept", "refus", "usage"):
        assert mot in bas, mot
    assert "500" in texte and "MOTS_PAR_PAGE" in texte
    for cle in CLES_DU_RENDU:
        assert cle in texte, cle


# ---------------------------------------------------------------- A1-2 : la page


def test_a1_2_une_page_vaut_500_mots_constante_du_module():
    """A1-2 : une page vaut 500 mots, une constante nommée du module (MOTS_PAR_PAGE)."""
    assert module_marechale().MOTS_PAR_PAGE == 500


def test_a1_2_la_soul_livree_tient_une_page(verifier, soul_livree):
    """A1-2 : la SOUL livrée passe sous empire.yaml du harnais (une page), au compte de
    str.split() comme à celui de `LC_ALL=C wc -w` (arbitrage C3)."""
    assert mots(soul_livree) <= 500
    assert mots_wc(soul_livree) <= 500
    code, err = verifier(soul_livree)
    assert code == 0, err


def test_a1_2_refus_au_dela_de_la_page_avec_le_compte(verifier, soul_livree):
    """A1-2 : au-delà de 500 fois la valeur de la clé, refus, motif « page », avec le compte ;
    500 mots tout juste restent dans la page."""
    code, err = verifier(allongee(soul_livree, 500))
    assert code == 0, err
    code, err = verifier(allongee(soul_livree, 501))
    assert code == 1
    assert "page" in err and "501" in err
