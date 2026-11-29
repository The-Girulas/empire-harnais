"""Le score et le rejeu d'une version de doctrine sur le banc (J2, A4-4 à A4-7 ; R66).

Le score (A4-4) compare des verdicts obtenus, un fichier JSON (un identifiant de cas vers
`accepte` ou `refuse`), aux verdicts attendus du banc. Un cas sans verdict obtenu, ou dont le
verdict n'est pas l'un des deux mots, compte échoué ; un identifiant obtenu absent du banc est
refusé, et nommé. `taux_reussite` vaut les réussis sur le nombre de cas du banc.

Le rejeu (A4-5, A4-6) ne lance rien que le commit d'archive. Avant tout score, la candidate passe
le fil-piège (`fil_piege.verifier`, avec les phrases de la partie cachée, `banc.marqueurs`,
`banc.motifs` et `banc.taille_max_octets`) ; une partie cachée sans phrase (`FilNonArme`) arrête
le rejeu sans rapport. Un `.py` ou un `.sh` de plus de `amelioration.taille_outil_lignes` lignes
refuse la candidate ([source privée]). Une candidate refusée n'est pas jouée : son rapport dit
`ecarte` et la nature du refus, jamais le texte en cause.

Le plancher (`amelioration.plancher: meilleure_version`) est le plus haut `taux_reussite` des
rapports `adopte` de l'arme. Une candidate n'est adoptée que strictement au-dessus du plancher
([source privée], « au-dessus du plancher » ; arbitrage A4) ; sans rapport `adopte`, elle est la
première version : `adopte`, plancher nul. La version écartée, ou, à une adoption, la version en
place qu'elle remplace, est copiée sous `<archive>/<arme>/<empreinte>/` d'un dépôt git, puis
commitée ; rien n'est jamais retiré de l'archive (EX-081). Une candidate refusée par le
fil-piège n'est jamais commitée : le commit mettrait une phrase de la partie cachée sous git.

La boucle (A4-7) : le gain d'un rapport joué est son `taux_reussite` moins son `plancher` ; elle
vaut `arreter` si les `amelioration.patience` derniers rapports joués de la même cible, celui-ci
compris, ont chacun un gain inférieur à `amelioration.epsilon`, `continuer` sinon.

Le rapport s'écrit sous `<banc visible>/<arme>/rejeux/AAAA-MM-JJ-<cibles jointes par +>.json`,
puis `-2`, `-3` le même jour, sans jamais en écraser un. Il ne porte que des comptes, des
empreintes et des natures : aucun texte de cas, aucun identifiant de cas caché.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from itertools import count
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.controle.rapport import rapport_harnais

from . import cas as cs
from . import fil_piege as fp

ADOPTE, ECARTE = "adopte", "ecarte"
ARRETER, CONTINUER = "arreter", "continuer"
PLANCHER_MEILLEURE_VERSION = "meilleure_version"  # la seule admise (empire.schema.json)
NOM_CIBLE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TAILLE_NOM_CIBLE = 40
SUFFIXES_OUTIL = (".py", ".sh")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class CiblesRefusees(ValueError):
    """Les cibles déclarées refusent la candidate : aucun rapport, aucun score."""


class ArchiveImpossible(RuntimeError):
    """Le commit d'archive n'a pas pu se faire."""


@dataclass(frozen=True)
class Rejeu:
    chemin: Path
    rapport: dict[str, Any]


@dataclass(frozen=True)
class Amelioration:
    cibles: int
    epsilon: Decimal
    patience: int
    taille_outil_lignes: int


# ---------------------------------------------------------------- le score (A4-4)


def _verdicts_obtenus(fichier: Path) -> dict[str, Any]:
    donnees = json.loads(Path(fichier).read_text(encoding="utf-8"))
    if not isinstance(donnees, dict):
        raise ValueError(f"{fichier} : un objet JSON est attendu (cas vers verdict)")
    return donnees


def _comptes(reussis: int, total: int) -> dict[str, Any]:
    return {
        "cas_reussis": reussis,
        "cas_echoues": total - reussis,
        "taux_reussite": reussis / total if total else None,
    }


def score(*, visible: Path, cache: Path, arme: str, verdicts: Path) -> dict[str, Any]:
    """Les comptes d'une version, au total et par partie (`visible`, `cachee`)."""
    banc = cs.cas_du_banc(Path(visible), Path(cache), arme)
    obtenus = _verdicts_obtenus(Path(verdicts))
    inconnus = sorted(set(obtenus) - {c.ident for c in banc})
    if inconnus:
        raise ValueError(
            f"{verdicts} : identifiant absent du banc : {', '.join(inconnus)}"
        )
    justes = {c.ident for c in banc if obtenus.get(c.ident) == c.verdict}
    resultat = _comptes(len(justes), len(banc))
    resultat["par_partie"] = {
        partie: _comptes(
            sum(c.ident in justes for c in banc if c.partie == partie),
            sum(c.partie == partie for c in banc),
        )
        for partie, _ in cs.PARTIES
    }
    return resultat


# ---------------------------------------------------------------- les réglages et les cibles


def _entier(reglages: dict[str, Any], cle: str) -> int:
    valeur = config.valeur(reglages, cle)
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        raise ValueError(f"{cle} : un entier au moins égal à 1 est attendu")
    return valeur


def amelioration(reglages: dict[str, Any]) -> Amelioration:
    """Les réglages `amelioration.*`, lus par leur nom entier ; un plancher autre que
    `meilleure_version` est refusé, nommé (le schéma n'admet que lui)."""
    if config.valeur(reglages, "amelioration.plancher") != PLANCHER_MEILLEURE_VERSION:
        raise ValueError(
            f"amelioration.plancher : seule la valeur « {PLANCHER_MEILLEURE_VERSION} » est "
            "admise (empire.schema.json)"
        )
    epsilon = config.valeur(reglages, "amelioration.epsilon")
    if (
        isinstance(epsilon, bool)
        or not isinstance(epsilon, (int, float))
        or epsilon < 0
    ):
        raise ValueError("amelioration.epsilon : un nombre positif ou nul est attendu")
    return Amelioration(
        cibles=_entier(reglages, "amelioration.cibles"),
        epsilon=Decimal(str(epsilon)),
        patience=_entier(reglages, "amelioration.patience"),
        taille_outil_lignes=_entier(reglages, "amelioration.taille_outil_lignes"),
    )


def cible_declaree(cibles: Any, maximum: int) -> str:
    """Les cibles jointes par `+` ; aucune, une hors forme, une en double ou plus que
    `amelioration.cibles` lèvent CiblesRefusees."""
    liste = [cibles] if isinstance(cibles, str) else list(cibles or ())
    if not liste:
        raise CiblesRefusees("aucune cible déclarée : il en faut au moins une")
    for cible in liste:
        if not (
            isinstance(cible, str)
            and len(cible) <= TAILLE_NOM_CIBLE
            and NOM_CIBLE.fullmatch(cible)
        ):
            raise CiblesRefusees(
                "cible hors forme : un nom court est attendu (minuscules, chiffres, tirets)"
            )
    if len(set(liste)) != len(liste):
        raise CiblesRefusees("une cible est déclarée deux fois")
    if len(liste) > maximum:
        raise CiblesRefusees(
            f"{len(liste)} cibles déclarées, au plus {maximum} (amelioration.cibles)"
        )
    return "+".join(liste)


# ---------------------------------------------------------------- les rapports et la boucle


def _nombre(valeur: Any) -> Decimal | None:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    return Decimal(str(valeur))


def _rang(fichier: Path, rapport: dict[str, Any]) -> tuple:
    """L'ordre des rapports : le jour du nom, puis le rang du jour (`-2`, `-3`), puis le nom."""
    jour = fichier.name[:10] if _DATE.fullmatch(fichier.name[:10]) else ""
    tige = fichier.stem
    base = f"{jour}-{rapport.get('cible')}"
    rang = 1
    if tige.startswith(base + "-") and tige[len(base) + 1 :].isdigit():
        rang = int(tige[len(base) + 1 :])
    return (jour, rang, fichier.name)


def rapports_de(dossier: Path) -> list[dict[str, Any]]:
    """Les rapports de rejeu d'une arme, du plus ancien au plus récent."""
    if not dossier.is_dir():
        return []
    lus = []
    for fichier in dossier.glob("*.json"):
        try:
            rapport = json.loads(fichier.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"{fichier} : rapport de rejeu illisible") from exc
        if not isinstance(rapport, dict):
            raise ValueError(f"{fichier} : un rapport de rejeu est un objet JSON")
        lus.append((_rang(fichier, rapport), rapport))
    return [rapport for _, rapport in sorted(lus, key=lambda x: x[0])]


def plancher_de(rapports: list[dict[str, Any]]) -> float | None:
    """Le plus haut `taux_reussite` des rapports `adopte` ; None s'il n'y en a aucun."""
    taux = [
        r["taux_reussite"]
        for r in rapports
        if r.get("verdict_banc") == ADOPTE
        and _nombre(r.get("taux_reussite")) is not None
    ]
    return max(taux) if taux else None


def gain(rapport: dict[str, Any]) -> Decimal | None:
    """Le taux moins le plancher d'un rapport joué ; None sans plancher ou refusé avant jeu."""
    if rapport.get("refus"):
        return None
    taux, plancher = (
        _nombre(rapport.get("taux_reussite")),
        _nombre(rapport.get("plancher")),
    )
    if taux is None or plancher is None:
        return None
    return taux - plancher


def boucle(
    anciens: list[dict[str, Any]], rapport: dict[str, Any], regles: Amelioration
) -> str:
    gains = [
        g
        for r in [*anciens, rapport]
        if r.get("cible") == rapport["cible"] and (g := gain(r)) is not None
    ]
    derniers = gains[-regles.patience :]
    if len(derniers) >= regles.patience and all(g < regles.epsilon for g in derniers):
        return ARRETER
    return CONTINUER


def _ecrire_rapport(dossier: Path, cible: str, rapport: dict[str, Any]) -> Path:
    """Écrit le rapport sans jamais en écraser un : `-2`, `-3` le même jour."""
    dossier.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(rapport, ensure_ascii=False, indent=2) + "\n"
    jour = date.today().isoformat()
    for rang in count(1):
        chemin = dossier / (
            f"{jour}-{cible}.json" if rang == 1 else f"{jour}-{cible}-{rang}.json"
        )
        try:
            fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texte)
        return chemin
    raise AssertionError("inatteignable")  # pragma: no cover


# ---------------------------------------------------------------- l'archive


def _git(depot: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(depot), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ArchiveImpossible(
            f"git {args[0]} impossible dans {depot} ({exc})"
        ) from exc


def _git_ok(depot: Path, *args: str) -> str:
    fini = _git(depot, *args)
    if fini.returncode != 0:
        raise ArchiveImpossible(
            f"git {args[0]} a échoué dans {depot} (code {fini.returncode}) : "
            f"{fini.stderr.strip()[:300]}"
        )
    return fini.stdout


def archiver(
    archive: Path, arme: str, version: Path, empreinte: str, message: str
) -> str:
    """Copie la version sous `<archive>/<arme>/<empreinte>/`, la commite seule, rend le hash.
    Rien n'est retiré ; une version déjà archivée et commitée rend son dernier commit.
    L'archive doit être la racine d'un dépôt git : jamais un dossier d'un autre dépôt, où le
    commit irait (le harnais, la campagne)."""
    archive = Path(archive).expanduser()
    racine = _git_ok(archive, "rev-parse", "--show-toplevel").strip()
    if Path(racine).resolve() != archive.resolve():
        raise ArchiveImpossible(
            f"{archive} : pas la racine d'un dépôt git (racine du dépôt : {racine})"
        )
    rel = f"{arme}/{empreinte}"
    destination = archive / arme / empreinte
    if not destination.exists():
        shutil.copytree(version, destination, symlinks=True)
    _git_ok(archive, "add", "--", rel)
    if _git(archive, "diff", "--cached", "--quiet", "--", rel).returncode == 0:
        dernier = _git_ok(archive, "log", "-n", "1", "--format=%H", "--", rel).strip()
        if dernier:
            return dernier
    _git_ok(archive, "commit", "-q", "-m", message, "--", rel)
    return _git_ok(archive, "rev-parse", "HEAD").strip()


# ---------------------------------------------------------------- le rejeu (A4-5, A4-6)


def _reglages_banc(reglages: dict[str, Any]) -> tuple[str, tuple, tuple, int]:
    return (
        str(config.valeur(reglages, "banc.fichier_pieges")),
        tuple(config.valeur(reglages, "banc.marqueurs", None) or ()),
        tuple(config.valeur(reglages, "banc.motifs", None) or ()),
        int(config.valeur(reglages, "banc.taille_max_octets")),
    )


def outils_trop_longs(version: Path, maximum: int) -> int:
    """Le nombre de `.py` et de `.sh` de la version qui passent `maximum` lignes."""
    trop = 0
    for fichier in cs.fichiers(version):
        if fichier.suffix in SUFFIXES_OUTIL:
            texte = fichier.read_bytes().decode("utf-8", errors="replace")
            trop += len(texte.splitlines()) > maximum
    return trop


def _dossier(chemin: Any, nom: str) -> Path:
    dossier = Path(chemin).expanduser()
    if not dossier.is_dir():
        raise ValueError(f"{nom} : {dossier} n'est pas un dossier")
    return dossier


def rejouer(
    *,
    visible: Path,
    cache: Path,
    arme: str,
    cibles: Any,
    candidate: Path,
    en_place: Path | None = None,
    verdicts: Path,
    archive: Path,
    reglages: dict[str, Any],
) -> Rejeu:
    """Rejoue une candidate à partir de ses verdicts obtenus ; écrit et rend son rapport."""
    regles = amelioration(reglages)
    cible = cible_declaree(cibles, regles.cibles)
    arme = cs.nom_d_arme(arme)
    fichier_pieges, marqueurs, motifs, taille_max = _reglages_banc(reglages)
    pieges = fp.charger_pieges(Path(cache), fichier_pieges)
    candidate = _dossier(candidate, "candidate")
    en_place = _dossier(en_place, "en_place") if en_place is not None else None

    def constats(version: Path) -> list[fp.Constat]:
        return list(
            fp.verifier([version], pieges, marqueurs, motifs, taille_max).constats
        )

    if en_place is not None and constats(en_place):
        raise ValueError(
            "version en place refusée par le fil-piège : rien n'est rejoué"
        )
    dossier_rejeux = Path(visible) / arme / "rejeux"
    anciens = rapports_de(dossier_rejeux)
    plancher = plancher_de(anciens)
    rapport: dict[str, Any] = {
        "cible": cible,
        "version_en_place": cs.empreinte_dossier(en_place) if en_place else None,
        "version_candidate": cs.empreinte_dossier(candidate),
        "cas_reussis": None,
        "cas_echoues": None,
        "taux_reussite": None,
        "plancher": plancher,
        "verdict_banc": ECARTE,
        "commit_archive": None,
        "boucle": None,
        "refus": None,
        # V2-4 : le commit du harnais et le juge, ce que `controle.trancher` lit au paquet.
        "harnais": rapport_harnais(
            config.fusionner({"modeles": config.du_socle("modeles")}, reglages)
        ),
    }

    def commit(version: Path, empreinte: str, issue: str) -> str:
        message = f"archive({arme}) : version {empreinte[:12]} ({issue}, cible {cible})"
        return archiver(archive, arme, version, empreinte, message)

    refus_piege = constats(candidate)
    if refus_piege:
        # Jamais commitée : la phrase de la partie cachée entrerait dans git.
        natures = sorted({c.nature for c in refus_piege})
        rapport["refus"] = {"nature": "fil-piege", "constats": natures}
    elif trop := outils_trop_longs(candidate, regles.taille_outil_lignes):
        rapport["refus"] = {
            "nature": "outil",
            "fichiers": trop,
            "lignes_max": regles.taille_outil_lignes,
        }
        rapport["commit_archive"] = commit(
            candidate, rapport["version_candidate"], ECARTE
        )
    else:
        resultat = score(visible=visible, cache=cache, arme=arme, verdicts=verdicts)
        taux = resultat["taux_reussite"]
        adopte = plancher is None or taux > plancher
        rapport.update(
            cas_reussis=resultat["cas_reussis"],
            cas_echoues=resultat["cas_echoues"],
            taux_reussite=taux,
            verdict_banc=ADOPTE if adopte else ECARTE,
        )
        if not adopte:
            rapport["commit_archive"] = commit(
                candidate, rapport["version_candidate"], ECARTE
            )
        elif en_place is not None:
            rapport["commit_archive"] = commit(
                en_place, rapport["version_en_place"], "remplacee"
            )
    rapport["boucle"] = boucle(anciens, rapport, regles)
    return Rejeu(_ecrire_rapport(dossier_rejeux, cible, rapport), rapport)
