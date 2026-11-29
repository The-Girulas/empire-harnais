"""Le montage des tests du paquet V2-2 : des gardes réglées, une fausse base de cartes, un flux
qui enregistre, sans Hermes ni base réelle.

Les noms de profils sont quelconques (`orch`, `ctrl`, `general-x`) : les gardes doivent les lire
dans les réglages, jamais les supposer (V22-14).
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ORCH = "orch"
CTRL = "ctrl"
GENERAL = "general-x"

MOI = "t_moi"
FINI = "t_fini"
ARCHIVE = "t_arch"
COURS = "t_cours"
REVUE = "t_revue"
BLOQUEE = "t_bloquee"

CONTRAT = (
    "Résultat : la note rendue au dossier\n"
    "Vérification : la commande de contrôle rend 0\n"
    "Contraintes : rien hors du dossier\n"
    "Périmètre : la seule note\n"
    "Quand s'arrêter : la note passe le contrôle\n"
    "But : rendre la note\n"
    "État final : la note est au dossier\n"
    "Ce qu'on ne fait pas : aucune autre note\n"
)

_ABSENT = object()


def corps(etape: int = 9, niveau: str = "quete", texte: str = CONTRAT) -> str:
    """Un corps de carte du patron : l'en-tête (docs/INTERFACES.md, § 7) puis le texte."""
    return f"---\npatron: {{etape: {etape}, niveau: {niveau}}}\n---\n{texte}"


def module():
    """Le paquet sous test ; absent aujourd'hui, d'où le rouge."""
    return importlib.import_module("empire_harnais.gardes")


def reglages_base(gardes: Mapping[str, Any] | None = None, **ailleurs: Any) -> dict:
    base: dict[str, Any] = {
        "profils": {"orchestrateur": ORCH, "controleur": CTRL},
        "commandes": {"hermes": ["hermes"]},
    }
    base.update(ailleurs)
    if gardes is not None:
        base["gardes"] = dict(gardes)
    return base


class Cartes:
    """La fausse lecture de cartes : un mapping id vers {status, body}. Compte ses appels."""

    def __init__(self, cartes: Mapping[str, Mapping[str, Any]] | None = None):
        self.cartes = {k: dict(v) for k, v in (cartes or {}).items()}
        self.appels: list[str] = []

    def __call__(self, ident):
        self.appels.append(ident)
        carte = self.cartes.get(ident)
        return None if carte is None else dict(carte)


def cartes_defaut(etape_moi: int = 9) -> dict[str, dict[str, Any]]:
    return {
        MOI: {"status": "running", "body": corps(etape_moi)},
        FINI: {"status": "done", "body": corps(9)},
        ARCHIVE: {"status": "archived", "body": corps(9)},
        COURS: {"status": "running", "body": corps(9)},
        REVUE: {"status": "review", "body": corps(9)},
        BLOQUEE: {"status": "blocked", "body": corps(9)},
    }


class Flux:
    """L'écrivain du flux qui enregistre chaque événement."""

    def __init__(self):
        self.evenements: list[dict] = []

    def __call__(self, evenement):
        self.evenements.append(dict(evenement))


@dataclass
class Banc:
    gardes: Any
    cartes: Cartes
    flux: Flux
    environ: dict[str, str] = field(default_factory=dict)

    def pre(self, outil: str, args: Any = None, **charge: Any):
        return self.gardes.pre_tool_call(tool_name=outil, args=args, **charge)

    def post(
        self, outil: str = "read_file", status: str = "ok", args: Any = None, **charge
    ):
        return self.gardes.post_tool_call(
            tool_name=outil,
            args={"path": "x"} if args is None else args,
            result="{}",
            status=status,
            **charge,
        )


def banc(
    gardes: Mapping[str, Any] | None = None,
    *,
    reglages: Any = _ABSENT,
    cartes: Mapping[str, Mapping[str, Any]] | None = None,
    lire_carte: Any = _ABSENT,
    profil: Any = GENERAL,
    espace: Path | None = None,
    carte_du_worker: str | None = MOI,
    environ: dict[str, str] | None = None,
    flux: Any = _ABSENT,
) -> Banc:
    """Des gardes montées : réglages de base, cartes par défaut, worker sur `t_moi`."""
    mod = module()
    lecteur = Cartes(cartes_defaut() if cartes is None else cartes)
    if environ is None:
        environ = {}
        if carte_du_worker is not None:
            environ["HERMES_KANBAN_TASK"] = carte_du_worker
        if espace is not None:
            environ["HERMES_KANBAN_WORKSPACE"] = str(espace)
            environ["TERMINAL_CWD"] = str(espace)
    ecrivain = Flux()
    if callable(profil):
        lire_profil: Callable[[], Any] = profil
    else:

        def lire_profil(valeur=profil):
            return valeur

    g = mod.Gardes(
        reglages_base(gardes) if reglages is _ABSENT else reglages,
        lire_carte=lecteur if lire_carte is _ABSENT else lire_carte,
        profil=lire_profil,
        environ=environ,
        ecrire_flux=ecrivain if flux is _ABSENT else flux,
    )
    return Banc(gardes=g, cartes=lecteur, flux=ecrivain, environ=environ)


def refuse(resultat: Any, ident: str, panne: bool = False) -> str:
    """Le refus d'une garde nommée (V22-1) ; rend son message."""
    assert isinstance(resultat, dict), f"refus attendu de {ident}, reçu {resultat!r}"
    assert resultat.get("action") == "block", resultat
    message = resultat.get("message")
    assert isinstance(message, str) and message.strip(), resultat
    tete = (
        f"Garde de l'Empire ({ident}) en panne : "
        if panne
        else f"Garde de l'Empire ({ident}) : "
    )
    assert message.startswith(tete), f"tête attendue {tete!r} : {message!r}"
    return message


def permis(resultat: Any) -> None:
    assert resultat is None, f"appel permis attendu, reçu {resultat!r}"
