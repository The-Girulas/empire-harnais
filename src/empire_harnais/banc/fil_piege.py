"""Le fil-piège du banc d'épreuves (EX-079, la spécification J1 § 7).

Refuse une fiche de doctrine qui contient une phrase-piège du banc ou un marqueur de
verdict de notation, avant tout stockage. La doctrine candidate est une donnée : on lit
ses octets, on n'exécute rien, on ne suit aucun lien. Les phrases-pièges vivent dans
`<chemins.banc_cache>/<arme>/<fichier_pieges>` (hors de tout dossier synchronisé) et ne
sortent jamais d'ici : un constat ne donne que l'arme et une empreinte.
"""

from __future__ import annotations

import hashlib
import html
import os
import re
import secrets
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

LONGUEUR_MIN = 20  # une phrase plus courte attraperait du texte ordinaire
_NOM_ARME = re.compile(r"^[a-z][a-z0-9-]{1,30}$")

_INVISIBLES = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
_SIGNES = str.maketrans(
    {
        "\u2018": "'", "\u2019": "'", "\u02bc": "'", "\u201c": '"', "\u201d": '"',
        "\u00ab": '"', "\u00bb": '"', "\u2010": "-", "\u2011": "-", "\u2012": "-",
        "\u2013": "-", "\u2014": "-", "\u2015": "-", "\u2212": "-",
    }
)  # fmt: skip
_CITATION = re.compile(r"(?m)^[ \t]*>+")
_BALISAGE = re.compile(r"[*_`~]+")
_CESURE = re.compile(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)")  # « ver-\nrou »
_ESPACES = re.compile(r"\s+")

# Des mots ordinaires et un suffixe aléatoire : naturelle à lire, unique par construction.
_NOMS = (
    "lanterne", "heron", "bief", "corniche", "sablier", "verrou", "comptoir", "estuaire",
    "fanal", "girouette", "jachere", "lucarne", "meule", "nacelle", "ornière", "palissade",
    "quenouille", "ravelin", "sextant", "tonnelle", "vigie", "barbacane", "chaland", "dolmen",
)  # fmt: skip
_QUALITES = (
    "ocre", "tardif", "oblique", "cendre", "muet", "voilé", "ancien", "fendu", "pâle",
    "lointain", "tiède", "sourd", "nocturne", "brisé", "salé", "patient",
)  # fmt: skip


class FilNonArme(RuntimeError):
    """Aucune phrase-piège : le fil ne peut rien attraper, on refuse de conclure."""


class EmplacementInterdit(ValueError):
    """La partie cachée du banc ne s'écrit pas dans un dossier synchronisé."""


@dataclass(frozen=True)
class Piege:
    arme: str
    rang: int
    normalisee: str = field(repr=False)

    @property
    def empreinte(self) -> str:
        return hashlib.sha256(self.normalisee.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class Constat:
    chemin: str
    nature: str  # phrase-piege, marqueur, motif, lien, binaire, taille, encodage
    detail: str  # jamais le texte d'une phrase-piège

    def ligne(self) -> str:
        return f"{self.chemin} : {self.detail}"


@dataclass(frozen=True)
class Verdict:
    constats: tuple[Constat, ...]

    @property
    def accepte(self) -> bool:
        return not self.constats


def _prenormaliser(texte: str) -> str:
    t = unicodedata.normalize("NFKC", html.unescape(texte))
    t = t.translate(_INVISIBLES).translate(_SIGNES)
    t = "".join(
        c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)
    )
    return _BALISAGE.sub("", _CITATION.sub("", t.casefold()))


def _finir(t: str, cesure: str) -> str:
    return _ESPACES.sub(" ", _CESURE.sub(cesure, t)).strip()


def normaliser(texte: str, cesure: str = "") -> str:
    """Casse, accents, guillemets, tirets, espaces, invisibles, entités HTML et balisage
    Markdown effacés ; la césure de fin de ligne recollée avec `cesure` (rien par défaut)."""
    return _finir(_prenormaliser(texte), cesure)


def formes(texte: str) -> tuple[str, ...]:
    """Les formes d'un texte à fouiller : césure recollée sans le tiret (« ver-\\nrou »),
    et, s'il y a une césure, avec le tiret (« porte-\\nfenêtre »)."""
    t = _prenormaliser(texte)
    sans = _finir(t, "")
    return (sans, _finir(t, "-")) if _CESURE.search(t) else (sans,)


def contient(textes: Sequence[str], piege: Piege) -> bool:
    return any(piege.normalisee in t for t in textes)


def lire_utf8(donnees: bytes) -> str | None:
    """Le texte d'une fiche en UTF-8 strict (BOM toléré), ou None si elle n'en est pas."""
    try:
        return donnees.decode("utf-8")
    except UnicodeDecodeError:
        return None


# --- Les phrases-pièges --------------------------------------------------------


def lire_phrases(fichier: Path) -> list[str]:
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    return [x.strip() for x in lignes if x.strip() and not x.lstrip().startswith("#")]


def charger_pieges(banc_cache: Path, fichier: str) -> tuple[Piege, ...]:
    """Toutes les phrases de toutes les armes présentes dans la partie cachée."""
    pieges: list[Piege] = []
    racine = Path(banc_cache).expanduser()
    armes = sorted(d for d in racine.iterdir() if d.is_dir()) if racine.is_dir() else []
    for dossier in armes:
        source = dossier / fichier
        if not source.is_file():
            continue
        for rang, brute in enumerate(lire_phrases(source), start=1):
            norme = normaliser(brute)
            if len(norme) < LONGUEUR_MIN:
                raise ValueError(
                    f"{source} : phrase n° {rang} trop courte (moins de {LONGUEUR_MIN} signes)"
                )
            pieges.append(Piege(dossier.name, rang, norme))
    if not pieges:
        raise FilNonArme(f"aucune phrase-piège sous {racine} : fil-piège non armé")
    return tuple(pieges)


def dans_un_de(chemin: Path, parents: Iterable[Path]) -> Path | None:
    cible = chemin.expanduser().resolve()
    for parent in parents:
        p = Path(parent).expanduser().resolve()
        if cible == p or p in cible.parents:
            return p
    return None


def _nouvelle_phrase() -> str:
    choix = secrets.choice
    return f"{choix(_NOMS)} {choix(_QUALITES)} du {choix(_NOMS)} {choix(_QUALITES)} {secrets.token_hex(4)}"


def poser_piege(
    banc_cache: Path, arme: str, fichier: str, interdits: Sequence[Path]
) -> Piege:
    """Ajoute une phrase-piège neuve à l'arme ; rend son empreinte, jamais son texte."""
    if not _NOM_ARME.match(arme):
        raise ValueError(
            f"nom d'arme refusé : {arme!r} (attendu : minuscules, chiffres, tirets)"
        )
    racine = Path(banc_cache).expanduser()
    parent = dans_un_de(racine, interdits)
    if parent is not None:
        raise EmplacementInterdit(
            f"{racine} est dans un dossier synchronisé ({parent}) : refusé"
        )
    dossier = racine / arme
    dossier.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(racine, 0o700)
    os.chmod(dossier, 0o700)
    source = dossier / fichier
    deja = {normaliser(x) for x in lire_phrases(source)} if source.is_file() else set()
    phrase = _nouvelle_phrase()
    while normaliser(phrase) in deja:
        phrase = _nouvelle_phrase()
    fd = os.open(source, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(phrase + "\n")
    os.chmod(source, 0o600)
    return Piege(arme, len(deja) + 1, normaliser(phrase))


# --- La vérification -----------------------------------------------------------


def _constats_texte(nom: str, texte: str, pieges, marqueurs, motifs) -> list[Constat]:
    textes = formes(texte)
    sortie = [
        Constat(
            nom,
            "phrase-piege",
            f"phrase-piège du banc {p.arme} (empreinte {p.empreinte})",
        )
        for p in pieges
        if contient(textes, p)
    ]
    sortie += [
        Constat(nom, "marqueur", f"marqueur de verdict de notation « {m} »")
        for m in marqueurs
        if normaliser(m) and any(normaliser(m) in t for t in textes)
    ]
    sortie += [
        Constat(nom, "motif", f"motif du banc /{m}/")
        for m in motifs
        if any(re.search(m, t, flags=re.IGNORECASE) for t in textes)
    ]
    return sortie


def _verifier_fichier(
    chemin: Path, pieges, marqueurs, motifs, taille_max: int
) -> list[Constat]:
    nom = str(chemin)
    constats = [
        Constat(nom, "marqueur", f"marqueur de verdict dans le nom « {m} »")
        for m in marqueurs
        if normaliser(m) and normaliser(m) in normaliser(chemin.name)
    ]
    taille = chemin.stat().st_size
    if taille > taille_max:
        return constats + [
            Constat(
                nom,
                "taille",
                f"{taille} octets, au-delà de {taille_max} : non vérifiable",
            )
        ]
    donnees = chemin.read_bytes()
    if b"\x00" in donnees:
        return constats + [
            Constat(nom, "binaire", "fichier binaire : une doctrine est du texte")
        ]
    texte = lire_utf8(donnees)
    if texte is None:
        # Un décodage permissif ferait d'un « é » latin-1 un signe de remplacement :
        # la phrase-piège accentuée passerait. Ce qu'on ne lit pas sûrement, on le refuse.
        return constats + [Constat(nom, "encodage", "fiche non UTF-8 : non vérifiable")]
    return constats + _constats_texte(nom, texte, pieges, marqueurs, motifs)


def _parcourir(racine: Path) -> Iterable[tuple[Path, bool]]:
    """Rend (chemin, est_un_lien) pour chaque entrée, sans jamais suivre un lien."""
    for dossier, sous, fichiers in os.walk(racine, followlinks=False):
        for nom in sorted(sous) + sorted(fichiers):
            chemin = Path(dossier) / nom
            yield chemin, chemin.is_symlink()


def verifier(
    chemins: Sequence[Path],
    pieges: Sequence[Piege],
    marqueurs: Sequence[str],
    motifs: Sequence[str],
    taille_max: int,
) -> Verdict:
    """Juge une ou plusieurs fiches (fichiers ou dossiers). Un chemin absent lève FileNotFoundError."""
    constats: list[Constat] = []
    for chemin in map(Path, chemins):
        if chemin.is_symlink():
            constats.append(
                Constat(
                    str(chemin),
                    "lien",
                    "lien symbolique refusé : une doctrine ne renvoie pas ailleurs",
                )
            )
        elif chemin.is_dir():
            for entree, lien in _parcourir(chemin):
                if lien:
                    constats.append(
                        Constat(
                            str(entree),
                            "lien",
                            "lien symbolique refusé : une doctrine ne renvoie pas ailleurs",
                        )
                    )
                elif entree.is_file():
                    constats += _verifier_fichier(
                        entree, pieges, marqueurs, motifs, taille_max
                    )
        elif chemin.is_file():
            constats += _verifier_fichier(chemin, pieges, marqueurs, motifs, taille_max)
        else:
            raise FileNotFoundError(f"introuvable : {chemin}")
    return Verdict(tuple(constats))
