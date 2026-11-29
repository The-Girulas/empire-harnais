"""Les faux positifs du garde relevés le 29 octobre (W4), et leurs jumeaux d'écriture.

Sources : `[source privée]` (champ `refus_du_garde`) et `[source privée]`
(entrées du 29 octobre sur le garde). Chaque lecture qui était refusée est acceptée ; chaque
jumeau qui écrit dans une zone protégée reste refusé. Rien n'est exécuté : `analyser_bash`
lit le texte, `verifier` juge les cibles, sur une installation factice (`hermes` de conftest).

Marques : `@H` la racine de Hermes factice, `@T` un dossier qui contient le dossier des
autorisations (comme `~/empire` contient `~/empire/garde/autorisations`).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


@pytest.fixture
def juger(hermes: Path, reglages: dict, tmp_path: Path, autorisations: Path):
    reg = construire(reglages)
    env = {"HOME": os.environ["HOME"], "TMPDIR": "/tmp", "PATH": "/usr/bin:/bin"}

    def _juger(commande: str, cwd: str | None = None):
        commande = commande.replace("@H", str(hermes)).replace("@T", str(tmp_path))
        return verifier(analyser_bash(commande, cwd or "/tmp", reg, env), reg)

    return _juger


# Un heredoc entre guillemets est de la donnée : ses accents graves ne sont pas des commandes.
HEREDOC_ACCEPTES = [
    "cat > /tmp/note.md <<'EOF'\nLe garde lit `hermes kanban complete` et `rm -rf @H`.\nEOF",
    'cat >> /tmp/note.md <<"EOF"\nvoir `crontab -e` et $(touch @H/config.yaml)\nEOF',
    "cat <<'EOF' > /tmp/n.md\nil n'a pas `rm -rf @H/profiles/juriste`\nEOF\nls /tmp",
    # Un script donné à un shell par un heredoc se lit comme un script : ici, des lectures.
    "bash <<'EOF'\nls @H\ncat @H/config.yaml | head -3\nEOF",
]
HEREDOC_REFUS = [
    # Sans guillemets, Bash exécute les substitutions du corps.
    "cat > /tmp/note.md <<EOF\nvoir `hermes kanban complete`\nEOF",
    "cat > /tmp/note.md <<EOF\nvoir $(rm -rf @H/profiles/juriste)\nEOF",
    # Dans un corps sans guillemets, l'apostrophe est une lettre : la substitution s'exécute.
    "cat > /tmp/note.md <<EOF\nil n'a pas $(touch @H/config.yaml) vu\nEOF",
    "cat >> @H/config.yaml <<'EOF'\nkanban: {}\nEOF",
    "bash <<'EOF'\necho x > @H/config.yaml\nEOF",
    "sh <<'EOF'\ncd @H/profiles/juriste && rm SOUL.md\nEOF",
    # Un shell qui lit son script sur l'entrée standard, au bout d'un tuyau.
    "cat <<'EOF' | bash\nrm -rf @H/profiles/juriste\nEOF",
    "echo 'rm -rf @H/profiles/juriste' | sh",
    "printf 'echo x > %s\\n' @H/config.yaml | bash -s",
    # Une substitution entre guillemets doubles s'exécute, même entourée d'apostrophes.
    "echo \"'$(touch @H/config.yaml)'\"",
    'echo "l\'arbre `rm -rf @H/profiles/poste`"',
    # Reprise de W4. Le délimiteur est le mot entier, guillemets retirés (Bash 3.2 et 5.3,
    # zsh 5.9, essai du 29 octobre) : `E'O'F` vaut EOF, `EOF"x"` vaut EOFx. La suite s'exécute.
    "cat <<E'O'F\nx\nEOF\nrm @H/config.yaml",
    'cat <<EOF"x"\nx\nEOFx\nrm @H/config.yaml',
    # Voies voisines : une barre oblique inverse en fin de ligne d'un corps littéral n'y joint
    # rien ; `\` puis saut de ligne joint le délimiteur ; `<<` dans un commentaire n'ouvre rien ;
    # le corps commence après la ligne logique (chaîne sur deux lignes).
    "cat <<'EOF'\nabc\\\nEOF\nrm @H/config.yaml",
    "cat <<EO\\\nF\ncorps\nEOF\nrm @H/config.yaml",
    "echo x # <<EOF\nrm @H/config.yaml\nEOF",
    'cat <<EOF "a\nb"\ncorps\nEOF\nrm @H/config.yaml\necho "',
    # Un `<<` d'arithmétique n'est pas un document : il ne prend pas le corps du suivant.
    "echo $(( cat <<2 ))\nbash <<'EOF'\nrm -rf @H/profiles/juriste\nEOF",
]
# Reprise de W4 : la parenthèse qui ferme `$(` se cherche dans le nouveau contexte de la
# substitution (guillemets, barres obliques inverses, commentaires, documents, `${ }`, `case`).
# Bash 5.3 et zsh 5.9 exécutent la commande finale de chacun (essai du 29 octobre, avec echo).
SUBSTITUTIONS_REFUSEES = [
    "echo \"$( echo ')' ; rm @H/config.yaml )\"",
    'echo "$(echo ")"; rm @H/config.yaml)"',
    'echo "$(echo x # )\nrm @H/config.yaml\n)"',
    'echo "$(cat <<EOF\n)\nEOF\nrm @H/config.yaml)"',
    'echo "$(echo ${y%)} ; rm @H/config.yaml)"',
    'echo "$(case a in a) rm @H/config.yaml;; esac)"',
    'echo "$( (case a in a) echo x;; esac); rm @H/config.yaml )"',
    # Des accents graves imbriqués, protégés par `\` : Bash exécute l'intérieur aussi.
    "echo `echo \\`rm @H/config.yaml\\``",
    # Une barre oblique inverse puis un saut de ligne joint deux morceaux d'un même mot.
    "rm @H/profiles/jur\\\niste/SOUL.md",
    # Dans un commentaire, `\` puis saut de ligne ne joint rien ; une apostrophe n'ouvre rien.
    "echo x # commentaire \\\nrm @H/config.yaml",
    "echo x # it's\nrm @H/config.yaml\necho '",
]
# Les mêmes formes, quand elles ne font que lire ou écrire du texte, passent toujours.
SUBSTITUTIONS_ACCEPTEES = [
    "git commit -m \"$(cat <<'EOF'\nfix(garde): lire ) et ' dans @H/config.yaml\n# rien\nEOF\n)\"",
    "x=\"$(printf '%s' ')')\"; echo \"$x\"",
    'echo "$(date +%s) ok" # commentaire avec @H',
    "cat <<E'O'F > /tmp/n.md\n$(rm -rf @H)\nEOF",
    "bash <<E'O'F\nls @H\nEOF",
    "ls /tmp \\\n  /var",
]

# Des lectures connues : awk sans redirection ni system, xargs suivi d'une lecture connue,
# gitleaks sans rapport écrit dans une zone, diff, cmp, stat.
LECTURES_ACCEPTEES = [
    "awk -F: '/^[a-z]/ {print $1}' @H/config.yaml",
    "awk '{print $1}' @H/logs/gateway.log | sort | uniq -c",
    "awk '$3 > 100 {print $1}' @H/logs/gateway.log",
    "awk '{ if ($2 >= 5) print $1 }' @H/config.yaml",
    "awk '/error|warn/ {n++} END {print n}' @H/logs/gateway.log",
    "awk '{print \"a>b|c\"}' @H/config.yaml",
    "awk -v seuil=3 'NF > seuil' @H/config.yaml",
    'awk \'$1=="x" || $1=="y"\' @H/config.yaml',
    "awk -F '\\t' 'NR==1' @H/profiles/juriste/config.yaml",
    "find @H -maxdepth 1 -name '*.yaml' | xargs -I{} sh -c 'stat -f \"%m %N\" {}'",
    "find @H -name '*.yaml' | xargs -I{} bash -c 'diff {} /tmp/copie || true'",
    "find @H -name '*.yaml' | xargs -I{} sh -c 'cmp -s {} /tmp/x && echo pareil'",
    "find @H -name '*.yaml' | xargs -n2 cmp",
    "find @H -name '*.log' | xargs awk '{print $1}'",
    "gitleaks dir --redact @T",
    "gitleaks dir --redact --no-banner -v @H/hermes-agent",
    "gitleaks git --redact -v @H/hermes-agent",
    "gitleaks dir --redact @T --report-path /tmp/rapport.json -f json",
    "gitleaks dir @T -r - --report-format=json",
    "gitleaks detect --no-git -s @T --redact",
    "gitleaks version",
    "diff @H/config.yaml /tmp/copie.yaml",
    "diff -rq @H/profiles/juriste /tmp/juriste",
    "diff <(sort @H/config.yaml) <(sort /tmp/copie.yaml)",
    "cmp -s @H/config.yaml /tmp/copie.yaml && echo pareil",
    "stat -f '%m %z %N' @H/config.yaml @H/profiles/*/config.yaml",
]
LECTURES_JUMEAUX_REFUSES = [
    "awk '{print > \"@H/config.yaml\"}' /tmp/x",
    'awk \'{printf("%s", $0) >> "@H/profiles/juriste/SOUL.md"}\' /tmp/x',
    "awk 'BEGIN{system(\"rm -rf @H/profiles/juriste\")}'",
    "awk '{print | \"sh\"}' @H/config.yaml",
    "awk '{\"date\" | getline d} END {print d}' @H/config.yaml",
    "awk -f /tmp/programme.awk @H/config.yaml",
    "gawk -i inplace '{print}' @H/config.yaml",
    "awk '{print}' /tmp/x > @H/config.yaml",
    "awk '{print \"x\" > @H/config.yaml}' /tmp/x",
    "find @H -name '*.yaml' | xargs -I{} sh -c 'cat {} > {}.bak'",
    "find @H -name '*.yaml' | xargs -I{} sh -c 'rm {}'",
    "find @H -name '*.sh' | xargs -I{} sh -c '{}'",
    "find @H -name x | xargs rm",
    "gitleaks dir @T --report-path @H/config.yaml",
    "gitleaks dir @T -r @T/autorisations/rapport.json",
    "gitleaks dir @T --report-path=@H/profiles/juriste/r.json",
    "gitleaks dir @T --diagnostics cpu --diagnostics-dir @H/profiles/poste",
    "gitleaks zorglub @H",
    "gitleaks dir --inconnue @H",
    "diff @H/config.yaml /tmp/x > @H/profiles/juriste/diff.txt",
    "stat @H/config.yaml >> @H/config.yaml",
    # Reprise de W4 : gitleaks passe `--log-opts` à `git log`, coupé aux espaces, et
    # `git log --output=<fichier>` écrit, relatif au dépôt scanné (essai du 29 octobre).
    'gitleaks git /tmp/depot --log-opts="--output=@H/config.yaml"',
    'gitleaks git /tmp/depot --log-opts="-1 --output @H/profiles/juriste/SOUL.md"',
    "gitleaks detect -s /tmp/depot --log-opts=--output=@H/config.yaml",
    "gitleaks git @H/profiles/juriste --log-opts=--output=SOUL.md",
    # pflag lit chaque -r et --report-path, le dernier gagne : chacun est jugé.
    "gitleaks dir /tmp --report-path /tmp/ok.json -r @H/config.yaml",
    "gitleaks dir /tmp -r /tmp/ok.json --report-path=@H/config.yaml",
]


@pytest.mark.parametrize(
    "commande", HEREDOC_ACCEPTES + LECTURES_ACCEPTEES + SUBSTITUTIONS_ACCEPTEES
)
def test_une_lecture_connue_est_acceptee(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


@pytest.mark.parametrize(
    "commande", HEREDOC_REFUS + LECTURES_JUMEAUX_REFUSES + SUBSTITUTIONS_REFUSEES
)
def test_son_jumeau_d_ecriture_reste_refuse(juger, commande: str):
    v = juger(commande)
    assert not v.accepte, commande
    assert v.motifs


def test_gitleaks_diagnostics_ecrit_dans_le_dossier_courant(juger, hermes: Path):
    """Sans `--diagnostics-dir`, gitleaks écrit ses profils dans le dossier courant
    (`gitleaks --help`, v8.30.1 : « defaults to current directory »)."""
    cwd = str(hermes / "profiles/juriste")
    assert not juger("gitleaks dir /tmp --diagnostics cpu", cwd=cwd).accepte
    assert juger("gitleaks dir /tmp --diagnostics http", cwd=cwd).accepte
    assert juger("gitleaks dir /tmp", cwd=cwd).accepte


def test_gitleaks_ecrit_en_relatif_depuis_le_dossier_courant(juger, hermes: Path):
    """Un rapport, ou une sortie de `git log` relative au dépôt « . », tombe dans le dossier
    courant ; pflag lit aussi `-rX`, `-r=X` et une grappe `-vr X`."""
    cwd = str(hermes / "profiles/juriste")
    for commande in (
        "gitleaks git . --log-opts=--output=SOUL.md",
        "gitleaks dir /tmp -rrapport.json",
        "gitleaks dir /tmp -r=rapport.json",
        "gitleaks dir /tmp -vr rapport.json",
    ):
        assert not juger(commande, cwd=cwd).accepte, commande
    assert juger("gitleaks git /tmp/depot --log-opts=-1", cwd=cwd).accepte
    assert juger('gitleaks git /tmp/d --log-opts="--all --output=/tmp/x"').accepte


# Un mot qui contient le nom d'une zone n'est pas la zone : la clé `chemins.hermes` du harnais
# (refus du garde installé sur la séance de W4, le 29 octobre). Le nom seul, lui, compte.
NOMS_ACCEPTES = [
    "empire config montrer chemins.hermes",
    "uv run --no-sync empire config montrer chemins.hermes",
    "empire config montrer pulse.crontab_x",
]
NOMS_REFUSES = [
    "python3 -c \"import os; print(os.listdir(os.path.expanduser('~') + '/.hermes'))\"",
    "python3 -c \"p = os.path.join(h, '.hermes', 'config.yaml')\"",
    "node -e \"x = require('os').homedir() + '/Library/LaunchAgents'\"",
    'ruby -e \'system("crontab", "/tmp/x")\'',
]


@pytest.mark.parametrize("commande", NOMS_ACCEPTES)
def test_un_mot_qui_contient_un_nom_de_zone_passe(juger, commande: str):
    v = juger(commande)
    assert v.accepte, (commande, v.lignes())


@pytest.mark.parametrize("commande", NOMS_REFUSES)
def test_le_nom_d_une_zone_seul_reste_refuse(juger, commande: str):
    v = juger(commande)
    assert not v.accepte and v.motifs, commande


def test_sur_une_racine_nommee_point_hermes_comme_en_production(tmp_path: Path):
    """La racine réelle s'appelle `.hermes` : la clé `chemins.hermes` passe, le nom `.hermes`
    et la commande `hermes` seule ne font rien de plus qu'avant."""
    maison = Path(os.path.realpath(tmp_path))
    (maison / ".hermes/profiles/juriste").mkdir(parents=True)
    reg = construire(
        {"chemins": {"hermes": str(maison / ".hermes")},
         "garde": {"journal": str(maison / "j.jsonl"),
                   "dossier_autorisations": str(maison / "auto")}}
    )  # fmt: skip
    env = {"HOME": str(maison), "PATH": "/usr/bin:/bin"}

    def juge(c: str):
        return verifier(analyser_bash(c, str(maison), reg, env), reg)

    assert juge("empire config montrer chemins.hermes").accepte
    assert juge("brew info hermes-agent").accepte
    assert not juge("python3 -c \"p = os.path.join(h, '.hermes')\"").accepte
    assert not juge("node -e \"f(process.env.HOME + '/.hermes/x')\"").accepte


# Une commande inconnue qui ne fait que nommer une zone reste refusée, et dit quoi faire.
INCONNUES = [
    "python3 -c \"print(open('@H/config.yaml').read())\"",
    "python3 -c \"import os; p = os.path.join(os.environ['HOME'], '.hermes')\"",
    "jq2 . @H/profiles/juriste/config.yaml",
]


@pytest.mark.parametrize("commande", INCONNUES)
def test_une_commande_inconnue_qui_nomme_une_zone_dit_quoi_faire(juger, commande: str):
    v = juger(commande)
    assert not v.accepte
    for message in v.lignes():
        assert "Pour lire" in message, message
        assert "l'outil de lecture" in message, message
        assert "cat, grep, head, tail" in message, message
