"""Les réglages à forme de secret : la règle de Hermes v0.22.5, portée telle quelle.

Une clé a la forme d'un secret selon `_is_secret_config_key` (hermes_cli/config.py:2965-2971) :
son dernier segment, en minuscules, « - » lu « _ », est un nom de `_SECRET_CONFIG_KEYS` ou finit
par un suffixe de `_SECRET_CONFIG_KEY_SUFFIXES` (config.py:2952-2958). Une clé sans point du .env
(`_is_env_config_key`, config.py:858-881) est un secret sauf un suffixe de
`_NON_SECRET_KEY_SUFFIXES` (config.py:2959-2961) : c'est le cas d'une clé d'une table imbriquée
(`env: {GITHUB_TOKEN: …}`), que Hermes juge ainsi à l'affichage (`redact_config_value`,
config.py:2974-2990). La seule valeur admise est une référence `${VAR}` (`_ENV_PLACEHOLDER_RE`,
config.py:2962), que Hermes résout au chargement depuis le .env du profil.

La règle est écrite ici, non réglable : un réglage ne doit pas pouvoir l'affaiblir. Un test la
compare au code installé (tests/releve/test_secrets_reglages.py).

Hermes masque la valeur à l'écho de `config set` en gardant quatre caractères de chaque bout
(config.py:3520-3526, agent/redact.py:646-654). La relève n'en écrit aucun : « *** ».

Une chaîne passée à `config set`, Hermes l'ouvre en table ou en liste quand elle en a la forme
(`_looks_structured_value`, config.py:3158-3176 ; yaml.safe_load, config.py:3226-3241), puis
redit la table en clair à son écho si la clé passée n'a pas elle-même la forme d'un secret
(config.py:3520-3526). La relève juge donc la valeur ouverte (`ouvrir`), et l'ouvre plus souvent
que Hermes, par prudence : toute chaîne que YAML lit en table ou en liste, à toute profondeur.
Une chaîne de forme structurée que YAML ne lit pas, Hermes la refuse (config.py:3230-3237) : la
relève la refuse aussi, et ne l'écrit jamais.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import yaml

CLES_SECRETES = frozenset({
    "api_key", "apikey", "key", "token", "access_token", "refresh_token", "id_token",
    "secret", "client_secret", "password", "passwd", "authorization",
    "private_key", "bearer", "jwt",
})  # fmt: skip
SUFFIXES_SECRETS = ("_api_key", "_token", "_secret", "_password", "_key", "_access_key")
SUFFIXES_NON_SECRETS = ("_url", "_host", "_user", "_id", "_domain", "_scheme")
CLES_DU_ENV = frozenset({
    "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "VOICE_TOOLS_OPENAI_KEY",
    "EXA_API_KEY", "PARALLEL_API_KEY", "FIRECRAWL_API_KEY", "FIRECRAWL_API_URL",
    "FIRECRAWL_GATEWAY_URL", "TOOL_GATEWAY_URL", "CONNECTOR_GATEWAY_URL",
    "TOOL_GATEWAY_DOMAIN", "TOOL_GATEWAY_SCHEME",
    "TOOL_GATEWAY_USER_TOKEN", "TAVILY_API_KEY", "PERPLEXITY_API_KEY", "API_SERVER_KEY",
    "BROWSERBASE_API_KEY", "BROWSERBASE_PROJECT_ID", "BROWSER_USE_API_KEY",
    "FAL_KEY", "TELEGRAM_BOT_TOKEN", "DISCORD_BOT_TOKEN",
    "TERMINAL_SSH_HOST", "TERMINAL_SSH_USER", "TERMINAL_SSH_KEY",
    "SUDO_PASSWORD", "SLACK_BOT_TOKEN", "SLACK_APP_TOKEN",
    "GITHUB_TOKEN", "HONCHO_API_KEY",
})  # fmt: skip
REFERENCE = re.compile(r"^\$\{[A-Za-z_][A-Za-z0-9_]*\}$")
MASQUE = "***"

MOTIF = (
    "valeur en clair d'un réglage à forme de secret ; seule une référence ${VAR} est admise "
    "(hermes_cli/config.py:2952-2971, 2962), la valeur va au .env du profil, geste du pilote"
)
MOTIF_ILLISIBLE = (
    "valeur illisible : une chaîne de forme structurée que YAML ne lit pas (Hermes la refuserait, "
    "hermes_cli/config.py:3158-3176, 3226-3237), ou une table trop profonde ou trop grande ; "
    "écrire une table YAML"
)
# Hermes borne sa propre descente à 20 niveaux (redact_config_value, config.py:2979-2980) ; le
# nombre de nœuds borne une table à alias qui se nomme elle-même.
PROFONDEUR_MAX = 20
NOEUDS_MAX = 10_000


class _Illisible:
    """Une valeur que la relève n'a pas pu ouvrir : jamais écrite, toujours refusée ou masquée."""

    def __repr__(self) -> str:
        return "<illisible>"


ILLISIBLE = _Illisible()


class _TropGrande(Exception):
    pass


def _cle_du_env(cle: str) -> bool:
    """`_is_env_config_key` (config.py:871-881) : une clé sans point, à la forme d'un identifiant."""
    if "." in cle:
        return False
    haut = cle.upper()
    return (
        haut in CLES_DU_ENV
        or haut.endswith(("_API_KEY", "_TOKEN", "_SECRET"))
        or haut.startswith("TERMINAL_SSH")
    )


def cle_secrete(cle: str) -> bool:
    """`_is_secret_config_key` de Hermes (config.py:2965-2971)."""
    texte = str(cle)
    feuille = texte.rsplit(".", 1)[-1].lower().replace("-", "_")
    if _cle_du_env(texte):
        return not feuille.endswith(SUFFIXES_NON_SECRETS)
    return feuille in CLES_SECRETES or feuille.endswith(SUFFIXES_SECRETS)


def forme_structuree(texte: str) -> bool:
    """`_looks_structured_value` de Hermes (config.py:3158-3176), portée telle quelle : un test la
    compare à la fonction du code installé."""
    if texte.lstrip()[:1] in ("[", "{"):
        return True
    if "\n" not in texte:
        return False
    for ligne in texte.splitlines():
        item = ligne.strip()
        if item == "-" or item.startswith("- "):
            return True
        tete, sep, _reste = item.partition(": ")
        if sep and tete and " " not in tete and not tete.startswith("#"):
            return True
        if item.endswith(":") and " " not in item[:-1] and item[:-1]:
            return True
    return False


def _ouvrir_chaine(texte: str) -> Any:
    """La table ou la liste que YAML lit dans la chaîne, sinon la chaîne telle quelle (un scalaire,
    même cité, reste la chaîne passée, config.py:3240-3241) ; ILLISIBLE si la chaîne a la forme
    d'une table que YAML ne lit pas."""
    try:
        ouverte = yaml.safe_load(texte)
    except yaml.YAMLError:
        return ILLISIBLE if forme_structuree(texte) else texte
    return ouverte if isinstance(ouverte, (list, dict)) else texte


def _ouvrir(valeur: Any, profondeur: int, budget: list[int]) -> Any:
    budget[0] -= 1
    if budget[0] < 0 or profondeur > PROFONDEUR_MAX:
        raise _TropGrande
    if isinstance(valeur, str):
        ouverte = _ouvrir_chaine(valeur)
        if ouverte is valeur or ouverte is ILLISIBLE:
            return ouverte
        return _ouvrir(ouverte, profondeur + 1, budget)
    if isinstance(valeur, dict):
        return {k: _ouvrir(v, profondeur + 1, budget) for k, v in valeur.items()}
    if isinstance(valeur, list):
        return [_ouvrir(v, profondeur + 1, budget) for v in valeur]
    return valeur


def ouvrir(valeur: Any) -> Any:
    """La valeur telle que Hermes l'écrirait, ouverte par prudence plus souvent que lui : chaque
    chaîne que YAML lit en table ou en liste, à toute profondeur. Une copie neuve, bornée ; une
    valeur trop profonde ou trop grande devient ILLISIBLE."""
    try:
        return _ouvrir(valeur, 0, [NOEUDS_MAX])
    except _TropGrande:
        return ILLISIBLE


def _noeuds(cle: str, valeur: Any, nom: str) -> Iterator[tuple[str, str, Any]]:
    """(chemin pointé, nom nu, valeur) de la clé, puis de chaque clé d'une table ou d'une liste
    imbriquée. Le nom nu est celui que Hermes juge dans une table (redact_config_value)."""
    yield cle, nom, valeur
    if isinstance(valeur, dict):
        for k, v in valeur.items():
            yield from _noeuds(f"{cle}.{k}", v, str(k))
    elif isinstance(valeur, list):
        for i, v in enumerate(valeur):
            yield from _noeuds(f"{cle}.{i}", v, str(i))


def _ouverts(cle: str, valeur: Any) -> Iterator[tuple[str, str, Any]]:
    """Les nœuds de la valeur ouverte (`ouvrir`), jamais ceux de la chaîne brute."""
    return _noeuds(str(cle), ouvrir(valeur), str(cle))


def _secrete(chemin: str, nom: str) -> bool:
    return cle_secrete(chemin) or cle_secrete(nom)


def est_reference(valeur: Any) -> bool:
    return isinstance(valeur, str) and REFERENCE.fullmatch(valeur) is not None


def secrets_en_clair(cle: str, valeur: Any) -> list[str]:
    """Les chemins des réglages à forme de secret dont la valeur n'est pas une référence ${VAR},
    la clé elle-même comprise, puis toute clé d'une table ou d'une liste qu'elle porte, ouverte
    comme Hermes l'ouvrirait (une chaîne de forme structurée devient sa table)."""
    return [
        c
        for c, nom, v in _ouverts(cle, valeur)
        if _secrete(c, nom) and not est_reference(v)
    ]


def illisibles(cle: str, valeur: Any) -> list[str]:
    """Les chemins dont la valeur n'a pas pu être ouverte (MOTIF_ILLISIBLE)."""
    return [c for c, _nom, v in _ouverts(cle, valeur) if v is ILLISIBLE]


def contient_secret(cle: str, valeur: Any) -> bool:
    """Vrai si la clé, ou une clé de la table qu'elle porte (ouverte), a la forme d'un secret."""
    return any(_secrete(c, nom) for c, nom, _ in _ouverts(cle, valeur))


def cle_lisible(cle: str) -> bool:
    """Ni blanc ni caractère de contrôle : Hermes refuse une clé entourée de blancs
    (config.py:3409-3410), et une feuille « api_key\\n » échapperait à la règle des secrets."""
    return bool(cle) and not any(c.isspace() or not c.isprintable() for c in cle)


def _a_masquer(cle: str, valeurs: list[str]) -> bool:
    if not cle_lisible(cle):
        return True
    return any(contient_secret(cle, v) or illisibles(cle, v) for v in valeurs)


def argv_affiche(argv: list[str]) -> list[str]:
    """L'argv à écrire (titre, journal, message d'erreur) : après `config set <clé>`, tout ce qui
    suit devient « *** » quand la clé a la forme d'un secret ou n'est pas lisible, quand la valeur,
    ouverte comme Hermes l'ouvre, porte une clé à forme de secret, ou ne s'ouvre pas."""
    argv = list(argv)
    for i in range(len(argv) - 1):
        if argv[i : i + 2] != ["config", "set"]:
            continue
        reste = argv[i + 2 :]
        cles = [j for j, a in enumerate(reste) if not a.startswith("-")]
        if not cles:
            break
        k = cles[0]
        valeurs = reste[k + 1 :]
        if _a_masquer(reste[k], valeurs):
            return argv[: i + 2 + k + 1] + [MASQUE] * len(valeurs)
        break
    return argv
