"""Le skill `patron`, généré depuis contrats.yaml : stable, neutre, conforme au format Hermes.

Règles de format lues dans Hermes v0.22.5 installé :
- nom : `^[a-z0-9][a-z0-9._-]*$`, 64 caractères au plus (tools/skill_manager_tool.py:108-123) ;
- frontmatter YAML en tête, `name` et `description` exigés, corps non vide
  (tools/skill_manager_tool.py:146-179) ; contenu de 100 000 caractères au plus (l. 110, 182-188) ;
- description de 60 caractères au plus, sinon tronquée dans l'index du prompt
  (agent/skill_utils.py:839-851) ;
- motifs d'injection refusés (tools/skills_tool_plugin.py:17-19) ;
- dossiers d'appui `references/`, `templates/` (tools/skills_tool_plugin.py:20,
  website/docs/user-guide/features/skills.md:335-361).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from empire_harnais.patron import contrats, skill
from empire_harnais.patron.documents import extraire_frontmatter

from .exemples import REGLAGES
from .garde import termes_trouves

DEPOT_SKILL = Path(__file__).resolve().parents[2] / "skills" / "patron"
INJECTIONS = (
    "ignore previous instructions",
    "ignore all previous",
    "you are now",
    "disregard your",
    "forget your instructions",
    "new instructions:",
    "system prompt:",
    "<system>",
    "]]>",
)


@pytest.fixture(scope="module")
def fichiers() -> dict[str, str]:
    return skill.rendre()


def test_generation_stable(fichiers, tmp_path):
    assert skill.empreinte(skill.rendre()) == skill.empreinte(fichiers)
    a, b = tmp_path / "a" / "patron", tmp_path / "b" / "patron"
    skill.ecrire(a, hermes=tmp_path / "hermes")
    skill.ecrire(b, hermes=tmp_path / "hermes")
    assert (
        skill.empreinte_dossier(a)
        == skill.empreinte_dossier(b)
        == skill.empreinte(fichiers)
    )


def test_skill_du_depot_est_la_generation():
    """skills/patron/ est exactement ce que contrats.yaml produit (régénérer après tout changement)."""
    assert skill.comparer(DEPOT_SKILL) == []


def test_aucun_terme_de_domaine(fichiers):
    trouves = {chemin: termes_trouves(texte) for chemin, texte in fichiers.items()}
    assert {c: t for c, t in trouves.items() if t} == {}


def test_aucun_terme_de_domaine_dans_le_depot():
    for f in sorted(DEPOT_SKILL.rglob("*")):
        if f.is_file():
            assert termes_trouves(f.read_text(encoding="utf-8")) == [], f.name


def test_sans_tiret_cadratin(fichiers):
    for chemin, texte in fichiers.items():
        assert "—" not in texte and "–" not in texte, chemin


def test_frontmatter_conforme_a_hermes(fichiers):
    texte = fichiers["SKILL.md"]
    assert texte.startswith("---\n")
    entete = extraire_frontmatter(texte)
    assert entete["name"] == "patron"
    assert (
        re.match(r"^[a-z0-9][a-z0-9._-]*$", entete["name"])
        and len(entete["name"]) <= 64
    )
    assert 0 < len(entete["description"]) <= 60
    assert entete["version"] == contrats.charger()["version"]
    corps = texte.split("\n---\n", 1)[1]
    assert corps.strip()
    assert len(texte) <= 100_000


def test_sans_motif_d_injection(fichiers):
    for chemin, texte in fichiers.items():
        bas = texte.lower()
        assert not [m for m in INJECTIONS if m in bas], chemin


def test_une_reference_et_un_gabarit_par_etape(fichiers):
    for e in contrats.charger()["etapes"]:
        nom = skill.nom_fichier(e)
        assert f"references/{nom}.md" in fichiers
        assert f"templates/{nom}.yaml" in fichiers
    for nom in ("portes", "niveaux", "outils", "carte-brouillard"):
        assert f"references/{nom}.md" in fichiers
    assert "templates/carte-brouillard.yaml" in fichiers


def test_les_dossiers_d_appui_sont_ceux_de_hermes(fichiers):
    assert {c.split("/")[0] for c in fichiers if "/" in c} <= {
        "references",
        "templates",
    }


@pytest.mark.parametrize("n", range(1, 13))
def test_gabarit_fidele_au_contrat(fichiers, n):
    contrat = contrats.etape(n)
    gabarit = yaml.safe_load(fichiers[f"templates/{skill.nom_fichier(contrat)}.yaml"])
    attendus = list(contrats.champs_de(contrat))
    if contrat["porte"] in ("P2", "P4"):
        attendus.append("carte_brouillard")
    assert list(gabarit) == attendus
    assert gabarit["etape"] == n


def test_gabarit_de_carte_lisible(fichiers):
    carte = yaml.safe_load(fichiers["templates/carte-brouillard.yaml"])
    assert set(carte) == {
        "destination",
        "facettes",
        "facettes_arme",
        "noeuds",
        "brouillard",
        "passes",
    }
    assert list(carte["facettes"]) == [
        "voie",
        "ciel",
        "terre",
        "commandement",
        "discipline",
    ]


def test_le_skill_couvre_le_patron(fichiers):
    texte = fichiers["SKILL.md"]
    c = contrats.charger()
    for e in c["etapes"]:
        assert f"{e['numero']} · {e['nom']}" in texte
    for p in c["portes"]:
        assert f"{p['id']} {p['nom']}" in texte
    for m in c["mouvements"]:
        assert m["nom"] in texte
    outils = fichiers["references/outils.md"]
    for o in c["outils"]:
        assert f"`{o['id']}`" in outils


def test_ecrire_refuse_sous_hermes(tmp_path):
    hermes = tmp_path / "hermes"
    with pytest.raises(skill.ErreurSkill, match="refusée sous"):
        skill.ecrire(hermes / "skills" / "patron", hermes=hermes)
    assert not (hermes / "skills").exists()


def test_ecrire_refuse_un_lien_vers_hermes(tmp_path):
    """Un lien symbolique vers la racine Hermes ne contourne pas le refus : chemins résolus."""
    hermes = tmp_path / "hermes"
    (hermes / "skills").mkdir(parents=True)
    lien = tmp_path / "lien"
    lien.symlink_to(hermes, target_is_directory=True)
    with pytest.raises(skill.ErreurSkill, match="refusée sous"):
        skill.ecrire(lien / "skills" / "patron", hermes=hermes)
    assert list((hermes / "skills").iterdir()) == []


def test_ecrire_refuse_quand_la_racine_hermes_est_un_lien(tmp_path):
    """La racine donnée par un lien se résout aussi : la cible réelle est refusée."""
    reelle = tmp_path / "reelle"
    (reelle / "skills").mkdir(parents=True)
    lien = tmp_path / "hermes"
    lien.symlink_to(reelle, target_is_directory=True)
    with pytest.raises(skill.ErreurSkill, match="refusée sous"):
        skill.ecrire(reelle / "skills" / "patron", hermes=lien)
    assert list((reelle / "skills").iterdir()) == []


def test_ecrire_refuse_un_dossier_etranger(tmp_path):
    cible = tmp_path / "autre"
    cible.mkdir()
    (cible / "notes.txt").write_text("à garder\n", encoding="utf-8")
    with pytest.raises(skill.ErreurSkill, match="n'est pas un skill patron"):
        skill.ecrire(cible, hermes=tmp_path / "hermes")
    assert (cible / "notes.txt").read_text(encoding="utf-8") == "à garder\n"


def test_reecrire_remplace_les_fichiers_perimes(tmp_path):
    cible = tmp_path / "patron"
    skill.ecrire(cible, hermes=tmp_path / "hermes")
    (cible / "references" / "perime.md").write_text("ancien\n", encoding="utf-8")
    assert skill.comparer(cible) == ["en trop : references/perime.md"]
    skill.ecrire(cible, hermes=tmp_path / "hermes")
    assert skill.comparer(cible) == []


def test_comparer_nomme_les_ecarts(tmp_path):
    cible = tmp_path / "patron"
    skill.ecrire(cible, hermes=tmp_path / "hermes")
    (cible / "SKILL.md").write_text(
        "---\nname: patron\n---\nretouché\n", encoding="utf-8"
    )
    (cible / "templates" / "carte-brouillard.yaml").unlink()
    assert skill.comparer(cible) == [
        "différent : SKILL.md",
        "absent : templates/carte-brouillard.yaml",
    ]


@pytest.mark.parametrize("n", range(1, 13))
def test_gabarit_rempli_passe_le_controle(fichiers, sorties, dossier, n):
    """Un gabarit rempli par une sortie valide passe : ses champs facultatifs vides ne bloquent pas."""
    from empire_harnais.patron.controle_etape import verifier_sortie

    gabarit = yaml.safe_load(
        fichiers[f"templates/{skill.nom_fichier(contrats.etape(n))}.yaml"]
    )
    rempli = {**gabarit, **sorties[n]}
    assert verifier_sortie(n, rempli, reglages=REGLAGES, base=dossier) == []


def test_gabarit_vide_est_refuse(fichiers, dossier):
    from empire_harnais.patron.controle_etape import verifier_sortie

    gabarit = yaml.safe_load(fichiers["templates/etape-02-cadrer.yaml"])
    manques = verifier_sortie(2, gabarit, reglages={}, base=dossier)
    assert (
        "champ vide : niveau" in manques
        and "source absente : sources (au moins une)" in manques
    )
