"""Les relais des deux routines qui livraient en `all` (A2-6) : `f723721da313` (cost-watchdog.py)
et `682ae95e647c` (serve-watch.py).

Le relais lance une fois le script d'origine, inchangé, par l'interpréteur courant
(`sys.executable`, comme Hermes lance un `.py` : cron.md:932), depuis le dossier du script
comme Hermes le fait (`cron/scheduler_script.py:489`), sous un délai borné ; au délai, tout le
groupe du processus est tué. Puis :
- l'origine réussit et parle : sa sortie, masquée (`pulse.masque.masquer_texte`,
  `secrets.motifs`), devient une alerte N2 dans la boîte ; le relais n'écrit rien ;
- l'origine réussit et se tait, ou rend `{"wakeAgent": false}` en dernière ligne (le silence de
  Hermes, cron.md:929) : rien ;
- l'origine échoue ou dépasse le délai : le relais sort en échec, un motif masqué sur sa
  sortie d'erreur, et Hermes livre l'alerte d'échec à `failure_deliver`
  (cron/scheduler.py:3159-3167).
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any

from empire_harnais.garde import profil_hermes
from empire_harnais.pulse.masque import masquer_texte

from . import etat as E
from . import reglages as R

SOURCE_RELAIS = "amadeus_relais"
NIVEAU_RELAIS = "N2"
# Le délai des relais en service, en secondes, sous celui des scripts de Hermes (3600 s,
# cron/scheduler.py:1391) : le relais dit lui-même le dépassement.
DELAI_RELAIS_S = 600
CODE_DELAI = 124
FIN_MONTREE = 2000


def _silence(texte: str) -> bool:
    """Le dernier mot `{"wakeAgent": false}` de Hermes (cron.md:929)."""
    lignes = texte.strip().splitlines()
    try:
        dernier = json.loads(lignes[-1]) if lignes else None
    except ValueError:
        return False
    return isinstance(dernier, dict) and dernier.get("wakeAgent") is False


def _lancer(origine: Path, delai: float) -> tuple[int | None, str, str]:
    """(code, sortie, erreurs) ; code None au dépassement du délai. L'origine tourne avec
    HERMES_HOME sur son foyer (`<foyer>/scripts/<script>`), comme Hermes le donne à un script de
    routine, sans autre variable HERMES_* héritée (M10, garde/profil_hermes.py)."""
    argv = [sys.executable, str(origine)]
    processus = subprocess.Popen(
        argv,
        cwd=str(origine.parent),
        env=profil_hermes.environnement(argv, origine.resolve().parents[1], os.environ),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        sortie, erreurs = processus.communicate(timeout=delai)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(processus.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        sortie, erreurs = processus.communicate()
        return None, sortie, erreurs
    return processus.returncode, sortie, erreurs


def relayer(
    reglages: dict[str, Any], etat: Path, origine: Path, *, delai: float
) -> int:
    """Lance l'origine une fois, bornée à `delai` secondes ; rend 0, ou un code non nul sur
    échec ou dépassement."""
    motifs = R.motifs_secrets(reglages)
    origine = Path(origine)
    try:
        code, sortie, erreurs = _lancer(origine, delai)
    except OSError as e:
        print(
            f"relais : {origine.name} ne se lance pas ({e.strerror})", file=sys.stderr
        )
        return 127
    try:  # M10 : les deux flux, quel que soit le code de retour
        profil_hermes.verifier(None, sortie, erreurs)
    except profil_hermes.ProfilIncertain as e:
        print(f"relais : {origine.name} : {e}", file=sys.stderr)
        return 1
    if code is None:
        print(
            f"relais : {origine.name} n'a pas rendu la main en {delai} s",
            file=sys.stderr,
        )
        return CODE_DELAI
    if code != 0:
        fin = masquer_texte((erreurs or sortie or "")[-FIN_MONTREE:], motifs)
        print(f"relais : {origine.name} a échoué (code {code})\n{fin}", file=sys.stderr)
        return code
    texte = (sortie or "").strip()
    if texte and not _silence(texte):
        E.deposer(etat, {"niveau": NIVEAU_RELAIS, "texte": masquer_texte(texte, motifs),
                         "source": SOURCE_RELAIS, "sorte": "relais"})  # fmt: skip
    return 0
