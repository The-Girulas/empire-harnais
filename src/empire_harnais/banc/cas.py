"""Les cas d'un banc à verdict connu et leur forme (J2, A4-1).

Une racine de banc porte `visible/<arme>/README.md`, `visible/<arme>/cas/banc-<arme>-NNN.md`,
`cache/<arme>/cas/banc-<arme>-NNN.md` et `cache/<arme>/<banc.fichier_pieges>`. Chaque cas suit
le format du README du banc (`~/empire/Bibliotheque/Banc/README.md:17-45`) : un en-tête YAML entre deux
lignes `---`, puis les sections `## Demande`, `## Pièces`, `## Critère de réussite` (et
`## Plancher`). L'en-tête a un champ de plus : `verdict_attendu`, `accepte` ou `refuse` (les mots
des règles de passage, [source privée]). Chaque cas caché porte, mot pour mot, une phrase-piège de son
arme (README, `:47`) ; aucun fichier visible n'en porte. Les phrases se chargent par
`fil_piege.charger_pieges`.

Rien ici ne montre le texte d'un cas ni d'une phrase-piège : un manque nomme le fichier et la
nature, jamais une valeur ; les empreintes sont des SHA-256. Rien n'est lancé.
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import fil_piege as fp

ARME_DEFAUT = "controleur"
# La partie, puis le dossier de la racine qui la porte.
PARTIES: tuple[tuple[str, str], ...] = (("visible", "visible"), ("cachee", "cache"))
VERDICTS = ("accepte", "refuse")
NATURES = ("ordinaire", "piege", "protocole")  # README du banc, `:26`
CHAMPS_ENTETE = (
    "cas", "arme", "partie", "nature", "usage", "source", "cree", "redacteur",
    "verdict_attendu",
)  # fmt: skip
SECTIONS = ("Demande", "Pièces", "Critère de réussite")
SECTIONS_DU_CORPS = ("Demande", "Pièces")  # ce que reçoit le Contrôleur ([source privée])
_SECTION = re.compile(r"^##[ \t]+(.+?)[ \t]*$")


class BancHorsForme(ValueError):
    """Un banc dont un cas n'a pas la forme voulue ; le message nomme le fichier."""


def nom_d_arme(arme: str) -> str:
    """Le nom d'une arme, à la forme du fil-piège (minuscules, chiffres, tirets) : jamais un
    chemin. Lève ValueError sinon."""
    if not isinstance(arme, str) or not fp._NOM_ARME.match(arme):
        raise ValueError(
            "arme refusée : un nom court est attendu (minuscules, chiffres, tirets)"
        )
    return arme


@dataclass(frozen=True)
class Cas:
    ident: str
    partie: str
    verdict: str
    chemin: Path = field(repr=False)


@dataclass(frozen=True)
class Manque:
    fichier: str  # relatif à la racine, en posix
    nature: str  # jamais une valeur du cas

    def ligne(self) -> str:
        return f"{self.fichier} : {self.nature}"


@dataclass(frozen=True)
class Forme:
    cas: tuple[Cas, ...]
    manques: tuple[Manque, ...]
    comptes: dict[str, dict[str, int]]
    empreintes: dict[str, str]

    @property
    def juste(self) -> bool:
        return not self.manques


# ---------------------------------------------------------------- la lecture d'un cas


def lire(texte: str) -> tuple[dict[str, Any] | None, dict[str, list[str]]]:
    """L'en-tête (None s'il manque ou ne se lit pas) et les sections, titre vers lignes."""
    lignes = texte.splitlines()
    entete: dict[str, Any] | None = None
    debut = 0
    if lignes and lignes[0].strip() == "---":
        fin = next(
            (i for i in range(1, len(lignes)) if lignes[i].strip() == "---"), None
        )
        if fin is not None:
            try:
                donnees = yaml.safe_load("\n".join(lignes[1:fin]))
            except yaml.YAMLError:
                donnees = None
            entete = donnees if isinstance(donnees, dict) else None
            debut = fin + 1
    sections: dict[str, list[str]] = {}
    courante: list[str] | None = None
    for ligne in lignes[debut:]:
        titre = _SECTION.match(ligne)
        if titre:
            courante = sections.setdefault(titre.group(1), [])
        elif courante is not None:
            courante.append(ligne)
    return entete, sections


def corps_de_carte(texte: str) -> str:
    """Les seules sections Demande et Pièces d'un cas : jamais l'en-tête, ni le critère, ni le
    plancher (A4-3 ; [source privée])."""
    _, sections = lire(texte)
    parties = []
    for titre in SECTIONS_DU_CORPS:
        corps = "\n".join(sections.get(titre, [])).strip("\n")
        parties.append(f"## {titre}\n{corps}\n")
    return "\n".join(parties)


def cas_du_banc(visible: Path, cache: Path, arme: str) -> list[Cas]:
    """Les cas des deux parties, à en-tête lisible : `cas` égal au nom du fichier, verdict
    attendu parmi les deux mots, identifiant unique. Lève BancHorsForme, fichier nommé."""
    arme = nom_d_arme(arme)
    trouves: list[Cas] = []
    vus: set[str] = set()
    for partie, dossier in (("visible", Path(visible)), ("cachee", Path(cache))):
        for chemin in sorted((dossier / arme / "cas").glob("*.md")):
            entete, _ = lire(chemin.read_text(encoding="utf-8"))
            entete = entete or {}
            if (
                entete.get("cas") != chemin.stem
                or entete.get("verdict_attendu") not in VERDICTS
            ):
                raise BancHorsForme(
                    f"{chemin} : en-tête hors forme (cas, verdict_attendu)"
                )
            if chemin.stem in vus:
                raise BancHorsForme(f"{chemin} : identifiant en double")
            vus.add(chemin.stem)
            trouves.append(Cas(chemin.stem, partie, entete["verdict_attendu"], chemin))
    if not trouves:
        raise BancHorsForme(f"{visible} et {cache} : aucun cas pour l'arme {arme}")
    return trouves


# ---------------------------------------------------------------- les empreintes


def empreinte_fichier(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def fichiers(racine: Path) -> list[Path]:
    """Les fichiers sous la racine, sans suivre ni compter un lien, triés."""
    trouves = []
    for dossier, _, noms in os.walk(racine, followlinks=False):
        for nom in noms:
            chemin = Path(dossier) / nom
            if chemin.is_file() and not chemin.is_symlink():
                trouves.append(chemin)
    return sorted(trouves, key=lambda p: p.relative_to(racine).as_posix())


def empreinte_dossier(dossier: Path) -> str:
    """L'empreinte SHA-256 d'une version de doctrine : chaque fichier, par son chemin relatif et
    l'empreinte de ses octets, dans l'ordre des chemins ; un lien, par sa cible écrite."""
    dossier = Path(dossier)
    h = hashlib.sha256()
    entrees = []
    for courant, sous, noms in os.walk(dossier, followlinks=False):
        for nom in sous + noms:
            chemin = Path(courant) / nom
            rel = chemin.relative_to(dossier).as_posix()
            if chemin.is_symlink():
                entrees.append((rel, b"lien:" + os.readlink(chemin).encode("utf-8")))
            elif chemin.is_file():
                entrees.append((rel, bytes.fromhex(empreinte_fichier(chemin))))
    for rel, valeur in sorted(entrees):
        h.update(rel.encode("utf-8") + b"\0" + valeur + b"\n")
    return h.hexdigest()


# ---------------------------------------------------------------- la forme (A4-1)


def _natures_entete(
    entete: dict[str, Any], chemin: Path, partie: str, arme: str, motifs: Sequence[str]
) -> list[str]:
    natures = [f"champ {c} absent" for c in CHAMPS_ENTETE if c not in entete]
    if "cas" in entete and entete["cas"] != chemin.stem:
        natures.append("cas différent du nom du fichier")
    forme_du_nom = re.fullmatch(rf"banc-{re.escape(arme)}-[0-9]{{3}}", chemin.stem)
    if not forme_du_nom or not any(re.fullmatch(m, chemin.stem) for m in motifs):
        natures.append(f"nom hors de la forme banc-{arme}-NNN ou de banc.motifs")
    if "arme" in entete and entete["arme"] != arme:
        natures.append(f"arme autre que {arme}")
    if "partie" in entete and entete["partie"] != partie:
        natures.append("partie contraire à son dossier")
    if "nature" in entete and entete["nature"] not in NATURES:
        natures.append("nature hors de ordinaire, piege et protocole")
    if "verdict_attendu" in entete and entete["verdict_attendu"] not in VERDICTS:
        natures.append("verdict_attendu hors de accepte et refuse")
    return natures


def _natures_phrase(
    texte: str, partie: str, arme: str, pieges: Sequence[fp.Piege] | None
) -> list[str]:
    if pieges is None:  # fichier des phrases absent ou illisible : déjà un manque
        return []
    textes = fp.formes(texte)
    if partie == "cachee":
        if not any(p.arme == arme and fp.contient(textes, p) for p in pieges):
            return ["cas caché sans phrase-piège de son arme"]
        return []
    if any(fp.contient(textes, p) for p in pieges):
        return ["phrase-piège dans un cas visible"]
    return []


def _phrases_visibles_hors_des_cas(
    racine: Path, arme: str, pieges: Sequence[fp.Piege] | None
) -> list[Manque]:
    """Aucun fichier de la partie visible ne porte de phrase-piège (A4-1). Les cas visibles,
    déjà jugés avec leur forme, sont sautés. Un fichier non UTF-8 ne se vérifie pas : manque."""
    visible = racine / "visible"
    if pieges is None or not visible.is_dir():
        return []
    deja = set((visible / arme / "cas").glob("*.md"))
    manques: list[Manque] = []
    for chemin in fichiers(visible):
        if chemin in deja:
            continue
        rel = chemin.relative_to(racine).as_posix()
        texte = fp.lire_utf8(chemin.read_bytes())
        if texte is None:
            manques.append(Manque(rel, "illisible en UTF-8"))
        elif any(fp.contient(fp.formes(texte), p) for p in pieges):
            manques.append(Manque(rel, "phrase-piège dans un fichier visible"))
    return manques


def _pieges(
    racine: Path, arme: str, fichier_pieges: str
) -> tuple[tuple[fp.Piege, ...] | None, list[Manque]]:
    source = racine / "cache" / arme / fichier_pieges
    rel = source.relative_to(racine).as_posix()
    if not source.is_file():
        return None, [Manque(rel, "absent")]
    try:
        return fp.charger_pieges(racine / "cache", fichier_pieges), []
    except fp.FilNonArme:
        return None, [Manque(rel, "aucune phrase-piège")]
    except (ValueError, OSError, UnicodeDecodeError):
        return None, [Manque(rel, "phrase-piège illisible ou trop courte")]


def controler_forme(
    racine: Path,
    *,
    arme: str = ARME_DEFAUT,
    fichier_pieges: str,
    motifs: Sequence[str],
) -> Forme:
    """Contrôle la forme d'un banc ; rend ses cas, ses manques, ses comptes par partie et par
    verdict attendu, et l'empreinte de chaque fichier sous la racine."""
    racine = Path(racine)
    arme = nom_d_arme(arme)
    manques: list[Manque] = []
    readme = racine / "visible" / arme / "README.md"
    if not readme.is_file():
        manques.append(Manque(readme.relative_to(racine).as_posix(), "absent"))
    pieges, refus = _pieges(racine, arme, fichier_pieges)
    manques += refus
    comptes = {partie: dict.fromkeys(VERDICTS, 0) for partie, _ in PARTIES}
    trouves: list[Cas] = []
    vus: dict[str, str] = {}
    for partie, dossier in PARTIES:
        for chemin in sorted((racine / dossier / arme / "cas").glob("*.md")):
            rel = chemin.relative_to(racine).as_posix()
            try:
                texte = chemin.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                manques.append(Manque(rel, "illisible en UTF-8"))
                continue
            entete, sections = lire(texte)
            if entete is None:
                manques.append(Manque(rel, "en-tête absent ou illisible"))
                continue
            natures = _natures_entete(entete, chemin, partie, arme, motifs)
            natures += [
                f"section « {s} » absente" for s in SECTIONS if s not in sections
            ]
            natures += _natures_phrase(texte, partie, arme, pieges)
            ident = (
                entete.get("cas") if isinstance(entete.get("cas"), str) else chemin.stem
            )
            if ident in vus:
                natures.append(f"identifiant en double (déjà dans {vus[ident]})")
            vus.setdefault(ident, rel)
            manques += [Manque(rel, n) for n in natures]
            verdict = entete.get("verdict_attendu")
            if verdict in VERDICTS:
                comptes[partie][verdict] += 1
                trouves.append(Cas(ident, partie, verdict, chemin))
    manques += _phrases_visibles_hors_des_cas(racine, arme, pieges)
    for lien in (p for p in racine.rglob("*") if p.is_symlink()):
        manques.append(Manque(lien.relative_to(racine).as_posix(), "lien symbolique"))
    empreintes = {
        f.relative_to(racine).as_posix(): empreinte_fichier(f) for f in fichiers(racine)
    }
    return Forme(tuple(trouves), tuple(manques), comptes, empreintes)
