"""Le plafond du jour sous concurrence : deux vrais processus, un compte juste."""

from __future__ import annotations

import multiprocessing as mp
import os

from .conftest import charge, ecrire_empire, lignes_du_flux

ESSAIS_PAR_PROCESSUS = 4
PLAFOND = 5


def _envoyer(fichier: str, home: str, xdg: str, file_sortie) -> None:
    os.environ["HERMES_HOME"] = home
    os.environ["XDG_STATE_HOME"] = xdg
    from empire_harnais.irreversible import crochets

    crochets.configurer(fichier)
    rendus = [
        crochets.pre_tool_call(**charge("send_application_email"))
        for _ in range(ESSAIS_PAR_PROCESSUS)
    ]
    file_sortie.put(sum(1 for r in rendus if r is None))


def test_deux_processus_ne_depassent_pas_le_plafond(racine):
    fichier = ecrire_empire(
        racine, {"generaux": {"chasseur": {"plafonds_jour": {"courriels": PLAFOND}}}}
    )
    home = racine / "hermes" / "profiles" / "chasseur"
    home.mkdir(parents=True)
    contexte = mp.get_context("spawn")
    sortie = contexte.Queue()
    processus = [
        contexte.Process(
            target=_envoyer,
            args=(str(fichier), str(home), str(racine / "etat"), sortie),
        )
        for _ in range(2)
    ]
    for p in processus:
        p.start()
    for p in processus:
        p.join(60)
        assert p.exitcode == 0
    permis = sortie.get(timeout=5) + sortie.get(timeout=5)
    assert permis == PLAFOND
    statuts = [x["statut"] for x in lignes_du_flux(racine)]
    assert statuts.count("permis_exception") == PLAFOND
    assert statuts.count("bloque") == 2 * ESSAIS_PAR_PROCESSUS - PLAFOND
