"""H6, point 1 : le nom du programme des motifs `approvals.deny`.

Spécification : [source privée] de la campagne.
Tests d'acceptation de l'auteur neuf du paquet H6, écrits avant le code ; le soldat ne les
récrit pas.

`gardes_forge/deny.py` prend aujourd'hui le nom de base du premier mot de `commandes.hermes`.
Sous la variante de l'instance que le bloc lit (`/usr/bin/env`, deux mots `NOM=valeur`, puis le
binaire), les motifs deviennent `env config`, qui ne bloquent pas `hermes config`
(`[source privée]`, section 1.2). Le nom du programme saute un
`env` de tête, puis chaque mot `NOM=valeur`, et prend le nom de base du mot suivant ; s'il ne
reste aucun mot, le programme de secours (`hermes`).

Le filtre réel de Hermes est chargé par le montage de V2-10
(`tests/gardes_forge/montage_v2_10.py`), sans rien écrire ; sans Hermes, ces cas sont sautés.
Rouges au 20/11 pour la bonne cause : sous ces formes, le programme vaut `env` ou un mot
`NOM=valeur`, et la doc ne dit pas la règle. Le cas `/bin/bash` de
`test_h6_1_un_autre_programme_garde_son_nom` est une garde, verte au 20/11.
"""

from __future__ import annotations

import copy
import fnmatch
from pathlib import Path

import pytest
import yaml
from gardes_forge.montage_v2_10 import bloque, charger_detection, hermes_present

from empire_harnais.gardes_forge import motifs_deny
from empire_harnais.releve import approbations

DEPOT = Path(__file__).resolve().parents[2]
EXEMPLE = DEPOT / "empire.yaml"
DOC = DEPOT / "docs" / "releve.md"
# La forme de `commandes.hermes` de la variante (instance/empire-releve.yaml:61 de la campagne).
VARIANTE = [
    "/usr/bin/env",
    "HERMES_DISABLE_LAZY_INSTALLS=1",
    "PYTHONDONTWRITEBYTECODE=1",
    "/home/exemple/.local/bin/hermes",
]
FORMES = {
    "variante": VARIANTE,
    "env_seul": ["/usr/bin/env", "/opt/bin/hermes"],
    "env_nu": ["env", "A=1", "/opt/bin/hermes", "--un-argument"],
    "affectations": ["A_1=1", "B=deux mots", "/opt/bin/hermes"],
}
SANS_PROGRAMME = {
    "env_vide": ["/usr/bin/env"],
    "env_et_affectation": ["/usr/bin/env", "A=1"],
    "affectation_seule": ["A=1"],
}
SANS_HERMES = pytest.mark.skipif(
    not hermes_present(), reason="Hermes absent de cette machine"
)
PHRASE_DOC = (
    "Le programme des motifs est le nom de base du premier mot de `commandes.hermes` qui "
    "n'est ni un `env` de tête ni un mot `NOM=valeur` (H6) : "
    "`[/usr/bin/env, A=1, /chemin/hermes]` donne `hermes config`."
)


def _reglages(commande: list[str]) -> dict:
    return {"commandes": {"hermes": list(commande)}}


def _reference() -> list[str]:
    return motifs_deny(_reglages(["hermes"]))


def _exemple(commande: list[str]) -> dict:
    """L'empire.yaml d'exemple du harnais, `commandes.hermes` remplacé."""
    donnees = copy.deepcopy(yaml.safe_load(EXEMPLE.read_text(encoding="utf-8")))
    donnees["commandes"] = {"hermes": list(commande)}
    return donnees


def _texte_entier(commande: str, motifs: list[str]) -> str | None:
    """Le cœur du filtre de Hermes, sans Hermes : le texte entier seul (approval_floors.py)."""
    candidat = commande.lower().strip()
    for motif in motifs:
        if fnmatch.fnmatchcase(candidat, motif.strip().lower()):
            return motif
    return None


@pytest.mark.parametrize("forme", sorted(FORMES))
def test_h6_1_env_et_les_affectations_sont_sautes(forme):
    """H6-1 : sous chaque forme, les motifs sont ceux du programme `hermes` seul, dans le même
    ordre ; aucun ne commence par `env ` ni ne porte un mot `NOM=valeur`."""
    motifs = motifs_deny(_reglages(FORMES[forme]))
    assert motifs == _reference(), f"{forme} : {motifs[:4]}"
    assert [m for m in motifs if m.startswith("env ") or "=" in m] == []


@pytest.mark.parametrize("forme", sorted(SANS_PROGRAMME))
def test_h6_1_le_nom_n_est_jamais_env_ni_une_affectation(forme):
    """H6-1 : sans mot après `env` et les affectations, le programme de secours `hermes`."""
    assert motifs_deny(_reglages(SANS_PROGRAMME[forme])) == _reference(), forme


@pytest.mark.parametrize(
    ("commande", "nom"),
    [(["/usr/bin/env", "A=1", "/opt/h/herm", "-x"], "herm"), (["/bin/bash"], "bash")],
)
def test_h6_1_un_autre_programme_garde_son_nom(commande, nom):
    """H6-1 : le programme qui suit `env` garde son nom ; un premier mot qui n'est pas `env`
    reste le programme. Le cas `/bin/bash` est une garde, verte au 20/11."""
    motifs = motifs_deny(_reglages(commande))
    assert f"{nom} config" in motifs and f"{nom} * setup *" in motifs
    assert "hermes config" not in motifs


def test_h6_1_le_texte_entier_bloque_hermes_config_sous_la_variante():
    """H6-1 : au texte entier, la commande que la garde d'Amadeus doit bloquer l'est."""
    motifs = motifs_deny(_reglages(VARIANTE))
    for commande in (
        "hermes config set model.default x",
        "hermes -p default profile create y",
        "hermes gateway restart",
    ):
        assert _texte_entier(commande, motifs), commande


@SANS_HERMES
def test_h6_1_le_filtre_reel_de_hermes_sous_la_variante(monkeypatch):
    """H6-1 : le filtre installé de Hermes, qui déballe `env`, bloque chaque forme de la
    commande sous les motifs de la variante, et laisse passer une lecture."""
    detection = charger_detection(monkeypatch)
    motifs = motifs_deny(_reglages(VARIANTE))
    bloquees = (
        "hermes config set model.default x",
        "env HERMES_HOME=/tmp/h hermes config set a b",
        "/home/exemple/.local/bin/hermes -p default profile create y",
        "cd /tmp && hermes skills install z",
    )
    assert [c for c in bloquees if bloque(detection, c, motifs) is None] == []
    assert bloque(detection, "hermes kanban list", motifs) is None


def test_h6_1_default_et_la_forge_sous_la_variante():
    """H6-1 : sur l'empire.yaml d'exemple, la forme de la variante donne 63 motifs à default
    (32 commandes `hermes` et 31 catastrophiques) et 32 à la Forge, tous `hermes ...`."""
    empire = _exemple(VARIANTE)
    chez_default = approbations.motifs(empire, "default", "default")
    chez_forge = approbations.motifs(empire, "forge", "forge")
    assert len(chez_default) == 63, len(chez_default)
    assert "hermes config" in chez_default and "hermes * setup *" in chez_default
    assert [m for m in chez_default if m.startswith("env ")] == []
    assert len(chez_forge) == 32, len(chez_forge)
    assert [m for m in chez_forge if not m.startswith("hermes ")] == []


def test_h6_1_la_doc_dit_la_regle():
    """H6-1 : docs/releve.md, section du plafond de tours et de `approvals.deny`, porte la
    phrase de la spécification, mot pour mot (blancs normalisés)."""
    texte = " ".join(DOC.read_text(encoding="utf-8").split())
    assert PHRASE_DOC in texte
