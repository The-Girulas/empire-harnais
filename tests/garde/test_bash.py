"""L'analyse des commandes Bash : ce que le crochet de Claude Code refuse ou laisse passer.

Les commandes sont jugées sur une installation factice (`hermes` de conftest) ;
rien n'est exécuté : `analyser_bash` lit le texte, `verifier` juge les cibles.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.bash import decouper, detacher_documents, substitutions
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


@pytest.fixture
def juger(hermes: Path, reglages: dict, tmp_path: Path):
    reg = construire(reglages)
    env = {"HOME": os.environ["HOME"], "H": str(hermes), "TMPDIR": "/tmp"}

    def _juger(commande: str, cwd: str | None = None):
        commande = commande.replace("@H", str(hermes))
        return verifier(analyser_bash(commande, cwd or str(tmp_path), reg, env), reg)

    return _juger


REFUS = [
    "echo x >> @H/config.yaml",
    "printf 'a' > @H/profiles/juriste/SOUL.md",
    "cd @H/profiles/juriste && echo x > SOUL.md",
    "cd @H; rm -rf profiles/chasseur/skills",
    "rm -rf @H/profiles/*/sessions",
    "rm -rf @H",
    "mv /tmp/x @H/profiles/poste/config.yaml",
    "mv @H/profiles/poste/config.yaml /tmp/x",
    "cp /tmp/x @H/profiles/juriste/",
    "cp -t @H/profiles/juriste /tmp/x",
    "ln -sf /tmp/x @H/config.yaml",
    "sed -i '' 's/a/b/' @H/profiles/poste/config.yaml",
    "sed -i.bak -e 's/a/b/' @H/config.yaml",
    "perl -pi -e 's/a/b/' @H/SOUL.md",
    "tee -a @H/profiles/chasseur/SOUL.md < /tmp/x",
    "touch @H/profiles/juriste/gateway.parked",
    "dd if=/dev/zero of=@H/kanban.db bs=1 count=1",
    "tar xzf /tmp/a.tgz -C @H/profiles/poste",
    "git -C @H/profiles/juriste init",
    "cd @H/profiles/juriste && git commit -am x",
    "sqlite3 @H/kanban.db 'delete from tasks'",
    "find @H/profiles/juriste -name '*.log' -delete",
    "find @H -name x | xargs rm",
    "D=@H/profiles/poste; rm $D/SOUL.md",
    "$H/bin/x > $H/profiles/juriste/x",
    'echo "$(rm @H/SOUL.md)"',
    "echo `touch @H/profiles/poste/x`",
    "bash -c 'echo x > @H/config.yaml'",
    "sudo -u amadeus rm @H/profiles/juriste/x",
    "env FOO=1 rm @H/profiles/juriste/x",
    "rtk proxy rm @H/profiles/juriste/x",
    "python3 -c \"open('@H/profiles/juriste/x', 'w').write('x')\"",
    "python3 - <<'EOF'\nopen('@H/config.yaml', 'w')\nEOF",
    "python3 -c \"import os; p = os.path.join(os.environ['HOME'], '.hermes')\"",
    "curl -s https://example.org -o @H/profiles/poste/x",
    "@H/hermes-agent/venv/bin/pip install requests",
    "crontab -e",
    "crontab /tmp/nouvelle",
    "crontab -r",
    "launchctl bootout gui/501/ai.hermes.gateway",
    "launchctl kickstart -k gui/501/ai.hermes.gateway",
    "cp /tmp/x.plist ~/Library/LaunchAgents/",
    "echo x > ~/Library/LaunchAgents/x.plist",
    "hermes -p juriste cron create every_1m tache",
    "hermes cron pause abc",
    "hermes kanban --board default create t --assignee poste-essai",
    "rm $INCONNUE/config.yaml",
    "echo 'x > @H/config.yaml",
    # Un chemin collé à une expression (`HOME+'/.hermes/x'`) n'est pas un chemin absolu.
    "node -e \"require('fs').writeFileSync(process.env.HOME+'/.hermes/x','')\"",
    "node -e \"require('child_process').execSync('/usr/bin/crontab /tmp/x')\"",
]


@pytest.mark.parametrize("commande", REFUS)
def test_refus(juger, commande: str):
    v = juger(commande)
    assert not v.accepte, commande
    assert v.motifs


ACCEPTES = [
    "ls -la @H",
    "cat @H/config.yaml",
    "grep -rn kanban @H/config.yaml",
    "head -5 @H/profiles/juriste/SOUL.md > /tmp/extrait.txt",
    "cp @H/kanban.db /tmp/kanban-copie.db",
    "sqlite3 -readonly @H/kanban.db 'select count(*) from tasks'",
    "sqlite3 'file:@H/kanban.db?mode=ro' 'select 1'",
    "find @H -name '*.yaml'",
    "find @H -name '*.yaml' -exec cat {} \\;",
    "git -C @H/hermes-agent log -1",
    "cd @H/hermes-agent && git status && git branch",
    "touch @H/profiles/poste-essai/gateway.parked",
    "mkdir -p @H/profiles/juriste-essai/skills",
    "cp -r @H/profiles/juriste/skills @H/profiles/juriste-essai/",
    "echo x > /tmp/y 2>&1",
    "ls missing 2>/dev/null || true",
    "crontab -l",
    "launchctl list | grep hermes",
    "launchctl print gui/501/ai.hermes.gateway",
    "@H/hermes-agent/venv/bin/python -c 'import sys; print(sys.version)'",
    "uv run --no-sync pytest tests/garde",
    "rtk git status",
    "hermes -p juriste cron list",
    "hermes -p poste-essai cron create every_1m tache --paused",
    "hermes kanban --board chantier create t --assignee poste-essai",
    "cat <<'EOF' > /tmp/note.md\nrm -rf @H\nEOF",
    "for f in a b; do echo $f; done",
    "echo '$(rm -rf /)' > /tmp/x",
    "echo 'guillemet ouvert sans zone protégée",
    "node -e \"require('fs').writeFileSync('@H/profiles/poste-essai/x','')\"",
    "node build.js --out /tmp/sortie",
]


@pytest.mark.parametrize("commande", ACCEPTES)
def test_acceptations(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


def test_l_alias_de_profil_est_reconnu(juger, tmp_path: Path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    # Contenu exact écrit par Hermes (hermes_cli/profiles.py:559).
    (bin_ / "juriste").write_text(
        '#!/bin/sh\nexec /x/.hermes/bin/hermes -p juriste "$@"\n'
    )
    (bin_ / "poste-essai").write_text(
        '#!/bin/sh\nexec /x/.hermes/bin/hermes -p poste-essai "$@"\n'
    )
    assert not juger("juriste cron rm abc").accepte
    assert juger("juriste cron list").accepte
    assert juger("poste-essai cron rm abc").accepte


def test_un_chemin_qui_ne_mene_pas_a_la_racine_reste_une_mention(tmp_path: Path):
    """Sur une racine nommée `.hermes`, comme l'installation réelle : `/.hermes/x` est la fin
    d'une expression (`HOME+'/.hermes/x'`), pas un chemin sous la racine de Hermes."""
    maison = Path(os.path.realpath(tmp_path))
    (maison / ".hermes" / "profiles" / "juriste").mkdir(parents=True)
    reg = construire(
        {
            "chemins": {"hermes": str(maison / ".hermes")},
            "garde": {"journal": str(maison / "journal.jsonl")},
        }
    )
    commande = (
        "node -e \"require('fs').writeFileSync(process.env.HOME+'/.hermes/x','')\""
    )
    v = verifier(analyser_bash(commande, str(maison), reg, {"HOME": str(maison)}), reg)
    assert [m.code for m in v.motifs] == ["mention"]
    sain = "node -e \"require('fs').writeFileSync('~/.hermes/profiles/x-essai/a','')\""
    assert verifier(
        analyser_bash(sain, str(maison), reg, {"HOME": str(maison)}), reg
    ).accepte


def test_le_motif_nomme_la_cible(juger, hermes: Path):
    v = juger("echo x >> @H/profiles/juriste/SOUL.md")
    assert v.motifs[0].code == "profil_en_service"
    assert v.motifs[0].chemin == os.path.realpath(hermes / "profiles/juriste/SOUL.md")


def test_decouper_rattache_les_documents_et_les_redirections():
    simples = decouper("cat <<'EOF' > /tmp/x\nligne\nEOF\nls")
    assert simples[0].mots == ["cat"]
    assert simples[0].redirections == [(">", "/tmp/x")]
    assert simples[0].documents == ["ligne"]
    assert simples[1].mots == ["ls"]


def test_un_heredoc_entre_guillemets_n_en_est_pas_un():
    texte, corps = detacher_documents('echo "<<X"\nrm -rf /tmp/a\nX')
    assert corps == []
    assert "rm -rf" in texte


def test_les_substitutions_hors_guillemets_simples():
    assert substitutions("echo \"$(id -u)\" '$(non)' `date`") == ["id -u", "date"]
