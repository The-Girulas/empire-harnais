"""J2, A4-10 : la dépense, puis l'état d'un budget (l'avertissement, le plafond, l'exception), et
les essais à deux valeurs des clés `budget.*` de R39 (A4-11).

Critères : `[source privée]` du dépôt de la campagne, A4-10 et A4-11. Les
réglages passent par un dictionnaire, pas par `charger()`. Les flux sont synthétiques, sous
`tmp_path`.

L'interface tirée des critères : `evaluateur.depense(fichiers=, carte=None)` rend
`{"depense_usd": ..., "appels_sans_cout": ...}` ; `evaluateur.etat_budget(depense=, plafond=None,
estimation=None, reglages=)` rend `{"avertissement": bool, "issue": str | None, "exception":
bool}` ; un refus lève ValueError (TypeError admis pour ce qui n'est pas un nombre) et nomme ce
qu'il refuse.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest

from empire_harnais import evaluateur

BUDGET = {
    "avertissement": 0.9,
    "au_plafond": "rapport_partiel",
    "campagne": None,
    "facteur_exception": 2.0,
}


def reglages(**budget) -> dict:
    return {"budget": {**BUDGET, **budget}}


def etat(depense, plafond=None, estimation=None, **budget) -> dict:
    return evaluateur.etat_budget(
        depense=depense,
        plafond=plafond,
        estimation=estimation,
        reglages=reglages(**budget),
    )


def flux(dossier: Path, nom: str, lignes: list[dict]) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    fichier = dossier / nom
    fichier.write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes),
        encoding="utf-8",
    )
    return fichier


def appel(cout=None, carte=None) -> dict:
    ligne = {
        "ts": "2026-11-11T10:00:00.000+01:00",
        "profil": "controleur",
        "type": "appel_modele",
        "statut": "ok",
        "modele": "meta/muse-ember",
        "tokens_entree": 1000,
        "tokens_sortie": 100,
        "source": "post_api_request",
    }
    if cout is not None:
        ligne["cout_usd"] = cout
    if carte is not None:
        ligne["carte"] = carte
    return ligne


SESSION = {
    "ts": "2026-11-11T10:05:00.000+01:00",
    "type": "session",
    "statut": "finalisee",
    "cout_usd": 9.0,
    "source": "on_session_finalize",
}
OUTIL = {
    "ts": "2026-11-11T10:01:00.000+01:00",
    "type": "outil",
    "statut": "ok",
    "source": "post_tool_call",
}


def sans_accents(texte: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c)
    ).casefold()


# --------------------------------------------------------------------- la dépense


def test_a4_10_la_depense_ne_somme_que_les_appels_et_compte_a_part_ceux_sans_cout(
    tmp_path,
):
    """A4-10 : trois lignes `appel_modele`, dont deux avec un coût, et une ligne `session` avec un
    coût : la dépense est la somme des deux ; la ligne sans coût est comptée à part."""
    fichier = flux(
        tmp_path, "2026-11-11.jsonl", [appel(0.25), appel(0.5), appel(), SESSION, OUTIL]
    )
    r = evaluateur.depense(fichiers=[fichier])
    assert r["depense_usd"] == pytest.approx(0.75)
    assert r["appels_sans_cout"] == 1


def test_a4_10_la_depense_se_filtre_par_carte_et_lit_plusieurs_fichiers(tmp_path):
    """A4-10 : les `cout_usd` des seules lignes `appel_modele`, filtrées au besoin par `carte`."""
    un = flux(tmp_path, "2026-11-10.jsonl", [appel(0.25, "t_a"), appel(0.5, "t_b")])
    deux = flux(
        tmp_path,
        "2026-11-11.jsonl",
        [appel(1.0, "t_a"), appel(None, "t_a"), appel(2.0)],
    )
    tout = evaluateur.depense(fichiers=[un, deux])
    assert tout["depense_usd"] == pytest.approx(3.75) and tout["appels_sans_cout"] == 1
    carte = evaluateur.depense(fichiers=[un, deux], carte="t_a")
    assert (
        carte["depense_usd"] == pytest.approx(1.25) and carte["appels_sans_cout"] == 1
    )
    autre = evaluateur.depense(fichiers=[un, deux], carte="t_b")
    assert autre["depense_usd"] == pytest.approx(0.5) and autre["appels_sans_cout"] == 0


# --------------------------------------------------------------------- l'état du budget


def test_a4_10_l_avertissement_le_plafond_et_l_exception():
    """A4-10 : l'avertissement à `budget.avertissement` fois le plafond ; au plafond, l'issue
    `rapport_partiel`, jamais une clôture « finie » ; l'exception au-delà de
    `budget.facteur_exception` fois l'estimation."""
    sous = etat(50, plafond=100, estimation=100)
    assert sous == {**sous, "avertissement": False, "issue": None, "exception": False}
    pres = etat(95, plafond=100)
    assert pres["avertissement"] is True and pres["issue"] is None
    au = etat(100, plafond=100)
    assert au["avertissement"] is True and au["issue"] == "rapport_partiel"
    assert etat(250, plafond=100)["issue"] == "rapport_partiel"
    assert etat(200, estimation=100)["exception"] is False
    assert etat(201, estimation=100)["exception"] is True


def test_a4_10_sans_plafond_ni_campagne_ni_avertissement_ni_issue():
    """A4-10 : sans plafond donné, le plafond est `budget.campagne` ; nul, il n'y a ni plafond,
    ni avertissement, ni issue ; sans estimation, pas d'exception."""
    r = etat(1_000_000)
    assert (
        r["avertissement"] is False and r["issue"] is None and r["exception"] is False
    )


@pytest.mark.parametrize(
    "arguments, nomme",
    [
        pytest.param({"depense": -1, "plafond": 100}, "depense", id="depense-negative"),
        pytest.param({"depense": 10, "plafond": -5}, "plafond", id="plafond-negatif"),
        pytest.param(
            {"depense": 10, "estimation": -0.5}, "estimation", id="estimation-negative"
        ),
        pytest.param({"depense": "10", "plafond": 100}, "depense", id="depense-texte"),
        pytest.param({"depense": 10, "plafond": "100"}, "plafond", id="plafond-texte"),
        pytest.param(
            {"depense": 10, "estimation": "100"}, "estimation", id="estimation-texte"
        ),
    ],
)
def test_a4_10_un_nombre_negatif_ou_qui_n_en_est_pas_un_est_refuse_et_nomme(
    arguments, nomme
):
    """A4-10 : une dépense, un plafond ou une estimation négatifs, ou qui ne sont pas des
    nombres, sont refusés et nommés."""
    with pytest.raises((ValueError, TypeError)) as erreur:
        evaluateur.etat_budget(reglages=reglages(), **arguments)
    assert nomme in sans_accents(str(erreur.value))


# --------------------------------------------------------------------- A4-11, R39


def test_r39_budget__avertissement():
    """A4-11, `budget.avertissement`. Le même cas : dépense 60, plafond 100. Valeur 0,9 : pas
    d'avertissement. Valeur 0,5 : avertissement."""
    assert etat(60, plafond=100, avertissement=0.9)["avertissement"] is False
    assert etat(60, plafond=100, avertissement=0.5)["avertissement"] is True


def test_r39_budget__au_plafond():
    """A4-11, `budget.au_plafond`. Le même cas : dépense 100, plafond 100. Valeur
    `rapport_partiel` : issue `rapport_partiel`. Une autre chaîne : refusée par le code, erreur
    qui nomme la clé (le schéma n'admet que `rapport_partiel`)."""
    assert (
        etat(100, plafond=100, au_plafond="rapport_partiel")["issue"]
        == "rapport_partiel"
    )
    with pytest.raises(ValueError) as erreur:
        etat(100, plafond=100, au_plafond="cloture_finie")
    assert "budget.au_plafond" in str(erreur.value)


def test_r39_budget__campagne():
    """A4-11, `budget.campagne`. Le même cas : dépense 60, aucun plafond donné. Valeur nulle :
    ni avertissement ni issue. Valeur 50 : issue `rapport_partiel`."""
    nul = etat(60, campagne=None)
    assert nul["avertissement"] is False and nul["issue"] is None
    assert etat(60, campagne=50)["issue"] == "rapport_partiel"


def test_r39_budget__facteur_exception():
    """A4-11, `budget.facteur_exception`. Le même cas : dépense 170, estimation 100. Valeur 2,0 :
    pas d'exception. Valeur 1,5 : exception."""
    assert etat(170, estimation=100, facteur_exception=2.0)["exception"] is False
    assert etat(170, estimation=100, facteur_exception=1.5)["exception"] is True
