"""L'envergure comptée, un seul chef, le recrutement refusé au-delà (V27-1 à V27-3, EX-209).

Les subordonnés sont les clés de `generaux` et le Contrôleur. Le chef d'un subordonné est
`generaux.<profil>.chef` ; absent, nul ou vide, c'est l'orchestrateur.
"""

from __future__ import annotations

from typing import Any

from empire_harnais import config
from empire_harnais.organisation import reglages as rg

_MAL = object()  # un chef mal formé : une liste, un nombre, une table, un booléen


def subordonnes(reglages: dict[str, Any]) -> list[str]:
    """Les clés de `generaux` et le Contrôleur s'il est posé, hors de l'orchestrateur."""
    chef = rg.orchestrateur(reglages)
    noms = {str(p) for p in rg.table(config.valeur(reglages, "generaux", None))}
    controleur = rg.nom(config.valeur(reglages, rg.CLE_CONTROLEUR, None))
    if controleur:
        noms.add(controleur)
    noms.discard(chef)
    return sorted(noms)


def _chef_de(reglages: dict[str, Any], profil: str) -> Any:
    """Le chef écrit : un nom, l'orchestrateur s'il est absent, `_MAL` s'il est mal formé."""
    general = rg.table(config.valeur(reglages, "generaux", {})).get(profil)
    brut = rg.table(general).get("chef")
    if brut is None or (isinstance(brut, str) and not brut.strip()):
        return rg.orchestrateur(reglages)
    if isinstance(brut, str):
        return brut.strip()
    return _MAL


def envergure(reglages: dict[str, Any]) -> dict[str, list[str]]:
    """`{chef: [subordonnés triés]}` ; l'orchestrateur y figure toujours."""
    comptes: dict[str, list[str]] = {rg.orchestrateur(reglages): []}
    for profil in subordonnes(reglages):
        chef = _chef_de(reglages, profil)
        if chef is not _MAL:
            comptes.setdefault(chef, []).append(profil)
    return {chef: sorted(subs) for chef, subs in comptes.items()}


def _motif_chef(reglages: dict[str, Any], profil: str, connus: set[str]) -> str | None:
    brut = rg.table(config.valeur(reglages, "generaux", {})).get(profil)
    ecrit = rg.table(brut).get("chef")
    if isinstance(ecrit, list) and len(ecrit) >= 2:
        return f"chef : {profil} : deux chefs"
    chef = _chef_de(reglages, profil)
    if chef is _MAL:
        return f"chef : {profil} : un nom de profil attendu"
    if chef not in connus:
        return f"chef : {profil} : chef inconnu {chef}"
    return None


def _boucle(reglages: dict[str, Any], profil: str, subs: set[str]) -> bool:
    """Vrai si la chaîne des chefs revient sur un profil déjà vu."""
    vus = {profil}
    courant = _chef_de(reglages, profil)
    while isinstance(courant, str) and courant in subs:
        if courant in vus:
            return True
        vus.add(courant)
        courant = _chef_de(reglages, courant)
    return False


def verifier_organisation(reglages: dict[str, Any]) -> list[str]:
    """Les motifs d'une organisation qui ne tient pas ; vide si elle tient."""
    borne = rg.entier(reglages, rg.CLE_ENVERGURE)
    chef = rg.orchestrateur(reglages)
    subs = subordonnes(reglages)
    connus = {chef, *subs}
    motifs = []
    comptes = envergure(reglages)
    for nom in [chef, *sorted(c for c in comptes if c != chef)]:
        n = len(comptes.get(nom, []))
        if n > borne:
            motifs.append(
                f"envergure : {nom} : {n} subordonnés directs, au-delà de {borne} ; "
                "un échelon intermédiaire"
            )
    for profil in subs:
        motif = _motif_chef(reglages, profil, connus)
        if motif:
            motifs.append(motif)
        elif _boucle(reglages, profil, set(subs)):
            motifs.append(f"chef : {profil} : boucle")
    return motifs


def recruter(
    reglages: dict[str, Any], profil: str, chef: str | None = None
) -> list[str]:
    """Les motifs du recrutement d'un général neuf ; vide s'il passe."""
    borne = rg.entier(reglages, rg.CLE_ENVERGURE)
    orchestre = rg.orchestrateur(reglages)
    subs = subordonnes(reglages)
    if profil == orchestre or profil in subs:
        return [f"recrutement : {profil} existe déjà"]
    chef = chef or orchestre
    if chef != orchestre and chef not in subs:
        return [f"chef : chef inconnu {chef}"]
    n = len(envergure(reglages).get(chef, [])) + 1
    if n > borne:
        return [
            f"envergure : {chef} : {n} subordonnés directs après {profil}, "
            f"au-delà de {borne} ; un échelon intermédiaire"
        ]
    return []
