"""La table des classes d'action et de leurs approbateurs (EX-089), lue dans les réglages.

Les classes du module (`irreversible.classes`) et celles de l'instance
(`irreversible.classes_instance`, qui remplacent une classe du module du même nom). Un outil
tombe dans la classe qui le nomme exactement ; sinon dans celle dont le motif fnmatch le plus
long le reconnaît ; à égalité, l'approbateur le plus strict l'emporte. Un outil qu'aucune
classe ne reconnaît n'est pas jugé, tant que l'instance a déclaré sa table.

Une instance qui n'a pas déclaré `classes_instance` (null, la valeur du module) a une table
inconnue : les outils de ses plugins ne sont nommés nulle part. La porte se ferme alors
(`manque`) : seuls passent les outils des classes du module et ceux de
`irreversible.outils_surs` (`est_sur`).

L'exception d'un profil (C1 : les dépôts et envois du Chasseur) se lit dans
`generaux.<profil>.actions_sans_porte`, et ses plafonds dans `generaux.<profil>.plafonds_jour`.

Deux ajouts de B5b :
- `lecture` : les arguments qui font d'un appel une lecture, hors de la classe (cronjob_manage
  avec action list). Chaque argument nommé doit avoir l'une de ses valeurs exactes (None :
  argument absent) ; une valeur d'une autre forme laisse l'appel dans la classe.
- `scripts` : les scripts ou modules qui font l'acte de la classe hors de son outil
  (deposit_app). Un appel d'un lanceur (`irreversible.lanceurs`) dont les arguments les nomment
  (le nom entier, entre deux caractères qui ne sont ni lettre, ni chiffre, ni `_`, sans tenir
  à la casse ni à la normalisation : le texte ne dit pas sur quel volume vit le script, et le
  doute replie, `chemins.cle` du socle ; sur le Mac, DEPOSIT_APP.PY est deposit_app.py) est jugé
  comme cette classe. Limite : la recherche porte sur le texte des arguments, comme celle des
  sources du go (sources.py) ; un nom bâti morceau par morceau, encodé ou lu d'un fichier lui
  échappe. La seconde barrière, sur le terminal seulement, est un motif `approvals.deny`
  proposé au pilote ([source privée]).
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.irreversible.sources import textes

STRICTESSE = {"aucun": 0, "natif": 1, "monarque": 2}


@dataclass(frozen=True)
class Classe:
    nom: str
    nature: str
    approbateur: str
    outils: tuple[str, ...] = ()
    motifs: tuple[str, ...] = ()
    plafonds: tuple[str, ...] = ()
    description: str = ""
    lecture: tuple[tuple[str, tuple[str | None, ...]], ...] = ()
    scripts: tuple[str, ...] = ()

    @classmethod
    def depuis(cls, brut: dict[str, Any]) -> Classe:
        lecture = brut.get("lecture") or ()
        return cls(
            nom=str(brut["nom"]),
            nature=str(brut["nature"]),
            approbateur=str(brut["approbateur"]),
            outils=tuple(str(x) for x in brut.get("outils") or ()),
            motifs=tuple(str(x) for x in brut.get("motifs") or ()),
            plafonds=tuple(str(x) for x in brut.get("plafonds") or ()),
            description=str(brut.get("description") or ""),
            lecture=tuple(
                (
                    str(c["argument"]),
                    tuple(
                        None if v is None else str(v) for v in c.get("valeurs") or ()
                    ),
                )
                for c in lecture
            ),
            scripts=tuple(str(x) for x in brut.get("scripts") or ()),
        )

    def est_lecture(self, args: Any) -> bool:
        """Vrai si chaque argument de `lecture` a l'une de ses valeurs exactes dans `args`."""
        if not self.lecture:
            return False
        args = args if isinstance(args, dict) else {}
        for cle, valeurs in self.lecture:
            valeur = args.get(cle)
            if not (valeur is None or isinstance(valeur, str)) or valeur not in valeurs:
                return False
        return True

    def script_nomme(self, texte: str) -> str | None:
        """Le premier script de la classe que ce texte nomme, ou None."""
        plie = _plier(texte)
        return next((s for s in self.scripts if _motif_script(s).search(plie)), None)

    @property
    def strictesse(self) -> int:
        return STRICTESSE.get(self.approbateur, max(STRICTESSE.values()))

    def en_dict(self) -> dict[str, Any]:
        return {
            "nom": self.nom,
            "nature": self.nature,
            "approbateur": self.approbateur,
            "outils": list(self.outils),
            "motifs": list(self.motifs),
            "plafonds": list(self.plafonds),
            "description": self.description,
            "lecture": [
                {"argument": cle, "valeurs": list(valeurs)}
                for cle, valeurs in self.lecture
            ],
            "scripts": list(self.scripts),
        }


def _plier(texte: str) -> str:
    """Le texte lu comme un volume de règle inconnue, du côté du refus : casse et
    normalisation repliées (le volume du script n'est pas connu ; sur le Mac, APFS les
    confond, mesuré par V2)."""
    return chemins.cle(texte, chemins.INCONNUE, si_doute=True)


def _motif_script(nom: str) -> re.Pattern[str]:
    """Le nom entier, replié comme le texte (`_plier`) : ni précédé ni suivi d'une lettre, d'un
    chiffre ou d'un `_`. Les motifs approvals.deny de Hermes ignorent la casse de même
    (tools/approval_floors.py:37-41)."""
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(_plier(nom))}(?![A-Za-z0-9_])")


def _doublons(noms: list[str]) -> list[str]:
    vus: set[str] = set()
    return sorted({n for n in noms if n in vus or vus.add(n)})


@dataclass(frozen=True)
class Table:
    classes: tuple[Classe, ...]
    generaux: dict[str, Any]
    doublons: tuple[str, ...] = ()
    instance_declaree: bool = True
    surs: tuple[str, ...] = ()
    lanceurs: tuple[str, ...] = ()

    @classmethod
    def depuis_reglages(cls, reglages: dict[str, Any]) -> Table:
        module = list(config.valeur(reglages, "irreversible.classes", []) or [])
        brute = config.valeur(reglages, "irreversible.classes_instance", None)
        instance = list(brute or [])
        doublons = _doublons([str(c.get("nom")) for c in module]) + _doublons(
            [str(c.get("nom")) for c in instance]
        )
        par_nom: dict[str, Classe] = {}
        for brut in module + instance:  # l'instance, lue après, remplace le module
            classe = Classe.depuis(brut)
            par_nom[classe.nom] = classe
        generaux = config.valeur(reglages, "generaux", {}) or {}
        surs = tuple(
            str(m)
            for m in config.valeur(reglages, "irreversible.outils_surs", []) or ()
        )
        lanceurs = config.valeur(reglages, "irreversible.lanceurs", []) or ()
        return cls(
            tuple(par_nom.values()),
            dict(generaux),
            tuple(doublons),
            instance_declaree=brute is not None,
            surs=surs,
            lanceurs=tuple(str(x) for x in lanceurs),
        )

    def manque(self) -> str | None:
        """Pourquoi la table de l'instance est inconnue, ou None si elle est déclarée."""
        return (
            None
            if self.instance_declaree
            else "irreversible.classes_instance non déclarée"
        )

    def est_sur(self, outil: str) -> bool:
        """Vrai si l'outil passe quand la table de l'instance est inconnue (outils_surs)."""
        return any(fnmatch.fnmatchcase(outil, motif) for motif in self.surs)

    def par_nom(self, nom: str) -> Classe | None:
        return next((c for c in self.classes if c.nom == nom), None)

    def scripts_nommes(self, outil: str, args: Any) -> list[tuple[Classe, str]]:
        """(classe gardée, script) pour chaque classe dont un script est nommé dans les
        arguments de cet appel d'un lanceur ; vide hors des lanceurs. Trié par classe."""
        if outil not in self.lanceurs:
            return []
        morceaux = list(textes(args if isinstance(args, dict) else {}))
        trouves = []
        for classe in sorted(self.classes, key=lambda c: c.nom):
            if classe.approbateur != "monarque" or not classe.scripts:
                continue
            script = next(filter(None, map(classe.script_nomme, morceaux)), None)
            if script is not None:
                trouves.append((classe, script))
        return trouves

    def classer(self, outil: str) -> Classe | None:
        """La classe de l'outil : nom exact d'abord, puis motif le plus long, puis le plus strict."""
        exactes = [c for c in self.classes if outil in c.outils]
        if exactes:
            return max(exactes, key=lambda c: c.strictesse)
        candidats = [
            (len(m), c.strictesse, c)
            for c in self.classes
            for m in c.motifs
            if fnmatch.fnmatchcase(outil, m)
        ]
        if not candidats:
            return None
        return max(candidats, key=lambda t: (t[0], t[1]))[2]

    def _general(self, profil: str | None) -> dict[str, Any]:
        if not profil:
            return {}
        general = self.generaux.get(profil)
        return general if isinstance(general, dict) else {}

    def sans_porte(self, profil: str | None) -> set[str]:
        """Les classes qu'un profil exerce sans go (generaux.<profil>.actions_sans_porte)."""
        return {str(x) for x in self._general(profil).get("actions_sans_porte") or ()}

    def plafonds(
        self, profil: str | None, classe: Classe | None
    ) -> dict[str, int | None]:
        """Les plafonds du jour qui comptent pour cette classe chez ce profil (None : sans limite)."""
        if classe is None:
            return {}
        tous = self._general(profil).get("plafonds_jour") or {}
        return {nom: tous.get(nom) for nom in classe.plafonds}

    def outils_du_plafond(self, nom: str) -> set[str]:
        """Les outils nommés des classes qui partagent ce plafond."""
        return {o for c in self.classes if nom in c.plafonds for o in c.outils}

    def problemes(self) -> list[str]:
        """Ce que la table a de faux : doublons, classes inconnues, outils dans deux classes."""
        sortie = [
            f"classe déclarée deux fois dans la même liste : {n}" for n in self.doublons
        ]
        if self.manque():
            sortie.append(
                f"{self.manque()} : tout outil hors des classes du module et de "
                "irreversible.outils_surs est bloqué"
            )
        noms = {c.nom for c in self.classes}
        for profil, general in sorted(self.generaux.items()):
            if not isinstance(general, dict):
                continue
            for nom in general.get("actions_sans_porte") or ():
                if nom not in noms:
                    sortie.append(
                        f"generaux.{profil}.actions_sans_porte : classe inconnue {nom}"
                    )
        vus: dict[str, str] = {}
        for c in self.classes:
            for outil in c.outils:
                if outil in vus and vus[outil] != c.nom:
                    sortie.append(
                        f"outil {outil} dans deux classes : {vus[outil]} et {c.nom}"
                    )
                vus.setdefault(outil, c.nom)
        return sortie
