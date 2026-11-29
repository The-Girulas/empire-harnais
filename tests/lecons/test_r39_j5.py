"""R39, part de J5 (lot L1) : l'essai à deux valeurs de `lecons.listes` et de
`lecons.remplacement_seul`. Le montage (registre, leçon conforme, réglages) est celui de
`conftest.py`."""

from __future__ import annotations

from empire_harnais.lecons import regles

from .conftest import lecon, manques, registre_lecons, reglages


def test_r39_lecons__listes():
    # Lecteur : src/empire_harnais/lecons/regles.py:34 (`lecons.listes`).
    texte = registre_lecons(
        [lecon("L-un", liste="metier", situation="une situation sans dossier")]
    )

    def refus(listes: list[str]) -> list[str]:
        r = reglages()
        r["lecons"].update({"listes": listes, "motifs_dossier": []})
        return manques(texte, r)

    assert refus(["metier", "procedure"]) == []
    (motif,) = refus(["procedure"])
    assert "« metier » n'est pas une valeur de lecons.listes" in motif


def test_r39_lecons__remplacement_seul():
    # Lecteur : src/empire_harnais/lecons/regles.py:36 (`lecons.remplacement_seul`).
    ancien = registre_lecons([lecon("L-un")])
    nouveau = registre_lecons([lecon("L-un", lecon="Une autre leçon.")])

    def refus(seul: bool) -> list[str]:
        r = reglages()
        r["lecons"]["remplacement_seul"] = seul
        return regles.controle_ecriture(ancien, nouveau, {"registre": "lecons"}, r)

    assert refus(False) == []
    (motif,) = refus(True)
    assert motif.startswith("L-un : modifiée en place")
