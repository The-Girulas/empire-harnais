"""Le diagnostic du Trésorier : l'équilibre de chaque écriture d'un journal hledger (C6-10).

Le module lit un sous-ensemble du journal, d'après `hledger help journal` (hledger 1.52.3),
sections « Postings », « Costs » et « Transaction balancing ». Un montant hors du
sous-ensemble est dit illisible, jamais tu. Le rapprochement du journal entier (assertions de
solde, fichiers inclus) reste à `hledger check`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from .commun import avis, date_existe, lignes

EXTENSIONS = (".journal", ".hledger", ".ledger")

_DATE = r"(\d{4})([-/.])(\d{1,2})\2(\d{1,2})"
_SECONDE = r"(?:(\d{4})[-/.])?(\d{1,2})[-/.](\d{1,2})"
_ENTETE = re.compile(rf"^{_DATE}(?:=({_SECONDE}))?(?=\s|$)")
_STATUT = re.compile(r"^[*!]\s+")
_SEPARATEUR = re.compile(r"\t| {2}")
_COUT = re.compile(r"@@?")
_DEVISE = r"[^\d\s\-+.,;@=]+"
_NOMBRE = r"\d+(?:[.,]\d+)?"
_DEVISE_DEVANT = re.compile(
    rf"(?P<s1>[-+]?)(?P<d>{_DEVISE})[ \t]?(?P<s2>[-+]?)(?P<n>{_NOMBRE})"
)
_DEVISE_DERRIERE = re.compile(
    rf"(?P<s1>[-+]?)(?P<n>{_NOMBRE})(?:[ \t]?(?P<d>{_DEVISE}))?"
)


@dataclass(frozen=True)
class Montant:
    valeur: Decimal
    devise: str
    decimales: int


@dataclass(frozen=True)
class Poste:
    groupe: str  # "reel", "crochets" ou "virtuel"
    montant: Montant | None
    cout: Montant | None = None
    total: bool = False  # vrai pour `@@`


class Illisible(ValueError):
    """Un montant hors du sous-ensemble lu."""


# ---------------------------------------------------------------- lecture d'un poste


def lire_montant(texte: str) -> Montant:
    """Un montant : nombre, signe et devise facultatifs (C6-10). Sinon `Illisible`."""
    m = _DEVISE_DEVANT.fullmatch(texte)
    if m is not None and m.group("s1") and m.group("s2"):
        m = None
    if m is None:
        m = _DEVISE_DERRIERE.fullmatch(texte)
    if m is None:
        raise Illisible(texte)
    nombre = m.group("n")
    valeur = Decimal(nombre.replace(",", "."))
    if "-" in (m.group("s1"), m.groupdict().get("s2")):
        valeur = -valeur
    decimales = len(re.split(r"[.,]", nombre)[1]) if re.search(r"[.,]", nombre) else 0
    return Montant(valeur, m.group("d") or "", decimales)


def _groupe(compte: str) -> str:
    if compte.startswith("(") and compte.endswith(")"):
        return "virtuel"
    if compte.startswith("[") and compte.endswith("]"):
        return "crochets"
    return "reel"


def lire_poste(ligne: str) -> Poste:
    """Un poste : statut, compte, puis, après deux blancs ou une tabulation, le montant et son
    coût. Le commentaire et l'assertion de solde sont retirés. Sinon `Illisible`."""
    corps = _STATUT.sub("", ligne.strip().split(";", 1)[0].rstrip())
    coupe = _SEPARATEUR.search(corps)
    compte = (corps[: coupe.start()] if coupe else corps).strip()
    reste = corps[coupe.end() :].split("=", 1)[0].strip() if coupe else ""
    if not reste:
        return Poste(_groupe(compte), None)
    signe_cout = _COUT.search(reste)
    if signe_cout is None:
        return Poste(_groupe(compte), lire_montant(reste))
    quantite = lire_montant(reste[: signe_cout.start()].strip())
    cout = lire_montant(reste[signe_cout.end() :].strip())
    return Poste(_groupe(compte), quantite, cout, signe_cout.group(0) == "@@")


# ---------------------------------------------------------------- l'équilibre d'un groupe


def _converti(poste: Poste) -> tuple[str, Decimal]:
    """La valeur d'un poste dans la devise où il s'équilibre : celle de son coût, s'il en a."""
    montant = poste.montant
    assert montant is not None
    if poste.cout is None:
        return montant.devise, montant.valeur
    if not poste.total:
        return poste.cout.devise, montant.valeur * poste.cout.valeur
    total = abs(poste.cout.valeur)
    if montant.valeur < 0:
        total = -total
    elif montant.valeur == 0:
        total = Decimal(0)
    return poste.cout.devise, total


def _precisions(postes: list[Poste]) -> dict[str, int]:
    """La précision de chaque devise : la plus haute décimale de ses montants, coûts exclus,
    ou à défaut de ses coûts."""
    montants: dict[str, int] = {}
    couts: dict[str, int] = {}
    for p in postes:
        assert p.montant is not None
        d = p.montant.devise
        montants[d] = max(montants.get(d, 0), p.montant.decimales)
        if p.cout is not None:
            c = p.cout.devise
            couts[c] = max(couts.get(c, 0), p.cout.decimales)
    return {**couts, **montants}


def desequilibres(postes: list[Poste]) -> list[tuple[str, Decimal]]:
    """Les devises d'un groupe qui ne s'équilibrent pas, et leur somme. Le groupe a au plus un
    poste sans montant ; s'il en a un, il est équilibré."""
    if any(p.montant is None for p in postes):
        return []
    sommes: dict[str, Decimal] = {}
    for p in postes:
        devise, valeur = _converti(p)
        sommes[devise] = sommes.get(devise, Decimal(0)) + valeur
    precision = _precisions(postes)
    return [
        (devise, somme)
        for devise, somme in sommes.items()
        if abs(somme) >= Decimal(5).scaleb(-(precision.get(devise, 0) + 1))
    ]


def _dire(devise: str, somme: Decimal) -> str:
    return (
        f"{format(somme, 'f')} {devise}"
        if devise
        else f"{format(somme, 'f')} sans devise"
    )


# ---------------------------------------------------------------- une écriture


def _dates_impossibles(numero: int, m: re.Match) -> list[dict]:
    trouves = []
    annee = int(m.group(1))
    if not date_existe(annee, int(m.group(3)), int(m.group(4))):
        trouves.append(m.group(0).split("=", 1)[0])
    if m.group(5):
        seconde = int(m.group(6)) if m.group(6) else annee
        if not date_existe(seconde, int(m.group(7)), int(m.group(8))):
            trouves.append(m.group(5))
    return [
        avis("date_impossible", numero, d, "cette date n'existe pas au calendrier")
        for d in trouves
    ]


def _ecriture(numero: int, entete: str, corps: list[tuple[int, str]]) -> list[dict]:
    """Les avis d'une écriture : son en-tête à la ligne `numero`, ses postes dans `corps`."""
    trouves = _dates_impossibles(numero, _ENTETE.match(entete))
    postes: list[Poste] = []
    for n, ligne in corps:
        try:
            postes.append(lire_poste(ligne))
        except Illisible:
            trouves.append(
                avis(
                    "montant_illisible",
                    n,
                    ligne.strip(),
                    "montant hors du sous-ensemble lu ; l'écriture n'est pas jugée",
                )
            )
    if any(a["code"] == "montant_illisible" for a in trouves):
        return trouves
    objet = entete.strip()
    manquants = False
    ecarts: list[str] = []
    for groupe, suffixe in (("reel", ""), ("crochets", " (postes entre crochets)")):
        membres = [p for p in postes if p.groupe == groupe]
        if sum(p.montant is None for p in membres) >= 2:
            manquants = True
            continue
        ecarts += [_dire(d, s) + suffixe for d, s in desequilibres(membres)]
    if manquants:
        trouves.append(
            avis(
                "montants_manquants", numero, objet, "deux postes ou plus sans montant"
            )
        )
    if ecarts:
        trouves.append(
            avis(
                "ecriture_desequilibree",
                numero,
                objet,
                "écriture déséquilibrée, somme non nulle : " + " ; ".join(ecarts),
            )
        )
    return trouves


def concerne(chemin: str) -> bool:
    return chemin.endswith(EXTENSIONS)


def diagnostiquer(chemin: str, texte: str) -> list[dict]:
    """Les avis du Trésorier sur un journal."""
    if not concerne(chemin):
        return []
    toutes = lignes(texte)
    trouves: list[dict] = []
    i = 0
    while i < len(toutes):
        if not _ENTETE.match(toutes[i]):
            i += 1
            continue
        corps: list[tuple[int, str]] = []
        j = i + 1
        while j < len(toutes) and toutes[j][:1] in (" ", "\t") and toutes[j].strip():
            if not toutes[j].lstrip().startswith(";"):
                corps.append((j + 1, toutes[j]))
            j += 1
        trouves += _ecriture(i + 1, toutes[i], corps)
        i = j
    return trouves
