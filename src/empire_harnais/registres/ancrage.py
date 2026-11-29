"""L'ancrage obligatoire (W3, R63 ; EX-088 et tension 85 d'[source privée]).

Dans la Bibliothèque (`registres.ecriture_ancree.racines`, par défaut `chemins.empire`), un
registre ou un livrable déclaré, c'est-à-dire un fichier dont l'en-tête YAML nomme son rédacteur
(redacteur.py), ne s'écrit que par l'écriture ancrée (`empire registre ecrire --empreinte`,
ancre.py). La porte du rédacteur (portes/fichiers.py) refuse donc `write_file` et `patch` sur un
tel fichier, sur un fichier neuf qui en déclare un, et sur un déplacement qui en amène un.

Le choix, entre ce refus et un contrôle de l'empreinte lue par le crochet lui-même :
- le crochet `pre_tool_call` juge avant l'outil, hors de tout verrou : entre son contrôle et
  l'écriture, un autre processus peut écrire. L'écriture ancrée compare et remplace sous un
  verrou entre processus, d'un seul tenant (ancre.py) ;
- la seule trace de la version lue par un agent est dans Hermes : une table en mémoire du
  processus, par tâche (tools/file_state.py:66-125 ; tools/file_tools_read_tracking.py:278-296),
  privée, que coupe HERMES_DISABLE_FILE_STATE_GUARD=1 (file_state.py:30-38) et qu'un plugin isolé
  hors du processus ne voit pas ; la porte des fichiers ne reçoit pas le `task_id` de l'appel
  (portes/crochet.py) ;
- Hermes refuse déjà un `write_file` qui écrase une version non lue en entier ou changée
  (tools/file_tools_write_guards.py:557-594), mais `patch` ne fait qu'avertir
  (tools/file_tools.py:991, 1015-1016) ;
- l'écriture ancrée tient aussi le contrôle des fiches de problème à l'écriture (R65,
  probleme.controle_ecriture), que `write_file` et `patch` sautaient.
Le format d'édition reste libre (tension 85) : l'agent prépare le contenu entier dans un fichier
de travail hors de la Bibliothèque, par `write_file`, `patch` ou ce qu'il veut, puis l'écriture
ancrée contrôle l'empreinte de la version lue au moment d'écrire.

Un `patch` se juge sur le contenu qu'il laissera (reprise de W3) : le fichier en place après le
remplacement, ou après les opérations V4A dans l'ordre (portes/fichiers.py). Quand ce contenu ne
se calcule pas (Hermes trouve aussi un texte approché : neuf stratégies, tools/file_tools.py:1203 ;
une insertion placée par un indice, tools/patch_parser.py:434-438), le texte ajouté seul est jugé
par `refus_incertain` : une clé d'en-tête (`redacteur:`, `registre:`) ou une ligne `---` suffit
au refus, par prudence.

Le chemin se juge tel que Hermes le résout (W3b, resolution.py) : `<Bibliothèque>/absent/../x.md`
est `<Bibliothèque>/x.md`, lu et classé comme tel ; un lien en dernier nom se juge aussi comme
entrée (Delete, Move), et le refus de l'une des deux formes suffit.

Limite écrite : la porte juge `write_file` et `patch` (le contrat de W3). Une écriture par le
terminal ou par le code (`cat >`, `open()`) n'est pas jugée ici.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from empire_harnais import chemins, config

from . import reglages as R
from . import resolution
from .redacteur import EnteteIllisible, extraire_entete

CLE_RACINES = "registres.ecriture_ancree.racines"
CLE_COMMANDE = "registres.ecriture_ancree.commande"
CLE_BIBLIOTHEQUE = "chemins.empire"

MSG_EN_PLACE = (
    "{chemin} : registre ou livrable déclaré de la Bibliothèque (rédacteur « {redacteur} »). "
    "write_file et patch n'y écrivent pas : seule l'écriture ancrée y écrit, et elle refuse une "
    "version périmée. 1) `{cmd} registre lire {chemin}` rend l'empreinte puis le contenu ; "
    "2) prépare le contenu entier dans un fichier de travail hors de la Bibliothèque, avec "
    "l'outil de ton choix ; 3) `{cmd} registre ecrire {chemin} --empreinte <empreinte lue> "
    "--depuis <fichier>`. Si la version a changé, l'écriture est refusée : relis, puis réécris."
)
MSG_NEUF = (
    "{chemin} : un registre ou un livrable déclaré (rédacteur « {redacteur} ») ne naît dans la "
    "Bibliothèque que par l'écriture ancrée : prépare son contenu hors de la Bibliothèque, puis "
    "`{cmd} registre ecrire {chemin} --nouveau --depuis <fichier>`."
)
MSG_ILLISIBLE = (
    "{chemin} : en-tête YAML illisible dans la Bibliothèque ({erreur}) ; on ne sait plus qui "
    "écrit. L'en-tête se répare à la main, puis l'écriture ancrée seule y écrit."
)
MSG_INCERTAIN = (
    "{chemin} : patch refusé par prudence. Son texte ne se retrouve pas tel quel dans le fichier "
    "(Hermes le cherche aussi de façon approchée), et ce qu'il ajoute ou ce que le fichier porte "
    "déjà peut faire un en-tête (`---`, `redacteur:` ou `registre:`). Un registre ou un "
    "livrable déclaré ne naît dans la "
    "Bibliothèque que par l'écriture ancrée : prépare son contenu hors de la Bibliothèque, puis "
    "`{cmd} registre ecrire {chemin} --nouveau --depuis <fichier>`."
)
# Ce qui peut faire d'un ajout l'en-tête d'un registre ou d'un livrable (redacteur.py).
SIGNE_D_EN_TETE = re.compile(
    r"^(?:\s*(?:redacteur|registre)\s*:|---\s*$)", re.MULTILINE
)
CLE_D_EN_TETE = re.compile(r"^\s*(?:redacteur|registre)\s*:", re.MULTILINE)


def racines(reglages: dict[str, Any] | None) -> list[Path]:
    """Les dossiers où l'ancrage est obligatoire ; null : la Bibliothèque (`chemins.empire`)."""
    brut = R.lire(reglages, CLE_RACINES)
    if brut is None:
        defaut = config.du_socle(CLE_BIBLIOTHEQUE)
        brut = [config.valeur(reglages or {}, CLE_BIBLIOTHEQUE, defaut)]
    return [Path(os.path.expanduser(str(x))) for x in brut]


def _sous_une_racine(chemin: Path, reglages: dict | None) -> bool:
    return any(chemins.sous(chemin, r, si_doute=True) for r in racines(reglages))


def montre(chemin: str | os.PathLike, reglages: dict | None) -> Path | None:
    """La forme du chemin que Hermes écrirait dans la Bibliothèque (plein, sinon l'entrée d'un
    lien qui en sort), ou None si aucune n'y est. Volume réel, casse comprise ; le doute tombe
    dedans : c'est le côté du refus."""
    plein, entree = resolution.plein(chemin), resolution.entree(chemin)
    if _sous_une_racine(plein, reglages):
        return plein
    if entree != plein and _sous_une_racine(entree.parent, reglages):
        return entree
    return None


def dans_la_bibliotheque(chemin: str | os.PathLike, reglages: dict | None) -> bool:
    """Vrai si le chemin, tel que Hermes le résout, est sous une racine."""
    return montre(chemin, reglages) is not None


def declare(contenu: str | None) -> str | None:
    """Le rédacteur que déclare l'en-tête de ce contenu, ou None ; lève EnteteIllisible."""
    if not contenu:
        return None
    entete = extraire_entete(contenu)
    if not entete or not (entete.get("redacteur") or "registre" in entete):
        return None
    return str(entete.get("redacteur") or "?")


def _en_place(chemin: str | os.PathLike) -> str | None:
    """Le contenu du fichier en place, lu au chemin que Hermes résout, ou None s'il est absent
    ou n'est pas un fichier."""
    try:
        return resolution.plein(chemin).read_text(encoding="utf-8")
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
        return None


def refus_hors_ancre(
    chemin: str | os.PathLike,
    reglages: dict[str, Any] | None,
    contenu_neuf: str | None = None,
) -> list[str]:
    """Pour la porte du rédacteur, sur `write_file` ou `patch` : le refus si `chemin` est dans la
    Bibliothèque et qu'il y est, ou y deviendrait (`contenu_neuf`), un registre ou un livrable
    déclaré. Vide sinon. Le chemin est jugé tel que Hermes le résout (resolution.py)."""
    vu = montre(chemin, reglages)
    if vu is None:
        return []
    commande = str(R.lire(reglages, CLE_COMMANDE))
    try:
        en_place = declare(_en_place(chemin))
        if en_place:
            return [MSG_EN_PLACE.format(chemin=vu, redacteur=en_place, cmd=commande)]
        neuf = declare(contenu_neuf)
    except (EnteteIllisible, UnicodeDecodeError) as e:
        return [MSG_ILLISIBLE.format(chemin=vu, erreur=type(e).__name__)]
    if neuf:
        return [MSG_NEUF.format(chemin=vu, redacteur=neuf, cmd=commande)]
    return []


def refus_incertain(
    chemin: str | os.PathLike,
    reglages: dict[str, Any] | None,
    ajout: str,
    avant: str | None = None,
) -> list[str]:
    """Pour un `patch` dont le contenu neuf ne se calcule pas : le refus si `chemin` est dans la
    Bibliothèque et que le texte ajouté porte un signe d'en-tête, ou que le fichier d'avant
    (`avant`, sinon le fichier en place) porte déjà une clé d'en-tête qu'un retrait mettrait en
    tête. Vide sinon. Le chemin est jugé tel que Hermes le résout (resolution.py)."""
    vu = montre(chemin, reglages)
    if vu is None:
        return []
    try:
        avant = _en_place(chemin) if avant is None else avant
    except (OSError, UnicodeDecodeError):
        avant = None
    if not (SIGNE_D_EN_TETE.search(ajout) or (avant and CLE_D_EN_TETE.search(avant))):
        return []
    commande = str(R.lire(reglages, CLE_COMMANDE))
    return [MSG_INCERTAIN.format(chemin=vu, cmd=commande)]
