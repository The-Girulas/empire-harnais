"""Les contrôles des écrits de crise (K-11) : chacun rend la liste de ses manques.

Un écrit est du Markdown ; une section est le texte sous un titre `## <nom>` exact, jusqu'au
titre `## ` suivant. Les contrôles lisent les réglages `crise.*` ; aucun nom d'instance ici.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable

from empire_harnais import config
from empire_harnais.crise import _temps, horloges

MANIFESTE = "MANIFESTE.txt"
COPIE = "copie-hors-ligne"
_DUREE_TXT = r"[0-9]+(?:s|min|h|j|sem|mois|an|ans)"
_NUMEROTEE = re.compile(r"^\d+\. +\S")
_PUCE = re.compile(r"^- +\S")


# ------------------------------------------------------------------ lecture d'un écrit


def _sections(texte: str) -> dict[str, list[str]]:
    """Chaque section `## nom` et ses lignes ; la première du nom l'emporte."""
    sections: dict[str, list[str]] = {}
    nom: str | None = None
    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            nom = ligne[3:].strip()
            sections.setdefault(nom, [])
        elif nom is not None:
            sections[nom].append(ligne)
        if ligne.startswith("# ") and not ligne.startswith("## "):
            nom = None
    return sections


def _premiere_ligne(texte: str) -> str:
    lignes = texte.splitlines()
    return lignes[0] if lignes else ""


def _plein(lignes: Iterable[str]) -> bool:
    return any(ligne.strip() for ligne in lignes)


def _norme(texte: str) -> str:
    return unicodedata.normalize("NFC", texte).casefold()


def _mots_absents(lignes: Iterable[str], mots: Iterable[str]) -> list[str]:
    corps = _norme("\n".join(lignes))
    return [m for m in mots if _norme(m) not in corps]


def _champ(lignes: Iterable[str], nom: str) -> str | None:
    """La valeur de la première ligne `<nom> : <valeur>`, sans casse, vide comptée absente."""
    motif = re.compile(rf"^{re.escape(nom)} *: *(\S.*?) *$")
    for ligne in lignes:
        m = motif.match(ligne)
        if m:
            return m.group(1)
    return None


def _sections_exigees(
    texte: str, titres: Iterable[str], vides_permises: Iterable[str] = ()
) -> tuple[dict[str, list[str]], list[str]]:
    sections = _sections(texte)
    manques = []
    for t in titres:
        if t not in sections:
            manques.append(f"section « {t} » absente")
        elif t not in vides_permises and not _plein(sections[t]):
            manques.append(f"section « {t} » vide")
    return sections, manques


def _duree(texte: str) -> timedelta | None:
    try:
        return _temps.duree(texte)
    except ValueError:
        return None


def _cle(reglages: dict[str, Any] | None, cle: str, defaut: Any) -> Any:
    valeur = config.valeur(reglages or {}, cle, None)
    return defaut if valeur is None else valeur


# ------------------------------------------------------------------ la liste d'urgence

_HORLOGE = re.compile(r"^- +(\S+) : (.+?) depuis (.+) \((.+)\) *$")
_LIMITE = re.compile(rf"^Heure limite : H\+({_DUREE_TXT}) *$")


def _horloges_de_la_liste(
    lignes: list[str], reglages
) -> tuple[list[str], list[timedelta]]:
    manques: list[str] = []
    jalons_vus: list[timedelta] = []
    valides = 0
    table = horloges.regimes(reglages)
    for ligne in lignes:
        if not ligne.startswith("- "):
            continue
        m = _HORLOGE.match(ligne)
        if not m:
            manques.append(
                f"Horloges : « {ligne} » n'a pas la forme "
                "« - <regime> : <jalons> depuis <événement> (<base légale>) »"
            )
            continue
        regime, jalons = m.group(1), m.group(2).split(", ")
        if regime not in table:
            manques.append(f"Horloges : régime {regime!r} absent de crise.horloges")
        elif jalons != table[regime]:
            manques.append(
                f"Horloges : jalons {', '.join(jalons)} au lieu de {', '.join(table[regime])}"
            )
        else:
            valides += 1
            jalons_vus += [d for d in (_duree(j) for j in jalons) if d is not None]
    if not valides:
        manques.append("Horloges : aucune ligne d'horloge valide")
    return manques, jalons_vus


def _branches(lignes: list[str], limite: timedelta | None) -> list[str]:
    blocs: list[tuple[str, list[str]]] = []
    for ligne in lignes:
        if ligne.startswith("### "):
            blocs.append((ligne[4:].strip(), []))
        elif blocs:
            blocs[-1][1].append(ligne)
    manques: list[str] = []
    if len(blocs) < 2:
        manques.append(
            f"Branches : {len(blocs)} branche(s), au moins deux sont exigées"
        )
    for titre, corps in blocs:
        for champ in ("Déclencheur", "Action préparée"):
            if _champ(corps, champ) is None:
                manques.append(f"Branches : « {titre} » sans {champ} non vide")
        brut = _champ(corps, "Heure limite")
        m = _LIMITE.match(f"Heure limite : {brut}") if brut else None
        if not m:
            manques.append(
                f"Branches : « {titre} » sans « Heure limite : H+<durée> » lisible"
            )
        elif limite is not None and (_duree(m.group(1)) or timedelta(0)) > limite:
            manques.append(
                f"Branches : « {titre} » a une heure limite au-delà du plus long jalon"
            )
    return manques


def verifier_liste_urgence(texte: str, reglages: dict[str, Any] | None) -> list[str]:
    """Les manques d'une liste d'urgence ; vide si elle tient."""
    manques: list[str] = []
    if not re.match(r"^# Liste d'urgence : \S", _premiere_ligne(texte)):
        manques.append("première ligne : « # Liste d'urgence : <titre> » attendue")
    titres = ("Déclencheurs", "Horloges", "Premiers gestes", "Branches",
              "Déclaration d'attente", "Contacts", "Rôles")  # fmt: skip
    sections, absents = _sections_exigees(texte, titres)
    manques += absents
    if "Déclencheurs" in sections and not any(
        _PUCE.match(x) for x in sections["Déclencheurs"]
    ):
        manques.append("Déclencheurs : au moins une ligne « - » est exigée")
    limite = None
    if "Horloges" in sections:
        plus, jalons = _horloges_de_la_liste(sections["Horloges"], reglages)
        manques += plus
        limite = max(jalons) if jalons else None
    if "Premiers gestes" in sections and not any(
        _NUMEROTEE.match(x) for x in sections["Premiers gestes"]
    ):
        manques.append(
            "Premiers gestes : au moins une ligne numérotée « 1. » est exigée"
        )
    if "Branches" in sections:
        manques += _branches(sections["Branches"], limite)
    if "Contacts" in sections and not any(_PUCE.match(x) for x in sections["Contacts"]):
        manques.append("Contacts : au moins une ligne « - » est exigée")
    if "Rôles" in sections:
        roles = sections["Rôles"]
        if _champ(roles, "Décideur") is None:
            manques.append("Rôles : « Décideur : <x> » attendu")
        if (
            _champ(roles, "Chef de cellule") is None
            and _champ(roles, "Cheffe de cellule") is None
        ):
            manques.append(
                "Rôles : « Chef de cellule : <x> » ou « Cheffe de cellule : <x> » attendu"
            )
    return manques


# ------------------------------------------------------------------ la marche manuelle


def verifier_marche_manuelle(texte: str) -> list[str]:
    """Les manques de la marche manuelle ; vide si elle tient."""
    manques: list[str] = []
    if _premiere_ligne(texte) != "# Marche manuelle":
        manques.append("première ligne : « # Marche manuelle » attendue")
    titres = ("Quand l'appliquer", "Sans Hermes", "Contacts hors ligne", "Étapes",
              "Retour à la normale")  # fmt: skip
    sections, absents = _sections_exigees(texte, titres)
    manques += absents
    if "Étapes" in sections:
        etapes = [x for x in sections["Étapes"] if _NUMEROTEE.match(x)]
        if len(etapes) < 3:
            manques.append(
                f"Étapes : {len(etapes)} ligne(s) numérotée(s), au moins trois"
            )
    return manques


# ------------------------------------------------------------------ le scénario d'exercice

_INJECT = re.compile(rf"^- +T\+({_DUREE_TXT}) *: *(\S.*)$")
_LISTE_JOUEE = re.compile(r"liste-urgence-[\w-]+\.md")
_ECHANTILLON = ("déclaration", "redescente", "horloge", "période", "cellule de réflexion",
                "main courante", "mode dégradé")  # fmt: skip
_PREUVES = ("main courante", "tableau de situation", "journal des décisions",
            "retour d'expérience")  # fmt: skip


def _objectifs_du_scenario(lignes: list[str], reglages) -> list[str]:
    bornes = _cle(reglages, "crise.exercice.objectifs", {"min": 3, "max": 4})
    n = len([x for x in lignes if _NUMEROTEE.match(x)])
    if not int(bornes["min"]) <= n <= int(bornes["max"]):
        return [
            f"Objectifs : {n} ligne(s) numérotée(s), de {bornes['min']} à {bornes['max']} exigées"
        ]
    return []


def _roles_du_scenario(lignes: list[str], reglages) -> list[str]:
    manques = []
    if _champ(lignes, "Décideur") is None:
        manques.append("Rôles : « Décideur : <x> » attendu")
    brut = _champ(lignes, "Observateurs")
    maxi = int(_cle(reglages, "crise.exercice.observateurs_passifs_max", 2))
    noms = [n.strip() for n in brut.split(", ")] if brut else []
    if not noms or not all(noms):
        manques.append("Rôles : « Observateurs : <a>, <b> » attendu, un nom au moins")
    elif len(noms) > maxi:
        manques.append(f"Rôles : {len(noms)} observateurs, au plus {maxi}")
    return manques


def _injects_du_scenario(lignes: list[str], duree: timedelta | None) -> list[str]:
    manques: list[str] = []
    vus: list[timedelta] = []
    for ligne in lignes:
        if not ligne.startswith("- "):
            continue
        m = _INJECT.match(ligne)
        if not m:
            manques.append(
                f"Injects : « {ligne} » n'a pas la forme « - T+<durée> : <texte> »"
            )
            continue
        vus.append(_temps.duree(m.group(1)))
    if len(vus) < 3:
        manques.append(f"Injects : {len(vus)} inject(s), au moins trois")
    if any(b <= a for a, b in zip(vus, vus[1:])):
        manques.append("Injects : l'ordre doit être croissant")
    if duree is not None and any(v > duree for v in vus):
        manques.append("Injects : un inject tombe au-delà de la durée de l'exercice")
    return manques


def verifier_scenario(texte: str, reglages: dict[str, Any] | None) -> list[str]:
    """Les manques d'un scénario d'exercice ; vide s'il tient."""
    manques: list[str] = []
    if not re.match(r"^# Exercice : \S", _premiere_ligne(texte)):
        manques.append("première ligne : « # Exercice : <titre> » attendue")
    titres = ("Objectifs", "Durée", "Rôles", "Injects", "Liste d'urgence jouée",
              "Ce que l'exercice éprouve", "Mesures", "Preuves attendues")  # fmt: skip
    sections, absents = _sections_exigees(texte, titres)
    manques += absents
    if "Objectifs" in sections:
        manques += _objectifs_du_scenario(sections["Objectifs"], reglages)
    duree = None
    if "Durée" in sections:
        brut = _champ(sections["Durée"], "Durée")
        duree = _duree(brut) if brut else None
        mini = _temps.duree(_cle(reglages, "crise.exercice.duree_min", "3h"))
        if duree is None:
            manques.append("Durée : « Durée : <durée> » lisible attendue")
        elif duree < mini:
            manques.append(
                f"Durée : {brut}, au moins {_cle(reglages, 'crise.exercice.duree_min', '3h')}"
            )
    if "Rôles" in sections:
        manques += _roles_du_scenario(sections["Rôles"], reglages)
    if "Injects" in sections:
        manques += _injects_du_scenario(sections["Injects"], duree)
    if "Liste d'urgence jouée" in sections and not _LISTE_JOUEE.search(
        "\n".join(sections["Liste d'urgence jouée"])
    ):
        manques.append(
            "Liste d'urgence jouée : un fichier « liste-urgence-<nom>.md » à nommer"
        )
    if "Ce que l'exercice éprouve" in sections:
        manques += [
            f"Ce que l'exercice éprouve : « {m} » absent"
            for m in _mots_absents(sections["Ce que l'exercice éprouve"], _ECHANTILLON)
        ]
    if "Mesures" in sections:
        mesures = [x for x in sections["Mesures"] if re.match(r"^- +.+ : +\S", x)]
        if len(mesures) < 3:
            manques.append(
                f"Mesures : {len(mesures)} mesure(s) « - <mesure> : <seuil> », au moins trois"
            )
    if "Preuves attendues" in sections:
        manques += [
            f"Preuves attendues : « {m} » absent"
            for m in _mots_absents(sections["Preuves attendues"], _PREUVES)
        ]
    return manques


# ------------------------------------------------------------------ le retour d'expérience

_CHANGEMENT = re.compile(
    r"^- +(\d{4}-\d{2}-\d{2}) : +(\S.*) \(responsable : +(\S.*)\) *$"
)


def _delai(lignes: list[str]) -> tuple[str | None, timedelta | None]:
    brut = _champ(lignes, "Délai")
    return brut, (_duree(brut) if brut else None)


def verifier_retex(texte: str, reglages: dict[str, Any] | None) -> list[str]:
    """Les manques d'un retour d'expérience ; vide s'il tient."""
    manques: list[str] = []
    if _premiere_ligne(texte) != "# Retour d'expérience":
        manques.append("première ligne : « # Retour d'expérience » attendue")
    titres = ("À chaud", "À froid", "Sans blâme", "Ce qui a marché", "Ce qui a manqué",
              "Changements datés", "Pièces")  # fmt: skip
    sections, absents = _sections_exigees(
        texte, titres, vides_permises=("À chaud", "À froid")
    )
    manques += absents
    retex = _cle(
        reglages, "crise.retex", {"chaud": {"min": "24h", "max": "72h"}, "froid": "30j"}
    )
    if "À chaud" in sections:
        brut, delai = _delai(sections["À chaud"])
        bas, haut = (
            _temps.duree(retex["chaud"]["min"]),
            _temps.duree(retex["chaud"]["max"]),
        )
        if delai is None:
            manques.append("À chaud : « Délai : <durée> » lisible attendu")
        elif not bas <= delai <= haut:
            manques.append(
                f"À chaud : délai {brut} hors de {retex['chaud']['min']} à {retex['chaud']['max']}"
            )
    if "À froid" in sections:
        brut, delai = _delai(sections["À froid"])
        if delai is None:
            manques.append("À froid : « Délai : <durée> » lisible attendu")
        elif delai > _temps.duree(retex["froid"]):
            manques.append(f"À froid : délai {brut} au-delà de {retex['froid']}")
    if "Changements datés" in sections:
        valides = 0
        for ligne in (x for x in sections["Changements datés"] if x.startswith("- ")):
            m = _CHANGEMENT.match(ligne)
            try:
                if m:
                    date.fromisoformat(m.group(1))
                    valides += 1
                    continue
            except ValueError:
                pass
            manques.append(
                f"Changements datés : « {ligne} » n'a pas la forme "
                "« - AAAA-MM-JJ : <texte> (responsable : <x>) »"
            )
        if not valides and not any(
            x.startswith("- ") for x in sections["Changements datés"]
        ):
            manques.append(
                "Changements datés : au moins une ligne datée avec un responsable"
            )
    if "Pièces" in sections:
        manques += [
            f"Pièces : « {m} » absent"
            for m in _mots_absents(
                sections["Pièces"],
                ("main courante", "tableau de situation", "journal des décisions"),
            )  # fmt: skip
        ]
    return manques


# ------------------------------------------------------------------ le second canal


def verifier_second_canal(texte: str) -> list[str]:
    """Les manques du second canal : une décision et sa source, non vides."""
    lignes = texte.splitlines()
    return [
        f"« {champ} : <x> » attendu, non vide"
        for champ in ("Décision", "Source")
        if _champ(lignes, champ) is None
    ]


# ------------------------------------------------------------------ M/ETHANE et JESIP (V25-1)

TITRES_PREMIER_COMPTE_RENDU = (
    "Incident majeur",
    "Lieu",
    "Type",
    "Dangers",
    "Accès",
    "Victimes",
    "Secours",
)
TITRES_POINT_SITUATION = (
    "Que se passe-t-il",
    "Quels impacts",
    "Quels risques",
    "Que peut-il arriver, et que fait-on",
    "Risques de l'inaction",
)
_TITRE_PCR = re.compile(r"^# Premier compte rendu : (\S.*)$")
_TITRE_POINT = re.compile(r"^# Point de situation : (\S.*)$")


def _ordre_des_titres(texte: str, titres: tuple[str, ...]) -> list[str]:
    """Les titres attendus, dans l'ordre de leur première apparition."""
    vus: list[str] = []
    for ligne in texte.splitlines():
        if ligne.startswith("## "):
            nom = ligne[3:].strip()
            if nom in titres and nom not in vus:
                vus.append(nom)
    return vus


def _manques_d_ordre(texte: str, titres: tuple[str, ...]) -> list[str]:
    vus = _ordre_des_titres(texte, titres)
    attendu = [t for t in titres if t in vus]
    if vus != attendu:
        return [
            f"sections : {', '.join(vus)} au lieu de {', '.join(attendu)}, dans l'ordre"
        ]
    return []


def verifier_premier_compte_rendu(texte: str) -> list[str]:
    """Les manques d'un premier compte rendu M/ETHANE ; vide si l'écrit tient."""
    manques: list[str] = []
    if not _TITRE_PCR.match(_premiere_ligne(texte)):
        manques.append("première ligne : « # Premier compte rendu : <titre> » attendue")
    sections, absents = _sections_exigees(texte, TITRES_PREMIER_COMPTE_RENDU)
    manques += absents
    if "Incident majeur" in sections:
        declare = _champ(sections["Incident majeur"], "Déclaré")
        if declare not in ("oui", "non"):
            manques.append(
                "Incident majeur : la ligne « Déclaré : oui » ou « Déclaré : non » manque"
            )
    manques += _manques_d_ordre(texte, TITRES_PREMIER_COMPTE_RENDU)
    return manques


def verifier_point_situation(texte: str) -> list[str]:
    """Les manques d'un point de situation JESIP ; vide si l'écrit tient."""
    manques: list[str] = []
    lignes = texte.splitlines()
    if not _TITRE_POINT.match(_premiere_ligne(texte)):
        manques.append("première ligne : « # Point de situation : <titre> » attendue")
    entete: list[str] = []
    for ligne in lignes[1:]:
        if ligne.startswith("## "):
            break
        entete.append(ligne)
    for nom in ("État", "Décision attendue"):
        if _champ(entete, nom) is None:
            manques.append(
                f"{nom} : la ligne « {nom} : <x> » manque avant le premier titre"
            )
    echeance = _champ(entete, "Prochaine échéance")
    if echeance is None:
        manques.append(
            "Prochaine échéance : la ligne « Prochaine échéance : <ISO 8601 à fuseau> » manque"
        )
    elif _temps.lire_iso(echeance) is None:
        manques.append(
            f"Prochaine échéance : {echeance!r} n'est pas une heure ISO 8601 à fuseau"
        )
    _, absents = _sections_exigees(texte, TITRES_POINT_SITUATION)
    manques += absents
    manques += _manques_d_ordre(texte, TITRES_POINT_SITUATION)
    return manques


# ------------------------------------------------------------------ la copie hors ligne


def _sha(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def faire_copie(
    sources: Iterable[Path], dossier: Path, *, horloge: Callable[[], datetime]
) -> Path:
    """Copie chaque source sous son nom et écrit `MANIFESTE.txt` (date, puis sha256 par fichier)."""
    sources = [Path(s) for s in sources]
    noms = [s.name for s in sources]
    if len(set(noms)) != len(noms):
        raise ValueError("deux sources portent le même nom : la copie les confondrait")
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    lignes = [f"Date : {_temps.iso(_temps.maintenant(horloge))}"]
    for s in sources:
        shutil.copyfile(s, dossier / s.name)
        lignes.append(f"{_sha(s)}  {s.name}")
    manifeste = dossier / MANIFESTE
    manifeste.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return manifeste


def verifier_copie(
    dossier: Path, sources: Iterable[Path], *, maintenant: datetime
) -> list[str]:
    """Les manques d'une copie : manifeste, date, sources présentes, copie à jour."""
    dossier = Path(dossier)
    manifeste = dossier / MANIFESTE
    if not manifeste.is_file():
        return [f"{MANIFESTE} absent"]
    lignes = manifeste.read_text(encoding="utf-8").splitlines()
    manques: list[str] = []
    date_copie = _temps.lire_iso((_champ(lignes[:1], "Date") or "")) if lignes else None
    if date_copie is None:
        manques.append("date du manifeste illisible")
    elif date_copie > maintenant:
        manques.append("date du manifeste postérieure à maintenant")
    empreintes = {}
    for ligne in lignes[1:]:
        m = re.match(r"^([0-9a-f]{64})  (.+)$", ligne)
        if m:
            empreintes[m.group(2)] = m.group(1)
    for source in map(Path, sources):
        nom = source.name
        if nom not in empreintes or not (dossier / nom).is_file():
            manques.append(f"{nom} : absent de la copie")
        elif not source.is_file():
            manques.append(f"{nom} : source absente")
        elif _sha(source) != empreintes[nom]:
            manques.append(f"{nom} : copie périmée, la source a changé")
        elif _sha(dossier / nom) != empreintes[nom]:
            manques.append(f"{nom} : la copie ne porte pas l'empreinte du manifeste")
    return manques


# ------------------------------------------------------------------ le dossier

_COURRIEL = re.compile(r"\S+@\S+\.\S+")
_TELEPHONE = re.compile(r"(?<!\d)(?:\+\d[\d .]{8,}\d|0\d(?:[ .-]?\d{2}){4})(?!\d)")


def _verifier_contacts(texte: str) -> list[str]:
    manques = []
    if not any(_PUCE.match(x) for x in texte.splitlines()):
        manques.append("au moins une ligne « - » (un rôle, un organisme) est exigée")
    if _COURRIEL.search(texte) or _TELEPHONE.search(texte):
        manques.append(
            "un numéro ou une adresse privée : ils restent sur la copie imprimée"
        )
    return manques


def _lire(chemin: Path) -> tuple[str | None, list[str]]:
    if not chemin.is_file():
        return None, [f"{chemin.name} : fichier absent"]
    return chemin.read_text(encoding="utf-8"), []


def verifier_dossier(
    dossier: Path, reglages: dict[str, Any] | None, *, maintenant: datetime
) -> dict[str, list[str]]:
    """Les manques de chaque écrit du dossier, par nom ; la copie est jugée contre les listes,
    la marche manuelle et les contacts."""
    dossier = Path(dossier)
    rendu: dict[str, list[str]] = {}
    listes = sorted(dossier.glob("liste-urgence-*.md"))
    if not listes:
        rendu["liste-urgence-*.md"] = ["aucune liste d'urgence dans le dossier"]
    for chemin in listes:
        rendu[chemin.name] = verifier_liste_urgence(
            chemin.read_text(encoding="utf-8"), reglages
        )
    controles: list[tuple[str, Callable[[str], list[str]]]] = [
        ("marche-manuelle.md", verifier_marche_manuelle),
        ("scenario-exercice.md", lambda t: verifier_scenario(t, reglages)),
        ("grille-retex.md", lambda t: verifier_retex(t, reglages)),
        ("second-canal.md", verifier_second_canal),
        ("contacts.md", _verifier_contacts),
    ]
    textes: dict[str, str] = {}
    for nom, controle in controles:
        texte, absent = _lire(dossier / nom)
        if texte is None:
            rendu[nom] = absent
        else:
            textes[nom] = texte
            rendu[nom] = controle(texte)
    scenario = textes.get("scenario-exercice.md")
    if scenario:
        jouee = _LISTE_JOUEE.search(
            "\n".join(_sections(scenario).get("Liste d'urgence jouée", []))
        )
        if jouee and not (dossier / jouee.group(0)).is_file():
            rendu["scenario-exercice.md"].append(
                f"la liste jouée {jouee.group(0)} n'existe pas dans le dossier"
            )
    if not (dossier / COPIE).is_dir():
        rendu[COPIE] = [f"{COPIE}/ : dossier absent"]
    else:
        sources = [*listes, dossier / "marche-manuelle.md", dossier / "contacts.md"]
        rendu[COPIE] = verifier_copie(dossier / COPIE, sources, maintenant=maintenant)
    return rendu
