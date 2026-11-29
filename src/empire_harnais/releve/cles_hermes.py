"""Les clés `hermes.*` et `organisation.plafond_agents` d'empire.yaml à la relève (A7-10, A7-11 ;
R39, R12, R62).

Poussées (A7-10). Chaque feuille non nulle devient un réglage du plan, `config set`, au nom de
Hermes v0.22.5 (hermes_cli/config_defaults.py) : `hermes.<x>.<f>` vers `<x>.<f>`. Trois bornes :
`hermes.kanban` pour `default` seulement (la configuration racine) ; `hermes.orchestrateur.<y>.<f>`
vers `<y>.<f>`, pour le profil `profils.orchestrateur` seulement ; `organisation.plafond_agents`
vers `kanban.max_in_progress` (hermes_cli/config_defaults.py:1939), pour `default`. Une feuille
nulle ne pose rien : la valeur de Hermes reste. Une table se descend, une liste est une feuille.
`generaux.<profil>.max_turns` vers `agent.max_turns`, pour ce général (et son essai, relevé sous
son nom), au-dessus de `hermes.agent.max_turns` (arbitrage 19 de l'intégration de la vague 2).
`modeles.soldats` vers `delegation.model`, pour chaque général de domaine (jamais le Contrôleur ni
l'orchestratrice) (H6, choix 6 du 16/11).

Relevées, jamais poussées (A7-11). Aucune n'est posée par `config set` :
- `hermes.version_verifiee` : la sortie de `hermes --version` doit la porter ;
- `hermes.constats` : chaque constat non nul se compare à la valeur du code installé, sous
  `<chemins.hermes>/hermes-agent/`, au lieu que donne `LIEUX_CONSTATS` ;
- `hermes.terminal` : une feuille non nulle est refusée, car Hermes recopierait `terminal.*` dans
  le `.env` (hermes_cli/config.py:3510-3513), que le retour arrière ne restaure pas ;
- `hermes.environnement` : chaque variable devient un geste du pilote, nom et valeur ; la poser
  demanderait d'écrire le `.env` ou un service de démarrage, la comparer de lire le `.env` ou
  l'environnement du processus, deux gestes interdits. Un nom à forme de secret est refusé.

`hermes.cartes` n'est pas lue ici (A7-12) : elle règle `hermes kanban create`, carte par carte, et
aucune clé de `config.yaml` ne la porte ; son lecteur naturel est l'instanciation des playbooks.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.releve.secrets_unis import Regles, cle_secrete

# Les sections poussées dans tout profil relevé, par leur nom pointé entier (R39, règle 5).
# V2-6 : `hermes.compression` (compression du contexte) ; V2-7 : `hermes.skills` (dossiers de
# skills). Une feuille nulle ne pose rien.
POUSSEES_PARTOUT = (
    "hermes.agent",
    "hermes.checkpoints",
    "hermes.compression",
    "hermes.delegation",
    "hermes.goals",
    "hermes.plugins",
    "hermes.skills",
    "hermes.tool_loop_guardrails",
)
CLE_KANBAN = "hermes.kanban"
CLE_ORCHESTRATEUR = "hermes.orchestrateur"
CLE_PLAFOND = "organisation.plafond_agents"
CLE_VERSION = "hermes.version_verifiee"
CLE_CONSTATS = "hermes.constats"
CLE_TERMINAL = "hermes.terminal"
CLE_ENVIRONNEMENT = "hermes.environnement"
# H6 (choix 6 du 16/11) : le modèle des soldats vers delegation.model des généraux de domaine.
CLE_SOLDATS = "modeles.soldats"
CLE_DELEGATION_MODELE = "delegation.model"
PROFIL_RACINE = "default"
MOTIF_TERMINAL = "Hermes le recopierait dans le .env (hermes_cli/config.py:3510-3513)"

# Le lieu de chaque constat dans le code installé de Hermes v0.22.5 : (fichier relatif à
# `<chemins.hermes>/hermes-agent/`, constante de module). Relus le 11/11 :
LIEUX_CONSTATS = {
    # hermes_cli/goals.py:52 : DEFAULT_GATE_MAX_RETRIES = 3
    "goal_gate_relances": ("hermes_cli/goals.py", "DEFAULT_GATE_MAX_RETRIES"),
    # hermes_cli/goals.py:51 : DEFAULT_GATE_TIMEOUT_SECONDS = 300
    "goal_gate_delai_s": ("hermes_cli/goals.py", "DEFAULT_GATE_TIMEOUT_SECONDS"),
    # hermes_cli/goals.py:39 : _JUDGE_RESPONSE_SNIPPET_CHARS = 4000 (la réponse lue par le juge)
    "juge_fenetre_caracteres": ("hermes_cli/goals.py", "_JUDGE_RESPONSE_SNIPPET_CHARS"),
    # hermes_cli/kanban_db.py:114 : BLOCK_RECURRENCE_LIMIT = 2 (PO-10, H4-9)
    "boucle_blocage": ("hermes_cli/kanban_db.py", "BLOCK_RECURRENCE_LIMIT"),
    # hermes_cli/kanban_db.py:135 : KANBAN_ATTACHMENT_MAX_BYTES = 25 * 1024 * 1024
    "pieces_jointes_max_octets": (
        "hermes_cli/kanban_db.py",
        "KANBAN_ATTACHMENT_MAX_BYTES",
    ),
}
_VERSION = re.compile(r"v?(\d+\.\d+\.\d+)")


def _valeur(reglages: dict[str, Any], cle: str) -> Any:
    return config.valeur(reglages, cle, None)


def feuilles(valeur: Any, prefixe: str = "") -> dict[str, Any]:
    """Les feuilles d'une table : une table se descend, une liste est une feuille."""
    if not isinstance(valeur, dict):
        return {prefixe: valeur} if prefixe else {}
    sortie: dict[str, Any] = {}
    for cle, v in valeur.items():
        chemin = f"{prefixe}.{cle}" if prefixe else str(cle)
        sortie.update(feuilles(v, chemin) if isinstance(v, dict) else {chemin: v})
    return sortie


def a_plat(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les réglages d'un manifeste, à plat : une valeur table se descend sous sa clé
    (`auxiliary.goal_judge: {model: x}` vaut `auxiliary.goal_judge.model: x`), une liste est une
    feuille (C1, J3)."""
    sortie: dict[str, Any] = {}
    for cle, valeur in reglages.items():
        if isinstance(valeur, dict):
            sortie.update(feuilles(valeur, str(cle)))
        else:
            sortie[str(cle)] = valeur
    return sortie


def _poser(
    sortie: dict[str, tuple[Any, str]], valeur: Any, prefixe: str, source: str
) -> None:
    for cle, v in feuilles(valeur, prefixe).items():
        if v is not None:
            sortie[cle] = (v, source)


def _tours_du_general(reglages: dict[str, Any], nom: str) -> Any:
    """`generaux.<nom>.max_turns`, `None` s'il n'est pas posé."""
    generaux = _valeur(reglages, "generaux")
    entree = generaux.get(nom) if isinstance(generaux, dict) else None
    return entree.get("max_turns") if isinstance(entree, dict) else None


def _general_de_domaine(reglages: dict[str, Any], nom: str) -> bool:
    generaux = _valeur(reglages, "generaux")
    if not isinstance(generaux, dict):
        return False
    if nom not in {normaliser_profil(str(g)) for g in generaux}:
        return False
    controleur = config.valeur(reglages, "profils.controleur", "controleur")
    orchestrateur = config.valeur(
        reglages, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
    )
    exclus = {normaliser_profil(str(controleur)), normaliser_profil(str(orchestrateur))}
    return nom not in exclus


def poussees(reglages: dict[str, Any], profil: str) -> dict[str, tuple[Any, str]]:
    """{clé de Hermes : (valeur, clé d'empire.yaml qui la porte)} pour ce profil."""
    nom = normaliser_profil(profil)
    sortie: dict[str, tuple[Any, str]] = {}
    for cle in POUSSEES_PARTOUT:
        _poser(sortie, _valeur(reglages, cle), cle.split(".", 1)[1], cle)
    # Arbitrage 19 de l'intégration de la vague 2 : le plafond de tours d'un général (PI-2) se lit
    # dans generaux.<g>.max_turns, plus précis que hermes.agent.max_turns, qu'il remplace.
    tours = _tours_du_general(reglages, nom)
    if tours is not None:
        sortie["agent.max_turns"] = (tours, f"generaux.{nom}.max_turns")
    soldats = _valeur(reglages, CLE_SOLDATS)
    if soldats is not None and _general_de_domaine(reglages, nom):
        sortie[CLE_DELEGATION_MODELE] = (soldats, CLE_SOLDATS)
    if nom == PROFIL_RACINE:
        _poser(sortie, _valeur(reglages, CLE_KANBAN), "kanban", CLE_KANBAN)
        plafond = _valeur(reglages, CLE_PLAFOND)
        if plafond is not None:
            sortie["kanban.max_in_progress"] = (plafond, CLE_PLAFOND)
    orchestrateur = config.valeur(  # N01 : par sa clé, son défaut au socle
        reglages, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
    )
    if nom == normaliser_profil(str(orchestrateur)):
        _poser(sortie, _valeur(reglages, CLE_ORCHESTRATEUR), "", CLE_ORCHESTRATEUR)
    return sortie


def conflits(
    pousses: dict[str, tuple[Any, str]], reglages_manifeste: dict[str, Any]
) -> list[str]:
    """Une feuille poussée que le manifeste pose aussi, à une autre valeur : la clé nommée, jamais
    les valeurs."""
    return [
        f"reglages : {cle} : le manifeste la pose à une autre valeur que {source} "
        "d'empire.yaml ; une seule source par réglage"
        for cle, (valeur, source) in pousses.items()
        if cle in reglages_manifeste and reglages_manifeste[cle] != valeur
    ]


def _texte(valeur: Any) -> str:
    return "absente" if valeur is None else json.dumps(valeur, ensure_ascii=False)


def lignes_poussees(
    pousses: dict[str, tuple[Any, str]], au_releve: dict[str, Any]
) -> list[str]:
    """Pour chaque feuille poussée : sa valeur dans empire.yaml et au relevé, « inchangée » ou de
    quoi à quoi."""
    if not pousses:
        return []
    lignes = [
        "Réglages poussés par empire.yaml (A7-10), valeur au relevé et dans empire.yaml :"
    ]
    for cle, (valeur, source) in pousses.items():
        avant = au_releve.get(cle)
        if avant == valeur:
            lignes.append(f"  {cle} : {_texte(valeur)} ({source}), inchangée au relevé")
        else:
            lignes.append(
                f"  {cle} : de {_texte(avant)} au relevé à {_texte(valeur)} ({source})"
            )
    return lignes


# ---------------------------------------------------------------- A7-11 : relevées


def _evaluer(noeud: ast.AST) -> int | float:
    """Une expression arithmétique de constantes (`25 * 1024 * 1024`), rien d'autre."""
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, (int, float)):
        return noeud.value
    if isinstance(noeud, ast.UnaryOp) and isinstance(noeud.op, ast.USub):
        return -_evaluer(noeud.operand)
    if isinstance(noeud, ast.BinOp):
        a, b = _evaluer(noeud.left), _evaluer(noeud.right)
        operations = {ast.Mult: a * b, ast.Add: a + b, ast.Sub: a - b}
        for genre, resultat in operations.items():
            if isinstance(noeud.op, genre):
                return resultat
    raise ValueError("expression non constante")


def valeur_installee(code_hermes: Path, fichier: str, nom: str) -> tuple[Any, str]:
    """(valeur, `fichier:ligne`) de la constante `nom` au premier niveau du fichier ; lève
    LookupError si le fichier ou la constante manque."""
    chemin = Path(code_hermes) / fichier
    if not chemin.is_file():
        raise LookupError(f"{fichier} introuvable sous {code_hermes}")
    motif = re.compile(rf"^{re.escape(nom)}\s*(?::[^=]+)?=\s*(.+?)\s*(?:#.*)?$")
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        m = motif.match(ligne)
        if m:
            try:
                return _evaluer(
                    ast.parse(m.group(1), mode="eval").body
                ), f"{fichier}:{numero}"
            except (SyntaxError, ValueError):
                raise LookupError(
                    f"{fichier}:{numero} : {nom} n'est pas une constante"
                ) from None
    raise LookupError(f"{nom} absente de {fichier}")


def _version(attendue: Any, lire_version: Callable[[], str]) -> list[str]:
    try:
        sortie = lire_version()
    except (
        Exception
    ) as e:  # la commande introuvable ou refusée : un manque, jamais une panne
        return [
            f"{CLE_VERSION} : {attendue} attendue, version installée illisible ({e})"
        ]
    trouvee = _VERSION.search(sortie or "")
    installee = trouvee.group(1) if trouvee else "illisible"
    if installee != str(attendue).lstrip("v"):
        return [
            f"{CLE_VERSION} : {attendue} attendue, {installee} installée (hermes --version)"
        ]
    return []


def _constats(constats: Any, code_hermes: Path) -> list[str]:
    manques = []
    for nom, attendu in (constats or {}).items():
        if attendu is None:
            continue
        cle = f"{CLE_CONSTATS}.{nom}"
        lieu = LIEUX_CONSTATS.get(nom)
        if lieu is None:
            manques.append(f"{cle} : aucun lieu connu dans le code de Hermes v0.22.5")
            continue
        try:
            installee, ou = valeur_installee(code_hermes, *lieu)
        except LookupError as e:
            manques.append(f"{cle} : non comparé, {e}")
            continue
        if installee != attendu:
            manques.append(
                f"{cle} : {attendu} dans empire.yaml, {installee} au code ({ou})"
            )
    return manques


def _terminal(terminal: Any) -> list[str]:
    return [
        f"{CLE_TERMINAL}.{cle} : {MOTIF_TERMINAL} ; la relève ne pose aucun réglage terminal.*"
        for cle, v in feuilles(terminal).items()
        if v is not None
    ]


def _environnement(
    environnement: Any, profil: str, regles: Regles
) -> tuple[list[str], list[str]]:
    manques, gestes = [], []
    for nom, valeur in (environnement or {}).items():
        if cle_secrete(str(nom), str(nom), regles):
            manques.append(
                f"{CLE_ENVIRONNEMENT}.{nom} : nom à forme de secret, refusé ; une valeur secrète "
                "ne passe jamais par empire.yaml (le .env du profil, geste du pilote)"
            )
        elif valeur is not None:
            gestes.append(
                f"{nom}={valeur} : à poser par le pilote dans l'environnement de la passerelle de "
                f"{profil} (le .env du profil) ; la relève ne la pose ni ne la compare"
            )
    return manques, gestes


def gestes_environnement(
    reglages: dict[str, Any], profil: str, regles: Regles
) -> list[str]:
    return _environnement(_valeur(reglages, CLE_ENVIRONNEMENT), profil, regles)[1]


def controler(
    reglages: dict[str, Any],
    profil: str,
    code_hermes: Path,
    lire_version: Callable[[], str],
    regles: Regles,
) -> tuple[list[str], list[str]]:
    """(manques, gestes du pilote) des quatre clés relevées. `hermes --version` n'est lancé que si
    `hermes.version_verifiee` est posée."""
    manques: list[str] = []
    version = _valeur(reglages, CLE_VERSION)
    if version is not None:
        manques += _version(version, lire_version)
    manques += _constats(_valeur(reglages, CLE_CONSTATS), code_hermes)
    manques += _terminal(_valeur(reglages, CLE_TERMINAL))
    refus, gestes = _environnement(_valeur(reglages, CLE_ENVIRONNEMENT), profil, regles)
    return manques + refus, gestes
