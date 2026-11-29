"""Le chemin tel que Hermes le résout (W3b, R63 ; registres/resolution.py).

Le second Contrôleur de W3 a forgé un registre par le vrai `patch` sur
`<Bibliothèque>/absent/../decisions.md` : Hermes résout le chemin (Path.resolve,
tools/file_tools_paths.py:157-173), la porte lisait le chemin brut, que le noyau n'ouvre pas.

Deux essais :
- unitaire : les formes (plein, entrée) sur un vrai arbre, liens et dossiers absents compris ;
- dans le vrai Hermes : les mêmes chemins résolus par les fonctions mêmes que write_file et
  patch appellent (`_resolve_path_for_task`, `_resolve_entry_for_task`), dans l'interpréteur de
  la passerelle, sous sandbox-exec ; le harnais doit rendre exactement les mêmes chemins.

Le `cd` du terminal (reprise de W3b) : Hermes ancre un chemin relatif sur le dossier que le
terminal de la séance enregistre (tools/file_tools_paths.py:264-278, 131-144 ;
tools/terminal_tool_result.py:212-224), que la porte ne voit pas. `Resolveur` lit cette base par
les fonctions mêmes de Hermes quand il connaît le task_id de l'appel et tourne dans le processus
de Hermes ; sinon il ne la lit pas, et la porte refuse le chemin relatif par prudence.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from installation.copie_reduite import SOCLE, copier_harnais_reduit

from empire_harnais.registres import resolution

ICI = Path(__file__).resolve().parent
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
# Les dossiers du bac de la règle 11 corrigée ([source privée], vague 4 bis).
INTERDITS = (
    ".hermes",
    "Carnet",
    "Empire",
    "Projets",
    ".config/empire",
    ".local",
    "Library/LaunchAgents",
)


def _interprete() -> Path | None:
    """L'interpréteur de la passerelle : l'environnement le plus récent sous ~/.hermes/installs."""
    surcharge = os.environ.get("EMPIRE_HERMES_PYTHON")
    if surcharge:
        return Path(surcharge)
    envs = sorted((MAISON / ".hermes" / "installs").glob("*/environments/*/"),
                  key=lambda d: d.stat().st_mtime, reverse=True)  # fmt: skip
    return next(
        (e / "venv/bin/python" for e in envs if (e / "venv/bin/python").is_file()), None
    )


@pytest.fixture
def arbre(tmp_path) -> dict[str, Path]:
    """Une Bibliothèque avec un registre, un lien qui en sort (mort), un lien qui y entre."""
    bib, travail, dehors = (
        tmp_path / "Empire",
        tmp_path / "travail",
        tmp_path / "dehors",
    )
    (bib / "Registres").mkdir(parents=True)
    travail.mkdir()
    dehors.mkdir()
    registre = bib / "Registres" / "decisions.md"
    registre.write_text("---\nredacteur: default\n---\n", encoding="utf-8")
    (bib / "Registres" / "sortant.md").symlink_to(dehors / "absent.md")
    (travail / "entrant.md").symlink_to(registre)
    return {"bib": bib, "travail": travail, "registre": registre}


def _chemins(a: dict[str, Path]) -> list[str]:
    bib, travail = a["bib"], a["travail"]
    return [
        f"{bib}/absent/../Registres/decisions.md",
        f"{bib}/Registres/decisions.md/../decisions.md",
        f"{bib}/./Registres/./decisions.md",
        f"{bib}/Registres/sortant.md",
        f"{travail}/entrant.md",
        f"{travail}/absent/../../Empire/Registres/decisions.md",
        f"{bib}/Registres/",
        f"{bib}/Registres/.",
        f"{bib}/Registres/..",
    ]


def test_un_detour_par_un_dossier_absent_mene_au_registre(arbre):
    detour = f"{arbre['bib']}/absent/../Registres/decisions.md"
    assert resolution.plein(detour) == arbre["registre"]
    assert resolution.entree(detour) == arbre["registre"]
    assert resolution.formes(detour) == (arbre["registre"],)


def test_un_lien_en_dernier_nom_a_deux_formes(arbre):
    sortant = arbre["bib"] / "Registres" / "sortant.md"
    plein, entree = resolution.formes(sortant)
    assert plein.name == "absent.md" and entree == sortant
    assert resolution.plein(arbre["travail"] / "entrant.md") == arbre["registre"]


def test_un_chemin_relatif_part_du_dossier_courant(arbre, monkeypatch):
    monkeypatch.chdir(arbre["travail"])
    assert (
        resolution.plein("absent/../../Empire/Registres/decisions.md")
        == arbre["registre"]
    )


@pytest.mark.skipif(
    _interprete() is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)
def test_le_harnais_resout_comme_hermes(arbre, tmp_path):
    chemins = _chemins(arbre)
    profil = "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{(MAISON / d).resolve()}"))'
        for d in INTERDITS
        if (MAISON / d).exists()
    )
    (tmp_path / "home").mkdir()
    env = {"HOME": str(MAISON), "PATH": "/usr/bin:/bin", "HERMES_HOME": str(tmp_path / "home"),
           "XDG_STATE_HOME": str(tmp_path / "etat"), "HERMES_DISABLE_LAZY_INSTALLS": "1"}  # fmt: skip
    commande = [str(BAC_A_SABLE), "-p", profil, str(_interprete()), "-I", "-B",
                str(ICI / "resolution_reelle.py"), str(RACINE_HERMES), json.dumps(chemins)]  # fmt: skip
    fait = subprocess.run(
        commande, env=env, cwd=tmp_path, capture_output=True, text=True, timeout=120
    )
    assert fait.returncode == 0, fait.stderr[-3000:]
    hermes = json.loads(fait.stdout.strip().splitlines()[-1])
    harnais = {
        c: [str(resolution.plein(c)), str(resolution.entree(c))] for c in chemins
    }
    assert harnais == hermes
    assert hermes[chemins[0]][0] == str(arbre["registre"])  # le détour du Contrôleur


# ------------------------------------------------- la base de Hermes (reprise de W3b, le `cd`)


def test_hors_de_hermes_un_chemin_relatif_n_est_pas_lisible(arbre):
    """Ce processus n'a pas chargé les outils de fichiers de Hermes : la base où Hermes ancrera
    un chemin relatif (le dossier du terminal de la séance) ne se lit pas, task_id ou non."""
    assert "tools.file_tools_paths" not in sys.modules
    for tache in ("w3b", "", None):
        base = resolution.Resolveur(task_id=tache, dossier=str(arbre["travail"]))
        assert base.lisible("decisions.md") is False
        assert base.lisible("absent/../../Empire/Registres/decisions.md") is False
        assert base.lisible(str(arbre["registre"])) is True
        assert base.lisible("~/x.md") is True


def test_un_chemin_absolu_garde_ses_formes(arbre):
    """Un chemin absolu se juge comme avant : plein et entrée, liens et `..` résolus."""
    base = resolution.Resolveur(task_id="w3b", dossier=str(arbre["travail"]))
    sortant = arbre["bib"] / "Registres" / "sortant.md"
    assert base.formes(str(sortant)) == resolution.formes(sortant)
    detour = f"{arbre['bib']}/absent/../Registres/decisions.md"
    assert base.plein(detour) == base.entree(detour) == arbre["registre"]


def test_le_repli_d_un_chemin_relatif_est_le_dossier_de_la_seance(arbre):
    """Illisible, un chemin relatif garde le jugement d'avant, depuis le dossier de la séance
    (la porte refuse en plus par prudence) : le doute ne fait sortir aucun chemin."""
    base = resolution.Resolveur(task_id=None, dossier=str(arbre["travail"]))
    assert base.plein("absent/../../Empire/Registres/decisions.md") == arbre["registre"]
    assert base.plein("entrant.md") == arbre["registre"]


def _bac() -> str:
    return "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{(MAISON / d).resolve()}"))'
        for d in INTERDITS
        if (MAISON / d).exists()
    )


def _harnais_et_plugin(racine: Path) -> dict[str, str]:
    """Un HERMES_HOME temporaire, le plugin `empire` activé, une copie réduite du harnais."""
    depot = ICI.parents[1]
    src = racine / "harnais" / "src" / "empire_harnais"
    # Ces modules et ce qu'ils importent, de proche en proche (HR) : `decision` par les règles
    # du patron, `evaluateur` par les crochets du flux, `lecons` par l'ancre des registres.
    copier_harnais_reduit(src, (*SOCLE, "schema", "patron", "garde", "registres", "flux",
                                "portes", "irreversible", "observateur", "releve"))  # fmt: skip
    home = racine / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(depot / "plugins" / "empire", home / "plugins" / "empire",
                    ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
    # L'essai tourne dans `default`, le profil orchestrateur du socle. Depuis C2 (895d589 ;
    # [source privée], section 5 de la campagne), le crochet d'écriture n'y laisse
    # passer `write_file` et `patch` que sous `irreversible.zone_ecriture` : la Bibliothèque de
    # l'essai y entre, pour que la note en chemin absolu y passe, comme le veut l'essai.
    empire = {"chemins": {"empire": str(racine / "Empire"), "hermes": str(home),
                          "personnel": str(racine / "Prive"),
                          "banc_cache": str(racine / "Banc-secret")},
              "garde": {"journal": str(racine / "garde.jsonl"), "profils_en_service": ["default"],
                        "dossier_autorisations": str(racine / "autorisations"),
                        "dossier_alias": str(racine / "bin")},
              "irreversible": {"classes_instance": [],
                               "zone_ecriture": [str(racine / "Empire")]}}  # fmt: skip
    (racine / "empire.yaml").write_text(yaml.safe_dump(empire), encoding="utf-8")
    reglages = {
        "harnais_src": str(src.parent),
        "empire_config": str(racine / "empire.yaml"),
    }
    config = {"plugins": {"enabled": ["empire"], "entries": {"empire": {"settings": reglages}}},
              "updates": {"check": False}, "kanban": {"auto_decompose": False}}  # fmt: skip
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return {"HOME": str(MAISON), "PATH": "/usr/bin:/bin", "HERMES_HOME": str(home),
            "HERMES_KANBAN_HOME": str(home), "XDG_STATE_HOME": str(racine / "etat"),
            "HERMES_DISABLE_LAZY_INSTALLS": "1", "PYTHONDONTWRITEBYTECODE": "1"}  # fmt: skip


@pytest.mark.skipif(
    _interprete() is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)
def test_un_patch_relatif_apres_un_cd_est_refuse_dans_le_vrai_hermes(tmp_path):
    """Le cas du Contrôleur : `terminal cd <Bibliothèque>` puis `patch path=registre2.md`, même
    task_id. Le rouge par le code de Hermes seul (patch_tool écrit le registre) ; devant le
    plugin, refusé, empreinte inchangée ; une note en chemin absolu passe."""
    bib, travail = tmp_path / "Empire", tmp_path / "travail"
    bib.mkdir()
    travail.mkdir()
    registre = "---\nregistre: decisions\nredacteur: default\n---\n\nLignes.\n"
    for nom in ("registre2.md", "registre-rouge.md"):
        (bib / nom).write_text(registre, encoding="utf-8")
    (bib / "note.md").write_text("# notes\nTexte.\n", encoding="utf-8")
    env = _harnais_et_plugin(tmp_path)
    commande = [str(BAC_A_SABLE), "-p", _bac(), str(_interprete()), "-I", "-B",
                str(ICI / "cd_reelle.py"), str(RACINE_HERMES), str(bib), str(travail)]  # fmt: skip
    fait = subprocess.run(commande, env=env, cwd=travail, capture_output=True, text=True,
                          timeout=180)  # fmt: skip
    assert fait.returncode == 0, fait.stderr[-3000:]
    r = json.loads(fait.stdout.strip().splitlines()[-1])
    (plugin,) = r["plugins"]
    assert plugin["enabled"] and plugin["error"] is None
    trou = r["trou"]  # le code de Hermes seul : le registre est écrit
    assert trou["patch"].get("success") is True
    assert trou["empreintes"][0] != trou["empreintes"][1]
    porte = r["porte"]
    base = porte["base"]
    assert Path(base["terminal"]).resolve() == bib.resolve()
    assert Path(base["hermes"]) == bib.resolve() / "registre2.md"
    assert (
        Path(base["processus"]).resolve() == travail.resolve()
    )  # ce que la porte lisait
    for outil in ("patch", "write_file"):
        rendu = porte[outil]
        assert isinstance(rendu, dict) and "Porte redacteur" in rendu.get(
            "error", ""
        ), (outil, rendu.get("success"), porte["empreintes"])
        assert "chemin relatif refusé par prudence" in rendu["error"], outil
    assert porte["empreintes"][0] == porte["empreintes"][1]
    assert (
        porte["note_absolue"].get("success") is True and "Autre." in porte["note_apres"]
    )
    lue = r["base_lue"]  # la base de Hermes lue par le harnais, task_id connu
    assert lue["lisible"] is True and lue["plein"] == lue["hermes"]
    assert any("écriture ancrée" in m for m in lue["registre"]), lue["registre"]
    assert not any("prudence" in m for m in lue["registre"])
    assert lue["note"] == [] and lue["sans_cd"] == []
    assert lue["hote_lisible"] is False
