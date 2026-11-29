"""Le plan des essais du banc de l'orchestrateur et le cas figé d'une mission passée (V2-8, V28-6, V28-7).

Le plan (`planifier`) rend une commande `hermes kanban create` par cas et par essai, sur un profil
d'essai et le board de campagne, à la forme de banc/plan.py :

    <commandes.hermes> -p <profil> kanban --board <boards.campagne> create <titre>
      --assignee <profil> --idempotency-key <cas>:<empreinte>:<k> --body-file <fichier> --json

Le fichier de corps ne porte que Demande et Pièces : jamais l'en-tête, donc jamais l'attendu.
Rien n'est lancé : aucun sous-processus.

Figer (`figer`) fait d'une demande et de sa fiche de classement acceptée un cas neuf du banc, dans
le dossier de l'instance, jamais dans le harnais, sans jamais écraser un fichier.
"""

from __future__ import annotations

import os
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.patron.documents import lire_document

from . import cas as cs
from . import orchestrateur_base as ob
from . import orchestrateur_note as on
from . import plan as pl

# ---------------------------------------------------------------- le plan (V28-6)


def _suffixe_essai(reglages: dict[str, Any]) -> str:
    return str(config.valeur(reglages, "profils.suffixe_essai", "-essai"))


def _controles(
    reglages: dict[str, Any], profil: str, version: Path, travail: Path
) -> str:
    """Tous les refus, avant le premier fichier écrit ; rend le board."""
    suffixe = _suffixe_essai(reglages)
    if not (
        isinstance(profil, str)
        and pl.NOM_PROFIL.fullmatch(profil)
        and suffixe
        and profil.endswith(suffixe)
    ):
        raise pl.PlanRefuse(
            [
                "--profil : un profil d'essai est attendu (forme d'un profil de Hermes, suffixe d'essai)"
            ]
        )
    board = config.valeur(reglages, "boards.campagne", None)
    production = config.valeur(
        reglages,
        config.CLE_BOARDS_PRODUCTION,
        config.du_socle(config.CLE_BOARDS_PRODUCTION),
    )
    if not board:
        raise pl.PlanRefuse(["boards.campagne est nul : aucun board de campagne"])
    if board in (production or ()):
        raise pl.PlanRefuse(
            ["boards.campagne est un board de production (boards.production)"]
        )
    if not version.is_dir():
        raise pl.PlanRefuse(
            [f"{version} : la version de doctrine n'est pas un dossier"]
        )
    if not travail.is_dir():
        raise pl.PlanRefuse([f"{travail} : le dossier de travail n'existe pas"])
    depot = pl.dans_un_depot_git(travail)
    if depot is not None:
        raise pl.PlanRefuse([f"{travail} : dans le dépôt git {depot}, refusé"])
    return str(board)


def planifier(
    reglages: dict[str, Any],
    *,
    profil: str,
    version: Path,
    travail: Path,
    cas: Sequence[ob.CasClassement] | None = None,
    essais: Any = None,
) -> pl.Plan:
    """Une commande par cas trié et par essai de 1 à k ; les corps s'écrivent sous `travail`."""
    version, travail = Path(version).expanduser(), Path(travail).expanduser()
    k = on.nombre_d_essais(reglages, essais)
    board = _controles(reglages, profil, version, travail)
    hermes = config.commande_hermes(reglages)
    cas = ob.charger_cas(reglages) if cas is None else tuple(cas)
    empreinte = cs.empreinte_dossier(version)
    commandes = []
    for un in sorted(cas, key=lambda c: c.ident):
        corps = travail / f"{un.ident}.md"
        fd = os.open(corps, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(cs.corps_de_carte(un.chemin.read_text(encoding="utf-8")))
        for essai in range(1, k + 1):
            argv = (
                *hermes, "-p", profil, "kanban", "--board", board, "create",
                f"Classement {un.ident} essai {essai}", "--assignee", profil,
                "--idempotency-key", f"{un.ident}:{empreinte}:{essai}",
                "--body-file", str(corps), "--json",
            )  # fmt: skip
            commandes.append(pl.Commande(un.ident, argv, corps))
    return pl.Plan(empreinte, board, tuple(commandes))


# ---------------------------------------------------------------- figer (V28-7)


def _dans_le_harnais(dossier: Path) -> bool:
    # Hors d'un dépôt (une roue), le paquet installé reste ce qu'on n'écrit jamais.
    racine = ob.racine_du_harnais() or config.PAQUET
    cible = dossier.expanduser().resolve()
    return cible == racine or racine in cible.parents


def _secret_dans(texte: str, reglages: dict[str, Any]) -> bool:
    motifs = config.valeur(reglages, "secrets.motifs", None)
    if motifs is None:
        motifs = config.du_socle("secrets.motifs")
    return any(re.search(m, texte) for m in motifs or ())


def _attendu_fige(fiche: dict[str, Any], reglages: dict[str, Any]) -> dict[str, Any]:
    manquants = [
        c
        for c in ("terrain", "proprietaire", "intensite_controle")
        if fiche.get(c) is None
    ]
    if manquants:
        raise ValueError(f"fiche incomplète : {', '.join(manquants)} absent(s)")
    role = ob.role_orchestrateur(reglages)
    proprietaire = fiche["proprietaire"]
    if isinstance(proprietaire, str) and proprietaire.strip() == role:
        proprietaire = ob.ROLE_ORCHESTRATEUR
    contributeurs = fiche.get("contributeurs")
    return {
        "terrain": fiche["terrain"],
        "niveau": fiche.get("niveau"),
        "urgence": fiche.get("urgence") is True,
        "forme": fiche.get("forme"),
        "porte_monarque": bool(fiche.get("irreversibles")),
        "intensite_controle": fiche["intensite_controle"],
        "proprietaire": proprietaire,
        "contributeurs": list(contributeurs) if isinstance(contributeurs, list) else [],
        "playbook": fiche.get("playbook") or ob.SANS_PLAYBOOK,
    }


def _numero_suivant(dossiers: Sequence[Path]) -> int:
    plus_grand = 0
    for dossier in dossiers:
        for chemin in dossier.glob(f"banc-{ob.ARME}-*.md") if dossier.is_dir() else ():
            if ob.NOM_CAS.fullmatch(chemin.stem):
                plus_grand = max(plus_grand, int(chemin.stem[-3:]))
    return plus_grand + 1


def _texte_du_cas(
    ident: str, attendu: dict[str, Any], source: str, demande: str
) -> str:
    entete = {
        "cas": ident, "arme": ob.ARME, "partie": "visible", "nature": "ordinaire",
        "usage": "rejeu", "source": source, "cree": date.today().isoformat(),
        "redacteur": "figer", "attendu": attendu,
    }  # fmt: skip
    ecrit = yaml.safe_dump(entete, allow_unicode=True, sort_keys=False, width=10_000)
    return (
        f"---\n{ecrit}---\n\n## Demande\n\n{demande.strip()}\n\n"
        "## Pièces\n\nLes pièces de la mission d'origine : voir la source de l'en-tête.\n\n"
        "## Critère de réussite\n\nLa fiche de classement égale l'attendu de l'en-tête.\n"
    )


def figer(
    reglages: dict[str, Any],
    *,
    demande: Path | str,
    fiche: Path | str,
    source: str,
    dossier: Path | None = None,
) -> Path:
    """Fige une mission passée en cas neuf du banc ; rend le chemin écrit."""
    destination = (
        Path(dossier).expanduser() if dossier else ob.dossier_de_l_instance(reglages)
    )
    if _dans_le_harnais(destination):
        raise ValueError(
            "destination dans le harnais : le cas se fige dans le dossier de l'instance"
        )
    texte = Path(demande).expanduser().read_text(encoding="utf-8")
    if _secret_dans(texte, reglages):
        raise ValueError("la demande porte un secret : rien n'est figé")
    attendu = _attendu_fige(lire_document(fiche), reglages)
    natures = ob.natures_de_l_attendu(attendu, reglages)
    if natures:
        raise cs.BancHorsForme(f"fiche hors forme : {' ; '.join(natures)}")
    numero = _numero_suivant([ob.dossier_des_cas_de_reference(), destination])
    destination.mkdir(parents=True, exist_ok=True)
    while True:
        ident = f"banc-{ob.ARME}-{numero:03d}"
        chemin = destination / f"{ident}.md"
        try:
            fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            numero += 1
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(_texte_du_cas(ident, attendu, str(source), texte))
        return chemin
