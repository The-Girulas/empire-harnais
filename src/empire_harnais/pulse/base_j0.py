"""Le changement depuis J0 pour les catégories sans identifiant (X49, R49).

L'inventaire de J0 (`[source privée]`) n'a pas d'identifiant pour la passerelle, le
Tableau, les scripts et les webhooks. La clé de comparaison de chacune, choisie ici :
- kanban : l'identifiant du catalogue (`kanban:dispatcher`, `kanban:decomposeur`…). J0 décrit
  le dispatcher dans la ligne « Dispatcher Kanban » du § 6, et l'état du décomposeur par le texte
  `auto_decompose: <valeur>` de cette ligne ;
- passerelle : l'identifiant du catalogue (le nom de la tâche interne), sauf deux familles que
  J0 décrit d'une ligne, sans profil ni site : les adaptateurs (`passerelle:adaptateurs`, ligne
  « Adaptateurs de messagerie ») et chaque plugin (`passerelle:plugin:<dossier>`, ligne
  « Mémoire mnemosyne » pour mnemosyne) ;
- scripts : le nom du fichier (`scripts:<nom>`), seul donné par J0 pour chacun (§ 3, colonne
  « Ce qu'il réveille » ; § 4, colonne « Script » ; § 5, toutes les colonnes) ;
- webhooks : une seule clé, `webhooks:plateforme` ; J0 n'en a qu'une ligne (« aucun »), le
  catalogue une par profil, regroupées : active si l'une l'est.
Ces catégories ne se comparent que si la base porte le § 6 (l'inventaire entier) : un extrait sans
lui les laisse « non comparées ».
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

CATEGORIES = ("kanban", "passerelle", "scripts", "webhooks")
# Libellé de la ligne du § 6 -> (clé, catégorie, état lu). L'état du Ticker du Desktop dépend des
# backends ouverts à l'instant du relevé, que J0 ne dit pas : il n'est pas comparé.
MECANISMES = {
    "Ticker cron": ("passerelle:cron_ticker", "passerelle", True),
    "Ticker du Desktop": ("passerelle:desktop_cron_ticker", "passerelle", False),
    "Dispatcher Kanban": ("kanban:dispatcher", "kanban", True),
    "Curateur des skills": ("passerelle:Curator tick", "passerelle", True),
    "Mémoire mnemosyne": ("passerelle:plugin:mnemosyne", "passerelle", True),
    "Adaptateurs de messagerie": ("passerelle:adaptateurs", "passerelle", True),
    "Webhooks": ("webhooks:plateforme", "webhooks", True),
}
DECOMPOSE = re.compile(r"auto_decompose:\s*(true|false)")
CODE = re.compile(r"`([^`]+)`")
SCRIPT = re.compile(r"[\w./~-]+\.(?:py|sh)$")


def cle(d: dict[str, Any]) -> str:
    """La clé de comparaison d'une entrée du catalogue (voir l'en-tête)."""
    ident, cat = d["id"], d["categorie"]
    if ident.startswith("passerelle:adaptateur:"):
        return "passerelle:adaptateurs"
    if ident.startswith("passerelle:plugin:"):
        return "passerelle:plugin:" + ident.split(":")[3]
    if cat == "webhooks":
        return "webhooks:plateforme"
    if cat == "scripts":
        return f"scripts:{d.get('nom') or Path(ident.split(':', 1)[1]).name}"
    return ident


def regrouper(declencheurs: list[dict[str, Any]], cats: set[str]) -> dict[str, dict]:
    """Les entrées du catalogue par clé de comparaison ; un groupe est actif si l'un l'est."""
    groupes: dict[str, dict[str, Any]] = {}
    for d in declencheurs:
        if d["categorie"] not in cats:
            continue
        k = cle(d)
        deja = groupes.get(k)
        if deja is None:
            groupes[k] = {**d, "id": k, "membres": [d["id"]]}
        else:
            etat = "actif" if "actif" in (deja["etat"], d["etat"]) else deja["etat"]
            groupes[k] = {**deja, "etat": etat, "membres": deja["membres"] + [d["id"]]}
    return groupes


def _entree(ident: str, cat: str, etat: str | None, numero: int) -> dict[str, Any]:
    return {"id": ident, "categorie": cat, "etat": etat, "ligne": numero}


def _mecanisme(cellules: list[str], numero: int) -> list[dict[str, Any]]:
    libelle = cellules[0]
    if libelle not in MECANISMES:
        return []
    ident, cat, lu = MECANISMES[libelle]
    aucun = len(cellules) > 2 and cellules[2].strip().lower() == "aucun"
    etat = ("desactive" if aucun else "actif") if lu else None
    sortie = [_entree(ident, cat, etat, numero)]
    m = DECOMPOSE.search(" ".join(cellules))
    if ident == "kanban:dispatcher" and m:
        decomp = "actif" if m.group(1) == "true" and etat == "actif" else "desactive"
        sortie.append(_entree("kanban:decomposeur", "kanban", decomp, numero))
    return sortie


def _scripts(cellules: list[str], numero: int) -> list[dict[str, Any]]:
    noms = {
        Path(mot).name
        for cel in cellules
        for code in CODE.findall(cel)
        for mot in code.split()
        if SCRIPT.match(mot)
    }
    return [_entree(f"scripts:{n}", "scripts", None, numero) for n in sorted(noms)]


def lire(texte: str) -> dict[str, dict[str, Any]]:
    """Les entrées des catégories sans identifiant ; vide si la base n'a pas de § 6."""
    if not re.search(r"^## 6\.", texte, re.MULTILINE):
        return {}
    entrees: dict[str, dict[str, Any]] = {}
    section = 0
    for numero, ligne in enumerate(texte.splitlines(), start=1):
        if m := re.match(r"^## (\d+)\.", ligne):
            section = int(m.group(1))
            continue
        if not ligne.startswith("| ") or ligne.startswith("| ---"):
            continue
        cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
        if section == 6:
            trouves = _mecanisme(cellules, numero)
        elif section == 3 and len(cellules) > 5:
            trouves = _scripts([cellules[5]], numero)
        elif section == 4 and len(cellules) > 1:
            trouves = _scripts([cellules[1]], numero)
        elif section == 5:
            trouves = _scripts(cellules, numero)
        else:
            trouves = []
        for e in trouves:
            entrees.setdefault(e["id"], e)
    return entrees


def note_non_inventoriee(
    d: dict[str, Any], hermes_avant: str | None, hermes_apres: str | None
) -> dict[str, Any] | None:
    """Une tâche du code de la passerelle, absente de J0 : J0 ne nommait que ses mécanismes."""
    preuve = d.get("preuve") or ""
    if d["categorie"] != "passerelle" or not preuve.startswith(
        ("gateway/", "cron/", "hermes_cli/")
    ):
        return None
    meme = hermes_avant and hermes_avant == hermes_apres
    suite = (
        f"même version de Hermes ({hermes_apres})"
        if meme
        else f"présence en J0 non établie (Hermes {hermes_avant or '?'} alors, {hermes_apres or '?'} au catalogue)"
    )
    return {
        "raison": f"tâche du code installé, non inventoriée en J0 (le § 6 ne nomme que ses mécanismes) ; {suite}",
        "source": preuve,
    }
