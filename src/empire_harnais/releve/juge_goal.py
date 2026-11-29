"""Le juge du goal mode de chaque profil relevé (R15 ; paquet C1 de J3, critère C1-2).

Hermes v0.22.5 route le juge par la tâche auxiliaire `goal_judge`. La doc installée pose ses deux
clés, `auxiliary.goal_judge.provider` et `auxiliary.goal_judge.model`
(website/docs/user-guide/features/goals.md:242-245) ; leur défaut est `provider: auto` et un
modèle vide (hermes_cli/config_defaults.py:26, :810).

Le juge vient de `modeles.juge_goal` d'empire.yaml : `controleur` vaut `modeles.controleur`, toute
autre valeur est l'identifiant d'un modèle. La famille d'un modèle est le préfixe de son
identifiant avant la première barre oblique (controle/revue.py:35-39). Le juge résolu se pose au
plan comme une feuille poussée par empire.yaml (etapes.reglages_du_plan) : une clé du manifeste
l'emporte, un désaccord est refusé. La préparation refuse, sans rien écrire, une ligne qui nomme
`auxiliary.goal_judge` :
- un juge de la famille d'un exécutant (`modeles.executants`), ou de celle du modèle du profil
  (`model.default` au relevé, et au manifeste s'il le change) ;
- le Contrôleur (`profils.controleur`) n'est pas un profil exécutant : rien n'y est posé ni refusé ;
- un `modeles.juge_goal` qui ne se résout pas, pour tout profil autre que `profils.orchestrateur` ;
  sur l'orchestrateur, rien n'est posé ;
- un manifeste qui pose `auxiliary.goal_judge.model` à une autre valeur que le juge.

Le fournisseur du juge : celui que pose le manifeste (`auxiliary.goal_judge.provider`), sinon
`model.provider` du profil (au manifeste s'il le pose, sinon au relevé), le fournisseur que le
profil joint déjà. Vide, absent ou `auto`, il est refusé : le critère veut un fournisseur nommé.

Sans `modeles.juge_goal`, rien n'est posé ni refusé : les relèves d'avant ne changent pas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from empire_harnais import config
from empire_harnais.garde.reglages import normaliser_profil
from empire_harnais.releve.cles_hermes import PROFIL_RACINE, a_plat

CLE = "auxiliary.goal_judge"
CLE_MODELE = f"{CLE}.model"
CLE_FOURNISSEUR = f"{CLE}.provider"
SOURCE = "modeles.juge_goal"
VALEUR_CONTROLEUR = "controleur"
FOURNISSEUR_AUTO = "auto"


@dataclass(frozen=True)
class Juge:
    """Ce que la relève pose pour le juge (`poses`, clé de Hermes vers valeur), ses refus, et les
    lignes du plan. Un refus ne pose rien."""

    poses: dict[str, Any]
    refus: tuple[str, ...] = ()
    lignes: tuple[str, ...] = ()


def famille(modele: Any) -> str | None:
    """Le préfixe de l'identifiant avant la première barre oblique ; None sans lui."""
    if not isinstance(modele, str) or "/" not in modele:
        return None
    return modele.split("/", 1)[0].strip() or None


def _executants(empire: dict[str, Any]) -> list[str]:
    valeur = config.valeur(empire, "modeles.executants", None)
    if valeur is None:
        return []
    liste = valeur if isinstance(valeur, list) else [valeur]
    return [str(x) for x in liste if x is not None]


def _modeles_du_profil(
    au_releve: dict[str, Any], manifeste: dict[str, Any]
) -> list[tuple[str, Any]]:
    """(d'où, modèle) du modèle principal du profil : au relevé, puis au manifeste."""
    releve = au_releve.get("model.default")
    if releve is None and isinstance(au_releve.get("model"), str):
        releve = au_releve["model"]  # l'ancienne forme, `model: <identifiant>`
    sortie = [("model.default du profil au relevé", releve)]
    if "model.default" in manifeste:
        sortie.append(
            ("model.default posé par le manifeste", manifeste["model.default"])
        )
    return [(d_ou, m) for d_ou, m in sortie if m is not None]


def _refus_famille(
    modele: str,
    empire: dict[str, Any],
    au_releve: dict[str, Any],
    manifeste: dict[str, Any],
) -> list[str]:
    sienne = famille(modele)
    if sienne is None:
        return [
            f"{CLE_MODELE} : le juge {modele} n'a pas d'identifiant famille/nom ; sa famille ne "
            "se juge pas (R15)"
        ]
    interdites = [
        (famille(x), f"celle d'un exécutant (modeles.executants : {x})")
        for x in _executants(empire)
    ]
    interdites += [
        (famille(m), f"celle du modèle du profil ({d_ou} : {m})")
        for d_ou, m in _modeles_du_profil(au_releve, manifeste)
    ]
    motifs = [
        f"{CLE_MODELE} : le juge {modele} est de la famille {sienne}, {qui} ; le juge du goal "
        "mode doit être d'une autre famille (R15)"
        for f, qui in interdites
        if f == sienne
    ]
    return list(dict.fromkeys(motifs))


def _admis(fournisseur: Any) -> bool:
    return (
        isinstance(fournisseur, str)
        and bool(fournisseur.strip())
        and fournisseur.strip().lower() != FOURNISSEUR_AUTO
    )


def _fournisseur(
    au_releve: dict[str, Any], manifeste: dict[str, Any]
) -> tuple[str | None, str, list[str]]:
    """(fournisseur, d'où, refus)."""
    if CLE_FOURNISSEUR in manifeste:
        valeur = manifeste[CLE_FOURNISSEUR]
        if _admis(valeur):
            return valeur.strip(), "posé par le manifeste", []
        return (
            None,
            "",
            [
                f"{CLE_FOURNISSEUR} : le manifeste le pose vide ou à auto ; un fournisseur nommé "
                "est attendu (R15)"
            ],
        )
    if "model.provider" in manifeste:
        valeur, d_ou = (
            manifeste["model.provider"],
            "model.provider posé par le manifeste",
        )
    else:
        valeur, d_ou = (
            au_releve.get("model.provider"),
            "model.provider du profil au relevé",
        )
    if _admis(valeur):
        return valeur.strip(), d_ou, []
    return (
        None,
        "",
        [
            f"{CLE_FOURNISSEUR} : aucun fournisseur nommé pour le juge ({d_ou} absent, vide ou à "
            f"auto) ; poser {CLE_FOURNISSEUR} au manifeste (R15)"
        ],
    )


def juger(
    empire: dict[str, Any],
    profil: str,
    au_releve: dict[str, Any],
    reglages_manifeste: dict[str, Any],
) -> Juge:
    """Le juge du goal mode de ce profil. `au_releve` : la config du profil relevé, à plat
    (etapes.config_du_releve) ; `reglages_manifeste` : les réglages du manifeste."""
    valeur = config.valeur(empire, SOURCE, None)
    if valeur is None:
        return Juge({})
    nom = normaliser_profil(profil)
    orchestrateur = config.valeur(empire, "profils.orchestrateur", PROFIL_RACINE)
    controleur = config.valeur(empire, "profils.controleur", "controleur")
    if nom == normaliser_profil(str(controleur)):
        ligne = (
            f"Juge du goal mode (R15) : rien n'est posé sur le Contrôleur {nom}, qui n'est pas "
            "un profil exécutant ; son juge serait de sa propre famille"
        )
        return Juge({}, (), (ligne,))
    if valeur == VALEUR_CONTROLEUR:
        modele = config.valeur(empire, "modeles.controleur", None)
    else:
        modele = valeur
    if modele is None or not str(modele).strip():
        if nom == normaliser_profil(str(orchestrateur)):
            ligne = (
                f"Juge du goal mode (R15) : {SOURCE} vaut {valeur}, qui ne se résout pas ; rien "
                f"n'est posé sur l'orchestrateur {nom}"
            )
            return Juge({}, (), (ligne,))
        refus = (
            f"{CLE} : {SOURCE} vaut {valeur} et modeles.controleur est nul : le juge du goal mode "
            "ne se résout pas (R15) ; choisir modeles.controleur, ou donner l'identifiant du juge"
        )
        return Juge({}, (refus,))
    modele = str(modele).strip()
    manifeste = a_plat(reglages_manifeste)
    refus = _refus_famille(modele, empire, au_releve, manifeste)
    if CLE_MODELE in manifeste and manifeste[CLE_MODELE] != modele:
        refus.append(
            f"{CLE_MODELE} : le manifeste la pose à une autre valeur que le juge résolu de "
            f"{SOURCE} d'empire.yaml ; une seule source par réglage"
        )
    fournisseur, d_ou, refus_fournisseur = _fournisseur(au_releve, manifeste)
    refus += refus_fournisseur
    if refus:
        return Juge({}, tuple(refus))
    ligne = (
        f"Juge du goal mode (R15) : {CLE_MODELE} = {modele} (famille {famille(modele)}, "
        f"{SOURCE} : {valeur}) ; {CLE_FOURNISSEUR} = {fournisseur} ({d_ou})"
    )
    return Juge({CLE_MODELE: modele, CLE_FOURNISSEUR: fournisseur}, (), (ligne,))
