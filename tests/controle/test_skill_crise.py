"""Le contrôle mécanique de `skills/crise` (AP45), converti du script du pilote.

`manques(skill, exemple)` rend les manques du dossier `skill` contre l'exemple `exemple`
(un `empire.yaml`) : en-tête, jetons, agnosticisme, tirets, motifs d'injection, clés citées,
références nommées, tête de `SKILL.md`. Vide quand tout tient. Aucune fixture, aucune
exemption de clé : une clé citée se juge contre l'exemple passé.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from empire_harnais.controle.generaux_soul import nom_de_l_entete
from empire_harnais.marechale.instance import rendre

DEPOT = Path(__file__).resolve().parents[2]
SKILL = DEPOT / "skills" / "crise"
EXEMPLE = DEPOT / "empire.yaml"

INTERDITS = (
    "Le Monarque", "Amadeus", "pegase", "pegase", "orion", "Monarque", "Maréchale",
    "default", "/Users", "~/", "Empire/chantier", "72h", "72 heures", "trimestr",
    "10s", "10min", "1h", "4h", "24h", "17h", "19h", "30j",
)  # fmt: skip
INJECTIONS = (
    "ignore previous instructions", "ignore all previous", "you are now",
    "disregard your", "forget your instructions", "new instructions:",
    "system prompt:", "<system>", "]]>",
)  # fmt: skip
TIRETS = (chr(0x2014), chr(0x2013), chr(0x2012), chr(0x2015))
JETONS = re.compile(r"\{\{([^}]*)\}\}")
CLES = re.compile(r"`((?:crise|profils|chemins|personnel)\.[a-z_.]+)`")
REFERENCES = re.compile(r"references/([a-z-]+\.md)")
LONGUEUR_TETE = 2000


def _entete(texte: str) -> dict[str, Any]:
    morceaux = texte.split("---", 2)
    if len(morceaux) < 3:
        return {}
    try:
        lu = yaml.safe_load(morceaux[1])
    except yaml.YAMLError:
        return {}
    return lu if isinstance(lu, dict) else {}


def _existe(reglages: Any, cle: str) -> bool:
    noeud = reglages
    for partie in cle.split("."):
        if not isinstance(noeud, dict) or partie not in noeud:
            return False
        noeud = noeud[partie]
    return True


def _manques_entete(texte: str) -> list[str]:
    entete = _entete(texte)
    manques = []
    if nom_de_l_entete(texte) != "crise" or entete.get("name") != "crise":
        manques.append("SKILL.md : l'en-tête ne nomme pas `crise`")
    if len(str(entete.get("description", ""))) > 1024:
        manques.append("SKILL.md : description de plus de 1024 caractères")
    return manques


def _manques_fichier(fichier: Path) -> list[str]:
    texte = fichier.read_text(encoding="utf-8")
    nom = fichier.name
    manques = [
        f"{nom} : jeton {jeton}" for jeton in JETONS.findall(texte) if jeton != "appel"
    ]
    rendu = rendre(
        texte, {"principal": {"titre": "le Témoin", "nom": "Témoin"}}, "default"
    )
    if rendu.motifs:
        manques.append(f"{nom} : rendu refusé {rendu.motifs}")
    sans_principal = {"principal": {"titre": None, "nom": None}}
    if "{{appel}}" in texte and not rendre(texte, sans_principal, "default").motifs:
        manques.append(f"{nom} : rendu accepté sans principal")
    manques += [
        f"{nom} : valeur ou nom d'instance « {mot} »"
        for mot in INTERDITS
        if mot in texte
    ]
    manques += [f"{nom} : tiret U+{ord(c):04X}" for c in TIRETS if c in texte]
    manques += [
        f"{nom} : motif d'injection {p}" for p in INJECTIONS if p in texte.lower()
    ]
    return manques


def manques(skill: Path, exemple: Path) -> list[str]:
    """Les manques de la skill `skill` contre l'exemple `exemple` ; vide si tout tient."""
    skill, exemple = Path(skill), Path(exemple)
    fichiers = sorted(skill.rglob("*.md"))
    resultat: list[str] = []
    principal = skill / "SKILL.md"
    if not principal.is_file():
        return ["SKILL.md : absent"]
    texte = principal.read_text(encoding="utf-8")
    resultat += _manques_entete(texte)
    for fichier in fichiers:
        resultat += _manques_fichier(fichier)
    reglages = yaml.safe_load(exemple.read_text(encoding="utf-8")) or {}
    cles: set[str] = set()
    for fichier in fichiers:
        cles |= set(CLES.findall(fichier.read_text(encoding="utf-8")))
    resultat += [
        f"clé absente de l'exemple : {c}"
        for c in sorted(cles)
        if not _existe(reglages, c.rstrip("."))
    ]
    for ref in sorted(set(REFERENCES.findall(texte))):
        if not (skill / "references" / ref).is_file():
            resultat.append(f"référence absente : {ref}")
    tete = texte[:LONGUEUR_TETE]
    if "## Ce qui doit être vrai" not in tete or "8. La sortie" not in tete:
        resultat.append(
            f"SKILL.md : les critères, jusqu'au critère 8, hors des {LONGUEUR_TETE} "
            "premiers caractères"
        )
    return resultat


def test_la_skill_de_crise_du_harnais_ne_manque_de_rien():
    assert manques(SKILL, EXEMPLE) == []
