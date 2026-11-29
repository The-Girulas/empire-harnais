"""Préparer, contrôler, commiter, envoyer : sur des arbres synthétiques, avec les vrais git et
gitleaks. Le test de sortie de B2 : premier commit sans fuite, faux secret refusé, ${VAR}
accepté, refus d'écrire un .git sous chemins.hermes en mode ensemble."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais.depot import depot, regles, sensibles

from .conftest import (
    FORME,
    besoin_git,
    besoin_gitleaks,
    ecrire,
    git,
    instantane,
    secret_factice,
    suivis,
)

pytestmark = [besoin_git, besoin_gitleaks]


def _git_dir(reglages) -> Path:
    return Path(config.valeur(reglages, "depot.git_dir"))


# ---------------------------------------------------------------- préparer


def test_preparer_pose_le_depot_hors_de_hermes_sans_rien_y_ecrire(hermes, reglages):
    avant = instantane(hermes)
    rapport = depot.preparer(reglages)
    assert rapport.accepte, rapport.lignes()
    g = _git_dir(reglages)
    assert (g / "info" / "exclude").read_text(encoding="utf-8") == regles.rendre(
        reglages
    )
    assert git(g, hermes, "config", "core.worktree").stdout.strip() == str(hermes)
    assert git(g, hermes, "config", "core.hooksPath").stdout.strip() == str(g / "hooks")
    for crochet in ("pre-commit", "pre-push"):
        assert os.access(g / "hooks" / crochet, os.X_OK)
    assert instantane(hermes) == avant
    assert not (hermes / ".git").exists() and not (hermes / ".gitignore").exists()


@pytest.mark.parametrize("sous", [".git", "profiles/poste/depot.git", "lien/.git"])
def test_un_git_sous_hermes_est_refuse_en_mode_ensemble(
    sous, tmp_path, hermes, reglages
):
    (tmp_path / "lien").symlink_to(
        hermes
    )  # un détour par un lien ne trompe pas le refus
    cible = (tmp_path if sous.startswith("lien") else hermes) / sous
    mauvais = config.fusionner(reglages, {"depot": {"git_dir": str(cible)}})
    avant = instantane(hermes)
    rapport = depot.preparer(mauvais)
    assert not rapport.accepte
    assert rapport.refus[0].type == "emplacement"
    assert instantane(hermes) == avant
    assert not cible.exists()


def test_le_mode_distribution_pose_un_git_par_profil(hermes, reglages):
    distribution = config.fusionner(reglages, {"depot": {"mode": "distribution"}})
    rapport = depot.preparer(distribution)
    assert rapport.accepte, rapport.lignes()
    for profil in (hermes, hermes / "profiles/poste", hermes / "profiles/chasseur"):
        assert (profil / ".git").is_dir()
        assert (profil / ".gitignore").read_text(encoding="utf-8") == regles.rendre(
            distribution
        )


# ---------------------------------------------------------------- le premier commit


def test_premier_commit_sans_aucun_fichier_ignore_qui_fuit(hermes, reglages):
    depot.preparer(reglages)
    avant = instantane(hermes)
    rapport = depot.commiter(reglages, "état d'avant")
    assert rapport.accepte, rapport.lignes()
    commis = suivis(_git_dir(reglages), hermes)
    gardes = {c for c, nature in FORME.items() if nature is None}
    assert gardes <= commis
    assert sorted(commis - gardes) == ["profiles/chasseur/config.yaml"]
    assert [c for c in commis if sensibles.nature(c, reglages)] == []
    assert instantane(hermes) == avant
    # l'index réel suit le commit : rien d'indexé en plus
    statut = git(_git_dir(reglages), hermes, "status", "--porcelain").stdout
    assert statut == ""


def test_un_faux_secret_plante_est_refuse_et_rien_n_est_commis(hermes, reglages):
    depot.preparer(reglages)
    jeton = secret_factice()
    ecrire(hermes, "skills/demo/SKILL.md", f"jeton : {jeton}\n")
    rapport = depot.commiter(reglages, "avec fuite")
    assert not rapport.accepte
    assert [(r.type, r.chemin) for r in rapport.refus] == [
        ("fuite", "skills/demo/SKILL.md")
    ]
    assert jeton not in "\n".join(rapport.lignes())
    g = _git_dir(reglages)
    assert (
        git(g, hermes, "rev-parse", "--verify", "-q", "HEAD", check=False).returncode
        != 0
    )
    assert git(g, hermes, "ls-files").stdout == ""  # l'index réel n'a pas bougé
    # aucun objet du contenu refusé ne reste dans le dossier git
    objets = git(g, hermes, "cat-file", "--batch-all-objects", "--batch-check").stdout
    assert objets == ""


def test_un_secret_en_clair_dans_config_yaml_est_refuse_avec_sa_reference(
    hermes, reglages
):
    """La clé de 12 signes de J0 : gitleaks ne la voit pas, le relevé si."""
    depot.preparer(reglages)
    ecrire(
        hermes,
        "config.yaml",
        "custom_providers:\n- name: local\n  api_key: changeme1234\n",
    )
    rapport = depot.commiter(reglages, "clé en clair")
    assert not rapport.accepte
    (refus,) = rapport.refus
    assert (refus.type, refus.chemin) == ("secret_en_clair", "config.yaml")
    assert "${CUSTOM_PROVIDERS_LOCAL_API_KEY}" in refus.message()
    assert "changeme1234" not in "\n".join(rapport.lignes())


def test_un_var_pose_est_accepte(hermes, reglages):
    depot.preparer(reglages)
    ecrire(
        hermes,
        "config.yaml",
        "custom_providers:\n- name: local\n  api_key: ${LOCAL_API_KEY}\n",
    )
    assert depot.commiter(reglages, "référence").accepte


def test_un_chemin_sensible_force_dans_l_index_est_refuse(hermes, reglages):
    """Défense en profondeur : un `git add -f` passe outre les règles, pas l'examen."""
    depot.preparer(reglages)
    g = _git_dir(reglages)
    git(g, hermes, "add", "-f", "cron/executions.db", "profiles/poste/.env")
    rapport = depot.commiter(reglages, "base")
    assert not rapport.accepte
    assert {
        ("chemin_sensible", "cron/executions.db"),
        ("chemin_sensible", "profiles/poste/.env"),
    } <= {(r.type, r.chemin) for r in rapport.refus}
    fini = git(g, hermes, "commit", "-q", "-m", "brut", check=False)
    assert fini.returncode != 0 and "chemin sensible indexé (base)" in fini.stderr
    assert (
        git(g, hermes, "rev-parse", "--verify", "-q", "HEAD", check=False).returncode
        != 0
    )


def test_des_regles_retouchees_a_la_main_sont_refusees(hermes, reglages):
    depot.preparer(reglages)
    exclude = _git_dir(reglages) / "info" / "exclude"
    exclude.write_text(exclude.read_text().replace("*.db\n", ""), encoding="utf-8")
    rapport = depot.commiter(reglages, "règles retouchées")
    assert [r.type for r in rapport.refus] == ["regles_perimees"]


def test_un_depot_imbrique_est_refuse_puis_exclu_par_reglage(hermes, reglages):
    clone = hermes / "plugins" / "clone"
    ecrire(clone, "plugin.yaml")
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    subprocess.run(["git", "-C", str(clone), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(clone), "commit", "-q", "-m", "c"], check=True)
    depot.preparer(reglages)
    rapport = depot.commiter(reglages, "imbriqué")
    assert not rapport.accepte
    assert [(r.type, r.chemin) for r in rapport.refus] == [
        ("depot_imbrique", "plugins/clone")
    ]
    assert "/plugins/clone/" in rapport.refus[0].message()
    exclu = config.fusionner(reglages, {"depot": {"exclus": ["/plugins/clone/"]}})
    depot.preparer(exclu)
    assert depot.commiter(exclu, "sans le clone").accepte


def test_le_commit_d_un_seul_profil(hermes, reglages):
    depot.preparer(reglages)
    assert depot.commiter(reglages, "poste", profil="poste").accepte
    commis = suivis(_git_dir(reglages), hermes)
    assert commis and all(c.startswith("profiles/poste/") for c in commis)
    assert depot.commiter(reglages, "default", profil="default").accepte
    commis = suivis(_git_dir(reglages), hermes)
    assert "config.yaml" in commis and "profiles/chasseur/config.yaml" not in commis


def test_controler_ne_touche_ni_l_index_ni_l_historique(hermes, reglages):
    depot.preparer(reglages)
    rapport = depot.controler(reglages)
    assert (
        rapport.accepte
        and len(rapport.fichiers) == len([c for c, n in FORME.items() if n is None]) + 1
    )
    g = _git_dir(reglages)
    assert git(g, hermes, "ls-files").stdout == ""


# ---------------------------------------------------------------- les crochets de git


def test_le_crochet_refuse_un_git_commit_brut_avec_un_secret(hermes, reglages):
    depot.preparer(reglages)
    g = _git_dir(reglages)
    ecrire(hermes, "scripts/routine.py", f"JETON = '{secret_factice(5)}'\n")
    git(g, hermes, "add", "scripts/routine.py")
    fini = git(g, hermes, "commit", "-q", "-m", "brut", check=False)
    assert fini.returncode != 0
    assert "fuite" in fini.stderr
    assert (
        git(g, hermes, "rev-parse", "--verify", "-q", "HEAD", check=False).returncode
        != 0
    )


# ---------------------------------------------------------------- l'envoi


def test_envoyer_scanne_l_historique_et_refuse_une_fuite(tmp_path, hermes, reglages):
    depot.preparer(reglages)
    g = _git_dir(reglages)
    distant = tmp_path / "distant.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", "-b", "main", str(distant)], check=True
    )
    git(g, hermes, "remote", "add", "origin", str(distant))
    assert depot.commiter(reglages, "propre").accepte
    rapport = depot.envoyer(reglages, "origin")
    assert rapport.accepte, rapport.lignes()
    tete = git(g, hermes, "rev-parse", "HEAD").stdout.strip()
    assert git(distant, hermes, "rev-parse", "main").stdout.strip() == tete
    # un commit forcé hors du harnais, crochet sauté : l'envoi le refuse quand même
    ecrire(hermes, "scripts/routine.py", f"JETON = '{secret_factice(9)}'\n")
    git(g, hermes, "add", "scripts/routine.py")
    git(g, hermes, "commit", "-q", "--no-verify", "-m", "forcé")
    rapport = depot.envoyer(reglages, "origin")
    assert not rapport.accepte
    assert [(r.type, r.chemin) for r in rapport.refus] == [
        ("fuite", "scripts/routine.py")
    ]
    assert git(distant, hermes, "rev-parse", "main").stdout.strip() == tete
    # et un git push brut bute sur le crochet pre-push
    fini = git(g, hermes, "push", "-q", "origin", "main", check=False)
    assert fini.returncode != 0
    assert git(distant, hermes, "rev-parse", "main").stdout.strip() == tete


def test_un_second_commit_sans_changement_ne_commet_rien(hermes, reglages):
    depot.preparer(reglages)
    assert depot.commiter(reglages, "premier").accepte
    tete = git(_git_dir(reglages), hermes, "rev-parse", "HEAD").stdout
    rapport = depot.commiter(reglages, "second")
    assert rapport.accepte and "rien à commettre" in rapport.notes
    assert git(_git_dir(reglages), hermes, "rev-parse", "HEAD").stdout == tete


def test_un_arbre_sans_rien_de_permis_ne_commet_rien(tmp_path, reglages):
    vide = tmp_path / "vide"
    (vide / "logs").mkdir(parents=True)
    (vide / "logs" / "a.log").write_text("x\n")
    sans = config.fusionner(reglages, {"chemins": {"hermes": str(vide)}})
    depot.preparer(sans)
    rapport = depot.commiter(sans, "rien")
    assert rapport.accepte and rapport.notes == ["rien à commettre"]


def test_une_identite_git_absente_est_un_refus_et_non_une_panne(
    hermes, reglages, monkeypatch
):
    depot.preparer(reglages)
    git(_git_dir(reglages), hermes, "config", "user.useConfigOnly", "true")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.delenv(f"GIT_{role}_NAME")
        monkeypatch.delenv(f"GIT_{role}_EMAIL")
    rapport = depot.commiter(reglages, "sans identité")
    assert not rapport.accepte and [r.type for r in rapport.refus] == ["git"]
    assert git(_git_dir(reglages), hermes, "ls-files").stdout == ""
