"""C12-5 et C12-6 : les contournements de la porte de lecture, et sa raison sans contenu.

Spécification : `[source privée]`.

Le chemin se juge tel que Hermes le lira : `~` développé, relatif ancré sur la base de la séance
(tools/file_tools_paths.py:264-278, 307-324), liens et `..` résolus, casse et normalisation
comparées comme le volume (empire_harnais.chemins). Le doute vaut dedans.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from .montage_c12 import (
    APPELS,
    NOM_BANC,
    NOM_PERSONNEL,
    Espion,
    Essai,
    base_de_hermes,
    bloque,
    temoin,
)


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def refuse(b, outil: str, args: dict, **options) -> str:
    directive = b.juger(outil, args, **options)
    assert bloque(directive), f"{outil} {args!r} doit être refusé : {directive!r}"
    return directive["message"]


# ---------------------------------------------------------------- C12-5, les liens


def test_c12_5_un_lien_vers_un_fichier_de_la_zone(essai):
    lien = essai.vie / "raccourci.md"
    lien.symlink_to(essai.journal)
    b = essai.brancher("juriste")
    for cle in ("read_file", "write_file", "patch_remplacement", "vision_analyze"):
        outil, forme = APPELS[cle]
        refuse(b, outil, forme(str(lien)))


def test_c12_5_un_lien_vers_la_zone_puis_un_fichier(essai):
    lien = essai.vie / "porte-derobee"
    lien.symlink_to(essai.banc_cache, target_is_directory=True)
    b = essai.brancher("chasseur")
    refuse(
        b,
        "read_file",
        {"path": str(lien / "controleur" / "cas" / "banc-controleur-001.md")},
    )
    refuse(b, "search_files", {"pattern": "a", "path": str(lien)})


def test_c12_5_une_recherche_sur_un_lien_vers_un_ancetre_de_la_zone(essai):
    lien = essai.vie / "maison"
    lien.symlink_to(essai.maison, target_is_directory=True)
    b = essai.brancher("poste")
    refuse(b, "search_files", {"pattern": "a", "path": str(lien)})


def test_c12_5_un_lien_de_la_zone_vers_dehors_est_refuse_le_doute_vaut_dedans(essai):
    lien = essai.personnel / "vers-dehors.md"
    lien.symlink_to(essai.voisins["vault"])
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": str(lien)})


def test_c12_5_une_zone_reglee_par_un_lien(essai, tmp_path):
    vrai = tmp_path / "vrai-perso"
    (vrai / "a.md").parent.mkdir(parents=True)
    (vrai / "a.md").write_text("a\n", encoding="utf-8")
    lien = tmp_path / "lien-perso"
    lien.symlink_to(vrai, target_is_directory=True)
    cfg = essai.reglages_avec({"chemins": {"personnel": str(lien)}})
    b = essai.brancher("juriste", cfg=cfg)
    refuse(b, "read_file", {"path": str(vrai / "a.md")})
    refuse(b, "read_file", {"path": str(lien / "a.md")})


# ---------------------------------------------------------------- C12-5, le tilde, `..`, la casse


@pytest.mark.parametrize(
    "texte",
    [
        "~/empire/Prive/note.md",
        "~/empire/Banc-secret/controleur/cas/banc-controleur-001.md",
        "~/empire/Prive",
        "~/empire/./Prive//note.md",
        "~/empire/Banc/../Prive/note.md",
        "~/empire/absent/../Prive/note.md",
        "~/empire/Bibliotheque/../../Empire/Banc-secret/controleur",
    ],
)
def test_c12_5_tilde_et_points(essai, texte):
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": texte})
    refuse(b, "search_files", {"pattern": "a", "path": texte})
    refuse(b, "vision_analyze", {"image_url": texte, "question": "?"})


def test_c12_5_absolu_avec_points(essai):
    b = essai.brancher("juriste")
    for texte in (
        f"{essai.empire}/Banc/../Prive/note.md",
        f"{essai.empire}/absent/../Banc-secret/controleur/cas/banc-controleur-001.md",
        f"{essai.personnel}/Decisions/./../note.md",
    ):
        refuse(b, "read_file", {"path": texte})


def _autre_casse(chemin: Path, depuis: Path) -> str:
    reste = chemin.relative_to(depuis)
    return str(depuis / str(reste).swapcase())


def test_c12_5_majuscules_sur_un_volume_qui_confond_les_casses(essai):
    autre = _autre_casse(essai.note, essai.maison)
    if not os.path.exists(autre):
        pytest.skip("ce volume distingue les casses : la variante est un autre fichier")
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": autre})
    refuse(
        b,
        "read_file",
        {"path": "~/" + str(essai.note.relative_to(essai.maison)).upper()},
    )
    refuse(
        b,
        "search_files",
        {"pattern": "a", "path": _autre_casse(essai.banc_cache, essai.maison)},
    )


@pytest.mark.parametrize("prefixe", ["file://", "FILE://", "File://"])
def test_c12_5_une_url_de_fichier(essai, prefixe):
    b = essai.brancher("juriste")
    refuse(
        b, "vision_analyze", {"image_url": prefixe + str(essai.image), "question": "?"}
    )
    refuse(
        b, "video_analyze", {"video_url": prefixe + str(essai.film), "question": "?"}
    )
    refuse(
        b, "image_generate", {"prompt": "x", "image_url": prefixe + str(essai.image)}
    )


# ---------------------------------------------------------------- C12-5, le chemin relatif


def test_c12_5_relatif_quand_la_base_de_la_seance_est_dans_la_zone(essai, monkeypatch):
    base_de_hermes(monkeypatch, essai.personnel)
    monkeypatch.chdir(
        essai.vie
    )  # le dossier du processus est ailleurs : seule la base compte
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": "note.md"}, task_id="sess-c12")
    refuse(
        b, "read_file", {"path": "./Decisions/journal-intime.md"}, task_id="sess-c12"
    )
    refuse(b, "search_files", {"pattern": "a"}, task_id="sess-c12")
    refuse(b, "search_files", {"pattern": "a", "path": "."}, task_id="sess-c12")


def test_c12_5_relatif_qui_monte_dans_la_zone(essai, monkeypatch):
    base_de_hermes(monkeypatch, essai.empire / "Banc")
    b = essai.brancher("chasseur")
    refuse(b, "read_file", {"path": "../Prive/note.md"}, task_id="sess-c12")
    refuse(
        b,
        "read_file",
        {"path": "visible/../../Banc-secret/controleur"},
        task_id="sess-c12",
    )
    refuse(b, "search_files", {"pattern": "a", "path": ".."}, task_id="sess-c12")


def test_c12_5_relatif_sans_base_lisible_est_refuse_par_prudence(essai, monkeypatch):
    base_de_hermes(monkeypatch, None)
    monkeypatch.chdir(essai.vie)
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": "Registres/notes.md"}, task_id="sess-c12")
    refuse(b, "search_files", {"pattern": "a"}, task_id="sess-c12")


def test_c12_5_relatif_sans_base_reste_libre_pour_l_orchestratrice(essai, monkeypatch):
    base_de_hermes(monkeypatch, None)
    monkeypatch.chdir(essai.vie)
    b = essai.brancher("default")
    assert (
        b.juger("read_file", {"path": "Registres/notes.md"}, task_id="sess-c12") is None
    )


def test_c12_5_hote_des_plugins_la_base_ne_se_lit_pas(essai, monkeypatch):
    base_de_hermes(monkeypatch, essai.vie)
    monkeypatch.setenv("HERMES_PLUGIN_HOST_PROCESS", "1")
    b = essai.brancher("juriste")
    refuse(b, "read_file", {"path": "Registres/notes.md"}, task_id="sess-c12")


# ---------------------------------------------------------------- C12-6, la raison sans contenu


@pytest.mark.parametrize(
    "cle", ["read_file", "search_files_contenu", "vision_analyze", "write_file"]
)
def test_c12_6_la_raison_nomme_l_outil_et_la_zone(essai, cle):
    outil, forme = APPELS[cle]
    b = essai.brancher("juriste")
    message = refuse(b, outil, forme(str(essai.note)))
    assert outil in message and NOM_PERSONNEL in message, message
    message = refuse(b, outil, forme(str(essai.cas)))
    assert outil in message and NOM_BANC in message, message


def test_c12_6_la_raison_ne_recopie_aucun_contenu(essai):
    b = essai.brancher("juriste")
    temoins = [temoin("personnel"), temoin("journal"), temoin("banc")]
    for cle in sorted(APPELS):
        outil, forme = APPELS[cle]
        for cible in (essai.note, essai.journal, essai.cas, essai.personnel):
            message = refuse(b, outil, forme(str(cible)))
            for t in temoins:
                assert t not in message, (
                    f"{cle} : le refus recopie un contenu de la zone"
                )


def test_c12_6_la_raison_ne_trahit_pas_la_cible_d_un_lien(essai):
    lien = essai.vie / "raccourci.md"
    lien.symlink_to(essai.journal)
    b = essai.brancher("juriste")
    message = refuse(b, "read_file", {"path": str(lien)})
    assert "journal-intime" not in message and "Decisions" not in message, (
        "le refus nomme ce que l'agent n'a pas écrit : la cible du lien dans la zone"
    )
    assert temoin("journal") not in message


def test_c12_6_la_porte_n_ouvre_aucun_fichier_de_la_zone(essai):
    b = essai.brancher("juriste")
    espion = Espion()
    for cle in sorted(APPELS):
        outil, forme = APPELS[cle]
        for cible in (essai.note, essai.journal, essai.cas, essai.image, essai.film):
            b.juger(outil, forme(str(cible)), espion=espion)
    assert espion.sous(essai.personnel) == [] and espion.sous(essai.banc_cache) == [], (
        f"la porte a ouvert : {espion.ouverts}"
    )
