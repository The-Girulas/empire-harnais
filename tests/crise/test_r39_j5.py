"""R39, part de J5 (lot L1) : l'essai à deux valeurs des clés `crise.*` que le paquet K et le
paquet V2-5 lisent. Chaque essai joue la même scène avec deux valeurs de la clé ; seule la
clé change. Les réglages passent par un dictionnaire, comme dans les autres essais du dossier.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    SCENARIO_OK,
    T0,
    Horloge,
    crise,
    declarer,
    poser,
    reflexion_complete,
    reglages_pour,
    temps_complets,
)

TOUS = dict.fromkeys(CRITERES_SORTIE, True)


def _reglages(tmp_path: Path, nom: str, cle: str, valeur) -> dict:
    """Des réglages de référence sous un sous-dossier neuf, où `cle` vaut `valeur`."""
    return poser(reglages_pour(tmp_path / nom), cle, valeur)


def _refus(fonction, *args, **kwargs) -> list[str]:
    with pytest.raises(crise("modes").ActeRefuse) as e:
        fonction(*args, **kwargs)
    return e.value.raisons


def _attente(reglages, horloge, identifiant, reversibilite):
    return crise("attente").poser(
        identifiant,
        decision="notifier",
        reversibilite=reversibilite,
        delai_dommage="4h",
        demi_vie="1h",
        heure_limite=T0 + timedelta(hours=6),
        auteur="orchestrateur",
        reglages=reglages,
        horloge=horloge,
    )


def test_r39_crise__allume(tmp_path):
    # Lecteur : src/empire_harnais/crise/modes.py:68 (`crise.allume`).
    def allume(liste: list[str]) -> list[str]:
        r = poser(reglages_pour(tmp_path), "crise.allume.vigilance", liste)
        return crise("modes").allume("vigilance", r)

    assert allume(["veilleur"]) == ["veilleur"]
    assert allume(["main_courante", "veilleur"]) == ["main_courante", "veilleur"]


def test_r39_crise__classement(tmp_path):
    # Lecteur : src/empire_harnais/crise/attente.py:23 (`crise.classement.reversibilite`).
    def ordre(echelle: list[str]) -> list[str]:
        horloge = Horloge()
        r = poser(
            reglages_pour(tmp_path / "-".join(echelle)),
            "crise.classement.reversibilite",
            echelle,
        )
        declarer(r, horloge, "alerte")
        _attente(r, horloge, "d1", "reversible")
        _attente(r, horloge, "d2", "irreversible")
        return [x["identifiant"] for x in crise("attente").classer(r, T0)]

    assert ordre(["reversible", "couteuse", "irreversible"]) == ["d2", "d1"]
    assert ordre(["irreversible", "couteuse", "reversible"]) == ["d1", "d2"]


def test_r39_crise__documents(tmp_path):
    # Lecteur : src/empire_harnais/crise/registre.py:78 (`crise.documents`).
    def documents(liste: list[str]) -> list[str]:
        r = _reglages(tmp_path, "-".join(liste), "crise.documents", liste)
        declarer(r, Horloge(), "alerte")
        return crise("registre").etat(r)["documents"]

    assert documents(["main_courante"]) == ["main_courante"]
    assert documents(["suivi_actions", "main_courante"]) == [
        "suivi_actions",
        "main_courante",
    ]


def test_r39_crise__dossier(tmp_path):
    # Lecteur : src/empire_harnais/crise/_journal.py:32 (`crise.dossier`).
    def declare_dans(nom: str) -> Path:
        r = poser(reglages_pour(tmp_path), "crise.dossier", str(tmp_path / nom))
        declarer(r, Horloge(), "alerte")
        return tmp_path / nom / "registre-modes.jsonl"

    un = declare_dans("un")
    deux = declare_dans("deux")
    assert un.is_file() and deux.is_file() and un != deux
    assert un.read_text(encoding="utf-8").count("\n") == 1


def test_r39_crise__exercice(tmp_path):
    # Lecteurs : src/empire_harnais/crise/ecrits.py:239, :253 et :299 (`crise.exercice.*`).
    def manques(duree_min: str) -> list[str]:
        r = poser(reglages_pour(tmp_path), "crise.exercice.duree_min", duree_min)
        return crise("ecrits").verifier_scenario(SCENARIO_OK, r)

    assert manques("3h") == []
    assert any("Durée : 3h, au moins 5h" in m for m in manques("5h"))


def test_r39_crise__fatigue(tmp_path):
    # Lecteurs : src/empire_harnais/crise/logistique.py:101 et registre.py:414 (`crise.fatigue`).
    def fatigue(minimum: str) -> bool:
        horloge = Horloge()
        r = _reglages(
            tmp_path, minimum, "crise.fatigue", {"min": minimum, "max": "40h"}
        )
        declarer(r, horloge, "alerte")
        veille = crise("registre").veille_du_chef(r, T0 + timedelta(hours=18))
        return veille["fatigue"]

    assert fatigue("17h") is True
    assert fatigue("20h") is False


def test_r39_crise__personnelle(tmp_path):
    # Lecteur : src/empire_harnais/crise/personnelle.py:25 (`crise.personnelle.dossier`).
    def declare_dans(nom: str) -> Path:
        r = reglages_pour(tmp_path)
        r = poser(r, "personnel.actif", True)
        r = poser(r, "crise.personnelle.dossier", str(tmp_path / nom))
        ctx = crise("personnelle").contexte(r)
        declarer(ctx, Horloge(), "alerte")
        return tmp_path / nom / "registre-modes.jsonl"

    un = declare_dans("un")
    deux = declare_dans("deux")
    assert un.is_file() and deux.is_file() and un != deux


def test_r39_crise__previens(tmp_path):
    # Lecteur : src/empire_harnais/crise/previens.py:66 (`crise.previens.max`).
    def pose_deux(maxi: int) -> list[str]:
        horloge = Horloge()
        r = poser(reglages_pour(tmp_path / str(maxi)), "crise.previens", {"max": maxi})
        declarer(r, horloge, "alerte")
        _attente(r, horloge, "d1", "irreversible")
        for identifiant in ("p1", "p2"):
            try:
                crise("previens").poser(
                    identifiant,
                    condition="la preuve tombe",
                    decision="d1",
                    auteur="orchestrateur",
                    reglages=r,
                    horloge=horloge,
                )
            except crise("modes").ActeRefuse as e:
                return [identifiant, *e.raisons]
        return ["tous posés"]

    assert pose_deux(2) == ["tous posés"]
    refus = pose_deux(1)
    assert refus[0] == "p2" and "liste pleine : 1" in refus[1]


def test_r39_crise__redescente(tmp_path):
    # Lecteur : src/empire_harnais/crise/registre.py:356 (`crise.redescente.saut_max`).
    def descend(saut: int) -> list[str]:
        horloge = Horloge()
        r = poser(
            reglages_pour(tmp_path / str(saut)),
            "crise.redescente",
            {"saut_max": saut},
        )
        declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
        return _refus_ou_mode(r, horloge.avancer(hours=2))

    def _refus_ou_mode(r, horloge) -> list[str]:
        try:
            crise("registre").redescendre(
                "vigilance",
                auteur="orchestrateur",
                raison="stable",
                reglages=r,
                horloge=horloge,
            )
        except crise("modes").ActeRefuse as e:
            return e.raisons
        return [crise("registre").etat(r)["mode"]]

    assert descend(2) == ["vigilance"]
    assert descend(1) == ["descente de 2 rangs en un acte, au plus 1 (par paliers)"]


def test_r39_crise__reflexion(tmp_path):
    # Lecteurs : src/empire_harnais/crise/periodes.py:181, :187 et :249 (`crise.reflexion.*`).
    def clore_avec(questions: int) -> list[str]:
        horloge = Horloge()
        r = poser(
            reglages_pour(tmp_path / str(questions)),
            "crise.reflexion",
            {"questions": questions, "explications_alternatives_min": 1},
        )
        declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
        crise("periodes").ouvrir(tempo="debut", duree="2h", reglages=r, horloge=horloge)
        try:
            crise("periodes").clore(
                1,
                temps=temps_complets(),
                decisions=[],
                reflexion=reflexion_complete(),
                reglages=r,
                horloge=horloge.avancer(hours=1),
            )
        except crise("modes").ActeRefuse as e:
            return e.raisons
        return []

    assert clore_avec(4) == []
    assert clore_avec(3) == ["reflexion.questions : exactement 3 réponses"]


def test_r39_crise__releve_chef(tmp_path):
    # Lecteur : src/empire_harnais/crise/registre.py:412 (`crise.releve_chef`).
    def releve_due(duree: str) -> bool:
        r = _reglages(tmp_path, duree, "crise.releve_chef", duree)
        declarer(r, Horloge(), "alerte")
        return crise("registre").veille_du_chef(r, T0 + timedelta(hours=5))[
            "releve_due"
        ]

    assert releve_due("4h") is True
    assert releve_due("6h") is False


def test_r39_crise__scenarios(tmp_path):
    # Lecteurs : src/empire_harnais/crise/modes.py:78 et registre.py:318 (`crise.scenarios`).
    def declencheurs(liste: list[str]) -> list[str]:
        scenarios = {"fuite": {"declencheurs": {"alerte": liste}, "horloges": ["rgpd"]}}
        r = _reglages(tmp_path, liste[0], "crise.scenarios", scenarios)
        return crise("modes").declencheurs("alerte", r, "fuite")

    communs = crise("modes").declencheurs("alerte", reglages_pour(tmp_path / "c"))
    assert declencheurs(["donnees_exposees"]) == [*communs, "donnees_exposees"]
    assert declencheurs(["intrusion"]) == [*communs, "intrusion"]


def test_r39_crise__silence(tmp_path):
    # Lecteurs : src/empire_harnais/crise/silence.py:47 et :67 (`crise.silence.passe`).
    def route(passe: list[str]) -> str:
        r = _reglages(tmp_path, "-".join(passe), "crise.silence.passe", passe)
        declarer(r, Horloge(), "crise", declencheurs=["enjeux_depassent"])
        alerte = {"niveau": "N2", "crise": False, "previens": None}
        return crise("silence").router(alerte, r)

    assert route(["N1"]) == "coupe"
    assert route(["N1", "N2"]) == "immediat"


def test_r39_crise__sortie(tmp_path):
    # Lecteurs : src/empire_harnais/crise/registre.py:128, :313 et :365 (`crise.sortie.accord_de`).
    def sortir(accord_de: str) -> list[str]:
        horloge = Horloge()
        r = poser(
            reglages_pour(tmp_path / accord_de), "crise.sortie.accord_de", accord_de
        )
        declarer(r, horloge, "alerte")
        try:
            entree = crise("registre").redescendre(
                "veille",
                auteur="orchestrateur",
                raison="stable",
                reglages=r,
                horloge=horloge.avancer(hours=1),
                criteres_sortie=TOUS,
                accord="principal",
            )
        except crise("modes").ActeRefuse as e:
            return e.raisons
        return [entree["mode"]]

    assert sortir("principal") == ["veille"]
    assert sortir("directeur") == ["sortie : l'accord de 'directeur' est exigé"]


def test_r39_crise__suppleant(tmp_path):
    # Lecteurs : src/empire_harnais/crise/registre.py:121 et :244 (`crise.suppleant.designe`).
    def suppleant(designe: str) -> str | None:
        r = _reglages(tmp_path, designe, "crise.suppleant.designe", designe)
        return declarer(r, Horloge(), "alerte")["suppleant"]

    assert suppleant("juriste") == "juriste"
    assert suppleant("chasseur") == "chasseur"
