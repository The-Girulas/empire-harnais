"""J2, paquet A6 : le tableau des portes (A6-1), les neuf butées par le crochet (A6-2), le juge du
goal mode compté pour aucune porte (A6-3) et la doc des portes de J2 (A6-11).

Critères : `[source privée]` de la campagne, et ses arbitrages. Tout se joue
sur le Tableau d'essai des montages de `tests/portes/conftest.py`, sans Hermes ni sandbox-exec.

A6-13 (les gardiens) s'applique ici aussi : P4 et P7 ne se closent que par `controleur`, et
`kanban_complete` d'une carte de P8 est toujours refusé. Les butées de P4 et P7 se jouent donc
sous le profil `controleur` ; le passage de P8, que A6-2 demande, se joue par
`kanban_request_review`, l'autre outil de la porte de clôture, que A6-13 ne refuse pas.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron import contrats
from patron.exemples import (
    carte_valide,
    copie,
    ecrire_md,
    sortie_1,
    sortie_2,
    sortie_3,
    sortie_4,
    sortie_5,
    sortie_6,
    sortie_7,
    sortie_8,
    sortie_9,
    sortie_10,
    sortie_11,
    sortie_12,
)
from patron.test_portes import TENUE

from . import kanban_hermes as kh

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

RACINE = Path(__file__).resolve().parents[2]
REFERENCE = RACINE / "skills" / "patron" / "references" / "portes.md"
DOC = RACINE / "docs" / "portes.md"
ICI = "tests/portes/test_j2_tableau_portes.py"
PORTES = [f"P{i}" for i in range(1, 10)]
SECOND_AVIS = ("P4", "P7")
GARDE_CONTROLEUR = ("P4", "P7")  # A6-13

# Les champs de J1 de chaque porte (contrats.yaml à ea3806f), et l'empreinte de leurs valeurs :
# SHA-256 de `json.dumps({champ: valeur}, sort_keys=True, ensure_ascii=False)`.
CHAMPS_J1 = (
    "id", "nom", "etape", "condition", "gardiens", "mecanisme", "barreau", "test_butee",
)  # fmt: skip
EMPREINTES_J1 = {
    "P1": "a2b75c6d489caa30bd8a460870f2a1244acfc9ce26f3abcb1ff65381bae1933a",
    "P2": "e1d7c02251c6e4e057492c1bf3f14c352767ebe6f86995833364012133e035eb",
    "P3": "dad06917522b5a3e073cbf9c97c9935d583274cfaee9ae2615c125b4ec367cad",
    "P4": "d96d33e09ec2f851d737e199340f331a68f2fa924030c692f2b592518d5280c8",
    "P5": "4d8dc8299a42b813420c3d272872aafb5526f9b8784747f7c33337bcdbafb541",
    "P6": "0cc4e11113502a81853d4981c26143de2ef85522788f48fc872bf02bfbfbb523",
    "P7": "42382de75267647bcd64e9a3c49a9a0ffdaed10dcc87dc7cddf02f66af776fc9",
    "P8": "57b74a2250417719b5c480822794d2d298f64810c2645c9d22c374a0eeb67dfb",
    "P9": "cd98449855b06956503cafef4639c91455b2c8f89c9a48eaf1e8d2ccbf7c2408",
}

FABRIQUES = {
    1: sortie_1, 2: sortie_2, 3: sortie_3, 4: sortie_4, 5: sortie_5, 6: sortie_6,
    7: sortie_7, 8: sortie_8, 10: sortie_10, 11: sortie_11, 12: sortie_12,
}  # fmt: skip


# ------------------------------------------------------------------ les montages communs


def lancer(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def plat(texte: str) -> str:
    """Le texte sans accents, en minuscules : « Contrôleur » se lit « controleur »."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


def sections(texte: str) -> dict[str, str]:
    """Les sections `## …` d'un texte Markdown, par titre (sans le `## `)."""
    trouvees: dict[str, str] = {}
    titre, lignes = None, []
    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            if titre is not None:
                trouvees[titre] = "\n".join(lignes)
            titre, lignes = ligne[3:].strip(), []
        elif titre is not None:
            lignes.append(ligne)
    if titre is not None:
        trouvees[titre] = "\n".join(lignes)
    return trouvees


def entete(etape: int, niveau: str = "operation") -> str:
    """Le corps d'une carte du patron : `patron: {etape, niveau}` en tête."""
    return f"---\npatron:\n  etape: {etape}\n  niveau: {niveau}\n---\n\nUne carte d'essai.\n"


def dossier_d_essai(espace) -> Path:
    """Le dossier des sorties : la carte du brouillard, une fiche sourcée, un livrable."""
    travail = espace.racine / "travail"
    ecrire_md(travail / "map.md", carte_valide())
    (travail / "fiches").mkdir(exist_ok=True)
    (travail / "fiches" / "essais.md").write_text("# essais\n", encoding="utf-8")
    (travail / "rythme.md").write_text("# rythme\n", encoding="utf-8")
    return travail


def sortie_valide(etape: int, travail: Path) -> dict:
    """La sortie valide de l'étape (tests/patron/exemples.py), au niveau operation, tour 1."""
    if etape == 9:
        return sortie_9(str(travail / "rythme.md"))
    return FABRIQUES[etape]()


def profil(espace, nom: str) -> None:
    """Le profil qui appelle : celui de l'adaptateur, et HERMES_PROFILE de la séance."""
    espace.hermes.profil_nom = nom
    espace.environ["HERMES_PROFILE"] = nom


def clore(espace, tid: str, sortie: Path | None = None, outil: str = "kanban_complete",
          **plus) -> dict | None:  # fmt: skip
    args = {"task_id": tid, "summary": "fait", **plus}
    if sortie is not None:
        args["metadata"] = {"patron": {"sortie": str(sortie)}}
    return espace.appeler(outil, args)


@pytest.fixture(scope="module")
def collectes() -> list[str]:
    """Les tests que pytest collecte dans ce fichier, lancé à la racine du harnais."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    fini = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", ICI],
        cwd=RACINE, env=env, capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip
    return fini.stdout.splitlines()


def _section_de_porte(porte: str) -> list[str]:
    texte = REFERENCE.read_text(encoding="utf-8")
    for titre, corps in sections(texte).items():
        if titre.startswith(f"{porte} · "):
            return corps.splitlines()
    pytest.fail(f"aucun titre « ## {porte} · … » dans {REFERENCE}")


# ------------------------------------------------------------------ A6-1


@pytest.mark.parametrize("porte", PORTES)
def test_tableau_des_portes(porte: str, collectes: list[str]):
    """A6-1 : sous `## Px · …` du skill rendu, « - Tenue par : » nomme `crochet` (plus `second
    avis du Contrôleur` pour P4 et P7 seules), « - Le test du crochet : » nomme le test de A6-2,
    que pytest collecte ; les champs de J1 restent, `test_butee` compris, avec leur valeur."""
    lignes = _section_de_porte(porte)
    tenue = [ligne for ligne in lignes if ligne.startswith("- Tenue par : ")]
    assert len(tenue) == 1, (
        f"{porte} : une ligne « - Tenue par : » attendue, lu {tenue}"
    )
    assert "crochet" in tenue[0]
    if porte in SECOND_AVIS:
        assert "second avis du Contrôleur" in tenue[0]
    else:
        assert "second avis du Contrôleur" not in tenue[0]
    essai = [ligne for ligne in lignes if ligne.startswith("- Le test du crochet : ")]
    assert len(essai) == 1, f"{porte} : une ligne « - Le test du crochet : » attendue"
    noeud = f"{ICI}::test_porte_bute_par_le_crochet[{porte}]"
    assert noeud in essai[0]
    assert noeud in collectes, f"{noeud} n'est pas collecté par pytest"
    assert any(f"`test_porte_bute[{porte}]`" in ligne for ligne in lignes)
    p = contrats.porte(porte)
    valeurs = json.dumps(
        {k: p[k] for k in CHAMPS_J1}, sort_keys=True, ensure_ascii=False
    )
    assert hashlib.sha256(valeurs.encode()).hexdigest() == EMPREINTES_J1[porte]
    assert p["test_butee"] == f"test_porte_bute[{porte}]"


def test_le_skill_rendu_est_a_jour(monkeypatch, capsys):
    """A6-1 : `empire patron generer-skill skills/patron --verifier --config empire.yaml`, lancé
    à la racine du harnais, rend 0."""
    monkeypatch.chdir(RACINE)
    code = lancer(
        "patron",
        "generer-skill",
        "skills/patron",
        "--verifier",
        "--config",
        "empire.yaml",
    )
    assert code == 0, capsys.readouterr()


# ------------------------------------------------------------------ A6-2


@pytest.mark.parametrize("porte", PORTES)
def test_porte_bute_par_le_crochet(porte: str, espace):
    """A6-2 : sur une carte `patron: {etape, niveau: operation}`, `kanban_complete` avec la sortie
    valide sauf le champ de TENUE est bloqué par `Portes.pre_tool_call`, le message porte
    « Porte Px (étape N) » et « champ absent : <champ> » ; la sortie entière, au tour 1, passe."""
    etape = contrats.porte(porte)["etape"]
    travail = dossier_d_essai(espace)
    if porte in GARDE_CONTROLEUR:
        profil(espace, "controleur")  # A6-13 : le gardien de P4 et P7
    entiere = sortie_valide(etape, travail)
    kh.carte(espace.db, "t_entiere", entete(etape))
    sortie = ecrire_md(travail / f"sortie-{porte}-entiere.md", entiere)
    outil = (
        "kanban_request_review" if porte == "P8" else "kanban_complete"
    )  # A6-13 pour P8
    assert clore(espace, "t_entiere", sortie, outil=outil) is None
    amputee = copie(entiere)
    del amputee[TENUE[porte]]
    kh.carte(espace.db, "t_amputee", entete(etape))
    sortie = ecrire_md(travail / f"sortie-{porte}-amputee.md", amputee)
    verdict = clore(espace, "t_amputee", sortie)
    assert verdict is not None and verdict["action"] == "block"
    assert f"Porte {porte} (étape {etape})" in verdict["message"]
    assert f"champ absent : {TENUE[porte]}" in verdict["message"]


# ------------------------------------------------------------------ A6-3


def test_juge_compte_pour_aucune_porte(monkeypatch):
    """A6-3 : une porte de P1 à P9 tenue au barreau `consigne` ou `juge` est une incohérence qui
    la nomme, quelle que soit `patron.barreau_minimal` ; le tableau rendu ne compte ni le juge
    ni le goal mode, et « Forcer un passage » dit pourquoi."""
    texte = REFERENCE.read_text(encoding="utf-8")
    tenues = [
        ligne for ligne in texte.splitlines() if ligne.startswith("- Tenue par : ")
    ]
    assert len(tenues) >= len(PORTES)
    for ligne in tenues:
        assert "juge" not in plat(ligne) and "goal" not in plat(ligne), ligne
    section = sections(texte).get("Forcer un passage")
    assert section is not None, "« ## Forcer un passage » absent du tableau rendu"
    forcer = plat(section)
    for mot in ("juge", "goal mode", "appui", "aucune porte", "injoignable"):
        assert mot in forcer, f"« {mot} » absent de « Forcer un passage »"

    minima = ("consigne", "juge", "crochet")
    for minimal in minima:  # les vrais contrats tiennent P3 au crochet
        manques = contrats.incoherences({"patron": {"barreau_minimal": minimal}})
        assert not any("P3" in m for m in manques), (minimal, manques)
    reelles = contrats.charger()
    for barreau in ("consigne", "juge"):
        fausses = copy.deepcopy(reelles)
        next(p for p in fausses["portes"] if p["id"] == "P3")["barreau"] = barreau
        monkeypatch.setattr(contrats, "charger", lambda f=fausses: f)
        for minimal in minima:
            manques = contrats.incoherences({"patron": {"barreau_minimal": minimal}})
            assert any("P3" in m for m in manques), (barreau, minimal, manques)


# ------------------------------------------------------------------ A6-11


def test_doc_des_portes_j2():
    """A6-11 : docs/portes.md porte les quatre sections de J2."""
    titres = [ligne.strip() for ligne in DOC.read_text(encoding="utf-8").splitlines()]
    for titre in (
        "## Le tableau des portes",
        "## Le gel du critère",
        "## La sortie impossible",
        "## Les limites écrites de J2",
    ):
        assert titre in titres, f"{titre} absent de docs/portes.md"
