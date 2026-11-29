"""Les conventions de tous les critères d'A5, part des imports.

Les deux modules, `decision` et `personnel`, n'importent aucun module qu'un autre paquet écrit
dans la vague (carte.json, `dossiers_ecriture` des paquets A1 à A4 et A6 à A8), dont
`empire_harnais.patron`, `.flux`, `.releve`, `.irreversible`, `.controle`, `.routines` et
`.marechale`. Aucun appel à Hermes, aucun appel de modèle : ni processus lancé, ni réseau.
"""

from __future__ import annotations

import ast

import pytest

from .donnees import SRC_DECISION, SRC_PERSONNEL

# Les dossiers de src/empire_harnais/ qu'un autre paquet de la vague écrit (carte.json).
AUTRES_PAQUETS = (
    "marechale",
    "routines",
    "controle",
    "banc",
    "evaluateur",
    "flux",
    "patron",
    "portes",
    "observateur",
    "releve",
    "depot",
    "irreversible",
    "lecons",
    "registres",
)
# Ce qui lancerait Hermes, un modèle ou le réseau.
SORTIES = ("subprocess", "socket", "urllib", "http", "requests", "httpx")


def _modules_importes(dossier):
    """Chaque nom de module importé sous `dossier`, imports relatifs résolus."""
    assert dossier.is_dir(), f"dossier absent : {dossier}"
    paquet = ["empire_harnais", dossier.name]
    noms = []
    for fichier in sorted(dossier.rglob("*.py")):
        if "__pycache__" in fichier.parts:
            continue
        relatif = fichier.relative_to(dossier).with_suffix("").parts
        ici = paquet + list(relatif[:-1])  # le paquet du fichier, `__init__` compris
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        for n in ast.walk(arbre):
            if isinstance(n, ast.Import):
                noms += [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                if n.level:
                    base = ici[: len(ici) - (n.level - 1)] if n.level > 1 else ici
                    module = ".".join(base + ([n.module] if n.module else []))
                else:
                    module = n.module or ""
                noms.append(module)
                noms += [f"{module}.{a.name}" for a in n.names]
    return noms


@pytest.mark.parametrize(
    "dossier", [SRC_DECISION, SRC_PERSONNEL], ids=["decision", "personnel"]
)
def test_conventions_aucun_module_d_un_autre_paquet(dossier):
    """Conventions : aucun import d'un module qu'un autre paquet de la vague écrit."""
    interdits = [f"empire_harnais.{m}" for m in AUTRES_PAQUETS]
    fautes = [
        nom
        for nom in _modules_importes(dossier)
        if any(nom == i or nom.startswith(i + ".") for i in interdits)
    ]
    assert fautes == []


@pytest.mark.parametrize(
    "dossier", [SRC_DECISION, SRC_PERSONNEL], ids=["decision", "personnel"]
)
def test_conventions_ni_processus_ni_reseau(dossier):
    """Conventions : ni Hermes ni modèle : aucun import de processus ni de réseau."""
    fautes = [
        nom
        for nom in _modules_importes(dossier)
        if any(nom == s or nom.startswith(s + ".") for s in SORTIES)
    ]
    assert fautes == []
