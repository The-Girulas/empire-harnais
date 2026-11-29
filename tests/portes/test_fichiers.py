"""`write_file` et `patch` sur un registre : refusés à tout autre que son rédacteur (A10), et,
dans la Bibliothèque, à tous : un registre ou un livrable déclaré ne s'y écrit que par l'écriture
ancrée (W3, R63 ; EX-088 ; registres/ancrage.py).

Formes de Hermes v0.22.5 (tools/file_tools.py:1175-1260) : `write_file` prend `path` et
`content` ; `patch` prend `path` (mode remplacement) ou, en mode `patch`, un texte V4A dont les
en-têtes nomment les fichiers (`*** Update File:`, `*** Add File:`, `*** Delete File:`,
`*** Move File: a -> b`, tools/patch_parser.py:49-55). Un chemin relatif : Hermes l'ancre sur le
dossier du terminal de la séance, qu'un `cd` déplace, et non sur `ctx.session_cwd()` ; tant que la
porte ne lit pas cette base, elle le refuse par prudence (test_fichiers_relatifs.py). Les cas
relatifs ci-dessous restent refusés, pour cette raison et pour la leur.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.registres import ancre

REGISTRE = "---\nregistre: decisions\nredacteur: default\nrelecture: hebdomadaire\nlecteurs: [tous]\n---\n\nLignes.\n"


def _registre(espace, nom: str = "decisions.md"):
    chemin = espace.racine / "travail" / nom
    chemin.write_text(REGISTRE, encoding="utf-8")
    return chemin


def test_ecriture_d_un_registre_par_un_autre_refusee(espace):
    chemin = _registre(espace)
    verdict = espace.appeler("write_file", {"path": str(chemin), "content": "x"})
    assert verdict["action"] == "block"
    assert "Porte redacteur" in verdict["message"]
    assert "n'est pas le rédacteur déclaré « default »" in verdict["message"]
    (ligne,) = espace.flux()
    assert (ligne["porte"], ligne["outil"]) == ("redacteur", "write_file")


def test_ecriture_par_le_redacteur_permise(espace):
    chemin = _registre(espace)
    espace.hermes.profil_nom = "default"
    assert espace.appeler("write_file", {"path": str(chemin), "content": "x"}) is None


def test_fichier_ordinaire_permis(espace):
    chemin = espace.racine / "travail" / "notes.md"
    chemin.write_text("# notes\n", encoding="utf-8")
    assert espace.appeler("write_file", {"path": str(chemin), "content": "x"}) is None


def test_patch_en_remplacement_avec_chemin_relatif(espace):
    _registre(espace)
    args = {"path": "decisions.md", "old_string": "Lignes.", "new_string": "Autres."}
    assert espace.appeler("patch", args)["action"] == "block"


def test_patch_v4a_lit_chaque_fichier_nomme(espace):
    _registre(espace)
    texte = (
        "*** Begin Patch\n*** Update File: notes.md\n@@ x @@\n-a\n+b\n"
        "*** Move File: brouillon.md -> decisions.md\n*** End Patch\n"
    )
    verdict = espace.appeler("patch", {"mode": "patch", "patch": texte})
    assert verdict["action"] == "block"


# ------------------------------------------------- l'écriture ancrée (W3, R63 ; EX-088)


def _bibliotheque(espace, nom: str = "Registres/decisions.md", texte: str = REGISTRE):
    chemin = Path(espace.reglages["chemins"]["empire"]) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def test_write_file_sur_un_registre_perime_refuse_puis_l_ecriture_ancree_passe(espace):
    """Le test de sortie de W3 : `default` lit le registre, un autre écrit, `default` écrit par
    write_file sur sa version périmée. Refusé. L'écriture ancrée refuse aussi la version lue,
    puis passe sur la version relue."""
    chemin = _bibliotheque(espace)
    espace.hermes.profil_nom = "default"
    _, lue = ancre.lire(chemin)
    ancre.ecrire(chemin, REGISTRE + "Ligne d'une autre séance.\n", lue, "default",
                 reglages=espace.reglages)  # fmt: skip
    verdict = espace.appeler(
        "write_file", {"path": str(chemin), "content": REGISTRE + "Ma ligne.\n"}
    )
    assert verdict["action"] == "block"
    assert "Porte redacteur" in verdict["message"]
    assert "écriture ancrée" in verdict["message"]
    assert "Ligne d'une autre séance." in chemin.read_text(encoding="utf-8")
    with pytest.raises(ancre.VersionPerimee):
        ancre.ecrire(chemin, REGISTRE + "Ma ligne.\n", lue, "default",
                     reglages=espace.reglages)  # fmt: skip
    contenu, relue = ancre.lire(chemin)
    ecrit = ancre.ecrire(chemin, contenu + "Ma ligne.\n", relue, "default",
                         reglages=espace.reglages)  # fmt: skip
    assert ecrit.change and chemin.read_text(encoding="utf-8").endswith("Ma ligne.\n")


@pytest.mark.parametrize(
    "args",
    [
        {"path": "{c}", "old_string": "Lignes.", "new_string": "Autres."},
        {
            "mode": "patch",
            "patch": "*** Begin Patch\n*** Update File: {c}\n@@\n-Lignes.\n+Autres.\n*** End Patch\n",
        },
        {
            "mode": "patch",
            "patch": "*** Begin Patch\n*** Delete File: {c}\n*** End Patch\n",
        },
    ],
    ids=["remplacement", "v4a-update", "v4a-delete"],
)
def test_patch_du_redacteur_sur_un_registre_de_la_bibliotheque_refuse(espace, args):
    chemin = _bibliotheque(espace)
    espace.hermes.profil_nom = "default"
    args = {k: v.replace("{c}", str(chemin)) for k, v in args.items()}
    assert "écriture ancrée" in espace.appeler("patch", args)["message"]


def test_creer_un_registre_par_write_file_est_refuse(espace):
    espace.hermes.profil_nom = "default"
    neuf = Path(espace.reglages["chemins"]["empire"]) / "Registres" / "neuf.md"
    verdict = espace.appeler("write_file", {"path": str(neuf), "content": REGISTRE})
    assert "--nouveau" in verdict["message"]


def test_v4a_qui_ajoute_un_registre_a_la_bibliotheque_est_refuse(espace):
    espace.hermes.profil_nom = "default"
    neuf = Path(espace.reglages["chemins"]["empire"]) / "Registres" / "neuf.md"
    ajout = "".join(f"+{ligne}\n" for ligne in REGISTRE.splitlines())
    texte = f"*** Begin Patch\n*** Add File: {neuf}\n{ajout}*** End Patch\n"
    assert (
        "--nouveau"
        in espace.appeler("patch", {"mode": "patch", "patch": texte})["message"]
    )


def test_v4a_qui_deplace_une_copie_dans_la_bibliotheque_est_refuse(espace):
    espace.hermes.profil_nom = "default"
    copie = _registre(espace, "copie.md")
    cible = Path(espace.reglages["chemins"]["empire"]) / "Registres" / "decisions.md"
    texte = f"*** Begin Patch\n*** Move File: {copie} -> {cible}\n*** End Patch\n"
    assert (
        "--nouveau"
        in espace.appeler("patch", {"mode": "patch", "patch": texte})["message"]
    )


def test_une_note_de_la_bibliotheque_et_une_copie_de_travail_s_ecrivent(espace):
    espace.hermes.profil_nom = "default"
    note = _bibliotheque(espace, "notes.md", "# notes\n")
    assert (
        espace.appeler("write_file", {"path": str(note), "content": "# autres\n"})
        is None
    )
    copie = _registre(espace, "copie.md")
    args = {"path": str(copie), "content": REGISTRE + "Ma ligne.\n"}
    assert espace.appeler("write_file", args) is None


# ------------------------------------------------- un en-tête posé par patch (reprise de W3, R63)

ENTETE = "---\nredacteur: default\n---\n"
NOTE = "# notes\nTexte.\n"


def _patch_v4a(*corps: str) -> dict:
    return {
        "mode": "patch",
        "patch": "*** Begin Patch\n" + "".join(corps) + "*** End Patch\n",
    }


def test_patch_en_remplacement_qui_declare_une_note_est_refuse(espace):
    note = _bibliotheque(espace, "notes.md", NOTE)
    espace.hermes.profil_nom = "default"
    args = {
        "path": str(note),
        "old_string": "# notes\n",
        "new_string": ENTETE + "# notes\n",
    }
    assert "--nouveau" in espace.appeler("patch", args)["message"]
    assert note.read_text(encoding="utf-8") == NOTE


def test_v4a_update_qui_declare_une_note_est_refuse(espace):
    note = _bibliotheque(espace, "notes.md", NOTE)
    espace.hermes.profil_nom = "default"
    texte = _patch_v4a(
        f"*** Update File: {note}\n@@\n-# notes\n+---\n+redacteur: default\n+---\n+# notes\n Texte.\n"
    )
    assert "--nouveau" in espace.appeler("patch", texte)["message"]


def test_une_cle_ajoutee_a_un_en_tete_existant_est_refusee(espace):
    note = _bibliotheque(espace, "notes.md", "---\ntitre: x\n---\n# notes\n")
    espace.hermes.profil_nom = "default"
    args = {
        "path": str(note),
        "old_string": "titre: x\n",
        "new_string": "titre: x\nredacteur: default\n",
    }
    assert "--nouveau" in espace.appeler("patch", args)["message"]


def test_un_remplacement_approche_qui_porte_un_en_tete_est_refuse_par_prudence(espace):
    """Hermes trouve aussi un old_string approché (9 stratégies, tools/file_tools.py:1203) : le
    contenu neuf ne se calcule pas ; un ajout qui porte une clé d'en-tête est refusé."""
    note = _bibliotheque(espace, "notes.md", NOTE)
    espace.hermes.profil_nom = "default"
    args = {
        "path": str(note),
        "old_string": "#  notes",
        "new_string": ENTETE + "# notes",
    }
    message = espace.appeler("patch", args)["message"]
    assert "prudence" in message and "écriture ancrée" in message


def test_v4a_qui_ajoute_puis_deplace_dans_la_bibliotheque_est_refuse(espace):
    espace.hermes.profil_nom = "default"
    cible = Path(espace.reglages["chemins"]["empire"]) / "Registres" / "neuf.md"
    ajout = "".join(f"+{ligne}\n" for ligne in REGISTRE.splitlines())
    texte = _patch_v4a(
        f"*** Add File: brouillon.md\n{ajout}",
        f"*** Move File: brouillon.md -> {cible}\n",
    )
    assert "--nouveau" in espace.appeler("patch", texte)["message"]


def test_un_patch_ordinaire_d_une_note_passe(espace):
    note = _bibliotheque(espace, "notes.md", NOTE)
    espace.hermes.profil_nom = "default"
    args = {"path": str(note), "old_string": "Texte.", "new_string": "Autre texte."}
    assert espace.appeler("patch", args) is None
    texte = _patch_v4a(
        f"*** Update File: {note}\n@@\n # notes\n-Texte.\n+Autre texte.\n"
    )
    assert espace.appeler("patch", texte) is None
    approche = {"path": str(note), "old_string": "#  notes", "new_string": "# Notes"}
    assert espace.appeler("patch", approche) is None


def test_le_refus_de_l_ancre_va_au_flux_sans_chemin(espace):
    chemin = _bibliotheque(espace)
    espace.hermes.profil_nom = "default"
    espace.appeler("write_file", {"path": str(chemin), "content": "x"})
    (ligne,) = espace.flux()
    assert (ligne["porte"], ligne["outil"]) == ("redacteur", "write_file")
    assert "decisions" not in espace.flux_brut()


def test_dans_un_worker_la_porte_s_inscrit_sur_sa_carte(worker):
    from . import kanban_hermes as kh

    chemin = _registre(worker)
    worker.appeler("write_file", {"path": str(chemin), "content": "x"})
    ((_, texte),) = kh.commentaires(worker.db, "t_w1")
    assert texte.startswith("Porte redacteur : write_file refusé")


# ------------------------------------------------- le chemin tel que Hermes le résout (W3b, R63)
#
# Hermes résout le chemin d'un outil de fichiers par Path.resolve() (tools/file_tools_paths.py:
# 157-173) : liens et `..` résolus avant le noyau ; `<Bibliothèque>/absent/../decisions.md` écrit
# donc decisions.md, même si `absent` n'existe pas. Le noyau, lui, refuse d'ouvrir ce chemin brut
# (FileNotFoundError) : la porte ne lisait rien et laissait passer (second Contrôleur de W3).
# Delete et Move visent l'entrée elle-même : dossier résolu, dernier nom gardé (317-324).


def _detour(espace, nom: str = "Registres/decisions.md") -> str:
    racine = espace.reglages["chemins"]["empire"]
    return f"{racine}/absent/../{nom}"


@pytest.mark.parametrize(
    "args",
    [
        {"path": "{c}", "old_string": "Lignes.", "new_string": "Lignes forgées."},
        {"path": "{c}", "content": REGISTRE + "Ligne forgée.\n"},
        {
            "mode": "patch",
            "patch": "*** Begin Patch\n*** Update File: {c}\n@@\n-Lignes.\n+Autres.\n*** End Patch\n",
        },
        {
            "mode": "patch",
            "patch": "*** Begin Patch\n*** Delete File: {c}\n*** End Patch\n",
        },
        {
            "mode": "patch",
            "patch": "*** Begin Patch\n*** Move File: {c} -> ailleurs.md\n*** End Patch\n",
        },
    ],
    ids=[
        "patch-remplacement",
        "write-file",
        "v4a-update",
        "v4a-delete",
        "v4a-move-sortant",
    ],
)
def test_un_registre_nomme_par_un_detour_est_refuse(espace, args):
    chemin = _bibliotheque(espace)
    espace.hermes.profil_nom = "default"
    outil = "write_file" if "content" in args else "patch"
    args = {k: v.replace("{c}", _detour(espace)) for k, v in args.items()}
    verdict = espace.appeler(outil, args)
    assert verdict is not None and "écriture ancrée" in verdict["message"], args
    assert str(chemin) in verdict["message"]  # le chemin résolu, celui que Hermes écrit
    assert chemin.read_text(encoding="utf-8") == REGISTRE


def test_un_detour_relatif_depuis_le_dossier_de_la_seance_est_refuse(espace):
    _bibliotheque(espace)
    espace.hermes.profil_nom = "default"
    args = {"path": "absent/../../Empire/Registres/decisions.md", "old_string": "Lignes.",
            "new_string": "Autres."}  # fmt: skip
    assert "écriture ancrée" in espace.appeler("patch", args)["message"]


def test_un_deplacement_vers_un_detour_de_la_bibliotheque_est_refuse(espace):
    espace.hermes.profil_nom = "default"
    copie = _registre(espace, "copie.md")
    cible = _detour(espace, "Registres/neuf.md")
    texte = f"*** Begin Patch\n*** Move File: {copie} -> {cible}\n*** End Patch\n"
    assert (
        "--nouveau"
        in espace.appeler("patch", {"mode": "patch", "patch": texte})["message"]
    )


def test_le_redacteur_d_un_registre_nomme_par_un_detour_est_controle(espace):
    """A10 sur le chemin résolu : un registre hors de la Bibliothèque, nommé par un détour, ne
    s'écrit toujours que par son rédacteur."""
    _registre(espace)
    detour = str(espace.racine / "travail" / "absent" / ".." / "decisions.md")
    verdict = espace.appeler("write_file", {"path": detour, "content": "x"})
    assert verdict is not None
    assert "n'est pas le rédacteur déclaré « default »" in verdict["message"]


def test_un_deplacement_sur_un_lien_mort_de_la_bibliotheque_est_refuse(
    espace, tmp_path
):
    """Move vise l'entrée (tools/file_tools.py:171-174, entry=True) : un lien mort de la
    Bibliothèque vers dehors est remplacé par le fichier déplacé, qui naît dans la Bibliothèque.
    Jugé sur l'entrée, pas sur la cible du lien."""
    espace.hermes.profil_nom = "default"
    copie = _registre(espace, "copie.md")
    lien = Path(espace.reglages["chemins"]["empire"]) / "Registres" / "lien.md"
    lien.parent.mkdir(parents=True, exist_ok=True)
    lien.symlink_to(tmp_path / "dehors" / "absent.md")
    texte = f"*** Begin Patch\n*** Move File: {copie} -> {lien}\n*** End Patch\n"
    assert (
        "--nouveau"
        in espace.appeler("patch", {"mode": "patch", "patch": texte})["message"]
    )


def test_une_note_nommee_par_un_detour_s_ecrit(espace):
    note = _bibliotheque(espace, "notes.md", NOTE)
    espace.hermes.profil_nom = "default"
    args = {
        "path": _detour(espace, "notes.md"),
        "old_string": "Texte.",
        "new_string": "Autre.",
    }
    assert espace.appeler("patch", args) is None
    assert note.read_text(encoding="utf-8") == NOTE
