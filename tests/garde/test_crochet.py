"""Le crochet PreToolUse de Claude Code, sur des entrées JSON de la forme documentée.

Forme de l'entrée : https://code.claude.com/docs/en/hooks (relu le 28 octobre 2026),
« Common input fields » et « PreToolUse input » ; blocage : code 2, motif sur stderr
(« Exit code 2 »). Les fichiers de `donnees/` reprennent cette forme champ pour champ.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from empire_harnais.garde.adaptateurs import CODE_BLOCAGE_CLAUDE, crochet_claude

DONNEES = Path(__file__).with_name("donnees")
HOME_FIXTURES = "/Users/exemple"


def entree(nom: str, home: str) -> str:
    """Le JSON du fichier, avec le dossier personnel de la machine de test."""
    return (DONNEES / nom).read_text().replace(HOME_FIXTURES, home)


@pytest.fixture
def maison(tmp_path: Path) -> Path:
    """Un dossier personnel factice : ~/.hermes avec ses profils, ~/empire pour le journal."""
    home = tmp_path / "maison"
    hermes = home / ".hermes"
    for nom in ("chasseur", "juriste", "poste", "juriste-essai"):
        (hermes / "profiles" / nom).mkdir(parents=True)
    (hermes / "config.yaml").write_text("kanban: {}\n")
    return Path(os.path.realpath(home))


def reglages_de(maison: Path) -> dict:
    return {
        "chemins": {"hermes": str(maison / ".hermes")},
        "garde": {
            "journal": str(maison / "Empire/garde/journal.jsonl"),
            "dossier_autorisations": str(maison / "Empire/garde/autorisations"),
            "dossier_alias": str(maison / ".local/bin"),
        },
    }


def test_bash_qui_ecrit_dans_un_profil_en_service(maison: Path):
    code, message = crochet_claude(
        entree("pretooluse_bash_refus.json", str(maison)),
        reglages_de(maison),
        {"HOME": str(maison)},
    )
    assert code == CODE_BLOCAGE_CLAUDE == 2
    assert message == (
        "Garde de l'Empire : appel refusé.\n"
        "- Écriture refusée dans un profil en service "
        f"(profil:juriste, {maison}/.hermes/profiles/juriste/SOUL.md). "
        "Il faut une relève ou une fiche C2 en cours de validité. Commande : redirection >>."
    )


def test_bash_qui_ne_fait_que_lire(maison: Path):
    texte = entree("pretooluse_bash_accepte.json", str(maison))
    assert crochet_claude(texte, reglages_de(maison), {"HOME": str(maison)}) == (0, "")


def test_write_dans_la_configuration_racine(maison: Path):
    code, message = crochet_claude(
        entree("pretooluse_write_refus.json", str(maison)), reglages_de(maison)
    )
    assert code == 2
    assert message == (
        "Garde de l'Empire : appel refusé.\n"
        f"- Écriture refusée dans la configuration racine de Hermes ({maison}/.hermes/config.yaml). "
        "Il faut une relève ou une fiche C2 en cours de validité. Commande : Write."
    )


def test_edit_dans_un_profil_d_essai(maison: Path):
    texte = entree("pretooluse_edit_accepte.json", str(maison))
    assert crochet_claude(texte, reglages_de(maison)) == (0, "")


def test_autres_outils_laisses_au_flux_normal(maison: Path):
    texte = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Read",
                        "tool_input": {"file_path": f"{maison}/.hermes/config.yaml"}})  # fmt: skip
    assert crochet_claude(texte, reglages_de(maison)) == (0, "")


def test_une_entree_illisible_est_bloquee(maison: Path):
    code, message = crochet_claude("pas du json", reglages_de(maison))
    assert code == 2
    assert "Garde en erreur" in message


def test_le_journal_ne_garde_aucun_contenu(maison: Path):
    reglages = reglages_de(maison)
    for nom in ("pretooluse_bash_refus.json", "pretooluse_bash_accepte.json",
                "pretooluse_write_refus.json", "pretooluse_edit_accepte.json"):  # fmt: skip
        crochet_claude(entree(nom, str(maison)), reglages, {"HOME": str(maison)})
    brut = (maison / "Empire/garde/journal.jsonl").read_text()
    lignes = [json.loads(ligne) for ligne in brut.splitlines()]
    assert [ligne["verdict"] for ligne in lignes] == [
        "refuse",
        "accepte",
        "refuse",
        "accepte",
    ]
    assert [m["code"] for m in lignes[0]["motifs"]] == ["profil_en_service"]
    assert lignes[0]["empreinte"].startswith("sha256:")
    for contenu in ("printf", "note", "auto_decompose", "nouveau", "head -5"):
        assert contenu not in brut


def test_le_crochet_en_vrai_processus(maison: Path):
    """`python -m empire_harnais.garde` tel que Claude Code le lance : stdin, code, stderr."""
    env = {**os.environ, "HOME": str(maison)}
    env.pop("EMPIRE_CONFIG", None)
    fini = subprocess.run(
        [sys.executable, "-m", "empire_harnais.garde"],
        input=entree("pretooluse_bash_refus.json", str(maison)),
        capture_output=True, text=True, env=env, cwd=str(maison), timeout=60,
    )  # fmt: skip
    assert fini.returncode == 2
    assert fini.stdout == ""
    assert fini.stderr.startswith(
        "Garde de l'Empire : appel refusé.\n- Écriture refusée dans un profil"
    )
    assert "profil:juriste" in fini.stderr
    journal = maison / "Empire/garde/journal.jsonl"
    assert json.loads(journal.read_text().splitlines()[-1])["verdict"] == "refuse"


def test_le_crochet_en_vrai_processus_laisse_passer_la_lecture(maison: Path):
    env = {**os.environ, "HOME": str(maison)}
    env.pop("EMPIRE_CONFIG", None)
    fini = subprocess.run(
        [sys.executable, "-m", "empire_harnais.garde"],
        input=entree("pretooluse_bash_accepte.json", str(maison)),
        capture_output=True, text=True, env=env, cwd=str(maison), timeout=60,
    )  # fmt: skip
    assert (fini.returncode, fini.stdout, fini.stderr) == (0, "", "")


def test_une_entree_de_forme_inattendue_est_bloquee(maison: Path):
    texte = json.dumps(
        {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": ["x"]}
    )
    code, message = crochet_claude(texte, reglages_de(maison))
    assert code == 2
    assert "Garde en erreur" in message


def test_le_crochet_tient_quand_config_py_est_en_panne(maison: Path, tmp_path: Path):
    """Une panne du chargeur de A1 (`config.py`) ne doit pas arrêter le garde : avec
    `onFailure: block`, elle bloquerait tout. Copie réelle du paquet, `config.py` cassé."""
    import empire_harnais

    copie = tmp_path / "copie"
    shutil.copytree(
        Path(empire_harnais.__file__).parent,
        copie / "empire_harnais",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    (copie / "empire_harnais" / "config.py").write_text(
        "raise RuntimeError('panne de config.py')\n"
    )
    env = {**os.environ, "HOME": str(maison), "PYTHONPATH": str(copie)}
    env.pop("EMPIRE_CONFIG", None)

    def lancer(nom: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", "-m", "empire_harnais.garde"],
            input=entree(nom, str(maison)), check=False,
            capture_output=True, text=True, env=env, cwd=str(maison), timeout=60,
        )  # fmt: skip

    refus = lancer("pretooluse_write_refus.json")
    assert refus.returncode == 2, refus.stderr
    assert "configuration racine" in refus.stderr
    assert (lancer("pretooluse_bash_accepte.json").returncode) == 0
    lignes = (maison / "Empire/garde/journal.jsonl").read_text().splitlines()
    assert "RuntimeError" in json.loads(lignes[0])["avertissement"]
    # `boards.production` est une clé du socle (config.py) : en panne, le repli du garde
    # protège encore `default`.
    carte = json.loads(entree("pretooluse_bash_accepte.json", str(maison)))
    carte["tool_input"]["command"] = (
        "hermes kanban --board default create essai --assignee juriste-essai"
    )
    fini = subprocess.run(
        [sys.executable, "-B", "-m", "empire_harnais.garde"],
        input=json.dumps(carte), check=False,
        capture_output=True, text=True, env=env, cwd=str(maison), timeout=60,
    )  # fmt: skip
    assert fini.returncode == 2, fini.stderr
    assert "profil d'essai" in fini.stderr
