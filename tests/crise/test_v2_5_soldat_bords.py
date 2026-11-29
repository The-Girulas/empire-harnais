"""Les bords de V2-5 que le soldat a éprouvés en plus des tests de l'auteur."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from .montage_k import (
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    reglages_pour,
    releve,
)


@pytest.fixture
def reglages(tmp_path):
    r = reglages_pour(tmp_path)
    declarer(r, Horloge(), "alerte")
    return r


def _attente(r, identifiant="d1"):
    return crise("attente").poser(
        identifiant, decision="notifier", reversibilite="irreversible",
        delai_dommage="4h", demi_vie="1h", heure_limite=T0 + timedelta(hours=6),
        auteur="orchestrateur", reglages=r, horloge=Horloge(),
    )  # fmt: skip


def test_soldat_decider_ecrit_les_deux_fichiers_et_les_deux_evenements(
    tmp_path, reglages
):
    _attente(reglages)
    crise("previens").poser("p1", condition="x", decision="d1", auteur="orchestrateur",
                            reglages=reglages, horloge=Horloge())  # fmt: skip
    crise("attente").decider("d1", auteur="orchestrateur", reglages=reglages,
                             horloge=Horloge())  # fmt: skip
    lignes = (dossier_crise(reglages) / "previens.jsonl").read_text().splitlines()
    assert [json.loads(x)["acte"] for x in lignes] == ["pose", "clos"]


def test_soldat_un_acte_refuse_ne_laisse_aucune_trace(tmp_path, reglages):
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse):
        crise("attente").decider("absent", auteur="orchestrateur", reglages=reglages,
                                 horloge=Horloge())  # fmt: skip
    assert releve(tmp_path) == avant


def test_soldat_le_niveau_inconnu_est_refuse_meme_hors_silence(reglages):
    with pytest.raises(crise("modes").ActeRefuse):
        crise("silence").router(
            {"niveau": "N0", "crise": False, "previens": None}, reglages
        )


def test_soldat_la_crise_personnelle_ne_touche_pas_le_flux_reel(tmp_path):
    r = reglages_pour(tmp_path, personnel__actif=True)
    ctx = crise("personnelle").contexte(r)
    declarer(ctx, Horloge(), "alerte", auteur="principal", chef_cellule="proche")
    assert not (tmp_path / "Empire" / "Flux").exists()
    assert ctx["chemins"]["flux"] != r["chemins"]["flux"]
    assert "_crise_personnelle" not in r
