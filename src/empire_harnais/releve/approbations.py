"""`approvals.deny` fusionné, écrit par la relève dans le `config.yaml` d'un profil (arbitrages 6
et 7 de l'intégration de la vague 2 ; décision du principal du 18/11, « Amadeus maîtresse du Mac »).

Deux listes de motifs, fusionnées sur celle déjà posée (rien n'est retiré, l'ordre reste, un
doublon sans casse n'est pas ajouté, `gardes_forge.fusionner`) :
- pour un profil de `gardes_forge.profils` (ou, liste nulle, le général `gardes_forge.general` et
  son essai, par leur nom) : les commandes `hermes` qui écrivent (`gardes_forge.motifs_deny`) ;
- pour l'orchestratrice (`profils.orchestrateur`, son essai compris) : les commandes
  catastrophiques (`gardes_forge.catastrophiques`).

Hermes v0.22.5, relu : un motif `approvals.deny` bloque sans condition, avant yolo et le mode
d'approbation (tools/approval_floors.py:23-43). La liste s'écrit dans `config.yaml` par le harnais
(config_profil), jamais par `config set`, qui remplacerait la liste entière. Le retour arrière
restaure `config.yaml` comme le reste.
"""

from __future__ import annotations

from typing import Any

from empire_harnais import config
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.gardes_forge import ReglageRefuse, fusionner, lire, motifs_deny
from empire_harnais.releve import config_profil
from empire_harnais.releve.operations import (
    Contexte,
    Echec,
    Operation,
    ecriture,
    poser_fichier,
)

CLE_ORCHESTRATEUR = "profils.orchestrateur"
CLE_SUFFIXE = "profils.suffixe_essai"


def _suffixe(empire: dict[str, Any]) -> str:
    return str(config.valeur(empire, CLE_SUFFIXE, config.du_socle(CLE_SUFFIXE)))


def profils_gardes(empire: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """`gardes_forge.profils` s'il est une liste ; sinon le général et son essai, par leur nom,
    que `generaux` le nomme ou non (le nom suffit à garder)."""
    if isinstance(cfg["profils"], list):
        return [normaliser_profil(p) for p in cfg["profils"]]
    general = normaliser_profil(cfg["general"])
    return [general, general + _suffixe(empire)]


def _est_orchestratrice(empire: dict[str, Any], profil: str, origine: str) -> bool:
    nom = config.valeur(empire, CLE_ORCHESTRATEUR, config.du_socle(CLE_ORCHESTRATEUR))
    orchestratrice = normaliser_profil(str(nom))
    return orchestratrice in {normaliser_profil(profil), normaliser_profil(origine)}


def motifs(
    empire: dict[str, Any], profil: str, origine: str | None = None
) -> list[str]:
    """Les motifs que la relève (ou la création) ajoute sous `approvals.deny` de `profil`, dont
    la relève se joue au nom de `origine` (lui-même, ou le profil relevé sur son essai).

    Lève `ReglageRefuse` si les réglages `gardes_forge` sont refusés.
    """
    origine = origine or profil
    cfg = lire(empire)
    gardes = profils_gardes(empire, cfg)
    sortie: list[str] = []
    if normaliser_profil(profil) in gardes or normaliser_profil(origine) in gardes:
        sortie += motifs_deny(empire)
    if _est_orchestratrice(empire, profil, origine):
        sortie += list(cfg["catastrophiques"])
    return fusionner([], sortie)


def refus_de(
    empire: dict[str, Any], profil: str, origine: str | None = None
) -> list[str]:
    try:
        motifs(empire, profil, origine)
    except ReglageRefuse as e:
        return [f"approvals.deny : réglages refusés, {e}"]
    return []


def refus(ctx: Contexte) -> list[str]:
    return refus_de(ctx.empire, ctx.profil, ctx.nom_origine)


def deny_pose(existant: bytes | None, ajouts: list[str]) -> tuple[bytes, int]:
    """Le `config.yaml` d'avant avec `approvals.deny` fusionné, et le nombre de motifs ajoutés.

    Lève `config_profil.ConfigIllisible`, ou `ValueError` si la liste en place n'est pas une liste
    de textes.
    """
    donnees = config_profil.charger(existant)
    avant = config_profil.deny_en_place(donnees)
    deny = fusionner(avant, ajouts)
    neuf = config_profil.avec_deny(donnees, deny)
    return config_profil.octets(neuf), len(deny) - len(avant or [])


def operations(ctx: Contexte) -> list[Operation]:
    """L'opération de l'étape 3 qui fusionne `approvals.deny` dans `config.yaml`."""
    if refus(ctx):
        return []
    ajouts = motifs(ctx.empire, ctx.profil, ctx.nom_origine)
    if not ajouts:
        return []
    cible = ctx.dossier_profil / "config.yaml"

    def faire() -> str:
        try:
            existant = cible.read_bytes()
            mode = cible.stat().st_mode & 0o777
        except FileNotFoundError:
            existant, mode = None, 0o600
        try:
            octets, ajoutes = deny_pose(existant, ajouts)
        except ValueError as e:
            raise Echec(f"config.yaml : approvals.deny : {e}") from None
        poser_fichier(ctx, cible, octets, mode)
        return f"{ajoutes} motif(s) ajouté(s) sous approvals.deny"

    titre = (
        f"config.yaml de {ctx.profil} : approvals.deny fusionné ({len(ajouts)} motifs, "
        "gardes_forge et commandes catastrophiques), jamais par config set"
    )
    return [Operation(3, "reglages", titre, (ecriture(cible),), faire)]
