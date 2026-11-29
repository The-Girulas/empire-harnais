"""R85 : les cartes sans exigence et les exigences sans test.

Le titre et le corps d'une carte ne servent qu'à chercher une citation : aucun texte de carte
ne paraît dans le rapport. Les bases du Tableau sont lues en mode `ro`.
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import Any

from . import explications as ex
from . import reglages as rt
from . import tableau
from .registre import cite, lire_registre

REQUETE_CARTES = "SELECT id, title, body, status FROM tasks ORDER BY id"


def _identifiants(reglages: dict[str, Any]) -> list[str]:
    brut = rt.chemin_ou_nul(reglages, rt.CLE_RECETTE)
    if brut is None:
        raise ValueError(f"{rt.CLE_RECETTE} : registre de recette non réglé")
    chemin = rt.resoudre(reglages, brut)
    if not chemin.is_file():
        raise ValueError(f"{rt.CLE_RECETTE} : registre introuvable")
    return lire_registre(chemin)


def _fichiers_de_test(reglages: dict[str, Any]) -> list[Path]:
    zones = rt.zones_interdites(reglages)
    racine = glob.escape(str(rt.empire(reglages)))
    trouves: dict[Path, None] = {}
    for motif in rt.motifs_de_tests(reglages):
        brut = os.path.expanduser(motif)
        complet = brut if os.path.isabs(brut) else f"{racine}/{brut}"
        for chemin in sorted(glob.glob(complet, recursive=True)):
            fichier = Path(chemin)
            if not fichier.is_file() or rt.dans_une_zone(fichier, zones):
                continue
            trouves.setdefault(fichier.resolve(), None)
    return list(trouves)


def _texte_des_tests(fichiers: list[Path]) -> str:
    morceaux = []
    for fichier in fichiers:
        try:
            morceaux.append(fichier.read_bytes().decode("utf-8", errors="replace"))
        except OSError as erreur:
            raise ValueError(
                f"{rt.CLE_TESTS} : fichier illisible {fichier.name}"
            ) from erreur
    return "\n".join(morceaux)


def ecarts(reglages: dict[str, Any]) -> dict[str, Any]:
    """Le rapport des écarts : cartes sans exigence, exigences sans test, comptes."""
    identifiants = _identifiants(reglages)
    boards = rt.boards(reglages)
    ignores = rt.statuts_ignores(reglages)
    fichiers = _fichiers_de_test(reglages)
    tables = ex.charger(reglages)

    jugees = 0
    sans_exigence: list[tuple[str, str]] = []
    for board in boards:
        for ident, titre, corps, statut in tableau.lire(
            reglages, board, REQUETE_CARTES
        ):
            if statut in ignores:
                continue
            jugees += 1
            texte = f"{titre or ''}\n{corps or ''}"
            if not any(cite(texte, i) for i in identifiants):
                sans_exigence.append((board, str(ident)))
    cles_cartes = [f"{b}/{c}" for b, c in sorted(sans_exigence)]
    restantes, expliquees, sans_objet = ex.appliquer(
        "carte", cles_cartes, tables["cartes"]
    )

    blob = _texte_des_tests(fichiers)
    sans_test = [i for i in identifiants if not cite(blob, i)]
    restants, expliques_e, sans_objet_e = ex.appliquer(
        "exigence", sans_test, tables["exigences"]
    )
    gardees = set(restantes)
    return {
        "cartes_sans_exigence": [
            {"board": b, "carte": c}
            for b, c in sorted(sans_exigence)
            if f"{b}/{c}" in gardees
        ],
        "exigences_sans_test": restants,
        "comptes": {
            "cartes": jugees,
            "exigences": len(identifiants),
            "tests": len(fichiers),
        },
        "expliques": expliquees + expliques_e,
        "explications_sans_objet": sans_objet + sans_objet_e,
    }
