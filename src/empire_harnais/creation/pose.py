"""La pose dans le `config.yaml` du profil créé (arbitrages 3, 7 et 19 de l'intégration de la
vague 2 ; décision du principal du 18/11, « les terminaux des généraux »).

- Le terminal : `generaux.<g>.terminal`, jugé par `releve/terminal.refus_table` (les zones,
  `chemins.hermes` comprise ; la lecture seule du Contrôleur) et posé par
  `config_profil.avec_terminal`, l'opération de la relève : jamais par `config set`, que Hermes
  recopierait dans le `.env` (hermes_cli/config.py:3510-3513), jamais dans un `.env`.
- `approvals.deny` fusionné, pour un profil gardé ou l'orchestratrice (`releve/approbations.py`).
- `generaux.<g>.max_turns`, posé en `agent.max_turns` par `config set` (une clé à point, qui ne va
  pas au `.env`) ; une fiche qui le pose à une autre valeur est refusée.

`<g>` est le général dont la table se lit : la recrue elle-même, ou la source d'un clone d'essai
(`clone_de`), qui reçoit ainsi le terminal et les réglages de sa source.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from empire_harnais.gardes_forge import fusionner
from empire_harnais.releve import approbations, config_profil, terminal
from empire_harnais.releve.secrets_unis import regles_depot

GENRE = "config"
CLE_TOURS = "agent.max_turns"


def tours(reglages: dict[str, Any], general: str) -> Any:
    """`generaux.<general>.max_turns`, `None` s'il n'est pas posé."""
    generaux = reglages.get("generaux")
    entree = generaux.get(general) if isinstance(generaux, dict) else None
    return entree.get("max_turns") if isinstance(entree, dict) else None


def reglages_avec_tours(
    de_la_fiche: dict[str, Any], reglages: dict[str, Any], general: str
) -> dict[str, Any]:
    """Les réglages de la fiche, puis `agent.max_turns` d'empire.yaml s'ils ne le posent pas."""
    sortie = dict(de_la_fiche)
    valeur = tours(reglages, general)
    if valeur is not None and CLE_TOURS not in sortie:
        sortie[CLE_TOURS] = valeur
    return sortie


def refus(
    reglages: dict[str, Any], nom: str, general: str, de_la_fiche: dict[str, Any]
) -> list[str]:
    """Les refus de la pose : la table du terminal, les réglages `gardes_forge`, le conflit de
    `agent.max_turns` entre la fiche et empire.yaml (la clé nommée, jamais les valeurs)."""
    table = terminal.table_de(reglages, general)
    sortie = terminal.refus_table(general, table, reglages, regles_depot(reglages), nom)
    sortie += approbations.refus_de(reglages, nom, general)
    valeur = tours(reglages, general)
    if (
        valeur is not None
        and CLE_TOURS in de_la_fiche
        and de_la_fiche[CLE_TOURS] != valeur
    ):
        sortie.append(
            f"réglage {CLE_TOURS} : la fiche le pose à une autre valeur que "
            f"generaux.{general}.max_turns d'empire.yaml ; une seule source par réglage"
        )
    return sortie


def geste(
    reglages: dict[str, Any], nom: str, general: str, foyer: Path
) -> dict[str, Any] | None:
    """Le geste qui pose le terminal et `approvals.deny` dans `config.yaml`, ou `None`. À
    appeler après `refus`, qui doit être vide."""
    table = terminal.table_de(reglages, general)
    deny = approbations.motifs(reglages, nom, general)
    g: dict[str, Any] = {
        "genre": GENRE,
        "cible": str(foyer / "config.yaml"),
        "general": general,
    }
    if isinstance(table, dict) and table:
        g["terminal"] = dict(table)
    if deny:
        g["approvals_deny"] = deny
    return g if len(g) > 3 else None


def titre(g: dict[str, Any]) -> str:
    parties = []
    if "terminal" in g:
        cles = ", ".join(map(str, g["terminal"]))
        parties.append(
            f"terminal ({cles}) posé depuis {terminal.cle_de(g['general'])}, jamais par "
            "config set ni dans un .env"
        )
    if "approvals_deny" in g:
        parties.append(
            f"approvals.deny fusionné ({len(g['approvals_deny'])} motifs), jamais par config set"
        )
    return f"pose dans {g['cible']} : " + " ; ".join(parties)


def _lire_sans_lien(cible: Path) -> tuple[bytes | None, int]:
    """Le `config.yaml` d'avant, ouvert sans suivre de lien ; absent : rien, mode 0o600."""
    try:
        fd = os.open(cible, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None, 0o600
    with os.fdopen(fd, "rb") as entree:
        return entree.read(), os.fstat(entree.fileno()).st_mode & 0o777


def jouer(foyer: Path, g: dict[str, Any]) -> None:
    """Réécrit `config.yaml` du foyer, sans suivre de lien, par remplacement atomique.

    Lève `ValueError` (cible hors du foyer, fichier illisible, liste en place hors de forme) ou
    `OSError` (un lien, une écriture impossible).
    """
    cible = Path(g["cible"])
    if cible.parent != foyer or os.path.islink(foyer) or not foyer.is_dir():
        raise ValueError(f"{cible} : hors du foyer {foyer}")
    existant, mode = _lire_sans_lien(cible)
    donnees = config_profil.charger(existant)
    if "terminal" in g:
        donnees = config_profil.avec_terminal(donnees, g["terminal"])
    if "approvals_deny" in g:
        deny = fusionner(config_profil.deny_en_place(donnees), g["approvals_deny"])
        donnees = config_profil.avec_deny(donnees, deny)
    tmp = foyer / ".config.yaml.creation.tmp"
    drapeaux = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(tmp, drapeaux, mode), "wb") as sortie:
        sortie.write(config_profil.octets(donnees))
    os.replace(tmp, cible)
