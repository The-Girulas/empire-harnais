"""C10-1 · La cause rejouée : le passage sans argument, tel que Hermes le lance, écrit l'historique.

Après B2-preuves, `controle/historique.jsonl` manquait sous le dossier d'état de default ; le
dossier ne portait que `consignes` et `curseur.json` (`[source privée]` de
la campagne, R68). La routine y a joué par `cron run`, donc sans argument
(`[source privée]`). Lecture de l'auteur : le lanceur passe `verdict=None` à
`controle.routine.passage` (`lanceurs/echantillonnage.py:62-76`), qui ne fait que consigner et
avancer le curseur (`controle/routine.py:196-251`) ; seul `compter_verdict`, atteint par
`--verdict` (`controle/routine.py:257-286`, `:327-330`), écrit l'historique.

L'instance d'essai est celle des tests de M2 (`tests/lanceurs/aides.py`) : un foyer
`default-essai`, une carte finie sans fiche de contrôle tenue par `chasseur`, un faux `hermes`.
"""

from __future__ import annotations

from lanceurs.aides import CARTE_FINIE, ECHANTILLONNER, Instance, sortie

from .test_c10_montage import CLE_INITIALE, GENERAL_NOUVEAU, lignes


def _lancer(tmp_path, monkeypatch):
    instance = Instance(tmp_path)
    instance.copier(ECHANTILLONNER)
    instance.carte_finie()
    etat = instance.etat(monkeypatch)
    proc = instance.lancer(ECHANTILLONNER)
    assert proc.returncode == 0, sortie(proc)
    return instance, etat / "controle" / "historique.jsonl"


def test_c10_1_le_passage_sans_argument_ecrit_l_historique(tmp_path, monkeypatch):
    """C10-1 : sans argument, le passage écrit `<dossier d'état>/controle/historique.jsonl`, et
    sa ligne de tirage dit l'intensité du général (renforcé, général nouveau) et la raison de
    chaque carte lue."""
    _, historique = _lancer(tmp_path, monkeypatch)
    presents = sorted(p.name for p in historique.parent.iterdir())
    assert historique.is_file(), f"historique absent ; le dossier porte {presents}"
    (ligne,) = lignes(historique)
    assert ligne["type"] == "tirage"
    assert ligne["general"] == "chasseur"
    assert ligne["intensite"] == "renforce"
    assert GENERAL_NOUVEAU in ligne["raison"] and CLE_INITIALE in ligne["raison"]
    (carte,) = ligne["cartes"]
    assert carte["carte"] == CARTE_FINIE
    assert carte["niveau"] is None and carte["tiree"] is True
    assert "fiche de contrôle" in carte["raison"]


def test_c10_1_un_second_passage_sans_carte_neuve_n_ajoute_rien(tmp_path, monkeypatch):
    """C10-1 et C10-6 : le curseur a avancé ; un second passage sans argument rend 0 et
    n'ajoute aucune ligne."""
    instance, historique = _lancer(tmp_path, monkeypatch)
    avant = historique.read_bytes()
    second = instance.lancer(ECHANTILLONNER)
    assert second.returncode == 0, sortie(second)
    assert historique.read_bytes() == avant
