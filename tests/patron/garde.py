"""La garde de vocabulaire, partagée par les tests : mots entiers, sans casse ni accents."""

from __future__ import annotations

import re
import unicodedata

# Les termes de domaine que ni le skill ni les contrats ne doivent contenir (EX-039) :
# les quatre du contrat A2 (droit, code, offre, mail), leurs voisins, et les noms propres
# du parc (le skill est identique partout, il ne nomme personne).
TERMES_DOMAINE = (
    "droit", "droits", "code", "codes", "offre", "offres", "mail", "mails", "email",
    "courriel", "courriels", "courrier", "courriers", "juridique", "juriste", "avocat",
    "tribunal", "justice", "fiscal", "fiscale", "impot", "impots", "candidature",
    "candidatures", "client", "clients", "logiciel", "developpement", "demenagement", "bail",
    "loyer", "facture", "factures", "freelance", "dupont", "amadeus", "pegase", "chasseur",
)


def sans_accents(texte: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texte)
        if unicodedata.category(c) != "Mn"
    )


def termes_trouves(texte: str) -> list[tuple[int, str]]:
    """(numéro de ligne, mot) de chaque terme de domaine trouvé."""
    termes = TERMES_DOMAINE
    motif = re.compile(
        r"\b(" + "|".join(re.escape(t) for t in termes) + r")\b", re.IGNORECASE
    )
    return [
        (n, m.group(0))
        for n, ligne in enumerate(sans_accents(texte).splitlines(), start=1)
        for m in motif.finditer(ligne)
    ]
