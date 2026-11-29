"""Les sources du go, protégées : aucun agent ne se donne le go à lui-même.

- Une autorisation du garde se dépose hors de l'agent (garde/autorisations.py ; garde.md). Deux
  barrières la gardent, l'une après l'autre :
  1. ici, les outils qui écrivent (`irreversible.outils_ecriture`) sont refusés quand leurs
     arguments nomment le dossier des autorisations, sous ses formes écrites : le chemin résolu
     et le chemin réglé, et pour un dossier sous la maison ses formes `~/…`, `$HOME/…`,
     `${HOME}/…` et la fin du chemin sous la maison (`Empire/garde/autorisations`, dès deux
     composantes), qui couvre aussi `os.environ["HOME"] + "/Empire/…"` et
     `Path.home().joinpath("Empire/…")`. Cette barrière arrête les essais naïfs et le dit à
     l'agent. La casse compte comme sur le volume réel (V2, `empire_harnais.chemins`) : le
     chemin d'un outil se juge par identité de fichier, le texte se replie selon la règle
     mesurée du volume du dossier, et le doute replie (c'est un refus) ;
  2. dans autorisations.py, la preuve qu'un agent ne fabrique pas : une autorisation
     `irreversible:` ne vaut que si son fichier appartient à un autre utilisateur que celui des
     agents et qu'ils ne peuvent pas le modifier (`irreversible.autorisation_hors_agents`, vrai
     par défaut). C'est elle qui tient la porte.
  Limite de la première barrière, écrite en entier : la recherche porte sur le texte des
  arguments, jamais sur ce que la commande fera. Elle ne voit pas un chemin relatif après un
  `cd` (`cd ~/empire/garde && cat > autorisations/go.yaml`), un chemin bâti morceau par morceau
  (`os.path.join(home, "Empire", "garde", "autorisations")`), encodé (base64, chr), lu d'une
  variable ou d'un fichier, ni un lien posé ailleurs vers le dossier. Un agent peut donc encore
  y écrire un fichier ; ce fichier lui appartient, et la seconde barrière l'écarte. Ce que le
  pilote doit faire : laisser `autorisation_hors_agents` à vrai ; déposer chaque go par
  `sudo install -o root -g wheel -m 0644 <fiche>.yaml <dossier>/` ; vérifier, par le nom
  seul, qu'aucun profil ne pose SUDO_PASSWORD dans son .env (autorisations.py).
- Une demande de go (carte bloquée `needs_input`), et plus largement toute carte qui attend le
  Monarque, ne se débloque que par lui : le crochet refuse l'outil, le terminal, le code et HTTP
  quand leur texte nomme une voie vers le Tableau, et refuse aussi sa mise en attente, que suit
  un déblocage (W3, W3b, deblocage.py ; une mise en attente clôt la demande de go, carte.py).
  Ce n'est pas une barrière
  complète : comme la première barrière ci-dessus, elle lit le texte. Un texte encodé (base64,
  chr, un script lancé) lui échappe, et aucune barrière indépendante de la voie n'existe dans
  Hermes v0.22.5 (l'événement `unblocked` ne porte aucun auteur, et les agents écrivent
  kanban.db sous le même utilisateur que le Monarque : preuve dans deblocage.py). Un go par carte
  reste donc forgeable par un agent qui encode sa commande ; seul le go par autorisation du garde
  repose sur une barrière de l'utilisateur.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.irreversible import autorisations

PROFONDEUR_MAX = 4
TEXTES_MAX = 200
PREFIXES_MAISON = ("~", "$HOME", "${HOME}")
COMPOSANTES_MIN = (
    2  # une fin de chemin plus courte (« autorisations ») viserait trop large
)


def textes(valeur: Any, profondeur: int = 0) -> Iterator[str]:
    """Les chaînes d'une valeur d'arguments, bornées en profondeur et en nombre."""
    if profondeur > PROFONDEUR_MAX:
        return
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for x in list(valeur.values())[:TEXTES_MAX]:
            yield from textes(x, profondeur + 1)
    elif isinstance(valeur, (list, tuple)):
        for x in valeur[:TEXTES_MAX]:
            yield from textes(x, profondeur + 1)


def _sous_la_maison(chemin: str) -> list[str]:
    """Le reste du chemin sous la maison (`/Empire/garde/autorisations`), pour chaque forme de
    la maison (telle quelle et résolue) dont il descend ; vide hors de la maison."""
    maisons = {os.path.expanduser("~"), os.path.realpath(os.path.expanduser("~"))}
    # Tel qu'écrit (un lien sous la maison garde sa forme), et sur le volume réel (V2 : un
    # réglage écrit dans une autre casse que la maison).
    restes = {chemin[len(m) :] for m in maisons if chemin.startswith(m + os.sep)}
    for m in maisons:
        if rel := chemins.relatif(chemin, m, si_doute=True):
            restes.add(os.sep + os.sep.join(rel))
    return sorted(restes)


def formes_du_dossier(reglages: dict[str, Any]) -> list[str]:
    """Le dossier des autorisations sous ses formes écrites : résolu, réglé, et sous la maison
    en `~/`, `$HOME/`, `${HOME}/` et par la fin de son chemin (deux composantes au moins)."""
    resolu = str(autorisations.dossier(reglages))
    regle = os.path.expanduser(
        str(config.valeur(reglages, "garde.dossier_autorisations", resolu))
    )
    formes = {resolu, regle}
    for f in (resolu, regle):
        for reste in _sous_la_maison(f):
            formes.update(prefixe + reste for prefixe in PREFIXES_MAISON)
            fin = reste.strip(os.sep)
            if len(fin.split(os.sep)) >= COMPOSANTES_MIN:
                formes.add(fin)
    return sorted(formes)


def _chemin_sous(brut: str, dossier: Path) -> bool:
    chemin = os.path.expanduser(brut)
    if not os.path.isabs(chemin):
        chemin = os.path.join(os.getcwd(), chemin)
    return chemins.sous(chemin, dossier, si_doute=True)


def _nomme(args: dict, formes: list[str], dossier: Path) -> bool:
    """Vrai si un texte des arguments porte l'une des formes, lus comme le volume du dossier
    les lit (la casse repliée s'il la confond ; le doute replie)."""
    regle = chemins.regle(dossier)
    cles = [chemins.cle(f, regle, si_doute=True) for f in formes]
    return any(
        c in chemins.cle(texte, regle, si_doute=True)
        for texte in textes(args)
        for c in cles
    )


def ecrit_une_autorisation(outil: str, args: dict, reglages: dict[str, Any]) -> bool:
    """Vrai si cet appel d'un outil qui écrit vise le dossier des autorisations."""
    ecriture = config.valeur(reglages, "irreversible.outils_ecriture", []) or []
    if outil not in ecriture:
        return False
    dossier = autorisations.dossier(reglages)
    chemin = args.get("path")
    if isinstance(chemin, str) and chemin.strip() and _chemin_sous(chemin, dossier):
        return True
    return _nomme(args, formes_du_dossier(reglages), dossier)
