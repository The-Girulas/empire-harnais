"""Le contrôle des fiches de problème : pas de rustine (EX-085, R65).

Un essai par refus : chaque cas part de la fiche close valide et fausse un seul point.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from empire_harnais.registres.probleme import (
    controler,
    controler_fichier,
    controler_texte,
)

from .conftest import (
    copie,
    ecrire_fiche,
    fiche_close,
    fiche_ouverte,
    registre_problemes,
)


def _sans(cle: str):
    def faire(f: dict) -> None:
        del f[cle]

    return faire


def _pose(chemin: str, valeur):
    """Pose `valeur` au chemin pointé (`causes.0.preuve`) ; None retire la clé."""

    def faire(f: dict) -> None:
        *parents, feuille = chemin.split(".")
        noeud = f
        for p in parents:
            noeud = noeud[int(p)] if p.isdigit() else noeud[p]
        cle = int(feuille) if feuille.isdigit() else feuille
        if valeur is None:
            del noeud[cle]
        else:
            noeud[cle] = valeur

    return faire


def test_une_fiche_close_complete_est_acceptee():
    assert controler(fiche_close(), {}) == []


def test_une_fiche_ouverte_n_exige_que_l_ecart():
    assert controler(fiche_ouverte(), {}) == []


# (identifiant, mutation, champ nommé dans le refus)
REFUS_CLOTURE = [
    ("sans-cause", _sans("causes"), "causes"),
    ("causes-vides", _pose("causes", []), "causes"),
    ("cause-sans-preuve", _pose("causes.0.preuve", None), "causes.0.preuve"),
    ("cause-sans-enonce", _pose("causes.0.enonce", ""), "causes.0.enonce"),
    (
        "cause-non-traitee",
        _pose(
            "causes",
            [
                {"id": "C1", "enonce": "a", "preuve": "p"},
                {"id": "C2", "enonce": "b", "preuve": "q"},
            ],
        ),
        "C2",
    ),
    ("sans-correction", _sans("corrections"), "corrections"),
    (
        "correction-sans-preuve",
        _pose("corrections.0.preuve", None),
        "corrections.0.preuve",
    ),
    ("correction-sans-date", _pose("corrections.0.date", None), "corrections.0.date"),
    ("boucle-simple-seule", _pose("corrections.0.niveau", "action"), "règle"),
    ("regle-sans-objet", _pose("corrections.0.objet", None), "corrections.0.objet"),
    ("cas-semblables-absents", _sans("cas_semblables"), "cas_semblables"),
    ("cas-semblables-sans-lieu", _pose("cas_semblables.ou", ""), "cas_semblables.ou"),
    (
        "cas-semblables-sans-liste",
        _pose("cas_semblables.trouves", None),
        "cas_semblables.trouves",
    ),
    (
        "cas-semblable-sans-sort",
        _pose("cas_semblables.trouves.0.sort", None),
        "cas_semblables.trouves.0.sort",
    ),
    ("efficacite-absente", _sans("efficacite"), "efficacite"),
    (
        "efficacite-non-constatee",
        _pose("efficacite.constatee", False),
        "efficacite.constatee",
    ),
    ("efficacite-sans-preuve", _pose("efficacite.preuve", ""), "efficacite.preuve"),
    (
        "efficacite-sans-observation",
        _pose("efficacite.observation", None),
        "efficacite.observation",
    ),
    (
        "efficacite-avant-la-correction",
        _pose("efficacite.constatee_le", date(2026, 10, 28)),
        "efficacite.constatee_le",
    ),
    ("sans-date-de-cloture", _sans("close_le"), "close_le"),
    ("cloture-avant-l-efficacite", _pose("close_le", date(2026, 11, 1)), "close_le"),
    ("fermee-par-un-autre", _pose("close_par", "chasseur"), "close_par"),
]


@pytest.mark.parametrize(
    ("mutation", "champ"),
    [(m, c) for _, m, c in REFUS_CLOTURE],
    ids=[i for i, _, _ in REFUS_CLOTURE],
)
def test_cloture_refusee(mutation, champ):
    fiche = copie(fiche_close())
    mutation(fiche)
    manques = controler(fiche, {})
    assert manques, "la clôture aurait dû être refusée"
    assert any(champ in m for m in manques), manques


# Une « correction » qui n'est qu'une atténuation est refusée, fiche ouverte ou close.
REFUS_ATTENUATION = [
    ("correction-sans-cause", _pose("corrections.0.traite", None), "atténuation"),
    ("correction-cause-vide", _pose("corrections.0.traite", []), "atténuation"),
    ("correction-cause-inconnue", _pose("corrections.0.traite", ["C9"]), "C9"),
    (
        "correction-copie-de-l-attenuation",
        _pose(
            "corrections.0.description",
            "Réinstaller les paquets perdus aux mêmes versions.",
        ),
        "atténuation",
    ),
    (
        "correction-dite-provisoire",
        _pose("corrections.0.description", "Contournement provisoire du chargeur."),
        "atténuation",
    ),
    (
        "correction-qui-attenue",
        _pose("corrections.0.description", "Atténuer la perte en relançant à la main."),
        "atténuation",
    ),
    ("champ-correction-au-singulier", _pose("correction", "rustine"), "correction"),
    (
        "attenuation-qui-pretend-traiter",
        _pose("attenuation.0.traite", ["C1"]),
        "attenuation.0",
    ),
    ("niveau-inconnu", _pose("corrections.0.niveau", "definitif"), "niveau"),
]


@pytest.mark.parametrize(
    ("mutation", "champ"),
    [(m, c) for _, m, c in REFUS_ATTENUATION],
    ids=[i for i, _, _ in REFUS_ATTENUATION],
)
@pytest.mark.parametrize("statut", ["close", "ouverte"])
def test_une_correction_qui_n_est_qu_une_attenuation_est_refusee(
    mutation, champ, statut
):
    fiche = copie(fiche_close())
    fiche["statut"] = statut
    mutation(fiche)
    manques = controler(fiche, {})
    assert any(champ in m for m in manques), manques


REFUS_FORME = [
    ("sans-id", _sans("id"), "id"),
    ("sans-ecart", _pose("ecart", ""), "ecart"),
    ("statut-inconnu", _pose("statut", "resolue"), "statut"),
    ("date-illisible", _pose("ouverte_le", "hier"), "ouverte_le"),
    ("attenuation-pas-une-liste", _pose("attenuation", "relancé"), "attenuation"),
]


@pytest.mark.parametrize(
    ("mutation", "champ"),
    [(m, c) for _, m, c in REFUS_FORME],
    ids=[i for i, _, _ in REFUS_FORME],
)
def test_forme_refusee(mutation, champ):
    fiche = copie(fiche_ouverte())
    mutation(fiche)
    manques = controler(fiche, {})
    assert any(champ in m for m in manques), manques


def test_les_dates_avec_heure_et_fuseau_se_comparent():
    fiche = copie(fiche_close())
    fiche["corrections"][0]["date"] = datetime(
        2026, 10, 29, 12, 54, tzinfo=timezone.utc
    )
    fiche["efficacite"]["constatee_le"] = datetime(
        2026, 10, 29, 14, 5, tzinfo=timezone.utc
    )
    fiche["close_le"] = date(2026, 10, 30)
    assert controler(fiche, {}) == []


def test_une_date_sans_heure_se_compare_a_la_journee():
    """Clore le 29 une efficacité constatée le 29 à 14 h n'est pas clore avant elle."""
    fiche = copie(fiche_close())
    fiche["corrections"][0]["date"] = datetime(
        2026, 10, 29, 12, 54, tzinfo=timezone.utc
    )
    fiche["efficacite"]["constatee_le"] = datetime(
        2026, 10, 29, 14, 5, tzinfo=timezone.utc
    )
    fiche["close_le"] = date(2026, 10, 29)
    assert controler(fiche, {}) == []
    fiche["close_le"] = date(2026, 10, 28)
    assert any("close_le" in m for m in controler(fiche, {}))


def test_une_efficacite_le_jour_de_la_correction_sans_heure_passe_sans_delai():
    fiche = copie(fiche_close())
    fiche["corrections"][0]["date"] = datetime(
        2026, 10, 29, 12, 54, tzinfo=timezone.utc
    )
    fiche["efficacite"]["constatee_le"] = date(2026, 10, 29)
    fiche["close_le"] = date(2026, 10, 29)
    assert controler(fiche, {}) == []


# ------------------------------------------------ réglages : empire.yaml change le comportement


def test_boucle_simple_acceptee_si_le_reglage_le_permet():
    fiche = copie(fiche_close())
    fiche["corrections"][0]["niveau"] = "action"
    reglages = {"registres": {"probleme": {"boucle_double": False}}}
    assert controler(fiche, reglages) == []


def test_les_fermeurs_sont_un_reglage():
    fiche = copie(fiche_close())
    fiche["close_par"] = "dupont"
    assert controler(fiche, {})
    assert controler(fiche, {"registres": {"probleme": {"fermeurs": ["dupont"]}}}) == []


def test_les_racines_d_attenuation_sont_un_reglage():
    fiche = copie(fiche_close())
    fiche["corrections"][0]["description"] = "Changer le manifeste, en attendant mieux."
    assert controler(fiche, {})
    reglages = {"registres": {"probleme": {"racines_attenuation": []}}}
    assert controler(fiche, reglages) == []


def test_le_delai_d_efficacite_est_un_reglage():
    fiche = copie(fiche_close())
    fiche["efficacite"]["constatee_le"] = date(2026, 10, 30)
    fiche["close_le"] = date(2026, 10, 30)
    assert controler(fiche, {}) == []
    reglages = {"registres": {"probleme": {"delai_efficacite_h": 48}}}
    assert any("efficacite.constatee_le" in m for m in controler(fiche, reglages))


# ------------------------------------------------ fichiers : fiche autonome et registre


def test_fiche_autonome_acceptee(tmp_path):
    chemin = ecrire_fiche(tmp_path, fiche_close())
    verdicts = controler_fichier(chemin, {})
    assert [v.ident for v in verdicts] == ["P-2026-10-28-01"]
    assert verdicts[0].manques == []


def test_fiche_autonome_refusee(tmp_path):
    fiche = copie(fiche_close())
    del fiche["efficacite"]
    verdicts = controler_fichier(ecrire_fiche(tmp_path, fiche), {})
    assert verdicts[0].manques


def test_registre_des_problemes_controle_chaque_entree():
    mauvaise = copie(fiche_close())
    mauvaise["id"] = "P-2026-10-29-03"
    del mauvaise["cas_semblables"]
    texte = registre_problemes([fiche_close(), fiche_ouverte(), mauvaise])
    verdicts = controler_texte(texte, {})
    assert [v.ident for v in verdicts] == [
        "P-2026-10-28-01",
        "P-2026-10-28-02",
        "P-2026-10-29-03",
    ]
    assert [bool(v.manques) for v in verdicts] == [False, False, True]


def test_registre_une_seule_entree_par_identifiant():
    texte = registre_problemes([fiche_close(), fiche_ouverte()])
    verdicts = controler_texte(texte, {}, ident="P-2026-10-28-02")
    assert [v.ident for v in verdicts] == ["P-2026-10-28-02"]


def test_registre_sans_entree_ne_refuse_rien():
    assert controler_texte(registre_problemes([]), {}) == []


def test_deux_fiches_du_meme_identifiant_sont_refusees():
    texte = registre_problemes([fiche_ouverte(), fiche_ouverte()])
    verdicts = controler_texte(texte, {})
    assert any("en double" in m for v in verdicts for m in v.manques)


def test_un_bloc_yaml_illisible_est_un_refus_nomme():
    texte = registre_problemes([]) + "## P-x · cassée\n\n```yaml\nid: [ouvert\n```\n"
    verdicts = controler_texte(texte, {})
    assert verdicts and "YAML" in verdicts[0].manques[0]


def test_un_document_sans_fiche_lisible_est_refuse():
    verdicts = controler_texte("# Une note libre\n\nRien de structuré.\n", {})
    assert verdicts and verdicts[0].manques
