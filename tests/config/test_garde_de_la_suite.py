"""La garde de la suite (`tests/conftest.py`, S1) : un test qui écrit dans un dossier réel de
l'Empire fait échouer la session, et la garde le nomme.

La preuve tourne dans une session pytest à part, lancée dans un processus neuf dont HOME est un
dossier temporaire : la garde y surveille `<HOME>/Empire/Bibliotheque` et `<HOME>/.config/empire`,
jamais les vrais dossiers. Le conftest copié est le vrai, lu tel quel.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

CONFTEST = Path(__file__).resolve().parents[1] / "conftest.py"

# Le défaut de la vague 2 rejoué : des réglages illisibles, donc le flux au chemin par défaut.
JETABLE_ECRIT_AU_FLUX = """
from pathlib import Path


def test_ecrit_au_flux_par_defaut():
    flux = Path.home() / "Empire" / "Bibliotheque" / "Flux"
    flux.mkdir(parents=True, exist_ok=True)
    with open(flux / "2026-10-28.jsonl", "a", encoding="utf-8") as f:
        f.write('{"type": "outil", "statut": "ok"}\\n')
"""

# Une modification, une suppression, une création sous ~/.config/empire, et une écriture dans
# le `.git` du vault, que la garde laisse au pilote.
JETABLE_QUATRE_GESTES = """
from pathlib import Path


def test_quatre_gestes():
    empire = Path.home() / "Empire" / "Bibliotheque"
    with open(empire / "Registres" / "problemes.md", "a", encoding="utf-8") as f:
        f.write("une fiche de plus\\n")
    (empire / "Registres" / "decisions.md").unlink()
    (empire / ".git" / "index").write_bytes(b"ignore")
    config = Path.home() / ".config" / "empire"
    config.mkdir(parents=True)
    (config / "empire.yaml").write_text("chemins: {}\\n", encoding="utf-8")
"""

# Un test qui efface sa trace : il écrit au flux réel, puis retire le fichier avant la fin.
JETABLE_EFFACE_SA_TRACE = """
from pathlib import Path


def test_ecrit_puis_efface():
    fichier = Path.home() / "Empire" / "Bibliotheque" / "Flux" / "2026-10-28.jsonl"
    fichier.write_text('{"type": "outil"}\\n', encoding="utf-8")
    fichier.unlink()
"""

# Un test sage : il n'écrit que dans son dossier temporaire.
JETABLE_SAGE = """
def test_sage(tmp_path):
    (tmp_path / "Flux.jsonl").write_text("{}\\n", encoding="utf-8")
"""


def charger_la_garde():
    """Le module de la garde, exécuté depuis son fichier (le vrai code de tests/conftest.py)."""
    spec = importlib.util.spec_from_file_location("garde_de_la_suite", CONFTEST)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lancer_session(racine: Path, jetable: str) -> subprocess.CompletedProcess:
    """Une session pytest neuve : le vrai conftest et un test jetable, HOME sous `racine`."""
    session = racine / "session"
    session.mkdir()
    (session / "conftest.py").write_text(CONFTEST.read_text(encoding="utf-8"), "utf-8")
    (session / "test_jetable.py").write_text(jetable, encoding="utf-8")
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "EMPIRE_"))
    }
    env |= {"HOME": str(racine / "maison"), "PYTHONDONTWRITEBYTECODE": "1"}
    commande = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    return subprocess.run(
        [*commande, "--rootdir", str(session), str(session)],
        cwd=session,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def vault_d_essai(maison: Path) -> Path:
    """Un vault de même forme que ~/empire/Bibliotheque : un .git, un flux, deux registres."""
    empire = maison / "Empire" / "Bibliotheque"
    for dossier in (".git", "Flux", "Registres"):
        (empire / dossier).mkdir(parents=True)
    (empire / "Flux" / "README.md").write_text("Le flux.\n", encoding="utf-8")
    for nom in ("problemes.md", "decisions.md"):
        (empire / "Registres" / nom).write_text("---\n---\n", encoding="utf-8")
    return empire


# ---------------------------------------------------------------- la preuve par une session


def test_un_test_qui_ecrit_au_flux_par_defaut_fait_echouer_la_session(tmp_path):
    empire = vault_d_essai(tmp_path / "maison")
    resultat = lancer_session(tmp_path, JETABLE_ECRIT_AU_FLUX)
    sortie = resultat.stdout + resultat.stderr
    assert resultat.returncode == 1, sortie
    assert (
        "1 passed" in sortie
    )  # le test jetable passe : c'est la garde qui fait échouer
    assert f"créé : {empire / 'Flux' / '2026-10-28.jsonl'}" in sortie
    assert "README.md" not in sortie  # ce qui n'a pas bougé n'est pas nommé


def test_modifie_supprime_et_cree_sont_nommes_le_git_est_laisse(tmp_path):
    maison = tmp_path / "maison"
    empire = vault_d_essai(maison)
    resultat = lancer_session(tmp_path, JETABLE_QUATRE_GESTES)
    sortie = resultat.stdout + resultat.stderr
    assert resultat.returncode == 1, sortie
    registres = empire / "Registres"
    config = maison / ".config" / "empire"
    assert f"modifié : {registres / 'problemes.md'} (taille 8 → 26 octets)" in sortie
    assert f"supprimé : {registres / 'decisions.md'}" in sortie
    assert f"créé : {config}/" in sortie
    assert f"créé : {config / 'empire.yaml'}" in sortie
    assert ".git" not in sortie


def test_un_fichier_cree_puis_efface_pendant_la_session_est_vu(tmp_path):
    """La date du dossier parent trahit l'entrée créée puis retirée (vague 2 bis, 21:07:40 :
    la date de `Flux/` a bougé alors que seul README.md y restait)."""
    empire = vault_d_essai(tmp_path / "maison")
    resultat = lancer_session(tmp_path, JETABLE_EFFACE_SA_TRACE)
    sortie = resultat.stdout + resultat.stderr
    assert resultat.returncode == 1, sortie
    assert (
        f"modifié : {empire / 'Flux'}/ (une entrée y a été créée ou retirée)" in sortie
    )


def test_une_session_sage_passe_sans_un_mot_de_la_garde(tmp_path):
    vault_d_essai(tmp_path / "maison")
    resultat = lancer_session(tmp_path, JETABLE_SAGE)
    sortie = resultat.stdout + resultat.stderr
    assert resultat.returncode == 0, sortie
    assert "la garde de la suite" not in sortie and "1 passed" in sortie


# ---------------------------------------------------------------- le relevé, au plus près


def test_les_dossiers_surveilles_sont_ceux_du_contrat():
    garde = charger_la_garde()
    assert garde.dossiers_surveilles(Path("/m")) == (
        Path("/m/Empire/Bibliotheque"),
        Path("/m/.config/empire"),
    )


def test_le_releve_ne_lit_aucun_contenu(tmp_path):
    """Un fichier illisible (mode 000) est relevé quand même : la garde ne l'ouvre jamais,
    elle ne prend que son nom, son type, sa taille et ses dates."""
    garde = charger_la_garde()
    empire = vault_d_essai(tmp_path)
    illisible = empire / "Registres" / "problemes.md"
    illisible.chmod(0)
    try:
        etat = garde.releve([empire])
    finally:
        illisible.chmod(0o600)
    assert etat[str(illisible)][:2] == ("fichier", 8)
    assert not any(".git" in chemin for chemin in etat)


def test_un_dossier_absent_puis_cree_est_nomme(tmp_path):
    garde = charger_la_garde()
    config = tmp_path / ".config" / "empire"
    avant = garde.releve([config])
    assert avant == {}
    config.mkdir(parents=True)
    (config / "empire.yaml").write_text("x", encoding="utf-8")
    assert garde.comparer(avant, garde.releve([config])) == [
        f"créé : {config}/",
        f"créé : {config / 'empire.yaml'}",
    ]


def test_le_dossier_parent_ne_double_pas_une_ligne_deja_nommee(tmp_path):
    """Un fichier créé fait bouger la date de son dossier : seul le fichier est nommé."""
    garde = charger_la_garde()
    empire = vault_d_essai(tmp_path)
    avant = garde.releve([empire])
    (empire / "Flux" / "2026-10-28.jsonl").write_text("{}\n", encoding="utf-8")
    assert garde.comparer(avant, garde.releve([empire])) == [
        f"créé : {empire / 'Flux' / '2026-10-28.jsonl'}"
    ]


def test_deux_releves_sans_geste_sont_egaux(tmp_path):
    garde = charger_la_garde()
    empire = vault_d_essai(tmp_path)
    assert garde.comparer(garde.releve([empire]), garde.releve([empire])) == []
