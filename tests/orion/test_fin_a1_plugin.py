"""A1-13, A1-14, A1-17 et A1-18 : le plugin `orion`, ses routes, les défauts, le code.

Spécification : `[source privée]` de la campagne. `plugin_api.py` est chargé par
son chemin de fichier, comme Hermes le charge
(`hermes_cli/web_server_dashboard.py:465`), avec une doublure de `fastapi`.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re

import pytest
import yaml

from empire_harnais import config

from . import montage_fin_a1 as M
from .test_fin_a1_sources import scene_tableau

FICHIERS_DU_PAQUET = (
    "__init__.py", "commun.py", "sources.py", "demande.py", "comparer.py", "api.py",
    "cli.py", "defauts.yaml",
)  # fmt: skip
NOMS_D_INSTANCE = (
    "dupont",
    "amadeus",
    "juriste",
    "chasseur",
    "finances",
    "8765",
    "cost-log",
)


def fichiers_python():
    paquet = sorted(M.MODULE.glob("*.py"))
    plugin = sorted(
        p
        for p in M.PLUGIN.rglob("*.py")
        if "desktop" not in p.relative_to(M.PLUGIN).parts
    )
    return paquet + plugin


# ---------------------------------------------------------------- A1-13


def test_a1_13_plugin_yaml():
    donnees = yaml.safe_load((M.PLUGIN / "plugin.yaml").read_text(encoding="utf-8"))
    assert donnees["name"] == "orion"
    assert donnees["kind"] == "standalone"
    assert str(donnees.get("version") or "").strip()
    assert str(donnees.get("description") or "").strip()
    assert not donnees.get("provides_hooks")
    assert not donnees.get("provides_tools")


def test_a1_13_register_n_enregistre_rien():
    chemin = M.PLUGIN / "__init__.py"
    spec = importlib.util.spec_from_file_location("orion_plugin_essai", chemin)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    appels = []

    class Ctx:
        def __getattr__(self, nom):
            def appel(*a, **k):
                appels.append(nom)

            return appel

    mod.register(Ctx())
    assert appels == []


def test_a1_13_manifest():
    donnees = json.loads(
        (M.PLUGIN / "dashboard" / "manifest.json").read_text(encoding="utf-8")
    )
    assert donnees["name"] == "orion"
    assert str(donnees.get("label") or "").strip()
    assert donnees["api"] == "plugin_api.py"
    assert donnees["tab"]["path"] == "/orion"
    assert donnees["tab"]["hidden"] is True
    entree = donnees.get("entry", "dist/index.js")
    assert not entree.startswith("/") and ".." not in entree.split("/")


# ---------------------------------------------------------------- A1-14


def test_a1_14_les_imports_de_plugin_api():
    texte = (M.PLUGIN / "dashboard" / "plugin_api.py").read_text(encoding="utf-8")
    for noeud in ast.walk(ast.parse(texte)):
        if isinstance(noeud, ast.Import):
            for a in noeud.names:
                assert a.name.split(".")[0] not in (
                    "fastapi",
                    "pydantic",
                    "starlette",
                ), a.name
        if isinstance(noeud, ast.ImportFrom) and noeud.module:
            racine = noeud.module.split(".")[0]
            assert racine not in ("pydantic", "starlette"), noeud.module
            if racine == "fastapi":
                assert noeud.module == "fastapi"
                assert {a.name for a in noeud.names} <= {"APIRouter", "HTTPException"}
    assert "EMPIRE_HARNAIS_SRC" in texte


def test_a1_14_exactement_trois_routes(monkeypatch):
    mod = M.charger_plugin_api(monkeypatch)
    assert isinstance(mod.router, M.APIRouter)
    vues = sorted((m, c) for m, c, _ in mod.router.routes)
    assert vues == [
        ("GET", "/instantane"),
        ("GET", "/source/{nom}"),
        ("POST", "/demande"),
    ]


def poser_reglages(monkeypatch, reg):
    monkeypatch.setattr(M.module("api"), "reglages", lambda chemin=None: reg)


def test_a1_14_get_instantane_et_source(tmp_path, monkeypatch):
    scene_tableau(tmp_path)
    reg = M.reglages(tmp_path)
    poser_reglages(monkeypatch, reg)
    mod = M.charger_plugin_api(monkeypatch)
    doc = M.appeler(M.route(mod, "GET", "/instantane"))
    assert doc["format"] == 1
    attendu = M.instant(reg)["sources"]["tableau:default"]["valeur"]
    assert doc["sources"]["tableau:default"]["valeur"] == attendu
    src = M.appeler(M.route(mod, "GET", "/source/{nom}"), "tableau:default")
    assert src["valeur"] == attendu
    with pytest.raises(M.HTTPException) as exc:
        M.appeler(M.route(mod, "GET", "/source/{nom}"), "inconnue")
    assert exc.value.status_code == 404


def test_a1_14_post_demande_vers_une_carte(tmp_path, monkeypatch):
    kanban = M.installer_hermes(monkeypatch)
    poser_reglages(monkeypatch, M.reglages(tmp_path))
    mod = M.charger_plugin_api(monkeypatch)
    rendu = M.appeler(M.route(mod, "POST", "/demande"), {"titre": "Un rendez-vous"})
    cle = M.cle_attendue("Un rendez-vous")
    assert rendu == {
        "carte": "t_0001",
        "cle": cle,
        "board": "default",
        "assigne": "default",
    }
    assert kanban.creations[0]["idempotency_key"] == cle
    assert kanban.creations[0]["assignee"] == "default"


def test_a1_14_demande_refusee_422(tmp_path, monkeypatch):
    kanban = M.installer_hermes(monkeypatch)
    poser_reglages(monkeypatch, M.reglages(tmp_path))
    mod = M.charger_plugin_api(monkeypatch)
    with pytest.raises(M.HTTPException) as exc:
        M.appeler(M.route(mod, "POST", "/demande"), {"titre": "  "})
    assert exc.value.status_code == 422
    assert kanban.creations == []


def test_a1_14_hermes_en_panne_503_sans_recopier(tmp_path, monkeypatch):
    M.installer_hermes(monkeypatch, panne=RuntimeError("base verrouillée"))
    poser_reglages(monkeypatch, M.reglages(tmp_path))
    mod = M.charger_plugin_api(monkeypatch)
    corps = {"titre": "TITRE-MARQUE", "texte": "TEXTE-MARQUE"}
    with pytest.raises(M.HTTPException) as exc:
        M.appeler(M.route(mod, "POST", "/demande"), corps)
    assert exc.value.status_code == 503
    assert "TITRE-MARQUE" not in str(exc.value.detail)
    assert "TEXTE-MARQUE" not in str(exc.value.detail)


def test_a1_14_reglages_refuses_503(tmp_path, monkeypatch):
    def refus(chemin=None):
        raise config.ReglagesInvalides(
            [config.Erreur("orion.flux.jours", 0, "un entier")]
        )

    monkeypatch.setattr(M.module("api"), "reglages", refus)
    mod = M.charger_plugin_api(monkeypatch)
    with pytest.raises(M.HTTPException) as exc:
        M.appeler(M.route(mod, "GET", "/instantane"))
    assert exc.value.status_code == 503


def test_a1_14_le_personnel_absent_des_reponses(tmp_path, monkeypatch):
    M.registre_personnel(
        tmp_path, [{"cas": "CAS-INTIME-XYZ", "verdict": "VERDICT-XYZ"}]
    )
    poser_reglages(monkeypatch, M.reglages(tmp_path))
    mod = M.charger_plugin_api(monkeypatch)
    doc = M.appeler(M.route(mod, "GET", "/instantane"))
    src = M.appeler(M.route(mod, "GET", "/source/{nom}"), "personnel")
    texte = json.dumps([doc, src], ensure_ascii=False)
    assert "CAS-INTIME-XYZ" not in texte and "VERDICT-XYZ" not in texte
    assert src["valeur"] == {"fiches": 1}


# ---------------------------------------------------------------- A1-17


def test_a1_17_les_defauts():
    """Redit à l'intégration de la vague 2 : defauts.yaml égale les défauts du module, ceux
    d'A1 plus les clés de V2-0 (complet, projets, trois péremptions, souhaits_max)."""
    from empire_harnais.orion.commun import DEFAUTS

    donnees = yaml.safe_load((M.MODULE / "defauts.yaml").read_text(encoding="utf-8"))
    assert donnees == {"orion": DEFAUTS}
    a1 = {k: v for k, v in DEFAUTS.items() if k in M.DEFAUTS}
    assert {k: v for k, v in a1.items() if not isinstance(v, dict)} == {
        k: v for k, v in M.DEFAUTS.items() if not isinstance(v, dict)
    }


# ---------------------------------------------------------------- A1-18


def test_a1_18_les_fichiers_du_paquet():
    manquants = [n for n in FICHIERS_DU_PAQUET if not (M.MODULE / n).is_file()]
    assert manquants == []


def test_a1_18_taille_tirets_et_noms_d_instance():
    fichiers = fichiers_python()
    assert len(fichiers) >= 9
    textes = fichiers + [
        M.PLUGIN / "plugin.yaml",
        M.PLUGIN / "dashboard" / "manifest.json",
        M.MODULE / "defauts.yaml",
    ]
    for chemin in textes:
        texte = chemin.read_text(encoding="utf-8")
        nom = str(chemin)
        if chemin.suffix == ".py":
            assert len(texte.splitlines()) <= 400, nom
        assert "—" not in texte and "–" not in texte, nom
        for interdit in NOMS_D_INSTANCE:
            assert not re.search(re.escape(interdit), texte, re.IGNORECASE), (
                nom,
                interdit,
            )


def test_a1_18_aucun_import_de_hermes_ni_de_fastapi_au_niveau_du_module():
    modules = sorted(M.MODULE.glob("*.py"))
    assert len(modules) >= 7, "le paquet empire_harnais.orion manque"
    for chemin in modules:
        arbre = ast.parse(chemin.read_text(encoding="utf-8"))
        a_voir = list(arbre.body)
        while a_voir:
            noeud = a_voir.pop()
            if isinstance(noeud, (ast.Try, ast.If, ast.With)):
                for champ in ("body", "orelse", "finalbody", "handlers"):
                    a_voir.extend(getattr(noeud, champ, []) or [])
            if isinstance(noeud, ast.ExceptHandler):
                a_voir.extend(noeud.body)
            noms = []
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif (
                isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module
            ):
                noms = [noeud.module]
            for n in noms:
                assert n.split(".")[0] not in ("hermes_cli", "fastapi"), (
                    chemin.name,
                    n,
                )
