"""La dépense lue au flux et l'état d'un budget (J2, A4-10).

La dépense additionne les `cout_usd` des seules lignes `appel_modele` du flux, filtrées au besoin
par `carte`. Les lignes `session` ne s'ajoutent jamais : elles portent le coût de la session
entière (flux/crochets.py, `_usage`), qui serait compté deux fois. Une ligne `appel_modele` sans
`cout_usd` se compte à part, jamais pour zéro.

L'état d'un budget, pour une dépense, un plafond et une estimation ([source privée] ; Q14,
[source privée]) : l'avertissement à `budget.avertissement` fois le plafond ; au plafond, l'issue
`budget.au_plafond`, `rapport_partiel`, jamais une clôture « finie » ; l'exception au-delà de
`budget.facteur_exception` fois l'estimation. Sans plafond donné, le plafond est
`budget.campagne` ; nul, il n'y a ni plafond, ni avertissement, ni issue. Le plafond d'une carte
n'a pas de clé : il se donne en argument.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path
from typing import Any

from empire_harnais import config

TYPE_APPEL = "appel_modele"
# La seule issue admise au plafond (empire.schema.json, `budget.au_plafond`).
ISSUE_AU_PLAFOND = "rapport_partiel"


def _est_nombre(valeur: Any) -> bool:
    return isinstance(valeur, (int, float, Decimal)) and not isinstance(valeur, bool)


def _decimal(valeur: Any, nom: str, *, nul_admis: bool) -> Decimal | None:
    """Un nombre positif ou nul, en décimal ; refusé et nommé sinon."""
    if valeur is None and nul_admis:
        return None
    if not _est_nombre(valeur):
        raise TypeError(f"{nom} : un nombre est attendu")
    nombre = Decimal(str(valeur))
    if not nombre.is_finite() or nombre < 0:
        raise ValueError(f"{nom} : un nombre positif ou nul est attendu")
    return nombre


def depense(
    *, fichiers: Iterable[str | os.PathLike], carte: str | None = None
) -> dict[str, Any]:
    """La dépense des lignes `appel_modele` de fichiers du flux, et le nombre de ces lignes
    sans coût. Une ligne illisible lève ValueError, nommée par son fichier et son numéro."""
    total = Decimal(0)
    sans_cout = 0
    for fichier in fichiers:
        chemin = Path(fichier).expanduser()
        with open(chemin, encoding="utf-8") as f:
            for numero, brute in enumerate(f, start=1):
                if not brute.strip():
                    continue
                try:
                    ligne = json.loads(brute)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"{chemin}:{numero} : ligne du flux illisible"
                    ) from exc
                if not isinstance(ligne, dict) or ligne.get("type") != TYPE_APPEL:
                    continue
                if carte is not None and ligne.get("carte") != carte:
                    continue
                cout = ligne.get("cout_usd")
                if _est_nombre(cout) and Decimal(str(cout)).is_finite() and cout >= 0:
                    total += Decimal(str(cout))
                else:
                    sans_cout += 1
    return {"depense_usd": float(total), "appels_sans_cout": sans_cout}


def _reglages_budget(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les quatre clés `budget.*`, lues par leur nom entier et vérifiées."""
    au_plafond = config.valeur(reglages, "budget.au_plafond")
    if au_plafond != ISSUE_AU_PLAFOND:
        raise ValueError(
            f"budget.au_plafond : seule la valeur « {ISSUE_AU_PLAFOND} » est admise "
            "(empire.schema.json) ; jamais une clôture « finie »"
        )
    return {
        "avertissement": _decimal(
            config.valeur(reglages, "budget.avertissement"),
            "budget.avertissement",
            nul_admis=False,
        ),
        "au_plafond": au_plafond,
        "campagne": _decimal(
            config.valeur(reglages, "budget.campagne"),
            "budget.campagne",
            nul_admis=True,
        ),
        "facteur_exception": _decimal(
            config.valeur(reglages, "budget.facteur_exception"),
            "budget.facteur_exception",
            nul_admis=False,
        ),
    }


def etat_budget(
    *,
    depense: Any,
    plafond: Any = None,
    estimation: Any = None,
    reglages: dict[str, Any],
) -> dict[str, Any]:
    """`{"avertissement": bool, "issue": "rapport_partiel" ou None, "exception": bool}`.
    Une dépense, un plafond ou une estimation négatifs, ou qui ne sont pas des nombres, lèvent
    ValueError ou TypeError, nommés ; une valeur de `budget.*` refusée lève ValueError, nommée."""
    montant = _decimal(depense, "dépense", nul_admis=False)
    donne = _decimal(plafond, "plafond", nul_admis=True)
    prevu = _decimal(estimation, "estimation", nul_admis=True)
    budget = _reglages_budget(reglages)
    plafond_effectif = donne if donne is not None else budget["campagne"]
    if plafond_effectif is None:
        avertissement, issue = False, None
    else:
        avertissement = montant >= budget["avertissement"] * plafond_effectif
        issue = budget["au_plafond"] if montant >= plafond_effectif else None
    exception = prevu is not None and montant > budget["facteur_exception"] * prevu
    return {"avertissement": avertissement, "issue": issue, "exception": exception}
