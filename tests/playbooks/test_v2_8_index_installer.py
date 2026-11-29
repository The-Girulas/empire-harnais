"""V2-8 : l'index des playbooks au classement (V28-14, EX-571), l'installation des playbooks du
harnais dans le dossier de l'instance (V28-15) et leurs commandes (V28-16, part des playbooks).

Spécification : [source privée] du dépôt de la
campagne. Fait de Hermes : l'index des skills du prompt ne garde que 60 caractères d'une
description (agent/skill_utils.py:839 du Hermes installé). Les playbooks d'essai sont fictifs.
"""

from __future__ import annotations

import copy
import hashlib
import importlib
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.cli import main
from empire_harnais.patron.documents import extraire_frontmatter

from .conftest import _BASE

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_HARNAIS = RACINE / "playbooks"


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    """Aucun empire.yaml du poste ni du dépôt ne pèse sur un test ; la config_essai l'emporte."""
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))


def idx():
    return importlib.import_module("empire_harnais.playbooks.index")


def ins():
    return importlib.import_module("empire_harnais.playbooks.installer")


def pb(
    nom: str, version: int = 1, declencheur: str | None = "un courrier fictif"
) -> dict:
    neuf = copy.deepcopy(_BASE)
    neuf.update(playbook=nom, version=version, niveau="quete")
    if declencheur is not None:
        neuf["declencheur"] = declencheur
    return neuf


def poser(dossier: Path, donnees: dict) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"{donnees['playbook']}.yaml"
    chemin.write_text(
        yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemin


def source(tmp_path: Path, nom: str = "src") -> Path:
    dossier = tmp_path / nom
    poser(dossier, pb("alpha", declencheur="une lettre fictive d'un bailleur"))
    poser(dossier, pb("beta", version=2, declencheur="un devis fictif à comparer"))
    return dossier


def reglages(tmp_path: Path, dessus: dict | None = None) -> dict:
    base = config.fusionner(
        config.charger(), {"chemins": {"empire": str(tmp_path / "Carnet" / "Empire")}}
    )
    return config.fusionner(base, dessus or {})


def code(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as e:
        return int(e.code or 0)


# ---------------------------------------------------------------- V28-14


def test_v28_14_construire(tmp_path):
    dossier = source(tmp_path)
    entrees = idx().construire(dossier)
    assert [e.playbook for e in entrees] == ["alpha", "beta"]
    beta = entrees[1]
    assert beta.version == 2 and beta.niveau == "quete" and beta.pilote == "general"
    assert beta.declencheur == "un devis fictif à comparer"
    assert (
        beta.sha256 == hashlib.sha256((dossier / "beta.yaml").read_bytes()).hexdigest()
    )


def test_v28_14_un_playbook_sans_declencheur(tmp_path):
    dossier = source(tmp_path)
    poser(dossier, pb("gamma", declencheur=None))
    with pytest.raises(ValueError) as e:
        idx().construire(dossier)
    assert "gamma.yaml" in str(e.value)


def test_v28_14_le_skill_d_index(tmp_path):
    m = idx()
    dossier = source(tmp_path)
    chemin = m.ecrire_skill(dossier, tmp_path / "skill", reglages(tmp_path))
    assert chemin == tmp_path / "skill" / "SKILL.md"
    texte = chemin.read_text(encoding="utf-8")
    tete = extraire_frontmatter(texte)
    assert tete["name"] == "playbooks"
    assert m.DESCRIPTION_MAX == 60
    assert (
        len(tete["description"]) <= 60
        and "classement" in tete["description"].casefold()
    )
    lignes = texte.splitlines()
    assert (
        "- alpha (v1, quete, pilote general) : une lettre fictive d'un bailleur"
        in lignes
    )
    assert "- beta (v2, quete, pilote general) : un devis fictif à comparer" in lignes


def test_v28_14_le_nom_du_skill_a_deux_valeurs(tmp_path):
    m = idx()
    dossier = source(tmp_path)
    r = reglages(tmp_path, {"playbooks": {"skill_index": "manuels"}})
    tete = extraire_frontmatter(
        m.ecrire_skill(dossier, tmp_path / "s2", r).read_text(encoding="utf-8")
    )
    assert tete["name"] == "manuels"


def test_v28_14_les_jetons_restent_bruts(tmp_path):
    dossier = tmp_path / "src"
    poser(dossier, pb("delta", declencheur="la demande de {{appel}}"))
    texte = (
        idx()
        .ecrire_skill(dossier, tmp_path / "s", reglages(tmp_path))
        .read_text(encoding="utf-8")
    )
    assert (
        "- delta (v1, quete, pilote general) : la demande de {{appel}}"
        in texte.splitlines()
    )


def test_v28_14_les_ecarts(tmp_path):
    m = idx()
    dossier = source(tmp_path)
    skill = m.ecrire_skill(dossier, tmp_path / "skill", reglages(tmp_path))
    assert m.ecarts(dossier, skill) == []
    poser(dossier, pb("beta", version=3, declencheur="un devis fictif à comparer"))
    assert any("beta" in l for l in m.ecarts(dossier, skill))
    (dossier / "alpha.yaml").unlink()
    poser(dossier, pb("epsilon"))
    ecarts = m.ecarts(dossier, skill)
    assert any("alpha" in l for l in ecarts), "un playbook de l'index qui n'existe plus"
    assert any("epsilon" in l for l in ecarts), "un playbook absent de l'index"


def test_v28_14_l_index_des_playbooks_du_harnais():
    noms = [e.playbook for e in idx().construire(DOSSIER_HARNAIS)]
    assert noms == ["controle-fiscal", "demenager", "recrutement-general"]


# ---------------------------------------------------------------- V28-15


def sortes(actions) -> dict[str, str]:
    return {a.playbook: a.sorte for a in actions}


def test_v28_15_le_plan_sans_executer_n_ecrit_rien(tmp_path):
    src, dest = source(tmp_path), tmp_path / "dest"
    actions = ins().installer(reglages(tmp_path), source=src, destination=dest)
    assert sortes(actions) == {"alpha": "copier", "beta": "copier"}
    assert not dest.exists()


def test_v28_15_copier_puis_identique(tmp_path):
    m = ins()
    src, dest = source(tmp_path), tmp_path / "dest"
    m.installer(reglages(tmp_path), source=src, destination=dest, executer=True)
    for nom in ("alpha", "beta"):
        assert (dest / f"{nom}.yaml").read_bytes() == (src / f"{nom}.yaml").read_bytes()
    again = m.installer(reglages(tmp_path), source=src, destination=dest, executer=True)
    assert sortes(again) == {"alpha": "identique", "beta": "identique"}


def test_v28_15_une_version_qui_monte_archive_l_ancienne(tmp_path):
    m = ins()
    src, dest = source(tmp_path), tmp_path / "dest"
    m.installer(reglages(tmp_path), source=src, destination=dest, executer=True)
    ancien = (dest / "beta.yaml").read_bytes()
    poser(src, pb("beta", version=3, declencheur="un devis fictif à comparer, revu"))
    actions = m.installer(
        reglages(tmp_path), source=src, destination=dest, executer=True
    )
    assert sortes(actions)["beta"] == "remplacer"
    assert (dest / "archive" / "beta-v2.yaml").read_bytes() == ancien
    assert (dest / "beta.yaml").read_bytes() == (src / "beta.yaml").read_bytes()


def test_v28_15_un_refus_n_ecrit_rien(tmp_path):
    m = ins()
    src, dest = source(tmp_path), tmp_path / "dest"
    poser(
        dest, pb("beta", version=5, declencheur="une version de l'instance, plus haute")
    )
    avant = (dest / "beta.yaml").read_bytes()
    actions = m.installer(
        reglages(tmp_path), source=src, destination=dest, executer=True
    )
    assert sortes(actions) == {"alpha": "copier", "beta": "refus"}
    assert next(a for a in actions if a.playbook == "beta").motif
    assert not (dest / "alpha.yaml").exists(), "V28-15 : un refus, rien n'est écrit"
    assert (dest / "beta.yaml").read_bytes() == avant


def test_v28_15_rien_n_est_supprime(tmp_path):
    m = ins()
    src, dest = source(tmp_path), tmp_path / "dest"
    poser(dest, pb("propre-a-l-instance"))
    m.installer(reglages(tmp_path), source=src, destination=dest, executer=True)
    assert (dest / "propre-a-l-instance.yaml").is_file()


def test_v28_15_source_et_destination_par_reglage(tmp_path):
    """Essai à deux valeurs de playbooks.source ; la destination par défaut."""
    m = ins()
    a = source(tmp_path, "a")
    b = tmp_path / "b"
    poser(b, pb("zeta"))
    ra = reglages(tmp_path, {"playbooks": {"source": str(a)}})
    rb = reglages(tmp_path, {"playbooks": {"source": str(b)}})
    assert set(sortes(m.installer(ra))) == {"alpha", "beta"}
    assert set(sortes(m.installer(rb))) == {"zeta"}
    m.installer(rb, executer=True)
    assert (tmp_path / "Carnet" / "Empire" / "Playbooks" / "zeta.yaml").is_file()
    dossier = tmp_path / "pb-instance"
    rc = reglages(tmp_path, {"playbooks": {"source": str(b), "dossier": str(dossier)}})
    m.installer(rc, executer=True)
    assert (dossier / "zeta.yaml").is_file()


def test_v28_15_la_source_par_defaut_est_celle_du_harnais(tmp_path):
    actions = ins().installer(reglages(tmp_path), destination=tmp_path / "d")
    assert set(sortes(actions)) == {
        "controle-fiscal",
        "demenager",
        "recrutement-general",
    }


# ---------------------------------------------------------------- V28-16 (les playbooks)


@pytest.fixture
def config_essai(tmp_path, monkeypatch):
    fichier = tmp_path / "empire-essai.yaml"
    fichier.write_text(
        yaml.safe_dump({"chemins": {"empire": str(tmp_path / "Carnet" / "Empire")}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))


def test_v28_16_index_et_verifier(tmp_path, config_essai):
    src = source(tmp_path)
    sortie = tmp_path / "skill"
    assert (
        code(["playbooks", "index", "--source", str(src), "--sortie", str(sortie)]) == 0
    )
    skill = sortie / "SKILL.md"
    assert skill.is_file()
    assert (
        code(["playbooks", "index", "--source", str(src), "--verifier", str(skill)])
        == 0
    )
    poser(src, pb("beta", version=4))
    assert (
        code(["playbooks", "index", "--source", str(src), "--verifier", str(skill)])
        == 1
    )


def test_v28_16_installer(tmp_path, config_essai):
    src, dest = source(tmp_path), tmp_path / "dest"
    assert (
        code(["playbooks", "installer", "--source", str(src), "--vers", str(dest)]) == 0
    )
    assert not dest.exists()
    assert (
        code(
            [
                "playbooks",
                "installer",
                "--source",
                str(src),
                "--vers",
                str(dest),
                "--executer",
                "--json",
            ]
        )
        == 0
    )
    assert (dest / "alpha.yaml").is_file()
    poser(dest, pb("beta", version=9))
    assert (
        code(
            [
                "playbooks",
                "installer",
                "--source",
                str(src),
                "--vers",
                str(dest),
                "--executer",
            ]
        )
        == 1
    )
