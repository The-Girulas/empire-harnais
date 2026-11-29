"""Les réglages à forme de secret : la règle de Hermes, la référence ${VAR}, le masque.

Manques 1 et 2 du second Contrôleur de B3 ([source privée]). La règle est celle de
Hermes v0.22.5, `_is_secret_config_key` (hermes_cli/config.py:2965-2971) : pour une clé pointée,
le dernier segment, en minuscules, « - » lu « _ », est dans `_SECRET_CONFIG_KEYS` ou finit par un
suffixe de `_SECRET_CONFIG_KEY_SUFFIXES` (config.py:2952-2958). La seule valeur admise est une
référence `${VAR}` (`_ENV_PLACEHOLDER_RE`, config.py:2962).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from empire_harnais.releve import secrets_reglages as sr
from empire_harnais.releve.operations import titre_hermes

# Lu à l'import, avant que la fixture de conftest.py ne redirige HOME.
CODE_HERMES = Path("~/.hermes/hermes-agent").expanduser()


@pytest.mark.parametrize(
    "cle",
    [
        "model.api_key", "auxiliary.x.api_key", "platforms.discord.token",
        "mcp_servers.x.headers.X-API-Key", "providers.y.client_secret", "a.private_key",
        "a.jwt", "dashboard.basic_auth.password", "a.b.openrouter_api_key",
        # Hermes masque aussi un raccourci clavier ainsi nommé (limite écrite dans docs/releve.md).
        "voice.record_key",
        # Une clé sans point du .env, dans une table imbriquée (config.py:871-881, 2968-2969).
        "GITHUB_TOKEN", "TERMINAL_SSH_PORT", "FAL_KEY",
    ],
)  # fmt: skip
def test_une_cle_a_forme_de_secret(cle):
    assert sr.cle_secrete(cle)


@pytest.mark.parametrize(
    "cle",
    [
        "agent.max_turns", "model.default", "a.token_count", "plugins.enabled",
        "a.secret_santa", "model.provider", "a.keyboard", "model.base_url",
        # Sans point, une clé du .env au suffixe non secret (config.py:2959-2961, 2968-2969).
        "TERMINAL_SSH_HOST", "TOOL_GATEWAY_URL", "BROWSERBASE_PROJECT_ID",
    ],
)  # fmt: skip
def test_une_cle_ordinaire(cle):
    assert not sr.cle_secrete(cle)


@pytest.mark.parametrize(
    "cle, valeur, attendu",
    [
        ("model.api_key", "sk-x", ["model.api_key"]),
        ("model.api_key", "${OPENROUTER_API_KEY}", []),
        ("model.api_key", "${OPENROUTER_API_KEY} ", ["model.api_key"]),
        ("model.api_key", "${OPENROUTER_API_KEY}\n", ["model.api_key"]),
        ("model.api_key", "pre${OPENROUTER_API_KEY}", ["model.api_key"]),
        ("model.api_key", "${1X}", ["model.api_key"]),
        ("model.api_key", "", ["model.api_key"]),
        ("model.api_key", 12345, ["model.api_key"]),
        ("model.api_key", None, ["model.api_key"]),
        ("model.api_key", {"a": "${X}"}, ["model.api_key"]),
        ("mcp_servers.gh", {"env": {"GITHUB_TOKEN": "ghp_x"}}, ["mcp_servers.gh.env.GITHUB_TOKEN"]),
        ("mcp_servers.gh", {"env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}}, []),
        ("providers.liste", [{"name": "a", "api_key": "x"}], ["providers.liste.0.api_key"]),
        ("agent.max_turns", 60, []),
        ("plugins.enabled", ["empire"], []),
    ],
)  # fmt: skip
def test_les_secrets_en_clair_d_un_reglage(cle, valeur, attendu):
    assert sr.secrets_en_clair(cle, valeur) == attendu


@pytest.mark.parametrize(
    "valeur",
    ["${OPENROUTER_API_KEY}", "sk-brut-0123456789", "-commence-par-un-tiret"],
)
def test_le_titre_n_ecrit_jamais_la_valeur_d_un_reglage_a_forme_de_secret(valeur):
    titre = titre_hermes(["-p", "poste", "config", "set", "model.api_key", valeur])
    assert valeur not in titre and "OPENROUTER" not in titre and "0123" not in titre
    assert titre == "hermes -p poste config set model.api_key '***'"


def test_le_titre_masque_une_table_qui_porte_un_secret():
    valeur = json.dumps({"env": {"GITHUB_TOKEN": "ghp_brut"}})
    titre = titre_hermes(["-p", "poste", "config", "set", "mcp_servers.gh", valeur])
    assert "ghp_brut" not in titre and "GITHUB_TOKEN" not in titre


def test_le_titre_garde_la_valeur_d_un_reglage_ordinaire():
    titre = titre_hermes(["-p", "poste", "config", "set", "agent.max_turns", "60"])
    assert titre == "hermes -p poste config set agent.max_turns 60"


# Reprise de B3b (manque 2 non tenu) : la forme YAML, en flux ou en bloc, que Hermes ouvre en
# table (hermes_cli/config.py:3158-3176, 3226-3241) ; seul le JSON était ouvert.
@pytest.mark.parametrize(
    "valeur",
    [
        "{env: {GITHUB_TOKEN: ghp_x}}",
        "env:\n  GITHUB_TOKEN: ghp_x\n",
        '{"env": {"GITHUB_TOKEN": "ghp_x"}}',
        "- name: a\n  api_key: ghp_x\n",
        "{env: {GITHUB_TOKEN: ghp_x}",  # illisible : Hermes refuse, le titre ne le redit pas
    ],
)  # fmt: skip
def test_le_titre_masque_une_chaine_que_hermes_ouvre_en_table(valeur):
    argv = ["-p", "poste", "config", "set", "mcp_servers.gh", valeur]
    assert sr.argv_affiche(argv) == [*argv[:-1], sr.MASQUE]
    assert "ghp_x" not in titre_hermes(argv)


def test_le_titre_garde_une_chaine_structuree_sans_secret():
    argv = ["-p", "poste", "config", "set", "mcp_servers.fs", "{command: npx}"]
    assert (
        titre_hermes(argv)
        == "hermes -p poste config set mcp_servers.fs '{command: npx}'"
    )


@pytest.mark.parametrize(
    "cle", ["model.api_key\n", "model.api_key ", "agent.max_turns\r"]
)
def test_le_titre_masque_la_valeur_d_une_cle_qui_porte_un_blanc(cle):
    """Hermes refuse une telle clé (config.py:3409-3410) ; le titre est écrit avant."""
    titre = titre_hermes(["-p", "poste", "config", "set", cle, "sk-PLAIN-1234567890"])
    assert "sk-PLAIN" not in titre and "1234567890" not in titre


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ("{env: {GITHUB_TOKEN: ghp_x}}", {"env": {"GITHUB_TOKEN": "ghp_x"}}),
        ("env:\n  GITHUB_TOKEN: ghp_x\n", {"env": {"GITHUB_TOKEN": "ghp_x"}}),
        ("- a\n- b\n", ["a", "b"]),
        ("GITHUB_TOKEN: ghp_x", {"GITHUB_TOKEN": "ghp_x"}),  # une ligne : ouverte par prudence
        ("sk-x", "sk-x"), ("60", "60"), ("${OPENROUTER_API_KEY}", "${OPENROUTER_API_KEY}"),
        ("'[texte'", "'[texte'"),  # un littéral cité reste une chaîne (config.py:3240-3241)
        ("%x: y", "%x: y"),  # YAML illisible, mais pas de forme structurée : une chaîne
        ("{a: '{b: c}'}", {"a": {"b": "c"}}),  # une chaîne au fond d'une table, ouverte aussi
    ],
)  # fmt: skip
def test_ouvrir_une_valeur_comme_hermes(texte, attendu):
    assert sr.ouvrir(texte) == attendu


def test_ouvrir_une_chaine_structuree_illisible():
    assert sr.ouvrir("{env: {GITHUB_TOKEN: ghp_x}") is sr.ILLISIBLE
    assert sr.ouvrir({"env": "[a, b"}) == {"env": sr.ILLISIBLE}


ESSAIS_DE_FORME = [
    "[1, 2]", "  {a: b}", "-5", "--flag", "a: b", "texte", "", "a\nb", "a:\nb", "x\n- y",
    "x\n-", "# c: d\nx", "a b: c\nd", "clé: valeur\nautre", "x\nk:", "x\n k :", "x\n:",
    "x\n#k:", "ligne\n  - item", "a\n\tb: c", "x\r\nk: v",
]  # fmt: skip


def test_la_forme_structuree_est_celle_du_hermes_installe():
    """`_looks_structured_value`, extraite du code installé (lecture seule, sans importer le
    module : une fonction pure de str), comparée à la règle de la relève sur des cas limites."""
    fichier = CODE_HERMES / "hermes_cli" / "config.py"
    if not fichier.is_file():
        pytest.skip("Hermes n'est pas installé sur cette machine")
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    fonction = next(
        n for n in arbre.body
        if isinstance(n, ast.FunctionDef) and n.name == "_looks_structured_value"
    )  # fmt: skip
    espace: dict = {}
    exec(compile(ast.Module([fonction], []), str(fichier), "exec"), espace)
    for texte in ESSAIS_DE_FORME:
        assert sr.forme_structuree(texte) == espace["_looks_structured_value"](texte), (
            texte
        )


def _affectation(arbre: ast.Module, nom: str) -> ast.expr:
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and any(
            isinstance(c, ast.Name) and c.id == nom for c in noeud.targets
        ):
            return noeud.value
    raise AssertionError(f"{nom} introuvable dans hermes_cli/config.py")


def _chaines(noeud: ast.expr) -> list[str]:
    return [
        n.value
        for n in ast.walk(noeud)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def test_la_regle_est_celle_du_hermes_installe():
    """Lu dans le code installé (lecture seule, sans l'importer) : une mise à jour de Hermes qui
    change la règle fait échouer ce test tant que la relève ne la suit pas."""
    fichier = CODE_HERMES / "hermes_cli" / "config.py"
    if not fichier.is_file():
        pytest.skip("Hermes n'est pas installé sur cette machine")
    texte = fichier.read_text(encoding="utf-8")
    arbre = ast.parse(texte)
    assert sr.CLES_SECRETES == frozenset(
        _chaines(_affectation(arbre, "_SECRET_CONFIG_KEYS"))
    )
    assert sr.SUFFIXES_SECRETS == tuple(
        _chaines(_affectation(arbre, "_SECRET_CONFIG_KEY_SUFFIXES"))
    )
    assert sr.SUFFIXES_NON_SECRETS == tuple(
        _chaines(_affectation(arbre, "_NON_SECRET_KEY_SUFFIXES"))
    )
    assert sr.CLES_DU_ENV == frozenset(
        _chaines(_affectation(arbre, "_ENV_CONFIG_KEYS"))
    )
    assert (
        sr.REFERENCE.pattern == _chaines(_affectation(arbre, "_ENV_PLACEHOLDER_RE"))[0]
    )
    # La feuille, puis la branche du .env (une clé sans point), comme la relève les lit.
    assert 'leaf = key.rsplit(".", 1)[-1].lower().replace("-", "_")' in texte
    assert "key_upper.endswith(('_API_KEY', '_TOKEN', '_SECRET'))" in texte
    assert "key_upper.startswith('TERMINAL_SSH')" in texte
