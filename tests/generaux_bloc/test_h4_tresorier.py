"""H4-8 (AP24, PO-8) : la SOUL et la fiche d'arme du Trésorier ne nomment plus
`generaux.tresorier.entites` ; une seule entité, son principal, dite de façon agnostique.

Spécification : [source privée], H4-8. Tests
d'acceptation de l'auteur neuf de la correction H4, écrits avant le code ; le soldat ne les
récrit pas. Source : [source privée] de la campagne (une seule entité) ; la clé `entites` n'a
jamais été au schéma (src/empire_harnais/schema/empire.schema.json, `$defs/general`).
"""

from __future__ import annotations

import re
from pathlib import Path

HARNAIS = Path(__file__).resolve().parents[2]
TRESORIER = HARNAIS / "profils" / "tresorier"
SOUL = TRESORIER / "SOUL.md"
FICHE = TRESORIER / "skills" / "empire" / "fiche-arme-tresorier" / "SKILL.md"
ENTITES = re.compile(r"\bentites\b")
PRINCIPAL = re.compile(r"\{\{(nom|appel)\}\}")
TEXTE_COMMUN = "Je sers {{nom}}, que j'appelle {{appel}}."


def _textes():
    return [
        (p.relative_to(HARNAIS).as_posix(), p.read_text(encoding="utf-8"))
        for p in sorted(TRESORIER.rglob("*"))
        if p.is_file() and p.suffix in (".md", ".yaml", ".py")
    ]


def test_h4_8_aucun_fichier_du_tresorier_ne_nomme_la_cle_des_entites():
    """H4-8 : ni `generaux.tresorier.entites` ni une clé `entites` sous profils/tresorier/.
    Rouge au 19/11 : SOUL.md:7, fiche-arme-tresorier/SKILL.md:21 et :179."""
    fautes = [
        f"{rel}:{i}"
        for rel, texte in _textes()
        for i, ligne in enumerate(texte.splitlines(), 1)
        if ENTITES.search(ligne)
    ]
    assert fautes == []


def _section(texte: str, titre: str) -> str:
    lignes = texte.splitlines()
    debut = next(i for i, x in enumerate(lignes) if x.strip() == f"## {titre}")
    fin = next(
        (j for j in range(debut + 1, len(lignes)) if lignes[j].startswith("## ")),
        len(lignes),
    )
    return "\n".join(lignes[debut + 1 : fin])


def test_h4_8_la_soul_garde_le_texte_commun_et_sa_mission():
    """H4-8 : la SOUL garde le texte commun des SOUL, et sa mission tient les comptes du seul
    principal (« ses comptes », ou {{nom}} ou {{appel}}), sans nom propre. Vert au 19/11 pour la
    forme (dit tel) ; le rouge de H4-8 est dans le test des entités."""
    texte = SOUL.read_text(encoding="utf-8")
    assert TEXTE_COMMUN in texte
    mission = _section(texte, "Ma mission")
    assert "ses comptes" in mission or PRINCIPAL.search(mission), mission
    assert "/Users/" not in texte


def test_h4_8_la_fiche_garde_six_invariants_et_l_entite_du_principal():
    """H4-8 : les six invariants restent ; le troisième, l'entité, nomme le principal par
    {{nom}} ou {{appel}}, et lui seul. Rouge au 19/11 : le troisième invariant nomme encore la
    clé des entités (fiche-arme-tresorier/SKILL.md:21)."""
    invariants = _section(
        FICHE.read_text(encoding="utf-8"), "Les invariants, avant tout le reste"
    )
    numeros = re.findall(r"^(\d)\. ", invariants, re.MULTILINE)
    assert numeros == ["1", "2", "3", "4", "5", "6"], numeros
    (troisieme,) = [x for x in invariants.splitlines() if x.startswith("3. ")]
    assert PRINCIPAL.search(troisieme), troisieme
    assert not ENTITES.search(troisieme)
