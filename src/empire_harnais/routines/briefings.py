"""Les briefings d'Amadeus (`amadeus-briefing-<moment>`, A2-7).

Le briefing rend sur sa sortie, dans cet ordre :
0. la ligne de tête, le bloc d'effet (parcours vérifiés, verdicts, défauts, burn-up, coût par
   élément vérifié, prévision de dépassement ; `effet.py`), puis le bloc d'activité depuis le
   dernier briefing (cartes closes, appels d'outil) ;
1. une ligne par carte ouverte des boards du suivi (statut ni `done` ni `archived`), avec son
   identifiant et son estimation courante, la plus récente, datée du jour local de la fin du run
   qui nomme sa sortie, ou « sans estimation » ;
2. les alertes en attente que la Vigie lui a laissées, selon `alertes.niveaux` : un niveau à
   `briefing_matin_ou_soir` attend le matin ou le soir, tout autre délai le prochain briefing ;
3. s'il y en a, chaque compte rendu d'un général pas encore montré (`<général>-compte-rendu-*`,
   livré en `local`), muet exclu, échec compris, dans l'ordre des passages (C13-10,
   `comptes_rendus.py`).
Une alerte, ou un compte rendu, paraît dans un seul briefing. Les textes passent au masque des secrets du socle.
En crise, dès le rang `crise.seuils_outils.cycle_huit_temps`, le briefing cède au point de
situation (V25-8, `silence.briefing_cede`) : il rend un texte vide, que Hermes ne livre pas
(cron.md:927), et ne touche ni la boîte ni sa mémoire ; les alertes attendent le premier
briefing d'après la crise.
L'ordre des appels fait foi : la position du briefing dans la boîte est notée, une alerte
déposée après lui est après lui, même dans la même seconde.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from empire_harnais.pulse.masque import masquer_texte

from . import comptes_rendus as CR
from . import effet as F
from . import etat as E
from . import reglages as R
from . import silence as S
from .tableau import date_locale, estimation, lire_board
from .veille import une_ligne

MATIN_OU_SOIR = "briefing_matin_ou_soir"


def _lignes_des_cartes(reglages: dict[str, Any], motifs: list[str]) -> list[str]:
    lignes = []
    for nom, _campagne in R.boards(reglages):
        board = lire_board(reglages, nom)
        for carte in board.ouvertes() if board is not None else []:
            tete = f"- {carte.ident} ({nom}, {carte.statut}) : "
            trouvee = estimation(board, carte.ident)
            if trouvee is None:
                lignes.append(tete + "sans estimation")
                continue
            texte, fin = trouvee
            propre = masquer_texte(" ".join(texte.split()), motifs)
            lignes.append(f"{tete}{propre} (au {date_locale(fin).isoformat()})")
    return lignes


def _attendues(
    reglages: dict[str, Any], memoire: dict[str, Any], alertes: list, moment: str
) -> list[dict[str, Any]]:
    """Retire de l'attente et rend les alertes que ce briefing montre."""
    montrees, restantes = [], []
    for position in memoire.get("attente", []):
        alerte = alertes[position]
        garde = R.delai(reglages, alerte["niveau"]) == MATIN_OU_SOIR and moment not in (
            "matin",
            "soir",
        )
        (restantes if garde else montrees).append(position)
    memoire["attente"] = restantes
    return [alertes[p] for p in montrees]


def briefing(
    reglages: dict[str, Any], etat: Path, moment: str, maintenant: float | None = None
) -> str:
    """Le briefing de ce moment (matin, midi ou soir) ; rend le texte à écrire sur la sortie.

    `maintenant` (secondes Unix) ne sert qu'aux essais ; sans lui, l'heure de l'horloge.
    """
    if moment not in R.MOMENTS:
        raise ValueError(f"briefing : moment {moment!r}, attendu matin, midi ou soir")
    R.routage(reglages)
    if S.briefing_cede(reglages):
        return ""
    instant = time.time() if maintenant is None else float(maintenant)
    F.lire_reglages(reglages)
    motifs = R.motifs_secrets(reglages)
    cartes = _lignes_des_cartes(reglages, motifs)
    with E.tenu(etat):
        memoire = E.lire_memoire(etat)
        alertes = E.lire_boite(etat)
        montrees = _attendues(reglages, memoire, alertes, moment)
        memoire["dernier_briefing"] = len(alertes)
        memoire["briefings"] = int(memoire.get("briefings", 0)) + 1
        effet, activite = F.bloc_effet(reglages, etat, memoire, instant)
        comptes = CR.a_montrer(reglages, memoire)
        E.sauver_memoire(etat, memoire)
    texte = [f"Briefing du {moment}.", "", "Effet :", *effet]
    texte += ["", "Activité depuis le dernier briefing :", *activite]
    texte += ["", "Cartes ouvertes :"]
    texte += cartes or ["- aucune"]
    texte += ["", "Alertes en attente :"]
    texte += [f"- [{a['niveau']}] {une_ligne(a, motifs)}" for a in montrees] or [
        "- aucune"
    ]
    if comptes:
        texte += ["", "Comptes rendus des généraux :"]
        texte += [masquer_texte(x, motifs) for c in comptes for x in c.lignes()]
    return "\n".join(texte) + "\n"
