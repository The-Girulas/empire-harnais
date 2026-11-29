"""Intégration de la vague 1 de la fin : la porte de clôture appelle `portes.longcours` (L2).

`portes.cloture.juger` ajoute, après ses refus d'avant, ceux de `longcours.juger_cloture` : le
socle vert au-delà de `long_cours.socle_niveau_min` (R79) et, au plafond du budget de la carte,
le rapport partiel aux lacunes marquées (R81). Des réglages sans section `budget` prennent les
défauts déclarés : la porte ne tombe pas en panne pour eux.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from empire_harnais.portes import cloture, longcours

from . import kanban_hermes as kh

OPERATION = "---\npatron:\n  etape: 9\n  niveau: operation\n---\n\nFaire.\n"
ECLAIR = "---\npatron:\n  etape: 9\n  niveau: eclair\n---\n\nFaire.\n"


def _clore(espace, carte: str, **plus):
    return espace.appeler(
        "kanban_complete", {"task_id": carte, "summary": "fait", **plus}
    )


def _socle_vert(espace) -> None:
    espace.reglages["long_cours"] = {"socle_rapports": str(espace.racine / "Socle")}
    rapport = longcours.rapport_socle(
        jalon="J4",
        controles=[{"nom": "suite", "statut": "vert"}],
        acquis=[],
        maintenant=datetime(2026, 11, 18, 10, tzinfo=timezone.utc),
        reglages=espace.reglages,
    )
    longcours.ecrire_rapport_socle(rapport, espace.reglages)


def test_integ_fin_une_operation_sans_socle_est_refusee_et_nommee(espace):
    kh.carte(espace.db, "t_op", OPERATION)
    verdict = _clore(espace, "t_op")
    assert verdict["action"] == "block"
    assert "socle vert absent" in verdict["message"]
    assert "Porte de l'Empire fermée" not in verdict["message"]
    portes = [x.get("porte") for x in espace.flux()]
    assert "socle" in portes


def test_integ_fin_un_socle_vert_leve_le_refus_du_socle(espace):
    _socle_vert(espace)
    kh.carte(espace.db, "t_op", OPERATION)
    verdict = _clore(espace, "t_op")
    assert verdict is None or "socle" not in verdict["message"]
    assert "socle" not in [x.get("porte") for x in espace.flux()]


def test_integ_fin_un_eclair_n_est_pas_juge_par_le_socle(espace):
    kh.carte(espace.db, "t_ec", ECLAIR)
    verdict = _clore(espace, "t_ec")
    assert verdict is None or "socle" not in verdict["message"]


def test_integ_fin_au_plafond_la_cloture_finie_est_refusee(espace):
    corps = ECLAIR.replace("---\n\n", "budget: {plafond_usd: 1.0}\n---\n\n", 1)
    kh.carte(espace.db, "t_bu", corps)
    flux = espace.racine / "Empire" / "Flux"
    flux.mkdir(parents=True, exist_ok=True)
    ligne = {"type": "appel_modele", "statut": "ok", "carte": "t_bu", "cout_usd": 1.2}
    (flux / "2026-11-18.jsonl").write_text(json.dumps(ligne) + "\n", encoding="utf-8")
    assert "budget" not in espace.reglages  # les défauts déclarés, sans panne
    verdict = _clore(espace, "t_bu")
    assert verdict["action"] == "block"
    assert "budget de la carte atteint : 1.20 USD sur 1.00 USD" in verdict["message"]
    assert "Porte de l'Empire fermée" not in verdict["message"]


def test_integ_fin_les_defauts_du_budget_ne_masquent_pas_l_utilisateur():
    reglages = {"budget": {"avertissement": 0.5}}
    rendu = cloture.reglages_du_budget(reglages)
    assert rendu["budget"]["avertissement"] == 0.5
    assert rendu["budget"]["au_plafond"] == "rapport_partiel"
    assert rendu["budget"]["campagne"] is None
    assert reglages == {"budget": {"avertissement": 0.5}}  # l'entrée n'est pas changée
