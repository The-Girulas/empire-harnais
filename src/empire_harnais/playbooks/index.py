"""L'index des playbooks au classement (V2-8, V28-14 ; EX-571).

La question 2 du classement est « un playbook couvre-t-il ce cas ? ». Le contexte permanent de
l'orchestrateur ne porte que l'index des skills de Hermes, et cet index ne garde que
`SKILL_PROMPT_DESC_LIMIT = 60` caractères de chaque description (agent/skill_utils.py:839 du
Hermes installé ; rendu `- nom: description`, agent/prompt_builder.py:1320-1359). Un index qui
listerait les déclencheurs dans la description serait donc tronqué : l'index est le corps d'un
skill, et sa description dit seulement quand le charger.

`ecrire_skill` écrit ce skill, une ligne par playbook ; les jetons `{{appel}}` restent bruts (la
relève les rend avec le profil). `ecarts` dit la dérive entre les playbooks et le skill écrit.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

DESCRIPTION_MAX = 60
DESCRIPTION = "Un playbook couvre-t-il ce cas ? À lire au classement."
NOM_DEFAUT = "playbooks"


@dataclass(frozen=True)
class Entree:
    playbook: str
    version: int
    declencheur: str
    niveau: str
    pilote: str
    sha256: str


def _entree(fichier: Path) -> Entree:
    octets = fichier.read_bytes()
    try:
        donnees = yaml.safe_load(octets.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"{fichier.name} : playbook illisible") from exc
    if not isinstance(donnees, dict):
        raise ValueError(f"{fichier.name} : playbook illisible (table YAML attendue)")
    declencheur = donnees.get("declencheur")
    if not (isinstance(declencheur, str) and declencheur.strip()):
        raise ValueError(f"{fichier.name} : playbook sans déclencheur")
    version = donnees.get("version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValueError(f"{fichier.name} : playbook sans version entière")
    niveau, pilote = donnees.get("niveau"), donnees.get("pilote")
    if not (isinstance(niveau, str) and isinstance(pilote, str)):
        raise ValueError(f"{fichier.name} : playbook sans niveau ou sans pilote")
    nom = donnees.get("playbook")
    return Entree(
        nom if isinstance(nom, str) and nom else fichier.stem,
        version,
        declencheur,
        niveau,
        pilote,
        hashlib.sha256(octets).hexdigest(),
    )


def construire(dossier: Path | str) -> list[Entree]:
    """Une entrée par `*.yaml` du dossier, triée par nom de fichier."""
    return [_entree(f) for f in sorted(Path(dossier).expanduser().glob("*.yaml"))]


def ligne(entree: Entree) -> str:
    """La ligne d'un playbook dans le skill ; le déclencheur tient sur une ligne."""
    declencheur = " ".join(entree.declencheur.split())
    return (
        f"- {entree.playbook} (v{entree.version}, {entree.niveau}, "
        f"pilote {entree.pilote}) : {declencheur}"
    )


def ecrire_skill(
    dossier: Path | str, sortie: Path | str, reglages: dict[str, Any] | None = None
) -> Path:
    """Écrit `<sortie>/SKILL.md` : l'en-tête `name` et `description`, puis une ligne par playbook."""
    nom = str(config.valeur(reglages or {}, "playbooks.skill_index", NOM_DEFAUT))
    entete = yaml.safe_dump(
        {"name": nom, "description": DESCRIPTION},
        allow_unicode=True,
        sort_keys=False,
        width=10_000,
    )
    corps = [
        "# Les playbooks",
        "",
        "Au classement, question 2 : un playbook couvre-t-il ce cas ? Lire la ligne qui "
        "correspond, puis instancier le playbook par `empire playbooks instancier`.",
        "",
        *(ligne(e) for e in construire(dossier)),
    ]
    destination = Path(sortie).expanduser()
    destination.mkdir(parents=True, exist_ok=True)
    chemin = destination / "SKILL.md"
    chemin.write_text(
        f"---\n{entete}---\n\n" + "\n".join(corps) + "\n", encoding="utf-8"
    )
    return chemin


def _lignes_du_skill(skill: Path) -> dict[str, str]:
    """Le nom de chaque playbook de l'index vers sa ligne ; les lignes `- nom (v…` seules."""
    lignes = {}
    for brute in Path(skill).expanduser().read_text(encoding="utf-8").splitlines():
        if brute.startswith("- ") and " (v" in brute:
            lignes[brute[2:].split(" (v", 1)[0]] = brute
    return lignes


def ecarts(dossier: Path | str, skill: Path | str) -> list[str]:
    """La dérive : `[]` pour un index à jour, sinon une ligne par playbook absent, par ligne
    différente et par playbook de l'index qui n'existe plus."""
    voulues = {e.playbook: ligne(e) for e in construire(dossier)}
    ecrites = _lignes_du_skill(Path(skill))
    manques = [f"{nom} : absent de l'index" for nom in voulues if nom not in ecrites]
    manques += [
        f"{nom} : ligne différente (version, niveau, pilote ou déclencheur changés)"
        for nom, texte in voulues.items()
        if nom in ecrites and ecrites[nom] != texte
    ]
    manques += [
        f"{nom} : dans l'index, mais le playbook n'existe plus"
        for nom in ecrites
        if nom not in voulues
    ]
    return manques
