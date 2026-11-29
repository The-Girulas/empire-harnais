"""L'empreinte d'un profil, fichier par fichier, et la comparaison octet pour octet."""

from __future__ import annotations

import hashlib

from empire_harnais.releve.empreinte import comparer, empreinte, est_secret

SECRETS = [".env", ".env.*", "auth.json", "mcp-tokens", "*.key", "cache/bws_cache*"]
REECRITS = ["logs/*", "backups/*", "cron/.*", "skills/.*"]


def test_chaque_fichier_a_son_sha256_et_son_mode(poste):
    e = empreinte(poste, SECRETS)
    soul = e["fichiers"]["SOUL.md"]
    assert (
        soul["sha256"] == hashlib.sha256((poste / "SOUL.md").read_bytes()).hexdigest()
    )
    assert soul["mode"] == oct((poste / "SOUL.md").stat().st_mode & 0o7777)
    assert "skills/email/courriel-imap" in e["dossiers"]


def test_un_secret_n_est_jamais_ouvert(poste):
    """Le .env de la fixture est en mode 000 : l'ouvrir lèverait une PermissionError."""
    e = empreinte(poste, SECRETS)
    env = e["fichiers"][".env"]
    assert env["secret"] is True and "sha256" not in env
    assert env["taille"] == (poste / ".env").stat().st_size


def test_les_motifs_de_secret():
    assert est_secret(".env", SECRETS) and est_secret(".env.bak-2026", SECRETS)
    assert est_secret("mcp-tokens/serveur.json", SECRETS)
    assert est_secret("vault/x.key", SECRETS) and est_secret(
        "cache/bws_cache.json", SECRETS
    )
    assert not est_secret("SOUL.md", SECRETS) and not est_secret(
        "environnement.md", SECRETS
    )


def test_deux_empreintes_identiques_ne_donnent_aucun_ecart(poste):
    assert (
        comparer(empreinte(poste, SECRETS), empreinte(poste, SECRETS), REECRITS, ())
        == []
    )


def test_chaque_nature_d_ecart_est_nommee(poste):
    avant = empreinte(poste, SECRETS)
    (poste / "SOUL.md").write_text("changé\n")
    (poste / "nouveau.md").write_text("x\n")
    (poste / "memories" / "USER.md").unlink()
    (poste / "skills" / "email" / "courriel-imap" / "SKILL.md").chmod(0o600)
    (poste / "skills" / "vide").mkdir()
    ecarts = comparer(
        avant, empreinte(poste, SECRETS), REECRITS, suivis=("SOUL.md", "skills/")
    )
    vus = {(e.chemin, e.nature, e.domaine) for e in ecarts}
    assert vus == {
        ("SOUL.md", "modifie", "releve"),
        ("nouveau.md", "ajoute", "hors_releve"),
        ("memories/USER.md", "retire", "hors_releve"),
        ("skills/email/courriel-imap/SKILL.md", "mode", "releve"),
        ("skills/vide", "dossier_ajoute", "releve"),
    }


def test_ce_que_hermes_reecrit_seul_est_hors_comparaison(poste):
    avant = empreinte(poste, SECRETS)
    (poste / "logs" / "agent.log").write_text("autre\n")
    (poste / "skills" / ".usage.json").write_text('{"x": 1}\n')
    (poste / "cron" / ".jobs.lock").write_text("")
    assert comparer(avant, empreinte(poste, SECRETS), REECRITS, ()) == []


def test_un_secret_touche_se_voit_par_sa_taille(poste):
    avant = empreinte(poste, SECRETS)
    (poste / ".env").chmod(0o600)
    (poste / ".env").write_text("JETON=autre-valeur-plus-longue\n")
    (poste / ".env").chmod(0)
    ecarts = comparer(avant, empreinte(poste, SECRETS), REECRITS, ())
    assert [(e.chemin, e.nature) for e in ecarts] == [(".env", "modifie")]


def test_pour_default_la_racine_saute_les_autres_profils_et_le_code(hermes):
    from empire_harnais.releve.empreinte import RACINE_HORS_DEFAULT

    (hermes / "hermes-agent").mkdir()
    (hermes / "hermes-agent" / "run_agent.py").write_text("code\n")
    (hermes / "skills" / ".git").mkdir(parents=True)
    (hermes / "skills" / ".git" / "HEAD").write_text("ref\n")
    (hermes / "skills" / "a").mkdir()
    (hermes / "skills" / "a" / "SKILL.md").write_text("a\n")
    e = empreinte(hermes, SECRETS, racine_sautee=RACINE_HORS_DEFAULT)
    assert "skills/a/SKILL.md" in e["fichiers"] and "SOUL.md" in e["fichiers"]
    assert not any(c.startswith(("profiles/", "hermes-agent/", "skills/.git")) for c in e["fichiers"])
    assert "profiles" not in e["dossiers"]


# Les magasins de secrets que Hermes range dans un profil, relevés dans le code installé :
# PROFILE_CREDENTIAL_PATHS (hermes_cli/profiles.py:154-183), dont _OS_CREDENTIAL_STORES
# (profiles.py:149 : HOME_CREDENTIAL_DIRS d'agent/file_safety.py:210, plus .envrc), que l'export
# retire à toute profondeur (_EXPORT_CREDENTIAL_FILES, profiles.py:2160-2173).
MAGASINS_A_TOUTE_PROFONDEUR = (
    "home/.ssh/id_ed25519", "home/.netrc", "backups/x.zip", "backups/config/config.yaml.good.1",
    ".envrc", "skills/x/.envrc", ".ssh/id_ed25519", "skills/x/.ssh/id_ed25519",
    ".aws/credentials", ".gnupg/pubring.kbx", ".kube/config", ".docker/config.json",
    ".azure/accessTokens.json", ".config/gh/hosts.yml", "skills/x/.config/gh/hosts.yml",
    ".config/gcloud/credentials.db", "skills/x/.config/gcloud/adc.json", "skills/x/.env",
    "skills/x/auth.json", "AUTH.JSON", "config.yaml.bak-20261028t120000z", "config.yaml.corrupt.1",
)  # fmt: skip


def test_les_magasins_de_hermes_sont_des_secrets_a_toute_profondeur(reglages):
    secrets = reglages["releve"]["secrets_non_lus"]
    for rel in MAGASINS_A_TOUTE_PROFONDEUR:
        assert est_secret(rel, secrets), rel
    for rel in (".config/autre.yml", "skills/x/SKILL.md", "SOUL.md", "config.yaml"):
        assert not est_secret(rel, secrets), rel


def test_l_empreinte_ne_lit_aucun_magasin_de_hermes(poste, reglages):
    """Chaque magasin est en mode 000 : l'ouvrir pour un SHA-256 lèverait une PermissionError."""
    secrets = reglages["releve"]["secrets_non_lus"]
    for rel in MAGASINS_A_TOUTE_PROFONDEUR:
        chemin = poste / rel
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text("secret\n")
        chemin.chmod(0)
    fichiers = empreinte(poste, secrets)["fichiers"]
    for rel in MAGASINS_A_TOUTE_PROFONDEUR:
        assert fichiers[rel]["secret"] is True and "sha256" not in fichiers[rel], rel


def _chaines(noeud) -> set[str]:
    import ast

    return {n.value for n in ast.walk(noeud) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


def _affectation(module, nom: str):
    import ast

    for n in module.body:
        if isinstance(n, ast.Assign) and any(isinstance(c, ast.Name) and c.id == nom for c in n.targets):
            return n.value
    raise AssertionError(f"{nom} introuvable dans le code installé de Hermes")


def test_la_liste_couvre_chaque_magasin_du_hermes_installe(reglages):
    """Lu dans le code installé (lecture seule, sans l'importer) : un magasin ajouté par une mise
    à jour de Hermes fait échouer ce test tant que releve.secrets_non_lus ne le couvre pas."""
    import ast
    from pathlib import Path

    import pytest

    code = Path("/home/exemple/.hermes/hermes-agent")
    if not (code / "hermes_cli" / "profiles.py").is_file():
        pytest.skip("Hermes n'est pas installé sur cette machine")
    profils = ast.parse((code / "hermes_cli" / "profiles.py").read_text(encoding="utf-8"))
    surete = ast.parse((code / "agent" / "file_safety.py").read_text(encoding="utf-8"))
    systeme = _chaines(_affectation(profils, "_OS_CREDENTIAL_STORES")) | _chaines(
        _affectation(surete, "HOME_CREDENTIAL_DIRS")
    )
    magasins = _chaines(_affectation(profils, "PROFILE_CREDENTIAL_PATHS")) | systeme
    assert {"home", "backups", ".envrc", ".ssh", ".config/gh"} <= magasins
    secrets = reglages["releve"]["secrets_non_lus"]
    for m in sorted(magasins):
        assert est_secret(m, secrets) and est_secret(f"{m}/dedans", secrets), m
    # Ceux du système, l'export les retire à toute profondeur (profiles.py:2160-2173).
    for m in sorted(systeme):
        assert est_secret(f"skills/x/{m}/dedans", secrets), m
