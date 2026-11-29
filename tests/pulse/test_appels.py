"""Ce qu'un script réveille : appel pris dans une commande, citation, chaîne vers le Tableau."""

from __future__ import annotations

import pytest

from empire_harnais import config
from empire_harnais.pulse.appels import detecter, resumer
from empire_harnais.pulse.src_scripts import motif_modele

from .conftest import MACHINE

PULSE = config.defauts_modules()[0]["pulse"]["pulse"]
MOTIFS, CHAINES = PULSE["motifs_modele"], PULSE["motifs_chaines"]


def _resume(chemin):
    return resumer(detecter(chemin, MOTIFS, CHAINES))


def test_mail_watch_appelle_la_poste_et_cite_le_juriste():
    """Extrait réel : l'argv de la ligne 475 (poste), la consigne de la ligne 467 (juriste)."""
    r = _resume(MACHINE / "scripts-externes" / "mail_watch.py")
    assert r["modele"] == ["hermes -p poste chat"]
    assert r["profils"] == ["poste"]
    assert r["cites"] == ["hermes -p juriste chat"]
    assert motif_modele(MACHINE / "scripts-externes" / "mail_watch.py", MOTIFS) == (
        "hermes -p poste chat"
    )


def test_empire_digest_reveille_un_profil_variable():
    r = _resume(MACHINE / "scripts-externes" / "empire_digest.py")
    assert r["modele"] == ["hermes -p <profile> chat"]
    assert r["profils"] == ["<profile>"]
    assert r["cites"] == ["hermes -p <profil> chat"]  # la docstring


def test_orion_watcher_cree_une_carte_du_tableau():
    """Extrait réel de ~/.hermes/scripts/orion-watcher.py (ligne 24)."""
    r = _resume(MACHINE / "hermes" / "scripts" / "orion-watcher.py")
    assert r["modele"] == []
    assert r["chaines"] == ["kanban:dispatcher"]
    assert r["cartes"] == ["hermes kanban create"]


def test_le_gardien_n_appelle_rien():
    assert _resume(MACHINE / "scripts-externes" / "watchdog.sh") == {
        "modele": [], "chaines": [], "cartes": [], "profils": [], "cites": []
    }  # fmt: skip


@pytest.mark.parametrize(
    "nom, texte, modele, cites",
    [
        ("a.py", 'msg = "Pour handoff : hermes -p juriste chat -c x"', [], ["hermes -p juriste chat"]),
        ("b.py", 'os.system("hermes -p poste chat -q salut")', ["hermes -p poste chat"], []),
        ("c.py", 'subprocess.run(["bash", "-c", "hermes -p poste chat -q salut"])',
         ["hermes -p poste chat"], []),
        ("d.py", 'argv = ["hermes", "kanban", "list"]', [], []),
        ("e.sh", 'echo "utiliser hermes -p juriste chat"', [], ["hermes -p juriste chat"]),
        ("f.sh", 'hermes -p poste chat -q "$QUESTION"', ["hermes -p poste chat"], []),
        ("g.sh", 'uv run hermes -p chasseur \\\n  chat -Q', ["hermes -p chasseur chat"], []),
        ("h.js", 'fetch("http://x/v1/chat/completions")', ["chat/completions"], []),
    ],
)  # fmt: skip
def test_appel_ou_citation(tmp_path, nom, texte, modele, cites):
    f = tmp_path / nom
    f.write_text(texte + "\n", encoding="utf-8")
    r = _resume(f)
    assert (r["modele"], r["cites"]) == (modele, cites)


def test_une_carte_creee_en_shell_est_une_chaine(tmp_path):
    f = tmp_path / "carte.sh"
    f.write_text('hermes -p default kanban create "Titre" --json\n', encoding="utf-8")
    r = _resume(f)
    assert (r["chaines"], r["modele"]) == (["kanban:dispatcher"], [])
