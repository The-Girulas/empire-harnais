"""La vérification d'un registre de faits (C5-1, C5-2, C5-6, C5-7).

Un fait reçoit les raisons de la première étape qui en donne ; les suivantes ne sont pas
jouées : la forme, la longueur de la citation, la source, la citation dans sa source. Le rapport
ne porte que les noms des faits, les codes, les valeurs de `source` et les nombres (C5-8).
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.registres.entrees import Entree, entrees
from empire_harnais.registres.redacteur import EnteteIllisible, extraire_entete

from .regle import assez_de_mots, cle
from .sources import (
    RAISONS_DE_SOURCE,
    Lecteur,
    PasUnFichier,
    lecteur,
    lire_octets,
    resoudre,
    zones_interdites,
)

CHAMPS = ("fait", "source", "citation")
CHAMPS_ENTETE = ("registre", "redacteur")

# La liste fermée des raisons, dans l'ordre où elles se jugent.
RAISONS = (
    "entree_illisible",
    *(f"sans_{c}" for c in CHAMPS),
    "citation_courte",
    *RAISONS_DE_SOURCE,
    "citation_absente",
)


class ErreurUsage(ValueError):
    """Un usage faux : registre introuvable ou illisible, en-tête absent, racine qui n'est pas
    un dossier."""


def _present(valeur: Any) -> bool:
    """Une chaîne non vide une fois les blancs retirés ; toute autre valeur compte comme
    absente."""
    return isinstance(valeur, str) and bool(valeur.strip())


def _lire_registre(registre: str | os.PathLike[str]) -> tuple[Path, str]:
    chemin = Path(os.path.expanduser(os.fspath(registre))).absolute()
    nom = os.fspath(registre)
    try:
        octets = lire_octets(chemin)
    except FileNotFoundError:
        raise ErreurUsage(f"registre introuvable : {nom}") from None
    except PasUnFichier:
        raise ErreurUsage(f"registre qui n'est pas un fichier : {nom}") from None
    except OSError as e:
        raise ErreurUsage(f"registre illisible : {nom} ({e.strerror})") from None
    try:
        return chemin, octets.decode("utf-8")
    except UnicodeDecodeError:
        raise ErreurUsage(f"registre illisible : {nom} (pas de l'UTF-8)") from None


def _exiger_entete(contenu: str, nom: str) -> None:
    """L'en-tête de docs/INTERFACES.md, § 5, avec au moins `registre` et `redacteur`."""
    try:
        entete = extraire_entete(contenu)
    except EnteteIllisible:
        # Le message de PyYAML cite le texte du fichier : il n'est pas repris (C5-8).
        raise ErreurUsage(f"registre à l'en-tête YAML illisible : {nom}") from None
    if entete is None:
        raise ErreurUsage(f"registre sans en-tête YAML : {nom}")
    manques = [c for c in CHAMPS_ENTETE if not _present(entete.get(c))]
    if manques:
        raise ErreurUsage(f"en-tête sans {' ni '.join(manques)} : {nom}")


def _racine(racine: str | os.PathLike[str] | None, registre: Path) -> Path:
    """La racine se résout comme une source (C5-5) : `~` développé, relative au dossier du
    registre, liens suivis."""
    if racine is None:
        return registre.parent.resolve()
    resolue = resoudre(racine, registre.parent)
    if not resolue.is_dir():
        raise ErreurUsage(f"racine qui n'est pas un dossier : {os.fspath(racine)}")
    return resolue


def _raisons(entree: Entree, juge: Lecteur) -> list[str]:
    """Les raisons de refus d'un fait ; une liste vide pour un fait vérifié."""
    donnees = entree.donnees
    if entree.erreur is not None or donnees is None:
        return ["entree_illisible"]
    manques = [f"sans_{c}" for c in CHAMPS if not _present(donnees.get(c))]
    if manques:
        return manques
    citation = donnees["citation"]
    if not assez_de_mots(citation):
        return ["citation_courte"]
    raison, texte = juge.juger(donnees["source"])
    if raison is not None:
        return [raison]
    attendue = cle(citation)
    return [] if attendue and attendue in texte else ["citation_absente"]


def _zones(
    interdits: Iterable[Any] | str | os.PathLike[str] | None,
) -> tuple[Any, ...]:
    """Les zones à refuser. Sans `interdits`, celles des réglages de `config.charger`
    ($EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml, sinon le socle) : aucune
    source sous une zone n'est lue sans que l'appelant l'ait voulu. Une zone seule passée en
    texte vaut une zone, pas une suite de lettres."""
    if interdits is None:
        try:
            return zones_interdites(config.charger())
        except (OSError, ValueError) as e:
            raise ErreurUsage(
                f"réglages illisibles, zones interdites inconnues : {e}"
            ) from None
    if isinstance(interdits, (str, os.PathLike)):
        return (interdits,)
    return tuple(interdits)


def verifier(
    registre: str | os.PathLike[str],
    *,
    racine: str | os.PathLike[str] | None = None,
    interdits: Iterable[str | os.PathLike[str]] | None = None,
) -> dict[str, Any]:
    """Le rapport du registre : `registre` (le chemin tel que donné), `faits`, `verifies` (les
    noms), `refuses` (nom, raisons, valeur de `source` si c'est une chaîne), dans l'ordre du
    fichier. Sans `interdits`, les zones des réglages ; `interdits=()` n'en refuse aucune, par
    choix de l'appelant. Lève `ErreurUsage` (une `ValueError`) pour un usage faux ou des
    réglages illisibles. N'écrit rien."""
    chemin, contenu = _lire_registre(registre)
    _exiger_entete(contenu, os.fspath(registre))
    juge = lecteur(chemin, _racine(racine, chemin), _zones(interdits))
    verifies: list[str] = []
    refuses: list[dict[str, Any]] = []
    for entree in entrees(contenu):
        raisons = _raisons(entree, juge)
        if not raisons:
            verifies.append(entree.ident)
            continue
        source = (entree.donnees or {}).get("source")
        refuses.append(
            {
                "fait": entree.ident,
                "raisons": raisons,
                "source": source if isinstance(source, str) else None,
            }
        )
    return {
        "registre": os.fspath(registre),
        "faits": len(verifies) + len(refuses),
        "verifies": verifies,
        "refuses": refuses,
    }
