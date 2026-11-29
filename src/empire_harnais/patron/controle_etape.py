"""controle-etape : la forme d'une sortie d'étape, par du code (EX-059).

Champs présents, non vides, dans les valeurs permises, sources jointes ; règles du
contrat ; outils obligatoires au contexte (EX-326) ; boucle bornée (EX-058) ;
carte du brouillard aux portes réglées (EX-060). Le fond reste au goal mode et au
Contrôleur.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import contrats, controle_carte, formes, jointes, regles, seuils
from .documents import ErreurDocument, lire_document
from .. import config
from ..config import charger
from ..controle import RefusControle, completer_paquet, rapport_harnais, trancher
from ..controle.verdict import GRAVITES, HUMAIN_REQUIS
from .reglages import lire


@dataclass(frozen=True)
class Resultat:
    """Le verdict de forme sur un fichier de sortie."""

    fichier: str
    etape: int
    nom: str
    manques: list[str]
    outils_exiges: list[str] = field(default_factory=list)


def verifier_sortie(
    etape: int,
    sortie: dict,
    reglages: Any = None,
    base: str | os.PathLike | None = None,
    niveau: str | None = None,
) -> list[str]:
    """La liste des manques d'une sortie d'étape ; vide si elle est acceptée.

    `reglages` : None lit empire.yaml ; `base` : le dossier contre lequel se
    résolvent les chemins relatifs (le dossier de la sortie, sinon le répertoire courant) ;
    `niveau` : celui de la carte, qui prime sur celui que déclare la sortie (EX-056).
    """
    if reglages is None:
        reglages = charger()
    if not isinstance(sortie, dict):
        return ["sortie illisible : un dictionnaire YAML est attendu"]
    # Un int strict : True vaut 1 et 2.0 vaut 2 en Python, ils ne désignent pas une étape.
    contrat = (
        contrats.etape(etape)
        if isinstance(etape, int) and not isinstance(etape, bool)
        else None
    )
    if contrat is None:
        return [f"étape inconnue : {etape} (de 1 à 12)"]
    if niveau is not None and niveau not in seuils.NIVEAUX:
        return [f"niveau inconnu : {niveau} (permis : {', '.join(seuils.NIVEAUX)})"]
    base = Path(base) if base is not None else None
    sortie, ecart = _niveau_impose(niveau, sortie)
    manques = _etape_declaree(etape, sortie) + ecart
    if "impossible" in sortie:
        return manques + _impossible(sortie, reglages, base)
    if "une_ligne" in sortie:
        return manques + _une_ligne(etape, sortie, reglages, base)
    champs, regles_etape = _avec_passation(etape, contrat, reglages)
    manques += formes.verifier_objet(
        sortie,
        _champs_regles(champs, reglages),
        contrat["sortie"].get("conditions"),
        "",
        base,
    )
    manques += _exiges_a_la_porte(contrat, sortie, reglages)
    manques += _matrice(contrat, sortie, reglages)
    manques += regles.appliquer(regles_etape, sortie, reglages, base)
    manques += _boucle(contrat, sortie, reglages)
    manques += _outils(etape, sortie, reglages)
    manques += _mentions(sortie, reglages)
    manques += _carte(contrat, sortie, reglages, base)
    manques += _revue(contrat, sortie, reglages)
    return manques


def controler_fichier(
    chemin: str | os.PathLike,
    reglages: Any = None,
    etape: int | None = None,
    niveau: str | None = None,
) -> Resultat:
    """Contrôle un fichier de sortie ; l'étape et le niveau viennent du frontmatter, sauf imposés.

    Après la clôture (`jointes.lues_dans`), une sortie qui manque à son chemin se lit dans sa
    copie jointe ; ses chemins relatifs partent toujours de son dossier d'origine."""
    p = Path(chemin).expanduser()
    donnees = lire_document(jointes.a_lire(p))
    n = etape if etape is not None else donnees.get("etape")
    if isinstance(n, bool) or not isinstance(n, int):
        raise ErreurDocument(f"étape absente du frontmatter de {p.name} (champ etape)")
    if reglages is None:
        reglages = charger()
    contrat = contrats.etape(n)
    manques = verifier_sortie(n, donnees, reglages, base=p.parent, niveau=niveau)
    vue = _niveau_impose(niveau, donnees)[0] if niveau in seuils.NIVEAUX else donnees
    return Resultat(
        str(p),
        n,
        contrat["nom"] if contrat else "?",
        manques,
        [o for o, _ in outils_exiges(n, vue, reglages)],
    )


def outils_exiges(etape: int, sortie: dict, reglages: Any) -> list[tuple[str, Any]]:
    """Les outils obligatoires à cette étape dans le contexte de la sortie, avec leur seuil."""
    table = lire(reglages, "patron.outils_obligatoires_des") or {}
    ctx = seuils.contexte(sortie)
    exiges = []
    for outil in contrats.charger()["outils"]:
        seuil = table.get(outil["id"])
        if etape not in outil["etapes"] or seuil is None:
            continue
        if seuils.regime_actif(outil.get("regime"), ctx) and seuils.atteint(seuil, ctx):
            exiges.append((outil["id"], seuil))
    return exiges


def _etape_declaree(etape: int, sortie: dict) -> list[str]:
    declaree = sortie.get("etape")
    if declaree is None or declaree == etape:
        return []
    return [f"étape attendue {etape} : la sortie dit {declaree}"]


def _niveau_impose(niveau: str | None, sortie: dict) -> tuple[dict, list[str]]:
    """Le niveau de la carte prime : la sortie se contrôle à ce niveau, l'écart est nommé.

    Une sortie sans niveau garde son manque de forme (champ absent ou vide).
    """
    declare = sortie.get("niveau")
    if niveau is None or formes.est_vide(declare):
        return sortie, []
    ecart = (
        []
        if declare == niveau
        else [f"niveau attendu {niveau} : la sortie dit {declare}"]
    )
    return {**sortie, "niveau": niveau}, ecart


def _une_ligne(etape: int, sortie: dict, reglages: Any, base: Path | None) -> list[str]:
    champs = {**contrats.charger()["champs_communs"], "une_ligne": {"type": "texte"}}
    manques = formes.verifier_objet(sortie, champs, None, "", base)
    niveau = sortie.get("niveau")
    if niveau in seuils.NIVEAUX and etape not in contrats.en_une_ligne(
        niveau, reglages
    ):
        manques.append(f"une ligne non permise : étape {etape} au niveau {niveau}")
    return manques + _mentions(sortie, reglages)


def _impossible(sortie: dict, reglages: Any, base: Path | None) -> list[str]:
    """« Impossible, voici pourquoi » : les champs communs et `impossible: {raison, preuve}`,
    deux textes non vides, sans les champs de l'étape ni ses outils ; les mentions interdites
    restent refusées."""
    c = contrats.charger()
    champs = {**c["champs_communs"], "impossible": c["impossible"]}
    return formes.verifier_objet(sortie, champs, None, "", base) + _mentions(
        sortie, reglages
    )


REGLE_PASSATION = {
    "type": "exige_en_fin",
    "champ": "passation",
    "reglage": "patron.fin.niveaux",
    "reglage_etapes": "patron.fin.etapes",
}


def _avec_passation(etape: int, contrat: dict, reglages: Any) -> tuple[dict, list]:
    """Les champs et les règles de l'étape ; à une étape de `patron.fin.etapes` dont le contrat
    ne porte pas la passation, son champ (`passation` de contrats.yaml) et sa règle (V21-2)."""
    champs = contrats.champs_de(contrat)
    regles_etape = list(contrat["sortie"].get("regles", []))
    if etape not in (regles.reglage(reglages, "patron.fin.etapes") or []):
        return champs, regles_etape
    champs.setdefault("passation", contrats.charger()["passation"])
    if not any(
        r["type"] == REGLE_PASSATION["type"] and r.get("champ") == "passation"
        for r in regles_etape
    ):
        regles_etape.append({**REGLE_PASSATION, "etape": etape})
    return champs, regles_etape


def _champs_regles(champs: dict, reglages: Any) -> dict:
    """Les champs dont les valeurs permises sont un réglage (`reglage_valeurs`), relus."""
    relus = {}
    for nom, spec in champs.items():
        cle = spec.get("reglage_valeurs")
        valeurs = regles.reglage(reglages, cle) if cle else None
        relus[nom] = (
            {**spec, "valeurs": list(valeurs)}
            if isinstance(valeurs, list) and valeurs
            else spec
        )
    return relus


def _exiges_a_la_porte(contrat: dict, sortie: dict, reglages: Any) -> list[str]:
    """Les champs de contexte `exige_si_porte` (le tour, EX-058), quand le niveau exige la porte."""
    porte, niveau = contrat.get("porte"), sortie.get("niveau")
    if niveau not in seuils.NIVEAUX or porte not in contrats.portes_exigees(
        niveau, reglages
    ):
        return []
    return [
        f"champ absent : {nom} (porte {porte} exigée au niveau {niveau})"
        for nom, spec in contrats.charger()["contexte"].items()
        if spec.get("exige_si_porte") and formes.est_vide(sortie.get(nom))
    ]


def _matrice(contrat: dict, sortie: dict, reglages: Any) -> list[str]:
    """La matrice des décisions (EX-245) : exigée à la porte de `patron.matrice_portes`, quand le
    niveau exige cette porte ; son défaut doit être l'une des options de sa ligne."""
    if "matrice_decisions" not in contrat["sortie"]["champs"]:
        return []
    matrice, niveau = sortie.get("matrice_decisions"), sortie.get("niveau")
    porte = contrat.get("porte")
    if formes.est_vide(matrice):
        exigee = (
            niveau in seuils.NIVEAUX
            and porte in (lire(reglages, "patron.matrice_portes") or [])
            and porte in contrats.portes_exigees(niveau, reglages)
        )
        if not exigee:
            return []
        return [
            f"champ absent : matrice_decisions (porte {porte} exigée au niveau {niveau})"
        ]
    if not isinstance(matrice, list):
        return []
    manques = []
    for i, ligne in enumerate(matrice):
        options = ligne.get("options") if isinstance(ligne, dict) else None
        defaut = ligne.get("defaut") if isinstance(ligne, dict) else None
        if (
            isinstance(options, list)
            and isinstance(defaut, str)
            and defaut.strip()
            and defaut not in options
        ):
            manques.append(
                f"matrice_decisions[{i}].defaut : {formes.g(defaut)} n'est pas l'une des options"
            )
    return manques


def _boucle(contrat: dict, sortie: dict, reglages: Any) -> list[str]:
    """EX-058 : la boucle de retour est bornée ; à P4, par sa borne propre (p4_tours_max)."""
    cle = (
        "patron.p4_tours_max"
        if contrat.get("porte") == "P4"
        else "patron.boucle_max_tours"
    )
    tour, borne = sortie.get("tour"), lire(reglages, cle)
    if isinstance(tour, int) and isinstance(borne, int) and tour > borne:
        return [
            f"boucle bornée : tour {tour} au-delà de {borne}, remonter à l'orchestrateur"
        ]
    return []


def _outils(etape: int, sortie: dict, reglages: Any) -> list[str]:
    declares = sortie.get("outils") or {}
    if not isinstance(declares, dict):
        return []
    manques = [
        f"outil obligatoire absent : {oid} (seuil : {seuils.ecrire(seuil)})"
        for oid, seuil in outils_exiges(etape, sortie, reglages)
        if formes.est_vide(declares.get(oid))
    ]
    connus = {o["id"] for o in contrats.charger()["outils"]}
    return manques + [f"outil inconnu : {k}" for k in declares if k not in connus]


# Les clés que lit `trancher` : leur défaut est celui du socle, pour des réglages partiels.
_CLES_DE_LA_REVUE = ("revue", "modeles")
_PORTE_DE_LA_REVUE = "P7"
_STATUT_DU_VERDICT = {"accepte": "passe", "refuse": "ecarts"}
_SEVERITE_DE_LA_GRAVITE = {
    gravite: severite for severite, gravite in reversed(GRAVITES.items())
}


def _verdict_du_controleur(sortie: dict) -> dict | None:
    """Le verdict de la sortie de l'étape 10, à la grille du Contrôleur (`vers_etape_10` lue à
    l'envers) ; `None` si ses constats ne sont pas de forme (la forme les a déjà refusés)."""
    constats = sortie.get("constats")
    if not isinstance(constats, list):
        return None
    lus = []
    for c in constats:
        if not isinstance(c, dict) or c.get("gravite") not in _SEVERITE_DE_LA_GRAVITE:
            return None
        # La sortie de l'étape 10 ne porte pas de cause : le constat tient lieu de sa cause.
        lus.append(
            {
                "severite": _SEVERITE_DE_LA_GRAVITE[c["gravite"]],
                "constat": c.get("constat"),
                "preuve": c.get("preuve"),
                "cause": c.get("constat"),
            }
        )
    return {
        "statut": _STATUT_DU_VERDICT[sortie["verdict"]],
        "constats": lus,
        "preuves_rejouees": sortie.get("preuves_rejouees", []),
    }


def _revue(contrat: dict, sortie: dict, reglages: Any) -> list[str]:
    """P7 : `trancher` juge le verdict `accepte` ou `refuse` contre les rejeux de la sortie.

    Un statut `humain_requis` ou un refus du Contrôleur devient un manque qui porte sa raison.
    `bloque` : la vérification n'a pas tourné, rien n'est tranché."""
    if contrat.get("porte") != _PORTE_DE_LA_REVUE:
        return []
    if sortie.get("verdict") not in _STATUT_DU_VERDICT:
        return []
    verdict = _verdict_du_controleur(sortie)
    rejeux = sortie.get("rejeux", [])
    if verdict is None or not isinstance(rejeux, list):
        return []
    fusion = config.fusionner(
        {cle: config.du_socle(cle) for cle in _CLES_DE_LA_REVUE}, reglages
    )
    try:
        paquet = completer_paquet(
            sortie, rejeux=rejeux, audit=[], harnais=rapport_harnais(fusion)
        )
        rendu = trancher(verdict, paquet, fusion)
    except RefusControle as refus:
        return [f"revue : {refus}"]
    if rendu["statut"] == HUMAIN_REQUIS:
        return [f"revue : {rendu['raison']}"]
    return []


def _textes(v: Any, chemin: str):
    """Chaque chaîne d'une sortie, avec son chemin."""
    if isinstance(v, str):
        yield chemin, v
    elif isinstance(v, dict):
        for k, sous in v.items():
            yield from _textes(sous, f"{chemin}.{k}" if chemin else str(k))
    elif isinstance(v, list):
        for i, sous in enumerate(v):
            yield from _textes(sous, f"{chemin}[{i}]")


def _mentions(sortie: dict, reglages: Any) -> list[str]:
    reglees = lire(reglages, "patron.mentions_interdites")
    if reglees is None:
        reglees = contrats.charger().get("mentions_interdites", [])
    interdites = [(str(m), formes.sans_accents(str(m))) for m in reglees or []]
    return [
        f"mention interdite : {formes.g(m)} ({chemin})"
        for chemin, texte in _textes(sortie, "")
        for m, cle in interdites
        if cle and cle in formes.sans_accents(texte)
    ]


def _carte(contrat: dict, sortie: dict, reglages: Any, base: Path | None) -> list[str]:
    """controle-carte sur la carte du brouillard : à l'étape qui la rend, et aux portes réglées."""
    statique = any(
        s.get("type") == "carte_brouillard"
        for s in contrat["sortie"]["champs"].values()
    )
    porte = contrat.get("porte")
    dynamique = porte in (lire(reglages, "patron.controle_carte_portes") or [])
    if not (statique or dynamique):
        return []
    valeur = sortie.get("carte_brouillard")
    if formes.est_vide(valeur):
        return (
            []
            if statique
            else [f"champ absent : carte_brouillard (porte {porte}, controle-carte)"]
        )
    chemin = jointes.cite(formes.resoudre(str(valeur).strip(), base))
    if not chemin.is_file():
        return [] if statique else [f"chemin introuvable : carte_brouillard = {chemin}"]
    try:
        manques = controle_carte.controler_fichier(chemin, reglages)
    except ErreurDocument as e:
        return [f"carte du brouillard : {e}"]
    return [f"carte du brouillard : {m}" for m in manques]
