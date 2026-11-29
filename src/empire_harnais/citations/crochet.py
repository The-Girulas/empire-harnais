"""La vérification d'un registre de faits après chaque écriture (PI-9 E3 ; arbitrage 17).

Le plugin `empire` enregistre `Crochet.transform_tool_result`. Après un `write_file` ou un
`patch` réussi, chaque fichier écrit qui répond à un motif de `citations.registres` (des motifs
`fnmatch` de chemins absolus, `~` développé ; défaut `[]`, la règle éteinte) passe par
`verifier` (C5), avec les zones interdites des réglages. Un registre où un fait est refusé, ou
qui n'en porte aucun, fait joindre au résultat de l'outil, sous la clé `citations_empire`, la
ligne de bilan et une ligne par fait refusé : jamais le texte d'une source, d'un fait ou d'une
citation (C5-8). Un registre vérifié ne joint rien.

Le résultat de l'outil est un objet JSON (la forme de Hermes pour `write_file` et `patch`) :
toutes ses clés restent. Hermes garde le premier texte que rend un `transform_tool_result`
(model_tools.py:849-866) : après l'avis du diagnostic (C11) ou le rappel du carnet (V2-6) sur le
même résultat, le bilan n'est pas joint ; il est toujours dit au journal de ce module.

Lecture seule ; ne lève jamais.
"""

from __future__ import annotations

import fnmatch
import json
import logging
import os
from typing import Any

from empire_harnais import config

from .sources import zones_interdites
from .verification import verifier

logger = logging.getLogger(__name__)

CLE_REGISTRES = "citations.registres"
CLE_RESULTAT = "citations_empire"
OUTILS = ("write_file", "patch")


def motifs(reglages: dict[str, Any]) -> list[str]:
    """Les motifs de `citations.registres`, `~` développé ; une valeur mal formée lève."""
    brut = config.valeur(reglages, CLE_REGISTRES, None)
    if brut is None:
        return []
    if not isinstance(brut, list) or not all(isinstance(m, str) and m for m in brut):
        raise ValueError(f"{CLE_REGISTRES} : une liste de motifs de chemins attendue")
    return [os.path.expanduser(m) for m in brut]


def chemins_ecrits(tool_name: Any, args: Any) -> list[str]:
    """Les fichiers qu'un `write_file` ou un `patch` écrit : `path`, ou les chemins d'un patch
    au format V4A (`*** Add File:`, `*** Update File:`)."""
    if tool_name not in OUTILS or not isinstance(args, dict):
        return []
    chemins = [args["path"]] if isinstance(args.get("path"), str) else []
    texte = args.get("patch")
    for ligne in texte.splitlines() if isinstance(texte, str) else []:
        for tete in ("*** Add File:", "*** Update File:"):
            if ligne.startswith(tete):
                chemins.append(ligne[len(tete) :].strip())
    return [c for c in chemins if c]


def registres_a_verifier(reglages: dict[str, Any], ecrits: list[str]) -> list[str]:
    voulus = motifs(reglages)
    rendu = []
    for brut in ecrits:
        chemin = os.path.realpath(os.path.expanduser(brut))
        if any(fnmatch.fnmatchcase(chemin, m) for m in voulus) and chemin not in rendu:
            rendu.append(chemin)
    return rendu


def bilan(rapport: dict[str, Any]) -> str | None:
    """Les lignes à joindre, ou None quand chaque fait du registre est vérifié."""
    refuses = rapport.get("refuses") or []
    faits = int(rapport.get("faits") or 0)
    if faits and not refuses:
        return None
    lignes = [
        f"refusé {json.dumps(r.get('fait'), ensure_ascii=False)} : "
        + ", ".join(r.get("raisons") or [])
        for r in refuses
    ]
    verdict = "aucun fait, un registre vide ne prouve rien" if not faits else "refusé"
    lignes.append(
        f"{rapport.get('registre')} : {faits} faits, {len(refuses)} refusés : {verdict}. "
        "Corrige chaque fait refusé (citation exacte, source lisible), puis réécris le registre."
    )
    return "\n".join(lignes)


class Crochet:
    """`source()` rend empire.yaml chargé (`portes.crochet.SourceReglages`)."""

    def __init__(self, source: Any) -> None:
        self.source = source

    def transform_tool_result(self, **charge: Any) -> str | None:
        try:
            return self._transform(charge)
        except Exception as e:  # noqa: BLE001 : un rappel ne lève jamais
            logger.error("citations : vérification en panne (%s)", type(e).__name__)
            return None

    def _transform(self, charge: dict[str, Any]) -> str | None:
        outil = charge.get("tool_name")
        if outil not in OUTILS or charge.get("status") not in (None, "ok"):
            return None
        reglages = self.source()
        registres = registres_a_verifier(
            reglages, chemins_ecrits(outil, charge.get("args"))
        )
        textes = []
        for registre in registres:
            try:
                rapport = verifier(registre, interdits=zones_interdites(reglages))
            except (OSError, ValueError) as e:
                textes.append(f"{registre} : vérification impossible ({e})")
                continue
            texte = bilan(rapport)
            if texte is not None:
                textes.append(texte)
        if not textes:
            return None
        logger.warning("citations : %s", " | ".join(textes))
        resultat = charge.get("result")
        try:
            objet = json.loads(resultat) if isinstance(resultat, str) else None
        except ValueError:
            objet = None
        joint = "\n\n".join(textes)
        if isinstance(objet, dict):
            return json.dumps({**objet, CLE_RESULTAT: joint}, ensure_ascii=False)
        if isinstance(resultat, str):
            return f"{resultat}\n\n{CLE_RESULTAT} : {joint}"
        return None
