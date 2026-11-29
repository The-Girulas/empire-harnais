"""V25-2 et V25-3 : le classement des décisions en attente, et le « préviens-moi si » lié à une
décision (spec du paquet V2-5, [source privée])."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    lignes_flux,
    reglages_pour,
    releve,
)


@pytest.fixture
def horloge():
    return Horloge()


@pytest.fixture
def reglages(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "alerte")
    return r


def poser_attente(reglages, horloge, identifiant="d1", **champs):
    valeurs = {
        "decision": "notifier l'autorité de contrôle",
        "reversibilite": "irreversible",
        "delai_dommage": "4h",
        "demi_vie": "1h",
        "heure_limite": T0 + timedelta(hours=6),
        "auteur": "orchestrateur",
    } | champs
    return crise("attente").poser(
        identifiant, reglages=reglages, horloge=horloge, **valeurs
    )


def poser_previens(reglages, horloge, identifiant="p1", **champs):
    valeurs = {
        "condition": "la preuve d'une exposition tombe",
        "decision": "d1",
        "auteur": "orchestrateur",
    } | champs
    return crise("previens").poser(
        identifiant, reglages=reglages, horloge=horloge, **valeurs
    )


def refuse(fonction, *a, **k):
    with pytest.raises(crise("modes").ActeRefuse) as e:
        fonction(*a, **k)
    assert e.value.raisons
    return e.value.raisons


def lire_jsonl(chemin):
    return [json.loads(x) for x in chemin.read_text(encoding="utf-8").splitlines()]


# ------------------------------------------------------------------ V25-2, poser


def test_v25_2_poser(reglages, horloge):
    entree = poser_attente(reglages, horloge.avancer(minutes=10))
    assert entree["acte"] == "attente"
    assert entree["ts"] == "2027-03-01T09:10:00Z"
    assert entree["identifiant"] == "d1"
    assert entree["decision"] == "notifier l'autorité de contrôle"
    assert entree["reversibilite"] == "irreversible"
    assert entree["delai_dommage"] == "4h"
    assert entree["demi_vie"] == "1h"
    assert entree["heure_limite"] == "2027-03-01T15:00:00Z"
    assert entree["auteur"] == "orchestrateur"
    assert entree["exercice"] is False
    assert lire_jsonl(dossier_crise(reglages) / "attente.jsonl") == [entree]
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.attente" and ev["statut"] == "posee"
    assert ev["profil"] == "orchestrateur" and ev["source"] == "crise"
    assert [e["identifiant"] for e in crise("attente").en_attente(reglages)] == ["d1"]


def test_v25_2_hors_crise_refuse(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    avant = releve(tmp_path)
    refuse(poser_attente, r, horloge)
    assert releve(tmp_path) == avant


REFUS_ATTENTE = {
    "identifiant hors forme": dict(identifiant="deux mots"),
    "auteur vide": dict(auteur=""),
    "decision vide": dict(decision="  "),
    "reversibilite inconnue": dict(reversibilite="grave"),
    "delai illisible": dict(delai_dommage="quatre heures"),
    "demi-vie illisible": dict(demi_vie="1 h"),
    "heure limite sans fuseau": dict(heure_limite=datetime(2027, 3, 1, 15, 0)),
}


@pytest.mark.parametrize("cas", sorted(REFUS_ATTENTE))
def test_v25_2_refus_sans_rien_ecrire(tmp_path, reglages, horloge, cas):
    champs = dict(REFUS_ATTENTE[cas])
    identifiant = champs.pop("identifiant", "d1")
    avant = releve(tmp_path)
    refuse(poser_attente, reglages, horloge, identifiant, **champs)
    assert releve(tmp_path) == avant


def test_v25_2_toutes_les_raisons(reglages, horloge):
    raisons = refuse(
        poser_attente, reglages, horloge, "d1",
        decision="", reversibilite="grave", demi_vie="x",
    )  # fmt: skip
    assert len(raisons) >= 3


def test_v25_2_identifiant_deja_en_attente(tmp_path, reglages, horloge):
    poser_attente(reglages, horloge)
    avant = releve(tmp_path)
    refuse(poser_attente, reglages, horloge)
    assert releve(tmp_path) == avant


# ------------------------------------------------------------------ V25-2, décider


def test_v25_2_decider(reglages, horloge):
    a = crise("attente")
    poser_attente(reglages, horloge)
    poser_attente(reglages, horloge, "d2")
    entree = a.decider("d1", auteur="orchestrateur", reglages=reglages,
                       horloge=horloge.avancer(hours=1))  # fmt: skip
    assert entree["acte"] == "decidee" and entree["identifiant"] == "d1"
    assert entree["ts"] == "2027-03-01T10:00:00Z"
    assert [e["identifiant"] for e in a.en_attente(reglages)] == ["d2"]
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.attente" and ev["statut"] == "decidee"


def test_v25_2_decider_inconnu_ou_deja_decide(tmp_path, reglages, horloge):
    a = crise("attente")
    poser_attente(reglages, horloge)
    a.decider("d1", auteur="orchestrateur", reglages=reglages, horloge=horloge)
    avant = releve(tmp_path)
    refuse(a.decider, "d1", auteur="orchestrateur", reglages=reglages, horloge=horloge)
    refuse(a.decider, "d9", auteur="orchestrateur", reglages=reglages, horloge=horloge)
    assert releve(tmp_path) == avant


# ------------------------------------------------------------------ V25-2, classer


def _trois(reglages, horloge):
    poser_attente(reglages, horloge, "a", reversibilite="reversible",
                  delai_dommage="4h", demi_vie="1h", heure_limite=T0 + timedelta(hours=6))  # fmt: skip
    poser_attente(reglages, horloge, "b", reversibilite="irreversible",
                  delai_dommage="8h", demi_vie="2h", heure_limite=T0 + timedelta(hours=2))  # fmt: skip
    poser_attente(reglages, horloge, "c", reversibilite="couteuse",
                  delai_dommage="4h", demi_vie="30min", heure_limite=T0 + timedelta(hours=5))  # fmt: skip


def test_v25_2_classer_ordre(reglages, horloge):
    _trois(reglages, horloge)
    classe = crise("attente").classer(reglages, T0 + timedelta(hours=1))
    assert [d["identifiant"] for d in classe] == ["b", "c", "a"]
    b, c, a = classe
    assert b["echeance"] == "2027-03-01T11:00:00Z"
    assert b["dommage"] == "2027-03-01T17:00:00Z"
    assert b["heure_limite"] == "2027-03-01T11:00:00Z"
    assert c["echeance"] == a["echeance"] == "2027-03-01T13:00:00Z"
    assert a["reversibilite"] == "reversible"


def test_v25_2_classer_demi_vie_et_echue(reglages, horloge):
    _trois(reglages, horloge)
    a = crise("attente")
    une = {d["identifiant"]: d for d in a.classer(reglages, T0 + timedelta(hours=1))}
    assert une["a"]["demi_vie_atteinte"] is True
    assert une["b"]["demi_vie_atteinte"] is False
    assert une["c"]["demi_vie_atteinte"] is True
    assert not any(d["echue"] for d in une.values())
    trois = {d["identifiant"]: d for d in a.classer(reglages, T0 + timedelta(hours=3))}
    assert trois["b"]["echue"] is True
    assert trois["a"]["echue"] is False and trois["c"]["echue"] is False


def test_v25_2_classer_sans_les_decidees(reglages, horloge):
    _trois(reglages, horloge)
    a = crise("attente")
    a.decider("b", auteur="orchestrateur", reglages=reglages, horloge=horloge)
    assert [d["identifiant"] for d in a.classer(reglages, T0)] == ["c", "a"]


def test_v25_2_exercice_a_part(reglages, horloge):
    declarer(reglages, horloge, "alerte", exercice=True)
    entree = poser_attente(reglages, horloge, "x1", exercice=True)
    assert entree["exercice"] is True
    assert (dossier_crise(reglages) / "attente-exercice.jsonl").is_file()
    assert not (dossier_crise(reglages) / "attente.jsonl").exists()
    assert crise("attente").en_attente(reglages) == []
    assert lignes_flux(reglages)[-1]["source"] == "crise-exercice"


# ------------------------------------------------------------------ V25-3, poser et lire


def test_v25_3_poser(reglages, horloge):
    poser_attente(reglages, horloge)
    entree = poser_previens(reglages, horloge.avancer(minutes=5))
    assert entree["acte"] == "pose"
    assert entree["identifiant"] == "p1" and entree["decision"] == "d1"
    assert entree["condition"] == "la preuve d'une exposition tombe"
    assert entree["auteur"] == "orchestrateur"
    assert entree["ts"] == "2027-03-01T09:05:00Z"
    assert entree["exercice"] is False
    assert lire_jsonl(dossier_crise(reglages) / "previens.jsonl") == [entree]
    ouverts = crise("previens").ouverts(reglages)
    assert [
        (o["identifiant"], o["decision"], o["condition"], o["ts"]) for o in ouverts
    ] == [("p1", "d1", "la preuve d'une exposition tombe", "2027-03-01T09:05:00Z")]
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.previens" and ev["statut"] == "pose"
    assert ev["profil"] == "orchestrateur"


REFUS_PREVIENS = {
    "decision pas en attente": dict(decision="d9"),
    "condition vide": dict(condition=""),
    "identifiant hors forme": dict(identifiant="a/b"),
    "auteur hors forme": dict(auteur="deux mots"),
}


@pytest.mark.parametrize("cas", sorted(REFUS_PREVIENS))
def test_v25_3_refus_sans_rien_ecrire(tmp_path, reglages, horloge, cas):
    poser_attente(reglages, horloge)
    champs = dict(REFUS_PREVIENS[cas])
    identifiant = champs.pop("identifiant", "p1")
    avant = releve(tmp_path)
    refuse(poser_previens, reglages, horloge, identifiant, **champs)
    assert releve(tmp_path) == avant


def test_v25_3_decision_decidee_refusee(reglages, horloge):
    poser_attente(reglages, horloge)
    crise("attente").decider(
        "d1", auteur="orchestrateur", reglages=reglages, horloge=horloge
    )
    refuse(poser_previens, reglages, horloge)


def test_v25_3_deja_ouvert(reglages, horloge):
    poser_attente(reglages, horloge)
    poser_previens(reglages, horloge)
    refuse(poser_previens, reglages, horloge)


def test_v25_3_liste_courte(tmp_path, reglages, horloge):
    poser_attente(reglages, horloge)
    for i in range(5):
        poser_previens(reglages, horloge, f"p{i}")
    avant = releve(tmp_path)
    raisons = refuse(poser_previens, reglages, horloge, "p5")
    assert "5" in " ".join(raisons)
    assert releve(tmp_path) == avant


# ------------------------------------------------------------------ V25-3, la revue


@pytest.fixture
def en_crise(tmp_path, horloge):
    r = reglages_pour(tmp_path)
    declarer(r, horloge, "crise", declencheurs=["enjeux_depassent"])
    crise("periodes").ouvrir(tempo="debut", duree="2h", reglages=r, horloge=horloge)
    poser_attente(r, horloge)
    poser_previens(r, horloge, "p1")
    poser_previens(r, horloge, "p2")
    return r


def test_v25_3_revue_par_periode(en_crise, horloge):
    p = crise("previens")
    assert p.a_revoir(1, en_crise) == ["p1", "p2"]
    entree = p.revoir(1, ["p1"], auteur="orchestrateur", reglages=en_crise,
                      horloge=horloge.avancer(minutes=30))  # fmt: skip
    assert entree["acte"] == "revu" and entree["numero"] == 1
    assert entree["identifiants"] == ["p1"]
    assert p.a_revoir(1, en_crise) == ["p2"]
    ev = lignes_flux(en_crise)[-1]
    assert ev["type"] == "crise.previens" and ev["statut"] == "revu"
    assert ev["etape"] == 1


@pytest.mark.parametrize(
    ("numero", "identifiants"), [(9, ["p1"]), (1, []), (1, ["inconnu"])]
)
def test_v25_3_revue_refusee(tmp_path, en_crise, horloge, numero, identifiants):
    avant = releve(tmp_path)
    refuse(crise("previens").revoir, numero, identifiants, auteur="orchestrateur",
           reglages=en_crise, horloge=horloge)  # fmt: skip
    assert releve(tmp_path) == avant


# ------------------------------------------------------------------ V25-3, la clôture


def test_v25_3_clore(reglages, horloge):
    p = crise("previens")
    poser_attente(reglages, horloge)
    poser_previens(reglages, horloge)
    entree = p.clore("p1", auteur="orchestrateur", raison="la preuve est tombée",
                     reglages=reglages, horloge=horloge)  # fmt: skip
    assert entree["acte"] == "clos" and entree["identifiant"] == "p1"
    assert p.ouverts(reglages) == []
    assert lignes_flux(reglages)[-1]["statut"] == "clos"
    refuse(p.clore, "p1", auteur="orchestrateur", raison="encore",
           reglages=reglages, horloge=horloge)  # fmt: skip


def test_v25_3_clore_sans_raison(reglages, horloge):
    poser_attente(reglages, horloge)
    poser_previens(reglages, horloge)
    refuse(crise("previens").clore, "p1", auteur="orchestrateur", raison=" ",
           reglages=reglages, horloge=horloge)  # fmt: skip


def test_v25_3_decision_prise_clot_ses_previens(reglages, horloge):
    poser_attente(reglages, horloge)
    poser_attente(reglages, horloge, "d2")
    poser_previens(reglages, horloge, "p1", decision="d1")
    poser_previens(reglages, horloge, "p2", decision="d2")
    crise("attente").decider(
        "d1", auteur="orchestrateur", reglages=reglages, horloge=horloge
    )
    assert [o["identifiant"] for o in crise("previens").ouverts(reglages)] == ["p2"]
    derniere = lire_jsonl(dossier_crise(reglages) / "previens.jsonl")[-1]
    assert derniere["acte"] == "clos" and derniere["identifiant"] == "p1"
    assert derniere["raison"] == "decision_prise"
    types = [(e["type"], e.get("statut")) for e in lignes_flux(reglages)]
    assert ("crise.previens", "clos") in types


# ------------------------------------------------------------------ V25-3, la sortie


def test_v25_3_sortie_refusee_tant_qu_un_previens_est_ouvert(
    tmp_path, reglages, horloge
):
    r = crise("registre")
    poser_attente(reglages, horloge)
    poser_previens(reglages, horloge, "p1")
    tous = dict.fromkeys(CRITERES_SORTIE, True)
    avant = releve(tmp_path)
    raisons = refuse(r.redescendre, "veille", auteur="orchestrateur", raison="fin",
                     reglages=reglages, horloge=horloge.avancer(hours=1),
                     criteres_sortie=tous)  # fmt: skip
    assert "p1" in " ".join(raisons)
    assert releve(tmp_path) == avant
    crise("previens").clore("p1", auteur="orchestrateur", raison="sans objet",
                            reglages=reglages, horloge=horloge)  # fmt: skip
    entree = r.redescendre("veille", auteur="orchestrateur", raison="fin",
                           reglages=reglages, horloge=horloge, criteres_sortie=tous)  # fmt: skip
    assert entree["mode"] == "veille"
