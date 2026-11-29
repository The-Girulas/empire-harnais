"""Intégration de la vague 1 de J3, paquet C3 : les parades de trois mineures de sûreté, ajoutées
par le soldat de l'intégration. Les tests de l'auteur et du soldat de C3 restent tels quels.

Mineures du Contrôleur de C3 ([source privée] de la campagne) :
- la coupe avant le masque : une description coupée avant d'être masquée laissait un fragment de
  secret en clair dans catalogue.json et index.js ;
- un lien dans la sortie : un lien posé sous --sortie faisait écrire ou effacer sous
  chemins.hermes ;
- un jobs.json mal formé : `pulse.src_cron.lire_jobs` lève TypeError, que `recenser` ne
  rattrapait pas.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from .arbre import (
    arbre_simple,
    catalogue,
    ecrire,
    ecrire_yaml,
    empire_yaml,
    empreinte_arbre,
    modeles,
    par_id,
    plugin,
    recenser,
    skill,
)

ID_BOT = "1234567890"


def faux_jeton() -> str:
    """Un jeton de bot à la forme du motif du socle (`\\d{8,10}:[A-Za-z0-9_-]{30,}`), bâti à
    l'exécution (le harnais refuse toute liste blanche de gitleaks)."""
    return ID_BOT + ":" + "".join(("AAbbCCddEE", "ffGGhhIIjj", "KKllMMnnOO", "ppQQ"))


def _ecrits(sortie: Path) -> str:
    textes = [
        p.read_text(encoding="utf-8") for p in sorted(sortie.rglob("*")) if p.is_file()
    ]
    return "\n".join(textes)


# ---------------------------------------------------------------- le masque avant la coupe


def test_une_description_est_masquee_avant_d_etre_coupee(tmp_path, capsys):
    """Un secret à cheval sur la coupe des 300 signes ne laisse aucun fragment : ni l'identifiant
    du bot, ni le début du jeton, dans le catalogue, l'onglet, la sortie ou l'erreur."""
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {})
    jeton = faux_jeton()
    skill(
        hermes,
        "divers",
        "longue",
        "longue",
        description="x" * 280 + " " + jeton + " fin",
    )
    plugin(hermes, "bavard", description="y" * 290 + " " + jeton)
    sortie = tmp_path / "s"
    capsys.readouterr()
    code = recenser(
        empire_yaml(tmp_path, hermes), sortie, "--modeles", str(modeles(tmp_path))
    )
    flux = capsys.readouterr()
    assert code == 0
    ecrits = _ecrits(sortie) + flux.out + flux.err
    assert (sortie / "onglet" / "dashboard" / "dist" / "index.js").is_file()
    assert ID_BOT + ":" not in ecrits
    assert jeton[11:20] not in ecrits
    armes = par_id(catalogue(sortie))
    assert armes["skill:default:longue"]["description"].endswith("<masqué> fin")


def test_garde_une_longue_description_sans_secret_est_toujours_coupee(tmp_path):
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {})
    skill(hermes, "divers", "bavarde", "bavarde", description="z" * 400)
    sortie = tmp_path / "s"
    assert recenser(empire_yaml(tmp_path, hermes), sortie,
                    "--modeles", str(modeles(tmp_path))) == 0  # fmt: skip
    description = par_id(catalogue(sortie))["skill:default:bavarde"]["description"]
    assert len(description) == 300 and description.endswith("...")


# ---------------------------------------------------------------- un lien dans la sortie


def _onglet_sous_hermes(hermes: Path) -> Path:
    """Un onglet de l'Armurerie déjà posé sous chemins.hermes, comme après son installation."""
    dossier = hermes / "plugins" / "armurerie"
    ecrire(dossier / "dashboard" / "manifest.json", '{"name": "armurerie"}\n')
    ecrire(dossier / "dashboard" / "dist" / "index.js", "// onglet en service\n")
    return dossier


@pytest.mark.parametrize("onglet", [True, False], ids=["onglet", "onglet-coupe"])
@pytest.mark.parametrize(
    "element", ["onglet", "onglet/dashboard", "onglet/dashboard/dist", "catalogue.json"]
)
def test_un_lien_sous_la_sortie_vers_hermes_est_refuse(
    element, onglet, tmp_path, capsys
):
    """Un élément de la sortie qui est un lien vers chemins.hermes : code 2, avant toute écriture
    et tout retrait ; rien ne change sous chemins.hermes."""
    hermes = arbre_simple(tmp_path)
    cible = _onglet_sous_hermes(hermes)
    sortie = tmp_path / "sortie"
    lien = sortie / element
    lien.parent.mkdir(parents=True, exist_ok=True)
    vers = {
        "onglet": cible,
        "onglet/dashboard": cible / "dashboard",
        "onglet/dashboard/dist": cible / "dashboard" / "dist",
        "catalogue.json": cible / "dashboard" / "manifest.json",
    }[element]
    os.symlink(vers, lien)
    avant = empreinte_arbre(hermes)
    capsys.readouterr()
    code = recenser(empire_yaml(tmp_path, hermes, onglet=onglet), sortie,
                    "--modeles", str(modeles(tmp_path)))  # fmt: skip
    assert code == 2
    assert "lien symbolique" in capsys.readouterr().err
    assert empreinte_arbre(hermes) == avant
    assert os.path.islink(lien)
    if element != "catalogue.json":
        assert not os.path.lexists(sortie / "catalogue.json")


@pytest.mark.parametrize("onglet", [True, False], ids=["onglet", "onglet-coupe"])
def test_un_lien_sous_la_sortie_vers_ailleurs_est_refuse(onglet, tmp_path, capsys):
    """Un lien vers un dossier hors de chemins.hermes est refusé de même : rien n'y est écrit."""
    hermes = arbre_simple(tmp_path)
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    sortie = tmp_path / "sortie"
    sortie.mkdir()
    os.symlink(ailleurs, sortie / "onglet")
    capsys.readouterr()
    code = recenser(empire_yaml(tmp_path, hermes, onglet=onglet), sortie,
                    "--modeles", str(modeles(tmp_path)))  # fmt: skip
    assert code == 2
    assert "lien symbolique" in capsys.readouterr().err
    assert list(ailleurs.iterdir()) == []


def test_une_sortie_qui_est_un_lien_est_refusee(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    os.symlink(ailleurs, tmp_path / "sortie")
    capsys.readouterr()
    code = recenser(empire_yaml(tmp_path, hermes), tmp_path / "sortie",
                    "--modeles", str(modeles(tmp_path)))  # fmt: skip
    assert code == 2
    assert "lien symbolique" in capsys.readouterr().err
    assert list(ailleurs.iterdir()) == []


# ---------------------------------------------------------------- un jobs.json mal formé


@pytest.mark.parametrize("texte", ['{"jobs": 5}', "5", '{"jobs": true}'])
def test_un_jobs_json_mal_forme_est_une_source_illisible(texte, tmp_path, capsys):
    """Code 1 : le catalogue est écrit, la source nommée sous anomalies et sur l'erreur."""
    hermes = arbre_simple(tmp_path)
    fichier = hermes / "profiles" / "juriste" / "cron" / "jobs.json"
    fichier.write_text(texte, encoding="utf-8")
    sortie = tmp_path / "sortie"
    capsys.readouterr()
    code = recenser(empire_yaml(tmp_path, hermes), sortie,
                    "--modeles", str(modeles(tmp_path)))  # fmt: skip
    erreur = capsys.readouterr().err
    assert code == 1
    cat = catalogue(sortie)
    assert any("profiles/juriste/cron/jobs.json" in x and "illisible" in x
               for x in cat["anomalies"])  # fmt: skip
    assert "profiles/juriste/cron/jobs.json" in erreur
    assert "routine:default:empire-pulse" in par_id(cat)
    assert "routine:juriste:cerveau-determinisme" not in par_id(cat)
