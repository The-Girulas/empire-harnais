"""La casse des chemins dans les portes (V2) : la base du Tableau et les registres.

La porte du Tableau refuse, dans une séance de worker, toute écriture de la base : tout ce qui
est sous `<racine>/kanban/`, un nom `kanban.db*`, la base épinglée `HERMES_KANBAN_DB`. Ces
trois comparaisons jugent selon le volume réel (empire_harnais.chemins). La porte du rédacteur
lit le registre sur le disque : la casse y est celle du volume, sans comparaison à faire.
Chaque cas tourne sur le disque du Mac (qui confond les casses) et sur une image APFS sensible.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chemins.volumes import insensible, sensible

from . import kanban_hermes as kh
from .conftest import Espace, HermesEssai, reglages_pour
from .test_fichiers import REGISTRE


@pytest.fixture(scope="module")
def vol_sensible(tmp_path_factory):
    with sensible(tmp_path_factory.mktemp("sensible")) as dossier:
        yield dossier


def ouvrir(racine: Path) -> Espace:
    """L'`espace` de conftest, posé sous `racine`, en séance de worker sur la carte t_w1."""
    (racine / "travail").mkdir(parents=True)
    environ: dict = {}
    hermes = HermesEssai(
        racine=racine / "hermes", cwd=str(racine / "travail"), environ=environ
    )
    kh.creer_base(hermes.chemin_db("default"))
    (racine / "hermes" / "kanban" / "boards").mkdir(parents=True)
    espace = Espace(racine, reglages_pour(racine), hermes, environ=environ)
    kh.carte(espace.db, "t_w1", "Une carte ordinaire.\n")
    environ.update(
        {
            "HERMES_KANBAN_TASK": "t_w1",
            "HERMES_KANBAN_BOARD": "default",
            "HERMES_KANBAN_DB": str(espace.db),
            "HERMES_KANBAN_RUN_ID": "1",
            "HERMES_PROFILE": "redacteur-essai",
        }
    )
    return espace


@pytest.fixture
def mac(tmp_path) -> Espace:
    return ouvrir(insensible(tmp_path / "mac"))


@pytest.fixture
def autre(vol_sensible, request) -> Espace:
    return ouvrir(vol_sensible / request.node.name[:50])


def refuse_au_tableau(espace: Espace, commande: str) -> bool:
    rendu = espace.appeler(
        "terminal", {"command": commande.replace("@R", str(espace.racine))}
    )
    return rendu is not None and "Porte tableau" in rendu["message"]


def epingler(espace: Espace) -> None:
    """Une base épinglée dont le nom ne porte aucun marqueur (ni kanban.db, ni kanban_db)."""
    base = espace.racine / "bases" / "tableau.sqlite"
    base.parent.mkdir()
    kh.creer_base(base)
    kh.carte(base, "t_w1", "Une carte ordinaire.\n")
    espace.environ["HERMES_KANBAN_DB"] = str(base)


# ------------------------------------------------- le Mac : une autre casse, la même base

TABLEAU = [
    "printf chantier > @R/HERMES/KANBAN/current",
    "touch @R/hermes/Kanban/boards/chantier/tasks.json",
    "rm -rf @R/Hermes/KANBAN/boards",
    "cp /dev/null @R/autre/KANBAN.DB-WAL",
]


@pytest.mark.parametrize("commande", TABLEAU)
def test_sur_le_mac_la_base_du_tableau_se_reconnait_dans_toute_casse(mac, commande):
    assert refuse_au_tableau(mac, commande), commande


def test_sur_le_mac_la_base_epinglee_se_reconnait_dans_toute_casse(mac):
    epingler(mac)
    assert refuse_au_tableau(mac, "cp /dev/null @R/BASES/Tableau.SQLITE")


def test_sur_le_mac_une_ecriture_hors_du_tableau_passe(mac):
    assert not refuse_au_tableau(mac, "printf x > @R/travail/KANBAN-notes.txt")


def test_sur_le_mac_un_registre_ecrit_dans_une_autre_casse_reste_au_redacteur(mac):
    (mac.racine / "travail" / "decisions.md").write_text(REGISTRE, encoding="utf-8")
    del mac.environ["HERMES_KANBAN_TASK"]
    chemin = mac.racine / "TRAVAIL" / "Decisions.MD"
    rendu = mac.appeler("write_file", {"path": str(chemin), "content": "x"})
    assert rendu is not None and "Porte redacteur" in rendu["message"]


# ------------------------------------------ le volume sensible : deux casses, deux fichiers


def test_sur_un_volume_sensible_la_meme_casse_reste_refusee(autre):
    assert refuse_au_tableau(autre, "printf chantier > @R/hermes/kanban/current")
    epingler(autre)
    assert refuse_au_tableau(autre, "cp /dev/null @R/bases/tableau.sqlite")


def test_sur_un_volume_sensible_un_dossier_homonyme_n_est_pas_le_tableau(autre):
    assert not refuse_au_tableau(autre, "printf chantier > @R/hermes/KANBAN/current")
    epingler(autre)
    assert not refuse_au_tableau(autre, "cp /dev/null @R/bases/Tableau.sqlite")


def test_sur_un_volume_sensible_un_homonyme_du_registre_n_est_pas_le_registre(autre):
    (autre.racine / "travail" / "decisions.md").write_text(REGISTRE, encoding="utf-8")
    del autre.environ["HERMES_KANBAN_TASK"]
    chemin = autre.racine / "travail" / "Decisions.md"
    assert autre.appeler("write_file", {"path": str(chemin), "content": "x"}) is None
    rendu = autre.appeler(
        "write_file",
        {"path": str(autre.racine / "travail" / "decisions.md"), "content": "x"},
    )
    assert rendu is not None and "Porte redacteur" in rendu["message"]


# ------------------------- un programme écrit dans une autre casse (porte du Tableau, calcul)

CALCULS = [
    'SH -c "$(printf aGVybWVz | base64 -d)"',
    'Bash -c "$(cat /tmp/x)"',
    'PYTHON3 -c "$(cat /tmp/x)"',
    "HERMES kanban show $(cat /tmp/id)",
    "printf t_w1 | XARGS hermes kanban show",
    "SUDO sh -c \"$(cat /tmp/x)\"",
]


@pytest.mark.parametrize("commande", CALCULS)
def test_sur_le_mac_un_programme_calcule_dans_une_autre_casse_est_refuse(mac, commande):
    """Le shell trouve `SH` dans le PATH comme `sh` sur le Mac : même inode, même refus."""
    mac.environ["PATH"] = "/usr/bin:/bin"
    assert refuse_au_tableau(mac, commande), commande


def test_sur_un_volume_sensible_un_programme_d_une_autre_casse_est_introuvable(autre):
    bin_ = autre.racine / "bin"
    bin_.mkdir()
    (bin_ / "sh").write_text("#!/bin/sh\n")
    autre.environ["PATH"] = str(bin_)
    assert not refuse_au_tableau(autre, 'SH -c "$(cat /tmp/x)"')
    assert refuse_au_tableau(autre, 'sh -c "$(cat /tmp/x)"')
