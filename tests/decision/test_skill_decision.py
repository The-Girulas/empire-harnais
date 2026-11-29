"""A5-10, part `decision` : le skill `decision` et `docs/decision.md`.

`profils/default/skills/empire/decision/SKILL.md` porte le protocole (les paliers, les neuf
contrôles de P3, les signaux, la décision de continuer, le module personnel) et le gabarit de
la fiche de décision ; chaque champ que lit le module `decision` figure au gabarit. Le
frontmatter suit la forme du skill patron du harnais (`skills/patron/SKILL.md:1-8`), `name`
égal au nom du dossier. Aucune valeur de secret (gitleaks rend 0). `docs/decision.md` dit
l'interface, les clés lues et les limites. Source : [source privée] ; [source privée].
"""

from __future__ import annotations

import copy
import re
import shutil
import subprocess

import pytest
import yaml

from .donnees import CONTROLES_P3, RACINE, Horloge, fiche_d2, fiche_d3, reglages

SKILL = RACINE / "profils" / "default" / "skills" / "empire" / "decision"
DOC = RACINE / "docs" / "decision.md"

# Les fonctions publiques du module, telles que les tests les appellent.
FONCTIONS = (
    "classer",
    "juger_palier",
    "juger_objectifs",
    "arret_generation",
    "juger_p3",
    "juger_revue",
    "juger_continuation",
    "suivre_signaux",
    "noter_previsions",
    "tirer_revues",
)
CLES = (
    "decision.audit_questions",
    "decision.delphi_tours",
    "decision.diversite_finalistes_min",
    "decision.finalistes",
    "decision.grille",
    "decision.objectifs",
    "decision.options_en_parallele",
    "decision.p3_controles",
    "decision.paliers",
    "decision.raisons_contraires",
    "decision.refroidissement_d3",
    "decision.revue_echantillon",
    "decision.saturation_passes",
    "decision.scenarios",
    "decision.scoring",
    "decision.second_ordre",
    "decision.signal_alerte",
    "decision.temps",
    "profils.orchestrateur",
)


def _texte():
    fichier = SKILL / "SKILL.md"
    assert fichier.is_file(), f"absent : {fichier}"
    return fichier.read_text(encoding="utf-8")


def _frontmatter_et_corps():
    texte = _texte()
    assert texte.startswith("---\n"), "le SKILL.md doit commencer par son frontmatter"
    fin = texte.index("\n---\n", 4)
    return yaml.safe_load(texte[4:fin]), texte[fin + 5 :]


def _normal(texte):
    return texte.replace("’", "'").lower()


def _gabarit():
    """Le premier bloc ```yaml du corps qui se lit en table et porte `palier`."""
    _, corps = _frontmatter_et_corps()
    for bloc in re.findall(r"```ya?ml\n(.*?)```", corps, re.S):
        try:
            donnees = yaml.safe_load(bloc)
        except yaml.YAMLError:
            continue
        if isinstance(donnees, dict) and "palier" in donnees:
            return donnees
    pytest.fail(
        "aucun bloc ```yaml de gabarit portant « palier » dans le skill decision"
    )


def test_a5_10_frontmatter_du_skill_decision():
    """A5-10 : frontmatter `name`, `description`, `version`, `metadata.hermes` ; `name` est
    le nom du dossier, `decision`."""
    frontmatter, corps = _frontmatter_et_corps()
    assert frontmatter["name"] == SKILL.name == "decision"
    assert isinstance(frontmatter["description"], str) and frontmatter["description"]
    assert str(frontmatter["version"]).strip()
    assert isinstance(frontmatter["metadata"]["hermes"], dict)
    assert corps.strip()


def test_a5_10_le_skill_porte_le_protocole():
    """A5-10 : le corps nomme les quatre paliers, les neuf contrôles de P3 par leur nom, les
    signaux, la décision de continuer et le module personnel."""
    _, corps = _frontmatter_et_corps()
    texte = _normal(corps)
    attendus = ["d0", "d1", "d2", "d3", *map(_normal, CONTROLES_P3)]
    attendus += ["signal", "continuer", "personnel"]
    assert [a for a in attendus if a not in texte] == []


def test_a5_10_chaque_champ_lu_figure_au_gabarit():
    """A5-10 : chaque champ de `decision.CHAMPS_FICHE` est une clé du gabarit du skill."""
    from empire_harnais import decision

    assert set(decision.CHAMPS_FICHE) - set(_gabarit()) == set()


def test_a5_10_les_champs_lus_sont_declares():
    """A5-10 : `decision.CHAMPS_FICHE` porte les champs que le module lit : ceux que nomment
    les critères, et chaque champ des fiches complètes dont le retrait change un verdict de
    `juger_p3`, `juger_palier` ou `juger_objectifs`."""
    from empire_harnais import decision

    champs = set(decision.CHAMPS_FICHE)
    nommes = {
        "id",
        "palier",
        "proposant",
        "signaux",
        "criteres_arret",
        "dissidence",
        "objectifs_passes",
    }
    assert nommes - champs == set()

    r = reglages({"decision.refroidissement_d3": "24h"})

    def verdicts(fiche):
        sortie = []
        for juger in (
            lambda f: decision.juger_p3(f, r, horloge=Horloge()),
            lambda f: decision.juger_palier(f, r),
            lambda f: decision.juger_objectifs(f, r),
        ):
            try:
                sortie.append(juger(fiche)["verdict"])
            except Exception as erreur:  # un champ absent qui lève est un champ lu
                sortie.append(type(erreur).__name__)
        return sortie

    lus = set()
    for base in (fiche_d2(), fiche_d3()):
        reference = verdicts(base)
        for cle in list(base):
            fiche = copy.deepcopy(base)
            del fiche[cle]
            if verdicts(fiche) != reference:
                lus.add(cle)
    assert lus - champs == set()


def test_a5_10_aucun_secret_dans_le_skill_decision():
    """A5-10 : `gitleaks dir --redact --no-banner` sur le dossier du skill rend 0."""
    assert SKILL.is_dir(), f"absent : {SKILL}"
    gitleaks = shutil.which("gitleaks")
    if not gitleaks:
        pytest.skip("gitleaks binary not on PATH")
    fini = subprocess.run(
        [gitleaks, "dir", "--redact", "--no-banner", str(SKILL)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert fini.returncode == 0, fini.stdout + fini.stderr


def test_a5_10_la_doc_decision_dit_l_interface_les_cles_et_les_limites():
    """A5-10 : `docs/decision.md` nomme chaque fonction publique, chaque clé lue (nom pointé
    entier) et les limites de la dernière section des critères : B1 (dont `task_events`), la
    famille de modèles non jugée, ce qui passe à A6, le script de routine manquant à A2."""
    assert DOC.is_file(), f"absent : {DOC}"
    texte = DOC.read_text(encoding="utf-8")
    absents = [n for n in (*FONCTIONS, *CLES) if n not in texte]
    absents += [
        t for t in ("B1", "task_events", "famille", "A6", "A2") if t not in texte
    ]
    assert absents == []
