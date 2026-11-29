"""Lecture du code installé de la passerelle : les tâches qu'elle lance, appels sur plusieurs lignes.

Lecture seule, sans rien importer de Hermes. Deux recherches, dans tout `gateway/*.py` :
- chaque appel `_spawn_supervised(fabrique, "nom", ...)` (gateway/run_adapters.py:456), lu
  jusqu'à sa parenthèse fermante ; un nom en f-string (`f"process_watcher:{...}"`) donne un
  gabarit ; un nom variable (la relance du superviseur, la boucle sur les tuples de veilleurs)
  est laissé aux autres recherches ;
- chaque `create_task(` d'une fonction de démarrage : toute fonction des fichiers réglés
  (`pulse.passerelle.demarrage.fichiers`) et toute fonction dont le nom commence par un
  préfixe réglé (`pulse.passerelle.demarrage.prefixes`).
Un extrait enregistré `<nom>.txt` (fixtures) tient lieu du fichier : il garde les lignes utiles
à leur numéro d'origine et vide les autres, donc les lieux cités restent justes.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

SPAWN = re.compile(r"(?<!def )\b_spawn_supervised\(")
DEF = re.compile(r"^( {0,4})(?:async\s+)?def\s+(\w+)\s*\(", re.MULTILINE)
CREATE_TASK = re.compile(r"\bcreate_task\(\s*(?:[\w.]+\.)?(\w+)")
LITTERAL = re.compile(r"^(f?)([\"'])(.*)\2$", re.DOTALL)
PARAMETRE = re.compile(r"^\w+\s*=")


def lire(fichier: Path) -> str:
    """Le fichier, ou son extrait enregistré `<nom>.txt` ; texte vide s'il manque."""
    for candidat in (fichier, fichier.with_name(fichier.name + ".txt")):
        if candidat.is_file():
            return candidat.read_text(encoding="utf-8", errors="replace")
    return ""


def sources_gateway(code: Path) -> list[Path]:
    """Les modules de gateway/, sous leur nom `.py` (un extrait `.py.txt` compte pour lui)."""
    noms = {f.name.removesuffix(".txt") for f in (code / "gateway").glob("*.py*")}
    return [code / "gateway" / n for n in sorted(noms) if n.endswith(".py")]


def ligne(texte: str, position: int) -> int:
    return texte.count("\n", 0, position) + 1


def fin_appel(texte: str, ouvrante: int) -> int:
    """L'indice de la parenthèse qui ferme celle d'`ouvrante` (chaînes et commentaires sautés)."""
    profondeur, guillemet, i = 0, "", ouvrante
    while i < len(texte):
        c = texte[i]
        if guillemet:
            if c == "\\":
                i += 1
            elif c == guillemet:
                guillemet = ""
        elif c in "\"'":
            guillemet = c
        elif c == "#":
            suite = texte.find("\n", i)
            i = suite if suite >= 0 else len(texte)
            continue
        elif c in "([{":
            profondeur += 1
        elif c in ")]}":
            profondeur -= 1
            if profondeur == 0:
                return i
        i += 1
    return len(texte)


def arguments(interieur: str) -> list[str]:
    """Les arguments de premier niveau d'un appel (le texte entre ses parenthèses)."""
    sortie, profondeur, guillemet, debut = [], 0, "", 0
    for i, c in enumerate(interieur):
        if guillemet:
            if c == guillemet and interieur[i - 1] != "\\":
                guillemet = ""
        elif c in "\"'":
            guillemet = c
        elif c in "([{":
            profondeur += 1
        elif c in ")]}":
            profondeur -= 1
        elif c == "," and profondeur == 0:
            sortie.append(interieur[debut:i])
            debut = i + 1
    sortie.append(interieur[debut:])
    nettoyes = [re.sub(r"#[^\n]*", "", a).strip() for a in sortie]
    return [a for a in nettoyes if a]


def fonction_de(fabrique: str) -> str | None:
    """La fonction qu'une fabrique lance : `self._x`, `lambda: f(self)`, `lambda w=w: self._g(w)`."""
    corps = re.sub(r"^lambda[^:]*:", "", fabrique.strip()).strip()
    m = re.match(r"(?:\w+\.)*(\w+)", corps)
    return m.group(1) if m else None


def nom_de_tache(argument: str) -> tuple[str | None, str | None]:
    """(nom, gabarit) : `"x"` donne x ; `f"x:{...}"` donne x et le gabarit `x:<...>`."""
    m = LITTERAL.match(argument.strip())
    if not m:
        return None, None
    contenu = m.group(3)
    if m.group(1) and "{" in contenu:
        tete = contenu.split("{", 1)[0]
        return tete.rstrip(":_-") or None, re.sub(r"\{[^}]*\}", "<…>", contenu)
    return contenu, None


def supervisees(code: Path) -> list[dict[str, Any]]:
    """Chaque `_spawn_supervised(...)` nommé par un littéral, dans tout gateway/*.py."""
    sortie: list[dict[str, Any]] = []
    for fichier in sources_gateway(code):
        texte = lire(fichier)
        for m in SPAWN.finditer(texte):
            ouvrante = m.end() - 1
            args = arguments(texte[ouvrante + 1 : fin_appel(texte, ouvrante)])
            positionnels = [a for a in args if not PARAMETRE.match(a)]
            nommes = [a.split("=", 1)[1] for a in args if a.startswith("name=")]
            brut = (positionnels[1:2] or nommes or [""])[0]
            nom, gabarit = nom_de_tache(brut)
            if not nom:
                continue
            sortie.append(
                {
                    "nom": nom,
                    "gabarit": gabarit,
                    "fonction": fonction_de(positionnels[0]) if positionnels else None,
                    "lieu": f"gateway/{fichier.name}:{ligne(texte, m.start())}",
                }
            )
    return sortie


def _fonctions(texte: str) -> list[tuple[str, int, int]]:
    """(nom, début, fin) des fonctions de premier niveau et des méthodes (retrait de 0 à 4)."""
    defs = [(m.group(2), m.start()) for m in DEF.finditer(texte)]
    bornes = [d[1] for d in defs[1:]] + [len(texte)]
    return [(nom, debut, fin) for (nom, debut), fin in zip(defs, bornes)]


def _est_commentaire(texte: str, position: int) -> bool:
    debut = texte.rfind("\n", 0, position) + 1
    return texte[debut:position].lstrip().startswith("#")


def nom_de_demarrage(fonction: str, prefixes: list[str]) -> str:
    for prefixe in prefixes:
        if fonction.startswith(prefixe):
            return fonction[len(prefixe) :]
    return fonction.lstrip("_")


def demarrage(code: Path, reglage: dict[str, Any]) -> list[dict[str, Any]]:
    """Le premier `create_task(` de chaque fonction de démarrage, nommé d'après la fonction."""
    fichiers = set(reglage.get("fichiers") or [])
    prefixes = list(reglage.get("prefixes") or [])
    sortie: list[dict[str, Any]] = []
    for fichier in sources_gateway(code):
        relatif = f"gateway/{fichier.name}"
        texte = lire(fichier)
        for fonction, debut, fin in _fonctions(texte):
            if relatif not in fichiers and not fonction.startswith(tuple(prefixes)):
                continue
            appels = [
                m
                for m in CREATE_TASK.finditer(texte, debut, fin)
                if not _est_commentaire(texte, m.start())
            ]
            if not appels:
                continue
            sortie.append(
                {
                    "nom": nom_de_demarrage(fonction, prefixes),
                    "fonction": fonction,
                    "coroutine": appels[0].group(1),
                    "lieu": f"{relatif}:{ligne(texte, appels[0].start())}",
                }
            )
    return sortie
