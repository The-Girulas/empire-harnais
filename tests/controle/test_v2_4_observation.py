"""V2-4 · V24-3 et V24-4 : l'intensité relevée après la dernière relève (EX-257, R86, R68).

Spécification : [source privée], V24-3 et V24-4.
Interface : `lire_releves(dossier, reglages)` rend `{"profil", "reprise_le"}` de chaque
`<dossier>/<profil>/etat.json` ; `intensite_observee(general, etat, releves, reglages,
maintenant)` rend `(etat, raison)`. Le script de la routine prend `--releves <dossier>`.

Les relèves sont synthétiques, sous `tmp_path` : jamais `~/empire/releves`.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import pytest

from .aides import avec, carte, exemple, plan, routine_passage

MAINTENANT = dt.datetime(2026, 11, 20, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=1)))


def _iso(quand: dt.datetime) -> str:
    return quand.isoformat(timespec="seconds")


def _releve(dossier: Path, profil: str, reprise: dt.datetime | None, **plus) -> Path:
    """Le dossier d'une relève : `etat.json` (phase, reprise_le), plus une sauvegarde."""
    chemin = dossier / profil
    chemin.mkdir(parents=True, exist_ok=True)
    etat = {"phase": "cloturee", **plus}
    if reprise is not None:
        etat["reprise_le"] = _iso(reprise)
    (chemin / "etat.json").write_text(json.dumps(etat), encoding="utf-8")
    return chemin


def _obs(reglages: dict, **cles) -> dict:
    """L'exemple, où `controle.observation.<cle pointée>` vaut la valeur donnée."""
    r = reglages
    for cle, valeur in cles.items():
        r = avec(r, "controle.observation." + cle.replace("__", "."), valeur)
    return r


def _releves(*paires: tuple[str, dt.datetime]) -> list[dict]:
    return [{"profil": p, "reprise_le": _iso(q)} for p, q in paires]


# ---------------------------------------------------------------- V24-3, lire les relèves


def test_v24_3_lire_les_releves_rangees_sans_l_essai(controle, reglages, tmp_path):
    """V24-3 : chaque `etat.json` qui porte `reprise_le`, rangé par `reprise_le` ; l'essai
    (`profils.suffixe_essai`) et une relève sans reprise sont sautés."""
    dossier = tmp_path / "releves"
    _releve(dossier, "poste", MAINTENANT - dt.timedelta(days=2))
    _releve(dossier, "juriste", MAINTENANT - dt.timedelta(days=5))
    _releve(dossier, "chasseur-essai", MAINTENANT - dt.timedelta(days=1))
    _releve(dossier, "tresorier", None)
    rendu = controle.lire_releves(dossier, reglages)
    assert [x["profil"] for x in rendu] == ["juriste", "poste"]
    assert rendu[1]["reprise_le"] == _iso(MAINTENANT - dt.timedelta(days=2))


def test_v24_3_seul_etat_json_se_lit(controle, reglages, tmp_path):
    """V24-3 : une sauvegarde illisible et un journal invalide ne gênent pas la lecture."""
    dossier = tmp_path / "releves"
    chemin = _releve(dossier, "poste", MAINTENANT - dt.timedelta(days=2))
    (chemin / "journal.jsonl").write_text("{pas du json\n", encoding="utf-8")
    sauvegarde = chemin / "sauvegarde"
    sauvegarde.mkdir()
    archive = sauvegarde / "archive.tar"
    archive.write_bytes(b"TEMOIN")
    os.chmod(archive, 0)
    try:
        rendu = controle.lire_releves(dossier, reglages)
    finally:
        os.chmod(archive, 0o600)
    assert [x["profil"] for x in rendu] == ["poste"]


def test_v24_3_un_etat_illisible_est_refuse_nomme(controle, reglages, tmp_path):
    """V24-3 : un `etat.json` illisible lève `RefusControle`, qui le nomme ; un dossier absent
    rend une liste vide."""
    dossier = tmp_path / "releves"
    (dossier / "poste").mkdir(parents=True)
    (dossier / "poste" / "etat.json").write_text("{pas du json", encoding="utf-8")
    with pytest.raises(controle.RefusControle, match="etat.json"):
        controle.lire_releves(dossier, reglages)
    assert controle.lire_releves(tmp_path / "absent", reglages) == []


# ---------------------------------------------------------------- V24-3, l'intensité observée


def test_v24_3_apres_la_derniere_releve_un_cran_de_plus(controle, reglages):
    """V24-3, règle B : trois jours après la dernière relève (celle d'un autre profil), sous
    `1sem` et un cran, `normal` monte à `renforce`, `reduit` à `normal` ; la raison nomme la
    clé ; `arret` ne bouge pas."""
    releves = _releves(("poste", MAINTENANT - dt.timedelta(days=3)))
    for avant, apres in (
        ("normal", "renforce"),
        ("reduit", "normal"),
        ("arret", "arret"),
    ):
        etat, raison = controle.intensite_observee(
            "chasseur", avant, releves, reglages, MAINTENANT
        )
        assert etat == apres, avant
        if avant != "arret":
            assert "controle.observation.apres_derniere_releve" in raison


def test_v24_3_la_derniere_releve_est_celle_de_tous_les_profils(controle, reglages):
    """V24-3, règle B : la dernière relève, tous profils confondus : seule la plus récente
    ouvre la fenêtre ; une relève d'un mois ne monte rien."""
    anciennes = _releves(("poste", MAINTENANT - dt.timedelta(days=30)))
    assert controle.intensite_observee(
        "chasseur", "normal", anciennes, reglages, MAINTENANT
    ) == ("normal", None)
    recentes = anciennes + _releves(("juriste", MAINTENANT - dt.timedelta(days=6)))
    etat, _ = controle.intensite_observee(
        "chasseur", "normal", recentes, reglages, MAINTENANT
    )
    assert etat == "renforce"


def test_v24_3_duree_apres_derniere_releve_a_deux_valeurs(controle, reglages):
    """V24-3 (R39) : trois jours après la dernière relève, l'état monte sous `1sem`, pas sous
    `1j`."""
    releves = _releves(("poste", MAINTENANT - dt.timedelta(days=3)))
    r = _obs(reglages, apres_derniere_releve__duree="1j")
    assert controle.intensite_observee(
        "chasseur", "normal", releves, r, MAINTENANT
    ) == ("normal", None)
    assert (
        controle.intensite_observee(
            "chasseur", "normal", releves, reglages, MAINTENANT
        )[0]
        == "renforce"
    )


def test_v24_3_cran_intensite_a_deux_valeurs(controle, reglages):
    """V24-3 (R39) : `cran_intensite` 0 ne monte rien ; 2 monte `reduit` à `renforce` et
    plafonne `normal` à `renforce`."""
    releves = _releves(("poste", MAINTENANT - dt.timedelta(days=3)))
    zero = _obs(reglages, apres_derniere_releve__cran_intensite=0)
    assert controle.intensite_observee(
        "chasseur", "reduit", releves, zero, MAINTENANT
    ) == (
        "reduit",
        None,
    )
    deux = _obs(reglages, apres_derniere_releve__cran_intensite=2)
    for avant in ("reduit", "normal"):
        etat, _ = controle.intensite_observee(
            "chasseur", avant, releves, deux, MAINTENANT
        )
        assert etat == "renforce", avant


def test_v24_3_apres_sa_propre_releve_au_moins_renforce(controle, reglages):
    """V24-3, règle A : dans les 48 h de sa propre relève, `reduit` monte à `renforce`
    (`apres_releve.intensite`), même sans cran ; la raison nomme `apres_releve`. Sous
    `apres_releve.duree: 1h`, la règle A ne joue plus (R39)."""
    releves = _releves(("chasseur", MAINTENANT - dt.timedelta(hours=10)))
    sans_cran = _obs(reglages, apres_derniere_releve__cran_intensite=0)
    etat, raison = controle.intensite_observee(
        "chasseur", "reduit", releves, sans_cran, MAINTENANT
    )
    assert etat == "renforce"
    assert "controle.observation.apres_releve" in raison
    courte = _obs(sans_cran, apres_releve__duree="1h")
    assert controle.intensite_observee(
        "chasseur", "reduit", releves, courte, MAINTENANT
    ) == ("reduit", None)


def test_v24_3_apres_releve_intensite_a_deux_valeurs(controle, reglages):
    """V24-3 (R39) : sous `apres_releve.intensite: normal`, la règle A monte `reduit` à
    `normal`, pas plus."""
    releves = _releves(("chasseur", MAINTENANT - dt.timedelta(hours=10)))
    r = _obs(
        reglages,
        apres_derniere_releve__cran_intensite=0,
        apres_releve__intensite="normal",
    )
    etat, _ = controle.intensite_observee("chasseur", "reduit", releves, r, MAINTENANT)
    assert etat == "normal"


def test_v24_3_refus_nommes(controle, reglages):
    """V24-3 : `maintenant` sans fuseau, ou une durée hors de la forme du schéma, lève
    `RefusControle` ; la durée refusée nomme sa clé."""
    releves = _releves(("poste", MAINTENANT - dt.timedelta(days=3)))
    with pytest.raises(controle.RefusControle):
        controle.intensite_observee(
            "chasseur", "normal", releves, reglages, MAINTENANT.replace(tzinfo=None)
        )
    r = _obs(reglages, apres_derniere_releve__duree="une semaine")
    with pytest.raises(
        controle.RefusControle, match="controle.observation.apres_derniere_releve.duree"
    ):
        controle.intensite_observee("chasseur", "normal", releves, r, MAINTENANT)


# ---------------------------------------------------------------- V24-4, la routine


def _historique_normal(chemin: Path, general: str = "chasseur") -> None:
    ligne = {
        "horodatage": "2026-11-01T00:00:00Z",
        "type": "tirage",
        "general": general,
        "intensite": "normal",
        "raison": "départ d'essai",
        "graine": 1,
        "cartes": [],
    }
    chemin.write_text(json.dumps(ligne) + "\n", encoding="utf-8")


def _ligne_de(sortie: dict, general: str) -> dict:
    (ligne,) = [x for x in sortie["historique"] if x["general"] == general]
    return ligne


def test_v24_4_la_routine_releve_l_intensite_en_observation(banc, tmp_path):
    """V24-4 : `--releves`, la dernière relève il y a trois jours : la ligne de tirage du
    général porte `intensite: renforce`, `intensite_base: normal` et une raison qui nomme
    la règle d'observation. Sans `--releves`, `normal`, comme en C10."""
    _historique_normal(banc.historique)
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    releves = tmp_path / "releves"
    maintenant = dt.datetime.now().astimezone()
    _releve(releves, "poste", maintenant - dt.timedelta(days=3))
    sans = _ligne_de(plan(banc.lancer()), "chasseur")
    assert sans["intensite"] == "normal"
    observee = _ligne_de(plan(banc.lancer("--releves", str(releves))), "chasseur")
    assert observee["intensite"] == "renforce"
    assert observee["intensite_base"] == "normal"
    assert "controle.observation.apres_derniere_releve" in observee["raison"]


def test_v24_4_hors_de_la_duree_la_routine_ne_releve_rien(banc, tmp_path):
    """V24-4 : la dernière relève il y a dix jours (au-delà de `1sem`) : `normal`."""
    _historique_normal(banc.historique)
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    releves = tmp_path / "releves"
    _releve(releves, "poste", dt.datetime.now().astimezone() - dt.timedelta(days=10))
    ligne = _ligne_de(plan(banc.lancer("--releves", str(releves))), "chasseur")
    assert ligne["intensite"] == "normal"


def test_v24_4_le_depart_prend_intensite_base(controle, tmp_path):
    """V24-4 : une première ligne de tirage écrite en observation (`intensite: renforce`,
    `intensite_base: normal`) ne fige pas le départ : l'état relu est `normal`."""
    r = avec(exemple(), "controle.intensite_initiale_general", "normal")
    chemin = tmp_path / "historique.jsonl"
    ligne = {
        "horodatage": "2026-11-01T00:00:00Z",
        "type": "tirage",
        "general": "chasseur",
        "intensite": "renforce",
        "intensite_base": "normal",
        "raison": "controle.observation.apres_derniere_releve",
        "graine": 1,
        "cartes": [],
    }
    chemin.write_text(json.dumps(ligne) + "\n", encoding="utf-8")
    assert controle.etat(chemin, "chasseur", r) == "normal"
