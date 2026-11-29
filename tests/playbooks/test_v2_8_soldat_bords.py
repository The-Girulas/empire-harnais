"""V2-8, essais du soldat : les bords des playbooks du harnais, de l'index et de l'installation.

Ils s'ajoutent aux essais de l'auteur sans les récrire. Les données sont fictives, sous `tmp_path`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.playbooks import index, installer
from empire_harnais.playbooks.instancier import planifier

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "playbooks"
PROFILS = frozenset({"chef", "juge", "juriste", "tresorier", "poste"})
PARAMETRES = {
    "controle-fiscal": {"annee": "2025", "echeance": "2026-03-01"},
    "demenager": {"date_demenagement": "2027-01-15"},
    "recrutement-general": {
        "nom": "intendant",
        "domaine": "les comptes",
        "motif": "essai",
    },
}


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))


def reglages(**principal) -> dict:
    return config.fusionner(
        config.charger(),
        {
            "profils": {"orchestrateur": "chef", "controleur": "juge"},
            "principal": {"titre": "la Patronne", "nom": "Ada Martin", **principal},
            "boards": {"campagne": "essais"},
        },
    )


@pytest.mark.parametrize("nom", sorted(PARAMETRES))
def test_soldat_les_playbooks_du_harnais_s_instancient_sans_jeton_restant(nom):
    pb = yaml.safe_load((DOSSIER / f"{nom}.yaml").read_text(encoding="utf-8"))
    plan = planifier(
        pb,
        instance="essai-1",
        board="essais",
        profils=PROFILS,
        parametres=PARAMETRES[nom],
        reglages=reglages(),
    )
    assert plan.commandes
    for commande in plan.commandes:
        assert all("{{" not in x for x in commande.argv), commande.carte
    assert any("la Patronne" in " ".join(c.argv) for c in plan.commandes)


def test_soldat_les_assignees_des_roles_sont_resolus_dans_les_commandes():
    pb = yaml.safe_load((DOSSIER / "demenager.yaml").read_text(encoding="utf-8"))
    plan = planifier(
        pb, instance="essai-1", board="essais", profils=PROFILS,
        parametres=PARAMETRES["demenager"], reglages=reglages(),
    )  # fmt: skip
    cible = {c.carte: c.argv[c.argv.index("--assignee") + 1] for c in plan.commandes}
    assert cible["verification"] == "juge" and cible["classement"] == "chef"
    assert not any(v.startswith("@") for v in cible.values())


def test_soldat_un_role_inconnu_au_pilote_est_un_manque():
    from empire_harnais.playbooks.valider import valider

    pb = yaml.safe_load((DOSSIER / "demenager.yaml").read_text(encoding="utf-8"))
    assert valider(pb, PROFILS, reglages()) == []
    pb["pilote"] = "@intendant"
    manques = valider(pb, PROFILS, reglages())
    assert any("profils.intendant" in m for m in manques)


def test_soldat_l_installation_ne_laisse_pas_de_temporaire(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    (src / "alpha.yaml").write_text("playbook: alpha\nversion: 1\n", encoding="utf-8")
    installer.installer({}, source=src, destination=dest, executer=True)
    assert sorted(p.name for p in dest.iterdir()) == ["alpha.yaml"]


def test_soldat_une_source_illisible_est_un_refus_sans_ecriture(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    (src / "alpha.yaml").write_text("playbook: alpha\nversion: 1\n", encoding="utf-8")
    (src / "casse.yaml").write_text("[ouvert\n", encoding="utf-8")
    actions = installer.installer({}, source=src, destination=dest, executer=True)
    assert {a.playbook: a.sorte for a in actions} == {
        "alpha": "copier",
        "casse": "refus",
    }
    assert not dest.exists()


def test_soldat_une_archive_deja_prise_est_un_refus(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    src.mkdir()
    (dest / "archive").mkdir(parents=True)
    (src / "alpha.yaml").write_text("playbook: alpha\nversion: 3\n", encoding="utf-8")
    (dest / "alpha.yaml").write_text("playbook: alpha\nversion: 2\n", encoding="utf-8")
    (dest / "archive" / "alpha-v2.yaml").write_text("autre chose\n", encoding="utf-8")
    actions = installer.installer({}, source=src, destination=dest, executer=True)
    assert actions[0].sorte == "refus"
    assert (dest / "alpha.yaml").read_text(encoding="utf-8").endswith("version: 2\n")


def test_soldat_la_description_du_skill_tient_en_soixante_caracteres():
    assert len(index.DESCRIPTION) <= index.DESCRIPTION_MAX
    assert "classement" in index.DESCRIPTION.casefold()


def test_soldat_un_index_sans_skill_ecrit_est_une_erreur(tmp_path):
    with pytest.raises(OSError):
        index.ecarts(DOSSIER, tmp_path / "absent" / "SKILL.md")


def test_soldat_l_index_du_harnais_est_a_jour_apres_ecriture(tmp_path):
    skill = index.ecrire_skill(DOSSIER, tmp_path / "skill", reglages())
    assert index.ecarts(DOSSIER, skill) == []
    texte = skill.read_text(encoding="utf-8")
    assert "{{appel}}" in texte, "les jetons restent bruts dans l'index"
