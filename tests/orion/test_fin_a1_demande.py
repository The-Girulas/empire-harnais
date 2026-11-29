"""A1-10 à A1-12 : une demande lancée depuis orion devient une carte (R52).

Spécification : `[source privée]` de la campagne. Le module
`empire_harnais.orion.demande` est importé à l'appel ; la voie native passe par une doublure
de `hermes_cli` posée dans `sys.modules`.
"""

from __future__ import annotations

import re
import sys

import pytest

from empire_harnais import config

from . import montage_fin_a1 as M


class Enregistreur:
    def __init__(self, rendu="t_0042"):
        self.appels = []
        self.rendu = rendu

    def __call__(self, *args, **kwargs):
        self.appels.append((args, kwargs))
        return self.rendu


def creer(reg, corps, creer_carte=None):
    return M.module("demande").creer(reg, corps, creer_carte=creer_carte)


# ---------------------------------------------------------------- A1-10


def test_a1_10_la_carte_assignee_a_l_orchestrateur(tmp_path):
    rec = Enregistreur()
    reg = M.reglages(tmp_path)
    rendu = creer(
        reg, {"titre": "  Trouver un dentiste  ", "texte": " Près de chez moi. "}, rec
    )
    cle = M.cle_attendue("Trouver un dentiste", "Près de chez moi.")
    assert rendu == {
        "carte": "t_0042",
        "cle": cle,
        "board": "default",
        "assigne": "default",
    }
    assert len(rec.appels) == 1
    args, kw = rec.appels[0]
    assert args == ()
    assert kw == {
        "board": "default",
        "title": "Trouver un dentiste",
        "body": f"Près de chez moi.\n\nOrigine : orion, clé {cle}",
        "assignee": "default",
        "created_by": "orion",
        "idempotency_key": cle,
    }
    assert re.fullmatch(r"orion:[0-9a-f]{32}", cle)


def test_a1_10_l_orchestrateur_a_deux_valeurs(tmp_path):
    rec = Enregistreur()
    reg = M.reglages(tmp_path, profils={"orchestrateur": "chef"})
    rendu = creer(reg, {"titre": "X"}, rec)
    assert rendu["assigne"] == "chef"
    assert rec.appels[0][1]["assignee"] == "chef"


def test_a1_10_le_board_a_deux_valeurs(tmp_path):
    rec = Enregistreur()
    socle = M.reglages(tmp_path, boards={"production": ["prod", "autre"]})
    assert creer(socle, {"titre": "X"}, rec)["board"] == "prod"
    nomme = M.reglages(tmp_path, {"demande": {"board": "autre"}})
    assert creer(nomme, {"titre": "X"}, rec)["board"] == "autre"
    assert [a[1]["board"] for a in rec.appels] == ["prod", "autre"]


def test_a1_10_sans_texte_la_seule_ligne_d_origine(tmp_path):
    rec = Enregistreur()
    rendu = creer(M.reglages(tmp_path), {"titre": "Appeler"}, rec)
    assert rec.appels[0][1]["body"] == f"Origine : orion, clé {rendu['cle']}"
    assert rendu["cle"] == M.cle_attendue("Appeler")


def test_a1_10_la_cle_stable_et_le_jeton(tmp_path):
    rec = Enregistreur()
    reg = M.reglages(tmp_path)
    a = creer(reg, {"titre": "Même", "texte": "chose"}, rec)["cle"]
    b = creer(reg, {"titre": " Même ", "texte": "chose  "}, rec)["cle"]
    c = creer(reg, {"titre": "Même", "texte": "chose", "jeton": "j-2"}, rec)["cle"]
    assert a == b
    assert c != a
    assert c == M.cle_attendue("Même", "chose", "j-2")


def test_a1_10_l_identifiant_rendu_en_texte(tmp_path):
    rendu = creer(M.reglages(tmp_path), {"titre": "X"}, Enregistreur(rendu=17))
    assert rendu["carte"] == "17"


def test_a1_10_le_corps_commence_par_la_demande(tmp_path):
    rec = Enregistreur()
    texte = "A" * 3000
    creer(M.reglages(tmp_path), {"titre": "Long", "texte": texte}, rec)
    assert rec.appels[0][1]["body"][:2000] == texte[:2000]


# ---------------------------------------------------------------- A1-11


@pytest.mark.parametrize(
    "corps",
    [
        "pas une table",
        ["titre"],
        {},
        {"texte": "sans titre"},
        {"titre": "   "},
        {"titre": 12},
        {"titre": "ok", "autre": 1},
        {"titre": "ok", "jeton": 3},
        {"titre": "ok", "jeton": "j" * 129},
        {"titre": "ok", "texte": 5},
    ],
)
def test_a1_11_corps_refuse(tmp_path, corps):
    rec = Enregistreur()
    with pytest.raises(ValueError):
        creer(M.reglages(tmp_path), corps, rec)
    assert rec.appels == []


def test_a1_11_les_longueurs_a_deux_valeurs(tmp_path):
    rec = Enregistreur()
    defaut = M.reglages(tmp_path)
    creer(defaut, {"titre": "Douze lettres", "texte": "Un texte long"}, rec)
    assert len(rec.appels) == 1
    court = M.reglages(tmp_path, {"demande": {"titre_max": 5, "corps_max": 5}})
    with pytest.raises(ValueError):
        creer(court, {"titre": "Douze lettres"}, rec)
    with pytest.raises(ValueError):
        creer(court, {"titre": "Court", "texte": "Un texte long"}, rec)
    creer(court, {"titre": "Court", "texte": "Bref"}, rec)
    assert len(rec.appels) == 2
    with pytest.raises(ValueError):
        creer(defaut, {"titre": "T" * 201}, rec)
    with pytest.raises(ValueError):
        creer(defaut, {"titre": "T", "texte": "x" * 4001}, rec)
    assert len(rec.appels) == 2


@pytest.mark.parametrize("champ", ["titre", "texte"])
def test_a1_11_un_secret_refuse_sans_le_recopier(tmp_path, champ):
    rec = Enregistreur()
    secret = M.faux_secret()
    corps = {"titre": "Une demande", champ: f"voici {secret} fin"}
    with pytest.raises(ValueError) as exc:
        creer(M.reglages(tmp_path), corps, rec)
    assert secret not in str(exc.value)
    assert rec.appels == []


@pytest.mark.parametrize(
    ("ajout", "cle"),
    [
        ({"demande": {"titre_max": 0}}, "orion.demande.titre_max"),
        ({"demande": {"corps_max": False}}, "orion.demande.corps_max"),
    ],
)
def test_a1_11_reglage_de_la_demande_refuse(tmp_path, ajout, cle):
    rec = Enregistreur()
    with pytest.raises(config.ReglagesInvalides) as exc:
        creer(M.reglages(tmp_path, ajout), {"titre": "X"}, rec)
    assert cle in str(exc.value)
    assert rec.appels == []


# ---------------------------------------------------------------- A1-12


def test_a1_12_la_voie_native(tmp_path, monkeypatch):
    kanban = M.installer_hermes(monkeypatch)
    reg = M.reglages(tmp_path, boards={"production": ["prod"]})
    rendu = creer(reg, {"titre": "Réserver", "texte": "Le train de 9 h."})
    cle = M.cle_attendue("Réserver", "Le train de 9 h.")
    assert rendu == {
        "carte": "t_0001",
        "cle": cle,
        "board": "prod",
        "assigne": "default",
    }
    assert [c["board"] for c in kanban.connexions] == ["prod"]
    assert kanban.connexions[0]["conn"].ferme is True
    assert kanban.creations == [
        {
            "title": "Réserver",
            "body": f"Le train de 9 h.\n\nOrigine : orion, clé {cle}",
            "assignee": "default",
            "created_by": "orion",
            "idempotency_key": cle,
            "board": "prod",
            "_conn_board": "prod",
        }
    ]


def test_a1_12_deux_fois_la_meme_carte(tmp_path, monkeypatch):
    kanban = M.installer_hermes(monkeypatch)
    reg = M.reglages(tmp_path)
    a = creer(reg, {"titre": "Double clic"})
    b = creer(reg, {"titre": "Double clic"})
    c = creer(reg, {"titre": "Double clic", "jeton": "deuxieme"})
    assert a["carte"] == b["carte"] == "t_0001"
    assert c["carte"] == "t_0002"
    assert len(kanban.creations) == 3


def test_a1_12_hermes_n_est_pas_importe_a_l_import(monkeypatch):
    monkeypatch.delitem(sys.modules, "hermes_cli", raising=False)
    monkeypatch.delitem(sys.modules, "hermes_cli.kanban_db", raising=False)
    monkeypatch.delitem(sys.modules, "hermes_cli.kanban_db_connect", raising=False)
    monkeypatch.delitem(sys.modules, "empire_harnais.orion.demande", raising=False)
    M.module("demande")
    assert "hermes_cli" not in sys.modules
