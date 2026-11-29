"""Le skill `patron` : génération déterministe, empreinte, comparaison, écriture sûre.

Le contenu ne dépend que de contrats.yaml et de defauts.yaml (jamais des réglages de
l'utilisateur) : deux générations, ou deux profils, donnent le même skill.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path

from ..carnet.gabarit import texte as gabarit_carnet
from . import annexes, contrats, pages
from .documents import ErreurDocument, extraire_frontmatter
from .reglages import defauts

nom_fichier = pages.nom_fichier

# La doctrine de recherche versée au skill, lue à la demande : un texte du module, tiré des
# documents de mission, sans nom propre ni renvoi hors du dépôt (patron/doctrine/).
DOCTRINE = ("decision-cadre-et-options.md", "decision-pieges-et-mythes.md")


def lire_doctrine(nom: str) -> str:
    return (Path(__file__).resolve().parent / "doctrine" / nom).read_text(
        encoding="utf-8"
    )


class ErreurSkill(ValueError):
    """La génération ou l'écriture du skill est refusée."""


def rendre() -> dict[str, str]:
    """Les fichiers du skill, chemin relatif vers texte, dans un ordre fixe."""
    problemes = contrats.incoherences({})
    if problemes:
        raise ErreurSkill("contrats incohérents : " + " ; ".join(problemes))
    d = defauts()
    fichiers = {"SKILL.md": pages.skill_md(d)}
    for e in contrats.charger()["etapes"]:
        nom = nom_fichier(e)
        fichiers[f"references/{nom}.md"] = pages.reference_etape(e, d)
        fichiers[f"templates/{nom}.yaml"] = annexes.gabarit_etape(e, d)
    fichiers["references/portes.md"] = annexes.reference_portes(d)
    fichiers["references/niveaux.md"] = annexes.reference_niveaux(d)
    fichiers["references/outils.md"] = annexes.reference_outils(d)
    fichiers["references/carte-brouillard.md"] = annexes.reference_carte(d)
    fichiers["templates/carte-brouillard.yaml"] = annexes.gabarit_carte(d)
    fichiers["templates/carnet-de-marche.yaml"] = gabarit_carnet()
    fichiers["templates/brief-soldat.yaml"] = annexes.gabarit_brief()
    for nom in DOCTRINE:
        fichiers[f"references/{nom}"] = lire_doctrine(nom)
    return fichiers


def empreinte(fichiers: dict[str, str]) -> str:
    """SHA-256 de l'ensemble : chemins triés, chacun suivi de ses octets."""
    h = hashlib.sha256()
    for chemin in sorted(fichiers):
        h.update(
            chemin.encode("utf-8") + b"\0" + fichiers[chemin].encode("utf-8") + b"\0"
        )
    return h.hexdigest()


def lire_dossier(dossier: str | os.PathLike) -> dict[str, str]:
    racine = Path(dossier).expanduser()
    return {
        f.relative_to(racine).as_posix(): f.read_text(encoding="utf-8")
        for f in sorted(racine.rglob("*"))
        if f.is_file()
    }


def empreinte_dossier(dossier: str | os.PathLike) -> str:
    return empreinte(lire_dossier(dossier))


JETON_APPEL = "{{appel}}"


def conforme(attendu: str, present: str) -> bool:
    """Le texte présent est celui de la génération. Le jeton `{{appel}}` de la génération tient
    la place du titre que le rendu par profil met à sa place : un titre d'une ligne, non vide.
    Tout autre écart, un mot changé hors du jeton compris, rend faux (H4-2)."""
    if present == attendu:
        return True
    if JETON_APPEL not in attendu:
        return False
    morceaux = (re.escape(m) for m in attendu.split(JETON_APPEL))
    return re.fullmatch("[^\n]+".join(morceaux), present) is not None


def comparer(dossier: str | os.PathLike) -> list[str]:
    """Les écarts entre un dossier installé et la génération ; vide s'il est identique, ou
    s'il n'en diffère que par le titre rendu à la place de `{{appel}}`."""
    attendus = rendre()
    racine = Path(dossier).expanduser()
    presents = lire_dossier(racine) if racine.is_dir() else {}
    ecarts = [
        f"différent : {c}"
        for c in attendus
        if c in presents and not conforme(attendus[c], presents[c])
    ]
    ecarts += [f"absent : {c}" for c in attendus if c not in presents]
    return ecarts + [f"en trop : {c}" for c in presents if c not in attendus]


def _est_skill_patron(dossier: Path) -> bool:
    try:
        entete = extraire_frontmatter(
            (dossier / "SKILL.md").read_text(encoding="utf-8")
        )
    except (OSError, ErreurDocument):
        return False
    return bool(entete) and entete.get("name") == "patron"


def ecrire(
    dossier: str | os.PathLike, hermes: str | os.PathLike = "~/.hermes"
) -> dict[str, str]:
    """Écrit le skill dans `dossier`, qui en sort identique à la génération.

    Refusé sous la racine Hermes (l'installation dans un profil est un geste du pilote),
    et dans un dossier non vide qui n'est pas déjà un skill patron.
    """
    # resolve() suit les liens symboliques : un lien vers la racine Hermes ne la contourne pas.
    cible = Path(dossier).expanduser().resolve()
    racine = Path(hermes).expanduser().resolve()
    if cible == racine or racine in cible.parents:
        raise ErreurSkill(
            f"écriture refusée sous {racine} : l'installation est un geste du pilote"
        )
    if cible.exists() and any(cible.iterdir()) and not _est_skill_patron(cible):
        raise ErreurSkill(f"{cible} n'est pas un skill patron : rien n'est écrit")
    fichiers = rendre()
    cible.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cible.parent) as tmp:
        neuf = Path(tmp) / "patron"
        for chemin, texte in fichiers.items():
            (neuf / chemin).parent.mkdir(parents=True, exist_ok=True)
            (neuf / chemin).write_text(texte, encoding="utf-8")
        if cible.exists():
            shutil.rmtree(cible)
        neuf.rename(cible)
    return fichiers
