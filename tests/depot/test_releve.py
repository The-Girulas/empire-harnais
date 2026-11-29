"""Le relevé des secrets écrits en clair dans les config.yaml, par profil : noms de clés et
chemins seulement, jamais une valeur ; pour chacun, la référence ${VAR} à poser."""

from __future__ import annotations

import json

from empire_harnais import config
from empire_harnais.depot import releve

from .conftest import CODE_HERMES, besoin_code_hermes, ecrire, secret_factice
from .test_regles import _chaines_du_frozenset

# Des valeurs en clair, fabriquées à l'exécution : aucune ne doit sortir du relevé.
CLE_LOCALE = "bouche" + "trou12"
HASH = "scrypt$" + "a" * 40
JETON = secret_factice(11)
SECRET_ROUTE = "route-" + "secrete-" + "42"

CONFIG_DEFAULT = f"""
custom_providers:
- name: local
  base_url: http://127.0.0.1:8080/v1
  api_key: {CLE_LOCALE}
dashboard:
  basic_auth:
    username: dupont
    password_hash: {HASH}
voice:
  record_key: ctrl+b
model:
  api_key: ${{OPENROUTER_API_KEY}}
mcp_servers:
  gh:
    env:
      GITHUB_TOKEN: {JETON}
    headers:
      Authorization: Bearer ${{GH_TOKEN}}
platforms:
  webhook:
    extra:
      routes:
        github:
          secret: {SECRET_ROUTE}
agent:
  max_tokens: 4096
  token_budget: ""
secrets:
  bitwarden:
    access_token_env: BWS_ACCESS_TOKEN
"""


def _constats(reglages):
    return {(c.profil, c.cle): c for c in releve.relever(reglages)}


def test_les_secrets_en_clair_sont_releves_par_profil(hermes, reglages):
    (hermes / "config.yaml").write_text(CONFIG_DEFAULT, encoding="utf-8")
    ecrire(hermes, "profiles/poste/config.yaml", f"model:\n  api_key: {CLE_LOCALE}\n")
    constats = _constats(reglages)
    assert set(constats) == {
        ("default", "custom_providers[0].api_key"),
        ("default", "dashboard.basic_auth.password_hash"),
        ("default", "mcp_servers.gh.env.GITHUB_TOKEN"),
        ("default", "platforms.webhook.extra.routes.github.secret"),
        ("poste", "model.api_key"),
    }
    variables = {k: c.variable for k, c in constats.items()}
    assert (
        variables[("default", "custom_providers[0].api_key")]
        == "CUSTOM_PROVIDERS_LOCAL_API_KEY"
    )
    assert variables[("default", "dashboard.basic_auth.password_hash")] == (
        "HERMES_DASHBOARD_BASIC_AUTH_PASSWORD_HASH"
    )
    assert variables[("default", "mcp_servers.gh.env.GITHUB_TOKEN")] == "GITHUB_TOKEN"
    assert variables[("poste", "model.api_key")] == "MODEL_API_KEY"
    assert constats[
        ("default", "dashboard.basic_auth.password_hash")
    ].source.startswith("hermes_cli/config_defaults.py")
    assert constats[("poste", "model.api_key")].fichier.endswith(
        "profiles/poste/config.yaml"
    )


def test_aucune_valeur_ne_sort_du_releve(hermes, reglages):
    (hermes / "config.yaml").write_text(CONFIG_DEFAULT, encoding="utf-8")
    constats = releve.relever(reglages)
    texte = "\n".join(releve.lignes(constats)) + json.dumps(
        [c.en_dict() for c in constats], ensure_ascii=False
    )
    for valeur in (CLE_LOCALE, HASH, JETON, SECRET_ROUTE, "dupont"):
        assert valeur not in texte
    assert "${CUSTOM_PROVIDERS_LOCAL_API_KEY}" in texte


def test_une_reference_posee_est_acceptee(hermes, reglages):
    (hermes / "config.yaml").write_text(
        "custom_providers:\n- name: local\n  api_key: ${LOCAL_API_KEY}\n"
        "mcp_servers:\n  gh:\n    env:\n      GITHUB_TOKEN: '${env:GITHUB_TOKEN}'\n",
        encoding="utf-8",
    )
    assert releve.relever(reglages) == []


def test_un_profil_cache_n_est_pas_un_profil(hermes, reglages):
    ecrire(hermes, "profiles/.deleted/config.yaml", f"api_key: {CLE_LOCALE}\n")
    assert releve.relever(reglages) == []


def test_un_fichier_illisible_est_un_constat(hermes, reglages):
    ecrire(hermes, "profiles/poste/config.yaml", "a: [\n")
    (constat,) = releve.relever(reglages)
    assert (constat.profil, constat.raison) == ("poste", "illisible")


def test_les_exceptions_se_reglent(hermes, reglages):
    (hermes / "config.yaml").write_text(
        "voice:\n  record_key: ctrl+b\n", encoding="utf-8"
    )
    assert releve.relever(reglages) == []
    sans = config.fusionner(reglages, {"depot": {"releve": {"exceptions": []}}})
    assert [c.cle for c in releve.relever(sans)] == ["voice.record_key"]


def test_le_releve_d_un_texte_yaml_seul(reglages):
    constats = releve.relever_texte(f"a:\n  token: {JETON}\n", reglages)
    assert [(c.cle, c.variable) for c in constats] == [("a.token", "A_TOKEN")]


@besoin_code_hermes
def test_les_noms_de_cles_de_hermes_sont_tous_repris(reglages):
    """Ce que Hermes masque comme secret (hermes_cli/config.py:2952-2958), le relevé le voit."""
    fichier = CODE_HERMES / "hermes_cli/config.py"
    cles = _chaines_du_frozenset(fichier, "_SECRET_CONFIG_KEYS")
    suffixes = _chaines_du_frozenset(fichier, "_SECRET_CONFIG_KEY_SUFFIXES")
    assert cles <= set(config.valeur(reglages, "depot.releve.cles"))
    assert suffixes <= set(config.valeur(reglages, "depot.releve.suffixes"))


def test_les_profils_sont_ceux_que_hermes_reconnait(hermes, reglages):
    """Un dossier de profiles/ est un profil s'il porte un marqueur d'identité, un nom valide et
    pas de pierre tombale (hermes_constants.py:381-402) : un profil neuf n'a pas de config.yaml."""
    from empire_harnais.depot import reglages as rg

    ecrire(hermes, "profiles/neuf/SOUL.md")  # `hermes profile create` ne pose pas de config.yaml
    ecrire(hermes, "profiles/fantome/logs/x.log")  # aucun marqueur
    ecrire(hermes, "profiles/Majuscule/config.yaml")  # nom refusé par Hermes
    ecrire(hermes, "profiles/mort/config.yaml")
    ecrire(hermes, "profiles/.deleted/mort", "x\n")  # pierre tombale
    assert sorted(rg.profils(hermes)) == ["chasseur", "default", "neuf", "poste"]
