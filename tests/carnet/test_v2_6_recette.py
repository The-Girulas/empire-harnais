"""V2-6 : le registre de recette d'une campagne, en JSON (EX-233, P15).

Critères V26-11 et V26-10 (sous-commandes `recette`) de
[source privée]. Tout part en échec ; l'exécutant ne
fait que proposer ; seul le Contrôleur valide ; P6, P7 et P8 se calculent sur le registre ; un
budget épuisé n'est pas une fin.
"""

from __future__ import annotations

import copy
import inspect
import json
from pathlib import Path

import pytest

from .conftest import PREUVE_RELATIVE, charger, lancer

CONTROLEUR = "verificateur"
REGLAGES = {"profils": {"controleur": CONTROLEUR}}
ELEMENTS = [
    {
        "id": "R1",
        "exigence": "Le module rend une liste vide",
        "verification": "pytest -q tests/r1",
    },
    {
        "id": "R2",
        "exigence": "La doc nomme la clé",
        "verification": "relecture de docs/cle.md",
    },
]
PREUVE = {"nature": "commande", "commande": "pytest -q tests/r1", "sortie": "3 passed"}


def charger_v26(nom: str):
    """Un module de V2-6 ; un échec nommé s'il n'existe pas encore."""
    import importlib

    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        pytest.fail(f"module absent : {e.name} (V2-6 n'est pas encore construit)")


@pytest.fixture
def RR():
    return charger_v26("empire_harnais.carnet.recette")


@pytest.fixture
def C():
    return charger()


@pytest.fixture
def base(tmp_path) -> Path:
    (tmp_path / PREUVE_RELATIVE).parent.mkdir(parents=True)
    (tmp_path / PREUVE_RELATIVE).write_text("3 passed\n", encoding="utf-8")
    return tmp_path


def raisons(e) -> str:
    return "\n".join(e.value.raisons)


def tout_tenu(RR, base):
    r = RR.nouveau("camp_1", ELEMENTS)
    for el in ELEMENTS:
        r = RR.proposer(r, el["id"], preuve=PREUVE, par="executant", base=base)
        r = RR.valider(r, el["id"], par=CONTROLEUR, reglages=REGLAGES)
    return r


# ---------------------------------------------------------------- la forme et la naissance


def test_v26_11_tout_part_en_echec(RR, base):
    r = RR.nouveau("camp_1", ELEMENTS)
    assert list(r) == ["version", "campagne", "elements", "acceptation"]
    assert r["version"] == 1 and r["campagne"] == "camp_1" and r["acceptation"] is None
    assert [e["id"] for e in r["elements"]] == ["R1", "R2"]
    for e in r["elements"]:
        assert set(e) == {
            "id",
            "exigence",
            "verification",
            "statut",
            "preuve",
            "propose_par",
            "verificateur",
        }
        assert e["statut"] == "en_echec"
        assert (
            e["preuve"] is None
            and e["propose_par"] is None
            and e["verificateur"] is None
        )
    assert RR.controler_registre(r, base=base, reglages=REGLAGES) == []


@pytest.mark.parametrize(
    "elements",
    [
        [],
        [ELEMENTS[0], dict(ELEMENTS[0])],
        [{"id": "R1", "exigence": " ", "verification": "x"}],
        [{"id": "R 1", "exigence": "x", "verification": "x"}],
        [{"id": "R1", "exigence": "x"}],
    ],
)
def test_v26_11_une_naissance_fautive_est_refusee(RR, C, elements):
    with pytest.raises(C.CarnetRefuse):
        RR.nouveau("camp_1", elements)


def fautif(RR, quoi):
    r = RR.nouveau("camp_1", ELEMENTS)
    r = copy.deepcopy(r)
    quoi(r)
    return r


@pytest.mark.parametrize(
    "changer,mot",
    [
        (lambda r: r.update(autre=1), "autre"),
        (lambda r: r.update(version=2), "version"),
        (lambda r: r["elements"][0].update(note="x"), "R1"),
        (lambda r: r["elements"][1].update(statut="fait"), "R2"),
        (lambda r: r["elements"][0].update(statut="propose"), "R1"),
        (lambda r: r["elements"][0].update(statut="tenu", preuve=PREUVE, propose_par="x"), "R1"),
        (
            lambda r: r["elements"][0].update(
                statut="propose", preuve={"nature": "fichier", "chemin": "absent.txt"}, propose_par="x"
            ),
            "R1",
        ),
        (lambda r: r.update(acceptation={"ts": "2026-11-18T10:00:00", "par": "x"}), "acceptation"),
    ],
)  # fmt: skip
def test_v26_11_le_controle_nomme_ce_qu_il_refuse(RR, base, changer, mot):
    r = fautif(RR, changer)
    lignes = RR.controler_registre(r, base=base, reglages=REGLAGES)
    assert lignes and any(mot in x for x in lignes)


# ---------------------------------------------------------------- proposer, valider, rejeter


def test_v26_11_l_executant_propose_sans_changer_le_registre(RR, base):
    r = RR.nouveau("camp_1", ELEMENTS)
    garde = copy.deepcopy(r)
    r2 = RR.proposer(
        r,
        "R1",
        preuve={"nature": "fichier", "chemin": PREUVE_RELATIVE},
        par="executant",
        base=base,
    )
    assert r == garde
    e = r2["elements"][0]
    assert (
        e["statut"] == "propose"
        and e["propose_par"] == "executant"
        and e["verificateur"] is None
    )
    assert RR.controler_registre(r2, base=base, reglages=REGLAGES) == []


def test_v26_11_aucun_parametre_ne_pose_tenu(RR):
    for nom in ("proposer", "nouveau"):
        assert "statut" not in inspect.signature(getattr(RR, nom)).parameters


def test_v26_11_une_preuve_refusee_ou_un_tenu_ne_se_propose_pas(RR, C, base):
    r = RR.nouveau("camp_1", ELEMENTS)
    with pytest.raises(C.CarnetRefuse) as e:
        RR.proposer(
            r,
            "R1",
            preuve={"nature": "fichier", "chemin": "absent.txt"},
            par="x",
            base=base,
        )
    assert "R1" in raisons(e)
    tenu = tout_tenu(RR, base)
    with pytest.raises(C.CarnetRefuse):
        RR.proposer(tenu, "R1", preuve=PREUVE, par="x", base=base)
    with pytest.raises(C.CarnetRefuse):
        RR.proposer(r, "R9", preuve=PREUVE, par="x", base=base)


def test_v26_11_seul_le_controleur_valide(RR, C, base):
    r = RR.proposer(
        RR.nouveau("camp_1", ELEMENTS), "R1", preuve=PREUVE, par="executant", base=base
    )
    with pytest.raises(C.CarnetRefuse) as e:
        RR.valider(r, "R1", par="executant", reglages=REGLAGES)
    assert "profils.controleur" in raisons(e)
    with pytest.raises(C.CarnetRefuse) as e:
        RR.valider(r, "R1", par=CONTROLEUR, reglages={"profils": {"controleur": None}})
    assert "profils.controleur" in raisons(e)
    garde = copy.deepcopy(r)
    v = RR.valider(r, "R1", par=CONTROLEUR, reglages=REGLAGES)
    assert r == garde
    assert (
        v["elements"][0]["statut"] == "tenu"
        and v["elements"][0]["verificateur"] == CONTROLEUR
    )
    assert RR.controler_registre(v, base=base, reglages=REGLAGES) == []


def test_v26_11_un_en_echec_ne_se_valide_pas(RR, C):
    r = RR.nouveau("camp_1", ELEMENTS)
    with pytest.raises(C.CarnetRefuse):
        RR.valider(r, "R1", par=CONTROLEUR, reglages=REGLAGES)


def test_v26_11_un_tenu_d_un_autre_verificateur_est_refuse_au_controle(RR, base):
    v = tout_tenu(RR, base)
    autre = {"profils": {"controleur": "un_autre"}}
    assert any("R1" in x for x in RR.controler_registre(v, base=base, reglages=autre))


def test_v26_11_le_controleur_rejette(RR, C, base):
    r = RR.proposer(
        RR.nouveau("camp_1", ELEMENTS), "R1", preuve=PREUVE, par="executant", base=base
    )
    with pytest.raises(C.CarnetRefuse):
        RR.rejeter(r, "R1", par="executant", reglages=REGLAGES)
    rj = RR.rejeter(r, "R1", par=CONTROLEUR, reglages=REGLAGES)
    e = rj["elements"][0]
    assert (
        e["statut"] == "en_echec" and e["preuve"] is None and e["propose_par"] is None
    )


# ---------------------------------------------------------------- l'acceptation et le bilan


def test_v26_11_l_acceptation_attend_tout_tenu(RR, C, base):
    r = RR.proposer(
        RR.nouveau("camp_1", ELEMENTS), "R1", preuve=PREUVE, par="executant", base=base
    )
    with pytest.raises(C.CarnetRefuse):
        RR.accepter(r, par="principal", ts="2026-11-18T10:00:00+01:00")
    a = RR.accepter(
        tout_tenu(RR, base), par="principal", ts="2026-11-18T10:00:00+01:00"
    )
    assert a["acceptation"] == {"ts": "2026-11-18T10:00:00+01:00", "par": "principal"}


def test_v26_11_le_bilan_et_les_portes(RR, base):
    r = RR.nouveau("camp_1", ELEMENTS)
    b = RR.bilan(r)
    assert b == {
        "total": 2,
        "en_echec": 2,
        "propose": 0,
        "tenu": 0,
        "P6": False,
        "P7": False,
        "P8": False,
        "fini": False,
        "lacunes": ["R1", "R2"],
    }
    r = RR.proposer(r, "R1", preuve=PREUVE, par="executant", base=base)
    r = RR.proposer(r, "R2", preuve=PREUVE, par="executant", base=base)
    b = RR.bilan(r)
    assert (b["propose"], b["P6"], b["P7"], b["lacunes"]) == (
        2,
        True,
        False,
        ["R1", "R2"],
    )
    r = RR.valider(r, "R1", par=CONTROLEUR, reglages=REGLAGES)
    r = RR.valider(r, "R2", par=CONTROLEUR, reglages=REGLAGES)
    b = RR.bilan(r)
    assert (b["tenu"], b["P7"], b["P8"], b["fini"], b["lacunes"]) == (
        2,
        True,
        False,
        False,
        [],
    )
    a = RR.accepter(r, par="principal", ts="2026-11-18T10:00:00+01:00")
    assert RR.bilan(a)["P8"] is True and RR.bilan(a)["fini"] is True


def test_v26_11_un_budget_epuise_n_est_pas_une_fin(RR, base):
    r = RR.proposer(
        RR.nouveau("camp_1", ELEMENTS), "R1", preuve=PREUVE, par="executant", base=base
    )
    epuise = RR.bilan(r, budget_epuise=True)
    assert epuise["fini"] is False and epuise["lacunes"] == ["R1", "R2"]
    assert epuise == RR.bilan(r, budget_epuise=False)


def test_v26_11_lire_et_ecrire_d_un_seul_tenant(RR, base, tmp_path):
    dossier = tmp_path / "registres"
    dossier.mkdir()
    chemin = dossier / "recette.json"
    r = tout_tenu(RR, base)
    RR.ecrire_registre(chemin, r)
    assert RR.lire_registre(chemin) == r
    r2 = RR.rejeter(
        RR.proposer(
            RR.nouveau("camp_1", ELEMENTS), "R1", preuve=PREUVE, par="e", base=base
        ),
        "R1",
        par=CONTROLEUR,
        reglages=REGLAGES,
    )
    RR.ecrire_registre(chemin, r2)
    assert RR.lire_registre(chemin) == r2
    assert sorted(p.name for p in dossier.iterdir()) == ["recette.json"]


# ---------------------------------------------------------------- V26-10, les sous-commandes


def poser(RR, dossier: Path, registre) -> Path:
    chemin = dossier / "recette.json"
    RR.ecrire_registre(chemin, registre)
    return chemin


def test_v26_10_recette_bilan(RR, base, capsys):
    chemin = poser(RR, base, RR.nouveau("camp_1", ELEMENTS))
    assert lancer(["carnet", "recette", "bilan", str(chemin)]) == 1
    assert json.loads(capsys.readouterr().out)["lacunes"] == ["R1", "R2"]
    fini = RR.accepter(
        tout_tenu(RR, base), par="principal", ts="2026-11-18T10:00:00+01:00"
    )
    poser(RR, base, fini)
    assert lancer(["carnet", "recette", "bilan", str(chemin)]) == 0
    assert json.loads(capsys.readouterr().out)["fini"] is True


def test_v26_10_recette_controler(RR, base, capsys):
    chemin = poser(RR, base, RR.nouveau("camp_1", ELEMENTS))
    assert lancer(["carnet", "recette", "controler", str(chemin)]) == 0
    casse = RR.nouveau("camp_1", ELEMENTS)
    casse = copy.deepcopy(casse)
    casse["elements"][1]["statut"] = "fait"
    chemin.write_text(json.dumps(casse), encoding="utf-8")
    capsys.readouterr()
    assert lancer(["carnet", "recette", "controler", str(chemin)]) == 1
    assert "R2" in capsys.readouterr().out


def test_v26_10_recette_proposer_puis_valider(RR, base):
    chemin = poser(RR, base, RR.nouveau("camp_1", ELEMENTS))
    preuve = json.dumps(PREUVE)
    code = lancer(
        [
            "carnet",
            "recette",
            "proposer",
            str(chemin),
            "R1",
            "--preuve",
            preuve,
            "--par",
            "executant",
        ]
    )
    assert code == 0
    assert RR.lire_registre(chemin)["elements"][0]["statut"] == "propose"
    avant = chemin.read_bytes()
    refus = lancer(
        [
            "carnet",
            "recette",
            "valider",
            str(chemin),
            "R1",
            "--par",
            "executant",
            "--controleur",
            CONTROLEUR,
        ]
    )
    assert refus == 1 and chemin.read_bytes() == avant
    ok = lancer(
        [
            "carnet",
            "recette",
            "valider",
            str(chemin),
            "R1",
            "--par",
            CONTROLEUR,
            "--controleur",
            CONTROLEUR,
        ]
    )
    assert ok == 0
    assert RR.lire_registre(chemin)["elements"][0]["statut"] == "tenu"


def test_v26_10_recette_proposer_refuse_laisse_le_fichier(RR, base):
    chemin = poser(RR, base, RR.nouveau("camp_1", ELEMENTS))
    avant = chemin.read_bytes()
    mauvaise = json.dumps({"nature": "fichier", "chemin": "absent.txt"})
    code = lancer(
        [
            "carnet",
            "recette",
            "proposer",
            str(chemin),
            "R1",
            "--preuve",
            mauvaise,
            "--par",
            "e",
        ]
    )
    assert code == 1 and chemin.read_bytes() == avant


def test_v26_10_recette_un_fichier_illisible_rend_2(RR, base, capsys):
    casse = base / "casse.json"
    casse.write_text("{pas du json", encoding="utf-8")
    assert lancer(["carnet", "recette", "bilan", str(casse)]) == 2
    assert lancer(["carnet", "recette", "controler", str(base / "absent.json")]) == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err and "invalid choice" not in err
