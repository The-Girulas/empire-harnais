"""Lecture d'un document de sortie : Markdown à frontmatter YAML, ou YAML seul."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


class ErreurDocument(ValueError):
    """Le document ne se lit pas (absent, sans frontmatter, YAML invalide)."""


def resume_yaml(e: yaml.YAMLError, decalage: int = 0) -> str:
    """L'erreur de PyYAML en une ligne, avec sa position dans le fichier (une ligne par manque)."""
    probleme, marque = getattr(e, "problem", None), getattr(e, "problem_mark", None)
    if probleme and marque is not None:
        return f"{probleme} (ligne {marque.line + 1 + decalage}, colonne {marque.column + 1})"
    return " ".join(str(e).split())


def extraire_frontmatter(texte: str) -> dict[str, Any] | None:
    """Le frontmatter d'un texte qui commence par `---`, ou None s'il n'y en a pas."""
    texte = texte.lstrip("\ufeff")
    lignes = texte.splitlines()
    if not lignes or lignes[0].strip() != "---":
        return None
    for i, ligne in enumerate(lignes[1:], start=1):
        if ligne.strip() == "---":
            try:
                donnees = yaml.safe_load("\n".join(lignes[1:i]))
            except yaml.YAMLError as e:
                raise ErreurDocument(
                    f"frontmatter YAML invalide : {resume_yaml(e, decalage=1)}"
                ) from e
            if not isinstance(donnees, dict):
                raise ErreurDocument("frontmatter attendu : un dictionnaire YAML")
            return donnees
    raise ErreurDocument("frontmatter non fermé : une ligne `---` manque")


def lire_document(chemin: str | os.PathLike) -> dict[str, Any]:
    """Les données d'un fichier `.md` (frontmatter) ou `.yaml`/`.yml` (fichier entier)."""
    p = Path(chemin).expanduser()
    if not p.is_file():
        raise ErreurDocument(f"fichier introuvable : {p}")
    texte = p.read_text(encoding="utf-8")
    donnees = extraire_frontmatter(texte)
    if donnees is not None:
        return donnees
    if p.suffix.lower() not in (".yaml", ".yml"):
        raise ErreurDocument(f"aucun frontmatter YAML en tête de {p.name}")
    try:
        donnees = yaml.safe_load(texte)
    except yaml.YAMLError as e:
        raise ErreurDocument(f"YAML invalide : {resume_yaml(e)}") from e
    if not isinstance(donnees, dict):
        raise ErreurDocument("document attendu : un dictionnaire YAML")
    return donnees
