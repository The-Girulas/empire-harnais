"""Les réglages de la Poste, sous `generaux.<général>` d'empire.yaml (C13-1, PI-5).

Ce module est le lecteur de ces clés : chacune est nommée ici en littéral, avec son défaut, qui
est aussi celui du schéma (`$defs/general`) et de l'exemple. Les valeurs propres à l'instance
(ses boîtes, ses expéditeurs) vivent dans son fichier, jamais dans le code.

- `boites` : les boîtes lues, et elles seules ; chaque boîte nomme ses deux clés, des noms de
  variables du `.env` du profil, jamais des valeurs ;
- `expediteurs` : un motif (domaine ou adresse) et le général qui reçoit la carte ;
- `rattrapage` : la fenêtre d'une première lecture d'un dossier et du compte rendu ;
- `plafond_passage` : les mails traités au plus par dossier et par passage de la relève ;
- `reveils_max` : les présentations au plus d'un mail à la Poste avant son abandon ;
- `alerte_echeance` : le délai d'alerte, écrit dans le réveil ;
- `texte_entier_max` : les signes au plus d'un texte entier, dans la carte et le réveil ;
- `compte_rendu` : les heures des comptes rendus, une routine par heure ;
- `intervalle_releve` : l'intervalle de la routine de la relève.

Un profil d'essai (`<nom><profils.suffixe_essai>`) lit les clés de `generaux.<nom>`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, NoReturn

from empire_harnais import config
from empire_harnais.config import Erreur, ReglagesInvalides

CLE_BOITES = "boites"
CLE_EXPEDITEURS = "expediteurs"
CLE_RATTRAPAGE = "rattrapage"
CLE_PLAFOND = "plafond_passage"
CLE_REVEILS = "reveils_max"
CLE_ALERTE = "alerte_echeance"
CLE_TEXTE = "texte_entier_max"
CLE_COMPTE_RENDU = "compte_rendu"
CLE_INTERVALLE = "intervalle_releve"
CLE_SUFFIXE = "profils.suffixe_essai"
CLE_PRODUCTION = "boards.production"
CLE_CAMPAGNE = "boards.campagne"

DEFAUTS: dict[str, Any] = {
    CLE_BOITES: [],
    CLE_EXPEDITEURS: [],
    CLE_RATTRAPAGE: "48h",
    CLE_PLAFOND: 300,
    CLE_REVEILS: 2,
    CLE_ALERTE: "48h",
    CLE_TEXTE: 2000,
    CLE_COMPTE_RENDU: ["08:30", "17:30"],
    CLE_INTERVALLE: "5min",
}
PORT_IMAP = 993

# Les unités du $defs `duree` du schéma (empire.schema.json).
UNITES = {
    "s": 1, "min": 60, "h": 3600, "j": 86400, "sem": 7 * 86400,
    "mois": 30 * 86400, "an": 365 * 86400, "ans": 365 * 86400,
}  # fmt: skip
DUREE = re.compile(r"([0-9]+)(s|min|h|j|sem|mois|an|ans)")
HEURE = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")
NOM_PROFIL = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
NOM_VARIABLE = re.compile(r"[A-Z][A-Z0-9_]*")
CHAMPS_BOITE = frozenset(
    {"nom", "hote", "port", "cle_utilisateur", "cle_mot_de_passe", "dossiers_exclus"}
)


@dataclass(frozen=True)
class Boite:
    nom: str
    hote: str
    port: int
    cle_utilisateur: str
    cle_mot_de_passe: str
    dossiers_exclus: tuple[str, ...]

    def cles(self) -> tuple[str, str]:
        return self.cle_utilisateur, self.cle_mot_de_passe


@dataclass(frozen=True)
class Expediteur:
    motif: str
    general: str


@dataclass(frozen=True)
class ReglagesPoste:
    general: str
    boites: tuple[Boite, ...]
    expediteurs: tuple[Expediteur, ...]
    rattrapage_s: int
    plafond_passage: int
    reveils_max: int
    alerte_echeance: str
    texte_entier_max: int
    compte_rendu: tuple[str, ...]


def refuser(cle: str, valeur: Any, attendu: str) -> NoReturn:
    raise ReglagesInvalides([Erreur(cle, valeur, attendu)])


def pointee(general: str, cle: str) -> str:
    return f"generaux.{general}.{cle}"


def valeur(reglages: dict[str, Any], general: str, cle: str) -> Any:
    """La valeur de `generaux.<general>.<cle>`, son défaut si elle manque."""
    table = config.valeur(reglages, f"generaux.{general}", None)
    if not isinstance(table, dict) or cle not in table:
        return DEFAUTS[cle]
    return table[cle]


def duree_s(cle: str, brut: Any) -> int:
    """« 48h » vaut 172800 secondes ; refusé hors de la forme du schéma."""
    forme = DUREE.fullmatch(brut) if isinstance(brut, str) else None
    if forme is None:
        refuser(cle, brut, "une durée : un nombre et une unité (s, min, h, j, sem)")
    return int(forme.group(1)) * UNITES[forme.group(2)]


def _entier(cle: str, brut: Any) -> int:
    if isinstance(brut, bool) or not isinstance(brut, int) or brut < 1:
        refuser(cle, brut, "un entier, au moins 1")
    return brut


def _texte(cle: str, brut: Any, forme: re.Pattern[str], attendu: str) -> str:
    if not isinstance(brut, str) or not forme.fullmatch(brut):
        refuser(cle, brut, attendu)
    return brut


def _boite(cle: str, brut: Any) -> Boite:
    if not isinstance(brut, dict):
        refuser(cle, brut, "une table {nom, hote, port, cle_utilisateur, ...}")
    hors = sorted(set(map(str, brut)) - CHAMPS_BOITE)
    if hors:
        refuser(cle, hors, "seuls les champs " + ", ".join(sorted(CHAMPS_BOITE)))
    nom = _texte(f"{cle}.nom", brut.get("nom"), NOM_PROFIL, "un nom en minuscules")
    hote = brut.get("hote")
    if not isinstance(hote, str) or not hote.strip():
        refuser(f"{cle}.hote", hote, "un nom d'hôte")
    port = brut.get("port", PORT_IMAP)
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        refuser(f"{cle}.port", port, "un port, de 1 à 65535")
    variable = "un nom de variable (lettres capitales, chiffres, _)"
    cles = [
        _texte(f"{cle}.{c}", brut.get(c), NOM_VARIABLE, variable)
        for c in ("cle_utilisateur", "cle_mot_de_passe")
    ]
    exclus = brut.get("dossiers_exclus", [])
    if not isinstance(exclus, list) or not all(isinstance(d, str) for d in exclus):
        refuser(f"{cle}.dossiers_exclus", exclus, "une liste de noms de dossiers")
    return Boite(nom, hote.strip(), port, cles[0], cles[1], tuple(exclus))


def _boites(general: str, brut: Any) -> tuple[Boite, ...]:
    cle = pointee(general, CLE_BOITES)
    if not isinstance(brut, list):
        refuser(cle, brut, "une liste de boîtes")
    boites = tuple(_boite(f"{cle}[{i}]", b) for i, b in enumerate(brut))
    noms = [b.nom for b in boites]
    if len(set(noms)) != len(noms):
        refuser(cle, noms, "des boîtes aux noms distincts")
    return boites


def _expediteurs(general: str, brut: Any) -> tuple[Expediteur, ...]:
    cle = pointee(general, CLE_EXPEDITEURS)
    if not isinstance(brut, list):
        refuser(cle, brut, "une liste de {motif, general}")
    sortie = []
    for i, e in enumerate(brut):
        ici = f"{cle}[{i}]"
        if not isinstance(e, dict) or set(map(str, e)) != {"motif", "general"}:
            refuser(ici, e, "une table {motif, general}")
        motif = e["motif"]
        if not isinstance(motif, str) or not motif.strip() or " " in motif.strip():
            refuser(f"{ici}.motif", motif, "un domaine ou une adresse")
        nom = _texte(f"{ici}.general", e["general"], NOM_PROFIL, "un nom de profil")
        sortie.append(Expediteur(motif.strip().casefold(), nom))
    return tuple(sortie)


def heures(general: str, brut: Any) -> tuple[str, ...]:
    """Les heures `HH:MM` de `compte_rendu`, sans doublon."""
    cle = pointee(general, CLE_COMPTE_RENDU)
    if not isinstance(brut, list):
        refuser(cle, brut, "une liste d'heures HH:MM")
    attendu = "une heure HH:MM, de 00:00 à 23:59"
    vues = tuple(_texte(cle, h, HEURE, attendu) for h in brut)
    if len(set(vues)) != len(vues):
        refuser(cle, list(vues), "des heures sans doublon")
    return vues


def compte_rendu(reglages: dict[str, Any], general: str) -> tuple[str, ...]:
    """`generaux.<general>.compte_rendu`, son défaut s'il manque."""
    return heures(general, valeur(reglages, general, CLE_COMPTE_RENDU))


def lire(reglages: dict[str, Any], general: str) -> ReglagesPoste:
    """Les clés de `generaux.<general>`, chacune lue et jugée ; ReglagesInvalides sinon."""

    def v(cle: str) -> Any:
        return valeur(reglages, general, cle)

    alerte = v(CLE_ALERTE)
    duree_s(pointee(general, CLE_ALERTE), alerte)
    return ReglagesPoste(
        general=general,
        boites=_boites(general, v(CLE_BOITES)),
        expediteurs=_expediteurs(general, v(CLE_EXPEDITEURS)),
        rattrapage_s=duree_s(pointee(general, CLE_RATTRAPAGE), v(CLE_RATTRAPAGE)),
        plafond_passage=_entier(pointee(general, CLE_PLAFOND), v(CLE_PLAFOND)),
        reveils_max=_entier(pointee(general, CLE_REVEILS), v(CLE_REVEILS)),
        alerte_echeance=alerte,
        texte_entier_max=_entier(pointee(general, CLE_TEXTE), v(CLE_TEXTE)),
        compte_rendu=heures(general, v(CLE_COMPTE_RENDU)),
    )


# ---------------------------------------------------------------- le profil et ses cartes


def suffixe_essai(reglages: dict[str, Any]) -> str:
    brut = config.valeur(reglages, CLE_SUFFIXE, config.du_socle(CLE_SUFFIXE))
    return str(brut or "")


def general_du_profil(reglages: dict[str, Any], profil: str) -> tuple[str, bool]:
    """(nom des clés, foyer d'essai) : `poste-essai` lit `generaux.poste`."""
    suffixe = suffixe_essai(reglages)
    if suffixe and profil.endswith(suffixe) and len(profil) > len(suffixe):
        return profil[: -len(suffixe)], True
    return profil, False


def board(reglages: dict[str, Any], essai: bool) -> str:
    """Le board des cartes : `boards.campagne` sur un foyer d'essai, sinon le premier de
    `boards.production`."""
    if essai:
        nom = config.valeur(reglages, CLE_CAMPAGNE, None)
        if not isinstance(nom, str) or not nom:
            refuser(CLE_CAMPAGNE, nom, "le board des cartes d'un foyer d'essai")
        return nom
    production = config.valeur(
        reglages, CLE_PRODUCTION, config.du_socle(CLE_PRODUCTION)
    )
    if not isinstance(production, list) or not production:
        refuser(CLE_PRODUCTION, production, "au moins un board de production")
    return str(production[0])


def assigne(reglages: dict[str, Any], general: str, essai: bool) -> str:
    """Le profil assigné : le général, ou son profil d'essai sur un foyer d'essai."""
    return f"{general}{suffixe_essai(reglages)}" if essai else general
