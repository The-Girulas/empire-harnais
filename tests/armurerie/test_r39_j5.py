"""R39, part de J5, lot L3 : l'essai à deux valeurs de `extensions.armurerie`."""

from __future__ import annotations

from .arbre import arbre_simple, ecrire_yaml, lancer_json, modeles


def _config(tmp_path, hermes, section, onglet, nom):
    (tmp_path / "Empire").mkdir(parents=True, exist_ok=True)
    return ecrire_yaml(
        tmp_path / nom,
        {
            "chemins": {"hermes": str(hermes), "empire": str(tmp_path / "Empire")},
            "extensions": {section: {"onglet": onglet}},
        },
    )


def test_r39_extensions__armurerie(tmp_path, capsys):
    # Lecteur : src/empire_harnais/armurerie/commun.py:26 (`extensions.armurerie.onglet`),
    # lu par `_recenser` (src/empire_harnais/armurerie/cli.py:70).
    hermes = arbre_simple(tmp_path)
    declaration = str(modeles(tmp_path))
    sorties = {}
    for onglet in (True, False):
        sortie = tmp_path / f"sortie-{onglet}"
        config = _config(tmp_path, hermes, "armurerie", onglet, f"empire-{onglet}.yaml")
        code, doc = lancer_json(
            capsys, "recenser", "--config", str(config), "--sortie", str(sortie),
            "--modeles", declaration,
        )  # fmt: skip
        assert code == 0
        sorties[onglet] = (sortie, doc)
    avec, doc_avec = sorties[True]
    sans, doc_sans = sorties[False]
    assert doc_avec["onglet"] == str(avec / "onglet")
    assert (avec / "onglet" / "dashboard" / "manifest.json").is_file()
    assert doc_sans["onglet"] is None
    assert not (sans / "onglet").exists()
