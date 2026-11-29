"""V20-11 : la carte d'une demande porte les choix comme souhaits (R52 ; EX-556, Q46).

Spécification : `[source privée]` de la campagne. Le module
`empire_harnais.orion.demande` est importé à l'appel ; la route passe par les doublures de
`fastapi` et de `hermes_cli` d'A1.
"""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from empire_harnais import config

from . import montage_fin_a1 as M


class Enregistreur:
    def __init__(self):
        self.appels = []

    def __call__(self, *args, **kwargs):
        self.appels.append((args, kwargs))
        return "t_0099"


def creer(reg, corps, rec):
    return M.module("demande").creer(reg, corps, creer_carte=rec)


def cle_v20(titre: str, texte: str = "", jeton: str = "", souhaits=()) -> str:
    brut = json.dumps(
        {"titre": titre, "texte": texte, "jeton": jeton, "souhaits": list(souhaits)},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return "orion:" + hashlib.sha256(brut).hexdigest()[:32]


def test_v20_11_les_souhaits_dans_la_cle_et_le_corps(tmp_path):
    rec = Enregistreur()
    corps = {"titre": " Un dentiste ", "texte": " Près d'ici. ", "jeton": "j1",
             "souhaits": ["  le matin ", "pas le lundi"]}  # fmt: skip
    rendu = creer(M.reglages(tmp_path), corps, rec)
    cle = cle_v20("Un dentiste", "Près d'ici.", "j1", ["le matin", "pas le lundi"])
    assert rendu == {
        "carte": "t_0099",
        "cle": cle,
        "board": "default",
        "assigne": "default",
    }
    ((args, kw),) = rec.appels
    assert args == ()
    assert kw["idempotency_key"] == cle
    assert kw["body"] == (
        "Près d'ici.\n\nSouhaits :\n- le matin\n- pas le lundi\n\n"
        f"Origine : orion, clé {cle}"
    )
    assert kw["title"] == "Un dentiste"


def test_v20_11_sans_texte_les_souhaits_ouvrent_le_corps(tmp_path):
    rec = Enregistreur()
    creer(M.reglages(tmp_path), {"titre": "T", "souhaits": ["vite"]}, rec)
    cle = cle_v20("T", souhaits=["vite"])
    assert (
        rec.appels[0][1]["body"]
        == f"Souhaits :\n- vite\n\nOrigine : orion, clé {cle}"
    )


def test_v20_11_une_liste_vide_vaut_l_absence(tmp_path):
    rec = Enregistreur()
    rendu = creer(
        M.reglages(tmp_path), {"titre": "T", "texte": "x", "souhaits": []}, rec
    )
    cle = M.cle_attendue("T", "x")
    assert rendu["cle"] == cle
    assert rec.appels[0][1]["body"] == f"x\n\nOrigine : orion, clé {cle}"


def test_v20_11_l_ordre_des_souhaits_compte(tmp_path):
    reg = M.reglages(tmp_path)
    a = creer(reg, {"titre": "T", "souhaits": ["un", "deux"]}, Enregistreur())["cle"]
    b = creer(reg, {"titre": "T", "souhaits": ["un", "deux"]}, Enregistreur())["cle"]
    c = creer(reg, {"titre": "T", "souhaits": ["deux", "un"]}, Enregistreur())["cle"]
    assert a == b != c


REFUSEES = [
    ("pas une liste", "le matin"),
    ("un nombre", [3]),
    ("vide", ["   "]),
    ("trop long", ["abcdef"]),
    ("trop nombreux", ["a", "b"]),
]


@pytest.mark.parametrize("cas,souhaits", REFUSEES, ids=[r[0] for r in REFUSEES])
def test_v20_11_les_souhaits_refuses(tmp_path, cas, souhaits):
    rec = Enregistreur()
    reg = M.reglages(tmp_path, {"demande": {"titre_max": 5, "souhaits_max": 1}})
    creer(reg, {"titre": "T", "souhaits": ["abcde"]}, Enregistreur())  # la forme admise
    with pytest.raises(ValueError):
        creer(reg, {"titre": "T", "souhaits": souhaits}, rec)
    assert rec.appels == []


def test_v20_11_un_souhait_secret_refuse_sans_le_recopier(tmp_path):
    rec = Enregistreur()
    secret = M.faux_secret()
    creer(M.reglages(tmp_path), {"titre": "T", "souhaits": ["clé"]}, Enregistreur())
    with pytest.raises(ValueError) as exc:
        creer(M.reglages(tmp_path), {"titre": "T", "souhaits": [f"clé {secret}"]}, rec)
    assert secret not in str(exc.value)
    assert rec.appels == []


def test_v20_11_vingt_souhaits_par_defaut(tmp_path):
    reg = M.reglages(tmp_path)
    creer(reg, {"titre": "T", "souhaits": [f"s{i}" for i in range(20)]}, Enregistreur())
    rec = Enregistreur()
    with pytest.raises(ValueError):
        creer(reg, {"titre": "T", "souhaits": [f"s{i}" for i in range(21)]}, rec)
    assert rec.appels == []


@pytest.mark.parametrize("valeur", [0, True, "3"])
def test_v20_12_souhaits_max_refuse(tmp_path, valeur):
    reg = M.reglages(tmp_path, {"demande": {"souhaits_max": valeur}})
    with pytest.raises(
        config.ReglagesInvalides, match=re.escape("orion.demande.souhaits_max")
    ):
        creer(reg, {"titre": "T"}, Enregistreur())


def test_v20_11_la_route_passe_les_souhaits(tmp_path, monkeypatch):
    kanban = M.installer_hermes(monkeypatch)
    reg = M.reglages(tmp_path)
    monkeypatch.setattr(M.module("api"), "reglages", lambda chemin=None: reg)
    mod = M.charger_plugin_api(monkeypatch)
    rendu = M.appeler(
        M.route(mod, "POST", "/demande"),
        {"titre": "Un rendez-vous", "souhaits": ["le soir"]},
    )
    cle = cle_v20("Un rendez-vous", souhaits=["le soir"])
    assert rendu["cle"] == cle
    assert (
        kanban.creations[0]["body"]
        == f"Souhaits :\n- le soir\n\nOrigine : orion, clé {cle}"
    )
