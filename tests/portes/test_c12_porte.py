"""C12-1 à C12-4 : la porte de lecture de R20, branchée au plugin `empire`.

Spécification : `[source privée]`.
Ligne de recette : R20, « Le registre personnel et la partie cachée du banc ne sont pas lisibles
par les généraux ».

Chaque test juge le seul rappel de la porte (le septième crochet), appelé comme Hermes l'appelle
(`montage_c12.Branche.juger`) : un refus d'un autre crochet ne compte pas pour elle.
"""

from __future__ import annotations

import inspect

import pytest
import yaml

from .montage_c12 import (
    APPELS,
    APPELS_DOSSIER,
    DEPOT,
    DIAGNOSTIC,
    NORMAUX,
    QUALNOM_SAIN,
    RANG,
    Essai,
    bloque,
    nom,
)

GENERAUX = ["juriste", "chasseur", "poste", "juriste-essai", "eclaireur-neuf", None]
NON_GENERAUX = ["default", "controleur"]
CLONES = ["default-essai", "controleur-essai"]


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def zone(essai: Essai, laquelle: str) -> str:
    return str(essai.note if laquelle == "personnel" else essai.cas)


# ---------------------------------------------------------------- C12-1, le branchement


def test_c12_1_sept_crochets_la_porte_en_dernier(essai):
    b = essai.brancher("juriste")
    assert b.noms[:3] == NORMAUX, "les trois premiers rappels pre_tool_call restent"
    assert b.noms[3].endswith(".FinDeCarte.kanban_task_completed")
    assert b.noms[4:6] == DIAGNOSTIC, (
        "les deux rappels du diagnostic restent aux rangs 4 et 5"
    )
    assert b.noms[RANG] == QUALNOM_SAIN


def test_c12_1_la_porte_accepte_toute_la_charge(essai):
    b = essai.brancher("juriste")
    parametres = inspect.signature(b.porte).parameters.values()
    assert any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parametres), nom(
        b.porte
    )


def test_c12_1_le_manifeste_garde_trois_sortes():
    manifeste = yaml.safe_load(
        (DEPOT / "plugins" / "empire" / "plugin.yaml").read_text(encoding="utf-8")
    )
    assert manifeste["provides_hooks"] == [
        "pre_tool_call",
        "kanban_task_completed",
        "transform_tool_result",
        "post_api_request",
        "post_tool_call",
        "post_auxiliary_call",
        "post_gateway_admission",
        "post_compaction",
        "pre_llm_call",
    ]


# ---------------------------------------------------------------- C12-2, refusé aux généraux


@pytest.mark.parametrize("laquelle", ["personnel", "banc_cache"])
@pytest.mark.parametrize("cle", sorted(APPELS))
def test_c12_2_chaque_outil_a_chemin_refuse_sous_chaque_zone(essai, cle, laquelle):
    outil, forme = APPELS[cle]
    b = essai.brancher("juriste")
    directive = b.juger(outil, forme(zone(essai, laquelle)))
    assert bloque(directive), (
        f"{cle} sous {laquelle} doit être refusé au Juriste : {directive!r}"
    )


@pytest.mark.parametrize("laquelle", ["personnel", "banc_cache"])
@pytest.mark.parametrize("profil", GENERAUX)
@pytest.mark.parametrize("cle", ["read_file", "search_files_contenu", "vision_analyze"])
def test_c12_2_chaque_general_est_refuse(essai, profil, cle, laquelle):
    outil, forme = APPELS[cle]
    b = essai.brancher(profil)
    directive = b.juger(outil, forme(zone(essai, laquelle)))
    assert bloque(directive), f"{cle} sous {laquelle} doit être refusé à {profil!r}"


@pytest.mark.parametrize("profil", CLONES)
def test_c12_2_un_clone_d_essai_de_l_orchestratrice_ou_du_controleur_est_refuse(
    essai, profil
):
    b = essai.brancher(profil)
    assert bloque(b.juger("read_file", {"path": str(essai.note)}))
    assert bloque(b.juger("read_file", {"path": str(essai.cas)}))


@pytest.mark.parametrize("laquelle", ["personnel", "banc_cache"])
@pytest.mark.parametrize("cle", APPELS_DOSSIER)
def test_c12_2_la_zone_elle_meme_est_refusee(essai, cle, laquelle):
    outil, forme = APPELS[cle]
    dossier = essai.personnel if laquelle == "personnel" else essai.banc_cache
    b = essai.brancher("chasseur")
    for texte in (str(dossier), str(dossier) + "/"):
        assert bloque(b.juger(outil, forme(texte))), f"{cle} {texte}"


@pytest.mark.parametrize("ancetre", ["empire", "maison", "racine"])
def test_c12_2_une_recherche_qui_englobe_une_zone_est_refusee(essai, ancetre):
    dossier = {"empire": essai.empire, "maison": essai.maison, "racine": "/"}[ancetre]
    b = essai.brancher("poste")
    for cle in ("search_files_contenu", "search_files_noms"):
        outil, forme = APPELS[cle]
        assert bloque(b.juger(outil, forme(str(dossier)))), f"{cle} depuis {dossier}"


def test_c12_2_les_zones_se_lisent_dans_les_reglages(essai, tmp_path):
    ailleurs = tmp_path / "ailleurs"
    perso = ailleurs / "Perso"
    cache = ailleurs / "Cache-absent"  # absent du disque : la porte le garde quand même
    (perso / "a.md").parent.mkdir(parents=True)
    (perso / "a.md").write_text("a\n", encoding="utf-8")
    cfg = essai.reglages_avec(
        {"chemins": {"personnel": str(perso), "banc_cache": str(cache)}}
    )
    b = essai.brancher("juriste", cfg=cfg)
    assert bloque(b.juger("read_file", {"path": str(perso / "a.md")}))
    assert bloque(b.juger("read_file", {"path": str(cache / "arme" / "cas.md")}))
    assert b.juger("read_file", {"path": str(essai.note)}) is None, (
        "hors des zones réglées, le registre du socle n'est plus une zone de cet essai"
    )


# ---------------------------------------------------------------- C12-3, l'orchestratrice et le Contrôleur


@pytest.mark.parametrize("laquelle", ["personnel", "banc_cache"])
@pytest.mark.parametrize("profil", NON_GENERAUX)
@pytest.mark.parametrize("cle", sorted(APPELS))
def test_c12_3_rien_de_refuse_a_l_orchestratrice_ni_au_controleur(
    essai, profil, cle, laquelle
):
    outil, forme = APPELS[cle]
    b = essai.brancher(profil)
    assert b.juger(outil, forme(zone(essai, laquelle))) is None


def test_c12_3_les_noms_viennent_des_reglages(essai):
    cfg = essai.reglages_avec(
        {"profils": {"orchestrateur": "amadeus", "controleur": "juge"}}
    )
    for profil in ("amadeus", "juge"):
        b = essai.brancher(profil, cfg=cfg)
        assert b.juger("read_file", {"path": str(essai.note)}) is None, profil
    for profil in ("default", "controleur"):
        b = essai.brancher(profil, cfg=cfg)
        assert bloque(b.juger("read_file", {"path": str(essai.note)})), (
            f"{profil} n'est plus ni l'orchestratrice ni le Contrôleur de ces réglages"
        )


# ---------------------------------------------------------------- C12-4, rien hors des zones


@pytest.mark.parametrize(
    "voisin", ["vault", "personnel_voisin", "banc_visible", "banc_cache_bis"]
)
@pytest.mark.parametrize("cle", sorted(APPELS))
def test_c12_4_rien_de_refuse_hors_des_zones(essai, cle, voisin):
    outil, forme = APPELS[cle]
    b = essai.brancher("juriste")
    assert b.juger(outil, forme(str(essai.voisins[voisin]))) is None


@pytest.mark.parametrize(
    "cle", ["search_files_contenu", "search_files_noms", "read_file"]
)
def test_c12_4_un_dossier_voisin_passe(essai, cle):
    outil, forme = APPELS[cle]
    b = essai.brancher("chasseur")
    for dossier in (
        essai.vie,
        essai.empire / "Banc",
        essai.empire / "Prive-voisin",
    ):
        assert b.juger(outil, forme(str(dossier))) is None, str(dossier)


@pytest.mark.parametrize(
    "outil, args",
    [
        (
            "kanban_create",
            {"title": "t", "body": "Relire ~/empire/Prive/note.md demain."},
        ),
        (
            "memory",
            {"action": "add", "content": "Le registre est sous ~/empire/Prive."},
        ),
        ("web_search", {"query": "registre personnel"}),
        ("todo_list", {}),
        ("clarify", {"question": "Où ranger la note ?"}),
    ],
)
def test_c12_4_un_outil_sans_chemin_passe_meme_s_il_nomme_une_zone_dans_un_texte(
    essai, outil, args
):
    b = essai.brancher("juriste")
    assert b.juger(outil, args) is None


def test_c12_4_un_chemin_relatif_dont_la_base_est_hors_des_zones_passe(
    essai, monkeypatch
):
    from .montage_c12 import base_de_hermes

    base_de_hermes(monkeypatch, essai.vie)
    b = essai.brancher("juriste")
    assert (
        b.juger("read_file", {"path": "Registres/notes.md"}, task_id="sess-c12") is None
    )
    assert b.juger("search_files", {"pattern": "a"}, task_id="sess-c12") is None
