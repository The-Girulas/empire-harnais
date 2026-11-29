"""Les entrées d'un registre : un titre `## …` suivi d'un bloc ```yaml de champs.

Format d'une entrée (gabarit `gabarits/entree.md`) :

    ## <identifiant> · <titre>

    ```yaml
    id: <identifiant>
    ...
    ```

    Texte libre.

Le premier bloc YAML d'une section porte les champs de l'entrée ; une section sans bloc
YAML n'est pas une entrée. Les titres et blocs dans l'en-tête ou dans un autre bloc de code
sont ignorés.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import yaml

from .redacteur import bloc_entete

OUVERTURES_YAML = ("```yaml", "```yml", "~~~yaml", "~~~yml")


@dataclass(frozen=True)
class Entree:
    """Une entrée de registre : son titre, sa ligne, ses champs ou l'erreur de lecture."""

    titre: str
    ligne: int
    donnees: dict[str, Any] | None
    erreur: str | None = None

    @property
    def ident(self) -> str:
        if self.donnees and self.donnees.get("id") not in (None, ""):
            return str(self.donnees["id"])
        return self.titre.split("·")[0].strip() or f"ligne {self.ligne}"


def _debut_du_corps(lignes: list[str], contenu: str) -> int:
    """L'indice de la première ligne après l'en-tête YAML (0 sans en-tête)."""
    if bloc_entete(contenu) is None:
        return 0
    return (
        next(
            i for i, ligne in enumerate(lignes[1:], start=1) if ligne.rstrip() == "---"
        )
        + 1
    )


def _sections(lignes: list[str], debut: int) -> list[tuple[int, str, list[str]]]:
    """(indice du titre, titre, lignes de la section) pour chaque titre `## `."""
    sections: list[tuple[int, str, list[str]]] = []
    dans_bloc = False
    for i in range(debut, len(lignes)):
        ligne = lignes[i]
        if ligne.lstrip().startswith(("```", "~~~")):
            dans_bloc = not dans_bloc
        if not dans_bloc and ligne.startswith("## "):
            sections.append((i, ligne[3:].strip(), []))
        elif sections:
            sections[-1][2].append(ligne)
    return sections


def _premier_bloc_yaml(lignes: list[str]) -> str | None:
    for i, ligne in enumerate(lignes):
        if ligne.strip().lower() in OUVERTURES_YAML:
            cloture = ligne.strip()[:3]
            for j in range(i + 1, len(lignes)):
                if lignes[j].strip() == cloture:
                    return "\n".join(lignes[i + 1 : j])
            return "\n".join(lignes[i + 1 :])
    return None


def _lire_bloc(titre: str, numero: int, bloc: str) -> Entree:
    try:
        donnees = yaml.safe_load(bloc)
    except yaml.YAMLError as e:
        probleme = getattr(e, "problem", None) or str(e)
        return Entree(titre, numero, None, f"bloc YAML illisible ({probleme})")
    if not isinstance(donnees, dict):
        return Entree(
            titre, numero, None, "bloc YAML illisible (une table de champs attendue)"
        )
    return Entree(titre, numero, donnees)


def entrees(contenu: str) -> list[Entree]:
    """Les entrées du registre, dans l'ordre du fichier."""
    lignes = contenu.splitlines()
    resultat: list[Entree] = []
    for indice, titre, section in _sections(lignes, _debut_du_corps(lignes, contenu)):
        bloc = _premier_bloc_yaml(section)
        if bloc is not None:
            resultat.append(_lire_bloc(titre, indice + 1, bloc))
    return resultat
