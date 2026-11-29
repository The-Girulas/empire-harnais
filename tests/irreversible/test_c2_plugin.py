"""C2, le branchement dans le plugin `empire` : la relance et le crochet d'écriture.

Spécification : [source privée] du dépôt de la campagne, critères C2-10 à C2-13 et
C2-21. Le plugin est chargé depuis plugins/empire/ et réglé par un `ctx` d'essai, comme Hermes le
fait (`register(ctx)`, `ctx.get_config`, `ctx.register_hook` ; hermes_cli/plugins.py:943-965).
Chaque appel passe par tous les rappels `pre_tool_call`, dans l'ordre d'enregistrement, et le
premier blocage l'emporte (hermes_cli/plugins.py:1941-1992).

Seul Hermes est remplacé : les portes (B1) par un gardien d'essai qui rend le refus voulu
(`Portes.depuis_hermes`), et, pour la relance, `relance.refuser` par un enregistreur qui rend la
`Suite` voulue. L'irréversible (B5) est le vrai, réglé par l'empire.yaml d'essai.
"""

from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais import portes as portes_module

from .conftest import charge, ecrire_empire
from .tableau_c2 import ALERTES

DEPOT = Path(__file__).resolve().parents[2]
MSG_PORTE = (
    "Porte P4 (étape 4) : kanban_complete refusé (carte {carte}).\n"
    "- MANQUE-SORTIE-ETAPE-4 : la sortie de l'étape 4 est absente"
)
MSG_PANNE = (
    "Porte de l'Empire fermée : réglages illisibles (OSError : disque). "
    "kanban_complete refusé ; prévenir le pilote."
)
ENTETE = "---\nregistre: decisions\nredacteur: default\nrelecture: hebdomadaire\nlecteurs: [tous]\n---\n"


def _relance():
    return importlib.import_module("empire_harnais.irreversible.relance")


def _plugin():
    """Le module du plugin, chargé depuis plugins/empire/ (il n'est pas un paquet installé)."""
    spec = importlib.util.spec_from_file_location(
        "plugin_empire_c2", DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Ctx:
    """Ce que le plugin lit de Hermes : ses réglages, le nom du profil, l'enregistrement."""

    def __init__(self, reglages: dict, profil: str):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, object]] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))


class Gardien:
    """Les portes d'essai : rendent, pour un outil, la directive voulue ; sinon laissent passer."""

    def __init__(self):
        self.reponses: dict[str, dict] = {}

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        return self.reponses.get(tool_name)


class Enregistreur:
    """`relance.refuser` remplacé : note chaque appel, rend les suites voulues dans l'ordre."""

    def __init__(self, suites):
        self.suites = list(suites)
        self.appels: list[dict] = []

    def __call__(self, tableau, reglages, *, board, carte, source, raison, **autres):
        self.appels.append({"reglages": reglages, "board": board, "carte": carte,
                            "source": source, "raison": raison})  # fmt: skip
        return self.suites.pop(0)


def appeler(ctx: Ctx, outil: str, args: dict) -> dict | None:
    """Comme Hermes : chaque rappel `pre_tool_call`, le premier blocage valide l'emporte. Les
    neuf crochets de la fin seuls : les gardes de la vague 2 lisent la carte par Hermes, absent
    ici, et se jugent dans tests/portes/test_integ_v2_crochets.py."""
    blocages = []
    for nom, rappel in ctx.crochets[:9]:
        if nom != "pre_tool_call":
            continue
        directive = rappel(**charge(outil, args))
        if (
            isinstance(directive, dict)
            and directive.get("action") == "block"
            and isinstance(directive.get("message"), str)
        ):
            blocages.append(directive)
    return blocages[0] if blocages else None


@pytest.fixture
def fichier(racine) -> Path:
    return ecrire_empire(racine, {"alertes": ALERTES})


@pytest.fixture
def gardien(monkeypatch) -> Gardien:
    g = Gardien()
    monkeypatch.setattr(
        portes_module.Portes,
        "depuis_hermes",
        classmethod(lambda cls, ctx, chemin_config=None: g),
    )
    return g


def brancher(fichier: Path, profil: str, monkeypatch) -> Ctx:
    """Le profil de l'appel, tel que Hermes le pose (registres/redacteur.py:25-27), puis le
    plugin enregistré avec `empire_config` absolu."""
    monkeypatch.setenv("HERMES_PROFILE", profil)
    monkeypatch.setenv("HERMES_PROFILE_NAME", profil)
    ctx = Ctx({"empire_config": str(fichier)}, profil)
    _plugin().register(ctx)
    return ctx


def enregistreur(monkeypatch, *suites) -> Enregistreur:
    relance = _relance()
    rec = Enregistreur(suites)
    monkeypatch.setattr(relance, "refuser", rec)
    return rec


def reglages_du_fichier(appel: dict, racine: Path) -> None:
    """C2-13 : les réglages passés sont ceux de `empire_config`, pas ceux d'un autre fichier."""
    reglages = appel["reglages"]
    assert isinstance(reglages, dict)
    vault = Path(str(config.valeur(reglages, "chemins.empire"))).expanduser()
    assert vault == racine / "Empire"


# ---------------------------------------------------------------- C2-10, C2-13


def test_c2_10_refus_de_la_porte_en_worker(racine, fichier, gardien, monkeypatch):
    relance = _relance()
    rec = enregistreur(
        monkeypatch,
        relance.Suite(arretee=False, message="SUITE-UNE"),
        relance.Suite(arretee=True, message="SUITE-DEUX"),
    )
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_10")
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "campagne")
    gardien.reponses["kanban_complete"] = {"action": "block",
                                           "message": MSG_PORTE.format(carte="t_10")}  # fmt: skip
    ctx = brancher(fichier, "chasseur", monkeypatch)
    args = {"summary": "fini", "artifacts": []}

    premier = appeler(ctx, "kanban_complete", args)
    assert premier is not None, "la clôture refusée par la porte doit rester refusée"
    assert "MANQUE-SORTIE-ETAPE-4" in premier["message"]
    assert "SUITE-UNE" in premier["message"]
    assert len(rec.appels) == 1
    appel = rec.appels[0]
    assert appel["source"] == relance.PORTE
    assert (appel["carte"], appel["board"]) == ("t_10", "campagne")
    assert "MANQUE-SORTIE-ETAPE-4" in appel["raison"]
    reglages_du_fichier(appel, racine)

    second = appeler(ctx, "kanban_complete", args)
    assert second is not None
    assert "MANQUE-SORTIE-ETAPE-4" in second["message"]
    assert "SUITE-DEUX" in second["message"]
    assert len(rec.appels) == 2


def test_c2_10_refus_de_la_porte_carte_nommee(racine, fichier, gardien, monkeypatch):
    relance = _relance()
    rec = enregistreur(
        monkeypatch,
        relance.Suite(arretee=False, message="SUITE-REVUE"),
        relance.Suite(arretee=False, message="SUITE-DEFAUT"),
    )
    message = MSG_PORTE.format(carte="t_11").replace(
        "kanban_complete", "kanban_request_review"
    )
    gardien.reponses["kanban_request_review"] = {"action": "block", "message": message}
    ctx = brancher(fichier, "juriste", monkeypatch)

    revue = appeler(ctx, "kanban_request_review",
                    {"task_id": "t_11", "board": "b2", "summary": "à revoir"})  # fmt: skip
    assert revue is not None
    assert "SUITE-REVUE" in revue["message"]
    assert "MANQUE-SORTIE-ETAPE-4" in revue["message"]
    assert rec.appels[0]["source"] == relance.PORTE
    assert (rec.appels[0]["carte"], rec.appels[0]["board"]) == ("t_11", "b2")

    sans_board = appeler(
        ctx, "kanban_request_review", {"task_id": "t_12", "summary": "x"}
    )
    assert sans_board is not None and "SUITE-DEFAUT" in sans_board["message"]
    assert (rec.appels[1]["carte"], rec.appels[1]["board"]) == ("t_12", "default")


# ---------------------------------------------------------------- C2-11


def test_c2_11_refus_de_panne_ne_compte_pas(fichier, gardien, monkeypatch):
    rec = enregistreur(monkeypatch)
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_13")
    gardien.reponses["kanban_complete"] = {"action": "block", "message": MSG_PANNE}
    ctx = brancher(fichier, "chasseur", monkeypatch)
    directive = appeler(ctx, "kanban_complete", {"summary": "fini"})
    assert directive is not None
    assert directive["message"] == MSG_PANNE
    assert rec.appels == []


def test_c2_11_porte_ouverte_ou_carte_inconnue(fichier, gardien, monkeypatch):
    rec = enregistreur(monkeypatch)
    ctx = brancher(fichier, "chasseur", monkeypatch)
    # La porte laisse passer : rien à compter.
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_14")
    assert appeler(ctx, "kanban_complete", {"summary": "fini"}) is None
    # La porte refuse, mais aucune carte n'est nommée : rien à compter, le refus tient.
    monkeypatch.delenv("HERMES_KANBAN_TASK")
    gardien.reponses["kanban_complete"] = {"action": "block",
                                           "message": MSG_PORTE.format(carte="?")}  # fmt: skip
    directive = appeler(ctx, "kanban_complete", {"summary": "fini"})
    assert directive is not None and "MANQUE-SORTIE-ETAPE-4" in directive["message"]
    assert rec.appels == []


# ---------------------------------------------------------------- C2-12, C2-13


def test_c2_12_refus_du_controleur(racine, fichier, gardien, monkeypatch):
    relance = _relance()
    rec = enregistreur(
        monkeypatch,
        relance.Suite(arretee=False, message="SUITE-UNE"),
        relance.Suite(arretee=True, message="SUITE-ARRET"),
    )
    # Le worker du Contrôleur tient la revue de la carte même (kanban_db_dispatch.py:2812, 2852).
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_15")
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "campagne")
    ctx = brancher(fichier, "controleur", monkeypatch)
    args = {"reason": "Les preuves ne rejouent pas : RAISON-CONTROLEUR"}

    assert appeler(ctx, "kanban_request_changes", args) is None
    assert len(rec.appels) == 1
    appel = rec.appels[0]
    assert appel["source"] == relance.CONTROLEUR
    assert (appel["carte"], appel["board"]) == ("t_15", "campagne")
    assert "RAISON-CONTROLEUR" in appel["raison"]
    reglages_du_fichier(appel, racine)

    second = appeler(ctx, "kanban_request_changes", args)
    assert second is not None, (
        "au second refus, la carte n'est pas rendue à son exécutant"
    )
    assert "SUITE-ARRET" in second["message"]
    assert len(rec.appels) == 2


# C2-21 : le branchement du crochet se juge dans tests/irreversible/test_c2_ecriture.py
# (test_c2_21_branchement_de_la_zone). L'ancien test exigeait qu'Amadeus écrive son registre ancré,
# ce que la décision du Monarque du 16/11 (la zone permise) refuse ; retiré par le pilote.
