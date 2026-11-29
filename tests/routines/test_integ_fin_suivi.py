"""Intégration de la vague 1 de la fin : le suivi appelle l'enlisement qui agit (L3).

`suivi.suivre(..., actes=True)`, sous le verrou et après le calcul des refus, appelle
`enlisement.agir` ; ses alertes entrent dans la boîte, sa mémoire sous `suivi.enlisement`, et le
suivi n'émet plus ses propres signaux de redirection, d'arrêt, de relève et de reconception des
boards de production. La routine de production (`lancement`) le demande ; par défaut, le suivi
reste celui d'A2. L'exécutant est d'essai : aucune commande n'est lancée.
"""

from __future__ import annotations

from empire_harnais import config
from empire_harnais.routines import lancement

from .conftest import Scene, niveaux_de

SEUILS = {
    "enlisement": {
        "repetitions": 3,
        "echecs_avant_releve": 50,
        "corrections_avant_reconception": 50,
        "refus": {"consecutifs": 50, "total": 50},
        "pilote": {"gestes": 50, "corrections_ratees": 50},
    }
}


def _scene_enlisee(racine):
    scene = Scene(racine)
    t = scene.tableau()
    t.carte("t_enlisee", statut="running", abonnee=True)
    for i in range(3):
        t.evenement(
            "t_enlisee",
            "blocked",
            {"reason": "x", "kind": "needs_input", "recurrences": i},
        )
        if i < 2:
            t.evenement("t_enlisee", "unblocked", None)
    return scene, scene.avec(SEUILS)


class Executant:
    def __init__(self):
        self.appels: list[list[str]] = []

    def __call__(self, argv):
        self.appels.append(list(argv))
        return 0, ""


def test_integ_fin_avec_actes_l_enlisement_agit_et_remplace_le_signal(
    routines, tmp_path
):
    scene, reglages = _scene_enlisee(tmp_path)
    executant = Executant()
    routines.suivre(reglages, scene.etat, actes=True, executer=executant)
    assert len(executant.appels) == 1
    argv = executant.appels[0]
    assert argv[:4] == ["hermes", "-p", "default", "kanban"] and "comment" in argv
    alertes = [a for a in routines.boite(scene.etat) if a.get("carte") == "t_enlisee"]
    assert [(a["source"], a["niveau"]) for a in alertes] == [
        ("empire_enlisement", "N3")
    ]
    memoire = (scene.etat / "memoire.json").read_text(encoding="utf-8")
    assert '"enlisement"' in memoire


def test_integ_fin_un_second_passage_ne_refait_rien(routines, tmp_path):
    scene, reglages = _scene_enlisee(tmp_path)
    executant = Executant()
    routines.suivre(reglages, scene.etat, actes=True, executer=executant)
    routines.suivre(reglages, scene.etat, actes=True, executer=executant)
    assert len(executant.appels) == 1
    assert niveaux_de(routines, scene.etat, "t_enlisee") == ["N3"]


def test_integ_fin_sans_actes_le_suivi_reste_celui_d_a2(routines, tmp_path):
    scene, reglages = _scene_enlisee(tmp_path)

    def interdit(argv):
        raise AssertionError(f"commande lancée sans actes : {argv}")

    routines.suivre(reglages, scene.etat, executer=interdit)
    alertes = [a for a in routines.boite(scene.etat) if a.get("carte") == "t_enlisee"]
    assert [(a["source"], a["niveau"]) for a in alertes] == [("amadeus_suivi", "N3")]


def test_integ_fin_a_blanc_rien_n_est_lance(routines, tmp_path):
    scene, reglages = _scene_enlisee(tmp_path)
    reglages = config.fusionner(reglages, {"enlisement": {"agir": False}})

    def interdit(argv):
        raise AssertionError(f"commande lancée à blanc : {argv}")

    routines.suivre(reglages, scene.etat, actes=True, executer=interdit)
    (alerte,) = [a for a in routines.boite(scene.etat) if a.get("carte") == "t_enlisee"]
    assert alerte["source"] == "empire_enlisement"
    assert alerte["texte"].startswith("À blanc")


def test_integ_fin_la_routine_de_production_demande_les_actes(tmp_path, monkeypatch):
    vus = []
    monkeypatch.setattr(lancement.config, "charger", lambda: {"r": 1})
    monkeypatch.setattr(lancement, "dossier_etat", lambda reglages, foyer: tmp_path)
    monkeypatch.setattr(
        lancement, "suivre", lambda reglages, etat, **k: vus.append((reglages, etat, k))
    )
    script = tmp_path / "foyer" / "scripts" / "amadeus" / "suivi.py"
    assert lancement.principal(script, "suivi") == 0
    assert vus == [({"r": 1}, tmp_path, {"actes": True})]
