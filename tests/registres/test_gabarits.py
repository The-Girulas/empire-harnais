"""Les gabarits restent alignés sur le contrôle : mêmes clés, et une fois datés, acceptés."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais.registres import FicheRefusee, ecrire, lire
from empire_harnais.registres.champs import (
    CLES_ATTENUATION,
    CLES_CAS,
    CLES_CAUSE,
    CLES_CORRECTION,
    CLES_EFFICACITE,
    CLES_FICHE,
)
from empire_harnais.registres.entrees import entrees
from empire_harnais.registres.probleme import controler_texte
from empire_harnais.registres.redacteur import extraire_entete

from .conftest import copie, fiche_close, fiche_ouverte, registre_problemes

GABARITS = Path(__file__).resolve().parents[2] / "src/empire_harnais/registres/gabarits"


def _date(texte: str) -> str:
    return texte.replace("AAAA-MM-JJ", "2026-10-28")


def _toutes_les_cles(fiche: dict) -> None:
    assert set(fiche) <= CLES_FICHE
    assert all(set(a) <= CLES_ATTENUATION for a in fiche["attenuation"])
    assert all(set(c) <= CLES_CAUSE for c in fiche["causes"])
    assert set(fiche["cas_semblables"]) <= CLES_CAS
    assert all(set(k) <= CLES_CORRECTION for k in fiche["corrections"])
    assert set(fiche["efficacite"]) <= CLES_EFFICACITE


def test_le_gabarit_de_fiche_autonome_a_les_cles_du_controle():
    texte = (GABARITS / "fiche-probleme.md").read_text(encoding="utf-8")
    _toutes_les_cles(extraire_entete(texte))
    verdicts = controler_texte(_date(texte), {})
    assert len(verdicts) == 1 and verdicts[0].manques == []


def test_le_gabarit_d_entree_de_probleme_a_les_cles_du_controle():
    texte = (GABARITS / "entree-probleme.md").read_text(encoding="utf-8")
    (entree,) = entrees(texte)
    _toutes_les_cles(entree.donnees)
    registre = registre_problemes([]) + "\n" + _date(texte)
    verdicts = controler_texte(registre, {})
    assert len(verdicts) == 1 and verdicts[0].manques == []


@pytest.mark.parametrize("nom", ["entree", "entree-dette"])
def test_les_gabarits_d_entree_se_lisent(nom):
    (entree,) = entrees((GABARITS / f"{nom}.md").read_text(encoding="utf-8"))
    assert entree.erreur is None and entree.donnees["id"]


def test_le_gabarit_de_dette_porte_les_champs_d_ex_087():
    (entree,) = entrees((GABARITS / "entree-dette.md").read_text(encoding="utf-8"))
    champs = {
        "raccourci",
        "raison",
        "cout_futur",
        "declencheur",
        "responsable",
        "revue",
    }
    assert champs <= set(entree.donnees)


# ------------------------------------------------ l'écriture ancrée tient la règle des fiches


@pytest.fixture
def problemes(tmp_path) -> Path:
    chemin = tmp_path / "problemes.md"
    chemin.write_text(registre_problemes([fiche_ouverte()]), encoding="utf-8")
    return chemin


def test_ecrire_une_cloture_complete_passe(problemes):
    _, lue = lire(problemes)
    ecrire(
        problemes, registre_problemes([fiche_ouverte(), fiche_close()]), lue, "default"
    )


def test_ecrire_une_cloture_sans_efficacite_est_refusee(problemes):
    close = copie(fiche_close())
    close["efficacite"]["constatee"] = False
    _, lue = lire(problemes)
    with pytest.raises(FicheRefusee) as refus:
        ecrire(problemes, registre_problemes([fiche_ouverte(), close]), lue, "default")
    assert any("efficacite.constatee" in m for m in refus.value.motifs)
    assert lire(problemes)[1] == lue


def test_ecrire_une_fausse_correction_sur_une_fiche_ouverte_est_refusee(problemes):
    ouverte = copie(fiche_ouverte())
    ouverte["corrections"] = [
        {
            "id": "K1",
            "traite": [],
            "niveau": "action",
            "description": "Relancer à la main.",
        }
    ]
    _, lue = lire(problemes)
    with pytest.raises(FicheRefusee):
        ecrire(problemes, registre_problemes([ouverte]), lue, "default")


def test_seules_les_fiches_changees_sont_controlees(tmp_path):
    """Une fiche ancienne mal formée ne bloque pas l'ajout d'une autre fiche conforme."""
    ancienne = copie(fiche_close())
    ancienne["id"] = "P-2026-10-01-01"
    del ancienne["cas_semblables"]
    chemin = tmp_path / "problemes.md"
    chemin.write_text(registre_problemes([ancienne]), encoding="utf-8")
    _, lue = lire(chemin)
    ecrire(chemin, registre_problemes([ancienne, fiche_ouverte()]), lue, "default")


def test_le_controle_a_l_ecriture_est_un_reglage(problemes):
    close = copie(fiche_close())
    del close["causes"]
    _, lue = lire(problemes)
    reglages = {"registres": {"probleme": {"controle_a_l_ecriture": False}}}
    ecrire(problemes, registre_problemes([close]), lue, "default", reglages=reglages)


def test_un_registre_de_campagne_des_problemes_est_controle(tmp_path):
    chemin = tmp_path / "chantier-problemes.md"
    chemin.write_text(registre_problemes([], nom="chantier-problemes"), encoding="utf-8")
    close = copie(fiche_close())
    del close["causes"]
    _, lue = lire(chemin)
    with pytest.raises(FicheRefusee):
        ecrire(
            chemin, registre_problemes([close], nom="chantier-problemes"), lue, "default"
        )


def test_un_autre_registre_n_est_pas_controle_comme_des_problemes(tmp_path):
    chemin = tmp_path / "decisions.md"
    chemin.write_text(registre_problemes([], nom="decisions"), encoding="utf-8")
    close = copie(fiche_close())
    del close["causes"]
    _, lue = lire(chemin)
    ecrire(chemin, registre_problemes([close], nom="decisions"), lue, "default")


def test_une_fiche_autonome_ecrite_passe_le_controle(tmp_path):
    tete = {"fiche": "probleme", "redacteur": "default", **fiche_ouverte()}
    texte = (
        "---\n" + yaml.safe_dump(tete, allow_unicode=True, sort_keys=False) + "---\n"
    )
    chemin = tmp_path / "fiche.md"
    ecrire(chemin, texte, None, "default")
    close = {"fiche": "probleme", "redacteur": "default", **copie(fiche_close())}
    del close["efficacite"]
    _, lue = lire(chemin)
    with pytest.raises(FicheRefusee):
        texte = (
            "---\n"
            + yaml.safe_dump(close, allow_unicode=True, sort_keys=False)
            + "---\n"
        )
        ecrire(chemin, texte, lue, "default")
