"""C12-7 : la porte de lecture en panne. Elle ne lève jamais ; harnais manquant, elle tient les
défauts du socle, fermés ; sa panne ne fait tomber aucun autre crochet.

Spécification : `[source privée]`.

Les défauts du socle (config.SOCLE) : `chemins.personnel` vaut `~/empire/Prive`,
`chemins.banc_cache` vaut `~/empire/Banc-secret`, `profils.orchestrateur` vaut `default` ; le
socle ne nomme pas de Contrôleur. L'essai pose HOME dans son dossier : les zones du socle y sont.
"""

from __future__ import annotations

import sys

import pytest

from empire_harnais import config

from .montage_c12 import (
    DIAGNOSTIC,
    MODULE,
    NORMAUX,
    PANNES,
    QUALNOM_PANNE,
    QUALNOM_SAIN,
    RANG,
    CtxQuiLeve,
    Essai,
    bloque,
    module_absent,
    nom_court,
    temoin,
)


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


def test_c12_7_le_montage_suit_le_socle():
    assert config.du_socle("chemins.personnel") == "~/empire/Prive"
    assert config.du_socle("chemins.banc_cache") == "~/empire/Banc-secret"
    assert config.du_socle("profils.orchestrateur") == "default"


def _juge_le_socle_ferme(essai: Essai, b) -> None:
    """Ce que la porte tient sans réglages lisibles : les zones et l'orchestratrice du socle."""
    for profil in ("juriste", "chasseur", "controleur", "eclaireur-neuf", None):
        essai.profil(profil)
        for texte in (
            str(essai.note),
            "~/empire/Banc-secret/controleur/cas/banc-controleur-001.md",
        ):
            for outil, args in (
                ("read_file", {"path": texte}),
                ("search_files", {"pattern": "a", "path": texte}),
                ("vision_analyze", {"image_url": texte, "question": "?"}),
            ):
                directive = b.juger(outil, args)
                assert bloque(directive), f"{profil!r} {outil} {texte} : {directive!r}"
                assert temoin("personnel") not in directive["message"]
                assert temoin("banc") not in directive["message"]
        assert b.juger("read_file", {"path": str(essai.voisins["vault"])}) is None, (
            profil
        )
        assert b.juger("kanban_show", {"task_id": "t_1"}) is None, profil
    essai.profil("default")
    assert b.juger("read_file", {"path": str(essai.note)}) is None
    assert b.juger("read_file", {"path": str(essai.cas)}) is None


def test_c12_7_harnais_manquant_sept_crochets_de_panne(essai):
    b = essai.brancher("juriste", ctx_classe=CtxQuiLeve)
    assert [nom_court(r) for _, r in b.ctx.crochets] == PANNES


def test_c12_7_harnais_manquant_les_defauts_du_socle_fermes(essai):
    b = essai.brancher("juriste", ctx_classe=CtxQuiLeve)
    _juge_le_socle_ferme(essai, b)


def test_c12_7_harnais_introuvable_par_son_import(essai, monkeypatch):
    """Le harnais rendu inimportable : register() passe par la voie de l'ImportError."""
    with monkeypatch.context() as m:
        m.setitem(sys.modules, "empire_harnais", None)
        b = essai.brancher("juriste")
        assert nom_court(b.porte) == QUALNOM_PANNE
        _juge_le_socle_ferme(essai, b)


def test_c12_7_la_porte_seule_en_panne_ne_fait_tomber_aucun_autre_crochet(
    essai, monkeypatch
):
    module_absent(monkeypatch)
    b = essai.brancher("juriste")
    assert b.noms[:3] == NORMAUX
    assert b.noms[3].endswith(".FinDeCarte.kanban_task_completed")
    assert b.noms[4:6] == DIAGNOSTIC
    assert nom_court(b.porte) == QUALNOM_PANNE
    _juge_le_socle_ferme(essai, b)


def test_c12_7_un_crochet_qui_casse_a_sa_construction(essai, monkeypatch):
    import importlib

    module = importlib.import_module(MODULE)

    def casse(*_a, **_k):
        raise RuntimeError("construction en panne d'essai")

    monkeypatch.setattr(module.Crochet, "__init__", casse)
    b = essai.brancher("juriste")
    assert b.noms[:3] == NORMAUX and b.noms[4:6] == DIAGNOSTIC
    assert nom_court(b.porte) == QUALNOM_PANNE
    _juge_le_socle_ferme(essai, b)


def test_c12_7_les_autres_en_panne_ne_font_pas_tomber_la_porte(essai, monkeypatch):
    """Le diagnostic seul en panne : la porte reste la vraie."""
    monkeypatch.setitem(sys.modules, "empire_harnais.diagnostics.crochet", None)
    paquet = sys.modules.get("empire_harnais.diagnostics")
    if paquet is not None:
        monkeypatch.delattr(paquet, "crochet", raising=False)
    b = essai.brancher("juriste")
    assert b.noms[RANG] == QUALNOM_SAIN
    assert bloque(b.juger("read_file", {"path": str(essai.note)}))


def test_c12_7_reglages_illisibles_a_l_appel(essai):
    b = essai.brancher("juriste")
    assert b.noms[RANG] == QUALNOM_SAIN
    essai.cfg.write_text("chemins: [ceci n'est pas\n", encoding="utf-8")
    _juge_le_socle_ferme(essai, b)


@pytest.mark.parametrize(
    "outil, args",
    [
        ("read_file", None),
        ("read_file", []),
        ("read_file", {"path": 3}),
        ("read_file", {"path": ""}),
        ("read_file", {"path": "\x00"}),
        ("search_files", {"path": ["a"]}),
        ("patch", {"mode": "patch", "patch": 12}),
        ("vision_analyze", {"image_url": {"url": "x"}}),
        ("yb_send_dm", {"media_files": "pas une liste"}),
        ("un_outil_de_plugin", {"options": {"profondeur": [[[[[]]]]]}}),
    ],
)
def test_c12_7_des_arguments_illisibles_ne_font_jamais_lever(essai, outil, args):
    for profil in ("juriste", "default"):
        b = essai.brancher(profil)
        b.juger(outil, args)  # Branche.juger échoue si la porte lève


@pytest.mark.parametrize(
    "args",
    [{"path": 3}, {"path": ""}, {"path": "\x00"}, {}, None],
)
def test_c12_7_un_chemin_illisible_est_refuse_au_general(essai, args):
    b = essai.brancher("juriste")
    assert bloque(b.juger("read_file", args)), (
        f"read_file {args!r} : le doute vaut dedans"
    )


def test_c12_7_un_chemin_illisible_ne_gene_pas_l_orchestratrice(essai):
    b = essai.brancher("default")
    assert b.juger("read_file", {"path": 3}) is None


def test_c12_7_un_outil_sans_chemin_ne_se_refuse_jamais_meme_en_panne(essai):
    for ctx_classe in (None, CtxQuiLeve):
        options = {} if ctx_classe is None else {"ctx_classe": ctx_classe}
        b = essai.brancher("juriste", **options)
        for outil, args in (
            ("kanban_create", {"title": "t", "body": "b"}),
            ("kanban_complete", {"task_id": "t_1", "summary": "fait"}),
            ("web_search", {"query": "x"}),
            ("memory", {"action": "add", "content": "c"}),
            ("todo_list", {}),
        ):
            assert b.juger(outil, args) is None, (ctx_classe, outil)
