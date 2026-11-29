"""Les crochets ajoutés au flux par B5 et B5b : un appel de modèle et une réponse d'approbation.

post_api_request (agent/turn_response_intake.py:67-97) : la charge porte aussi le texte de la
réponse et les arguments des appels d'outils (`response`, `assistant_message`,
agent/api_request_hooks.py:142-162). Seuls `model` (ou, à défaut, `response_model`),
`provider`, `usage` et `api_duration` sont lus. `provider` est le fournisseur configuré de
l'appel (turn_response_intake.py:76) : il va au champ `fournisseur` (R45, tranché par le
pilote), s'il a la forme d'un identifiant court ; `upstream_provider`, qui vit dans `response`
avec le texte (api_request_hooks.py:149-152), n'est jamais lu. `usage` est le résumé de
CanonicalUsage (agent/api_request_hooks.py:35-48 ; agent/usage_pricing.py:66-81) : il n'a aucun
coût, `raw_usage` en est retiré ; le coût n'est donc jamais donné par ce crochet. Depuis J2
(A4-8), l'observateur (flux/crochets.py) le calcule à partir des catégories de `usage` et d'une
table de prix (`empire_harnais.evaluateur`) ; sans prix, `cout_usd` reste absent, jamais zéro.
`duree_ms` vient de `api_duration` : une durée n'est pas un contenu (R45).

post_approval_response (website/docs/developer-guide/observer-hooks.md:210-228 ;
website/docs/user-guide/features/hooks.md:1498-1499) : la charge porte aussi `command` et
`description`, jamais lus. Seuls `choice` (le statut), `pattern_key` (l'outil, par motif) et
`decided_by` (le type : humain ou juge automatique) le sont, et aucun n'est recopié tel quel.
Le crochet ne part que si une personne ou le juge automatique répond. Ses émetteurs dans
v0.22.5 : le panneau de la CLI de la porte commune (tools/approval.py:916, atteint par
`_run_approval_gate`, tools/approval.py:968, puis `_human_decision`) et ceux de
tools/approval_prompt.py:252, 360 ; la passerelle (tools/approval_gateway_wait.py:95, 234) ; le
juge (tools/approval_smart.py:169) ; l'écriture d'un fichier d'instructions protégé, au panneau
de la CLI (pattern_key protected_instruction_file, tools/file_tools_write_guards.py:330, 335 ;
par la passerelle, approval_gateway_wait.py:95). L'écriture de la config SSH n'a pas d'émetteur
propre : elle passe par la porte commune (pattern_key ssh_config_write,
tools/file_tools_write_guards.py:389-401), donc par approval.py:916 ou par la passerelle
(correction de B5b : B5 citait la ligne 335 pour elle).

Limite de R23 : faire arriver au flux un refus sans personne est impossible par ce crochet,
voici pourquoi. En cron (HERMES_CRON_SESSION), en -q (HERMES_SINGLE_QUERY_SESSION, donc chaque
worker du Tableau, hermes_cli/cli_single_query.py:488-497) et sur une plateforme sans personne
(webhook, api_server : tools/approval_context.py:175-186), le garde rend son refus sans émettre
aucun crochet : `_denied` pour execute_code (tools/approval.py:1247-1253), `_blocked` pour
computer_use, les règles de plugins et l'écriture de la config SSH (approval.py:1004-1013, et
1026 sans personne ni passerelle). Figé par tests/flux/test_hermes_reel.py : 0 ligne de cette
source en cron, en -q et en webhook.

La parade, branchée par B5b : `refus_sans_personne` reconnaît le refus d'execute_code dans le
résultat que voit post_tool_call, et `_statut_hermes_outil` (flux/crochets.py) l'écrit alors
« bloque ». Seul le garde met `user_summary` dans ce résultat (`_error_result`,
tools/code_execution_tool.py:530-535, appelé avec lui aux seules lignes 773-777) ; `_denied` le pose
toujours (tools/approval.py:541-547). Les refus `_blocked` (computer_use, règles de plugins,
config SSH) n'ont aucune clé sûre et restent « erreur ».
"""

from __future__ import annotations

import fnmatch
import json
import math
from typing import Any

from empire_harnais import config
from empire_harnais.flux.ecrire import IDENTIFIANT, MODELE

STATUT_APPEL = (
    "ok"  # le crochet ne part qu'après une réponse réussie (observer-hooks.md:138)
)
INCONNU = "inconnu"


def _entier_positif(valeur: Any) -> int | None:
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        return None
    return valeur if valeur >= 0 else None


def _duree_ms(secondes: Any) -> int | None:
    """`api_duration` est en secondes (turn_response_intake.py:80-82)."""
    if isinstance(secondes, bool) or not isinstance(secondes, (int, float)):
        return None
    if not math.isfinite(secondes) or secondes < 0:
        return None
    return int(round(secondes * 1000))


def _modele(charge: dict[str, Any]) -> str | None:
    """Le premier nom de modèle à la forme du flux (ecrire.MODELE) : un nom hors forme est laissé
    de côté, plutôt que de faire refuser toute la ligne et perdre ses tokens."""
    for cle in ("model", "response_model"):
        valeur = charge.get(cle)
        if isinstance(valeur, str) and MODELE.fullmatch(valeur.strip()):
            return valeur.strip()
    return None


def _fournisseur(charge: dict[str, Any]) -> str | None:
    """`provider`, s'il a la forme d'un identifiant du flux ; laissé de côté sinon."""
    valeur = charge.get("provider")
    if isinstance(valeur, str) and IDENTIFIANT.fullmatch(valeur.strip()):
        return valeur.strip()
    return None


def depuis_post_api_request(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    """Modèle, fournisseur, tokens et durée d'un appel de modèle ; rien d'autre n'est lu."""
    del reglages
    evenement: dict[str, Any] = {
        "type": "appel_modele",
        "statut": STATUT_APPEL,
        "source": "post_api_request",
    }
    modele = _modele(charge)
    if modele is not None:
        evenement["modele"] = modele
    fournisseur = _fournisseur(charge)
    if fournisseur is not None:
        evenement["fournisseur"] = fournisseur
    usage = charge.get("usage")
    if isinstance(usage, dict):
        # tokens_entree suit prompt_tokens (entrée, plus cache lu et écrit), comme sessions.py.
        entree = _entier_positif(usage.get("prompt_tokens"))
        sortie = _entier_positif(usage.get("output_tokens"))
        if entree is not None:
            evenement["tokens_entree"] = entree
        if sortie is not None:
            evenement["tokens_sortie"] = sortie
    duree = _duree_ms(charge.get("api_duration"))
    if duree is not None:
        evenement["duree_ms"] = duree
    return evenement


def _outil_du_pattern_key(pattern_key: Any, table: Any) -> str | None:
    """L'outil dont le motif le plus long reconnaît `pattern_key` ; None sans motif."""
    if not isinstance(pattern_key, str) or not isinstance(table, list):
        return None
    retenu: tuple[int, str] | None = None
    for entree in table:
        if not isinstance(entree, dict):
            continue
        motif, outil = entree.get("motif"), entree.get("outil")
        if not (isinstance(motif, str) and isinstance(outil, str)):
            continue
        if fnmatch.fnmatchcase(pattern_key, motif) and (
            retenu is None or len(motif) > retenu[0]
        ):
            retenu = (len(motif), outil)
    return retenu[1] if retenu else None


def _type_approbation(charge: dict[str, Any], types: Any) -> str:
    """`decided_by` absent : une personne (ou personne) ; aux_llm : le juge ; autre sinon."""
    types = types if isinstance(types, dict) else {}
    if "decided_by" not in charge:
        cle = "humain"
    else:
        cle = "aux_llm" if charge.get("decided_by") == "aux_llm" else "autre"
    return types.get(cle, f"approbation_{cle}")


def depuis_post_approval_response(
    charge: dict[str, Any], reglages: dict[str, Any]
) -> dict[str, Any]:
    """Le statut tiré de `choice`, l'outil de `pattern_key`, le type de `decided_by`."""
    statuts = config.valeur(reglages, "flux.statuts_approbation", {})
    choix = charge.get("choice")
    statut = statuts.get(choix, INCONNU) if isinstance(choix, str) else INCONNU
    evenement: dict[str, Any] = {
        "type": _type_approbation(
            charge, config.valeur(reglages, "flux.types_approbation", {})
        ),
        "statut": statut,
        "source": "post_approval_response",
    }
    outil = _outil_du_pattern_key(
        charge.get("pattern_key"),
        config.valeur(reglages, "flux.outils_approbation", []),
    )
    if outil is not None:
        evenement["outil"] = outil
    return evenement


def _objet(resultat: Any) -> dict | None:
    """Le résultat d'un outil lu comme objet JSON ; None s'il n'en est pas un (sans lever)."""
    if isinstance(resultat, str):
        try:
            resultat = json.loads(resultat)
        except (ValueError, RecursionError):
            return None
    return resultat if isinstance(resultat, dict) else None


def refus_par_message(resultat: Any, prefixes: Any) -> bool:
    """Vrai si la clé `error` du résultat commence par l'un des préfixes de refus
    (`flux.prefixes_refus`, « BLOCKED » : la marque des gabarits de refus de Hermes,
    tools/approval.py:618-620, 712-760, 788-793 ; tools/file_tools_write_guards.py:273, 379).
    Comparaison exacte en tête, sensible à la casse ; rien n'est recopié ; un résultat illisible
    ou sans `error` textuel rend faux, sans lever (W2, R23)."""
    objet = _objet(resultat)
    erreur = objet.get("error") if objet is not None else None
    if not isinstance(erreur, str) or not isinstance(prefixes, (list, tuple)):
        return False
    return any(isinstance(p, str) and p and erreur.startswith(p) for p in prefixes)


OUTIL_SANS_PERSONNE = "execute_code"


def refus_sans_personne(outil: Any, resultat: Any) -> bool:
    """Vrai si ce résultat de l'outil est un refus du garde d'execute_code : un objet JSON au
    statut "error" qui porte un `user_summary` non vide (docstring du module). Il couvre le refus
    sans personne (le but) et celui d'une personne (qui a aussi sa ligne par
    post_approval_response). Seuls le type et la présence des clés comptent : rien n'est
    recopié ; un résultat illisible rend faux, sans lever."""
    if outil != OUTIL_SANS_PERSONNE:
        return False
    if isinstance(resultat, str):
        try:
            resultat = json.loads(resultat)
        except (ValueError, RecursionError):
            return False
    if not isinstance(resultat, dict) or resultat.get("status") != "error":
        return False
    resume = resultat.get("user_summary")
    return isinstance(resume, str) and bool(resume.strip())
