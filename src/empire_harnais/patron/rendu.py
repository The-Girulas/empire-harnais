"""Le rendu du skill : textes Markdown et gabarits YAML tirés de contrats.yaml.

Déterministe : aucun horodatage, l'ordre est celui des contrats.
"""

from __future__ import annotations

import unicodedata
from typing import Any

TYPES_LISIBLES = {
    "texte": "texte",
    "entier": "entier",
    "nombre": "nombre",
    "booleen": "true ou false",
    "date": "date AAAA-MM-JJ",
    "choix": "choix",
    "liste": "liste",
    "objet": "objet",
    "sources": "sources",
    "chemin": "chemin",
    "carte_brouillard": "chemin de la carte du brouillard",
    "outils": "outil: trace",
}
VIDES = {
    "texte": '""',
    "chemin": '""',
    "carte_brouillard": '""',
    "sources": "[]",
    "outils": "{}",
}


def slug(texte: str) -> str:
    """`Reconnaître` devient `reconnaitre`."""
    sans = "".join(
        c
        for c in unicodedata.normalize("NFD", texte)
        if unicodedata.category(c) != "Mn"
    )
    return sans.lower().replace(" ", "-")


def bornes(spec: dict) -> str:
    bas, haut = spec.get("min"), spec.get("max")
    if bas is not None and haut is not None:
        return f"de {bas} à {haut}"
    if bas is not None:
        return f"au moins {bas}"
    return f"au plus {haut}" if haut is not None else ""


def valeurs(spec: dict) -> str:
    """Les valeurs permises d'un champ, en clair."""
    if spec.get("valeurs") is not None:
        return " | ".join(
            str(v).lower() if isinstance(v, bool) else str(v) for v in spec["valeurs"]
        )
    return bornes(spec)


# ------------------------------------------------------------------ les gabarits YAML


def _commentaire(spec: dict) -> str:
    parts = ["facultatif"] if spec.get("facultatif") else []
    parts.append(TYPES_LISIBLES[spec["type"]])
    if spec["type"] == "liste" and spec.get("vide_permis"):
        parts.append("vide permis")
    if valeurs(spec):
        parts.append(valeurs(spec))
    if spec.get("aide"):
        parts.append(spec["aide"])
    return "  # " + " ; ".join(parts)


def _scalaire(nom: str, spec: dict, etape: int | None) -> str:
    if nom == "etape" and etape is not None:
        return str(etape)
    if spec["type"] == "liste":
        return "[]"
    return VIDES.get(spec["type"], "null")


def gabarit(champs: dict, etape: int | None = None, retrait: int = 0) -> list[str]:
    """Les lignes YAML d'un gabarit : chaque champ, une valeur vide, un commentaire."""
    lignes: list[str] = []
    marge = " " * retrait
    for nom, spec in champs.items():
        element = spec.get("element", {})
        if spec["type"] == "objet":
            lignes.append(f"{marge}{nom}:{_commentaire(spec)}")
            lignes += gabarit(spec.get("champs", {}), None, retrait + 2)
        elif spec["type"] == "liste" and element.get("type") == "objet":
            lignes.append(f"{marge}{nom}:{_commentaire(spec)}")
            bloc = gabarit(element.get("champs", {}), None, retrait + 4)
            bloc[0] = f"{marge}  - {bloc[0].lstrip()}"
            lignes += bloc
        else:
            lignes.append(
                f"{marge}{nom}: {_scalaire(nom, spec, etape)}{_commentaire(spec)}"
            )
    return lignes


# ------------------------------------------------------------------ les tableaux Markdown


def tableau(entetes: list[str], lignes: list[list[str]]) -> list[str]:
    sortie = [
        "| " + " | ".join(entetes) + " |",
        "| " + " | ".join("---" for _ in entetes) + " |",
    ]
    return sortie + [
        "| " + " | ".join(c.replace("|", "\\|") for c in ligne) + " |"
        for ligne in lignes
    ]


def lignes_champs(champs: dict, prefixe: str = "") -> list[list[str]]:
    """Une ligne de tableau par champ, sous-champs compris (`tolerances.delai`, `options[].nom`)."""
    lignes = []
    for nom, spec in champs.items():
        chemin = f"{prefixe}{nom}"
        oblig = "non" if spec.get("facultatif") else "oui"
        if spec["type"] == "liste" and spec.get("vide_permis"):
            oblig += ", vide permis"
        lignes.append(
            [
                f"`{chemin}`",
                TYPES_LISIBLES[spec["type"]],
                valeurs(spec) or " ",
                oblig,
                spec.get("aide", " "),
            ]
        )
        if spec["type"] == "objet":
            lignes += lignes_champs(spec.get("champs", {}), f"{chemin}.")
        element = spec.get("element", {})
        if spec["type"] == "liste" and element.get("type") == "objet":
            lignes += lignes_champs(element.get("champs", {}), f"{chemin}[].")
        elif spec["type"] == "liste" and element.get("valeurs"):
            lignes.append(
                [
                    f"`{chemin}[]`",
                    TYPES_LISIBLES[element["type"]],
                    valeurs(element),
                    "oui",
                    " ",
                ]
            )
    return lignes


def _conditions(conditions: list, prefixe: str) -> list[str]:
    phrases = []
    for c in conditions or []:
        si = ", ".join(
            f"`{prefixe}{k}` = {str(v).lower() if isinstance(v, bool) else v}"
            for k, v in c["si"].items()
        )
        exige = ", ".join(f"`{prefixe}{e}`" for e in c["exige"])
        accord = "exigé" if len(c["exige"]) == 1 else "exigés"
        phrases.append(f"Si {si} : {exige} {accord}.")
    return phrases


def conditions(champs: dict, racine: list | None, prefixe: str = "") -> list[str]:
    """Les conditions d'un objet et de ses sous-objets, en phrases."""
    phrases = _conditions(racine or [], prefixe)
    for nom, spec in champs.items():
        if spec["type"] == "objet":
            phrases += conditions(
                spec.get("champs", {}), spec.get("conditions"), f"{prefixe}{nom}."
            )
        element = spec.get("element", {})
        if spec["type"] == "liste" and element.get("type") == "objet":
            phrases += conditions(
                element.get("champs", {}),
                element.get("conditions"),
                f"{prefixe}{nom}[].",
            )
    return phrases


def regle(r: dict) -> str:
    """Une règle transverse, en une phrase."""
    t = r["type"]
    textes = {
        "reference": lambda: (
            f"`{r['champ']}` désigne un élément de `{r['cible']}`"
            + (f", ou : {', '.join(r.get('aussi', []))}" if r.get("aussi") else "")
            + "."
        ),
        "uniques": lambda: f"`{r['champ']}` sans doublon.",
        "chaque_cible_servie": lambda: (
            f"Chaque `{r['cible']}` a au moins un `{r['champ']}`."
        ),
        "sans_cycle": lambda: f"Aucun cycle dans `{r['noeuds']}` par `{r['aretes']}`.",
        "couvre": lambda: f"`{r['champ']}` couvre : {', '.join(r['valeurs'])}.",
        "different": lambda: f"`{r['champs'][0]}` et `{r['champs'][1]}` diffèrent.",
        "au_moins": lambda: f"`{r['champ']}` au moins égal à `{r['reference']}`.",
        "interdit_si": lambda: (
            "Si "
            + ", ".join(f"`{k}` = {v}" for k, v in r["si"].items())
            + f" : aucun `{r['champ']}` = {r['interdit']}."
        ),
        "min_selon_palier": lambda: (
            f"Au moins N `{r['champ']}` dès un palier : "
            + ", ".join(f"{p} : {n}" for p, n in r.get("defauts", {}).items())
            + f" (réglage `{r['reglage']}`)."
            if r.get("defauts")
            else f"Au moins N `{r['champ']}` dès un palier (réglage `{r['reglage']}`, "
            f"clé `{r.get('cle')}`) ; un palier sans minimum n'exige rien."
        ),
        "familles_selon_palier": lambda: (
            f"Au moins N valeurs distinctes de `{r['champ']}` dès un palier (réglage "
            f"`{r['reglage']}`) ; un palier sans minimum n'exige rien."
        ),
        "couvre_reglage": lambda: (
            f"`{r['champ']}` prend une valeur de `{r['reglage']}`. Quand l'outil "
            f"`{r['si_outil']}` est exigé, chacune de ces valeurs est un `{r['champ']}`, ou "
            f"un élément de `{r['ecartes']}` avec sa `{r['raison']}`."
        ),
        "jamais": lambda: (
            f"`{r['champ']}` ne vaut jamais {r['valeur']} : {r['texte']}."
        ),
        "liste_min_reglage": lambda: (
            f"Quand l'outil `{r['si_outil']}` est exigé, `{r['champ']}` compte au moins N "
            f"éléments (réglage `{r['reglage']}`)."
        ),
        "lignes_max": lambda: (
            f"{r['nom'].capitalize()} (`{r['champ']}`) tient en au plus N lignes non vides "
            f"(réglage `{r['reglage']}`)."
        ),
        "sous_seuil_exige": lambda: (
            f"Sous le seuil `{r['reglage']}`, `{r['exige']}` est exigé"
            + (
                ", et toujours tant que ce seuil vaut null (non mesuré)."
                if r.get("sans_seuil") == "exige"
                else "."
            )
        ),
        "egal_reglage": lambda: (
            f"`{r['champ']}` est le nom du réglage `{r['reglage']}`."
        ),
        "si_vide_exige": lambda: (
            f"Si `{r['champ']}` est vide, `{r['exige']}` est exigé."
        ),
        "generateurs_relies": lambda: (
            f"Dès qu'un palier exige un minimum de générateurs (réglage `{r['reglage']}`, "
            f"clé `{r['cle']}`), la fiche se relie aux sorties de ses générateurs : chaque "
            "`generateurs[]` porte `sortie` (relatif au dossier de la fiche, ou absolu) et "
            "`empreinte` (le SHA-256 du fichier) ; chaque `options[]` et `finalistes[]` porte "
            "`generateur` ; chaque `passes[]` porte `generateur`, `sortie` et `empreinte` ; "
            "chaque `options[]` porte `passe`, le rang d'une passe de son générateur. Sont "
            "refusés : un fichier absent ou d'une autre empreinte ; un générateur sans option "
            "attribuée ; une option ou un finaliste dont le nom n'est pas dans la sortie de son "
            "générateur (sans égard à la casse ni aux blancs répétés) ; une option dont le nom "
            "n'est pas dans la sortie de sa passe ; un `apport` qui diffère du nombre d'options "
            "attribuées à sa passe. Un palier sans minimum n'exige rien de neuf."
        ),
        "portes_du_niveau": lambda: (
            f"`{r['champ']}` contient chaque porte que le niveau de la fiche exige."
        ),
        "exige_en_fin": lambda: (
            f"`{r['champ']}` est exigé quand le niveau est dans `{r['reglage']}`"
            + (
                f" et l'étape {r['etape']} dans `{r['reglage_etapes']}`."
                if "reglage_etapes" in r
                else "."
            )
        ),
        "exige_si_porte_reglee": lambda: (
            f"`{r['champ']}` est exigé quand le niveau exige une porte de `{r['reglage']}`."
        ),
        "egal_reglage_si_pose": lambda: (
            f"`{r['champ']}` est le nom du réglage `{r['reglage']}`, quand il est posé."
        ),
        "different_reglage": lambda: (
            f"`{r['champ']}` diffère du nom du réglage `{r['reglage']}`, quand il est posé."
        ),
        "hypotheses_non_expirees": lambda: (
            "Une hypothèse dont `expire_le` précède `mise_a_jour.le` est refusée."
        ),
        "descente_reversible": lambda: (
            "Quand `version_reversible.retenue` est vrai, `palier` est un cran sous "
            "`version_reversible.palier_initial` (D0 reste D0)."
        ),
    }
    return textes[t]()


def entete(meta: dict[str, Any]) -> str:
    """Le frontmatter YAML du SKILL.md, écrit à la main pour un ordre fixe."""
    tags = ", ".join(meta["tags"])
    return (
        f'---\nname: {meta["name"]}\ndescription: "{meta["description"]}"\n'
        f'version: "{meta["version"]}"\nmetadata:\n  hermes:\n    tags: [{tags}]\n'
        f"    category: {meta['category']}\n---\n"
    )
