"""Intégration de la vague 2 : les crochets neufs du plugin `empire`, sans Hermes.

La sonde charge `plugins/empire/__init__.py` sous un nom neuf, avec un `ctx` d'essai. Elle prouve
que les pannes neuves tiennent ce que dit la spécification (V2-2, V2-10), que leurs listes
reprises sont celles du harnais, et ce que font les gardes, la garde de la config de Hermes et
les rappels du patron (V2-1) branchés sur un `empire.yaml` synthétique. Rien n'est lancé : ni
Hermes, ni sous-processus, ni réseau.
"""

from __future__ import annotations

import importlib.util
import itertools
import logging
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais.gardes.reglages import NATURES_DE_HERMES
from empire_harnais.gardes_forge.reglages import DEFAUTS as DEFAUTS_FORGE
from empire_harnais.patron import fin
from empire_harnais.patron.crochet import Crochet, taches_de

DEPOT = Path(__file__).resolve().parents[2]
_COMPTEUR = itertools.count()

SCHEMA_SORTIE = {"type": "object", "properties": {"ok": {"type": "boolean"}}}


class Ctx:
    def __init__(self, reglages: dict, profil: str = "juriste"):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, object]] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))


def _plugin():
    nom_module = f"plugin_empire_integ_v2_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom_module, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom_module).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def racine(tmp_path, monkeypatch) -> Path:
    for variable in ("HERMES_KANBAN_TASK", "HERMES_KANBAN_DB", "HERMES_HOME"):
        monkeypatch.delenv(variable, raising=False)
    chemins = {
        "empire": str(tmp_path / "Empire"),
        "flux": str(tmp_path / "Empire" / "Flux"),
        "personnel": str(tmp_path / "Prive"),
        "banc_cache": str(tmp_path / "Banc-secret"),
        "hermes": str(tmp_path / "hermes"),
    }
    for c in chemins.values():
        Path(c).mkdir(parents=True, exist_ok=True)
    (tmp_path / "empire.yaml").write_text(
        yaml.safe_dump(
            {
                "chemins": chemins,
                "profils": {"orchestrateur": "default", "controleur": "controleur"},
                "irreversible": {"classes_instance": []},
                "generaux": {"forge": {}, "juriste": {}},
                "gardes_forge": {"profils": ["default", "forge"]},
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return tmp_path


def _crochets(racine: Path, profil: str, monkeypatch) -> dict[int, object]:
    monkeypatch.setenv("HERMES_PROFILE", profil)
    monkeypatch.setenv("HERMES_PROFILE_NAME", profil)
    ctx = Ctx({"empire_config": str(racine / "empire.yaml")}, profil)
    _plugin().register(ctx)
    return dict(enumerate(r for _, r in ctx.crochets))


# ---------------------------------------------------------------- les listes reprises


def test_v2_les_listes_reprises_par_les_pannes_sont_celles_du_harnais():
    module = _plugin()
    assert list(module.NATURES_EN_PANNE) == list(NATURES_DE_HERMES)
    assert list(module.EXCEPTIONS_EN_PANNE) == list(DEFAUTS_FORGE["exceptions"])


# ---------------------------------------------------------------- les pannes neuves


def test_v2_2_panne_des_gardes_refuse_ce_que_dit_la_spec():
    panne = _plugin().PanneGardes(RuntimeError("essai"))
    assert panne.pre_tool_call(tool_name="skill_manage", args={})["action"] == "block"
    assert panne.pre_tool_call(tool_name="kanban_request_review", args={}) is not None
    assert (
        panne.pre_tool_call(tool_name="kanban_block", args={"reason": "x"}) is not None
    )
    assert (
        panne.pre_tool_call(tool_name="kanban_block", args={"kind": "needs_input"})
        is None
    )
    assert panne.pre_tool_call(tool_name="read_file", args={"path": "/x"}) is None
    assert panne.actions("t_1") == 0


def test_v2_10_panne_de_la_garde_refuse_sous_la_racine_de_hermes():
    panne = _plugin().PanneGardeConfig(RuntimeError("essai"))
    racine = os.path.join(os.path.expanduser("~"), ".hermes")
    config_racine = {"path": os.path.join(racine, "config.yaml"), "content": "x"}
    assert panne.pre_tool_call(tool_name="write_file", args=config_racine) is not None
    espace = os.path.join(racine, "kanban", "workspaces", "t_1", "note.md")
    assert (
        panne.pre_tool_call(
            tool_name="write_file", args={"path": espace, "content": "x"}
        )
        is None
    )
    ailleurs = {"path": "/tmp/essai-v2/note.md", "content": "x"}
    assert panne.pre_tool_call(tool_name="write_file", args=ailleurs) is None
    assert panne.pre_tool_call(tool_name="read_file", args=config_racine) is None


# ---------------------------------------------------------------- les crochets sains


def test_v2_2_les_gardes_branchees_refusent_skill_manage_a_un_general(
    racine, monkeypatch
):
    rappels = _crochets(racine, "juriste", monkeypatch)
    refus = rappels[9](tool_name="skill_manage", args={})
    assert refus is not None and "skill_manage" in refus["message"]


def test_v2_10_la_garde_branchee_juge_le_profil(racine, monkeypatch):
    cible = {"path": str(racine / "hermes" / "config.yaml"), "content": "x"}
    rappels = _crochets(racine, "forge", monkeypatch)
    assert rappels[11](tool_name="write_file", args=cible) is not None
    rappels = _crochets(racine, "juriste", monkeypatch)
    assert rappels[11](tool_name="write_file", args=cible) is None


# ---------------------------------------------------------------- les rappels du patron (V2-1)


ENTETE_SANS_FIN = "---\npatron:\n  etape: 9\n  niveau: quete\n---\n\nLa carte.\n"
CONTRAT = {
    "resultat": "le livrable est écrit",
    "verification": ["le fichier existe"],
    "contraintes": [],
    "perimetre": "la carte seule",
    "arret": "dès que le critère tient",
}


class _Carte:
    def __init__(self, body: str):
        self.body = body


def test_v2_1_kanban_create_exige_le_contrat_de_fin_d_une_carte_au_patron():
    patron = Crochet(lire_carte=None, actions=None, environ={})
    refus = patron.pre_tool_call(
        tool_name="kanban_create", args={"body": ENTETE_SANS_FIN}
    )
    assert refus is not None and "contrat de fin" in refus["message"]
    libre = {"body": "Une carte ordinaire."}
    assert patron.pre_tool_call(tool_name="kanban_create", args=libre) is None


def test_v2_1_delegate_task_exige_le_schema_de_sortie():
    # Arbitrage 10 : seulement depuis une carte au patron (`HERMES_KANBAN_TASK`).
    corps = "---\npatron:\n  etape: 9\n  niveau: quete\n---\n"
    patron = Crochet(
        lire_carte=lambda _id: _Carte(corps), environ={"HERMES_KANBAN_TASK": "t_1"}
    )
    sans = {"tasks": [{"goal": "lire le dossier"}]}
    assert patron.pre_tool_call(tool_name="delegate_task", args=sans) is not None
    avec = {"tasks": [{"goal": "lire le dossier", "output_schema": SCHEMA_SORTIE}]}
    assert patron.pre_tool_call(tool_name="delegate_task", args=avec) is None
    assert (
        Crochet(environ={}).pre_tool_call(tool_name="delegate_task", args=sans) is None
    )
    assert taches_de({"goal": "g"}) == [{"goal": "g"}]


def test_v2_1_la_cloture_jugee_hors_de_l_executant(tmp_path):
    sortie = tmp_path / "sortie.md"
    sortie.write_text(
        "---\n"
        + yaml.safe_dump(
            {"passation": {"etat": "termine"}, "preuves": [{"reference": "test -f x"}]},
            allow_unicode=True,
        )
        + "---\n",
        encoding="utf-8",
    )
    corps = "---\npatron:\n  etape: 9\n  niveau: quete\n---\n"
    # Arbitrage 9 : metadata.patron est celui de fin.metadonnees.
    donnees = {
        "passation": {"etat": "termine"},
        "preuves": [{"reference": "test -f x"}],
    }
    meta = fin.metadonnees(donnees, etape=9, chemin=str(sortie))
    args = {"task_id": "t_1", "metadata": meta}
    comptes = {"t_1": 0}
    patron = Crochet(
        lire_carte=lambda _id: _Carte(corps),
        actions=lambda carte: comptes[carte],
        environ={},
    )
    refus = patron.pre_tool_call(tool_name="kanban_complete", args=args)
    assert refus is not None and "sans action" in refus["message"]
    comptes["t_1"] = 2
    premiere = patron.pre_tool_call(tool_name="kanban_complete", args=args)
    assert premiere is not None and "reconfirmer" in premiere["message"]
    assert patron.pre_tool_call(tool_name="kanban_complete", args=args) is None


def test_v2_1_une_carte_hors_patron_n_est_pas_jugee(tmp_path):
    patron = Crochet(lire_carte=lambda _id: _Carte("libre"), actions=lambda _c: 0)
    args = {"task_id": "t_2", "artifacts": [str(tmp_path / "x.md")]}
    assert patron.pre_tool_call(tool_name="kanban_complete", args=args) is None


def test_v2_1_le_post_tool_call_ne_leve_jamais():
    patron = Crochet(environ={})
    assert (
        patron.post_tool_call(tool_name="delegate_task", result="pas du JSON") is None
    )
    resultat = '{"results": [{"schema_valid": false, "schema_errors": ["x"]}]}'
    assert patron.post_tool_call(tool_name="delegate_task", result=resultat) is None


# ---------------------------------------------------------------- la correction de la vague 2


SORTIE_DE_CRISE = "empire crise redescendre veille --auteur default --raison accord"


def test_correction_b_le_patron_branche_lit_les_runs_et_les_reglages(
    racine, monkeypatch
):
    rappels = _crochets(racine, "juriste", monkeypatch)
    patron = rappels[12].__self__
    assert isinstance(patron, Crochet)
    assert patron._lire_runs.__name__ == "lire_runs_hermes"
    assert patron._reglages()["profils"]["orchestrateur"] == "default"


def test_correction_b_la_sortie_de_crise_branchee_demande_l_approbation(
    racine, monkeypatch
):
    rappels = _crochets(racine, "default", monkeypatch)
    d = rappels[20](tool_name="terminal", args={"command": SORTIE_DE_CRISE})
    assert d is not None and d["action"] == "approve"
    intermediaire = "empire crise redescendre alerte --auteur a --raison r"
    assert rappels[20](tool_name="terminal", args={"command": intermediaire}) is None


def test_correction_b_les_citations_branchees_sans_regle_ne_joignent_rien(
    racine, monkeypatch
):
    rappels = _crochets(racine, "eclaireur", monkeypatch)
    rendu = rappels[21](
        tool_name="write_file",
        args={"path": str(racine / "faits.md")},
        result='{"success": true}',
        status="ok",
    )
    assert rendu is None


def test_correction_b_les_pannes_neuves():
    module = _plugin()
    panne = module.PanneRedescente(RuntimeError("essai"))
    d = panne.pre_tool_call(tool_name="terminal", args={"command": SORTIE_DE_CRISE})
    assert d["action"] == "approve" and d["rule_key"].endswith(":panne")
    code = {"code": "run(['empire', 'crise', 'redescendre', 'alerte'])"}
    assert (
        panne.pre_tool_call(tool_name="execute_code", args=code)["action"] == "approve"
    )
    assert panne.pre_tool_call(tool_name="terminal", args={"command": "ls"}) is None
    assert panne.pre_tool_call(tool_name="read_file", args={"path": "/x"}) is None
    ctx = Ctx({"empire_config": "relatif.yaml"})
    module.register(ctx)
    noms = [r.__qualname__ for _, r in ctx.crochets]
    assert noms[20:] == ["PanneRedescente.pre_tool_call", "PanneMuette.rappel"]
