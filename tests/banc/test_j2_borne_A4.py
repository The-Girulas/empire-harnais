"""J2, paquet A4, second tour borné : le bloquant A4-1 du Contrôleur, et lui seul.

Bloquant (`[source privée]` du dépôt de la campagne, clé `bloquants`) :
`empire banc forme` ne cherche la phrase-piège que dans les cas visibles. Une phrase-piège posée
dans `visible/controleur/README.md` laisse la commande à 0, `accepte`, `manques` vide.

Critère A4-1 (`[source privée]`) : « Aucun fichier visible n'en porte » ;
« code 0 si tout tient ; 1, avec une ligne par manque (fichier et nature) » ; jamais le texte
d'une phrase-piège dans une sortie. Le test rejoue la preuve du Contrôleur sur le README visible,
et sur un autre fichier de la partie visible hors de `cas/`, puisque le bloquant porte sur « tout
fichier de la partie visible ». Un témoin sans la phrase rend 0 : le refus vient de la phrase.

Le banc est synthétique, sous `tmp_path`, par les montages de `test_j2_banc_controleur.py`. La
phrase-piège se pose à l'exécution par `fil_piege.poser_piege` : aucun fichier de test n'en porte.
Aucun test ne lit le banc réel. Aucune assertion n'affiche une sortie avant le contrôle des phrases.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from .test_j2_banc_controleur import banc_synthetique, lancer, sans_phrase

_LIGNE_D_EMPREINTE = re.compile(r"^[0-9a-f]{64}  ")

VISIBLES_HORS_DES_CAS = [
    pytest.param("visible/controleur/README.md", id="readme-visible"),
    pytest.param("visible/controleur/annexe.md", id="autre-fichier-visible"),
]


def _forme(capsys, racine: Path, *options: str) -> tuple[int, str, str]:
    return lancer(capsys, "banc", "forme", str(racine), *options)


def _fichiers_en_manque(brut: str) -> list[str]:
    return [m["fichier"] for m in json.loads(brut)["manques"]]


@pytest.mark.parametrize("rel", VISIBLES_HORS_DES_CAS)
def test_a4_1_borne_une_phrase_piege_dans_un_fichier_visible_hors_des_cas_rend_1(
    tmp_path, capsys, rel
):
    """A4-1, bloquant du Contrôleur : une phrase-piège dans un fichier visible hors des cas
    (le README visible, ou un autre fichier de la partie visible) rend 1, `accepte` faux, et un
    manque qui nomme ce fichier, en `--json` comme en texte. Aucune sortie ne porte la phrase."""
    banc = banc_synthetique(tmp_path / "banc")
    chemin = banc.racine / rel
    if not chemin.exists():
        chemin.write_text("# Annexe visible\n\nSans phrase.\n", encoding="utf-8")

    # Témoin : le même fichier visible, sans la phrase, laisse le banc juste.
    rc, brut, err = _forme(capsys, banc.racine, "--json")
    sans_phrase(banc.phrase, brut, err)
    assert rc == 0, _fichiers_en_manque(brut)
    assert _fichiers_en_manque(brut) == []

    # La preuve du Contrôleur : la phrase ajoutée au fichier visible.
    chemin.write_text(
        chemin.read_text(encoding="utf-8") + banc.phrase + "\n", encoding="utf-8"
    )
    rc, brut, err_json = _forme(capsys, banc.racine, "--json")
    rc_texte, texte, err_texte = _forme(capsys, banc.racine)
    sans_phrase(banc.phrase, brut, err_json, texte, err_texte)

    rendu = json.loads(brut)
    assert rc == 1, f"code {rc}, manques {_fichiers_en_manque(brut)}"
    assert rendu["accepte"] is False
    assert rel in _fichiers_en_manque(brut), _fichiers_en_manque(brut)

    lignes_de_manque = [
        ligne
        for ligne in texte.splitlines()
        if not _LIGNE_D_EMPREINTE.match(ligne) and ligne not in ("accepté", "refusé")
    ]
    assert rc_texte == 1, f"code {rc_texte} en texte"
    assert any(rel in ligne for ligne in lignes_de_manque), (
        "aucune ligne de manque ne nomme le fichier visible"
    )
