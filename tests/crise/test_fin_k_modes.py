"""K-1 à K-5 et K-9 : les modes, les déclencheurs, la déclaration, la redescente, le
calculateur lancé dès le seuil, l'exercice à part (spec du paquet K)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    REFERENCE_CRISE,
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    lignes_flux,
    poser,
    reglages_pour,
    releve,
    z,
)


@pytest.fixture
def reglages(tmp_path):
    return reglages_pour(tmp_path)


@pytest.fixture
def horloge():
    return Horloge()


# ------------------------------------------------------------------ K-1


def test_k_1_modes_par_defaut_et_de_reglage(reglages):
    m = crise("modes")
    assert list(m.MODES_PAR_DEFAUT) == [
        "veille",
        "vigilance",
        "alerte",
        "crise",
        "crise_majeure",
    ]
    assert m.modes({}) == list(m.MODES_PAR_DEFAUT)
    assert m.modes(reglages) == REFERENCE_CRISE["modes"]


def test_k_1_rang_et_mode_inconnu(reglages):
    m = crise("modes")
    assert [m.rang(x, reglages) for x in REFERENCE_CRISE["modes"]] == [0, 1, 2, 3, 4]
    with pytest.raises(m.ActeRefuse) as e:
        m.rang("tempete", reglages)
    assert e.value.raisons


def test_k_1_allume_cumule_dans_l_ordre(reglages):
    m = crise("modes")
    a = REFERENCE_CRISE["allume"]
    assert m.allume("veille", reglages) == []
    assert m.allume("vigilance", reglages) == a["vigilance"]
    assert m.allume("alerte", reglages) == a["vigilance"] + a["alerte"]
    assert m.allume("crise_majeure", reglages) == (
        a["vigilance"] + a["alerte"] + a["crise"] + a["crise_majeure"]
    )


def test_k_1_allume_sans_doublon(reglages):
    m = crise("modes")
    r = poser(reglages, "crise.allume.alerte", ["main_courante", "point_situation"])
    assert m.allume("alerte", r) == [
        "veilleur",
        "main_courante",
        "previens_moi_si",
        "point_situation",
    ]


def test_k_1_documents_des_le_seuil(reglages, horloge):
    r = crise("registre")
    declarer(reglages, horloge, "vigilance")
    assert r.etat(reglages)["documents"] == []
    declarer(reglages, horloge.avancer(minutes=5), "alerte")
    assert r.etat(reglages)["documents"] == REFERENCE_CRISE["documents"]


# ------------------------------------------------------------------ K-2


def test_k_2_declencheurs_communs_par_defaut(reglages):
    m = crise("modes")
    assert m.declencheurs("alerte", reglages) == [
        "deuxieme_domaine",
        "visible_exterieur",
        "analyse_sans_resolution",
        "horloge_legale",
    ]
    assert m.declencheurs("vigilance", reglages) == [
        "signal_faible",
        "un_seul_domaine",
        "reversible",
    ]
    assert m.declencheurs("crise", reglages) == [
        "enjeux_depassent",
        "irreversible_proche",
    ]
    assert m.declencheurs("crise_majeure", reglages) == [
        "plusieurs_domaines",
        "autorites_exterieures",
        "enjeux_existentiels",
    ]


def test_k_2_declencheurs_du_scenario_ajoutes_sans_doublon(reglages):
    m = crise("modes")
    r = poser(
        reglages,
        "crise.scenarios",
        {
            "fuite": {
                "declencheurs": {"alerte": ["donnees_exposees", "visible_exterieur"]}
            }
        },
    )
    assert m.declencheurs("alerte", r, scenario="fuite") == [
        "deuxieme_domaine",
        "visible_exterieur",
        "analyse_sans_resolution",
        "horloge_legale",
        "donnees_exposees",
    ]
    assert "donnees_exposees" not in m.declencheurs("alerte", r)


def test_k_2_scenario_inconnu_refuse(reglages):
    m = crise("modes")
    with pytest.raises(m.ActeRefuse):
        m.declencheurs("alerte", reglages, scenario="inconnu")


@pytest.mark.parametrize(
    ("signaux", "attendu"),
    [
        ({"visible_exterieur"}, "alerte"),
        ({"signal_faible", "irreversible_proche"}, "crise"),
        ({"enjeux_existentiels"}, "crise_majeure"),
        (set(), "veille"),
        ({"pluie"}, "veille"),
    ],
)
def test_k_2_mode_conseille(reglages, signaux, attendu):
    assert crise("modes").mode_conseille(signaux, reglages) == attendu


def test_k_2_signaux_du_temps(reglages):
    m = crise("modes")
    assert m.signaux_du_temps(T0, T0 + timedelta(minutes=59), reglages) == set()
    assert m.signaux_du_temps(T0, T0 + timedelta(hours=1), reglages) == {
        "analyse_sans_resolution"
    }


# ------------------------------------------------------------------ K-3


def test_k_3_declaration_au_registre(reglages, horloge):
    entree = declarer(reglages, horloge, "alerte", chef_cellule="orchestrateur")
    assert entree["acte"] == "declaration"
    assert entree["ts"] == "2027-03-01T09:00:00Z"
    assert entree["mode"] == "alerte"
    assert entree["rang"] == 2
    assert entree["depuis"] == "veille"
    assert entree["auteur"] == "orchestrateur"
    assert entree["chef_cellule"] == "orchestrateur"
    assert entree["objectifs"] == ["contenir", "comprendre"]
    assert entree["declencheurs"] == ["visible_exterieur"]
    assert entree["scenario"] is None
    assert entree["allume"] == crise("modes").allume("alerte", reglages)
    assert entree["echeances"] == []
    assert entree["exercice"] is False
    fichier = dossier_crise(reglages) / "registre-modes.jsonl"
    lignes = fichier.read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in lignes] == [entree]
    assert crise("registre").lire(reglages) == [entree]


def test_k_3_declaration_au_flux(reglages, horloge):
    declarer(reglages, horloge, "alerte", auteur="eclaireur")
    flux = lignes_flux(reglages)
    assert len(flux) == 1
    ev = flux[0]
    assert ev["type"] == "crise.declaration"
    assert ev["statut"] == "alerte"
    assert ev["profil"] == "eclaireur"
    assert ev["source"] == "crise"
    assert datetime.fromisoformat(ev["ts"].replace("Z", "+00:00")) == T0


def test_k_3_dossier_par_defaut_et_reglage(tmp_path, horloge):
    r = crise("registre")
    reglages = reglages_pour(tmp_path)
    assert r.dossier(reglages) == tmp_path / "Empire" / "Crise"
    ailleurs = poser(reglages, "crise.dossier", str(tmp_path / "Ailleurs"))
    assert r.dossier(ailleurs) == tmp_path / "Ailleurs"
    declarer(ailleurs, horloge)
    assert (tmp_path / "Ailleurs" / "registre-modes.jsonl").is_file()
    assert not (tmp_path / "Empire" / "Crise").exists()


def test_k_3_etat(reglages, horloge):
    r = crise("registre")
    vide = r.etat(reglages)
    assert vide["mode"] == "veille" and vide["rang"] == 0 and vide["depuis"] is None
    declarer(reglages, horloge, "alerte", chef_cellule="poste")
    e = r.etat(reglages)
    assert e["mode"] == "alerte"
    assert e["rang"] == 2
    assert e["depuis"] == "2027-03-01T09:00:00Z"
    assert e["chef_cellule"] == "poste"
    assert e["allume"] == crise("modes").allume("alerte", reglages)


REFUS = {
    "mode inconnu": dict(mode="tempete"),
    "auteur vide": dict(auteur=""),
    "auteur hors forme": dict(auteur="un auteur"),
    "chef vide": dict(chef_cellule=""),
    "chef hors forme": dict(chef_cellule="a/b"),
    "objectifs vides": dict(objectifs=[]),
    "objectif vide": dict(objectifs=["contenir", ""]),
    "declencheurs vides": dict(declencheurs=[]),
    "declencheur non fixe": dict(declencheurs=["pluie"]),
    "declencheur d'un mode au-dessus": dict(
        mode="vigilance", declencheurs=["visible_exterieur"]
    ),
    "doute de deux niveaux": dict(mode="crise", declencheurs=["signal_faible"]),
    "horloge sous le seuil": dict(
        mode="vigilance", declencheurs=["signal_faible"], departs={"rgpd": T0}
    ),
    "regime inconnu": dict(departs={"inconnu": T0}),
    "adjoint manquant": dict(generaux_actifs=6),
}


@pytest.mark.parametrize("cas", sorted(REFUS))
def test_k_3_refus_sans_rien_ecrire(tmp_path, horloge, cas):
    reglages = reglages_pour(tmp_path)
    avant = releve(tmp_path)
    champs = dict(REFUS[cas])
    mode = champs.pop("mode", "alerte")
    with pytest.raises(crise("modes").ActeRefuse) as e:
        declarer(reglages, horloge, mode, **champs)
    assert e.value.raisons
    assert releve(tmp_path) == avant


@pytest.mark.parametrize("mode", ["alerte", "vigilance"])
def test_k_3_meme_mode_ou_plus_bas_refuse(tmp_path, horloge, mode):
    reglages = reglages_pour(tmp_path)
    declarer(reglages, horloge, "alerte")
    avant = releve(tmp_path)
    with pytest.raises(crise("modes").ActeRefuse):
        declarer(reglages, horloge.avancer(minutes=1), mode)
    assert releve(tmp_path) == avant


def test_k_3_toutes_les_raisons(reglages, horloge):
    with pytest.raises(crise("modes").ActeRefuse) as e:
        declarer(
            reglages, horloge, "alerte", auteur="", objectifs=[], declencheurs=["pluie"]
        )
    assert len(e.value.raisons) >= 3


def test_k_3_doute_un_niveau_au_dessus_accepte(reglages, horloge):
    entree = declarer(reglages, horloge, "crise", declencheurs=["deuxieme_domaine"])
    assert entree["mode"] == "crise"


def test_k_3_montee_directe_accepte(reglages, horloge):
    entree = declarer(
        reglages, horloge, "crise_majeure", declencheurs=["autorites_exterieures"]
    )
    assert entree["depuis"] == "veille" and entree["rang"] == 4


def test_k_3_adjoint(reglages, horloge):
    declarer(reglages, horloge, "vigilance", generaux_actifs=5)
    entree = declarer(
        reglages,
        horloge.avancer(minutes=1),
        "alerte",
        generaux_actifs=6,
        adjoint="eclaireur",
    )
    assert entree["mode"] == "alerte"


def test_k_3_registre_jamais_reecrit(reglages, horloge):
    fichier = dossier_crise(reglages) / "registre-modes.jsonl"
    declarer(reglages, horloge, "vigilance")
    un = fichier.read_bytes()
    declarer(
        reglages,
        horloge.avancer(minutes=10),
        "crise",
        declencheurs=["enjeux_depassent"],
    )
    deux = fichier.read_bytes()
    assert deux.startswith(un) and len(deux) > len(un)
    crise("registre").redescendre(
        "alerte", auteur="orchestrateur", raison="contenu", reglages=reglages,
        horloge=horloge.avancer(hours=2),
    )  # fmt: skip
    trois = fichier.read_bytes()
    assert trois.startswith(deux) and len(trois) > len(deux)


# ------------------------------------------------------------------ K-4


def test_k_4_redescente(reglages, horloge):
    r = crise("registre")
    declarer(reglages, horloge, "crise", declencheurs=["enjeux_depassent"])
    entree = r.redescendre(
        "alerte", auteur="orchestrateur", raison="la situation tient",
        reglages=reglages, horloge=horloge.avancer(hours=3),
    )  # fmt: skip
    assert entree["acte"] == "redescente"
    assert entree["ts"] == "2027-03-01T12:00:00Z"
    assert entree["mode"] == "alerte" and entree["rang"] == 2
    assert entree["depuis"] == "crise"
    assert entree["auteur"] == "orchestrateur"
    assert entree["raison"] == "la situation tient"
    assert entree["exercice"] is False
    assert r.etat(reglages)["mode"] == "alerte"
    ev = lignes_flux(reglages)[-1]
    assert ev["type"] == "crise.redescente" and ev["statut"] == "alerte"
    assert ev["profil"] == "orchestrateur" and ev["source"] == "crise"


@pytest.mark.parametrize(
    ("depuis", "vers", "champs"),
    [
        ("alerte", "alerte", {}),
        ("alerte", "crise", {}),
        ("crise", "veille", {"criteres_sortie": dict.fromkeys(CRITERES_SORTIE, True)}),
        ("crise_majeure", "vigilance", {}),
        ("crise", "alerte", {"raison": ""}),
        ("crise", "alerte", {"auteur": "deux mots"}),
    ],
)
def test_k_4_refus_sans_rien_ecrire(tmp_path, horloge, depuis, vers, champs):
    reglages = reglages_pour(tmp_path)
    declencheur = {"alerte": "visible_exterieur", "crise": "enjeux_depassent"}.get(
        depuis, "plusieurs_domaines"
    )
    declarer(reglages, horloge, depuis, declencheurs=[declencheur])
    avant = releve(tmp_path)
    valeurs = {"auteur": "orchestrateur", "raison": "une raison"} | champs
    with pytest.raises(crise("modes").ActeRefuse) as e:
        crise("registre").redescendre(
            vers, reglages=reglages, horloge=horloge.avancer(hours=1), **valeurs
        )
    assert e.value.raisons
    assert releve(tmp_path) == avant


def test_k_4_sortie_nomme_chaque_critere_manquant(reglages, horloge):
    r = crise("registre")
    declarer(reglages, horloge, "alerte")
    with pytest.raises(crise("modes").ActeRefuse) as e:
        r.redescendre("veille", auteur="orchestrateur", raison="fin", reglages=reglages,
                      horloge=horloge.avancer(hours=1))  # fmt: skip
    texte = " ".join(e.value.raisons)
    for critere in CRITERES_SORTIE:
        assert critere in texte
    presque = dict.fromkeys(CRITERES_SORTIE, True) | {"retex_date": False}
    with pytest.raises(crise("modes").ActeRefuse) as e:
        r.redescendre("veille", auteur="orchestrateur", raison="fin", reglages=reglages,
                      horloge=horloge, criteres_sortie=presque)  # fmt: skip
    assert "retex_date" in " ".join(e.value.raisons)
    assert "reste_confie" not in " ".join(e.value.raisons)


def test_k_4_sortie_acceptee(reglages, horloge):
    r = crise("registre")
    declarer(reglages, horloge, "alerte")
    tous = dict.fromkeys(CRITERES_SORTIE, True)
    entree = r.redescendre("veille", auteur="orchestrateur", raison="fin", reglages=reglages,
                           horloge=horloge.avancer(hours=5), criteres_sortie=tous)  # fmt: skip
    assert entree["mode"] == "veille" and entree["criteres_sortie"] == tous
    assert r.etat(reglages)["mode"] == "veille"
    assert r.etat(reglages)["depuis"] == "2027-03-01T14:00:00Z"


def test_k_4_veille_du_chef(reglages, horloge):
    r = crise("registre")
    assert r.veille_du_chef(reglages, T0) == {"releve_due": False, "fatigue": False}
    declarer(reglages, horloge, "alerte", chef_cellule="orchestrateur")
    assert r.veille_du_chef(reglages, T0 + timedelta(hours=3, minutes=59)) == {
        "releve_due": False,
        "fatigue": False,
    }
    assert r.veille_du_chef(reglages, T0 + timedelta(hours=4))["releve_due"] is True
    assert (
        r.veille_du_chef(reglages, T0 + timedelta(hours=16, minutes=59))["fatigue"]
        is False
    )
    assert r.veille_du_chef(reglages, T0 + timedelta(hours=17))["fatigue"] is True


# ------------------------------------------------------------------ K-5, le lancement


def test_k_5_calculateur_lance_par_le_scenario(reglages, horloge):
    r = poser(reglages, "crise.scenarios", {"fuite": {"horloges": ["rgpd"]}})
    entree = declarer(r, horloge, "alerte", scenario="fuite")
    assert entree["scenario"] == "fuite"
    assert entree["echeances"] == [
        {
            "regime": "rgpd",
            "jalon": "72h",
            "depart": "2027-03-01T09:00:00Z",
            "echeance": "2027-03-04T09:00:00Z",
        }
    ]
    flux = lignes_flux(r)
    assert [e["type"] for e in flux] == ["crise.declaration", "crise.calculateur"]
    assert flux[1]["statut"] == "rgpd"
    assert flux[1]["ts"] == flux[0]["ts"]


def test_k_5_depart_donne(reglages, horloge):
    depart = T0 - timedelta(hours=10)
    entree = declarer(reglages, horloge, "alerte", departs={"nis2": depart})
    assert [(e["regime"], e["jalon"], e["echeance"]) for e in entree["echeances"]] == [
        ("nis2", "24h", z(depart + timedelta(hours=24))),
        ("nis2", "72h", z(depart + timedelta(hours=72))),
        ("nis2", "1mois", "2027-03-28T23:00:00Z"),
    ]
    assert all(e["depart"] == z(depart) for e in entree["echeances"])


def test_k_5_sous_le_seuil_le_scenario_ne_lance_rien(reglages, horloge):
    r = poser(reglages, "crise.scenarios", {"fuite": {"horloges": ["rgpd"]}})
    entree = declarer(r, horloge, "vigilance", scenario="fuite")
    assert entree["echeances"] == []
    assert [e["type"] for e in lignes_flux(r)] == ["crise.declaration"]


# ------------------------------------------------------------------ K-9


def test_k_9_exercice_a_part(reglages, horloge):
    r = crise("registre")
    entree = declarer(reglages, horloge, "alerte", exercice=True)
    assert entree["exercice"] is True
    assert (dossier_crise(reglages) / "registre-exercice.jsonl").is_file()
    assert not (dossier_crise(reglages) / "registre-modes.jsonl").exists()
    assert r.etat(reglages)["mode"] == "veille"
    assert r.etat(reglages, exercice=True)["mode"] == "alerte"
    assert lignes_flux(reglages)[-1]["source"] == "crise-exercice"
    declarer(reglages, horloge.avancer(minutes=5), "vigilance")
    assert r.etat(reglages, exercice=True)["mode"] == "alerte"
    assert r.etat(reglages)["mode"] == "vigilance"
    assert lignes_flux(reglages)[-1]["source"] == "crise"
    assert len(r.lire(reglages)) == 1 and len(r.lire(reglages, exercice=True)) == 1


def test_k_9_redescente_d_exercice(reglages, horloge):
    r = crise("registre")
    declarer(reglages, horloge, "alerte", exercice=True)
    entree = r.redescendre("vigilance", auteur="orchestrateur", raison="fin du jeu",
                           reglages=reglages, horloge=horloge.avancer(hours=1),
                           exercice=True)  # fmt: skip
    assert entree["exercice"] is True
    assert r.etat(reglages, exercice=True)["mode"] == "vigilance"
    assert lignes_flux(reglages)[-1]["source"] == "crise-exercice"
