"""Les diagnostics propres au domaine, à chaque écriture (J3, C6 ; R74, EX-188).

Trois domaines : le Juriste (dates, citations de droit, chronologie, nom d'une pièce, liens
vers une note), le Trésorier (équilibre du grand livre hledger), l'Éclaireur (liens vers une
note, liens locaux, URL). Un script, plutôt qu'un serveur de langage : le LSP de Hermes ne
tourne que dans un dépôt git (`website/docs/user-guide/features/lsp.md:23`). Comme lui, seuls
les écarts nouveaux d'une écriture sont rendus.

Le module n'écrit rien et ne garde rien d'un appel à l'autre. Le réseau ne passe que par la
sonde (`sonde_http`), absente par défaut. Doc : `docs/diagnostics.md`.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable, Iterable

from empire_harnais import config

from . import eclaireur, juriste, tresorier
from .commun import Index, compiler_motifs, masquer, trier
from .sonde import sonde_http

__all__ = [
    "DOMAINES",
    "apres_ecriture",
    "diagnostiquer",
    "formater",
    "sonde_http",
    "zones_interdites",
]

DOMAINES = ("juriste", "tresorier", "eclaireur")
CLE_MOTIFS = "secrets.motifs"
# Les zones que le parcours de la racine ne traverse pas (intégration de J3, mineure 3 de C6).
CLES_ZONES = ("chemins.personnel", "chemins.banc_cache")

Sonde = Callable[[str], str]
Zones = Iterable[str | os.PathLike]


def zones_interdites(reglages: dict | None = None) -> tuple[str, ...]:
    """Les zones des réglages, `~` développé ; à défaut (clé absente, réglages `None`),
    celles du socle."""
    return tuple(
        os.path.expanduser(str(config.valeur(reglages or {}, c, config.du_socle(c))))
        for c in CLES_ZONES
    )


def _domaine(domaine: str) -> str:
    if domaine not in DOMAINES:
        raise ValueError(
            f"domaine inconnu : {domaine!r} ; attendu l'un de {', '.join(DOMAINES)}"
        )
    return domaine


def _concerne(domaine: str, chemin: str) -> bool:
    return {
        "juriste": juriste.concerne,
        "tresorier": tresorier.concerne,
        "eclaireur": eclaireur.concerne,
    }[domaine](chemin)


def _lit_le_texte(domaine: str, chemin: str) -> bool:
    if domaine == "juriste":
        return juriste.lit_le_texte(chemin)
    return _concerne(domaine, chemin)


def _index(
    chemin: str, racine: str | os.PathLike | None, interdits: Zones | None
) -> Index:
    zones = zones_interdites() if interdits is None else tuple(interdits)
    return Index(racine if racine is not None else os.path.dirname(chemin), zones)


def _avis(
    domaine: str,
    chemin: str,
    texte: str,
    index: Index,
    sondage: eclaireur.Sondage | None,
) -> list[dict]:
    if domaine == "juriste":
        trouves = juriste.diagnostiquer(chemin, texte, index)
    elif domaine == "tresorier":
        trouves = tresorier.diagnostiquer(chemin, texte)
    else:
        trouves = eclaireur.diagnostiquer(chemin, texte, index, sondage)
    return trier(trouves)


def diagnostiquer(
    domaine: str,
    chemin: str | os.PathLike,
    texte: str,
    *,
    racine: str | os.PathLike | None = None,
    sonde: Sonde | None = None,
    interdits: Zones | None = None,
) -> list[dict]:
    """Tous les avis du `texte` d'un fichier, triés par `(ligne, code, objet)` (C6-1).

    `chemin` sert au nom et à la résolution des liens : il n'est pas ouvert. `racine` est la
    racine des liens vers une note ; à `None`, le dossier du fichier. Son parcours n'entre pas
    dans les zones `interdits` ; à `None`, celles du socle (`zones_interdites`). Seul
    l'Éclaireur appelle la `sonde`, une fois par URL distincte ; sans elle, aucune URL n'est
    jugée.
    """
    _domaine(domaine)
    chemin = os.path.abspath(os.fspath(chemin))
    sondage = eclaireur.Sondage(sonde) if sonde is not None else None
    return _avis(domaine, chemin, texte, _index(chemin, racine, interdits), sondage)


def _nouveaux(apres: list[dict], avant: list[dict]) -> list[dict]:
    """Les avis d'après sans ceux d'avant, comparés par `(code, objet)` : pour une clé vue `k`
    fois avant, ses `k` premières occurrences d'après sont anciennes (C6-11)."""
    restants = Counter((a["code"], a["objet"]) for a in avant)
    nouveaux = []
    for a in apres:
        cle = (a["code"], a["objet"])
        if restants[cle] > 0:
            restants[cle] -= 1
        else:
            nouveaux.append(a)
    return nouveaux


def _motifs(motifs: Iterable[str] | None) -> list:
    brut = config.du_socle(CLE_MOTIFS) if motifs is None else list(motifs)
    return compiler_motifs(brut)


def apres_ecriture(
    domaine: str,
    chemin: str | os.PathLike,
    avant: str | None,
    *,
    racine: str | os.PathLike | None = None,
    sonde: Sonde | None = None,
    motifs: Iterable[str] | None = None,
    interdits: Zones | None = None,
) -> dict:
    """Les seuls avis nouveaux d'une écriture (C6-11), objet et message masqués (C6-12).

    Le fichier est lu sur le disque, en UTF-8, s'il est d'un genre dont le domaine lit le
    texte ; sinon seul son nom compte. `avant` est le contenu d'avant l'écriture, ou `None`
    pour un fichier neuf. Une URL qui se lit dans `avant` n'est jamais sondée. Rien n'est
    gardé d'un appel à l'autre : chaque appel recalcule les deux côtés. Le parcours de la
    racine n'entre pas dans les zones `interdits` ; à `None`, celles du socle.
    """
    _domaine(domaine)
    compiles = _motifs(motifs)
    chemin = os.path.abspath(os.fspath(chemin))
    if _lit_le_texte(domaine, chemin):
        with open(chemin, encoding="utf-8", errors="replace") as f:
            texte = f.read()
    else:
        os.stat(chemin)  # un fichier absent lève FileNotFoundError
        texte = ""
    index = _index(chemin, racine, interdits)
    sondage = None
    if sonde is not None and domaine == "eclaireur":
        deja = eclaireur.urls_du_texte(avant) if avant is not None else ()
        sondage = eclaireur.Sondage(sonde, deja)
    apres = _avis(domaine, chemin, texte, index, sondage)
    if avant is not None:
        apres = _nouveaux(apres, _avis(domaine, chemin, avant, index, None))
    return {
        "domaine": domaine,
        "fichier": chemin,
        "concerne": _concerne(domaine, chemin),
        "avis": [
            {
                **a,
                "objet": masquer(a["objet"], compiles),
                "message": masquer(a["message"], compiles),
            }
            for a in apres
        ],
    }


def formater(resultat: dict) -> str | None:
    """Le texte à joindre au résultat d'un outil (C6-14), ou `None` s'il n'y a rien à dire."""
    if not resultat.get("concerne") or not resultat.get("avis"):
        return None
    fichier = resultat["fichier"]
    avis = resultat["avis"]
    tete = (
        f"Diagnostic {resultat['domaine']} : {len(avis)} avis nouveau"
        f"{'x' if len(avis) > 1 else ''} sur {fichier}"
    )
    corps = [
        f"{fichier}:{a['ligne']}: {a['code']} : {a['objet']} : {a['message']}"
        for a in avis
    ]
    return "\n".join([tete, *corps])
