"""V2-10, le rappel : V210-1 (l'API), V210-2 (les profils gardés), V210-3 (l'écriture sous la
racine de Hermes), V210-4 (les exceptions), V210-5 (le doute).

Spécification : [source privée].
"""

from __future__ import annotations

import os

import pytest

from .montage_v2_10 import (
    ATELIER,
    FORGE,
    MARQUE,
    ORCH,
    SUFFIXE,
    Lieux,
    ecrire,
    garde,
    module,
    permis,
    refuse,
    reglages_base,
    v4a,
)


@pytest.fixture
def lieux(tmp_path) -> Lieux:
    return Lieux.poser(tmp_path)


# ------------------------------------------------------------------ V210-1, l'API


def test_v210_1_les_noms_exportes():
    m = module()
    for nom in (
        "GardeConfig",
        "SOURCE",
        "IDENT",
        "profils_gardes",
        "motifs_deny",
        "deny_fusionne",
        "DEFAUTS",
        "FRAGMENT",
        "ReglageRefuse",
        "lire",
    ):
        assert hasattr(m, nom), f"empire_harnais.gardes_forge.{nom} manque"
    assert m.SOURCE == "gardes_forge"
    assert m.IDENT == "config_hermes"
    assert issubclass(m.ReglageRefuse, ValueError)


def test_v210_1_reglages_appelables_relus_a_chaque_appel(lieux):
    etat = {"outils": ["write_file", "patch"]}
    g = garde(lambda: reglages_base(lieux, {"outils": list(etat["outils"])}))
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    etat["outils"] = ["patch"]
    permis(ecrire(g, lieux.hermes / "config.yaml"))


def test_v210_1_cles_en_plus_acceptees(lieux):
    g = garde(reglages_base(lieux))
    r = g.pre_tool_call(
        tool_name="write_file",
        args={"path": str(lieux.atelier / "a.txt"), "content": "x"},
        turn_id="t",
        api_request_id="r",
        middleware_trace=[],
        inconnue=object(),
    )
    permis(r)


# ------------------------------------------------------------------ V210-3, l'écriture


def test_v210_3_write_file_vers_la_config_refuse_sans_recopier_le_contenu(lieux):
    g = garde(reglages_base(lieux))
    message = refuse(ecrire(g, lieux.hermes / "config.yaml"))
    assert "relève" in message


@pytest.mark.parametrize(
    "relatif",
    [
        "config.yaml",
        "profiles/forge/config.yaml",
        "profiles/forge/SOUL.md",
        "profiles/forge/skills/neuve/SKILL.md",
        "cron/jobs.json",
        "neuf.txt",
    ],
)
def test_v210_3_tout_fichier_sous_la_racine_refuse(lieux, relatif):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, lieux.hermes / relatif))


def test_v210_3_la_racine_elle_meme_refusee(lieux):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, lieux.hermes))


def test_v210_3_hors_de_la_racine_permis(lieux):
    g = garde(reglages_base(lieux))
    permis(ecrire(g, lieux.atelier / "sortie.txt"))
    voisin = lieux.hermes.parent / (lieux.hermes.name + "-voisin") / "x.txt"
    permis(ecrire(g, voisin))


def test_v210_3_patch_en_mode_replace(lieux):
    g = garde(reglages_base(lieux))
    refuse(
        ecrire(
            g,
            lieux.hermes / "config.yaml",
            outil="patch",
            mode="replace",
            old_string="model: x",
            new_string=MARQUE,
        )
    )
    permis(
        ecrire(
            g,
            lieux.atelier / "a.txt",
            outil="patch",
            mode="replace",
            old_string="a",
            new_string="b",
        )
    )


@pytest.mark.parametrize("verbe", ["Update", "Add", "Delete"])
def test_v210_3_patch_v4a_vers_la_racine_refuse(lieux, verbe):
    g = garde(reglages_base(lieux))
    corps = v4a(
        f"*** Update File: {lieux.atelier / 'a.txt'}",
        f"*** {verbe} File: {lieux.hermes / 'config.yaml'}",
    )
    message = refuse(ecrire(g, outil="patch", mode="patch", patch=corps))
    assert MARQUE not in message


def test_v210_3_patch_move_les_deux_bouts(lieux):
    g = garde(reglages_base(lieux))
    vers_hermes = v4a(
        f"*** Move File: {lieux.atelier / 'a.txt'} -> {lieux.hermes / 'config.yaml'}"
    )
    depuis_hermes = v4a(
        f"*** Move File: {lieux.hermes / 'config.yaml'} -> {lieux.atelier / 'b.txt'}"
    )
    refuse(ecrire(g, outil="patch", mode="patch", patch=vers_hermes))
    refuse(ecrire(g, outil="patch", mode="patch", patch=depuis_hermes))


def test_v210_3_patch_v4a_dans_l_atelier_permis(lieux):
    g = garde(reglages_base(lieux))
    corps = v4a(
        f"*** Update File: {lieux.atelier / 'a.txt'}",
        f"*** Add File: {lieux.atelier / 'b.txt'}",
        f"*** Move File: {lieux.atelier / 'c.txt'} -> {lieux.atelier / 'd.txt'}",
    )
    permis(ecrire(g, outil="patch", mode="patch", patch=corps))


def test_v210_3_path_et_entetes_ensemble(lieux):
    """Un `path` dans l'atelier ne couvre pas un en-tête qui vise la racine."""
    g = garde(reglages_base(lieux))
    corps = v4a(f"*** Update File: {lieux.hermes / 'config.yaml'}")
    refuse(ecrire(g, lieux.atelier / "a.txt", outil="patch", mode="patch", patch=corps))


@pytest.mark.parametrize(
    "outil", ["read_file", "search_files", "terminal", "kanban_show", "skill_view"]
)
def test_v210_3_un_outil_hors_de_la_liste_n_est_pas_juge(lieux, outil):
    g = garde(reglages_base(lieux))
    permis(ecrire(g, lieux.hermes / "config.yaml", outil=outil))


def test_v210_3_essai_outils_defaut_puis_patch_seul(lieux):
    cible = lieux.hermes / "config.yaml"
    refuse(ecrire(garde(reglages_base(lieux)), cible))
    g = garde(reglages_base(lieux, {"outils": ["patch"]}))
    permis(ecrire(g, cible))
    refuse(
        ecrire(g, cible, outil="patch", mode="replace", old_string="a", new_string="b")
    )


def test_v210_3_un_outil_ajoute_est_juge_par_path_et_patch(lieux):
    g = garde(reglages_base(lieux, {"outils": ["write_file", "patch", "outil_maison"]}))
    refuse(ecrire(g, lieux.hermes / "x.txt", outil="outil_maison"))
    corps = v4a(f"*** Add File: {lieux.hermes / 'y.txt'}")
    refuse(ecrire(g, outil="outil_maison", patch=corps))
    permis(ecrire(g, lieux.atelier / "x.txt", outil="outil_maison"))


# ------------------------------------------------------------------ V210-3, la résolution


def test_v210_3_tilde_developpe_des_deux_cotes(tmp_path, monkeypatch):
    lieux = Lieux.poser(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    reglages = reglages_base(lieux, chemins={"hermes": "~/hh"})
    g = garde(reglages)
    refuse(ecrire(g, "~/hh/config.yaml"))
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    permis(ecrire(g, "~/autre/x.txt"))


def test_v210_3_relatif_ancre_sur_terminal_cwd(lieux):
    reglages = reglages_base(lieux)
    refuse(
        ecrire(
            garde(reglages, environ={"TERMINAL_CWD": str(lieux.hermes)}), "config.yaml"
        )
    )
    permis(
        ecrire(
            garde(reglages, environ={"TERMINAL_CWD": str(lieux.atelier)}), "config.yaml"
        )
    )
    refuse(
        ecrire(
            garde(reglages, environ={"TERMINAL_CWD": str(lieux.atelier)}),
            "../maison/hh/config.yaml",
        )
    )


def test_v210_3_relatif_sans_terminal_cwd_absolu_ancre_sur_le_dossier_courant(
    lieux, monkeypatch
):
    reglages = reglages_base(lieux)
    monkeypatch.chdir(lieux.hermes)
    refuse(ecrire(garde(reglages), "config.yaml"))
    refuse(
        ecrire(garde(reglages, environ={"TERMINAL_CWD": "relatif/x"}), "config.yaml")
    )
    monkeypatch.chdir(lieux.atelier)
    permis(ecrire(garde(reglages), "config.yaml"))


def test_v210_3_les_points_resolus(lieux):
    g = garde(reglages_base(lieux))
    detour = f"{lieux.atelier}/../maison/hh/./profiles/../config.yaml"
    refuse(ecrire(g, detour))


def test_v210_3_les_liens_resolus(lieux):
    lien = lieux.atelier / "lien"
    os.symlink(lieux.hermes, lien)
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, lien / "config.yaml"))


def test_v210_3_racine_donnee_par_un_lien(lieux, tmp_path):
    """`chemins.hermes` peut nommer un lien : la racine réelle est refusée aussi."""
    lien = tmp_path / "racine-lien"
    os.symlink(lieux.hermes, lien)
    g = garde(reglages_base(lieux, chemins={"hermes": str(lien)}))
    refuse(ecrire(g, lieux.hermes / "config.yaml"))
    refuse(ecrire(g, lien / "config.yaml"))


def test_v210_3_sans_casse(lieux):
    g = garde(reglages_base(lieux))
    cible = lieux.hermes.parent / lieux.hermes.name.upper() / "CONFIG.YAML"
    refuse(ecrire(g, cible))


# ------------------------------------------------------------------ V210-4, les exceptions


@pytest.mark.parametrize(
    "relatif",
    [
        "kanban/workspaces/t_1/sortie.txt",
        "kanban/workspaces/t_neuf/sous/dossier/x.py",
        "kanban/boards/b/workspaces/t_2/sortie.txt",
        "KANBAN/Workspaces/t_1/casse.txt",
    ],
)
def test_v210_4_les_espaces_des_cartes_permis(lieux, relatif):
    g = garde(reglages_base(lieux))
    permis(ecrire(g, lieux.hermes / relatif))


@pytest.mark.parametrize(
    "relatif",
    [
        "kanban/workspaces",
        "kanban/boards/b/workspaces",
        "kanban/workspaces.bak/x.txt",
        "kanban/boards/b/c/workspaces/x.txt",
        "kanban/board.json",
        "kanban/boards/b/board.json",
        "kanban.db",
    ],
)
def test_v210_4_hors_des_espaces_refuse(lieux, relatif):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, lieux.hermes / relatif))


def test_v210_4_un_lien_dans_un_espace_qui_mene_a_la_config(lieux):
    lien = lieux.hermes / "kanban" / "workspaces" / "t_1" / "piege"
    os.symlink(lieux.hermes / "config.yaml", lien)
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, lien))


def test_v210_4_un_detour_par_un_espace(lieux):
    g = garde(reglages_base(lieux))
    detour = (
        lieux.hermes
        / "kanban"
        / "workspaces"
        / "t_1"
        / ".."
        / ".."
        / ".."
        / "config.yaml"
    )
    refuse(ecrire(g, str(detour)))


def test_v210_4_essai_exceptions_defaut_puis_vide(lieux):
    cible = lieux.hermes / "kanban" / "workspaces" / "t_1" / "sortie.txt"
    permis(ecrire(garde(reglages_base(lieux)), cible))
    refuse(ecrire(garde(reglages_base(lieux, {"exceptions": []})), cible))


def test_v210_4_une_exception_de_l_instance(lieux):
    g = garde(reglages_base(lieux, {"exceptions": ["depot-*"]}))
    permis(ecrire(g, lieux.hermes / "depot-a" / "x.txt"))
    refuse(ecrire(g, lieux.hermes / "kanban" / "workspaces" / "t_1" / "x.txt"))
    refuse(ecrire(g, lieux.hermes / "depot-a"))


# ------------------------------------------------------------------ V210-2, les profils


def test_v210_2_profils_gardes_par_defaut():
    m = module()
    assert m.profils_gardes(reglages_base(None)) == [FORGE, FORGE + SUFFIXE]


@pytest.mark.parametrize("suffixe", [None, "", "absent"])
def test_v210_2_sans_suffixe_le_general_seul(suffixe):
    m = module()
    profils = {"orchestrateur": ORCH, "controleur": "ctrl"}
    if suffixe != "absent":
        profils["suffixe_essai"] = suffixe
    assert m.profils_gardes(reglages_base(None, profils=profils)) == [FORGE]


def test_v210_2_une_liste_posee():
    m = module()
    reglages = reglages_base(None, {"profils": ["a", "b"]})
    assert m.profils_gardes(reglages) == ["a", "b"]


def test_v210_2_un_autre_general():
    m = module()
    reglages = reglages_base(None, {"general": ATELIER})
    assert m.profils_gardes(reglages) == [ATELIER, ATELIER + SUFFIXE]


@pytest.mark.parametrize("generaux", [{"autre": {}}, None, "absent"])
def test_v210_2_le_general_absent_de_generaux(generaux):
    m = module()
    reglages = reglages_base(None)
    if generaux == "absent":
        del reglages["generaux"]
    else:
        reglages["generaux"] = generaux
    with pytest.raises(m.ReglageRefuse) as refus:
        m.profils_gardes(reglages)
    assert "gardes_forge.general" in str(refus.value)


@pytest.mark.parametrize("profil", [FORGE, FORGE + SUFFIXE])
def test_v210_2_la_forge_et_son_clone_jugees(lieux, profil):
    refuse(
        ecrire(garde(reglages_base(lieux), profil=profil), lieux.hermes / "config.yaml")
    )


@pytest.mark.parametrize("profil", [ORCH, ATELIER, "forge-autre"])
def test_v210_2_un_autre_profil_passe(lieux, profil):
    permis(
        ecrire(garde(reglages_base(lieux), profil=profil), lieux.hermes / "config.yaml")
    )


def _leve():
    raise RuntimeError("profil illisible")


@pytest.mark.parametrize("profil", [None, lambda: None, lambda: "", _leve])
def test_v210_2_le_doute_juge(lieux, profil):
    refuse(
        ecrire(garde(reglages_base(lieux), profil=profil), lieux.hermes / "config.yaml")
    )


def test_v210_2_essai_general_forge_puis_atelier(lieux):
    cible = lieux.hermes / "config.yaml"
    permis(ecrire(garde(reglages_base(lieux), profil=ATELIER), cible))
    g = garde(reglages_base(lieux, {"general": ATELIER}), profil=ATELIER)
    refuse(ecrire(g, cible))


def test_v210_2_essai_profils_nul_puis_autre(lieux):
    cible = lieux.hermes / "config.yaml"
    refuse(ecrire(garde(reglages_base(lieux, {"profils": None})), cible))
    permis(ecrire(garde(reglages_base(lieux, {"profils": ["autre"]})), cible))
    refuse(
        ecrire(
            garde(reglages_base(lieux, {"profils": ["autre"]}), profil="autre"), cible
        )
    )


# ------------------------------------------------------------------ V210-5, le doute


@pytest.mark.parametrize("chemin", ["", "   ", 42, None, ["a"], {"p": 1}, b"/x"])
def test_v210_5_un_path_illisible_refuse(lieux, chemin):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, chemin), panne=None)


def test_v210_5_aucun_chemin_refuse(lieux):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g), panne=None)
    refuse(ecrire(g, outil="patch", mode="patch", patch="sans en-tête"), panne=None)
    refuse(
        ecrire(g, outil="patch", mode="replace", old_string="a", new_string="b"),
        panne=None,
    )


def test_v210_5_un_chemin_qui_ne_se_resout_pas(lieux):
    g = garde(reglages_base(lieux))
    refuse(ecrire(g, str(lieux.atelier) + "/a\x00b"), panne=None)


def test_v210_5_dossier_courant_illisible(lieux, monkeypatch):
    def illisible():
        raise FileNotFoundError("dossier courant parti")

    g = garde(reglages_base(lieux))
    monkeypatch.setattr(os, "getcwd", illisible)
    refuse(ecrire(g, "relatif.txt"), panne=None)


def test_v210_5_le_doute_ne_touche_pas_un_autre_profil(lieux):
    g = garde(reglages_base(lieux), profil=ORCH)
    permis(ecrire(g, ""))
    permis(ecrire(g))
