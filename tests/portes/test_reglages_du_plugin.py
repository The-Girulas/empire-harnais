"""Le fichier de réglages qu'un plugin nomme, et la forme de `register()` (paquet V1).

Les deux plugins (`empire`, `empire-observateur`) chargent les modules du harnais avec un chemin
d'empire.yaml qu'ils résolvent eux-mêmes, avant tout import du harnais (la résolution doit tenir
quand le harnais manque) :
- `empire_config` absolu (ou `~/...`), tel quel ;
- absent : `~/.config/empire/empire.yaml`, l'instance (docs/INTERFACES.md, § 2, règle 3) ;
- relatif, vide ou d'un autre type : refusé, nommé (le répertoire courant d'une passerelle est
  `Officine`, celui d'un worker le dossier de sa carte, où l'agent écrit).
Le harnais reçoit toujours un fichier nommé : absent, `config.charger` lève, et les portes se
ferment au lieu de lire les défauts. Hors de Hermes : les modules des plugins se chargent par
leur chemin, sans Hermes (ils n'importent Hermes que dans leurs crochets).
"""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
PLUGINS = ("empire", "empire-observateur")


def _plugin(nom: str):
    spec = importlib.util.spec_from_file_location(
        f"plugin_{nom.replace('-', '_')}_v1", DEPOT / "plugins" / nom / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(params=PLUGINS)
def plugin(request):
    return _plugin(request.param)


def test_absent_le_plugin_nomme_l_instance_de_la_maison(plugin, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "empire.yaml").write_text(
        "{}\n"
    )  # jamais lu : il n'est même pas regardé
    attendu = tmp_path / ".config" / "empire" / "empire.yaml"
    assert plugin.chemin_config(None) == str(attendu)


@pytest.mark.parametrize("brut", ["/srv/empire/empire.yaml", "/x/../y/empire.yaml"])
def test_un_chemin_absolu_est_pris_tel_quel(plugin, brut):
    assert plugin.chemin_config(brut) == brut


def test_le_tilde_est_developpe(plugin, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert plugin.chemin_config("~/essai/empire.yaml") == str(
        tmp_path / "essai" / "empire.yaml"
    )


@pytest.mark.parametrize(
    "brut", ["empire.yaml", "./empire.yaml", "../empire.yaml", "$HOME/empire.yaml"]
)
def test_un_chemin_relatif_est_refuse_et_nomme(plugin, brut):
    with pytest.raises(plugin.ReglageRefuse) as refus:
        plugin.chemin_config(brut)
    assert "relatif" in str(refus.value) and brut in str(refus.value)


@pytest.mark.parametrize("brut", ["", "   ", 3, ["/a.yaml"], {"chemin": "/a"}])
def test_vide_ou_d_un_autre_type_est_refuse(plugin, brut):
    with pytest.raises(plugin.ReglageRefuse) as refus:
        plugin.chemin_config(brut)
    assert "empire_config" in str(refus.value)


def test_les_deux_plugins_resolvent_de_meme(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    empire, observateur = (_plugin(nom) for nom in PLUGINS)
    for brut in (None, "/a/b.yaml", "~/c.yaml"):
        assert empire.chemin_config(brut) == observateur.chemin_config(brut)


def test_le_harnais_charge_ailleurs_est_refuse(plugin, tmp_path):
    """`harnais_src` posé doit être l'origine du harnais déjà importé dans le processus."""
    src = Path(__file__).resolve().parents[2] / "src"
    assert plugin.verifier_origine(src, src) is None
    with pytest.raises(plugin.ReglageRefuse) as refus:
        plugin.verifier_origine(tmp_path / "autre" / "src", src)
    assert "déjà chargé" in str(refus.value) and str(tmp_path) in str(refus.value)


@pytest.mark.parametrize("nom", PLUGINS)
def test_register_commence_par_son_try(nom):
    """Rien avant le `try` de `register()` qui puisse lever : sa première instruction l'ouvre."""
    arbre = ast.parse((DEPOT / "plugins" / nom / "__init__.py").read_text())
    (register,) = [
        n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "register"
    ]
    corps = [
        n
        for n in register.body
        if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
    ]
    assert isinstance(corps[0], ast.Try), ast.dump(corps[0])[:200]
