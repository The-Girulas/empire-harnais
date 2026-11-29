"""P3-7 à P3-10 · Le journal unique se rejoue (R95, EX-076).

Critères : [source privée].
"""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

import pytest
import yaml

from .conftest import Instance, module, releve

ETAT_ATTENDU = {
    "cartes": {
        "campagne": {
            "c1": {"statut": "done", "etat": "terminee", "etape": 11},
            "c2": {"statut": "running", "etat": "prise", "etape": 4},
            "c3": {"statut": None, "etat": "terminee", "etape": None},
            "c4": {"statut": "archived", "etat": None, "etape": None},
            "c9": {"statut": None, "etat": "creee", "etape": None},
        }
    },
    "depenses": {"poste": 0.3, "sans_profil": 0.05},
    "irreversibles": {"poste": 1, "juriste": 1, "sans_profil": 1},
    "portes": {"P7": 2, "P4": 1},
}


def monter(instance: Instance) -> None:
    b = instance.board("campagne")
    b.carte("c1", "un", statut="done")
    b.carte("c2", "deux", statut="running")
    b.carte("c4", "quatre", statut="archived")
    instance.board("autre").carte("a1", "hors campagne", statut="done")
    carte = {"type": "carte", "source": "task_events", "board": "campagne"}
    # Écrite après, mais plus tôt : « dernière » suit le ts, pas l'ordre du fichier.
    instance.ligne("2026-11-10", ts="2026-11-10T10:00:00+01:00", carte="c1",
                   statut="prise", profil="poste", **carte)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T12:00:00+01:00", carte="c1",
                   statut="terminee", etape=11, **carte)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T11:00:00+01:00", carte="c1",
                   statut="bloquee", **carte)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T09:00:00+00:00", carte="c9",
                   statut="creee", **carte)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T09:30:00+00:00", type="carte",
                   source="task_events", board="autre", carte="a1", statut="terminee")  # fmt: skip
    # L'étape vient de la dernière ligne qui en porte une, quel que soit son type.
    instance.ligne("2026-11-09", ts="2026-11-09T09:00:00+00:00", carte="c2",
                   statut="prise", etape=3, **carte)  # fmt: skip
    instance.ligne("2026-11-09", ts="2026-11-09T10:00:00+00:00", type="outil",
                   source="post_tool_call", statut="ok", board="campagne", carte="c2",
                   etape=4, outil="terminal", profil="poste")  # fmt: skip
    # Même ts dans deux fichiers : le nom du fichier départage.
    instance.ligne("2026-11-12", ts="2026-11-12T08:00:00+00:00", carte="c3",
                   statut="prise", **carte)  # fmt: skip
    instance.ligne("2026-11-13", ts="2026-11-12T08:00:00+00:00", carte="c3",
                   statut="terminee", **carte)  # fmt: skip
    # Les dépenses, les gestes irréversibles permis, les portes qui bloquent.
    appel = {"type": "appel_modele", "source": "post_api_request", "statut": "ok"}
    instance.ligne("2026-11-10", ts="2026-11-10T13:00:00+01:00", profil="poste",
                   cout_usd=0.1, **appel)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T13:01:00+01:00", profil="poste",
                   cout_usd=0.2, **appel)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T13:02:00+01:00", cout_usd=0.05, **appel)
    irr = {"type": "irreversible", "source": "irreversible", "outil": "terminal"}
    instance.ligne("2026-11-10", ts="2026-11-10T14:00:00+01:00", profil="poste",
                   statut="permis_go", **irr)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T14:01:00+01:00", profil="poste",
                   statut="bloque", **irr)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T14:02:00+01:00", profil="juriste",
                   statut="permis_exception", **irr)  # fmt: skip
    instance.ligne("2026-11-10", ts="2026-11-10T14:03:00+01:00",
                   statut="permis_autorisation", **irr)  # fmt: skip
    porte = {"type": "porte", "source": "pre_tool_call", "statut": "bloque"}
    instance.ligne("2026-11-11", ts="2026-11-11T08:00:00+01:00", porte="P7", **porte)
    instance.ligne("2026-11-11", ts="2026-11-11T08:01:00+01:00", porte="P7", **porte)
    instance.ligne("2026-11-11", ts="2026-11-11T08:02:00+01:00", porte="P4", **porte)
    # Deux lignes qui n'entrent pas dans l'état.
    instance.brut("2026-11-11", "pas du json")
    instance.ligne("2026-11-11", type="porte", source="pre_tool_call", statut="bloque",
                   porte="P7")  # fmt: skip
    # Un fichier qui n'est pas un jour du flux n'est pas lu.
    (instance.flux / "notes.jsonl").write_text(
        json.dumps({"ts": "2026-11-10T09:00:00+00:00", "type": "porte",
                    "source": "pre_tool_call", "statut": "bloque", "porte": "P9"}) + "\n",
        encoding="utf-8",
    )  # fmt: skip


def tenu(instance: Instance, etat: dict | None = None) -> Path:
    chemin = instance.empire / "etat" / "campagne.json"
    if etat is not None:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    instance.regler("tracabilite.rejeu.tenu", str(chemin))
    return chemin


# ---------------------------------------------------------------- P3-7, l'état recalculé


def test_fin_p3_7_etat_recalcule(instance: Instance) -> None:
    monter(instance)
    assert module().calculer_etat(instance.reglages) == ETAT_ATTENDU


def test_fin_p3_7_deux_calculs_egaux_et_independants_de_l_etat_tenu(
    instance: Instance,
) -> None:
    monter(instance)
    premier = module().calculer_etat(instance.reglages)
    tenu(instance, {"cartes": {"campagne": {"c1": {"statut": "faux"}}}})
    assert module().calculer_etat(instance.reglages) == premier


def test_fin_p3_7_etat_en_json(instance: Instance) -> None:
    monter(instance)
    etat = module().calculer_etat(instance.reglages)
    assert json.loads(json.dumps(etat)) == etat


# ---------------------------------------------------------------- P3-8, le diff


def test_fin_p3_8_egaux() -> None:
    assert module().comparer(ETAT_ATTENDU, json.loads(json.dumps(ETAT_ATTENDU))) == []


def test_fin_p3_8_ecarts_tries_a_leur_niveau() -> None:
    tenu_ = {"a": {"b": 1, "c": 2}, "d": 1.0000001, "z": {"y": 1}, "n": 1}
    calcule = {"a": {"b": 1.0, "c": 3, "e": {"x": 1}}, "d": 1.0, "n": 1}
    assert module().comparer(tenu_, calcule) == [
        {"chemin": ["a", "c"], "sorte": "different", "tenu": 2, "calcule": 3},
        {"chemin": ["a", "e"], "sorte": "absent_du_tenu", "tenu": None,
         "calcule": {"x": 1}},
        {"chemin": ["z"], "sorte": "absent_du_calcul", "tenu": {"y": 1},
         "calcule": None},
    ]  # fmt: skip


def test_fin_p3_8_nombres_a_un_millionieme() -> None:
    assert module().comparer({"x": 0.3}, {"x": 0.1 + 0.2}) == []
    assert module().comparer({"x": 0.3}, {"x": 0.31}) != []


# ---------------------------------------------------------------- P3-9, le rejeu


def test_fin_p3_9_tenir_puis_rejouer_nul(instance: Instance) -> None:
    monter(instance)
    cible = tenu(instance)
    rendu = module().tenir(instance.reglages)
    assert Path(rendu) == cible
    texte = cible.read_text(encoding="utf-8")
    assert json.loads(texte) == ETAT_ATTENDU
    ordre = json.loads(texte, object_pairs_hook=OrderedDict)
    assert list(ordre) == sorted(ordre)
    rapport = module().rejouer(instance.reglages)
    assert rapport["ecarts"] == []
    assert rapport["calcule"] == ETAT_ATTENDU
    assert rapport["lignes_illisibles"] == 2


def test_fin_p3_9_derive_du_tenu_et_son_diff(instance: Instance) -> None:
    monter(instance)
    tenu(instance)
    module().tenir(instance.reglages)
    instance.ligne("2026-11-14", ts="2026-11-14T08:00:00+00:00", type="carte",
                   source="task_events", board="campagne", carte="c2",
                   statut="bloquee")  # fmt: skip
    rapport = module().rejouer(instance.reglages)
    assert rapport["ecarts"] == [
        {"chemin": ["cartes", "campagne", "c2", "etat"], "sorte": "different",
         "tenu": "prise", "calcule": "bloquee"},
    ]  # fmt: skip


def test_fin_p3_9_ecart_explique(instance: Instance) -> None:
    monter(instance)
    tenu(instance)
    module().tenir(instance.reglages)
    instance.ligne("2026-11-14", ts="2026-11-14T08:00:00+00:00", type="carte",
                   source="task_events", board="campagne", carte="c2",
                   statut="bloquee")  # fmt: skip
    chemin = instance.ecrire(
        "recette/explications.yaml",
        yaml.safe_dump(
            {"rejeu": {"cartes/campagne/c2/etat": "tenu avant le blocage",
                       "cartes/campagne/c1/etat": "sans écart"}},
            allow_unicode=True,
        ),
    )  # fmt: skip
    instance.regler("tracabilite.explications", str(chemin))
    rapport = module().rejouer(instance.reglages)
    assert rapport["ecarts"] == []
    assert rapport["expliques"] == [
        {"sorte": "rejeu", "cle": "cartes/campagne/c2/etat",
         "raison": "tenu avant le blocage"},
    ]  # fmt: skip
    assert rapport["explications_sans_objet"] == [
        {"sorte": "rejeu", "cle": "cartes/campagne/c1/etat"}
    ]


def test_fin_p3_9_rejouer_n_ecrit_rien(instance: Instance) -> None:
    monter(instance)
    tenu(instance, {"cartes": {}})
    avant = releve(instance.racine)
    module().calculer_etat(instance.reglages)
    module().rejouer(instance.reglages)
    assert releve(instance.racine) == avant


@pytest.mark.parametrize("valeur", [None, "etat/absent.json"])
def test_fin_p3_9_tenu_non_regle_ou_absent(instance: Instance, valeur) -> None:
    monter(instance)
    instance.regler("tracabilite.rejeu.tenu", valeur)
    with pytest.raises(ValueError, match=r"tracabilite\.rejeu\.tenu"):
        module().rejouer(instance.reglages)


def test_fin_p3_9_tenir_sous_hermes_refuse(instance: Instance) -> None:
    monter(instance)
    lien = instance.empire / "vers-hermes"
    lien.symlink_to(instance.hermes, target_is_directory=True)
    instance.regler("tracabilite.rejeu.tenu", str(lien / "etat.json"))
    avant = releve(instance.hermes)
    with pytest.raises(ValueError, match=r"tracabilite\.rejeu\.tenu"):
        module().tenir(instance.reglages)
    assert releve(instance.hermes) == avant


# ---------------------------------------------------------------- P3-10, le script


def test_fin_p3_10_script_tenir_puis_rejeu(instance: Instance, lancer) -> None:
    monter(instance)
    cible = tenu(instance)
    code, _, _ = lancer("tenir")
    assert code == 0 and cible.is_file()
    code, sortie, _ = lancer("rejeu", "--json")
    assert code == 0
    assert json.loads(sortie)["ecarts"] == []


def test_fin_p3_10_script_rejeu_ecart(instance: Instance, lancer) -> None:
    monter(instance)
    tenu(instance)
    lancer("tenir")
    instance.ligne("2026-11-14", ts="2026-11-14T08:00:00+00:00", type="carte",
                   source="task_events", board="campagne", carte="c2",
                   statut="bloquee")  # fmt: skip
    code, sortie, _ = lancer("rejeu")
    assert code == 1
    attendu = 'écart : cartes/campagne/c2/etat : tenu "prise", calculé "bloquee"'
    assert attendu in sortie.splitlines()


def test_fin_p3_10_script_code_2(instance: Instance, lancer) -> None:
    monter(instance)
    instance.regler("tracabilite.rejeu.tenu", None)
    code, _, erreur = lancer("rejeu")
    assert code == 2
    assert "tracabilite.rejeu.tenu" in erreur
    code, _, erreur = lancer("tenir")
    assert code == 2
    assert "tracabilite.rejeu.tenu" in erreur
