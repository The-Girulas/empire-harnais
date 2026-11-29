"""A5-10, part `anti-complaisance` : le skill `anti-complaisance` et `docs/personnel.md`.

`profils/default/skills/empire/anti-complaisance/SKILL.md` porte les douze règles de
`[source privée]`, numérotées de 1 à 12, chacune avec sa ligne source, et dit que
la satisfaction immédiate n'est jamais une mesure ([source privée]). Le frontmatter suit la
forme du skill patron du harnais, `name` égal au nom du dossier. Aucune valeur de secret
(gitleaks rend 0). `docs/personnel.md` dit l'interface, les clés lues et les limites.
Source : [source privée] ; [source privée].
"""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest
import yaml

from .donnees import RACINE, SKILL_ANTI_COMPLAISANCE

DOC = RACINE / "docs" / "personnel.md"
# Une règle : une ligne qui commence par son numéro et cite sa ligne source, sur la même ligne.
REGLE = re.compile(r"^(\d+)\.\s.*?doctrine\.txt:(\d+)", re.M)

FONCTIONS = (
    "clore",
    "juger_chaleur",
    "juger_rumination",
    "juger_fiche",
    "demande_plaidoyer",
    "controler_anti_complaisance",
)
CLES = (
    "personnel.actif",
    "personnel.chaleur_comparaison",
    "personnel.chaleur_seuil",
    "personnel.complaisance",
    "personnel.importance",
    "personnel.raisons_a_redire",
    "personnel.refroidissement",
    "personnel.regret_horizons",
    "personnel.revues",
    "personnel.rumination_tours",
    "personnel.sure",
    "personnel.temoins",
    "profils.controleur",
    "monarque",
    "chemins.personnel",
)


def _frontmatter_et_corps():
    fichier = SKILL_ANTI_COMPLAISANCE / "SKILL.md"
    assert fichier.is_file(), f"absent : {fichier}"
    texte = fichier.read_text(encoding="utf-8")
    assert texte.startswith("---\n"), "le SKILL.md doit commencer par son frontmatter"
    fin = texte.index("\n---\n", 4)
    return yaml.safe_load(texte[4:fin]), texte[fin + 5 :]


def test_a5_10_frontmatter_du_skill_anti_complaisance():
    """A5-10 : frontmatter `name`, `description`, `version`, `metadata.hermes` ; `name` est
    le nom du dossier, `anti-complaisance`."""
    frontmatter, corps = _frontmatter_et_corps()
    assert frontmatter["name"] == SKILL_ANTI_COMPLAISANCE.name == "anti-complaisance"
    assert isinstance(frontmatter["description"], str) and frontmatter["description"]
    assert str(frontmatter["version"]).strip()
    assert isinstance(frontmatter["metadata"]["hermes"], dict)
    assert corps.strip()


def test_a5_10_douze_regles_numerotees_chacune_avec_sa_ligne_source():
    """A5-10 : les règles sont numérotées de 1 à 12 dans l'ordre, et leurs lignes sources sont
    les douze lignes de [source privée]."""
    _, corps = _frontmatter_et_corps()
    regles = REGLE.findall(corps)
    assert [int(n) for n, _ in regles] == list(range(1, 13))
    assert sorted(int(ligne) for _, ligne in regles) == list(range(497, 509))


def test_a5_10_la_satisfaction_immediate_n_est_jamais_une_mesure():
    """A5-10 : le skill dit que la satisfaction immédiate n'est jamais une mesure."""
    _, corps = _frontmatter_et_corps()
    texte = corps.replace("’", "'").lower()
    assert "la satisfaction immédiate n'est jamais une mesure" in texte


def test_a5_10_aucun_secret_dans_le_skill_anti_complaisance():
    """A5-10 : `gitleaks dir --redact --no-banner` sur le dossier du skill rend 0."""
    assert SKILL_ANTI_COMPLAISANCE.is_dir(), f"absent : {SKILL_ANTI_COMPLAISANCE}"
    gitleaks = shutil.which("gitleaks")
    if not gitleaks:
        pytest.skip("gitleaks binary not on PATH")
    fini = subprocess.run(
        [gitleaks, "dir", "--redact", "--no-banner", str(SKILL_ANTI_COMPLAISANCE)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert fini.returncode == 0, fini.stdout + fini.stderr


def test_a5_10_la_doc_personnel_dit_l_interface_les_cles_et_les_limites():
    """A5-10 : `docs/personnel.md` nomme chaque fonction publique, chaque clé lue (nom pointé
    entier) et les limites de la dernière section des critères : B1, la famille de modèles
    non jugée, le banc de complaisance reporté, le crochet de clôture tenu par A6."""
    assert DOC.is_file(), f"absent : {DOC}"
    texte = DOC.read_text(encoding="utf-8")
    absents = [n for n in (*FONCTIONS, *CLES) if n not in texte]
    absents += [t for t in ("B1", "famille", "banc", "A6") if t not in texte]
    assert absents == []
