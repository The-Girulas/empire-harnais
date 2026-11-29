"""eclaireur-veille : le script de pré-vérification de la routine de veille de l'Éclaireur (AP36).

Lancé par Hermes avant chaque réveil, par son propre interpréteur, depuis
`<foyer>/scripts/veille/` (cron/scheduler_script.py). La routine passe chaque jour ; le jour de la
veille vit dans l'instance, `generaux.eclaireur.veille_horaire`, jamais dans l'horaire. Un autre
jour, la dernière ligne est `{"wakeAgent": false}` : l'agent n'est pas réveillé (cron/scheduler_prompt.py,
`_parse_wake_gate`). Le jour de la veille, elle est `{"wakeAgent": true}`.

Sans ce réglage, ou avec un jour inconnu, code 2 et la clé nommée : une veille qui ne se réveille
jamais ne doit pas passer pour un silence.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys

CLE = "generaux.eclaireur.veille_horaire"
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def _harnais() -> None:
    """Rend le harnais importable comme le plugin `empire` (plugins/empire/__init__.py) :
    installé, sinon `EMPIRE_HARNAIS_SRC`, sinon le dépôt."""
    try:
        import empire_harnais  # noqa: F401
    except ImportError:
        src = os.environ.get("EMPIRE_HARNAIS_SRC") or "~/src/empire-harnais/src"
        chemin = os.path.expanduser(src)
        if chemin not in sys.path:
            sys.path.append(chemin)


_harnais()
from empire_harnais import config  # noqa: E402


def principal(aujourd_hui: dt.date | None = None) -> int:
    try:
        jour = config.valeur(config.charger(), CLE, None)
    except config.ReglagesInvalides as e:
        print(f"eclaireur-veille : réglages refusés : {e}", file=sys.stderr)
        return 2
    if jour not in JOURS:
        print(
            f"eclaireur-veille : {CLE} absent ou inconnu dans l'instance",
            file=sys.stderr,
        )
        return 2
    aujourd_hui = aujourd_hui or dt.date.today()
    reveil = JOURS[aujourd_hui.weekday()] == jour
    if reveil:
        print(f"Veille du jour : {jour}.")
    print(json.dumps({"wakeAgent": reveil}))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
