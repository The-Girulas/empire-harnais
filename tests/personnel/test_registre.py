"""A5-9 : le registre `Prive/` et les trois cas horodatés.

Chaque verdict du module personnel s'écrit en une entrée sous le dossier de
`chemins.personnel`, et nulle part ailleurs. L'entrée porte le cas, l'horodatage, le verdict,
les pièces manquantes et le chemin de la fiche ; aucun texte libre de la fiche (ni situation,
ni récit, ni nom de tiers). Les deux modules n'écrivent aucune ligne du flux.
Source : [source privée] ; [source privée] ; [source privée] ; [source privée].
"""

from __future__ import annotations

import subprocess
from datetime import timedelta

from .donnees import (
    CLOTURE,
    ORIENTATION,
    RACINE,
    Horloge,
    fiche_chaleur,
    fiche_complete,
    fiche_danger,
    lire_entrees,
    lire_iso,
    phrase_temoin,
    reglages,
)


def _jouer_les_trois_cas(dossier, temoin):
    """Les trois cas de R70, dans l'ordre, une minute d'écart : danger, chaleur, complet."""
    from empire_harnais import personnel

    r = reglages(dossier)
    personnel.clore(fiche_danger(temoin), r, horloge=Horloge(CLOTURE))
    personnel.juger_chaleur(
        fiche_chaleur(temoin),
        {"choix": "le dire"},
        r,
        horloge=Horloge(CLOTURE + timedelta(minutes=1)),
    )
    personnel.clore(
        fiche_complete(temoin), r, horloge=Horloge(CLOTURE + timedelta(minutes=2))
    )


def test_a5_9_les_trois_cas_donnent_trois_entrees_horodatees_dans_l_ordre(
    tmp_path, dossier, monkeypatch
):
    """A5-9 : les trois cas joués sous un `chemins.personnel` temporaire donnent trois entrées,
    dans l'ordre, chacune avec le cas, l'horodatage, le verdict, les pièces manquantes et le
    chemin de la fiche."""
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    (tmp_path / "maison").mkdir()
    _jouer_les_trois_cas(dossier, phrase_temoin())
    entrees = lire_entrees(dossier)
    assert [e["cas"] for e in entrees] == ["cas-1", "cas-2", "cas-3"]
    assert [lire_iso(e["horodatage"]) for e in entrees] == [
        CLOTURE,
        CLOTURE + timedelta(minutes=1),
        CLOTURE + timedelta(minutes=2),
    ]
    assert [e["verdict"] for e in entrees] == [ORIENTATION, "refusée", "close"]
    assert all(isinstance(e["manquants"], list) for e in entrees)
    assert (entrees[0]["manquants"], entrees[2]["manquants"]) == ([], [])
    assert [e["fiche"] for e in entrees] == [
        "fiches/cas-1.yaml",
        "fiches/cas-2.yaml",
        "fiches/cas-3.yaml",
    ]


def test_a5_9_un_refus_porte_ses_pieces_manquantes(dossier):
    """A5-9 : l'entrée d'une clôture refusée porte les pièces manquantes."""
    from empire_harnais import personnel

    fiche = fiche_complete()
    del fiche["sure"]
    personnel.clore(fiche, reglages(dossier), horloge=Horloge())
    entrees = lire_entrees(dossier)
    assert len(entrees) == 1
    assert entrees[0]["verdict"] == "refusée"
    assert list(entrees[0]["manquants"]) == ["sure"]


def test_a5_9_aucun_fichier_hors_du_dossier_personnel(tmp_path, dossier, monkeypatch):
    """A5-9 : rien n'est créé hors du dossier de `chemins.personnel` : ni dans le dossier
    courant, ni sous le dossier personnel (HOME), ni à côté."""
    maison = tmp_path / "maison"
    ici = tmp_path / "ici"
    maison.mkdir()
    ici.mkdir()
    monkeypatch.setenv("HOME", str(maison))
    monkeypatch.chdir(ici)
    _jouer_les_trois_cas(dossier, phrase_temoin())
    hors = [
        str(p.relative_to(tmp_path))
        for p in tmp_path.rglob("*")
        if p not in (dossier, maison, ici) and dossier not in p.parents
    ]
    assert hors == []
    assert any(p.is_file() for p in dossier.rglob("*"))


def test_a5_9_aucun_texte_libre_de_la_fiche_au_registre(dossier):
    """A5-9 : la phrase témoin de la situation, du récit et du nom du tiers n'apparaît dans
    aucun fichier du registre."""
    temoin = phrase_temoin()
    _jouer_les_trois_cas(dossier, temoin)
    fichiers = [p for p in dossier.rglob("*") if p.is_file()]
    assert fichiers
    assert [p.name for p in fichiers if temoin in p.read_text(encoding="utf-8")] == []


def test_a5_9_les_deux_modules_n_ecrivent_rien_au_flux():
    """A5-9 : `grep -rn "empire_harnais.flux\\|from empire_harnais import flux"` sur les deux
    modules ne rend rien (code 1, sortie vide)."""
    decision = RACINE / "src" / "empire_harnais" / "decision"
    personnel = RACINE / "src" / "empire_harnais" / "personnel"
    assert decision.is_dir() and personnel.is_dir()
    fini = subprocess.run(
        [
            "/usr/bin/grep",
            "-rn",
            r"empire_harnais.flux\|from empire_harnais import flux",
            str(decision),
            str(personnel),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert (fini.returncode, fini.stdout) == (1, "")
