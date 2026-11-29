"""Les réglages du crochet de l'irréversible, rangés par foyer Hermes (paquet V1, R64).

Une passerelle multiplexée sert plusieurs profils dans un seul processus, où `empire_harnais` est
importé une fois (hermes_cli/plugins_loader.py:700-709). Un cache global au module suivrait le
dernier `configurer()` : un profil jugerait avec les réglages d'un autre. Le cache est donc rangé
par foyer, lu au moment de l'appel (`get_hermes_home()`, que la passerelle surcharge pour chaque
tour routé, gateway/run.py:1802-1835).

Dans le vrai Hermes (tests/portes/multi_profil_reel.py, mode `modules`) : deux profils réglés
chacun sur leur empire.yaml jugent chacun avec le sien, dans les deux ordres ; un foyer jamais
réglé ne lit pas la résolution du harnais (`./empire.yaml`) : sa porte est fermée et nommée.
Hors de Hermes (ligne de commande, ces tests) : une seule clé, un tel processus ne sert qu'une
instance.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from empire_harnais.irreversible import crochets, reglages

from .conftest import charge, ecrire_empire, profil

_SPEC = importlib.util.spec_from_file_location(
    "hermes_isole_irreversible",
    Path(__file__).parents[1] / "portes" / "hermes_isole.py",
)
hi = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(hi)

SCRIPT = hi.ICI / "multi_profil_reel.py"
A, B, C = "a-essai", "b-essai", "c-essai"
CLASSE_ESSAI = {
    "nom": "envoi_essai",
    "nature": "externe",
    "approbateur": "monarque",
    "outils": ["essai_envoyer"],
}


def test_hors_de_hermes_une_seule_cle(racine, monkeypatch):
    """Hors d'un processus Hermes, le foyer est une clé unique : HERMES_HOME peut changer après
    `configurer()` (les tests y simulent le profil de la séance), le fichier réglé reste lu."""
    assert reglages.foyer() == reglages.HORS_HERMES
    plus = {"irreversible": {"classes_instance": [CLASSE_ESSAI]}}
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, "juriste")
    assert reglages.foyer() == reglages.HORS_HERMES
    rendu = crochets.pre_tool_call(**charge("essai_envoyer"))
    assert rendu and rendu["message"].startswith(
        "Action irréversible refusée : essai_envoyer"
    )


def _modules(tmp_path: Path, ordre: list[str]) -> dict:
    racine = hi.preparer_racine(tmp_path)
    src = hi.copier_harnais(tmp_path / "harnais")
    for nom in (A, B, C):
        (racine / "profiles" / nom).mkdir(parents=True)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    # Le Tableau de l'essai vit à la racine (l'observateur y lit la carte close).
    tableau = {"chemins": {"hermes": str(racine)}}
    garde = {"irreversible": {"classes_instance": [CLASSE_ESSAI]}}
    fichiers = {
        A: ecrire_empire(tmp_path / "a", tableau),
        B: ecrire_empire(tmp_path / "b", {**tableau, **garde}),
    }
    # Le répertoire courant du processus porte un empire.yaml où l'envoi d'essai passerait.
    ecrire_empire(tmp_path, tableau)
    plan = {
        "mode": "modules",
        "ordre": ordre,
        "jamais_regle": C,
        "harnais_src": str(src),
        "config": {nom: str(f) for nom, f in fichiers.items()},
    }
    (tmp_path / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    return hi.lancer(
        SCRIPT,
        str(tmp_path / "plan.json"),
        racine=racine,
        maison=tmp_path / "maison",
        cwd=tmp_path,
    )


@hi.exige_hermes
@pytest.mark.parametrize("ordre", [[A, B], [B, A]], ids=["a-puis-b", "b-puis-a"])
def test_chaque_foyer_juge_avec_son_empire_yaml(tmp_path, ordre):
    rapport = _modules(tmp_path, ordre)
    v = rapport["verdicts"]
    assert v[A]["envoi"] is None and v[A]["panne"] is None
    assert v[B]["envoi"]["message"].startswith(
        "Action irréversible refusée : essai_envoyer"
    )
    assert v[B]["panne"] is None
    # Les foyers sont ceux que Hermes lit sous la portée de chaque profil, distincts.
    assert len(set(rapport["foyers"].values())) == 3
    assert rapport["foyers"][A].endswith(f"/profiles/{A}")


@hi.exige_hermes
def test_un_foyer_jamais_regle_ferme_la_porte_sans_lire_le_repertoire_courant(tmp_path):
    """Le répertoire courant du processus porte un empire.yaml (celui de A, écrit dans
    tmp_path) : un foyer jamais réglé ne le lit pas, il est en panne nommée."""
    rapport = _modules(tmp_path, [A, B])
    v = rapport["verdicts"][C]
    assert v["panne"] == reglages.PANNE_FOYER
    assert "table de l'instance est inconnue" in v["envoi"]["message"]
    assert reglages.PANNE_FOYER in v["envoi"]["message"]
