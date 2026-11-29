"""Les jetons de l'instance : `{{appel}}` et `{{nom}}` dans un texte de profil (paquet I, I-1 à I-3).

Un texte commun ne nomme jamais la personne que sert l'Empire : il écrit `{{appel}}` (le titre par
lequel le général l'appelle) et `{{nom}}` (son nom). Les valeurs viennent d'empire.yaml :
`principal.nom`, `principal.titre` et `generaux.<profil>.appel`, qui l'emporte sur le titre.

Le rendu se fait en une passe : une valeur n'est jamais relue. La grammaire est celle de
docs/marechale.md : `de` et `à` devant un jeton se contractent avec `le` et `les` (« du », « des »,
« au », « aux »), `de` s'élide devant une voyelle, et un jeton en tête de phrase prend une majuscule.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.marechale.soul import MOTS_PAR_PAGE

CLE_NOM = "principal.nom"
CLE_TITRE = "principal.titre"
CLE_PAGES = "organisation.contexte_soul_pages"
SOUL = "SOUL.md"
PAGES_PAR_DEFAUT = 1  # R17 : le contexte permanent tient en une page
VOYELLES = "aeiouyàâäéèêëîïôöùûüœæ"
# Un blanc : espace, tabulation, espace insécable, espace fine insécable.
_B = " \t\u00a0\u202f"
# Un jeton : `{{`, un nom en minuscules, `}}`, sans blanc. Le mot entier `de` ou `à` devant, séparé
# par des blancs (au plus un saut de ligne), est capturé avec lui (il se contracte avec la valeur).
_JETON = re.compile(
    rf"(?:(?P<mot>(?<!\w)(?:de|De|à|À))(?P<sep>(?=[{_B}\n])[{_B}]*\n?[{_B}]*))?"
    r"\{\{(?P<nom>[a-z_]+)\}\}"
)
JETONS = ("appel", "nom")
# Les jetons de domaine : des noms du harnais, dont la valeur vit sous `generaux.<général>.<jeton>`.
# Liste fermée (PI-7, T4) : `seuil_alerte` (V2-7, le Trésorier), `alerte_delai_fatal` (PI-8, J5,
# le Juriste), `veille_horaire` (PI-9, X4, l'Éclaireur) et `intervalle_releve` (finition, la Poste :
# sa SOUL dit son rythme de relève).
JETONS_DE_DOMAINE = (
    "seuil_alerte",
    "alerte_delai_fatal",
    "veille_horaire",
    "intervalle_releve",
)


@dataclass(frozen=True)
class Rendu:
    """Le texte rendu, ou les motifs qui l'ont refusé (`texte` vaut alors `None`)."""

    texte: str | None
    motifs: tuple[str, ...]


def _lire(reglages: dict[str, Any], *parties: str) -> Any:
    courant: Any = reglages
    for partie in parties:
        if not isinstance(courant, dict):
            return None
        courant = courant.get(partie)
    return courant


def _texte(valeur: Any) -> str | None:
    """La valeur d'un réglage de texte : rognée, `None` si absente, nulle ou vide."""
    if isinstance(valeur, str) and valeur.strip():
        return valeur.strip()
    return None


def _valeur(nom: str, reglages: dict[str, Any], general: str) -> tuple[str | None, str]:
    """(valeur, clé que le motif nomme) d'un jeton connu."""
    if nom == "nom":
        return _texte(_lire(reglages, "principal", "nom")), CLE_NOM
    propre = _texte(_lire(reglages, "generaux", general, "appel"))
    if propre is not None:
        return propre, f"generaux.{general}.appel"
    return _texte(_lire(reglages, "principal", "titre")), CLE_TITRE


def _valeur_de_domaine(
    nom: str, reglages: dict[str, Any], general: str
) -> tuple[str | None, str]:
    """(valeur, clé que le motif nomme) d'un jeton de domaine : un texte rogné ou un nombre."""
    cle = f"generaux.{general}.{nom}"
    brut = _lire(reglages, "generaux", general, nom)
    if isinstance(brut, (int, float)) and not isinstance(brut, bool):
        return str(brut), cle
    return _texte(brut), cle


def _reste(valeur: str, article: str) -> str | None:
    """Ce qui suit l'article en tête de la valeur, ou `None` si elle ne commence pas par lui."""
    n = len(article)
    if valeur[:n].lower() == article and valeur[n : n + 1] and valeur[n] in _B:
        return valeur[n + 1 :]
    return None


def _contracter(mot: str, sep: str, valeur: str) -> str:
    """Le mot (`de`, `De`, `à`, `À`), son blanc et la valeur, réunis selon la grammaire."""
    haut = mot[0].isupper()
    de = mot.lower() == "de"
    for article, forme_de, forme_a in (("le", "du", "au"), ("les", "des", "aux")):
        reste = _reste(valeur, article)
        if reste is not None:
            forme = forme_de if de else forme_a
            return (forme.capitalize() if haut else forme) + sep + reste
    if de and valeur[:1].lower() in VOYELLES:
        return ("D'" if haut else "d'") + valeur
    return f"{mot}{sep}{valeur}"


def _en_tete_de_phrase(texte: str, debut: int) -> bool:
    """Vrai si la position est en début de ligne, après un `- ` de début de ligne, ou après `. `."""
    ligne = texte[texte.rfind("\n", 0, debut) + 1 : debut]
    return ligne in ("", "- ") or ligne.endswith(". ")


def rendre(texte: str, reglages: dict[str, Any], general: str) -> Rendu:
    """Le texte rendu pour ce général, ou les motifs du refus (un jeton inconnu, une valeur
    absente). Un texte sans jeton revient octet pour octet."""
    morceaux: list[str] = []
    motifs: list[str] = []
    fin = 0
    for m in _JETON.finditer(texte):
        nom = m.group("nom")
        morceaux.append(texte[fin : m.start()])
        fin = m.end()
        if nom in JETONS_DE_DOMAINE:
            valeur, cle = _valeur_de_domaine(nom, reglages, general)
        elif nom in JETONS:
            valeur, cle = _valeur(nom, reglages, general)
        else:
            motifs.append(f"jeton inconnu : {{{{{nom}}}}}")
            continue
        if valeur is None:
            motifs.append(f"clé absente des réglages : {cle}")
            continue
        if m.group("mot"):
            morceaux.append(_contracter(m.group("mot"), m.group("sep"), valeur))
            continue
        if _en_tete_de_phrase(texte, m.start()):
            valeur = valeur[:1].upper() + valeur[1:]
        morceaux.append(valeur)
    morceaux.append(texte[fin:])
    uniques = tuple(dict.fromkeys(motifs))
    return Rendu(None if uniques else "".join(morceaux), uniques)


# ---------------------------------------------------------------- le profil rendu (I-3)


def _pages(reglages: dict[str, Any]) -> int | None:
    """La borne de `organisation.contexte_soul_pages` ; une page (R17) si la clé est absente ou
    nulle ; `None` si elle est posée et mal formée."""
    pages = _lire(reglages, "organisation", "contexte_soul_pages")
    if pages is None:
        return PAGES_PAR_DEFAUT
    ok = isinstance(pages, int) and not isinstance(pages, bool) and pages >= 1
    return pages if ok else None


def _fichiers(source: Path) -> tuple[list[str], list[str]]:
    """(chemins relatifs des fichiers, motifs de refus) de l'arbre ; un lien est refusé, jamais
    suivi."""
    rels: list[str] = []
    motifs: list[str] = []
    for racine, dossiers, noms in os.walk(source):
        base = Path(racine)
        for nom in sorted([*dossiers, *noms]):
            chemin = base / nom
            rel = chemin.relative_to(source).as_posix()
            if chemin.is_symlink():
                motifs.append(f"{rel} : lien symbolique, jamais suivi ni rendu")
            elif nom in noms:
                rels.append(rel)
        dossiers[:] = [d for d in dossiers if not (base / d).is_symlink()]
    return sorted(rels), motifs


def _rendre_md(
    source: Path, rel: str, reglages: dict[str, Any], general: str
) -> tuple[str | None, list[str]]:
    try:
        texte = (source / rel).read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None, [f"{rel} : illisible, UTF-8 attendu"]
    rendu = rendre(texte, reglages, general)
    return rendu.texte, [f"{rel} : {m}" for m in rendu.motifs]


def _page(texte: str, reglages: dict[str, Any]) -> list[str]:
    pages = _pages(reglages)
    if pages is None:
        return [f"{SOUL} : {CLE_PAGES} : un entier d'au moins 1 attendu"]
    borne, mots = pages * MOTS_PAR_PAGE, len(texte.split())
    if mots > borne:
        return [f"{SOUL} : page : {mots} mots, au-delà de {borne}"]
    return []


def rendre_profil(
    source: str | Path, sortie: str | Path, reglages: dict[str, Any], general: str
) -> list[str]:
    """Rend l'arbre `source` dans `sortie` : chaque `.md` rendu, tout autre fichier copié octet
    pour octet. Rend la liste des motifs ; avec un motif, rien n'est écrit."""
    source, sortie = Path(source), Path(sortie)
    if not source.is_dir() or source.is_symlink():
        return [f"source : dossier introuvable ({source})"]
    if sortie.exists() and (not sortie.is_dir() or any(sortie.iterdir())):
        return [f"sortie : {sortie} existe et n'est pas un dossier vide"]
    rels, motifs = _fichiers(source)
    rendus: dict[str, str] = {}
    for rel in rels:
        if rel.lower().endswith(".md"):
            texte, refus = _rendre_md(source, rel, reglages, general)
            motifs += refus
            if texte is not None:
                rendus[rel] = texte
    if SOUL in rendus:
        motifs += _page(rendus[SOUL], reglages)
    if motifs:
        return motifs
    sortie.mkdir(parents=True, exist_ok=True)
    for rel in rels:
        cible = sortie / rel
        cible.parent.mkdir(parents=True, exist_ok=True)
        if rel in rendus:
            cible.write_bytes(rendus[rel].encode("utf-8"))
            shutil.copymode(source / rel, cible)
        else:
            shutil.copy2(source / rel, cible)
    return []
