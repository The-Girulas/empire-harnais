"""Les cartes de la Poste : un mail d'un expéditeur surveillé devient une carte (C13-4, P7).

Seules commandes de `hermes` que lancent les scripts, toutes de carte (R19) :
`<commandes.hermes> -p <profil> kanban --board <board> create <titre> --body-file <fichier>
--assignee <assigné> --idempotency-key courrier-<identifiant> --json`, puis
`... kanban --board <board> attach <id> <fichier> --name=<nom>` par pièce, et
`... attachments <id> --json` pour ne joindre aucune pièce deux fois. Une clé connue rend la même
carte (hermes_cli/kanban_parser.py:181-183) ; une pièce est copiée à la carte, 25 Mo au plus
(hermes_cli/kanban_db.py:135). L'environnement passé à `hermes` est sans les noms des clés des
boîtes (`cles.environnement_sans`).
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

DELAI_S = 120
PIECE_MAX = 25 * 1024 * 1024
TITRE_MAX = 120
CRITERES = (
    "Critères : fini quand le mail est traité dans ton domaine, ou rendu à la Maréchale "
    "avec son motif."
)
TEXTE_ENTIER = "texte-entier.txt"
ID_TEXTE = re.compile(r"\b(t_[0-9A-Za-z]+)\b")


def titre(objet: str) -> str:
    """Le titre : l'objet décodé, jamais « N2 · » en tête (le général juge l'échéance)."""
    court = " ".join(objet.split())
    if len(court) > TITRE_MAX:
        court = court[: TITRE_MAX - 1] + "…"
    return f"Courrier · {court}"


def corps(
    *,
    identifiant: str,
    date: str,
    adresse: str,
    boite: str,
    dossier: str,
    objet: str,
    pieces: list[str],
    texte: str,
    maximum: int,
    trop_grandes: list[str],
    nom_texte: str = TEXTE_ENTIER,
) -> str:
    """Le corps de la carte, ses critères en tête (le juge ne lit que le début)."""
    lignes = [
        CRITERES,
        "",
        f"Mail : {identifiant} · {date} · {adresse} · {boite} / {dossier}",
        f"Objet : {objet}",
        f"Pièces : {', '.join(pieces) if pieces else 'aucune'}",
    ]
    if trop_grandes:
        lignes.append(
            "Pièces non jointes, plus de 25 Mo, à récupérer dans la boîte par le "
            "principal : " + ", ".join(trop_grandes)
        )
    if len(texte) <= maximum:
        lignes += ["", "Texte :", texte]
    else:
        lignes += [
            "",
            f"Texte, tronqué à {maximum} signes sur {len(texte)} ; "
            f"le texte entier en pièce jointe, {nom_texte} :",
            texte[:maximum],
        ]
    return "\n".join(lignes) + "\n"


@dataclass(frozen=True)
class Tableau:
    """Les commandes de carte d'un profil sur un board."""

    hermes: tuple[str, ...]
    profil: str
    board: str
    env: dict[str, str]

    def _lancer(self, *reste: str) -> subprocess.CompletedProcess | None:
        argv = [
            *self.hermes,
            "-p",
            self.profil,
            "kanban",
            "--board",
            self.board,
            *reste,
        ]
        try:
            return subprocess.run(
                argv,
                env=self.env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=DELAI_S,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    def creer(self, titre: str, fichier: Path, assigne: str, cle: str) -> str | None:
        """L'id de la carte créée (ou rendue par sa clé) ; None sur un échec."""
        fait = self._lancer(
            "create",
            titre,
            "--body-file",
            str(fichier),
            "--assignee",
            assigne,
            "--idempotency-key",
            cle,
            "--json",
        )
        if fait is None or fait.returncode != 0:
            return None
        return _id(fait.stdout)

    def joindre(self, carte: str, fichier: Path, nom: str) -> bool:
        fait = self._lancer("attach", carte, str(fichier), f"--name={nom}")
        return fait is not None and fait.returncode == 0

    def pieces(self, carte: str) -> set[str] | None:
        """Les noms des pièces de la carte ; None si la liste ne se lit pas."""
        fait = self._lancer("attachments", carte, "--json")
        if fait is None or fait.returncode != 0:
            return None
        try:
            liste = json.loads(fait.stdout or "[]")
        except ValueError:
            return None
        if not isinstance(liste, list):
            return None
        return {str(p.get("filename")) for p in liste if isinstance(p, dict)}


def _id(sortie: str) -> str | None:
    try:
        donnees = json.loads(sortie or "")
    except ValueError:
        donnees = None
    if isinstance(donnees, dict) and isinstance(donnees.get("id"), str):
        return donnees["id"] or None
    trouve = ID_TEXTE.search(sortie or "")
    return trouve.group(1) if trouve else None
