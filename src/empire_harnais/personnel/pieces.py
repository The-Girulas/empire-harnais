"""Les pièces d'une décision personnelle, l'écran et la règle de chaleur (A5-5, A5-6, A5-7).

Chaque pièce se juge seule et rend ses motifs : une liste vide veut dire qu'elle passe. Une
pièce ne compte que signée de `principal.nom`, sauf le plaidoyer, signé du profil de
`profils.controleur`. Une réversibilité absente ou inconnue se lit `sans_retour`, la classe la
plus stricte. Source : [source privée] de la campagne ;
[source privée].
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Callable

from empire_harnais import config
from empire_harnais.decision.durees import duree, lire_iso
from empire_harnais.decision.p3 import dans, liste, nom, nombre, rempli, table, texte

# Les pièces, par le nom de leur champ dans la fiche : c'est le nom que rend un refus.
PIECES = ("sure", "raisons_redites", "rejeu", "plaidoyer", "temoins", "regret")
SIGNES = ("emprise", "danger", "détresse")
REVERSIBILITES = ("peu_couteuse", "couteuse", "sans_retour")
ORIENTATION = "orientation vers une aide professionnelle"


def _signee(piece: dict[str, Any], attendu: Any) -> bool:
    return bool(nom(attendu)) and nom(piece.get("signataire")) == nom(attendu)


def _principal(reglages: dict[str, Any]) -> Any:
    return config.valeur(reglages, "principal.nom", None)


def signes_releves(fiche: dict[str, Any]) -> list[str]:
    """Les signes de l'écran relevés sur la fiche ; tout signe écrit compte (sécurité d'abord)."""
    signes = fiche.get("signes")
    if isinstance(signes, list):
        return [str(s) for s in signes if rempli(s)]
    return [str(signes)] if rempli(signes) else []


def classe(fiche: dict[str, Any]) -> str:
    """La réversibilité de la fiche ; absente ou inconnue, la plus stricte."""
    reversibilite = fiche.get("reversibilite")
    return reversibilite if reversibilite in REVERSIBILITES else "sans_retour"


def refroidissement(
    fiche: dict[str, Any], reglages: dict[str, Any]
) -> tuple[timedelta, str]:
    """Le délai de refroidissement de la réversibilité de la fiche, et son texte."""
    durees = liste(config.valeur(reglages, "personnel.refroidissement"))
    rang = REVERSIBILITES.index(classe(fiche))
    if rang >= len(durees):
        raise ValueError(
            "personnel.refroidissement : une durée par réversibilité "
            "(peu_couteuse, couteuse, sans_retour)"
        )
    return duree(durees[rang]), str(durees[rang])


def chaleur_en_effet(fiche: dict[str, Any], reglages: dict[str, Any]) -> bool:
    """La règle de chaleur : devant `sans_retour`, une chaleur qui atteint le seuil."""
    if classe(fiche) != "sans_retour":
        return False
    chaleur = fiche.get("chaleur")
    if not nombre(chaleur):  # illisible devant l'irréversible : la règle tient
        return True
    seuil = config.valeur(reglages, "personnel.chaleur_seuil")
    comparaison = config.valeur(reglages, "personnel.chaleur_comparaison")
    if comparaison is None or comparaison == "au_moins":
        return chaleur >= seuil
    if comparaison == "plus_de":
        return chaleur > seuil
    raise ValueError(
        f"personnel.chaleur_comparaison : {comparaison!r} (au_moins, plus_de ou null)"
    )


# ---------------------------------------------------------------- les six pièces


def _sure(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("sure"))
    if not piece:
        return ["sure : pièce absente"]
    motifs = (
        []
        if _signee(piece, _principal(reglages))
        else ["sure : non signée du principal"]
    )
    reponses = liste(piece.get("reponses"))
    exiges = config.valeur(reglages, "personnel.sure")
    if len(reponses) != 4 or any(r not in ("oui", "non") for r in reponses):
        motifs.append("sure : quatre réponses, chacune oui ou non")
    elif reponses.count("oui") < exiges:
        motifs.append(f"sure : {reponses.count('oui')} oui sur 4, {exiges} exigés")
    return motifs


def _raisons_redites(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("raisons_redites"))
    if not piece:
        return ["raisons_redites : pièce absente"]
    motifs = (
        []
        if _signee(piece, _principal(reglages))
        else ["raisons_redites : non signée du principal"]
    )
    redites = [r for r in liste(piece.get("raisons")) if rempli(r)]
    exigees = config.valeur(reglages, "personnel.raisons_a_redire")
    if len(redites) < exigees:
        motifs.append(
            f"raisons_redites : {len(redites)} raisons redites, {exigees} exigées"
        )
    if not texte(piece.get("argument_contre")):
        motifs.append("raisons_redites : le meilleur argument contre manque")
    return motifs


def _rejeu(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("rejeu"))
    if not piece:
        return ["rejeu : pièce absente"]
    motifs = (
        []
        if _signee(piece, _principal(reglages))
        else ["rejeu : non signé du principal"]
    )
    chaude = table(fiche.get("decision_chaude"))
    if not rempli(chaude.get("choix")) or piece.get("choix") != chaude.get("choix"):
        motifs.append("rejeu : le choix n'est pas celui de la décision chaude")
    delai, delai_texte = refroidissement(fiche, reglages)
    debut, fin = lire_iso(chaude.get("date")), lire_iso(piece.get("date"))
    if debut is None or fin is None:
        motifs.append("rejeu : la date du rejeu ou de la décision chaude est illisible")
    elif fin - debut < delai:
        heures = int((fin - debut).total_seconds() // 3600)
        motifs.append(
            f"rejeu : {heures} h après la décision chaude, {delai_texte} exigés "
            f"({classe(fiche)})"
        )
    return motifs


def _plaidoyer(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("plaidoyer"))
    if not piece:
        return ["plaidoyer : pièce absente"]
    motifs = []
    if not texte(piece.get("texte")):
        motifs.append("plaidoyer : le texte du plaidoyer manque")
    if not _signee(piece, config.valeur(reglages, "profils.controleur")):
        motifs.append("plaidoyer : non signé du Contrôleur")
    reponse = table(piece.get("reponse"))
    if not texte(reponse.get("texte")):
        motifs.append("plaidoyer : la réponse du principal manque")
    elif not _signee(reponse, _principal(reglages)):
        motifs.append("plaidoyer : la réponse n'est pas signée du principal")
    return motifs


def _temoins(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("temoins"))
    if not piece:
        return ["temoins : pièce absente"]
    motifs = (
        []
        if _signee(piece, _principal(reglages))
        else ["temoins : non signée du principal"]
    )
    bornes = table(config.valeur(reglages, "personnel.temoins"))
    par_option = table(piece.get("par_option"))
    principales = [
        o for o in liste(fiche.get("options_principales")) if isinstance(o, str)
    ]
    if not principales:
        motifs.append("temoins : la fiche ne nomme pas ses options principales")
    for rang, option in enumerate(principales, start=1):
        compte = len([t for t in liste(par_option.get(option)) if rempli(t)])
        if not dans(compte, bornes):
            motifs.append(
                f"temoins : option principale {rang}, {compte} témoins, "
                f"bornes {bornes.get('min')} à {bornes.get('max')}"
            )
    return motifs


def _meme_horizon(a: Any, b: Any) -> bool:
    try:
        return duree(a) == duree(b)
    except ValueError:
        return str(a).strip() == str(b).strip()


def _regret(fiche: dict[str, Any], reglages: dict[str, Any]) -> list[str]:
    piece = table(fiche.get("regret"))
    if not piece:
        return ["regret : pièce absente"]
    motifs = (
        []
        if _signee(piece, _principal(reglages))
        else ["regret : non signé du principal"]
    )
    notes = liste(piece.get("horizons"))
    for horizon in liste(config.valeur(reglages, "personnel.regret_horizons")):
        if not any(_meme_horizon(horizon, n) for n in notes):
            motifs.append(f"regret : horizon {horizon} manquant")
    return motifs


JUGES: dict[str, Callable[[dict[str, Any], dict[str, Any]], list[str]]] = {
    "sure": _sure,
    "raisons_redites": _raisons_redites,
    "rejeu": _rejeu,
    "plaidoyer": _plaidoyer,
    "temoins": _temoins,
    "regret": _regret,
}


def juger_pieces(
    fiche: dict[str, Any], reglages: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Les pièces manquantes, dans l'ordre de `PIECES`, et leurs motifs."""
    manquants, motifs = [], []
    for piece in PIECES:
        refus = JUGES[piece](fiche, reglages)
        if refus:
            manquants.append(piece)
            motifs += refus
    return manquants, motifs


def rejeu_valide(fiche: dict[str, Any], reglages: dict[str, Any]) -> bool:
    """Le rejeu à froid lève la règle de chaleur."""
    return not _rejeu(fiche, reglages)
