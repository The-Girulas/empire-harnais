"""C11-1 à C11-3 : le plugin `empire` branche le diagnostic à chaque écriture, sans toucher les
quatre crochets d'aujourd'hui ; sa panne ne fait tomber aucun autre crochet et ne bloque
aucune écriture.

Spécification : `[source privée]`.

Le plugin est chargé depuis plugins/empire/ et réglé par un `ctx` d'essai, comme Hermes le fait
(`register(ctx)`, `ctx.get_config`, `ctx.register_hook`). Seules les portes (B1) sont remplacées,
par un gardien qui laisse passer et note chaque outil ; l'irréversible et le crochet d'écriture
sont les vrais, réglés par l'empire.yaml d'essai. Un rappel `pre_tool_call` qui lève refuse
l'outil (hermes_cli/plugins_dispatch.py:277, 290-293) ; un rappel `transform_tool_result` qui
lève est sauté, et le premier texte rendu remplace le résultat (model_tools.py:849-866).
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import itertools
import json
import logging
import os
import sys
from pathlib import Path

import pytest
import yaml

from empire_harnais import portes as portes_module

from .conftest import charge, ecrire_empire

DEPOT = Path(__file__).resolve().parents[2]
MODULE = "empire_harnais.diagnostics.crochet"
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
NORMAUX = [
    "empire_harnais.irreversible.relance.Crochet.pre_tool_call",
    "empire_harnais.irreversible.crochets.pre_tool_call",
    "empire_harnais.irreversible.ecriture.Crochet.pre_tool_call",
]
DIAGNOSTIC = [
    f"{MODULE}.Crochet.pre_tool_call",
    f"{MODULE}.Crochet.transform_tool_result",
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
FAUTIF = "# Dossier\n\nÉchéance : 15/12/2026.\n"
_COMPTEUR = itertools.count()


def _plugin():
    """Le module du plugin, chargé depuis plugins/empire/ sous un nom neuf. Ses crochets de
    panne le disent au journal à chaque essai de panne : ce bruit attendu ne s'imprime pas."""
    nom_module = f"plugin_empire_c11b_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom_module, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom_module).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


def _crochet_module():
    try:
        return importlib.import_module(MODULE)
    except ModuleNotFoundError as e:
        if e.name == MODULE:
            pytest.fail(f"le module {MODULE} n'existe pas encore (paquet C11)")
        raise


class Ctx:
    def __init__(self, reglages: dict, profil: str | None):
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


class Gardien:
    """Les portes d'essai : elles laissent passer et notent chaque outil vu."""

    def __init__(self):
        self.vus: list[str] = []

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        self.vus.append(tool_name)
        return None


@pytest.fixture
def fichier(racine) -> Path:
    return ecrire_empire(racine)


@pytest.fixture
def gardien(monkeypatch) -> Gardien:
    g = Gardien()
    monkeypatch.setattr(
        portes_module.Portes,
        "depuis_hermes",
        classmethod(lambda cls, ctx, chemin_config=None: g),
    )
    return g


def brancher(fichier: Path, profil: str, monkeypatch) -> tuple[Ctx, object]:
    monkeypatch.setenv("HERMES_PROFILE", profil)
    monkeypatch.setenv("HERMES_PROFILE_NAME", profil)
    ctx = Ctx({"empire_config": str(fichier)}, profil)
    module = _plugin()
    module.register(ctx)
    return ctx, module


def sortes(ctx: Ctx) -> list[str]:
    return [n for n, _ in ctx.crochets]


def nom(rappel) -> str:
    return f"{rappel.__module__}.{rappel.__qualname__}"


def exiger_six(ctx: Ctx) -> None:
    assert sortes(ctx) == SORTES, (
        f"le plugin enregistre {len(ctx.crochets)} crochets, {sortes(ctx)} ; C11 en veut six"
    )


def diagnostic_absent(monkeypatch) -> None:
    """Le module du crochet ne s'importe plus, même s'il a déjà été chargé."""
    monkeypatch.setitem(sys.modules, MODULE, None)
    paquet = sys.modules.get("empire_harnais.diagnostics")
    if paquet is not None:
        monkeypatch.delattr(paquet, "crochet", raising=False)


def charge_transform(outil: str, args: dict, resultat, status: str = "ok") -> dict:
    """La charge de `transform_tool_result` (model_tools.py:857-861), aux identifiants de
    `charge` (conftest)."""
    base = charge(outil, args)
    base.pop("middleware_trace")
    return {
        **base,
        "result": resultat,
        "duration_ms": 3,
        "status": status,
        "error_type": None,
        "error_message": None,
    }


def appeler(ctx: Ctx, outil: str, args: dict) -> tuple[dict | None, list[str]]:
    """Comme Hermes : chaque rappel `pre_tool_call` ; un rappel qui lève refuse ; le premier
    blocage valide l'emporte. Rend ce blocage et les levées notées."""
    blocages, levees = [], []
    for sorte, rappel in ctx.crochets:
        if sorte != "pre_tool_call":
            continue
        try:
            directive = rappel(**charge(outil, args))
        except Exception as e:
            levees.append(f"{nom(rappel)} : {type(e).__name__} : {e}")
            directive = {"action": "block", "message": f"le rappel a levé : {e}"}
        if (
            isinstance(directive, dict)
            and directive.get("action") == "block"
            and isinstance(directive.get("message"), str)
        ):
            blocages.append(directive)
    return (blocages[0] if blocages else None), levees


def transformer(
    ctx: Ctx, outil: str, args: dict, resultat: str
) -> tuple[str, list[str]]:
    """Comme Hermes : le premier texte rendu remplace le résultat ; un rappel qui lève est
    sauté. Rend le résultat vu par le modèle et les levées notées."""
    levees = []
    for sorte, rappel in ctx.crochets:
        if sorte != "transform_tool_result":
            continue
        try:
            rendu = rappel(**charge_transform(outil, args, resultat))
        except Exception as e:
            levees.append(f"{nom(rappel)} : {type(e).__name__} : {e}")
            continue
        if isinstance(rendu, str):
            return rendu, levees
    return resultat, levees


# ---------------------------------------------------------------- C11-1


def test_c11_1_six_crochets_dans_l_ordre(fichier, gardien, monkeypatch):
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    noms = [nom(r) for _, r in ctx.crochets]
    assert noms[:3] == NORMAUX, "les trois rappels pre_tool_call d'aujourd'hui restent"
    assert noms[3].endswith(".FinDeCarte.kanban_task_completed")
    assert noms[4:6] == DIAGNOSTIC
    pre, transform = ctx.crochets[4][1], ctx.crochets[5][1]
    assert pre.__self__ is transform.__self__, (
        "une seule instance tient les deux rappels"
    )


def test_c11_1_les_rappels_du_diagnostic_acceptent_kwargs(
    fichier, gardien, monkeypatch
):
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    for _, rappel in ctx.crochets[4:6]:
        parametres = inspect.signature(rappel).parameters.values()
        assert any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parametres), nom(
            rappel
        )


def test_c11_1_le_manifeste_declare_trois_sortes():
    manifeste = yaml.safe_load(
        (DEPOT / "plugins" / "empire" / "plugin.yaml").read_text(encoding="utf-8")
    )
    assert manifeste["provides_hooks"] == [
        "pre_tool_call",
        "kanban_task_completed",
        "transform_tool_result",
        "post_api_request",
        "post_tool_call",
        "post_auxiliary_call",
        "post_gateway_admission",
        "post_compaction",
        "pre_llm_call",
    ]


def test_c11_1_le_crochet_recoit_les_reglages_et_le_ctx(fichier, gardien, monkeypatch):
    module = _crochet_module()
    vus = []
    vrai = module.Crochet.__init__

    def espion(self, *args, **kwargs):
        vus.append((args, kwargs))
        vrai(self, *args, **kwargs)

    monkeypatch.setattr(module.Crochet, "__init__", espion)
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    assert len(vus) == 1
    args, kwargs = vus[0]
    recus = list(args) + [kwargs[k] for k in ("chemin_config", "ctx") if k in kwargs]
    assert str(fichier) in [str(x) for x in recus if isinstance(x, (str, os.PathLike))]
    assert any(x is ctx for x in recus)


# ---------------------------------------------------------------- C11-2


@pytest.mark.parametrize(
    "fabrique",
    [
        lambda: Ctx({"empire_config": "relatif/empire.yaml"}, "juriste"),
        lambda: Ctx({"empire_config": 12}, "juriste"),
        lambda: CtxQuiLeve({}, "juriste"),
    ],
    ids=["config-relative", "config-nombre", "get-config-leve"],
)
def test_c11_2_plugin_en_panne_six_crochets_de_panne(fabrique):
    ctx = fabrique()
    module = _plugin()
    module.register(ctx)
    exiger_six(ctx)
    assert [r.__qualname__ for _, r in ctx.crochets] == PANNE
    for _, rappel in ctx.crochets[4:6]:
        assert rappel.__module__ == module.__name__, (
            "PanneDiagnostic est une classe du plugin"
        )


def test_c11_2_le_module_du_diagnostic_ne_s_importe_pas(fichier, gardien, monkeypatch):
    diagnostic_absent(monkeypatch)
    ctx, module = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    noms = [nom(r) for _, r in ctx.crochets]
    assert noms[:3] == NORMAUX, "la panne du diagnostic ne met pas les autres en panne"
    assert noms[3].endswith(".FinDeCarte.kanban_task_completed")
    assert [r.__qualname__ for _, r in ctx.crochets[4:6]] == PANNE[4:6]
    assert all(r.__module__ == module.__name__ for _, r in ctx.crochets[4:6])


def test_c11_2_le_crochet_du_diagnostic_leve_a_sa_construction(
    fichier, gardien, monkeypatch
):
    module_crochet = _crochet_module()

    def leve(self, *args, **kwargs):
        raise RuntimeError("construction en panne d'essai")

    monkeypatch.setattr(module_crochet.Crochet, "__init__", leve)
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    noms = [nom(r) for _, r in ctx.crochets]
    assert noms[:3] == NORMAUX
    assert noms[3].endswith(".FinDeCarte.kanban_task_completed")
    assert [r.__qualname__ for _, r in ctx.crochets[4:6]] == PANNE[4:6]


_OUVERTS: list[list[str]] = []


def _audit(evenement: str, args: tuple) -> None:
    if _OUVERTS and evenement == "open" and args:
        chemin = args[0]
        if isinstance(chemin, (str, bytes, os.PathLike)):
            try:
                _OUVERTS[-1].append(os.path.realpath(os.fsdecode(os.fspath(chemin))))
            except (TypeError, ValueError):
                pass


sys.addaudithook(_audit)


@pytest.mark.parametrize("outil", ["write_file", "patch", "read_file", "terminal"])
def test_c11_2_panne_diagnostic_ne_refuse_ni_ne_joint_rien(tmp_path, outil):
    note = tmp_path / "Juridique" / "DOSSIER.md"
    note.parent.mkdir(parents=True)
    note.write_text(FAUTIF, encoding="utf-8")
    ctx = Ctx({"empire_config": "relatif/empire.yaml"}, "juriste")
    _plugin().register(ctx)
    exiger_six(ctx)
    pre, transform = ctx.crochets[4][1], ctx.crochets[5][1]
    args = {"path": str(note), "content": FAUTIF}
    resultat = json.dumps({"bytes_written": 1})
    _OUVERTS.append([])
    try:
        assert pre(**charge(outil, args)) is None
        assert transform(**charge_transform(outil, args, resultat)) is None
        vus = list(_OUVERTS[-1])
    finally:
        _OUVERTS.pop()
    racine = os.path.realpath(tmp_path)
    assert [p for p in vus if p.startswith(racine + os.sep)] == []


# ---------------------------------------------------------------- C11-3, la chaîne entière


def test_c11_3_diagnostic_absent_l_ecriture_passe_et_les_autres_jugent(
    racine, fichier, gardien, monkeypatch
):
    diagnostic_absent(monkeypatch)
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    note = racine / "Juridique" / "DOSSIER.md"
    note.parent.mkdir(parents=True)
    args = {"path": str(note), "content": FAUTIF}

    blocage, levees = appeler(ctx, "write_file", args)
    assert blocage is None and levees == [], (blocage, levees)
    assert gardien.vus == ["write_file"], "les portes jugent l'écriture comme avant"
    note.write_text(FAUTIF, encoding="utf-8")
    resultat = json.dumps({"bytes_written": len(FAUTIF.encode())})
    vu, levees = transformer(ctx, "write_file", args, resultat)
    assert vu == resultat and levees == []

    # Le crochet d'écriture juge toujours : l'orchestrateur hors de sa zone reste refusé.
    ctx_orch, _ = brancher(fichier, "default", monkeypatch)
    exiger_six(ctx_orch)
    ailleurs = {"path": str(racine / "Ailleurs" / "note.md"), "content": "x"}
    blocage, levees = appeler(ctx_orch, "write_file", ailleurs)
    assert levees == []
    assert blocage is not None and blocage["message"].startswith("Écriture refusée")


def test_c11_3_un_diagnostic_qui_leve_ne_bloque_pas_l_ecriture(
    racine, fichier, gardien, monkeypatch
):
    from empire_harnais.diagnostics import juriste

    def leve(*args, **kwargs):
        raise RuntimeError("diagnostic en panne d'essai")

    monkeypatch.setattr(juriste, "diagnostiquer", leve)
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    note = racine / "Juridique" / "DOSSIER.md"
    note.parent.mkdir(parents=True)
    note.write_text("# Dossier\n", encoding="utf-8")
    args = {"path": str(note), "content": FAUTIF}

    blocage, levees = appeler(ctx, "write_file", args)
    assert blocage is None and levees == [], (blocage, levees)
    assert gardien.vus == ["write_file"]
    note.write_text(FAUTIF, encoding="utf-8")
    resultat = json.dumps({"bytes_written": len(FAUTIF.encode())})
    vu, levees = transformer(ctx, "write_file", args, resultat)
    assert levees == [], "le diagnostic ne lève jamais"
    assert vu == resultat, "en panne, le résultat de l'outil reste tel quel"


def test_c11_3_un_fichier_illisible_ne_bloque_pas_l_ecriture(
    racine, fichier, gardien, monkeypatch
):
    ctx, _ = brancher(fichier, "juriste", monkeypatch)
    exiger_six(ctx)
    note = racine / "Juridique" / "DOSSIER.md"
    note.parent.mkdir(parents=True)
    note.write_text("# Dossier\n", encoding="utf-8")
    os.chmod(note, 0)
    try:
        if os.access(note, os.R_OK):
            pytest.skip("les droits ne ferment pas la lecture sur cette machine")
        args = {"path": str(note), "content": FAUTIF}
        blocage, levees = appeler(ctx, "write_file", args)
        assert blocage is None and levees == [], (blocage, levees)
        os.chmod(note, 0o644)
        note.write_text(FAUTIF, encoding="utf-8")
        resultat = json.dumps({"bytes_written": len(FAUTIF.encode())})
        vu, levees = transformer(ctx, "write_file", args, resultat)
        assert vu == resultat and levees == []
    finally:
        os.chmod(note, 0o644)
