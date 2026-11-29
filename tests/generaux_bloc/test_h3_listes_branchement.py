"""H3-6 (AP49) : les listes des tests de branchement redites au compte réel.

Tests d'acceptation de l'auteur neuf du paquet H3, écrits avant le code
([source privée], H3-6). Le soldat ne les
récrit pas.

`tests/portes/test_branchement.py` et `tests/portes/test_hermes_reel.py` tournent hors du bac,
dans le vrai Hermes. La correction de la vague 2 n'y a redit que le compte `hooks` ; les listes
de `test_branchement.py` (neuf sortes, six rappels `pre_tool_call`, six pannes) ne suivent plus
le plugin. Le compte réel se tire ici du plugin lui-même, chargé avec un `ctx` d'essai, sain
puis en panne (la sonde de `tests/portes/test_integ_fin_crochets.py`) : 22 crochets et 10
rappels `pre_tool_call` au relevé de l'auteur. Les deux fichiers se lisent par leur arbre
syntaxique, sans être lancés.
"""

from __future__ import annotations

import ast
import importlib.util
import itertools
import logging
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
PORTES = DEPOT / "tests" / "portes"
BRANCHEMENT = PORTES / "test_branchement.py"
HERMES_REEL = PORTES / "test_hermes_reel.py"
_COMPTEUR = itertools.count()
ANCIENNES_SORTES = [
    "pre_tool_call",
    "pre_tool_call",
    "pre_tool_call",
    "kanban_task_completed",
    "pre_tool_call",
    "transform_tool_result",
    "pre_tool_call",
    "pre_tool_call",
    "post_api_request",
]


class Ctx:
    def __init__(self, reglages: dict, profil: str = "juriste"):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, object]] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))


class CtxQuiLeve(Ctx):
    def get_config(self, cle, defaut=None):
        raise RuntimeError("get_config en panne d'essai")


def _plugin():
    nom_module = f"plugin_empire_h3_listes_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom_module, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom_module).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def reel(tmp_path, monkeypatch) -> dict:
    """Le compte réel du plugin : ses sortes, ses rappels `pre_tool_call` sains (nom entier,
    comme Hermes les nomme) et en panne (le nom de la classe)."""
    monkeypatch.setenv("HERMES_PROFILE", "juriste")
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    for variable in ("HERMES_KANBAN_TASK", "HERMES_KANBAN_DB"):
        monkeypatch.delenv(variable, raising=False)
    chemins = {
        c: str(tmp_path / c) for c in ("empire", "personnel", "banc_cache", "hermes")
    }
    chemins["flux"] = str(tmp_path / "empire" / "Flux")
    for chemin in chemins.values():
        Path(chemin).mkdir(parents=True, exist_ok=True)
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(
        yaml.safe_dump(
            {
                "chemins": chemins,
                "profils": {"controleur": "controleur"},
                "irreversible": {"classes_instance": []},
            }
        ),
        encoding="utf-8",
    )
    sain = Ctx({"empire_config": str(fichier)})
    _plugin().register(sain)
    panne = CtxQuiLeve({})
    _plugin().register(panne)
    pre_sains = [
        f"{r.__module__}.{r.__qualname__}"
        for n, r in sain.crochets
        if n == "pre_tool_call"
    ]
    pre_panne = [
        r.__qualname__.split(".")[0] for n, r in panne.crochets if n == "pre_tool_call"
    ]
    assert all(nom.startswith("empire_harnais.") for nom in pre_sains), pre_sains
    return {
        "sortes": [n for n, _ in sain.crochets],
        "sortes_panne": [n for n, _ in panne.crochets],
        "pre_sains": pre_sains,
        "pre_panne": pre_panne,
    }


def _listes_de_textes(chemin: Path) -> list[list[str]]:
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    return [
        [e.value for e in n.elts]
        for n in ast.walk(arbre)
        if isinstance(n, ast.List)
        and n.elts
        and all(
            isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.elts
        )
    ]


def _comptes(chemin: Path, cle: str) -> list[int]:
    """Les entiers comparés par `== N` à un indice `[cle]`."""
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    vus = []
    for n in ast.walk(arbre):
        if not isinstance(n, ast.Compare) or len(n.comparators) != 1:
            continue
        gauche, droite = n.left, n.comparators[0]
        if (
            isinstance(gauche, ast.Subscript)
            and isinstance(gauche.slice, ast.Constant)
            and gauche.slice.value == cle
            and isinstance(droite, ast.Constant)
            and isinstance(droite.value, int)
        ):
            vus.append(droite.value)
    return vus


# ---------------------------------------------------------------- le compte réel


def test_h3_6_le_compte_reel_du_plugin(reel):
    assert reel["sortes"] == reel["sortes_panne"]
    assert len(reel["pre_sains"]) == len(reel["pre_panne"])
    assert reel["sortes"].count("pre_tool_call") == len(reel["pre_sains"])


# ---------------------------------------------------------------- test_branchement.py


def test_h3_6a_branchement_liste_chaque_sorte_dans_l_ordre(reel):
    listes = _listes_de_textes(BRANCHEMENT)
    assert reel["sortes"] in listes, f"aucune liste des {len(reel['sortes'])} sortes"
    assert ANCIENNES_SORTES not in listes


def test_h3_6a_branchement_liste_chaque_rappel_pre_tool_call_sain(reel):
    listes = _listes_de_textes(BRANCHEMENT)
    assert reel["pre_sains"] in listes, reel["pre_sains"]
    for liste in listes:
        if liste and all(x.startswith("empire_harnais.") for x in liste):
            if liste[0].endswith(".pre_tool_call"):
                assert liste == reel["pre_sains"], liste


def test_h3_6a_branchement_liste_chaque_panne_pre_tool_call(reel):
    listes = _listes_de_textes(BRANCHEMENT)
    assert reel["pre_panne"] in listes, reel["pre_panne"]
    for liste in listes:
        if liste and liste[0] == "Panne":
            assert liste == reel["pre_panne"], liste


def test_h3_6a_branchement_compte_les_crochets(reel):
    comptes = _comptes(BRANCHEMENT, "hooks")
    assert comptes and set(comptes) == {len(reel["sortes"])}, comptes


# ---------------------------------------------------------------- test_hermes_reel.py


def test_h3_6b_hermes_reel_compte_les_crochets_et_les_rappels(reel):
    """Déjà redit par la correction de la vague 2 : vert aujourd'hui, gardé ici."""
    crochets = _comptes(HERMES_REEL, "hooks")
    rappels = _comptes(HERMES_REEL, "rappels")
    assert crochets and set(crochets) == {len(reel["sortes"])}, crochets
    assert rappels and set(rappels) == {len(reel["pre_sains"])}, rappels
