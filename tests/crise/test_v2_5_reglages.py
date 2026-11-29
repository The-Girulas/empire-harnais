"""V25-10 : chaque clé neuve lue, essai à deux valeurs (R39). Pour chaque clé, deux valeurs donnent
deux résultats observables différents (spec du paquet V2-5,
[source privée])."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from .montage_k import CRITERES_SORTIE, T0, Horloge, crise, declarer, reglages_pour

TOUS = dict.fromkeys(CRITERES_SORTIE, True)


def refuse(fonction, *a, **k) -> bool:
    try:
        fonction(*a, **k)
    except crise("modes").ActeRefuse:
        return True
    return False


def racine(tmp_path, nom) -> Path:
    chemin = tmp_path / nom
    chemin.mkdir()
    return chemin


def en_mode(tmp_path, nom, mode="alerte", **surcharges):
    r = reglages_pour(racine(tmp_path, nom), **surcharges)
    declencheur = {"alerte": "visible_exterieur", "crise": "enjeux_depassent"}[mode]
    declarer(r, Horloge(), mode, declencheurs=[declencheur])
    return r


def poser_attente(r, identifiant="d1", reversibilite="irreversible"):
    return crise("attente").poser(
        identifiant, decision="notifier", reversibilite=reversibilite,
        delai_dommage="4h", demi_vie="1h", heure_limite=T0 + timedelta(hours=6),
        auteur="orchestrateur", reglages=r, horloge=Horloge(),
    )  # fmt: skip


def poser_previens(r, identifiant):
    return crise("previens").poser(
        identifiant, condition="la preuve tombe", decision="d1",
        auteur="orchestrateur", reglages=r, horloge=Horloge(),
    )  # fmt: skip


def sortir(r, **k):
    valeurs = {"auteur": "orchestrateur", "raison": "fin", "criteres_sortie": TOUS} | k
    return crise("registre").redescendre(
        "veille", reglages=r, horloge=Horloge(T0 + timedelta(hours=1)), **valeurs
    )


def test_v25_10_classement_reversibilite(tmp_path):
    defaut = en_mode(tmp_path, "a")
    propre = en_mode(
        tmp_path, "b", crise__classement__reversibilite=["faible", "forte"]
    )
    assert refuse(poser_attente, defaut, reversibilite="faible")
    assert not refuse(poser_attente, propre, reversibilite="faible")
    assert refuse(poser_attente, propre, "d2", reversibilite="irreversible")


def test_v25_10_previens_max(tmp_path):
    un = en_mode(tmp_path, "a", crise__previens__max=1)
    deux = en_mode(tmp_path, "b", crise__previens__max=2)
    for r in (un, deux):
        poser_attente(r)
        poser_previens(r, "p1")
    assert refuse(poser_previens, un, "p2")
    assert not refuse(poser_previens, deux, "p2")


def test_v25_10_seuil_de_l_horizon(tmp_path):
    def designer(r):
        return crise("horizon").designer(
            "eclaireur", auteur="orchestrateur", reglages=r, horloge=Horloge()
        )

    assert refuse(designer, en_mode(tmp_path, "a"))
    assert not refuse(designer, en_mode(tmp_path, "b", crise__seuils_outils__horizon=2))


def test_v25_10_suites_issues_min(tmp_path):
    def deux_suites(r):
        h = Horloge()
        crise("periodes").ouvrir(tempo="debut", duree="2h", reglages=r, horloge=h)
        crise("horizon").designer(
            "eclaireur", auteur="orchestrateur", reglages=r, horloge=h
        )
        suites = [
            {"issue": i, "operation": "agir", "declencheur": "signal",
             "heure_limite": T0 + timedelta(hours=4)}
            for i in ("confirmee", "infirmee")
        ]  # fmt: skip
        return crise("horizon").poser_suites(
            1, suites, auteur="eclaireur", reglages=r, horloge=h
        )

    assert not refuse(deux_suites, en_mode(tmp_path, "a", "crise"))
    assert refuse(
        deux_suites, en_mode(tmp_path, "b", "crise", crise__suites__issues_min=3)
    )


def test_v25_10_logistique_repas(tmp_path):
    def propose_repas(r):
        b = crise("logistique").bilan("principal", r, T0 + timedelta(hours=7))
        return "repas" in b["propositions"]

    assert propose_repas(en_mode(tmp_path, "a"))
    assert not propose_repas(en_mode(tmp_path, "b", crise__logistique__repas="8h"))


def test_v25_10_fatigue_lue_par_le_bilan(tmp_path):
    def propose_releve(r):
        b = crise("logistique").bilan("principal", r, T0 + timedelta(hours=12))
        return "releve" in b["propositions"]

    assert not propose_releve(en_mode(tmp_path, "a"))
    fatigue = {"min": "10h", "max": "12h"}
    assert propose_releve(en_mode(tmp_path, "b", crise__fatigue=fatigue))


def test_v25_10_sortie_accord_de(tmp_path):
    assert sortir(en_mode(tmp_path, "a"))["accord"] is None
    assert refuse(sortir, en_mode(tmp_path, "b", crise__sortie__accord_de="principal"))


def test_v25_10_scenario_sortie_criteres(tmp_path):
    def avec(criteres):
        scenario = {"declencheurs": {"alerte": ["donnees_exposees"]}}
        if criteres is not None:
            scenario["sortie"] = {"criteres": criteres}
        r = reglages_pour(racine(tmp_path, f"s{len(criteres or [])}"),
                          crise__scenarios={"fuite": scenario})  # fmt: skip
        declarer(
            r, Horloge(), "alerte", declencheurs=["donnees_exposees"], scenario="fuite"
        )
        return r

    sans = avec(None)
    assert sortir(sans)["accord"] is None
    assert refuse(sortir, avec(["autorite_notifiee"]))


def test_v25_10_suppleant_designe(tmp_path):
    a = reglages_pour(racine(tmp_path, "a"))
    b = reglages_pour(racine(tmp_path, "b"), crise__suppleant__designe="tresorier")
    assert declarer(a, Horloge(), "alerte")["suppleant"] is None
    assert declarer(b, Horloge(), "alerte")["suppleant"] == "tresorier"


def test_v25_10_suppleant_des_rang(tmp_path):
    a = reglages_pour(racine(tmp_path, "a"))
    b = reglages_pour(racine(tmp_path, "b"), crise__suppleant__des_rang=2)
    assert declarer(a, Horloge(), "alerte")["suppleant"] is None
    assert refuse(declarer, b, Horloge(), "alerte")


def test_v25_10_seuil_du_silence(tmp_path):
    s = crise("silence")
    assert s.actif(en_mode(tmp_path, "a")) is False
    assert s.actif(en_mode(tmp_path, "b", crise__seuils_outils__silence=2)) is True


def test_v25_10_seuil_du_cycle_lu_par_les_briefings(tmp_path):
    s = crise("silence")
    assert s.briefing_cede(en_mode(tmp_path, "a")) is False
    r = en_mode(tmp_path, "b", crise__seuils_outils__cycle_huit_temps=2)
    assert s.briefing_cede(r) is True


def test_v25_10_silence_passe(tmp_path):
    n1 = {"niveau": "N1", "crise": False, "previens": None}
    s = crise("silence")
    assert s.router(n1, en_mode(tmp_path, "a", "crise")) == "immediat"
    r = en_mode(tmp_path, "b", "crise", crise__silence__passe=[])
    assert s.router(n1, r) == "coupe"


def test_v25_10_silence_routines(tmp_path):
    s = crise("silence")
    assert s.routines(en_mode(tmp_path, "a", "crise")) == []
    une = [{"profil": "poste", "routine": "tri"}]
    r = en_mode(tmp_path, "b", "crise", crise__silence__routines=une)
    assert s.routines(r) == [{"profil": "poste", "routine": "tri", "geste": "pause"}]


def test_v25_10_personnelle_dossier(tmp_path):
    def registre(**surcharges):
        r = reglages_pour(tmp_path, personnel__actif=True, **surcharges)
        ctx = crise("personnelle").contexte(r)
        return crise("registre").dossier(ctx)

    assert registre() == tmp_path / "Prive" / "Crise"
    autre = tmp_path / "Prive" / "Autre"
    assert registre(crise__personnelle__dossier=str(autre)) == autre


def test_v25_10_personnel_actif(tmp_path):
    p = crise("personnelle")
    assert not refuse(p.contexte, reglages_pour(tmp_path, personnel__actif=True))
    assert refuse(p.contexte, reglages_pour(tmp_path, personnel__actif=False))
