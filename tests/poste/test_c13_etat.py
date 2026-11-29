"""C13-13 · L'état des scripts de la Poste vit sous le dossier que Hermes leur donne,
`$HERMES_HOME/courrier/`, privé, et nulle part ailleurs sous `chemins.hermes`.

Spécification : [source privée], C13-13.
Faits de Hermes installé : un script de routine se résout sous `$HERMES_HOME/scripts/`
(cron/scheduler_script.py:323-366) et tourne dans le dossier du script (:483-489) ;
`HERMES_HOME` lui est passé sur le foyer du profil (tools/environments/local.py:232-240,
:296-306) ; `HOME` peut changer selon le mode du foyer (hermes_constants.py:775-810).
"""

from __future__ import annotations

import fcntl
import json
import stat

import pytest

from .aides_c13 import (
    ANCIENS_ETATS,
    COMPTE_RENDU,
    PIECES,
    RELEVE,
    VERROU,
    ecarts,
    instantane,
)

ORDINAIRE = "syndic@immeuble.invalid"
SURVEILLE = "avocate@cabinet.invalid"


def _deux_passages(poste, monkeypatch, capsys) -> None:
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Pli au juriste", pieces=PIECES)
    poste.deposer(serveur, ORDINAIRE, "Pli à trier")
    for p in (
        poste.releve(monkeypatch, capsys),
        poste.compte_rendu(monkeypatch, capsys),
    ):
        assert p.code == 0, p.tout()


def test_c13_13_l_etat_vit_sous_le_foyer_et_nulle_part_ailleurs(
    poste, monkeypatch, capsys
):
    sauf = (poste.etat, poste.journal, poste.magasin, poste.recues)
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Pli au juriste", pieces=PIECES)
    poste.deposer(serveur, ORDINAIRE, "Pli à trier")
    avant = instantane(poste.racine, sauf)
    for p in (
        poste.releve(monkeypatch, capsys),
        poste.compte_rendu(monkeypatch, capsys),
    ):
        assert p.code == 0, p.tout()
    assert sorted(ecarts(avant, instantane(poste.racine, sauf))) == []
    assert poste.etat.is_dir() and any(poste.etat.iterdir()), "aucun état sous le foyer"
    for nom in ANCIENS_ETATS:
        assert list(poste.racine.rglob(nom)) == [], f"ancien fichier d'état : {nom}"


def test_c13_13_l_etat_est_prive(poste, monkeypatch, capsys):
    _deux_passages(poste, monkeypatch, capsys)
    ouverts = [
        str(c.relative_to(poste.racine))
        for c in (poste.etat, *poste.etat.rglob("*"))
        if stat.S_IMODE(c.stat().st_mode) & 0o077
    ]
    assert ouverts == [], f"lisibles par d'autres que le propriétaire : {ouverts}"


@pytest.mark.parametrize("script", [RELEVE, COMPTE_RENDU])
@pytest.mark.parametrize("cas", ["absent", "ailleurs"])
def test_c13_13_sans_le_foyer_de_hermes_le_script_refuse(
    poste, monkeypatch, capsys, cas, script
):
    """`HERMES_HOME` absent, ou qui n'est pas le foyer du script : code 2, rien de lu ni écrit."""
    serveur = poste.une_boite()
    poste.deposer(serveur, ORDINAIRE, "Pli")
    ailleurs = poste.hermes / "profiles" / "autre"
    ailleurs.mkdir(parents=True)
    avant = instantane(poste.racine)
    p = poste.passer(
        script, monkeypatch, capsys, hermes_home=None if cas == "absent" else ailleurs
    )
    assert p.code == 2, p.tout()
    assert "HERMES_HOME" in p.tout()
    assert poste.reseau.tentatives == []
    assert sorted(ecarts(avant, instantane(poste.racine))) == []


def test_c13_13_une_releve_deja_en_cours_passe_son_tour(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, ORDINAIRE, "Pli")
    poste.etat.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(poste.etat / VERROU, "a") as tenu:
        fcntl.flock(tenu, fcntl.LOCK_EX)
        p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert p.silencieux
    assert poste.reseau.tentatives == [] and poste.appels() == []


@pytest.mark.parametrize("script", [RELEVE, COMPTE_RENDU])
def test_c13_13_le_script_tourne_comme_hermes_le_lance(poste, script):
    """En sous-processus, `[interpréteur, script]`, sans boîte : la relève rend
    `{"wakeAgent": false}`, le compte rendu se tait ; rien n'est écrit hors de l'état."""
    avant = instantane(poste.racine, (poste.etat,))
    fait = poste.lancer_comme_hermes(script)
    assert fait.returncode == 0, fait.stdout + fait.stderr
    lignes = [x for x in fait.stdout.splitlines() if x.strip()]
    if script == RELEVE:
        assert lignes and json.loads(lignes[-1]) == {"wakeAgent": False}
    else:
        assert lignes == [] or json.loads(lignes[-1]) == {"wakeAgent": False}
    assert sorted(ecarts(avant, instantane(poste.racine, (poste.etat,)))) == []
