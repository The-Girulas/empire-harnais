"""V2-4 · V24-3 : l'intensité relevée après une relève (EX-257, R86, R68).

`lire_releves` lit `<dossier>/<profil>/etat.json` de chaque relève : `reprise_le`, rien d'autre
(le dossier porte aussi la sauvegarde et ses secrets). `intensite_observee` monte l'état d'un
général dans deux fenêtres, `controle.observation.apres_releve` (sa propre relève) et
`controle.observation.apres_derniere_releve` (la dernière relève, tous profils confondus).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any

from ._commun import RefusControle, reglage

ECHELLE = ("reduit", "normal", "renforce")
ARRET = "arret"
FORME_DUREE = re.compile(r"^([0-9]+)(s|min|h|j|sem|mois|an|ans)$")
UNITES = {
    "s": dt.timedelta(seconds=1),
    "min": dt.timedelta(minutes=1),
    "h": dt.timedelta(hours=1),
    "j": dt.timedelta(days=1),
    "sem": dt.timedelta(weeks=1),
    "mois": dt.timedelta(days=30),
    "an": dt.timedelta(days=365),
    "ans": dt.timedelta(days=365),
}


def _date(texte: Any, ou: str) -> dt.datetime:
    try:
        quand = dt.datetime.fromisoformat(texte)
    except (TypeError, ValueError):
        raise RefusControle(f"{ou} : reprise_le, une date ISO 8601 attendue") from None
    if quand.tzinfo is None:
        raise RefusControle(f"{ou} : reprise_le sans décalage horaire")
    return quand


def lire_releves(
    dossier: str | os.PathLike, reglages: dict[str, Any]
) -> list[dict[str, str]]:
    """`{"profil", "reprise_le"}` de chaque `etat.json` qui porte `reprise_le`, rangés par
    `reprise_le`, sans l'essai (`profils.suffixe_essai`). Un dossier absent rend `[]`."""
    suffixe = reglage(reglages, "profils.suffixe_essai")
    racine = Path(dossier)
    if not racine.is_dir():
        return []
    trouvees: list[tuple[dt.datetime, str, str]] = []
    for sous in sorted(racine.iterdir()):
        if not sous.is_dir() or (suffixe and sous.name.endswith(suffixe)):
            continue
        fichier = sous / "etat.json"
        if not fichier.is_file():
            continue
        try:
            etat = json.loads(fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise RefusControle(f"{fichier} : etat.json illisible") from None
        if not isinstance(etat, dict):
            raise RefusControle(f"{fichier} : etat.json, une table attendue")
        if etat.get("reprise_le") is None:
            continue
        quand = _date(etat["reprise_le"], str(fichier))
        trouvees.append((quand, sous.name, etat["reprise_le"]))
    trouvees.sort(key=lambda t: (t[0], t[1]))
    return [{"profil": profil, "reprise_le": texte} for _, profil, texte in trouvees]


def _duree(reglages: dict[str, Any], cle: str) -> dt.timedelta:
    brut = reglage(reglages, cle)
    trouve = FORME_DUREE.match(brut) if isinstance(brut, str) else None
    if trouve is None:
        raise RefusControle(
            f"{cle} : une durée attendue, un nombre et une unité (48h, 1sem)"
        )
    return int(trouve.group(1)) * UNITES[trouve.group(2)]


def _rang(etat: str, ou: str) -> int:
    if etat not in ECHELLE:
        raise RefusControle(
            f"{ou} : une de {', '.join(ECHELLE)} attendue (reçu : {etat!r})"
        )
    return ECHELLE.index(etat)


def _dans_la_fenetre(
    releves: list[dict[str, str]], maintenant: dt.datetime, duree: dt.timedelta
) -> bool:
    """Vrai si la plus récente de `releves`, déjà reprise, date de moins de `duree`."""
    passees = [
        q
        for q in (_date(r["reprise_le"], "releves") for r in releves)
        if q <= maintenant
    ]
    return bool(passees) and maintenant - max(passees) <= duree


def intensite_observee(
    general: str,
    etat: str,
    releves: list[dict[str, str]],
    reglages: dict[str, Any],
    maintenant: dt.datetime,
) -> tuple[str, str | None]:
    """L'état monté par les deux fenêtres d'observation, et la clé de la règle qui l'a monté
    (`None` si rien ne monte). `arret` ne bouge jamais."""
    if not isinstance(maintenant, dt.datetime) or maintenant.tzinfo is None:
        raise RefusControle("maintenant : une date avec décalage horaire attendue")
    duree_a = _duree(reglages, "controle.observation.apres_releve.duree")
    duree_b = _duree(reglages, "controle.observation.apres_derniere_releve.duree")
    cible_a = reglage(reglages, "controle.observation.apres_releve.intensite")
    rang_a = _rang(cible_a, "controle.observation.apres_releve.intensite")
    cran = reglage(
        reglages, "controle.observation.apres_derniere_releve.cran_intensite"
    )
    if isinstance(cran, bool) or not isinstance(cran, int) or not 0 <= cran <= 3:
        raise RefusControle(
            "controle.observation.apres_derniere_releve.cran_intensite : un entier de 0 à 3"
        )
    if etat == ARRET:
        return etat, None
    rang = _rang(etat, "etat")
    propres = [r for r in releves if r["profil"] == general]
    rang_regle_a = (
        max(rang, rang_a) if _dans_la_fenetre(propres, maintenant, duree_a) else rang
    )
    rang_regle_b = (
        min(rang + cran, len(ECHELLE) - 1)
        if _dans_la_fenetre(releves, maintenant, duree_b)
        else rang
    )
    haut = max(rang_regle_a, rang_regle_b)
    if haut == rang:
        return etat, None
    cles = []
    if rang_regle_a == haut:
        cles.append("controle.observation.apres_releve")
    if rang_regle_b == haut:
        cles.append("controle.observation.apres_derniere_releve")
    return ECHELLE[haut], f"{' et '.join(cles)} : {etat} monté à {ECHELLE[haut]}"
