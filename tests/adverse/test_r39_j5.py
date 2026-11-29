"""R39, part de J5 · l'essai à deux valeurs des clés du lot L2 lues par la revue adverse."""

from __future__ import annotations

from empire_harnais import adverse

from .fin_r_montage import reglages


def test_r39_adverse__tours(tmp_path):
    deux = adverse.consigne("controleur", reglages(tmp_path, {"adverse.tours": 2}))
    sept = adverse.consigne("controleur", reglages(tmp_path, {"adverse.tours": 7}))
    assert "2 tours au plus" in deux
    assert "7 tours au plus" in sept
    assert deux != sept
