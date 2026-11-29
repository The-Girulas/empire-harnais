"""La nature d'un chemin (secret, base, journal, session, mémoire), indépendante des règles git."""

from __future__ import annotations

import pytest

from empire_harnais import config
from empire_harnais.depot import sensibles

from .conftest import FORME


@pytest.mark.parametrize(
    ("chemin", "attendu"),
    [
        (".env", "secret"),
        ("profiles/poste/.env.bak-20261016T170203Z", "secret"),
        ("profiles/poste/home/.gitconfig", "secret"),        # /home : racine du profil
        ("skills/home/SKILL.md", None),                      # un skill nommé home
        ("skills/a/.config/gh/hosts.yml", "secret"),         # .config/gh : à toute profondeur
        ("skills/a/config/gh/x", None),
        ("profiles/poste/platforms/pairing/x.json", "secret"),
        ("client_secret_1-a.apps.googleusercontent.com.json", "secret"),
        ("skills/a/scripts/git-credential-token.py", None),
        ("skills/a/references/oauth-setup.md", None),
        ("cron/executions.db", "base"),
        ("profiles/juriste/state.db.retired-wal-20261021-184453-82001/state.db-wal", "base"),
        ("scripts/veille.log", "journal"),
        ("cost-log.jsonl", "journal"),
        ("profiles/poste/sessions/request_dump_1.json", "session"),
        ("profiles/poste/plans/p.md", "session"),
        ("skills/a/plans/p.md", None),
        ("memories/MEMORY.md", "memoire"),
        ("profiles/chasseur/mnemosyne/config.yaml", "memoire"),
        ("plugins/mnemosyne/plugin.yaml", None),             # le code du plugin, pas sa mémoire
        ("skills/demo/SKILL.md", None),
        ("config.yaml", None),
    ],
)  # fmt: skip
def test_la_nature_d_un_chemin(chemin, attendu, reglages):
    assert sensibles.nature(chemin, reglages) == attendu


def test_la_casse_est_ignoree(reglages):
    assert sensibles.nature("skills/a/.ENV", reglages) == "secret"
    assert sensibles.nature("Memories/x", reglages) == "memoire"


def test_la_forme_de_l_essai_a_la_nature_annoncee(reglages):
    for chemin, nature in FORME.items():
        if nature:
            assert sensibles.nature(chemin, reglages) == nature, chemin
        else:
            assert sensibles.nature(chemin, reglages) is None, chemin


def test_les_motifs_se_reglent_dans_empire_yaml(reglages):
    autres = config.fusionner(
        reglages, {"depot": {"sensibles": {"journal": ["*.trace"]}}}
    )
    assert sensibles.nature("scripts/x.trace", autres) == "journal"
    assert sensibles.nature("scripts/x.log", autres) is None
