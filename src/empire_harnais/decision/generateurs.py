"""La fiche de décision reliée aux sorties de ses générateurs (HQ-6, HQ-7 ; R03, R67).

Dès qu'un palier exige un minimum de générateurs (`decision.options_min`, clé `generateurs`), la
fiche relie chaque option, chaque finaliste et chaque passe à la sortie brute qui l'a produite :
- chaque entrée de `generateurs` porte `sortie` (le chemin de la sortie brute du générateur,
  relatif au dossier de la fiche ou absolu) et `empreinte` (le SHA-256 hexadécimal du fichier) ;
- chaque option et chaque finaliste porte `generateur`, le `nom` d'un générateur déclaré ;
- chaque entrée de `passes` porte `generateur`, `sortie` et `empreinte` ; chaque option porte
  `passe`, le rang (à partir de 1) d'une passe de son générateur, compté parmi les passes de ce
  générateur dans l'ordre de `passes`.

`verifier` rend un manque par fautif, qu'il nomme : un champ absent ; un fichier de sortie absent
ou dont l'empreinte diffère ; un générateur déclaré sans aucune option attribuée ; une option ou
un finaliste dont le `nom` ne figure pas dans la sortie de son générateur ; une option dont le
`nom` ne figure pas dans la sortie de sa passe ; un `apport` de passe différent du nombre
d'options attribuées à cette passe. Un nom se cherche sans égard à la casse ni aux blancs
répétés, entre deux bornes de mot. Une sortie qui ne porte aucune option attribuée (un refus, un
fichier vide) ne compte donc pas comme générateur. Un palier sans minimum de générateurs ne
demande rien de neuf.

La porte P3 (`juger_p3`) et `controle-etape` (étape 6, règle `generateurs_relies` du patron)
l'appellent. Le module lit les fichiers cités, n'écrit rien, n'appelle ni Hermes ni modèle. Le
lecteur peut passer `lire`, le fichier à lire pour chaque sortie citée : `controle-etape` y passe
`patron.jointes.cite`, qui la relève pour la porte de clôture et la lit dans sa copie jointe après
la clôture, où l'empreinte se vérifie sur la copie (HQ-11, HQ-12).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

PALIERS = ("D0", "D1", "D2", "D3")
SHA256 = re.compile(r"[0-9a-fA-F]{64}")

# Le texte de chaque sortie de générateur lue (None : absente ou d'une autre empreinte).
Textes = dict[str, str | None]
# Chaque passe, par (générateur, rang chez lui) : sa place dans `passes`, l'entrée, son texte.
Passes = dict[tuple[str, int], tuple[int, dict, str | None]]
# Le fichier à lire pour un chemin cité par la fiche.
Resolveur = Callable[[str], Path]


def minimum(options_min: Any, palier: Any) -> int | None:
    """Le minimum de générateurs exigé dès `palier` : le plus fort des paliers inférieurs ou
    égaux (`decision.options_min.<palier>.generateurs`) ; None si aucun n'en exige."""
    if palier not in PALIERS or not isinstance(options_min, dict):
        return None
    exige = None
    for p in PALIERS[: PALIERS.index(palier) + 1]:
        table = options_min.get(p)
        v = table.get("generateurs") if isinstance(table, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            exige = v if exige is None else max(exige, v)
    return exige


def figure(nom: str, texte: str) -> bool:
    """Le nom figure-t-il dans le texte, sans égard à la casse ni aux blancs répétés ?"""
    cherche = _norme(nom)
    motif = rf"(?<!\w){re.escape(cherche)}(?!\w)"
    return bool(cherche) and re.search(motif, _norme(texte)) is not None


def verifier(
    fiche: dict,
    base: Path | None = None,
    lire: Callable[[Path], Path] | None = None,
) -> list[str]:
    """Les manques du lien entre la fiche et les sorties de ses générateurs ; vide s'il tient.

    `base` : le dossier de la fiche, contre lequel se résolvent les chemins relatifs (sans lui,
    le répertoire courant). `lire` : le fichier à lire pour un chemin résolu (sans lui, ce
    chemin)."""
    manques: list[str] = []
    chemin_de = _resolveur(base, lire)
    textes = _generateurs(fiche, chemin_de, manques)
    passes = _passes(fiche, textes, chemin_de, manques)
    comptes = _options(fiche, textes, passes, manques)
    for k, f in _finalistes(fiche):
        qui = _qui("finalistes", k, f)
        gen = _son_generateur(qui, f, textes, manques)
        if gen is not None:
            _dans_la_sortie(qui, f, gen, textes[gen], "absent", manques)
    pourvus = {gen for gen, _ in comptes}
    manques += [
        f"générateur « {nom} » : aucune option attribuée ; sa sortie ne compte pas comme "
        "générateur"
        for nom in textes
        if nom not in pourvus
    ]
    for (gen, rang), (j, p, _) in passes.items():
        attribuees, apport = comptes.get((gen, rang), 0), p.get("apport")
        if not _entier(apport) or apport != attribuees:
            manques.append(
                f"passes[{j}] ({gen}, passe {rang}) : apport « {apport} », différent des "
                f"{attribuees} option(s) attribuée(s) à cette passe"
            )
    return manques


# ---------------------------------------------------------------- les trois listes


def _generateurs(fiche: dict, chemin_de: Resolveur, manques: list[str]) -> Textes:
    """Le texte de la sortie de chaque générateur déclaré, par son nom."""
    textes: Textes = {}
    for i, g in _elements(fiche, "generateurs", manques):
        nom = _texte(g.get("nom"))
        if not nom:
            manques.append(f"generateurs[{i}] : nom absent")
            continue
        qui = f"générateur « {nom} » (generateurs[{i}])"
        textes[nom] = _lire_sortie(g, qui, chemin_de, manques)
    return textes


def _passes(
    fiche: dict, textes: Textes, chemin_de: Resolveur, manques: list[str]
) -> Passes:
    """Chaque passe, par son générateur et son rang parmi les passes de ce générateur."""
    passes: Passes = {}
    rangs: dict[str, int] = {}
    for j, p in _elements(fiche, "passes", manques):
        gen = _son_generateur(f"passes[{j}]", p, textes, manques)
        if gen is None:
            continue
        rangs[gen] = rangs.get(gen, 0) + 1
        qui = f"passes[{j}] ({gen}, passe {rangs[gen]})"
        passes[(gen, rangs[gen])] = (j, p, _lire_sortie(p, qui, chemin_de, manques))
    return passes


def _options(
    fiche: dict, textes: Textes, passes: Passes, manques: list[str]
) -> dict[tuple[str, int], int]:
    """Le compte des options attribuées à chaque passe ; un générateur pourvu y a sa clé, avec
    le rang 0 quand la passe de l'option manque."""
    comptes: dict[tuple[str, int], int] = {}
    for i, o in _elements(fiche, "options", manques):
        qui = _qui("options", i, o)
        gen = _son_generateur(qui, o, textes, manques)
        if gen is None:
            continue
        _dans_la_sortie(qui, o, gen, textes[gen], "absente", manques)
        rang = _rang(qui, o, gen, passes, manques)
        comptes[(gen, rang)] = comptes.get((gen, rang), 0) + 1
        if rang == 0:
            continue
        j, _, texte = passes[(gen, rang)]
        if texte is not None and not figure(_texte(o.get("nom")), texte):
            manques.append(
                f"{qui} : absente de la sortie de sa passe (passes[{j}], passe {rang} "
                f"de « {gen} »)"
            )
    return comptes


def _rang(qui: str, o: dict, gen: str, passes: Passes, manques: list[str]) -> int:
    """Le rang de la passe de l'option chez son générateur, ou 0 s'il manque ou ne mène à
    aucune passe (le manque est nommé)."""
    rang = o.get("passe")
    if not _entier(rang) or rang < 1:
        manques.append(
            f"{qui} : passe absente, le rang (à partir de 1) d'une passe de « {gen} » "
            "est exigé"
        )
        return 0
    if (gen, rang) not in passes:
        manques.append(f"{qui} : la passe {rang} de « {gen} » n'est pas dans passes")
        return 0
    return rang


# ---------------------------------------------------------------- les lectures


def _resolveur(base: Path | None, lire: Callable[[Path], Path] | None) -> Resolveur:
    """Un chemin cité : `~` développé, relatif au dossier de la fiche, puis passé à `lire`."""

    def chemin_de(chemin: str) -> Path:
        p = Path(chemin).expanduser()
        p = p if p.is_absolute() else (base or Path.cwd()) / p
        return lire(p) if lire else p

    return chemin_de


def _lire_sortie(
    entree: dict, qui: str, chemin_de: Resolveur, manques: list[str]
) -> str | None:
    """Le texte de la sortie qu'une entrée cite (un générateur, une passe), si son fichier existe
    et porte l'empreinte déclarée ; sinon None, et le manque est nommé."""
    chemin, empreinte = _texte(entree.get("sortie")), _texte(entree.get("empreinte"))
    if not chemin:
        manques.append(
            f"{qui} : sortie absente, le chemin de sa sortie brute est exigé"
        )
        return None
    p = chemin_de(chemin)
    try:
        octets = p.read_bytes() if p.is_file() else None
    except OSError as e:
        manques.append(
            f"{qui} : fichier de sortie illisible : {p} ({type(e).__name__})"
        )
        return None
    if octets is None:
        manques.append(f"{qui} : fichier de sortie absent : {p}")
        return None
    lue = hashlib.sha256(octets).hexdigest()
    if not SHA256.fullmatch(empreinte):
        manques.append(
            f"{qui} : empreinte absente ou mal formée, le SHA-256 hexadécimal de {p.name} "
            "est exigé"
        )
        return None
    if empreinte.lower() != lue:
        manques.append(
            f"{qui} : empreinte différente de celle du fichier {p.name} (SHA-256 lu : {lue})"
        )
        return None
    return octets.decode("utf-8", errors="replace")


def _elements(fiche: dict, cle: str, manques: list[str]) -> list[tuple[int, dict]]:
    """Les entrées d'une liste exigée, avec leur place ; une liste absente ou vide, ou une
    entrée qui n'est pas un objet, est nommée."""
    valeur = fiche.get(cle)
    if not isinstance(valeur, list) or not valeur:
        manques.append(f"{cle} : absent ou vide, exigé à ce palier")
        return []
    sortie = []
    for i, e in enumerate(valeur):
        if isinstance(e, dict):
            sortie.append((i, e))
        else:
            manques.append(f"{cle}[{i}] : un objet est attendu")
    return sortie


def _finalistes(fiche: dict) -> list[tuple[int, dict]]:
    valeur = fiche.get("finalistes")
    if not isinstance(valeur, list):
        return []
    return [(k, f) for k, f in enumerate(valeur) if isinstance(f, dict)]


def _son_generateur(
    qui: str, e: dict, textes: Textes, manques: list[str]
) -> str | None:
    """Le générateur déclaré que nomme `e`, ou None, et le manque est nommé."""
    gen = _texte(e.get("generateur"))
    if not gen:
        manques.append(
            f"{qui} : generateur absent, le nom d'un générateur déclaré est exigé"
        )
        return None
    if gen not in textes:
        manques.append(f"{qui} : générateur « {gen} » non déclaré dans generateurs")
        return None
    return gen


def _dans_la_sortie(
    qui: str, e: dict, gen: str, texte: str | None, accord: str, manques: list[str]
) -> None:
    """Le nom de `e` figure dans la sortie de son générateur (lisible) ; sinon le manque."""
    nom = _texte(e.get("nom"))
    if not nom:
        manques.append(f"{qui} : nom absent")
    elif texte is not None and not figure(nom, texte):
        manques.append(f"{qui} : {accord} de la sortie de son générateur « {gen} »")


def _qui(cle: str, i: int, e: dict) -> str:
    nom = _texte(e.get("nom"))
    return f"{cle}[{i}] « {nom} »" if nom else f"{cle}[{i}]"


def _texte(x: Any) -> str:
    return x.strip() if isinstance(x, str) else ""


def _norme(texte: str) -> str:
    return " ".join(texte.split()).casefold()


def _entier(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)
