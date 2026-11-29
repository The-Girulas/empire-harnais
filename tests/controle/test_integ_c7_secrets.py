"""Intégration de J3, vague 2 : la recherche de R19 n'ouvre jamais un fichier de secrets
(controleur-c7.json, mineure 1 ; spécification de C7, C7-14 et C7-21).

Sous `scripts/` et `skills/` (et pour tout fichier nommé par la crontab ou une `--racine`), un
fichier nommé comme un secret (le fichier d'environnement, `credentials.json`, `token.json`,
`auth.json`) ou placé sous un dossier de secrets n'est jamais ouvert. Il est compté par son nom
seul : il va dans `non_lus`, raison `secret`, hors de `fichiers_lus`, et la commande rend 1,
comme pour tout fichier non lu. Les noms se bâtissent à l'exécution.

L'ouverture se voit par le crochet d'audit de Python (`sys.addaudithook`, événement `open`),
qui voit `open`, `io.open`, `os.open` et `Path.read_text`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from empire_harnais.controle import generaux_scripts

from .test_c7_montage import ecrire, ecrire_config, lancer_json, profil

ENV = "." + "env"
CREDENTIALS = "credentials" + ".json"
TOKEN = "token" + ".json"
AUTH = "auth" + ".json"
DOSSIER_SECRETS = "sec" + "rets"
ENVOI_DISCORD = 'import requests\nrequests.post("https://discord.com/api/v10/channels/1/messages")\n'
CARTE = 'import subprocess\nsubprocess.run(["hermes", "kanban", "create", "titre"])\n'

_OUVERTS: list[list[str]] = []


def _audit(evenement: str, args: tuple) -> None:
    if _OUVERTS and evenement == "open" and args:
        chemin = args[0]
        if isinstance(chemin, (str, bytes, os.PathLike)):
            _OUVERTS[-1].append(os.fsdecode(os.fspath(chemin)))


sys.addaudithook(_audit)


class Ouvertures:
    """Les chemins ouverts pendant le bloc `with`."""

    def __enter__(self) -> list[str]:
        _OUVERTS.append([])
        return _OUVERTS[-1]

    def __exit__(self, *exc) -> None:
        _OUVERTS.pop()


def _jamais_ouverts(ouverts: list[str], interdits: list[Path]) -> list[str]:
    reels = {os.path.realpath(p) for p in interdits} | {str(p) for p in interdits}
    return [o for o in ouverts if o in reels or os.path.realpath(o) in reels]


def _arbre(tmp_path: Path) -> tuple[Path, list[Path], Path]:
    hermes = tmp_path / "hermes"
    profil(hermes, "default", None)
    profil(hermes, "poste", None)
    secrets = [
        ecrire(hermes / "scripts" / CREDENTIALS, ENVOI_DISCORD),
        ecrire(hermes / "skills" / "outil" / TOKEN, ENVOI_DISCORD),
        ecrire(hermes / "skills" / "outil" / "Auth.JSON", ENVOI_DISCORD),
        ecrire(hermes / "profiles" / "poste" / "scripts" / AUTH, ENVOI_DISCORD),
        ecrire(hermes / "scripts" / DOSSIER_SECRETS / "envoi.sh", ENVOI_DISCORD),
        ecrire(
            hermes / "profiles" / "poste" / "skills" / "x" / DOSSIER_SECRETS / "y.py",
            ENVOI_DISCORD,
        ),
    ]
    dehors = ecrire(tmp_path / "dehors" / DOSSIER_SECRETS / "vrai.py", ENVOI_DISCORD)
    lien = hermes / "scripts" / "lien.py"
    lien.symlink_to(dehors)
    secrets += [lien, dehors]
    carte = ecrire(hermes / "scripts" / "carte.py", CARTE)
    return hermes, secrets, carte


def test_un_fichier_de_secrets_n_est_jamais_ouvert(tmp_path, capsys):
    hermes, secrets, carte = _arbre(tmp_path)
    cfg = ecrire_config(tmp_path, hermes)

    with Ouvertures() as ouverts:
        code, rapport = lancer_json(capsys, "scripts", "--config", str(cfg))

    assert _jamais_ouverts(ouverts, secrets) == []
    assert any(
        o == str(carte) or os.path.realpath(o) == str(carte.resolve()) for o in ouverts
    )
    non_lus = {Path(f["chemin"]).name: f["raison"] for f in rapport["non_lus"]}
    attendus = {p.name for p in secrets if p.name != "vrai.py"}
    assert {nom: non_lus.get(nom) for nom in attendus} == dict.fromkeys(
        attendus, generaux_scripts.NON_LU_SECRET
    )
    assert rapport["fichiers"] == [
        f for f in rapport["fichiers"] if Path(f["chemin"]).name == "carte.py"
    ]
    assert rapport["resume"]["fichiers_lus"] == 1
    assert rapport["resume"]["directs"] == 0
    assert code == 1


def test_lire_ne_touche_pas_au_fichier_d_environnement(tmp_path):
    env = ecrire(tmp_path / "scripts" / ENV, "JETON=valeur\n")
    with Ouvertures() as ouverts:
        texte, raison = generaux_scripts.lire(env)
    assert (texte, raison) == (None, generaux_scripts.NON_LU_SECRET)
    assert _jamais_ouverts(ouverts, [env]) == []


def test_un_script_ordinaire_reste_lu(tmp_path):
    ordinaire = ecrire(tmp_path / "scripts" / "credentials-doc.md", "Pas un secret.\n")
    texte, raison = generaux_scripts.lire(ordinaire)
    assert raison is None and texte == "Pas un secret.\n"
