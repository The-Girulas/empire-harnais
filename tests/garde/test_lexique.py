"""La lecture d'un texte Bash par le garde, comparée à ce que Bash et zsh font (reprise de W4).

Les comportements attendus ont été relevés le 29 octobre 2026 sur ce Mac, avec /bin/bash
3.2.57, /opt/homebrew/bin/bash 5.3.9 et /bin/zsh 5.9, sur des scripts qui n'écrivent rien
(`[source privée]`). Rien n'est exécuté ici : le garde lit le texte.
"""

from __future__ import annotations

import pytest

from empire_harnais.garde.bash import decouper, documents, substitutions


@pytest.mark.parametrize(
    ("texte", "corps", "litteral"),
    [
        ("cat <<E'O'F\nx\nEOF\nls", "x", True),
        ('cat <<EOF"x"\ny\nEOFx\nls', "y", True),
        ("cat <<\\EOF\n$(a)\nEOF", "$(a)", True),
        ('cat <<"E"OF\n$(a)\nEOF', "$(a)", True),
        ("cat <<'E O F'\nz\nE O F", "z", True),
        ("cat <<E\\OF\nw\nEOF", "w", True),
        ("cat <<$'E\\x4fF'\nv\nEOF", "v", True),
        ("cat <<-'EOF'\n\tt\n\tEOF", "\tt", True),
        ("cat <<EOF;echo x\nb\nEOF", "b", False),
        ("cat <<EO\\\nF\nf\nEOF", "f", False),
        # Corps non littéral : `\` puis saut de ligne joint la ligne suivante (pas de fin).
        ("cat <<EOF\ndef\\\nEOF\ng\nEOF", "def\\\nEOF\ng", False),
    ],
)
def test_le_delimiteur_se_lit_comme_bash(texte: str, corps: str, litteral: bool):
    _, docs = documents(texte)
    assert [(d.corps, d.litteral) for d in docs] == [(corps, litteral)]


def test_un_corps_commence_apres_la_ligne_logique():
    reste, docs = documents('cat <<EOF "a\nb"\ncorps\nEOF\nrm x')
    assert [d.corps for d in docs] == ["corps"]
    assert reste.endswith("rm x")


@pytest.mark.parametrize(
    "texte",
    [
        "echo x # <<EOF\nrm y\nEOF",  # un commentaire n'ouvre rien
        "echo $(( 1 <<2 ))\nrm y\n2",  # un décalage d'arithmétique non plus
        "cat <<EOF\nsans fin",  # sans fin trouvée : rien n'est détaché (prudence)
    ],
)
def test_rien_n_est_detache(texte: str):
    reste, docs = documents(texte)
    assert docs == [] and reste == texte


def test_un_document_va_a_sa_commande():
    simples = decouper("echo $(( cat <<2 ))\nbash <<'EOF'\nrm y\nEOF")
    bash = next(s for s in simples if s.mots[:1] == ["bash"])
    assert bash.documents == ["rm y"]


def test_une_continuation_joint_hors_guillemets_simples():
    simples = decouper("rm a\\\nb 'c\\\nd' \"e\\\nf\"")
    assert simples[0].mots == ["rm", "ab", "c\\\nd", "ef"]


def test_un_commentaire_ne_compte_pas():
    simples = decouper("echo x # it's \\\nrm y")
    assert [s.mots for s in simples] == [["echo", "x"], ["rm", "y"]]


@pytest.mark.parametrize(
    ("texte", "attendue"),
    [
        ("echo \"$( echo ')' ; rm y )\"", " echo ')' ; rm y "),
        ('echo "$(echo ")"; rm y)"', 'echo ")"; rm y'),
        ('echo "$(echo x # )\nrm y\n)"', "echo x # )\nrm y\n"),
        ('echo "$(cat <<EOF\n)\nEOF\nrm y)"', "cat <<EOF\n)\nEOF\nrm y"),
        ('echo "$(echo ${y%)} ; rm y)"', "echo ${y%)} ; rm y"),
        ('echo "$(case a in a) rm y;; esac)"', "case a in a) rm y;; esac"),
    ],
)
def test_la_substitution_se_ferme_comme_bash(texte: str, attendue: str):
    assert attendue in substitutions(texte)


def test_bash_3_2_voit_aussi_la_fermeture_naive():
    """Bash 3.2 ferme `$(cat <<'EOF'` à la première `)` et exécute la suite de la chaîne
    (essai du 29 octobre) ; Bash 5.3 et zsh y lisent un corps littéral. Les deux sont jugés."""
    vues = substitutions("echo \"$(cat <<'EOF'\n)\n$(rm y)\nEOF\n)\"")
    assert "rm y" in vues
