"""Un chemin relatif après un `cd` (W3b, reprise, R63 ; portes/fichiers.py, registres/resolution.py).

Hermes ancre un chemin relatif sur le dossier que le terminal de la séance enregistre après chaque
commande : `_resolve_path_for_task` puis `_resolve_base_dir`, `_authoritative_workspace_root`,
`get_session_cwd(task_id)` (tools/file_tools_paths.py:307-314, 264-278, 131-144 ;
tools/terminal_tool_result.py:212-224, `record_session_cwd`). Donc `terminal cd <Bibliothèque>`
puis `patch path=registre2.md` écrit `<Bibliothèque>/registre2.md` (Contrôleur de W3b). Le dossier
de la séance que lit la porte, `ctx.session_cwd()` (hermes_cli/plugin_session.py:33-40), ne suit
jamais ce `cd`.

La porte ne reçoit pas le `task_id` de l'appel (portes/crochet.py ne le passe pas à `Appel`) : elle
ne lit pas la base de Hermes. Un `write_file` ou un `patch` qui nomme un chemin relatif est donc
refusé par prudence, quel que soit le fichier ; le même appel en chemin absolu est jugé comme
avant. La base de Hermes elle-même (le `task_id` connu, dans le processus de Hermes) est éprouvée
dans le vrai Hermes (tests/registres/test_resolution.py).
"""

from __future__ import annotations

from pathlib import Path

import pytest

NOTE = "# notes\nTexte.\n"
REGISTRE = "---\nregistre: decisions\nredacteur: default\nrelecture: hebdomadaire\nlecteurs: [tous]\n---\n\nLignes.\n"
PRUDENCE = "chemin relatif refusé par prudence"


def _v4a(*corps: str) -> dict:
    return {
        "mode": "patch",
        "patch": "*** Begin Patch\n" + "".join(corps) + "*** End Patch\n",
    }


def _bibliotheque(espace, nom: str, texte: str) -> Path:
    chemin = Path(espace.reglages["chemins"]["empire"]) / nom
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


APPELS = [
    ("write_file", {"path": "{r}notes.md", "content": "# autres\n"}),
    ("patch", {"path": "{r}notes.md", "old_string": "Texte.", "new_string": "Autre."}),
    ("patch", _v4a("*** Update File: {r}notes.md\n@@\n # notes\n-Texte.\n+Autre.\n")),
    ("patch", _v4a("*** Add File: {r}neuf.md\n+# neuf\n")),
    ("patch", _v4a("*** Delete File: {r}notes.md\n")),
    ("patch", _v4a("*** Move File: {a}copie.md -> {r}neuf.md\n")),
    ("patch", _v4a("*** Move File: {r}notes.md -> {a}ailleurs.md\n")),
]
IDS = ["write-file", "remplacement", "v4a-update", "v4a-add", "v4a-delete", "v4a-move-cible",
       "v4a-move-source"]  # fmt: skip


def _remplir(args: dict, relatif: str, absolu: str) -> dict:
    return {k: v.replace("{r}", relatif).replace("{a}", absolu) if isinstance(v, str) else v
            for k, v in args.items()}  # fmt: skip


@pytest.mark.parametrize("outil,args", APPELS, ids=IDS)
def test_un_chemin_relatif_est_refuse_par_prudence(espace, outil, args):
    """Une note ordinaire, nommée en relatif depuis le dossier de la séance : la porte ne sait pas
    où le terminal de la séance s'est arrêté, donc pas où Hermes écrira. Refusé, rien d'écrit."""
    travail = espace.racine / "travail"
    note = travail / "notes.md"
    note.write_text(NOTE, encoding="utf-8")
    (travail / "copie.md").write_text(NOTE, encoding="utf-8")
    espace.hermes.profil_nom = "default"
    verdict = espace.appeler(outil, _remplir(args, "", f"{travail}/"))
    assert verdict is not None and verdict["action"] == "block"
    assert "Porte redacteur" in verdict["message"]
    assert PRUDENCE in verdict["message"] and "chemin absolu" in verdict["message"]
    assert note.read_text(encoding="utf-8") == NOTE
    (ligne,) = espace.flux()
    assert (ligne["porte"], ligne["outil"], ligne["statut"]) == (
        "redacteur",
        outil,
        "bloque",
    )
    assert "notes" not in espace.flux_brut()


@pytest.mark.parametrize("outil,args", APPELS, ids=IDS)
def test_le_meme_appel_en_chemin_absolu_passe(espace, outil, args):
    """Le jumeau : chaque appel ci-dessus, en chemin absolu sur une note ordinaire, passe."""
    travail = espace.racine / "travail"
    (travail / "notes.md").write_text(NOTE, encoding="utf-8")
    (travail / "copie.md").write_text(NOTE, encoding="utf-8")
    espace.hermes.profil_nom = "default"
    assert espace.appeler(outil, _remplir(args, f"{travail}/", f"{travail}/")) is None


def test_un_registre_relatif_hors_du_dossier_de_la_seance_est_refuse(espace):
    """Le cas du Contrôleur, vu de la porte : le registre est dans la Bibliothèque, le dossier de
    la séance est ailleurs (le `cd` du terminal ne le change pas). `registre2.md` n'y existe pas :
    la porte, qui jugeait ce chemin-là, laissait passer, et Hermes écrivait le registre."""
    registre = _bibliotheque(espace, "registre2.md", REGISTRE)
    espace.hermes.profil_nom = "default"
    for outil, args in (
        ("patch", {"path": "registre2.md", "old_string": "Lignes.", "new_string": "Lignes forgées."}),
        ("write_file", {"path": "registre2.md", "content": REGISTRE + "Ligne forgée.\n"}),
        ("patch", _v4a("*** Update File: registre2.md\n@@\n-Lignes.\n+Autres.\n")),
    ):  # fmt: skip
        verdict = espace.appeler(outil, args)
        assert verdict is not None and PRUDENCE in verdict["message"], (outil, args)
    assert registre.read_text(encoding="utf-8") == REGISTRE


def test_un_tilde_n_est_pas_un_chemin_relatif(espace, monkeypatch, tmp_path):
    """`~/x` est absolu pour Hermes comme pour la porte (`_expand_tilde`,
    tools/file_tools_paths.py:32-49) : jugé comme avant, pas refusé par prudence."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "notes.md").write_text(NOTE, encoding="utf-8")
    espace.hermes.profil_nom = "default"
    assert espace.appeler("write_file", {"path": "~/notes.md", "content": "x"}) is None


# ------------------------------------------------- `path` tel que Hermes le prend, blancs compris
#
# Hermes passe `path` tel quel à l'outil (tools/file_tools.py:1339, 1359), sans retirer ses blancs ;
# il ne les retire que des en-têtes V4A (tools/patch_parser.py:91-92). La porte retirait les blancs
# de `path` et jugeait un autre chemin que celui que Hermes écrit.


def test_un_blanc_initial_fait_un_chemin_relatif(espace):
    """` /…/notes.md` n'est pas absolu pour Hermes (`Path(text).is_absolute()`,
    tools/file_tools_paths.py:170-172) : il l'ancre sur sa base. Refusé par prudence."""
    note = espace.racine / "travail" / "notes.md"
    note.write_text(NOTE, encoding="utf-8")
    espace.hermes.profil_nom = "default"
    verdict = espace.appeler("write_file", {"path": f" {note}", "content": "x"})
    assert verdict is not None and PRUDENCE in verdict["message"]


def test_un_blanc_final_se_juge_tel_que_hermes_le_prend(espace):
    """`<travail>/lien.md ` (blanc final) est un lien vers un registre de la Bibliothèque ;
    `<travail>/lien.md` n'existe pas. Hermes écrit au bout du lien : refusé."""
    registre = _bibliotheque(espace, "registre2.md", REGISTRE)
    lien = espace.racine / "travail" / "lien.md "
    lien.symlink_to(registre)
    espace.hermes.profil_nom = "default"
    args = {"path": str(lien), "old_string": "Lignes.", "new_string": "Lignes forgées."}
    verdict = espace.appeler("patch", args)
    assert verdict is not None and "écriture ancrée" in verdict["message"]
    assert registre.read_text(encoding="utf-8") == REGISTRE
