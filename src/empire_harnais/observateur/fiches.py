"""Les fiches de l'observateur au registre des problèmes, par l'API des registres (A10).

Une fiche est une entrée du registre (gabarit `registres/gabarits/entree-probleme.md`) : un
titre `## <id> · <titre>` et un bloc YAML. Son identifiant se tire de la carte (et du premier
run de la série pour un « stale ») : une relecture retrouve la fiche au lieu d'en écrire une
seconde. L'écriture est ancrée (`registres.lire`, puis `registres.ecrire` avec l'empreinte lue
et le rédacteur réglé) ; une version périmée est relue, puis réécrite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import yaml

from empire_harnais import registres
from empire_harnais.observateur import reglages as R
from empire_harnais.registres.entrees import entrees

AUTEUR_DE_L_ECART = "empire-observateur"
ESSAIS = 3


class FicheImpossible(RuntimeError):
    """Le registre manque ou refuse la fiche ; le message dit pourquoi."""


@dataclass(frozen=True)
class Fiche:
    ident: str
    titre: str
    ecart: str
    attenuations: tuple[str, ...] = ()
    liens: tuple[str, ...] = ()


def ident_cloture(board: str, carte: str) -> str:
    return f"P-OBS-{board}-{carte}"


def ident_stale(board: str, carte: str, premier_run: int) -> str:
    return f"P-OBS-{board}-{carte}-stale-{premier_run}"


def texte(fiche: Fiche, jour: date) -> str:
    donnees = {
        "id": fiche.ident,
        "titre": fiche.titre,
        "statut": "ouverte",
        "ouverte_le": jour,
        "ouverte_par": AUTEUR_DE_L_ECART,
        "incident": None,
        "ecart": fiche.ecart,
        "pourquoi_raisonnable": None,
        "attenuation": [{"action": a, "date": jour} for a in fiche.attenuations],
        "causes": [],
        "cas_semblables": None,
        "corrections": [],
        "efficacite": None,
        "close_le": None,
        "close_par": None,
        "liens": list(fiche.liens),
    }
    bloc = yaml.dump(
        donnees, Dumper=_SansAlias, allow_unicode=True, sort_keys=False, width=4096
    )
    return f"## {fiche.ident} · {fiche.titre}\n\n```yaml\n{bloc}```\n"


class _SansAlias(yaml.SafeDumper):
    """Une même date deux fois s'écrit deux fois, pas en ancre `&id001` : la fiche se relit
    et se corrige à la main."""

    def ignore_aliases(self, data: Any) -> bool:
        return True


def presente(contenu: str, ident: str) -> bool:
    return any(e.ident == ident for e in entrees(contenu))


def inscrire(reglages: dict[str, Any], fiche: Fiche, jour: date | None = None) -> bool:
    """Ajoute la fiche au registre ; faux si elle y était déjà. Lève FicheImpossible."""
    chemin = R.registre_problemes(reglages)
    if not chemin.is_file():
        raise FicheImpossible(f"registre des problèmes absent : {chemin}")
    for _ in range(ESSAIS):
        contenu, empreinte = registres.lire(chemin)
        if presente(contenu, fiche.ident):
            return False
        neuf = contenu.rstrip("\n") + "\n\n" + texte(fiche, jour or date.today())
        try:
            registres.ecrire(
                chemin, neuf, empreinte, R.redacteur(reglages), reglages=reglages
            )
            return True
        except registres.VersionPerimee:
            continue
        except registres.EcritureRefusee as e:
            raise FicheImpossible(f"registre {chemin} : {'; '.join(e.motifs)}") from e
    raise FicheImpossible(f"registre {chemin} : version périmée {ESSAIS} fois de suite")
