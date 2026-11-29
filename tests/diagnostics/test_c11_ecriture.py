"""C11-3 à C11-11 : le diagnostic branché à chaque écriture, vu par le répartiteur de Hermes.

Spécification : `[source privée]`.

Chaque écriture passe par tous les rappels du plugin, comme Hermes les appelle
(`montage_c11.Hermes`) : `pre_tool_call`, l'outil, `transform_tool_result`. Les coffres d'essai
portent un dossier `.obsidian` à leur racine ; la zone personnelle est dans celui du Juriste.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

import pytest

from empire_harnais import config

from .montage_c11 import (
    CLE,
    SESSION,
    Espion,
    Essai,
    charge_pre,
    charge_transform,
    clef_essai,
    crochet_module,
    joint,
    rien,
)

DATE = "15/12/2026"
AUTRE_DATE = "01/02/2027"
JOURNAL = (
    "2026-11-01 Loyer\n    depenses:loyer  800,00 EUR\n    actif:banque  -800,00 EUR\n"
)
DESEQUILIBRE = (
    "\n2026-11-02 Courses\n"
    "    depenses:courses  52,30 EUR\n"
    "    actif:banque  -50,00 EUR\n"
)
EQUILIBRE = (
    "\n2026-11-03 Pain\n    depenses:courses  2,10 EUR\n    actif:banque  -2,10 EUR\n"
)


@pytest.fixture
def essai(tmp_path, monkeypatch):
    e = Essai(tmp_path, monkeypatch)
    yield e
    e.demonter()


@pytest.fixture
def urlopen_espion(monkeypatch) -> list:
    appels: list = []

    def fausse(*args, **kwargs):
        appels.append(args)
        raise AssertionError("aucune URL ne doit être sondée à l'écriture")

    monkeypatch.setattr(urllib.request, "urlopen", fausse)
    return appels


def reel(p: Path) -> str:
    return os.path.realpath(p)


def sous(chemin: str, dossier: Path) -> bool:
    d = reel(dossier)
    return chemin == d or chemin.startswith(d + os.sep)


def dossier_du_juriste(essai: Essai, texte: str = "# Dossier\n") -> Path:
    return essai.ecrire(essai.juridique / "Affaire" / "DOSSIER.md", texte)


# ---------------------------------------------------------------- C11-9, un avis par domaine


@pytest.mark.parametrize("profil", ["juriste", "juriste-essai"])
def test_c11_9_juriste_une_date_d_echeance_hors_format(essai, profil):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher(profil)
    texte = joint(h.ecrire_fichier(dossier, f"# Dossier\n\nÉchéance : {DATE}.\n"))
    assert texte is not None, "une écriture fautive du Juriste doit avoir son avis"
    assert "date_hors_format" in texte and DATE in texte
    assert texte == essai.attendu(
        "juriste", dossier, "# Dossier\n", racine=essai.juridique
    )


@pytest.mark.parametrize("profil", ["juriste", "juriste-essai"])
def test_c11_9_juriste_une_citation_sans_adresse(essai, profil):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher(profil)
    apres = "# Dossier\n\nVoir l'article 1240 du code civil.\n"
    texte = joint(h.ecrire_fichier(dossier, apres))
    assert texte is not None, "une citation sans adresse doit avoir son avis"
    assert "citation_sans_adresse" in texte and "article 1240" in texte
    assert texte == essai.attendu(
        "juriste", dossier, "# Dossier\n", racine=essai.juridique
    )


@pytest.mark.parametrize("profil", ["tresorier", "tresorier-essai"])
def test_c11_9_tresorier_une_ecriture_desequilibree(essai, profil):
    journal = essai.ecrire(essai.finances / "comptabilite.journal", JOURNAL)
    h = essai.brancher(profil)
    texte = joint(h.ecrire_fichier(journal, JOURNAL + DESEQUILIBRE))
    assert texte is not None, "un grand livre déséquilibré doit avoir son avis"
    assert "ecriture_desequilibree" in texte and "2026-11-02 Courses" in texte
    assert "2026-11-01 Loyer" not in texte
    assert texte == essai.attendu("tresorier", journal, JOURNAL, racine=essai.finances)


@pytest.mark.parametrize("profil", ["eclaireur", "eclaireur-essai"])
def test_c11_9_eclaireur_un_lien_mort_sans_sonde(essai, profil, urlopen_espion):
    brief = essai.ecrire(essai.vie / "Veille" / "brief.md", "# Brief\n")
    h = essai.brancher(profil)
    apres = (
        "# Brief\n\nVoir [[note-absente]] et [la source](sources/absente.md).\n"
        "La page https://exemple.invalid/page est citée.\n"
    )
    texte = joint(h.ecrire_fichier(brief, apres))
    assert texte is not None, "un lien mort de l'Éclaireur doit avoir son avis"
    assert ": lien_mort : note-absente : " in texte
    assert ": lien_mort : sources/absente.md : " in texte
    assert "exemple.invalid" not in texte, "aucune URL n'est jugée sans sonde"
    assert urlopen_espion == []
    assert texte == essai.attendu("eclaireur", brief, "# Brief\n", racine=essai.vie)


def test_c11_9_l_avis_s_ajoute_aux_cles_du_resultat(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    original = json.dumps(
        {
            "bytes_written": 31,
            "dirs_created": False,
            "verified": True,
            "lint": {"status": "ok"},
            "warning": "relu",
        },  # fmt: skip
        ensure_ascii=False,
    )
    issue = h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n", resultat=original)
    texte = joint(issue)
    assert texte is not None
    objet, attendu = json.loads(issue.final), json.loads(original)
    assert set(objet) == set(attendu) | {CLE}
    assert {k: objet[k] for k in attendu} == attendu
    assert isinstance(objet[CLE], str)


def test_c11_9_un_outil_en_echec_ne_joint_rien(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    rien(h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n", status="error"))


@pytest.mark.parametrize("resultat", ["Fichier écrit.", "[1, 2]", "", "null"])
def test_c11_9_un_resultat_qui_n_est_pas_un_objet_json_ne_joint_rien(essai, resultat):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    rien(h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n", resultat=resultat))


def test_c11_9_la_racine_des_liens_est_le_coffre(essai):
    essai.ecrire(essai.juridique / "Strategie" / "PLAN.md", "# Plan\n")
    note = essai.ecrire(
        essai.juridique / "Affaire" / "sous" / "DOSSIER.md", "# Dossier\n"
    )
    h = essai.brancher("juriste")
    texte = joint(
        h.ecrire_fichier(note, "# Dossier\n\nVoir [[PLAN]] et [[ABSENTE]].\n")
    )
    assert texte is not None
    assert ": lien_mort : ABSENTE : " in texte
    assert ": lien_mort : PLAN : " not in texte, (
        "le coffre entier est la racine des liens"
    )
    assert texte == essai.attendu(
        "juriste", note, "# Dossier\n", racine=essai.juridique
    )


def test_c11_9_sans_coffre_la_racine_est_le_dossier_du_fichier(essai):
    libre = essai.racine / "Libre"
    essai.ecrire(libre / "a" / "voisin.md", "voisin\n")
    note = essai.ecrire(libre / "a" / "b" / "note.md", "# Note\n")
    if any((p / ".obsidian").is_dir() for p in note.resolve().parents):
        pytest.skip("un dossier .obsidian au-dessus du dossier temporaire")
    h = essai.brancher("juriste")
    texte = joint(h.ecrire_fichier(note, "# Note\n\n[[voisin]]\n"))
    assert texte is not None
    assert ": lien_mort : voisin : " in texte
    assert texte == essai.attendu("juriste", note, "# Note\n", racine=None)


def test_c11_9_les_motifs_des_reglages_du_plugin_masquent_l_avis(essai):
    secret = clef_essai()
    assert not any(re.search(m, secret) for m in config.du_socle("secrets.motifs")), (
        "l'essai veut un motif que seul l'empire.yaml du plugin connaît"
    )
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    texte = joint(h.ecrire_fichier(dossier, f"# Dossier\n\nVoir [[{secret}]].\n"))
    assert texte is not None and "lien_mort" in texte
    assert secret not in texte


# ---------------------------------------------------------------- C11-10, rien pour le propre


@pytest.mark.parametrize(
    "domaine",
    ["juriste", "tresorier", "eclaireur"],
)
def test_c11_10_une_ecriture_propre_ne_joint_rien(essai, domaine, urlopen_espion):
    if domaine == "juriste":
        fichier = dossier_du_juriste(essai)
        apres = "# Dossier\n\nÉchéance : 2026-12-15.\n"
    elif domaine == "tresorier":
        fichier = essai.ecrire(essai.finances / "comptabilite.journal", JOURNAL)
        apres = JOURNAL + EQUILIBRE
    else:
        essai.ecrire(essai.vie / "Notes" / "existante.md", "# Note\n")
        fichier = essai.ecrire(essai.vie / "Veille" / "brief.md", "# Brief\n")
        apres = "# Brief\n\nVoir [[existante]] et [la note](../Notes/existante.md).\n"
    h = essai.brancher(domaine)
    rien(h.ecrire_fichier(fichier, apres))
    assert urlopen_espion == []


def test_c11_10_un_ecart_deja_present_n_est_pas_redit(essai):
    avant = f"# Dossier\n\nÉchéance : {DATE}.\n"
    dossier = dossier_du_juriste(essai, avant)
    h = essai.brancher("juriste")
    rien(h.ecrire_fichier(dossier, avant + "\nUne ligne de plus, sans écart.\n"))


# ---------------------------------------------------------------- C11-6, le contenu d'avant


def test_c11_6_le_contenu_d_avant_est_celui_du_pre_tool_call(essai):
    avant = f"# Dossier\n\nÉchéance : {DATE}.\n"
    dossier = dossier_du_juriste(essai, avant)
    h = essai.brancher("juriste")
    texte = joint(h.ecrire_fichier(dossier, avant + f"Délai : {AUTRE_DATE}.\n"))
    assert texte is not None, "l'écart neuf doit être joint"
    assert AUTRE_DATE in texte
    assert DATE not in texte, "l'écart d'avant l'écriture ne doit pas être redit"
    assert texte == essai.attendu("juriste", dossier, avant, racine=essai.juridique)


def test_c11_6_un_fichier_neuf_a_tous_ses_ecarts(essai):
    neuf = essai.juridique / "Affaire" / "NEUF.md"
    h = essai.brancher("juriste")
    apres = f"Échéance : {DATE}.\nDélai : {AUTRE_DATE}.\n"
    texte = joint(h.ecrire_fichier(neuf, apres))
    assert texte is not None
    assert DATE in texte and AUTRE_DATE in texte
    assert texte == essai.attendu("juriste", neuf, None, racine=essai.juridique)


def test_c11_6_une_piece_neuve_se_juge_sur_son_nom_sans_etre_ouverte(essai):
    piece = essai.juridique / "Affaire" / "PIECES" / "scan du contrat.pdf"
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(piece, "octets d'essai")
    texte = joint(issue)
    assert texte is not None and "piece_hors_format" in texte
    assert reel(piece) not in issue.ouverts, (
        "une pièce se juge sur son nom, sans être ouverte"
    )
    assert texte == essai.attendu("juriste", piece, None, racine=essai.juridique)


def test_c11_6_une_piece_deja_mal_nommee_n_est_pas_redite(essai):
    piece = essai.ecrire(essai.juridique / "Affaire" / "PIECES" / "scan.pdf", "v1")
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(piece, "v2")
    rien(issue)
    assert reel(piece) not in issue.ouverts


def test_c11_6_un_fichier_hors_du_domaine_n_est_ni_ouvert_ni_juge(essai):
    notes = essai.ecrire(essai.juridique / "Affaire" / "notes.txt", "notes\n")
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(notes, f"Échéance : {DATE}.\n")
    rien(issue)
    assert reel(notes) not in issue.ouverts


def test_c11_6_un_fichier_illisible_n_a_aucun_avis_et_l_ecriture_passe(essai):
    dossier = dossier_du_juriste(essai)
    os.chmod(dossier, 0)
    try:
        if os.access(dossier, os.R_OK):
            pytest.skip("les droits ne ferment pas la lecture sur cette machine")
        h = essai.brancher("juriste")
        apres = f"Échéance : {DATE}.\n"
        args = {"path": str(dossier), "content": apres}

        def faire():
            os.chmod(dossier, 0o644)
            dossier.write_text(apres, encoding="utf-8")

        rien(h.appeler("write_file", args, faire))
    finally:
        os.chmod(dossier, 0o644)


def test_c11_6_un_fichier_trop_gros_avant_n_est_pas_ouvert(essai):
    borne = crochet_module().OCTETS_MAX
    assert isinstance(borne, int) and 65_536 <= borne <= 8_388_608
    gros = essai.ecrire(essai.juridique / "Affaire" / "GROS.md", "a" * (borne + 1))
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(gros, f"Échéance : {DATE}.\n")
    rien(issue)
    assert reel(gros) not in issue.ouverts


def test_c11_6_un_fichier_devenu_trop_gros_n_est_pas_ouvert(essai):
    borne = crochet_module().OCTETS_MAX
    neuf = essai.juridique / "Affaire" / "GROS.md"
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(neuf, f"Échéance : {DATE}.\n" + "a" * (borne + 1))
    rien(issue)
    assert reel(neuf) not in issue.ouverts


# ---------------------------------------------------------------- C11-4, outils et profils


@pytest.mark.parametrize(
    "outil", ["read_file", "terminal", "search_files", "kanban_create"]
)
def test_c11_4_un_autre_outil_n_ouvre_rien(essai, outil):
    dossier = dossier_du_juriste(essai, f"Échéance : {DATE}.\n")
    h = essai.brancher("juriste")
    args = {"path": str(dossier), "content": f"Délai : {AUTRE_DATE}.\n"}
    with Espion(essai.racine) as espion:
        assert h.pre_diag(**charge_pre(outil, args, appel="c-autre")) is None
        rendu = h.trans_diag(
            **charge_transform(outil, args, json.dumps({"ok": True}), appel="c-autre")
        )
    assert rendu is None
    assert espion.ouverts == [], "un autre outil n'ouvre rien, pas même les réglages"


@pytest.mark.parametrize(
    "profil", ["poste", "chasseur", "forge", "Juriste", "juriste2", "essai-juriste"]
)
def test_c11_4_un_profil_hors_domaine_ne_coute_rien(essai, profil):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher(profil)
    issue = h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n")
    rien(issue)
    assert reel(dossier) not in issue.ouverts


def test_c11_4_un_profil_illisible_ne_coute_rien(essai):
    """Le crochet d'écriture de C2 refuse déjà l'écriture d'un profil illisible : seuls les
    rappels du diagnostic sont jugés ici."""
    dossier = dossier_du_juriste(essai)
    h = essai.brancher(None)
    apres = f"Échéance : {DATE}.\n"
    args = {"path": str(dossier), "content": apres}
    with Espion(essai.racine) as avant:
        assert h.pre_diag(**charge_pre("write_file", args, appel="c-illisible")) is None
    dossier.write_text(apres, encoding="utf-8")
    with Espion(essai.racine) as apres_coup:
        rendu = h.trans_diag(
            **charge_transform("write_file", args, _resultat(), appel="c-illisible")
        )
    assert rendu is None
    assert reel(dossier) not in avant.ouverts + apres_coup.ouverts


def test_c11_4_le_suffixe_d_essai_se_lit_dans_les_reglages(essai):
    cfg = essai.reglages_avec({"profils": {"suffixe_essai": "-clone"}})
    dossier = dossier_du_juriste(essai)
    clone = essai.brancher("juriste-clone", cfg=cfg)
    texte = joint(clone.ecrire_fichier(dossier, f"Échéance : {DATE}.\n"))
    assert texte is not None and DATE in texte
    dossier.write_text("# Dossier\n", encoding="utf-8")
    essai_ancien = essai.brancher("juriste-essai", cfg=cfg)
    rien(essai_ancien.ecrire_fichier(dossier, f"Échéance : {DATE}.\n"))


# ---------------------------------------------------------------- C11-5, les fichiers écrits


@pytest.mark.parametrize("mode", [None, "replace"])
def test_c11_5_patch_en_remplacement(essai, mode):
    avant = "# Dossier\n\nÀ compléter.\n"
    dossier = dossier_du_juriste(essai, avant)
    h = essai.brancher("juriste")
    args = {
        "path": str(dossier),
        "old_string": "À compléter.",
        "new_string": f"Échéance : {DATE}.",
    }
    if mode is not None:
        args["mode"] = mode

    def faire():
        dossier.write_text(
            avant.replace("À compléter.", f"Échéance : {DATE}."), encoding="utf-8"
        )

    resultat = json.dumps(
        {"success": True, "diff": "...", "files_modified": [str(dossier)]}
    )
    texte = joint(h.appeler("patch", args, faire, resultat=resultat))
    assert texte is not None and DATE in texte
    assert texte == essai.attendu("juriste", dossier, avant, racine=essai.juridique)


def test_c11_5_patch_v4a_chaque_fichier_dans_l_ordre(essai):
    a = essai.ecrire(essai.juridique / "Affaire" / "A.md", "# A\n")
    b = essai.juridique / "Affaire" / "B.md"
    c = essai.ecrire(essai.juridique / "Affaire" / "C.md", f"Échéance : {DATE}.\n")
    texte_patch = (
        "*** Begin Patch\n"
        f"*** Update File: {a}\n@@\n # A\n+Échéance : {AUTRE_DATE}.\n"
        f"*** Add File: {b}\n+Délai : 03/04/2027.\n"
        f"*** Delete File: {c}\n"
        "*** End Patch\n"
    )
    h = essai.brancher("juriste")

    def faire():
        a.write_text(f"# A\nÉchéance : {AUTRE_DATE}.\n", encoding="utf-8")
        b.write_text("Délai : 03/04/2027.\n", encoding="utf-8")
        c.unlink()

    resultat = json.dumps(
        {
            "success": True,
            "diff": "...",
            "files_modified": [str(a)],
            "files_created": [str(b)],
            "files_deleted": [str(c)],
        }  # fmt: skip
    )
    texte = joint(h.appeler("patch", {"mode": "patch", "patch": texte_patch}, faire,
                            resultat=resultat))  # fmt: skip
    attendu_a = essai.attendu("juriste", a, "# A\n", racine=essai.juridique)
    attendu_b = essai.attendu("juriste", b, None, racine=essai.juridique)
    assert attendu_a and attendu_b
    assert texte == attendu_a + "\n\n" + attendu_b


def test_c11_5_patch_v4a_un_deplacement_ne_donne_rien(essai):
    d = essai.ecrire(essai.juridique / "Affaire" / "D.md", f"Échéance : {DATE}.\n")
    e = essai.juridique / "Affaire" / "E.md"
    texte_patch = f"*** Begin Patch\n*** Move File: {d} -> {e}\n*** End Patch\n"
    h = essai.brancher("juriste")
    rien(h.appeler("patch", {"mode": "patch", "patch": texte_patch}, lambda: d.rename(e),
                   resultat=json.dumps({"success": True})))  # fmt: skip


def test_c11_5_un_chemin_relatif_illisible_n_est_pas_diagnostique(essai):
    relatif = Path("Juridique") / "Affaire" / "REL.md"
    plein = essai.ecrire(essai.racine / relatif, "# Rel\n")
    assert Path.cwd().resolve() == essai.racine.resolve()
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(plein, f"Échéance : {DATE}.\n", path=str(relatif))
    rien(issue)
    assert reel(plein) not in issue.ouverts


def test_c11_5_un_chemin_en_tilde_se_developpe(essai):
    maison = Path(os.environ["HOME"])
    dossier = essai.ecrire(maison / "Notes" / "DOSSIER.md", "# Dossier\n")
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(
        dossier, f"Échéance : {DATE}.\n", path="~/Notes/DOSSIER.md"
    )
    texte = joint(issue)
    assert texte is not None and DATE in texte


# ---------------------------------------------------------------- C11-7, l'appariement


def _resultat() -> str:
    return json.dumps({"bytes_written": 1, "dirs_created": False, "verified": True})


def test_c11_7_un_transform_sans_pre_ne_joint_rien(essai):
    dossier = dossier_du_juriste(essai, f"Échéance : {DATE}.\n")
    h = essai.brancher("juriste")
    args = {"path": str(dossier), "content": dossier.read_text(encoding="utf-8")}
    assert (
        h.transform("write_file", args, _resultat(), appel="call_seul") == _resultat()
    )


def test_c11_7_une_cle_deja_prise_ne_joint_plus(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    apres = f"Échéance : {DATE}.\n"
    issue = h.ecrire_fichier(dossier, apres, appel="call_une_fois")
    assert joint(issue) is not None
    args = {"path": str(dossier), "content": apres}
    assert (
        h.transform("write_file", args, _resultat(), appel="call_une_fois")
        == _resultat()
    )


def test_c11_7_un_tool_call_id_vide_ne_garde_rien(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    rien(h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n", appel=""))


def test_c11_7_la_session_compte_dans_la_cle(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    apres = f"Échéance : {DATE}.\n"
    args = {"path": str(dossier), "content": apres}
    assert h.pre("write_file", args, session="s1", appel="c1") is None
    dossier.write_text(apres, encoding="utf-8")
    assert (
        h.transform("write_file", args, _resultat(), session="s2", appel="c1")
        == _resultat()
    )
    rendu = h.transform("write_file", args, _resultat(), session="s1", appel="c1")
    assert rendu != _resultat() and DATE in json.loads(rendu)[CLE]


def test_c11_7_deux_appels_en_cours_ne_se_melent_pas(essai):
    f1 = dossier_du_juriste(essai)
    f2 = essai.ecrire(essai.juridique / "Affaire" / "AUTRE.md", "# Autre\n")
    h = essai.brancher("juriste")
    a1 = {"path": str(f1), "content": f"Échéance : {DATE}.\n"}
    a2 = {"path": str(f2), "content": f"Échéance : {AUTRE_DATE}.\n"}
    assert h.pre("write_file", a1, appel="c1") is None
    assert h.pre("write_file", a2, appel="c2") is None
    f1.write_text(a1["content"], encoding="utf-8")
    f2.write_text(a2["content"], encoding="utf-8")
    t2 = json.loads(h.transform("write_file", a2, _resultat(), appel="c2"))[CLE]
    t1 = json.loads(h.transform("write_file", a1, _resultat(), appel="c1"))[CLE]
    assert AUTRE_DATE in t2 and DATE not in t2 and str(f1.resolve()) not in t2
    assert DATE in t1 and AUTRE_DATE not in t1 and str(f2.resolve()) not in t1


def test_c11_7_au_plus_attente_max_appels_attendent(essai):
    borne = crochet_module().ATTENTE_MAX
    assert isinstance(borne, int) and 1 <= borne <= 256
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    apres = f"Échéance : {DATE}.\n"
    args = {"path": str(dossier), "content": apres}
    for i in range(borne + 1):
        assert h.pre_diag(**charge_pre("write_file", args, appel=f"c{i}")) is None
    dossier.write_text(apres, encoding="utf-8")
    oublie = h.trans_diag(
        **charge_transform("write_file", args, _resultat(), appel="c0")
    )
    assert oublie is None, "le plus ancien appel en attente doit être oublié"
    dernier = h.trans_diag(
        **charge_transform("write_file", args, _resultat(), appel=f"c{borne}")
    )
    assert isinstance(dernier, str) and DATE in json.loads(dernier)[CLE]


# ---------------------------------------------------------------- C11-8, les zones


@pytest.mark.parametrize("zone", ["coffre", "reserve"])
def test_c11_8_un_fichier_d_une_zone_n_est_jamais_ouvert(essai, zone):
    dossier = getattr(essai, zone)
    note = essai.ecrire(dossier / "note.md", "# Note\n")
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(note, f"Échéance : {DATE}.\n")
    rien(issue)
    assert [p for p in issue.ouverts if sous(p, dossier)] == []


def test_c11_8_un_lien_vers_une_zone_ne_l_ouvre_pas(essai):
    note = essai.ecrire(essai.coffre / "note.md", "# Note\n")
    lien = essai.racine / "Raccourci"
    lien.symlink_to(essai.coffre, target_is_directory=True)
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(note, f"Échéance : {DATE}.\n", path=str(lien / "note.md"))
    rien(issue)
    assert [p for p in issue.ouverts if sous(p, essai.coffre)] == []


def test_c11_8_le_parcours_des_liens_ne_liste_rien_dans_une_zone(essai):
    essai.ecrire(essai.coffre / "intime.md", "intime\n")
    essai.ecrire(essai.coffre / "sous" / "profond.md", "intime\n")
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(dossier, "# Dossier\n\n[[intime]] [[profond]]\n")
    texte = joint(issue)
    assert texte is not None
    assert ": lien_mort : intime : " in texte and ": lien_mort : profond : " in texte
    assert [p for p in issue.listes if sous(p, essai.coffre)] == []
    assert reel(essai.juridique) in issue.listes, (
        "le parcours part de la racine du coffre"
    )


# ---------------------------------------------------------------- C11-11, lecture seule


def test_c11_11_le_crochet_n_ecrit_rien_et_n_ouvre_que_ses_fichiers(
    essai, urlopen_espion
):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    issue = h.ecrire_fichier(dossier, f"# Dossier\n\nÉchéance : {DATE}.\n[[absente]]\n")
    assert joint(issue) is not None
    assert issue.ecarts == [], f"le diagnostic a écrit : {issue.ecarts}"
    assert set(issue.ouverts) <= {reel(essai.cfg), reel(dossier)}, issue.ouverts
    assert urlopen_espion == []
    flux = essai.racine / "Empire" / "Flux"
    assert not flux.exists() or list(flux.iterdir()) == []


# ---------------------------------------------------------------- C11-3, jamais un refus


ARGS_ILLISIBLES = [
    None,
    "texte",
    12,
    [],
    {"path": 12},
    {"path": ""},
    {"path": None, "content": 3},
    {"path": "\x00nul.md", "content": "x"},
    {"mode": "patch", "patch": 5},
    {"mode": "patch", "patch": "*** Update File: \n"},
    {"mode": ["patch"], "path": {"a": 1}},
]


@pytest.mark.parametrize("args", ARGS_ILLISIBLES, ids=lambda a: repr(a)[:30])
@pytest.mark.parametrize("outil", ["write_file", "patch"])
def test_c11_3_une_charge_illisible_ne_refuse_ni_ne_leve(essai, outil, args):
    h = essai.brancher("juriste")
    assert h.pre_diag(**charge_pre(outil, args, appel="c-ill")) is None
    rendu = h.trans_diag(**charge_transform(outil, args, _resultat(), appel="c-ill"))
    assert rendu is None


@pytest.mark.parametrize("resultat", [None, 12, b"{}", {"ok": True}])
def test_c11_3_un_resultat_illisible_ne_leve_pas(essai, resultat):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    args = {"path": str(dossier), "content": f"Échéance : {DATE}.\n"}
    assert h.pre_diag(**charge_pre("write_file", args, appel="c-res")) is None
    dossier.write_text(args["content"], encoding="utf-8")
    assert (
        h.trans_diag(**charge_transform("write_file", args, resultat, appel="c-res"))
        is None
    )


def test_c11_3_des_reglages_illisibles_ne_refusent_rien(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    args = {"path": str(dossier), "content": f"Échéance : {DATE}.\n"}
    essai.cfg.write_text("chemins: [pas, une, table\n", encoding="utf-8")
    os.utime(essai.cfg, ns=(1_000_000_000, 1_000_000_000))
    assert h.pre_diag(**charge_pre("write_file", args, appel="c-cfg")) is None


def test_c11_3_des_reglages_devenus_illisibles_au_transform_ne_levent_pas(essai):
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    args = {"path": str(dossier), "content": f"Échéance : {DATE}.\n"}
    assert h.pre_diag(**charge_pre("write_file", args, appel="c-cfg2")) is None
    dossier.write_text(args["content"], encoding="utf-8")
    essai.cfg.write_text("chemins: [pas, une, table\n", encoding="utf-8")
    os.utime(essai.cfg, ns=(1_000_000_000, 1_000_000_000))
    rendu = h.trans_diag(
        **charge_transform("write_file", args, _resultat(), appel="c-cfg2")
    )
    assert rendu is None or isinstance(rendu, str)


def test_c11_3_un_diagnostic_qui_leve_laisse_le_resultat_tel_quel(essai, monkeypatch):
    from empire_harnais.diagnostics import juriste

    def leve(*args, **kwargs):
        raise RuntimeError("diagnostic en panne d'essai")

    monkeypatch.setattr(juriste, "diagnostiquer", leve)
    dossier = dossier_du_juriste(essai)
    h = essai.brancher("juriste")
    rien(h.ecrire_fichier(dossier, f"Échéance : {DATE}.\n"))


def test_c11_3_le_pre_tool_call_ne_rend_jamais_de_directive(essai):
    dossier = dossier_du_juriste(essai)
    journal = essai.ecrire(essai.finances / "comptabilite.journal", JOURNAL)
    rendus = []
    for profil, fichier, contenu in (
        ("juriste", dossier, f"Échéance : {DATE}.\n"),
        ("tresorier", journal, JOURNAL + DESEQUILIBRE),
        ("poste", dossier, "x\n"),
    ):
        h = essai.brancher(profil)
        issue = h.ecrire_fichier(fichier, contenu, session=SESSION + profil)
        rendus += issue.rendus_pre
        assert issue.refus is None and issue.leve == []
    assert rendus and all(r is None for r in rendus), rendus
