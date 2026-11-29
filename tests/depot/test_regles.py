"""Les règles d'exclusion : la liste permise, la liste de la doc, les corrections de J0, et leur
effet réel, jugé par `git check-ignore` sur un arbre synthétique."""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.depot import regles

from .conftest import CODE_HERMES, FORME, besoin_code_hermes, besoin_git, ecrire

DOC = CODE_HERMES / "website/docs/user-guide/profile-distributions.md"


def _ignores(racine: Path, regles_texte: str, chemins: list[str]) -> set[str]:
    """Les chemins que git ignore avec ces règles (dépôt jetable, règles dans info/exclude)."""
    depot = racine.parent / (racine.name + ".git")
    subprocess.run(["git", "init", "-q", "--bare", str(depot)], check=True)
    (depot / "info" / "exclude").write_text(regles_texte, encoding="utf-8")
    fini = subprocess.run(
        ["git", f"--git-dir={depot}", f"--work-tree={racine}", "check-ignore",
         "--no-index", "--stdin"],
        input="\n".join(chemins), capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert fini.returncode in (0, 1), fini.stderr
    return set(fini.stdout.splitlines())


def _bloc_de_la_doc() -> list[str]:
    """Les lignes du bloc gitignore de l'étape 3 de la doc installée (lignes 152-211)."""
    texte = DOC.read_text(encoding="utf-8")
    debut = texte.index("### Step 3")
    bloc = texte[texte.index("```gitignore", debut) + len("```gitignore") :]
    bloc = bloc[: bloc.index("```")]
    return [ligne for ligne in bloc.splitlines() if ligne.strip()]


def _motifs(texte: str) -> list[str]:
    return [
        ligne for ligne in texte.splitlines() if ligne and not ligne.startswith("#")
    ]


@besoin_code_hermes
def test_chaque_ligne_de_la_doc_est_reprise_dans_le_modele():
    modele = set(_motifs(regles.modele()))
    manquants = []
    for ligne in _bloc_de_la_doc():
        if ligne.startswith("#"):
            continue
        motif = ligne.split("#")[
            0
        ].strip()  # la seule ligne à commentaire final : .env.EXAMPLE
        if motif not in modele and "/" + motif not in modele:
            manquants.append(motif)
    assert manquants == []


@besoin_git
@besoin_code_hermes
def test_la_ligne_env_example_de_la_doc_n_ignore_rien_la_notre_si(tmp_path):
    """git ne lit aucun commentaire en fin de ligne : la ligne de la doc ne vaut pas .env.EXAMPLE."""
    ligne_doc = next(x for x in _bloc_de_la_doc() if x.startswith(".env.EXAMPLE"))
    assert "#" in ligne_doc
    racine = tmp_path / "p"
    ecrire(racine, ".env.EXAMPLE")
    assert _ignores(racine, ligne_doc + "\n", [".env.EXAMPLE"]) == set()
    racine2 = tmp_path / "q"
    ecrire(racine2, ".env.EXAMPLE")
    assert _ignores(racine2, regles.modele(), [".env.EXAMPLE"]) == {".env.EXAMPLE"}


def test_les_corrections_de_j0_sont_au_modele():
    modele = set(_motifs(regles.modele()))
    j0 = {"mcp-tokens/", "vault/", "platforms/", "kanban.db*", ".playwright_sessions/"}
    assert j0 <= modele


def _chaines_du_frozenset(fichier: Path, nom: str) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    for noeud in ast.walk(arbre):
        cible = (
            getattr(noeud, "target", None)
            or (getattr(noeud, "targets", None) or [None])[0]
        )
        if isinstance(cible, ast.Name) and cible.id == nom:
            return {
                n.value
                for n in ast.walk(noeud.value)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            }
    raise AssertionError(f"{nom} introuvable dans {fichier}")


@besoin_git
@besoin_code_hermes
def test_chaque_magasin_de_secrets_du_code_installe_est_ignore(tmp_path, reglages):
    """PROFILE_CREDENTIAL_PATHS et HOME_CREDENTIAL_DIRS du code installé, sous chaque racine de
    profil et sous un skill : ignorés. Hermes en ajoute un, ce test le voit."""
    racine_profil = _chaines_du_frozenset(
        CODE_HERMES / "hermes_cli/profiles.py", "PROFILE_CREDENTIAL_PATHS"
    )
    os_magasins = _chaines_du_frozenset(
        CODE_HERMES / "agent/file_safety.py", "HOME_CREDENTIAL_DIRS"
    )
    # À toute profondeur, comme l'export (_EXPORT_CREDENTIAL_FILES, profiles.py:2166).
    partout = {"auth.json", ".env", "bot-desktop", ".envrc"} | os_magasins
    assert {"auth.json", "mcp-tokens", "vault", "home"} <= racine_profil
    assert {".ssh", ".config/gh"} <= os_magasins
    racine = tmp_path / "h"
    chemins = []
    for magasin in sorted(racine_profil | partout):
        for prefixe in ("", "profiles/poste/"):
            chemins.append(f"{prefixe}{magasin}/x")
    for magasin in sorted(partout):
        for prefixe in ("skills/demo/", "profiles/poste/skills/demo/", "plugins/p/"):
            chemins.append(f"{prefixe}{magasin}/x")
    for c in chemins:
        ecrire(racine, c)
    ecrire(racine, "profiles/poste/config.yaml")
    ignores = _ignores(racine, regles.rendre(reglages), chemins)
    assert sorted(set(chemins) - ignores) == []


@besoin_git
def test_la_forme_est_jugee_comme_attendu(tmp_path, hermes, reglages):
    chemins = list(FORME)
    ignores = _ignores(hermes, regles.rendre(reglages), chemins)
    gardes = {c for c, nature in FORME.items() if nature is None}
    assert sorted(gardes & ignores) == []
    assert sorted(set(chemins) - gardes - ignores) == []


def test_le_rendu_ensemble_commence_par_tout_ignorer_et_rouvre_chaque_profil(reglages):
    lignes = _motifs(regles.rendre(reglages))
    assert lignes[0] == "/*"
    assert "!/config.yaml" in lignes and "!/profiles/*/config.yaml" in lignes
    assert (
        "/profiles/" not in lignes
    )  # la ligne de la doc ne vaut pas pour la racine ici
    assert "/profiles/*/profiles/" in lignes
    assert (
        lignes.index("!/cron/")
        < lignes.index("/cron/*")
        < lignes.index("!/cron/jobs.json")
    )


def test_le_rendu_distribution_garde_la_ligne_profiles_de_la_doc(reglages):
    distribution = config.fusionner(reglages, {"depot": {"mode": "distribution"}})
    lignes = _motifs(regles.rendre(distribution))
    assert "/profiles/" in lignes
    assert not any(ligne.startswith("/profiles/*/") for ligne in lignes)


@besoin_git
def test_changer_la_liste_permise_change_le_rendu(tmp_path, hermes, reglages):
    sans_plugins = config.fusionner(
        reglages, {"depot": {"permis": ["SOUL.md", "config.yaml"]}}
    )
    ignores = _ignores(
        hermes, regles.rendre(sans_plugins), ["plugins/empire/plugin.yaml"]
    )
    assert ignores == {"plugins/empire/plugin.yaml"}


@besoin_git
def test_les_exclus_de_l_utilisateur_viennent_en_dernier(tmp_path, hermes, reglages):
    avec = config.fusionner(reglages, {"depot": {"exclus": ["/plugins/empire/"]}})
    texte = regles.rendre(avec)
    assert _motifs(texte)[-1] == "/plugins/empire/"
    assert _ignores(hermes, texte, ["plugins/empire/plugin.yaml"]) == {
        "plugins/empire/plugin.yaml"
    }


@pytest.mark.parametrize(
    "motif", ["!.env", "#rien", " espace"]
)  # fmt: skip
def test_un_exclu_qui_rouvrirait_est_refuse_par_le_schema(motif, tmp_path):
    fichier = tmp_path / "u.yaml"
    fichier.write_text(f"depot:\n  exclus: [{motif!r}]\n", encoding="utf-8")
    res = config.charger_detail(fichier)
    assert [e.chemin for e in res.erreurs] == ["depot.exclus[0]"]


def test_le_modele_ne_porte_aucune_ligne_a_commentaire_final():
    fautives = [m for m in _motifs(regles.modele()) if re.search(r"\s#", m)]
    assert fautives == []
