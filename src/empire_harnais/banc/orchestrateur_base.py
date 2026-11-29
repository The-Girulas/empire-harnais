"""Le socle du banc de l'orchestrateur : constantes, cas de classement et leur forme (V2-8, V28-1, V28-2).

Un cas du banc de l'orchestrateur est un fichier `banc-orchestrateur-NNN.md` au format des cas du
banc (banc/cas.py) : un en-tête YAML, puis les sections Demande, Pièces et Critère de réussite.
L'en-tête porte un `attendu` : la fiche de classement que doit rendre l'étape 1 du patron. Les
cinq cas de référence vivent dans le harnais (`cas_orchestrateur/`) ; ceux que l'instance fige
(`orchestrateur.figer`) vivent dans son propre dossier, jamais dans le harnais.

Un manque nomme le fichier et la nature, jamais la valeur fautive. Rien n'est lancé.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.playbooks.forme import IDENT, NIVEAUX

from . import cas as cs

ARME = "orchestrateur"
ATTENDU = (
    "terrain", "niveau", "urgence", "forme", "porte_monarque", "intensite_controle",
    "proprietaire", "contributeurs", "playbook",
)  # fmt: skip
CHAMPS_DEFAUT = (
    "terrain", "niveau", "urgence", "playbook", "proprietaire", "porte_monarque",
    "intensite_controle",
)  # fmt: skip
FORMES_DEFAUT = ("parallele", "sequentiel", "essais_paralleles", "lots_paralleles")
ESSAIS_DEFAUT = 3
TERRAINS_DEFAUT = ("clair", "complique", "complexe", "chaotique")
SECTIONS = ("Demande", "Pièces", "Critère de réussite")
ROLE_ORCHESTRATEUR = "@orchestrateur"
SANS_PLAYBOOK = "aucun"
NOM_CAS = re.compile(rf"banc-{ARME}-[0-9]{{3}}")
# Les clés d'attendu qui ne peuvent pas être nulles.
NON_NULLES = ("proprietaire", "playbook")


@dataclass(frozen=True)
class CasClassement:
    ident: str
    origine: str  # `reference` ou `instance`
    attendu: dict[str, Any]
    chemin: Path = field(repr=False)


def racine_du_harnais() -> Path | None:
    """La racine du dépôt du harnais, lue par `config.racine_du_depot` (HP-2) ; None quand le
    paquet n'est pas installé depuis un dossier (une roue) : poser alors `playbooks.source`."""
    return config.racine_du_depot()


def dossier_des_cas_de_reference() -> Path:
    return Path(__file__).resolve().parent / "cas_orchestrateur"


def dossier_playbooks_du_harnais(reglages: dict[str, Any]) -> Path | None:
    source = config.valeur(reglages, "playbooks.source", None)
    if source:
        return Path(source).expanduser()
    racine = racine_du_harnais()
    return racine / "playbooks" if racine is not None else None


def dossier_de_l_instance(reglages: dict[str, Any]) -> Path:
    choisi = config.valeur(reglages, "banc.orchestrateur.dossier_instance", None)
    if choisi:
        return Path(choisi).expanduser()
    return _maison(reglages) / "cas"


def dossier_des_rejeux(reglages: dict[str, Any]) -> Path:
    choisi = config.valeur(reglages, "banc.orchestrateur.rejeux", None)
    if choisi:
        return Path(choisi).expanduser()
    return _maison(reglages) / "rejeux"


def _maison(reglages: dict[str, Any]) -> Path:
    empire = config.valeur(reglages, "chemins.empire", "~/empire/Bibliotheque")
    return Path(str(empire)).expanduser() / "Banc" / "visible" / ARME


def entier_au_moins(valeur: Any, nom: str, minimum: int) -> int:
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < minimum:
        raise ValueError(f"{nom} : un entier au moins égal à {minimum} est attendu")
    return valeur


def role_orchestrateur(reglages: dict[str, Any]) -> str:
    # N01 : le nom de l'orchestrateur se lit par sa clé, son défaut au socle.
    socle = str(config.du_socle("profils.orchestrateur"))
    valeur = config.valeur(reglages, "profils.orchestrateur", socle)
    return str(valeur).strip() if isinstance(valeur, str) and valeur.strip() else socle


def generaux_connus(reglages: dict[str, Any]) -> frozenset[str]:
    """Les clés de `generaux` si la table est posée et non vide, sinon les dossiers de profils du
    harnais ; jamais `default` ni les profils des deux rôles."""
    table = config.valeur(reglages, "generaux", None)
    if isinstance(table, dict) and table:
        noms = {str(k) for k in table}
    else:
        racine = racine_du_harnais()
        profils = racine / "profils" if racine is not None else None
        noms = (
            {d.name for d in profils.iterdir() if d.is_dir()}
            if profils is not None and profils.is_dir()
            else set()
        )
    roles = {
        "default",
        "controleur",
        role_orchestrateur(reglages),
        str(config.valeur(reglages, "profils.controleur", "controleur")),
    }
    return frozenset(noms - roles)


def _bool(valeur: Any) -> bool:
    return isinstance(valeur, bool)


def _liste_de_noms(valeur: Any, connus: frozenset[str]) -> bool:
    return isinstance(valeur, list) and all(
        isinstance(n, str) and (n in connus or n == ROLE_ORCHESTRATEUR) for n in valeur
    )


def natures_de_l_attendu(attendu: Any, reglages: dict[str, Any]) -> list[str]:
    """Les manques d'un `attendu`, sans une seule valeur."""
    if not isinstance(attendu, dict):
        return ["attendu absent ou qui n'est pas une table"]
    natures = [
        f"clé d'attendu absente : {cle}" for cle in ATTENDU if cle not in attendu
    ]
    if natures:
        return natures
    terrains = config.valeur(reglages, "patron.classement.terrains", TERRAINS_DEFAUT)
    formes = config.valeur(reglages, "banc.orchestrateur.formes", FORMES_DEFAUT)
    connus = generaux_connus(reglages)
    verifs = (
        (
            "terrain hors des terrains du classement",
            attendu["terrain"] in (None, *terrains),
        ),
        ("niveau hors des quatre niveaux", attendu["niveau"] in (None, *NIVEAUX)),
        (
            "forme hors de banc.orchestrateur.formes",
            attendu["forme"] in (None, *formes),
        ),
        (
            "urgence qui n'est pas un booléen",
            attendu["urgence"] is None or _bool(attendu["urgence"]),
        ),
        (
            "porte_monarque qui n'est pas un booléen",
            attendu["porte_monarque"] is None or _bool(attendu["porte_monarque"]),
        ),
        (
            "intensite_controle hors de 0 à 3",
            _intensite_valide(attendu["intensite_controle"]),
        ),
        (
            "proprietaire inconnu",
            attendu["proprietaire"] == ROLE_ORCHESTRATEUR
            or (
                isinstance(attendu["proprietaire"], str)
                and attendu["proprietaire"] in connus
            ),
        ),
        (
            "contributeur inconnu",
            attendu["contributeurs"] is None
            or _liste_de_noms(attendu["contributeurs"], connus),
        ),
        ("playbook inconnu", _playbook_connu(attendu["playbook"], reglages)),
    )
    return [nature for nature, juste in verifs if not juste]


def _intensite_valide(valeur: Any) -> bool:
    return valeur is None or (
        isinstance(valeur, int) and not isinstance(valeur, bool) and 0 <= valeur <= 3
    )


def _playbook_connu(valeur: Any, reglages: dict[str, Any]) -> bool:
    if valeur == SANS_PLAYBOOK:
        return True
    if not (isinstance(valeur, str) and IDENT.match(valeur)):
        return False
    dossier = dossier_playbooks_du_harnais(reglages)
    return dossier is not None and (dossier / f"{valeur}.yaml").is_file()


def natures_du_cas(chemin: Path, texte: str, reglages: dict[str, Any]) -> list[str]:
    entete, sections = cs.lire(texte)
    if entete is None:
        return ["en-tête absent ou illisible"]
    natures = []
    if entete.get("cas") != chemin.stem:
        natures.append("cas différent du nom du fichier")
    if not NOM_CAS.fullmatch(chemin.stem):
        natures.append(f"nom hors de la forme banc-{ARME}-NNN")
    natures += natures_de_l_attendu(entete.get("attendu"), reglages)
    natures += [
        f"section « {s} » absente ou vide"
        for s in SECTIONS
        if not "\n".join(sections.get(s, [])).strip()
    ]
    return natures


def _lire_dossier(
    dossier: Path, origine: str, reglages: dict[str, Any], vus: dict[str, Path]
) -> list[CasClassement]:
    rendus = []
    if not dossier.is_dir():
        return rendus
    for chemin in sorted(dossier.glob("*.md")):
        try:
            texte = chemin.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise cs.BancHorsForme(f"{chemin.name} : fichier illisible") from exc
        natures = natures_du_cas(chemin, texte, reglages)
        if chemin.stem in vus:
            natures.append("identifiant en double entre les deux dossiers")
        if natures:
            raise cs.BancHorsForme(f"{chemin.name} : {' ; '.join(natures)}")
        vus[chemin.stem] = chemin
        entete, _ = cs.lire(texte)
        attendu = dict(entete["attendu"])
        attendu["contributeurs"] = list(attendu.get("contributeurs") or [])
        rendus.append(CasClassement(chemin.stem, origine, attendu, chemin))
    return rendus


def charger_cas(reglages: dict[str, Any]) -> tuple[CasClassement, ...]:
    """Les cas du harnais (origine `reference`) puis ceux de l'instance s'il existe (origine
    `instance`), triés par identifiant. Un cas hors forme lève `cas.BancHorsForme`."""
    vus: dict[str, Path] = {}
    cas = _lire_dossier(dossier_des_cas_de_reference(), "reference", reglages, vus)
    cas += _lire_dossier(dossier_de_l_instance(reglages), "instance", reglages, vus)
    return tuple(sorted(cas, key=lambda c: c.ident))
