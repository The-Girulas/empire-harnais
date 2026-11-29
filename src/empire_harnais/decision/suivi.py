"""Suivre, continuer, revoir : ce qui suit la porte P3 (A5-2, A5-3, A5-4, A5-11).

La fiche s'écrit avant le résultat : une revue ou une décision de continuer n'est acceptée que
sur la fiche telle que la P3 l'a relevée (même empreinte), et datée strictement après l'heure
de la P3. Un signal franchi forme une demande de carte, posée par une fonction injectée, une
seule fois par clé. Source : [source privée] de la campagne ;
[source privée].
"""

from __future__ import annotations

import random
from typing import Any, Callable, Iterable

from empire_harnais import config

from .durees import iso, lire_iso
from .p3 import empreinte, liste, nom, nombre, table, texte

CHOIX = ("continuer", "arrêter", "revoir")
VERDICTS_CRITERE = ("tenu", "franchi")


def _motifs_empreinte(fiche: dict[str, Any], p3: dict[str, Any]) -> list[str]:
    attendue = table(p3).get("empreinte")
    if not attendue:
        return ["empreinte : la P3 n'est pas ouverte, aucune empreinte n'est relevée"]
    if empreinte(fiche) != attendue:
        return ["empreinte : la fiche a changé depuis la P3"]
    return []


def _motifs_date(date: Any, p3: dict[str, Any], quoi: str) -> list[str]:
    heure = lire_iso(table(p3).get("heure"))
    if heure is None:  # la P3 n'est pas ouverte : le motif de l'empreinte le dit
        return []
    moment = lire_iso(date)
    if moment is None:
        return [f"date : {quoi} n'a pas de date lisible en ISO 8601 UTC"]
    if moment <= heure:
        return [
            f"date : {quoi} est daté du {iso(moment)}, "
            f"pas après l'heure de la fiche ({iso(heure)})"
        ]
    return []


def juger_revue(
    fiche: dict[str, Any], p3: dict[str, Any], resultat: dict[str, Any]
) -> dict[str, Any]:
    """La revue d'une fiche : « acceptée » sur la fiche intacte et un résultat postérieur."""
    motifs = _motifs_empreinte(fiche, p3)
    motifs += _motifs_date(table(resultat).get("date"), p3, "le résultat")
    return {"verdict": "refusée" if motifs else "acceptée", "motifs": motifs}


def juger_continuation(
    fiche: dict[str, Any], p3: dict[str, Any], signature: dict[str, Any]
) -> dict[str, Any]:
    """La décision de continuer, jugée contre les critères d'arrêt écrits au départ, signée par
    un autre que le proposant. Chaque cause de refus a son motif."""
    motifs = []
    proposant = nom(fiche.get("proposant"))
    signataire = nom(signature.get("signataire"))
    if not proposant:
        motifs.append("proposant : la fiche ne nomme pas de proposant")
    elif signataire == proposant:
        motifs.append("proposant : le signataire est le proposant de la fiche")
    if not signataire:
        motifs.append("signataire : la signature ne nomme personne")
    choix = signature.get("choix")
    if choix not in CHOIX:
        motifs.append(f"choix : {choix!r} n'est ni continuer, ni arrêter, ni revoir")
    lignes = [table(ligne) for ligne in liste(signature.get("criteres"))]
    ecrits = liste(fiche.get("criteres_arret"))
    if not ecrits:
        motifs.append("critère : la fiche n'écrit aucun critère d'arrêt")
    elif [ligne.get("critere") for ligne in lignes] != ecrits:
        motifs.append(
            "critère : la liste signée n'est pas celle de la fiche telle qu'écrite"
        )
    verdicts = [ligne.get("verdict") for ligne in lignes]
    if any(v not in VERDICTS_CRITERE for v in verdicts):
        motifs.append("critère : un verdict n'est ni « tenu » ni « franchi »")
    if choix == "continuer" and "franchi" in verdicts:
        motifs.append(
            "franchi : « continuer » est signé sur une condition d'arrêt franchie"
        )
    motifs += _motifs_empreinte(fiche, p3)
    motifs += _motifs_date(signature.get("date"), p3, "la signature")
    return {"verdict": "refusée" if motifs else "acceptée", "motifs": motifs}


# ---------------------------------------------------------------- les signaux


def _cle(fiche: dict[str, Any], signal: dict[str, Any]) -> str:
    """La clé d'idempotence : la fiche, le quoi du signal et son seuil."""
    return "|".join(
        (
            "decision-signal",
            str(fiche.get("id")),
            texte(signal.get("quoi")),
            str(signal.get("seuil")),
        )
    )


def _demande(
    fiche: dict[str, Any], signal: dict[str, Any], valeur: Any, reglages: dict[str, Any]
) -> dict[str, Any]:
    alerte = liste(config.valeur(reglages, "decision.signal_alerte"))
    if not alerte:
        raise ValueError("decision.signal_alerte est vide : aucun niveau d'alerte")
    niveau = alerte[0] if fiche.get("palier") == "D3" else alerte[-1]
    criteres = [str(c) for c in liste(fiche.get("criteres_arret"))]
    corps = "\n".join(
        [
            f"Fiche {fiche.get('id')} : le signal « {texte(signal.get('quoi'))} » "
            "a atteint son seuil.",
            f"Seuil : {signal.get('seuil')}",
            f"Valeur observée : {valeur}",
            f"Réponse prête : {texte(signal.get('reponse'))}",
            f"Responsable : {texte(signal.get('responsable'))}",
            "Critères d'arrêt d'origine :",
            *(f"- {c}" for c in criteres),
            "Continuer se décide contre ces critères, par un autre que le proposant.",
        ]
    )
    return {
        "titre": f"Signal franchi : {texte(signal.get('quoi'))} ({fiche.get('id')})",
        "corps": corps,
        "niveau": niveau,
        "cle": _cle(fiche, signal),
        "assignee": config.valeur(reglages, "profils.orchestrateur"),
    }


def suivre_signaux(
    fiche: dict[str, Any],
    observations: Iterable[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    poser: Callable[[dict[str, Any]], Any],
    deja: frozenset[str] = frozenset(),
) -> frozenset[str]:
    """Une demande de carte par signal franchi (valeur égale ou supérieure au seuil), une seule
    fois par clé. Rend `deja` plus les clés posées."""
    signaux = [s for s in liste(fiche.get("signaux")) if isinstance(s, dict)]
    posees = set(deja)
    for observation in observations:
        quoi = texte(table(observation).get("signal"))
        valeur = table(observation).get("valeur")
        concernes = [s for s in signaux if texte(s.get("quoi")) == quoi]
        if not concernes:
            raise ValueError(f"fiche {fiche.get('id')} : aucun signal « {quoi} »")
        for signal in concernes:
            seuil = signal.get("seuil")
            if not (nombre(valeur) and nombre(seuil)):
                raise ValueError(
                    f"fiche {fiche.get('id')}, signal « {quoi} » : "
                    f"seuil {seuil!r} ou valeur {valeur!r} n'est pas un nombre"
                )
            cle = _cle(fiche, signal)
            if valeur >= seuil and cle not in posees:
                poser(_demande(fiche, signal, valeur, reglages))
                posees.add(cle)
    return frozenset(posees)


# ---------------------------------------------------------------- revoir


def noter_previsions(
    previsions: Iterable[dict[str, Any]], reglages: dict[str, Any]
) -> dict[str, Any]:
    """Le score de Brier moyen des prévisions ; seule la méthode `brier` est tenue."""
    methode = config.valeur(reglages, "decision.scoring")
    if methode != "brier":
        return {
            "verdict": "refusées",
            "score": None,
            "motifs": [
                f"decision.scoring : la méthode {methode!r} n'est pas tenue (brier)"
            ],
        }
    ecarts, motifs = [], []
    for i, prevision in enumerate(previsions, start=1):
        p = table(prevision).get("probabilite")
        arrivee = table(prevision).get("arrivee")
        if not (nombre(p) and 0 <= p <= 1 and isinstance(arrivee, bool)):
            motifs.append(
                f"prévision {i} : probabilité de 0 à 1 et arrivée vraie ou fausse"
            )
            continue
        ecarts.append((p - (1.0 if arrivee else 0.0)) ** 2)
    if not ecarts and not motifs:
        motifs.append("aucune prévision à noter")
    if motifs:
        return {"verdict": "refusées", "score": None, "motifs": motifs}
    return {"verdict": "notées", "score": sum(ecarts) / len(ecarts), "motifs": []}


def tirer_revues(
    fiches: Iterable[dict[str, Any]], reglages: dict[str, Any], *, graine: Any
) -> list[Any]:
    """Les id des fiches tirées pour revue, au taux `decision.revue_echantillon` de leur palier,
    par un tirage que la graine rend reproductible."""
    taux = table(config.valeur(reglages, "decision.revue_echantillon"))
    tirage = random.Random(graine)
    tirees = []
    for fiche in fiches:
        palier = fiche.get("palier")
        part = taux.get(palier) if isinstance(palier, str) else None
        if not nombre(part):
            raise ValueError(
                f"fiche {fiche.get('id')} : aucun taux de revue pour le palier {palier!r}"
            )
        if tirage.random() < part:
            tirees.append(fiche.get("id"))
    return tirees
