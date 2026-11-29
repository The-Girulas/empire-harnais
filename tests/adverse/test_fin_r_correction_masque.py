"""Correction du paquet R : le bloquant du Contrôleur sur R-7.

Un identifiant d'objection permis par le protocole peut répondre à un motif du socle. Le dossier
rend alors une première ligne masquée ; la porte doit l'accepter posté tel quel.
"""

from __future__ import annotations

from .fin_r_montage import CARTE, GO, Carte, reglages


def test_fin_r_correction_dossier_masque_poste_tel_quel_laisse_passer(tmp_path):
    from empire_harnais import adverse

    carte = Carte().tour(objections=(("desk-review-notes", "la note manque"),)).tour()
    r = reglages(tmp_path)
    texte = adverse.dossier(carte.show(), r)
    assert "[masqué]" in texte.splitlines()[0]
    carte.poster(texte)
    base = carte.ecrire_base(tmp_path / "kanban.db")
    jugement = adverse.juger_blocage(
        r, base, CARTE, {"task_id": CARTE, "reason": GO, "kind": "needs_input"}
    )
    assert jugement is None
