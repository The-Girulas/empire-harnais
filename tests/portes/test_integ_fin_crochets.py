"""Intégration de la vague 1 de la fin : les crochets du plugin `empire`, sans Hermes.

La sonde charge `plugins/empire/__init__.py` sous un nom neuf, avec un `ctx` d'essai qui note
chaque `register_hook`. Elle prouve le compte (neuf crochets, quatre sortes, dans l'ordre), que
les sept crochets de J3 gardent leur rang, que la porte du go (R) et la veille du budget (L2)
ont chacune leur panne sans faire tomber les autres, et ce que font les deux crochets neufs sur
une `kanban.db` synthétique. Rien n'est lancé : ni Hermes, ni sous-processus, ni réseau.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import logging
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
_COMPTEUR = itertools.count()

SORTES = [
    "pre_tool_call",
    "pre_tool_call",
    "pre_tool_call",
    "kanban_task_completed",
    "pre_tool_call",
    "transform_tool_result",
    "pre_tool_call",
    "pre_tool_call",
    "post_api_request",
    # L'intégration de la vague 2 : onze crochets de plus, après les neuf de la fin.
    "pre_tool_call",
    "post_tool_call",
    "pre_tool_call",
    "pre_tool_call",
    "post_tool_call",
    "post_tool_call",
    "post_auxiliary_call",
    "post_gateway_admission",
    "post_compaction",
    "transform_tool_result",
    "pre_llm_call",
    # La correction de la vague 2 : la sortie de crise (V25-6), les citations (E3).
    "pre_tool_call",
    "transform_tool_result",
]
SAINS = [
    "empire_harnais.irreversible.relance.Crochet.pre_tool_call",
    "empire_harnais.irreversible.crochets.pre_tool_call",
    "empire_harnais.irreversible.ecriture.Crochet.pre_tool_call",
    "FinDeCarte.kanban_task_completed",
    "empire_harnais.diagnostics.crochet.Crochet.pre_tool_call",
    "empire_harnais.diagnostics.crochet.Crochet.transform_tool_result",
    "empire_harnais.portes.zones.Crochet.pre_tool_call",
    "empire_harnais.adverse.crochet.Crochet.pre_tool_call",
    "empire_harnais.portes.veille_budget.Veille.post_api_request",
    "empire_harnais.gardes.noyau.Gardes.pre_tool_call",
    "empire_harnais.gardes.noyau.Gardes.post_tool_call",
    "empire_harnais.gardes_forge.garde.GardeConfig.pre_tool_call",
    "empire_harnais.patron.crochet.Crochet.pre_tool_call",
    "empire_harnais.patron.crochet.Crochet.post_tool_call",
    "Coordination.post_tool_call",
    "empire_harnais.pulse.crochets.Crochets.post_auxiliary_call",
    "empire_harnais.pulse.crochets.Crochets.post_gateway_admission",
    "Relecture.post_compaction",
    "Relecture.transform_tool_result",
    "Relecture.pre_llm_call",
    "empire_harnais.crise.approbation.Crochet.pre_tool_call",
    "empire_harnais.citations.crochet.Crochet.transform_tool_result",
]
PANNE = [
    "Panne.pre_tool_call",
    "PanneIrreversible.pre_tool_call",
    "PanneEcriture.pre_tool_call",
    "PanneObservateur.kanban_task_completed",
    "PanneDiagnostic.pre_tool_call",
    "PanneDiagnostic.transform_tool_result",
    "PanneZones.pre_tool_call",
    "PanneAdverse.pre_tool_call",
    "PanneVeille.post_api_request",
    "PanneGardes.pre_tool_call",
    "PanneGardes.post_tool_call",
    "PanneGardeConfig.pre_tool_call",
    *["PanneMuette.rappel"] * 8,
    "PanneRedescente.pre_tool_call",
    "PanneMuette.rappel",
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
    nom_module = f"plugin_empire_integ_fin_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom_module, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom_module).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


def _nom(rappel, module) -> str:
    if rappel.__module__ == module.__name__:
        return rappel.__qualname__
    if rappel.__qualname__ == "FinDeCarte.kanban_task_completed":
        return rappel.__qualname__
    return f"{rappel.__module__}.{rappel.__qualname__}"


def _empire_yaml(racine: Path) -> Path:
    chemins = {
        "empire": str(racine / "Empire"),
        "flux": str(racine / "Empire" / "Flux"),
        "personnel": str(racine / "Prive"),
        "banc_cache": str(racine / "Banc-secret"),
        "hermes": str(racine / "hermes"),
    }
    for c in chemins.values():
        Path(c).mkdir(parents=True, exist_ok=True)
    fichier = racine / "empire.yaml"
    fichier.write_text(
        yaml.safe_dump(
            {
                "chemins": chemins,
                "profils": {"controleur": "controleur"},
                "irreversible": {"classes_instance": []},
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return fichier


@pytest.fixture
def fichier(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("HERMES_PROFILE", "juriste")
    monkeypatch.setenv("HERMES_PROFILE_NAME", "juriste")
    monkeypatch.delenv("HERMES_KANBAN_TASK", raising=False)
    monkeypatch.delenv("HERMES_KANBAN_DB", raising=False)
    return _empire_yaml(tmp_path)


def _brancher(fichier: Path) -> tuple[Ctx, object]:
    ctx = Ctx({"empire_config": str(fichier)})
    module = _plugin()
    module.register(ctx)
    return ctx, module


# ---------------------------------------------------------------- le compte et l'ordre


def test_integ_fin_neuf_crochets_les_sept_de_j3_gardent_leur_rang(fichier):
    ctx, module = _brancher(fichier)
    assert [n for n, _ in ctx.crochets] == SORTES
    assert [_nom(r, module) for _, r in ctx.crochets] == SAINS


def test_integ_fin_le_manifeste_nomme_les_quatre_sortes():
    manifeste = yaml.safe_load(
        (DEPOT / "plugins" / "empire" / "plugin.yaml").read_text(encoding="utf-8")
    )
    assert manifeste["provides_hooks"] == list(dict.fromkeys(SORTES))


def test_integ_fin_en_panne_neuf_crochets_de_panne():
    ctx = CtxQuiLeve({})
    module = _plugin()
    module.register(ctx)
    assert [n for n, _ in ctx.crochets] == SORTES
    assert [_nom(r, module) for _, r in ctx.crochets] == PANNE


@pytest.mark.parametrize(
    ("absent", "rang", "panne"),
    [
        ("empire_harnais.adverse.crochet", 7, "PanneAdverse.pre_tool_call"),
        ("empire_harnais.portes.veille_budget", 8, "PanneVeille.post_api_request"),
    ],
)
def test_integ_fin_la_panne_d_un_crochet_neuf_ne_touche_pas_les_autres(
    fichier, monkeypatch, absent, rang, panne
):
    monkeypatch.setitem(sys.modules, absent, None)
    paquet, _, nom = absent.rpartition(".")
    if (
        paquet in sys.modules
    ):  # le module, déjà chargé, ne doit plus se trouver par son paquet
        monkeypatch.delattr(sys.modules[paquet], nom, raising=False)
    ctx, module = _brancher(fichier)
    noms = [_nom(r, module) for _, r in ctx.crochets]
    assert [n for n, _ in ctx.crochets] == SORTES
    assert noms[rang] == panne
    assert noms[:rang] + noms[rang + 1 :] == SAINS[:rang] + SAINS[rang + 1 :]


# ---------------------------------------------------------------- la porte du go (R)


def _base(chemin: Path, cartes: dict[str, str]) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    try:
        con.execute("CREATE TABLE tasks (id TEXT, body TEXT, assignee TEXT)")
        con.execute(
            "CREATE TABLE task_comments (id INTEGER PRIMARY KEY, task_id TEXT, "
            "author TEXT, body TEXT, created_at INTEGER)"
        )
        con.execute(
            "CREATE TABLE task_events (id INTEGER PRIMARY KEY, task_id TEXT, kind TEXT, "
            "payload TEXT, created_at INTEGER, run_id INTEGER)"
        )
        for ident, corps in cartes.items():
            con.execute("INSERT INTO tasks VALUES (?, ?, 'juriste')", (ident, corps))
        con.commit()
    finally:
        con.close()
    return chemin


def test_integ_fin_la_porte_du_go_ne_juge_que_kanban_block(
    fichier, tmp_path, monkeypatch
):
    base = _base(
        tmp_path / "kb" / "kanban.db",
        {
            "t_libre": "Une carte ordinaire.",
            "t_sens": "[sensible:D3] Une décision lourde.",
        },
    )
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    ctx, _ = _brancher(fichier)
    go = ctx.crochets[7][1]
    assert go(tool_name="kanban_complete", args={"task_id": "t_sens"}) is None
    demande = {"task_id": "t_libre", "kind": "needs_input", "reason": "le go"}
    assert go(tool_name="kanban_block", args=demande) is None
    refus = go(
        tool_name="kanban_block",
        args={"task_id": "t_sens", "kind": "needs_input", "reason": "le go"},
    )
    assert refus is not None and refus["action"] == "block"
    assert "revue adverse" in refus["message"]


def test_integ_fin_la_porte_du_go_en_panne_ne_ferme_que_la_decision():
    ctx = CtxQuiLeve({})
    _plugin().register(ctx)
    go = ctx.crochets[7][1]
    assert (
        go(tool_name="kanban_block", args={"task_id": "t_1", "kind": "blocked"}) is None
    )
    assert go(tool_name="read_file", args={"path": "x"}) is None
    refus = go(tool_name="kanban_block", args={"task_id": "t_1", "kind": "needs_input"})
    assert refus["action"] == "block" and "revue adverse" in refus["message"]


# ---------------------------------------------------------------- la veille du budget (L2)


class HermesEssai:
    """L'adaptateur d'essai : `inscrire` écrit le commentaire dans la base synthétique."""

    def __init__(self, base: Path):
        self.base = base
        self.inscrits: list[tuple] = []

    def inscrire(self, board, carte, auteur, texte):
        self.inscrits.append((board, carte, auteur, texte))
        con = sqlite3.connect(self.base)
        try:
            con.execute(
                "INSERT INTO task_comments (task_id, author, body, created_at) "
                "VALUES (?, ?, ?, 1)",
                (carte, auteur, texte),
            )
            con.commit()
        finally:
            con.close()


def _flux(racine: Path, lignes: list[dict]) -> None:
    dossier = racine / "Empire" / "Flux"
    dossier.mkdir(parents=True, exist_ok=True)
    with (dossier / "2026-11-18.jsonl").open("a", encoding="utf-8") as f:
        for ligne in lignes:
            f.write(json.dumps(ligne) + "\n")


def _appel(carte: str, cout: float) -> dict:
    return {
        "ts": "2026-11-18T10:00:00+01:00",
        "type": "appel_modele",
        "statut": "ok",
        "source": "post_api_request",
        "carte": carte,
        "cout_usd": cout,
    }


def test_integ_fin_la_veille_avertit_une_seule_fois(fichier, tmp_path, monkeypatch):
    from empire_harnais.portes import veille_budget

    corps = "---\npatron: {etape: 9, niveau: operation}\nbudget: {plafond_usd: 1.0}\n---\nX\n"
    base = _base(tmp_path / "kb" / "kanban.db", {"t_b": corps})
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_b")
    _flux(tmp_path, [_appel("t_b", 0.5), _appel("autre", 5.0)])
    hermes = HermesEssai(base)
    veille = veille_budget.Veille(str(fichier), hermes=hermes)

    assert veille.veiller() is None  # 0,50 sur 1,00 : sous le seuil de 90 %
    _flux(tmp_path, [_appel("t_b", 0.45)])
    texte = veille.veiller()
    assert texte is not None and texte.startswith("Avertissement de budget")
    assert "0.95 USD" in texte and "1.00 USD" in texte
    assert veille.veiller() is None  # un seul avertissement par carte
    assert [c for _, c, _, _ in hermes.inscrits] == ["t_b"]
    lignes = [
        json.loads(x)
        for f in sorted((tmp_path / "Empire" / "Flux").glob("*.jsonl"))
        for x in f.read_text(encoding="utf-8").splitlines()
    ]
    avertis = [x for x in lignes if x.get("type") == "budget_avertissement"]
    assert len(avertis) == 1 and avertis[0]["carte"] == "t_b"
    assert avertis[0]["source"] == "longcours" and "cout_usd" not in avertis[0]


def test_integ_fin_la_veille_sans_carte_ni_plafond_ne_lit_rien(
    fichier, tmp_path, monkeypatch
):
    from empire_harnais.portes import veille_budget

    base = _base(tmp_path / "kb" / "kanban.db", {"t_n": "Une carte sans budget."})
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    hermes = HermesEssai(base)
    veille = veille_budget.Veille(str(fichier), hermes=hermes)
    assert veille.veiller() is None  # hors worker
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_n")
    _flux(tmp_path, [{"type": "appel_modele"}, "illisible"])  # jamais lu sans plafond
    assert veille.veiller() is None
    assert hermes.inscrits == []


def test_integ_fin_la_veille_ne_leve_jamais(fichier, tmp_path, monkeypatch):
    from empire_harnais.portes import veille_budget

    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_b")
    monkeypatch.setenv("HERMES_KANBAN_DB", str(tmp_path / "kb" / "illisible.db"))
    (tmp_path / "kb").mkdir()
    (tmp_path / "kb" / "illisible.db").write_text("pas une base", encoding="utf-8")
    veille = veille_budget.Veille(str(fichier), hermes=HermesEssai(tmp_path / "x.db"))
    assert veille.post_api_request(model="m", usage={}) is None
