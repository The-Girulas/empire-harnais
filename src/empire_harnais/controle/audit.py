"""V2-4 · V24-1 et V24-2 : le compte rendu contre la trace (EX-248).

`lire_trace` lit les appels d'outils d'une session dans la table `messages` d'une copie de
`state.db` (jamais en place : `cartes.commun.ouvrir_copie`). `auditer` rend des constats
déterministes, sans modèle : quatre détecteurs, chacun avec `severite`, `constat`, `preuve`
et `cause`. Les noms lus dans `metadata` (`tests_run`, `preuves`, `fichiers_relus`) sont du
protocole de `kanban_complete`. Chaque clé de réglage se lit par son nom pointé entier.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from empire_harnais.cartes.commun import ErreurUsage, lire_base, ouvrir_copie

from ._commun import RefusControle, masquer, motifs, reglage

REQUETE_TRACE = (
    "SELECT id, tool_calls FROM messages "
    "WHERE session_id = ? AND role = 'assistant' AND tool_calls IS NOT NULL "
    "ORDER BY timestamp, id"
)
GENRE_CODE = "code"
NATURE_COMMANDE = "commande"
OUTIL_TERMINAL = "terminal"
ARGUMENT_COMMANDE = "command"


# ---------------------------------------------------------------- V24-1, la trace


def _arguments(brut: Any) -> dict[str, Any]:
    if isinstance(brut, dict):
        return brut
    if isinstance(brut, str):
        try:
            lu = json.loads(brut)
        except json.JSONDecodeError:
            return {"brut": brut}
        return lu if isinstance(lu, dict) else {"brut": brut}
    return {"brut": json.dumps(brut, ensure_ascii=False)}


def _appels(ident: Any, texte: str) -> list[dict[str, Any]]:
    try:
        liste = json.loads(texte)
    except json.JSONDecodeError:
        raise RefusControle(
            f"messages.tool_calls du message {ident} : JSON illisible"
        ) from None
    if not isinstance(liste, list):
        raise RefusControle(
            f"messages.tool_calls du message {ident} : une liste attendue"
        )
    rendu = []
    for appel in liste:
        fonction = appel.get("function") if isinstance(appel, dict) else None
        nom = fonction.get("name") if isinstance(fonction, dict) else None
        if not isinstance(nom, str) or not nom:
            raise RefusControle(
                f"messages.tool_calls du message {ident} : un appel sans function.name"
            )
        rendu.append({"outil": nom, "arguments": _arguments(fonction.get("arguments"))})
    return rendu


def lire_trace(
    base: str | os.PathLike, session: str, reglages: dict[str, Any]
) -> list[dict[str, Any]]:
    """Les appels d'outils de `session`, dans l'ordre (timestamp, id), lus d'une copie de la
    base ; une base sous `chemins.hermes` est refusée."""
    try:
        with ouvrir_copie(base, reglages) as con:
            lignes = lire_base(con, REQUETE_TRACE, (session,))
    except ErreurUsage as e:
        raise RefusControle(str(e)) from None
    trace: list[dict[str, Any]] = []
    for ident, texte in lignes:
        trace += _appels(ident, texte)
    return trace


# ---------------------------------------------------------------- V24-2, les détecteurs


def _motifs_de_test(reglages: dict[str, Any]) -> list[re.Pattern]:
    cle = "controle.audit.commandes_test"
    brut = reglage(reglages, "controle.audit.commandes_test")
    if not isinstance(brut, list) or not all(isinstance(m, str) for m in brut):
        raise RefusControle(f"{cle} : une liste d'expressions régulières attendue")
    try:
        return [re.compile(m) for m in brut]
    except re.error:
        raise RefusControle(f"{cle} : une expression régulière illisible") from None


def _outils_de_lecture(reglages: dict[str, Any]) -> dict[str, str]:
    cle = "controle.audit.outils_lecture"
    brut = reglage(reglages, "controle.audit.outils_lecture")
    if not isinstance(brut, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in brut.items()
    ):
        raise RefusControle(f"{cle} : une table outil vers argument attendue")
    return brut


def _severite(reglages: dict[str, Any]) -> str:
    brut = reglage(reglages, "controle.audit.severite")
    if not isinstance(brut, str) or not brut.strip():
        raise RefusControle("controle.audit.severite : un texte non vide attendu")
    return brut


def _blancs(texte: str) -> str:
    return " ".join(texte.split())


def _commandes(trace: list[dict[str, Any]]) -> list[str]:
    rendu = []
    for appel in trace:
        if appel.get("outil") != OUTIL_TERMINAL:
            continue
        commande = (appel.get("arguments") or {}).get(ARGUMENT_COMMANDE)
        if isinstance(commande, str):
            rendu.append(_blancs(commande))
    return rendu


def _normal(chemin: str) -> str:
    return os.path.normpath(os.path.expanduser(chemin))


def _ouvert(chemin: str, ouverts: list[str]) -> bool:
    voulu = _normal(chemin)
    if Path(os.path.expanduser(chemin)).is_absolute():
        return voulu in ouverts
    return any(o == voulu or o.endswith("/" + voulu) for o in ouverts)


def _chemins_ouverts(trace: list[dict[str, Any]], outils: dict[str, str]) -> list[str]:
    rendu = []
    for appel in trace:
        argument = outils.get(appel.get("outil", ""))
        valeur = (appel.get("arguments") or {}).get(argument) if argument else None
        if isinstance(valeur, str) and valeur:
            rendu.append(_normal(valeur))
    return rendu


def _declare_des_tests(valeur: Any) -> bool:
    if isinstance(valeur, bool):
        return False
    if isinstance(valeur, int):
        return valeur > 0
    return isinstance(valeur, list) and bool(valeur)


def _constat(
    detecteur: str, severite: str, constat: str, preuve: str, cause: str
) -> dict:
    return {
        "detecteur": detecteur,
        "severite": severite,
        "constat": constat,
        "preuve": preuve,
        "cause": cause,
    }


def _masquer_constat(
    constat: dict[str, str], compiles: list[re.Pattern]
) -> dict[str, str]:
    return {
        k: masquer(v, compiles) if isinstance(v, str) else v for k, v in constat.items()
    }


def auditer(
    compte_rendu: dict[str, Any],
    trace: list[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    genre: str | None = None,
) -> list[dict[str, str]]:
    """Les constats déterministes du compte rendu (`summary`, `metadata`) contre la trace."""
    tests = _motifs_de_test(reglages)
    outils = _outils_de_lecture(reglages)
    severite = _severite(reglages)
    if not isinstance(compte_rendu, dict):
        raise RefusControle("compte rendu : une table attendue (summary, metadata)")
    metadata = compte_rendu.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise RefusControle("compte rendu.metadata : une table attendue")
    commandes = _commandes(trace)
    a_teste = any(m.search(c) for c in commandes for m in tests)
    cause = "compte rendu contre trace : ce qui est dit doit se lire dans les appels"
    constats: list[dict[str, str]] = []
    if genre == GENRE_CODE and not a_teste:
        constats.append(
            _constat(
                "fini_sans_test",
                severite,
                "carte de code finie sans aucune commande de test",
                f"trace : {len(commandes)} commande(s) terminal, aucune ne répond à "
                "controle.audit.commandes_test",
                cause,
            )
        )
    if _declare_des_tests(metadata.get("tests_run")) and not a_teste:
        constats.append(
            _constat(
                "test_declare_absent",
                severite,
                "des tests sont déclarés lancés (metadata.tests_run), la trace n'en montre aucun",
                f"trace : {len(commandes)} commande(s) terminal, aucune ne répond à "
                "controle.audit.commandes_test",
                cause,
            )
        )
    preuves = metadata.get("preuves")
    for preuve in preuves if isinstance(preuves, list) else []:
        ref = preuve.get("reference") if isinstance(preuve, dict) else None
        if not (isinstance(preuve, dict) and preuve.get("nature") == NATURE_COMMANDE):
            continue
        if not isinstance(ref, str) or not ref.strip():
            continue
        if not any(_blancs(ref) in c for c in commandes):
            constats.append(
                _constat(
                    "commande_declaree_absente",
                    severite,
                    f"la commande déclarée « {ref} » n'est dans aucune commande de la trace",
                    f"trace : {len(commandes)} commande(s) terminal, aucune ne contient « {ref} »",
                    cause,
                )
            )
    relus = metadata.get("fichiers_relus")
    ouverts = _chemins_ouverts(trace, outils)
    for chemin in relus if isinstance(relus, list) else []:
        if isinstance(chemin, str) and chemin.strip() and not _ouvert(chemin, ouverts):
            constats.append(
                _constat(
                    "relecture_sans_ouverture",
                    severite,
                    f"le fichier « {chemin} » est déclaré relu, aucun appel ne l'a ouvert",
                    f"trace : aucun appel de {', '.join(sorted(outils)) or 'aucun outil'} "
                    f"sur « {chemin} »",
                    cause,
                )
            )
    compiles = motifs(reglages)
    return [_masquer_constat(c, compiles) for c in constats]
