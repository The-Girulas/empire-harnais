"""H3-3 (AP46) : la revue adverse pour un profil sans terminal, par un outil du plugin `empire`.

Tests d'acceptation de l'auteur neuf du paquet H3, écrits avant le code
([source privée], H3-3). Le soldat ne les
récrit pas. La voie retenue ici est celle que recommande la source en premier : un outil du
plugin `empire` qui rend le dossier et la consigne ([source privée]
de la campagne). Le pilote la tranche avant le soldat ; s'il retient la routine, ce fichier se
redit.

La Poste n'a pas de terminal et ne peut pas lancer `empire adverse dossier` ni `consigne`. Un
général en Docker n'a peut-être pas le harnais dans son conteneur. L'outil `empire_adverse`
tourne dans la passerelle, où le harnais se charge : il rend le même objet JSON que la ligne de
commande, lit la carte du worker dans la base du Tableau en lecture seule, et ne lève jamais.
Un `ctx` sans `register_tool` enregistre les mêmes crochets qu'avant.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import itertools
import json
import logging
from pathlib import Path

import pytest
import yaml

DEPOT = Path(__file__).resolve().parents[2]
TESTS = DEPOT / "tests"
PLUGIN = DEPOT / "plugins" / "empire"
NOM = "empire_adverse"
_COMPTEUR = itertools.count()


class Ctx:
    """Le contexte d'un plugin, sans Hermes : les crochets et les outils, notés."""

    def __init__(self, reglages: dict, profil: str = "poste"):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, object]] = []
        self.outils: list[dict] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))

    def register_tool(self, *args, **kwargs):
        champs = ("name", "toolset", "schema", "handler")
        appel = dict(zip(champs, args))
        appel.update(kwargs)
        self.outils.append(appel)


class CtxSansOutil:
    """Un contexte d'avant les outils : register_hook seul."""

    def __init__(self, reglages: dict, profil: str = "poste"):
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
    nom_module = f"plugin_empire_h3_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(nom_module, PLUGIN / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom_module).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def montage(monkeypatch):
    """Le montage du paquet R (une carte synthétique du Tableau), depuis `tests/adverse/`."""
    monkeypatch.syspath_prepend(str(TESTS))
    return importlib.import_module("adverse.fin_r_montage")


@pytest.fixture
def lieu(tmp_path, monkeypatch, montage):
    """Un empire.yaml d'essai, la base d'une carte sensible à deux tours, le worker posé."""
    for variable in ("HERMES_KANBAN_TASK", "HERMES_KANBAN_DB", "HERMES_KANBAN_HOME"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("HERMES_PROFILE", "poste")
    monkeypatch.setenv("HERMES_PROFILE_NAME", "poste")
    config = montage.ecrire_config(tmp_path)
    carte = montage.carte_deux_tours()
    base = carte.ecrire_base(tmp_path / "hermes" / "kanban.db")
    show = carte.ecrire_show(tmp_path)
    return {"config": config, "base": base, "show": show, "carte": carte}


def _outil(ctx) -> dict:
    noms = [o.get("name") for o in ctx.outils]
    assert noms == [NOM], f"outils enregistrés : {noms}"
    return ctx.outils[0]


def _appeler(outil: dict, params: dict) -> dict:
    rendu = outil["handler"](params)
    assert isinstance(rendu, str), type(rendu)
    objet = json.loads(rendu)
    assert isinstance(objet, dict)
    return objet


def _commande(capsys, *argv: str) -> dict:
    cli = importlib.import_module("empire_harnais.cli")
    capsys.readouterr()
    code = cli.main(list(argv))
    sortie = capsys.readouterr().out
    assert code in (0, 1), sortie
    return json.loads(sortie)


# ---------------------------------------------------------------- H3-3a, l'outil enregistré


def test_h3_3a_le_plugin_enregistre_l_outil_empire_adverse(lieu):
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    outil = _outil(ctx)
    assert callable(outil["handler"])
    assert isinstance(outil.get("toolset"), str) and outil["toolset"]
    schema = outil["schema"]
    assert schema["name"] == NOM
    assert isinstance(schema.get("description"), str) and schema["description"].strip()
    proprietes = schema["parameters"]["properties"]
    assert set(proprietes["action"]["enum"]) == {"dossier", "consigne"}
    assert set(proprietes["role"]["enum"]) == {"controleur", "executant"}
    assert "carte" in proprietes
    assert schema["parameters"]["required"] == ["action"]


def test_h3_3a_le_manifeste_declare_l_outil():
    manifeste = yaml.safe_load((PLUGIN / "plugin.yaml").read_text(encoding="utf-8"))
    assert manifeste.get("provides_tools") == [NOM]


def test_h3_3a_les_crochets_ne_changent_pas_avec_l_outil(lieu):
    avec = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(avec)
    sans = CtxSansOutil({"empire_config": str(lieu["config"])})
    _plugin().register(sans)
    assert [n for n, _ in avec.crochets] == [n for n, _ in sans.crochets]
    assert [r.__qualname__ for _, r in avec.crochets] == [
        r.__qualname__ for _, r in sans.crochets
    ]
    assert sans.crochets and not hasattr(sans, "outils")


# ---------------------------------------------------------------- H3-3b, la consigne


@pytest.mark.parametrize("role", ["controleur", "executant"])
def test_h3_3b_la_consigne_est_celle_de_la_commande(lieu, capsys, role):
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    rendu = _appeler(_outil(ctx), {"action": "consigne", "role": role})
    attendu = _commande(
        capsys, "adverse", "consigne", "--role", role, "--config", str(lieu["config"])
    )
    assert rendu == attendu


def test_h3_3b_la_consigne_de_l_executant_nomme_l_outil(lieu, montage):
    consigne = importlib.import_module("empire_harnais.adverse.consigne")
    texte = consigne.consigne("executant", montage.reglages(lieu["config"].parent))
    assert NOM in texte


# ---------------------------------------------------------------- H3-3c, le dossier


def test_h3_3c_le_dossier_de_la_carte_du_worker(lieu, capsys, monkeypatch):
    monkeypatch.setenv("HERMES_KANBAN_DB", str(lieu["base"]))
    monkeypatch.setenv("HERMES_KANBAN_TASK", lieu["carte"].ident)
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    empreinte = hashlib.sha256(lieu["base"].read_bytes()).hexdigest()
    rendu = _appeler(_outil(ctx), {"action": "dossier"})
    attendu = _commande(
        capsys, "adverse", "dossier", "--show", str(lieu["show"]),
        "--config", str(lieu["config"]),
    )  # fmt: skip
    assert set(attendu) == {"carte", "dossier"}
    assert rendu == attendu
    assert hashlib.sha256(lieu["base"].read_bytes()).hexdigest() == empreinte


def test_h3_3c_le_dossier_d_une_carte_nommee(lieu, capsys, monkeypatch):
    monkeypatch.setenv("HERMES_KANBAN_DB", str(lieu["base"]))
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    rendu = _appeler(_outil(ctx), {"action": "dossier", "carte": lieu["carte"].ident})
    attendu = _commande(
        capsys, "adverse", "dossier", "--show", str(lieu["show"]),
        "--config", str(lieu["config"]),
    )  # fmt: skip
    assert rendu == attendu


def test_h3_3c_avant_la_fin_des_tours_le_refus_de_la_commande(
    tmp_path, lieu, capsys, monkeypatch, montage
):
    carte = montage.Carte().tour(objections=(("O1", "la pièce 3 n'est pas signée"),))
    base = carte.ecrire_base(tmp_path / "autre" / "kanban.db")
    show = carte.ecrire_show(tmp_path / "autre")
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    monkeypatch.setenv("HERMES_KANBAN_TASK", carte.ident)
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    rendu = _appeler(_outil(ctx), {"action": "dossier"})
    attendu = _commande(
        capsys, "adverse", "dossier", "--show", str(show),
        "--config", str(lieu["config"]),
    )  # fmt: skip
    assert set(attendu) == {"refus"}
    assert rendu == attendu


# ---------------------------------------------------------------- H3-3d, jamais d'exception


@pytest.mark.parametrize(
    "params",
    [
        {"action": "ecrire"},
        {"action": "consigne", "role": "tiers"},
        {"action": "consigne"},
        {"action": "dossier", "carte": "t_absente"},
        {},
    ],
    ids=["action-inconnue", "role-inconnu", "sans-role", "carte-absente", "vide"],
)
def test_h3_3d_une_demande_fautive_rend_une_erreur_sans_lever(
    lieu, monkeypatch, params
):
    monkeypatch.setenv("HERMES_KANBAN_DB", str(lieu["base"]))
    ctx = Ctx({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    rendu = _appeler(_outil(ctx), params)
    assert set(rendu) & {"erreur", "refus"}, rendu


def test_h3_3d_en_panne_l_outil_rend_une_erreur(lieu):
    ctx = CtxQuiLeve({"empire_config": str(lieu["config"])})
    _plugin().register(ctx)
    rendu = _appeler(_outil(ctx), {"action": "consigne", "role": "controleur"})
    assert "erreur" in rendu


# ---------------------------------------------------------------- H3-3e, la doc


@pytest.mark.parametrize("doc", ["adverse.md", "INTERFACES.md"])
def test_h3_3e_la_doc_nomme_l_outil(doc):
    assert NOM in (DEPOT / "docs" / doc).read_text(encoding="utf-8")


def test_h3_3e_la_doc_de_la_revue_dit_la_voie_sans_terminal():
    texte = (DEPOT / "docs" / "adverse.md").read_text(encoding="utf-8")
    assert "sans terminal" in texte
