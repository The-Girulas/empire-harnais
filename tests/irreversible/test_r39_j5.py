"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés lues par l'irréversible.

Chaque essai joue la même scène avec deux valeurs de la clé ; seule la clé change. Les montages
(maison temporaire, `racine`, `ecrire_empire`) sont ceux de `conftest.py`.
"""

from __future__ import annotations

import datetime as dt
import shutil
import time

from empire_harnais import config
from empire_harnais.irreversible import autorisations, crochets, ecriture
from empire_harnais.irreversible.table import Table

from . import kanban as kb
from .conftest import autoriser, charge, ecrire_empire, profil

MAINTENANT = int(time.time())
LOIN = "2099-01-01T00:00:00+01:00"
CLASSE = {"nom": "envoi", "nature": "externe", "approbateur": "monarque"}


def _rendu(racine, monkeypatch, plus: dict, nom: str, outil: str, args=None):
    crochets.configurer(ecrire_empire(racine, plus))
    profil(monkeypatch, racine, nom)
    return crochets.pre_tool_call(**charge(outil, args))


def _bloque(rendu) -> bool:
    return isinstance(rendu, dict) and rendu.get("action") == "block"


def _evenements(*sortes):
    return [(s, c, MAINTENANT - 100 + i) for i, (s, c) in enumerate(sortes)]


def _worker(racine, monkeypatch, evenements) -> None:
    profil(monkeypatch, racine, "juriste")
    base = racine / "hermes" / "kanban.db"
    monkeypatch.setenv("HERMES_KANBAN_TASK", "t_go1")
    monkeypatch.setenv("HERMES_KANBAN_DB", str(base))
    monkeypatch.setenv("HERMES_KANBAN_BOARD", "default")
    kb.tableau(base, "t_go1", evenements)


def test_r39_garde__dossier_autorisations(racine):
    # Lecteurs : src/empire_harnais/irreversible/ecriture.py:69 et sources.py:90.
    orchestrateur = config.du_socle("profils.orchestrateur")

    def verdict(dossier: str):
        reglages = {
            "irreversible": {"zone_ecriture": [str(racine)]},
            "garde": {"dossier_autorisations": str(racine / dossier)},
        }
        args = {"path": str(racine / "a-garder" / "go.yaml"), "content": "x\n"}
        return ecriture.juger(
            "write_file", args, profil=orchestrateur, reglages=reglages
        )

    assert _bloque(verdict("a-garder"))
    assert verdict("ailleurs") is None


def test_r39_irreversible__autorisation_hors_agents(racine):
    # Lecteur : src/empire_harnais/irreversible/autorisations.py:130.
    autoriser(racine, "go", ["irreversible:deblocage"], LOIN)
    maintenant = dt.datetime.now().astimezone()

    def trouvee(exiger: bool):
        plus = {"irreversible": {"autorisation_hors_agents": exiger}}
        reglages = config.charger(ecrire_empire(racine, plus))
        return autorisations.chercher("deblocage", reglages, maintenant)

    assert trouvee(True) == autorisations.Trouvee(None, True)
    assert trouvee(False) == autorisations.Trouvee("C2-essai-go", False)


def test_r39_irreversible__classes():
    # Lecteur : src/empire_harnais/irreversible/table.py:147.
    def classe_de(outils: list[str]):
        table = Table.depuis_reglages(
            {"irreversible": {"classes": [{**CLASSE, "outils": outils}]}}
        )
        classe = table.classer("envoyer")
        return classe.nom if classe else None

    assert classe_de(["envoyer"]) == "envoi"
    assert classe_de(["autre"]) is None


def test_r39_irreversible__classes_instance():
    # Lecteur : src/empire_harnais/irreversible/table.py:148.
    def manque(instance: list | None):
        reglages = {"irreversible": {"classes": [], "classes_instance": instance}}
        table = Table.depuis_reglages(reglages)
        classe = table.classer("envoyer")
        return table.manque(), classe.nom if classe else None

    assert manque([{**CLASSE, "outils": ["envoyer"]}]) == (None, "envoi")
    assert manque(None) == ("irreversible.classes_instance non déclarée", None)


def test_r39_irreversible__outils_surs():
    # Lecteur : src/empire_harnais/irreversible/table.py:160.
    def est_sur(motifs: list[str]) -> bool:
        reglages = {"irreversible": {"classes": [], "outils_surs": motifs}}
        return Table.depuis_reglages(reglages).est_sur("lire_note")

    assert est_sur(["lire_*"]) is True
    assert est_sur(["ecrire_*"]) is False


def test_r39_irreversible__lanceurs():
    # Lecteurs : src/empire_harnais/irreversible/table.py:162 et deblocage.py:252.
    classe = {**CLASSE, "outils": ["envoyer"], "scripts": ["deposit_app"]}
    args = {"command": "python freelance/tools/deposit_app.py app_1"}

    def nommes(lanceurs: list[str]) -> list[tuple[str, str]]:
        reglages = {"irreversible": {"classes": [classe], "lanceurs": lanceurs}}
        table = Table.depuis_reglages(reglages)
        return [(c.nom, s) for c, s in table.scripts_nommes("terminal", args)]

    assert nommes(["terminal"]) == [("envoi", "deposit_app")]
    assert nommes(["execute_code"]) == []


def test_r39_generaux__actions_sans_porte(racine, monkeypatch):
    # Lecteur : src/empire_harnais/irreversible/table.py:225 (`generaux.<profil>.actions_sans_porte`).
    def rendu(classes: list[str]):
        plus = {"generaux": {"chasseur": {"actions_sans_porte": classes}}}
        return _rendu(racine, monkeypatch, plus, "chasseur", "send_application_email")

    assert rendu(["envoi_courriel"]) is None
    assert _bloque(rendu([]))


def test_r39_generaux__plafonds_jour(racine, monkeypatch):
    # Lecteur : src/empire_harnais/irreversible/table.py:233 (`generaux.<profil>.plafonds_jour`).
    def permis(plafond: int) -> int:
        shutil.rmtree(
            racine / "Empire" / "Flux", ignore_errors=True
        )  # le compte du jour
        plus = {"generaux": {"chasseur": {"plafonds_jour": {"courriels": plafond}}}}
        rendus = [
            _rendu(racine, monkeypatch, plus, "chasseur", "send_application_email")
            for _ in range(4)
        ]
        return sum(1 for r in rendus if r is None)

    assert permis(2) == 2
    assert permis(4) == 4


def test_r39_irreversible__genres_du_monarque(racine, monkeypatch):
    # Lecteur : src/empire_harnais/irreversible/attente.py:69 (la carte née bloquée).
    base = racine / "hermes" / "kanban.db"
    nee = "t_b0a7e001"
    kb.tableau(base, nee, _evenements(kb.bloque_a_la_creation()))

    def rendu(genres: list[str]):
        plus = {"irreversible": {"genres_du_monarque": genres}}
        return _rendu(
            racine, monkeypatch, plus, "default", "kanban_unblock", {"task_id": nee}
        )

    assert rendu(["needs_input"]) is None
    assert _bloque(rendu(["needs_input", "porte_initiale"]))


def test_r39_irreversible__marqueur_go(racine, monkeypatch):
    # Lecteurs : src/empire_harnais/irreversible/carte.py:53 et relance.py:123.
    def rendu(marqueur: str):
        (racine / "hermes" / "kanban.db").unlink(missing_ok=True)
        _worker(
            racine,
            monkeypatch,
            _evenements(kb.bloque("[go:message_agent] écrire à X"), kb.debloque()),
        )
        plus = {"irreversible": {"marqueur_go": marqueur}}
        crochets.configurer(ecrire_empire(racine, plus))
        return crochets.pre_tool_call(**charge("message_agent"))

    assert rendu("[go:{classe}]") is None
    assert _bloque(rendu("[ok:{classe}]"))


def test_r39_irreversible__validite_go(racine, monkeypatch):
    # Lecteur : src/empire_harnais/irreversible/crochets.py:122.
    vieux = [
        ("blocked", kb.bloque("[go:message_agent] x")[1], MAINTENANT - 7300),
        ("unblocked", None, MAINTENANT - 7200),
    ]
    _worker(racine, monkeypatch, vieux)

    def rendu(validite: str):
        plus = {"irreversible": {"validite_go": validite}}
        crochets.configurer(ecrire_empire(racine, plus))
        return crochets.pre_tool_call(**charge("message_agent"))

    assert rendu("1sem") is None
    assert _bloque(rendu("1h"))


def test_r39_irreversible__verrou_plafonds(racine, monkeypatch):
    # Lecteur : src/empire_harnais/irreversible/plafonds.py:32.
    (racine / "pas-un-dossier").write_text("x", encoding="utf-8")

    def rendu(verrou: str):
        plus = {"irreversible": {"verrou_plafonds": verrou}}
        return _rendu(racine, monkeypatch, plus, "chasseur", "send_application_email")

    assert rendu(str(racine / "etat" / "plafonds.lock")) is None
    assert (
        "en panne" in rendu(str(racine / "pas-un-dossier" / "plafonds.lock"))["message"]
    )
