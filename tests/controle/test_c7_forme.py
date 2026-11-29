"""C7-20 · La commande `empire generaux` : ses quatre actions, ses codes, sa sortie lisible.

Tests d'acceptation de l'auteur neuf, écrits avant le code (`[source privée]`).
"""

from __future__ import annotations

import pytest

from .test_c7_montage import (
    ACTIONS,
    ENSEMBLES_POSTE,
    actions_posees,
    arbre_recherche,
    base_kanban,
    ecrire_config,
    ecrire_flux,
    lancer_texte,
    ligne_flux,
    profil,
    releve_outils,
    soul_de,
)


def test_c7_20_la_commande_pose_ses_quatre_actions():
    assert actions_posees() == set(ACTIONS)


@pytest.mark.parametrize("action", ACTIONS)
def test_c7_20_un_config_nomme_absent_rend_2(tmp_path, capsys, action):
    absent = tmp_path / "absent.yaml"
    flux = ecrire_flux(tmp_path / "flux.jsonl", [ligne_flux(0, "poste")])
    obligatoires = {
        "soul": [],
        "outils": ["--releve", str(tmp_path)],
        "echanges": ["--flux", str(flux)],
        "scripts": [],
    }

    code, _, erreur = lancer_texte(capsys, action, "--config", str(absent),
                                   *obligatoires[action])  # fmt: skip

    assert code == 2
    assert erreur.strip()


def test_c7_20_la_sortie_lisible_de_soul(tmp_path, capsys):
    hermes = tmp_path / "hermes"
    profil(hermes, "default", soul_de(300, ["patron"]), skills=(("patron", "patron"),))
    profil(hermes, "chasseur", soul_de(650, ["patron"]), skills=(("patron", "patron"),))
    cfg = ecrire_config(tmp_path, hermes)

    code, sortie, _ = lancer_texte(capsys, "soul", "--config", str(cfg))

    lignes = [x for x in sortie.splitlines() if x.strip()]
    assert any("chasseur" in x and "page" in x for x in lignes)
    assert not any("default" in x and "page" in x for x in lignes)
    assert len(lignes) >= 2
    assert code == 1


def test_c7_20_la_sortie_lisible_de_outils(tmp_path, capsys):
    releve = tmp_path / "releve"
    releve_outils(releve, "poste", "telegram", ENSEMBLES_POSTE)
    releve_outils(releve, "juriste", "cron", {"file": 4})
    cfg = ecrire_config(tmp_path)

    code, sortie, _ = lancer_texte(
        capsys, "outils", "--config", str(cfg), "--releve", str(releve)
    )

    lignes = [x for x in sortie.splitlines() if x.strip()]
    assert any("juriste" in x and "cron" in x for x in lignes)
    assert not any("poste" in x and "telegram" in x and "noyau" in x for x in lignes)
    assert code == 1


def test_c7_20_la_sortie_lisible_de_echanges(tmp_path, capsys):
    flux = ecrire_flux(
        tmp_path / "flux.jsonl",
        [ligne_flux(0, "poste", carte="t_1"), ligne_flux(30, "chasseur", carte="t_2")],
    )
    kanban = tmp_path / "kanban.db"
    base_kanban(kanban, [("t_1", "poste", "trace de la Poste", 10)])
    cfg = ecrire_config(tmp_path)

    code, sortie, _ = lancer_texte(
        capsys,
        "echanges",
        "--config",
        str(cfg),
        "--flux",
        str(flux),
        "--kanban",
        str(kanban),
    )

    lignes = [x for x in sortie.splitlines() if x.strip()]
    assert any("chasseur" in x for x in lignes)
    assert len(lignes) >= 2
    assert code == 1


def test_c7_20_la_sortie_lisible_de_scripts(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)
    cfg = ecrire_config(tmp_path, arbre["hermes"])

    code, sortie, _ = lancer_texte(
        capsys, "scripts", "--config", str(cfg), "--crontab", str(arbre["crontab"])
    )

    lignes = sortie.splitlines()
    assert any("direct" in x and str(arbre["mail_watch"]) in x for x in lignes)
    assert any("direct" in x and str(arbre["gardien"]) in x for x in lignes)
    propre = str(arbre["hermes"] / "scripts" / "propre.py")
    assert not any(propre in x for x in lignes)
    assert code == 1
