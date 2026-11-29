"""L'entrée des deux scripts de la Poste, `profils/poste/scripts/poste/` (C13-13).

Hermes lance chaque script par son propre interpréteur, depuis `<foyer>/scripts/poste/`
(cron/scheduler_script.py:483-489), `HERMES_HOME` posé sur le foyer du profil
(tools/environments/local.py:232-240). Le script vérifie d'abord que `HERMES_HOME` est bien
son foyer (deux crans au-dessus de son dossier) : sinon code 2, rien de lu ni d'écrit. Puis il
lit ses réglages (`config.charger()`, empire.yaml aux lieux par défaut), ses seules clés dans
le `.env` du profil (code 2, la clé nommée, si l'une manque), et joue sous le verrou de l'état :
la relève passe son tour s'il est pris, le compte rendu l'attend. Une panne sort en code 1, son
motif masqué sur la sortie d'erreur : Hermes la porte au réveil (« Script Error ») ou la note en
échec, en `local` (cron.md:912-929, scheduler_prompt.py:317-323).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from empire_harnais import config
from empire_harnais.config import ReglagesInvalides
from empire_harnais.pulse.masque import masquer_motifs

from . import cartes as C
from . import cles as K
from . import etat as E
from . import reglages as R
from . import sortie as S
from .passage import Monde, Passage

ROUTINES = {"releve": "poste-releve", "compte_rendu": "poste-compte-rendu"}
ATTENTE_VERROU_S = 900
CLE_SECRETS = "secrets.motifs"


def foyer_du_script(fichier: str | Path) -> Path:
    """`<foyer>/scripts/poste/<fichier>` donne `<foyer>`."""
    return Path(fichier).resolve().parents[2]


def _foyer_donne(foyer: Path) -> bool:
    brut = os.environ.get("HERMES_HOME", "").strip()
    if not brut:
        return False
    try:
        return Path(brut).expanduser().resolve() == foyer
    except (OSError, RuntimeError):
        return False


def _profil(foyer: Path) -> str:
    """`<racine>/profiles/<nom>` donne `<nom>` ; la racine, `default`."""
    return foyer.name if foyer.parent.name == "profiles" else "default"


def construire(reglages: dict, script: Path) -> Monde:
    """Le monde d'un passage ; ReglagesInvalides ou CleAbsente sur un refus."""
    foyer = script.parents[2]
    profil = _profil(foyer)
    general, essai = R.general_du_profil(reglages, profil)
    poste = R.lire(reglages, general)
    valeurs = K.exiger(foyer, poste.boites)
    route = bool(poste.boites and poste.expediteurs)
    tableau = C.Tableau(
        hermes=tuple(config.commande_hermes(reglages)),
        profil=profil,
        board=R.board(reglages, essai) if route else "",
        env=K.environnement_sans(poste.boites),
    )
    motifs = config.valeur(reglages, CLE_SECRETS, config.du_socle(CLE_SECRETS))
    return Monde(
        reglages=reglages,
        poste=poste,
        foyer=foyer,
        script=script,
        essai=essai,
        etat=E.dossier(foyer),
        tableau=tableau,
        valeurs=valeurs,
        motifs=[str(m) for m in motifs or []],
        maintenant=time.time(),
    )


def jouer(monde: Monde, releve: bool) -> str:
    """Un passage sous le verrou ; rend le texte de la sortie standard."""
    try:
        with E.verrou(monde.etat, None if releve else ATTENTE_VERROU_S):
            passage = Passage(monde, E.charger(monde.etat), releve)
            passage.jouer()
            if not releve:
                return passage.rendre_compte()
            poste = monde.poste
            return S.reveil(
                passage.presentes,
                poste.alerte_echeance,
                poste.texte_entier_max,
                monde.propre,
            )
    except E.VerrouPris:
        if not releve:
            raise
        try:
            E.noter_sautee(monde.etat, monde.maintenant)
        except OSError:
            pass
        return S.SILENCE + "\n"


def principal(fichier: str | Path, routine: str) -> int:
    """Joue la routine du script `fichier` ; rend son code de sortie."""
    if routine not in ROUTINES:
        raise ValueError(f"routine {routine!r} inconnue, attendu {', '.join(ROUTINES)}")
    nom = ROUTINES[routine]
    script = Path(fichier).resolve()
    foyer = script.parents[2]
    if not _foyer_donne(foyer):
        print(
            f"{nom} : HERMES_HOME absent, ou autre que le foyer du script ({foyer}) ; "
            "rien n'est lu ni écrit",
            file=sys.stderr,
        )
        return 2
    valeurs: dict[str, str] = {}
    motifs = [str(m) for m in config.du_socle(CLE_SECRETS)]
    try:
        reglages = config.charger()
        monde = construire(reglages, script)
        valeurs, motifs = monde.valeurs, monde.motifs
        texte = jouer(monde, routine == "releve")
    except K.CleAbsente as e:
        print(f"{nom} : {e}", file=sys.stderr)
        return 2
    except ReglagesInvalides as e:
        motif = K.masquer(masquer_motifs(str(e), motifs), valeurs.values())
        print(f"{nom} : réglages refusés : {motif}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 (toute panne sort en échec, masquée)
        motif = K.masquer(masquer_motifs(str(e), motifs), valeurs.values())
        print(f"{nom} : {type(e).__name__} : {motif}", file=sys.stderr)
        return 1
    sys.stdout.write(texte)
    sys.stdout.flush()
    return 0
