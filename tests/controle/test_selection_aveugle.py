"""A3-9 · La sélection à l'aveugle (R30).

Interface : `presenter(demande, sources, versions, graine) -> (paquet, correspondance)` ; chaque
version est une table `livrable`, `auteur`, `profil`, `modele`, `trajectoire` ; le paquet porte
la demande, les sources et les deux livrables sous deux étiquettes neutres ; la correspondance,
rendue à part, va de l'étiquette à l'indice de la version dans la liste donnée (0 ou 1).
`departager(jugements, reglages) -> str` prend une table critère vers étiquette ou "égal" et
rend l'étiquette retenue, ou "égal". Un refus lève `ValueError`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .aides import avec

ORIGINES = ("auteur", "profil", "modele", "trajectoire")


def _versions() -> list[dict]:
    versions = []
    for nom in ("UN", "DEUX"):
        v = {"livrable": f"TEMOIN-LIVRABLE-{nom}"}
        for champ in ORIGINES:
            v[champ] = f"TEMOIN-{champ.upper()}-{nom}"
        versions.append(v)
    return versions


def _presenter(controle, graine: int):
    return controle.presenter("TEMOIN-DEMANDE", ["TEMOIN-SOURCE"], _versions(), graine)


def test_a3_9_le_paquet_ne_porte_aucune_origine(controle):
    """A3-9 (EX-156) : deux versions, avec la demande et les sources, sous deux étiquettes
    neutres ; ni l'auteur, ni le profil, ni le modèle, ni la trajectoire."""
    paquet, correspondance = _presenter(controle, 3)
    texte = json.dumps(paquet, ensure_ascii=False)
    for attendu in (
        "TEMOIN-DEMANDE",
        "TEMOIN-SOURCE",
        "TEMOIN-LIVRABLE-UN",
        "TEMOIN-LIVRABLE-DEUX",
    ):
        assert attendu in texte, attendu
    for champ in ORIGINES:
        for nom in ("UN", "DEUX"):
            assert f"TEMOIN-{champ.upper()}-{nom}" not in texte
    assert len(correspondance) == 2
    assert sorted(correspondance.values()) == [0, 1]
    for etiquette in correspondance:
        assert etiquette in texte
        assert "TEMOIN" not in etiquette


def test_a3_9_chaque_version_recoit_chaque_etiquette_sur_vingt_graines(controle):
    """A3-9 : sur vingt graines, chaque version reçoit au moins une fois chaque étiquette."""
    vues: dict[int, set] = {0: set(), 1: set()}
    toutes = set()
    for graine in range(20):
        _, correspondance = _presenter(controle, graine)
        toutes |= set(correspondance)
        for etiquette, indice in correspondance.items():
            vues[indice].add(etiquette)
    assert len(toutes) == 2
    assert vues[0] == vues[1] == toutes


def test_a3_9_une_meme_graine_les_memes_etiquettes(controle):
    """A3-9 : une même graine rend les mêmes étiquettes."""
    for graine in (0, 5, 19, 4242):
        assert _presenter(controle, graine) == _presenter(controle, graine)


def _jugements(premier: str, second: str) -> dict:
    return {
        "livraison": premier,
        "conformite": "égal",
        "fidelite_sources": "égal",
        "coherence": "égal",
        "aptitude": "égal",
        "finition": second,
    }


def _etiquettes(controle) -> tuple[str, str]:
    _, correspondance = _presenter(controle, 1)
    par_indice = {i: e for e, i in correspondance.items()}
    return par_indice[0], par_indice[1]


def test_a3_9_le_premier_critere_non_egal_decide(controle, reglages):
    """A3-9 : la version retenue gagne le premier critère non égal, dans l'ordre de
    `controle.selection_aveugle`."""
    a, b = _etiquettes(controle)
    assert controle.departager(_jugements(a, b), reglages) == a
    assert controle.departager({**_jugements(a, b), "livraison": "égal"}, reglages) == b


def test_a3_9_tous_egaux_rend_egal(controle, reglages):
    """A3-9 : tous égaux : « égal »."""
    assert controle.departager(_jugements("égal", "égal"), reglages) == "égal"


def test_a3_9_un_critere_sans_jugement_est_refuse_nomme(controle, reglages):
    """A3-9 : un critère de l'ordre sans jugement est refusé, nommé."""
    a, b = _etiquettes(controle)
    jugements = _jugements(a, b)
    del jugements["aptitude"]
    with pytest.raises(ValueError, match="aptitude"):
        controle.departager(jugements, reglages)


def test_a3_9_le_paquet_et_le_verdict_sont_consignes_tels_quels(
    controle, reglages, tmp_path
):
    """A3-9 : le paquet et le verdict sont consignés tels quels, comme en A3-6."""
    paquet, _ = _presenter(controle, 2)
    a, b = _etiquettes(controle)
    verdict = {
        "jugements": _jugements(a, b),
        "retenue": controle.departager(_jugements(a, b), reglages),
    }
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    for piece in (paquet, verdict):
        chemin, _ = controle.consigner(piece, dossier, reglages)
        assert json.loads(Path(chemin).read_bytes()) == piece
    assert len(list(dossier.iterdir())) == 2


def test_a3_9_l_ordre_vient_des_reglages(controle, reglages):
    """A3-9 : l'ordre des critères est celui de `controle.selection_aveugle`."""
    a, b = _etiquettes(controle)
    ordre = [
        "finition",
        "livraison",
        "conformite",
        "fidelite_sources",
        "coherence",
        "aptitude",
    ]
    assert (
        controle.departager(
            _jugements(a, b), avec(reglages, "controle.selection_aveugle", ordre)
        )
        == b
    )
