"""A1-1 à A1-9 : l'instantané d'orion, source par source (R51, R53).

Spécification : `[source privée]` de la campagne. Le module
`empire_harnais.orion.sources` est importé à l'appel.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta

import pytest
import yaml

from empire_harnais import config

from . import montage_fin_a1 as M

CLES_SOURCE = {"statut", "lu_a", "heure", "age_s", "valeur", "raison"}


def table_prix(tmp_path, entree: float = 2.0, sortie: float = 10.0):
    chemin = tmp_path / f"prix-{entree}-{sortie}.yaml"
    chemin.write_text(
        yaml.safe_dump({"prix": {"m-a": {"entree": entree, "sortie": sortie}}}),
        encoding="utf-8",
    )
    return str(chemin)


def scene_flux(tmp_path, avec_veille: bool = False):
    lignes = [
        {"ts": M.ts(50), "type": "outil", "statut": "ok", "profil": "p1",
         "outil": "terminal", "source": "post_tool_call"},
        {"ts": M.ts(40), "type": "appel_modele", "statut": "ok", "profil": "p1",
         "modele": "m-a", "tokens_entree": 1000, "tokens_sortie": 500,
         "source": "post_api_request"},
        {"ts": M.ts(30), "type": "appel_modele", "statut": "ok", "profil": "p2",
         "modele": "inconnu-x", "tokens_entree": 10, "tokens_sortie": 5,
         "source": "post_api_request"},
        {"ts": M.ts(20), "type": "appel_modele", "profil": "p1", "modele": "m-a",
         "tokens_entree": 0, "tokens_sortie": 0, "cout_usd": 0.25, "source": "x"},
        {"ts": M.ts(15), "type": "porte", "statut": "bloque", "board": "default",
         "carte": "t1", "porte": "P4", "source": "pre_tool_call"},
        {"ts": M.ts(10), "type": "porte", "statut": "bloque", "board": "default",
         "carte": "t1", "porte": "P7", "source": "pre_tool_call"},
        "pas du json",
        "[1, 2]",
        "",
        {"ts": M.ts(5), "statut": "x", "source": "s"},
    ]  # fmt: skip
    M.ecrire_flux(tmp_path, M.JOUR, lignes)
    if avec_veille:
        veille = M.MAINTENANT - timedelta(days=1)
        M.ecrire_flux(
            tmp_path,
            M.VEILLE,
            [
                {
                    "ts": M.ts(60, veille),
                    "type": "outil",
                    "profil": "p3",
                    "source": "a",
                },
                {
                    "ts": M.ts(50, veille),
                    "type": "outil",
                    "profil": "p3",
                    "source": "a",
                },
            ],
        )


VALEUR_FLUX = {
    "jours": [M.JOUR.isoformat()],
    "evenements": 7,
    "illisibles": 2,
    "par_type": {"outil": 1, "appel_modele": 3, "porte": 2, "?": 1},
    "appels_modele": 3,
    "tokens_entree": 1010,
    "tokens_sortie": 505,
    "cout_usd": 0.257,
    "appels_sans_cout": 1,
    "par_profil": {
        "p1": {"appels_modele": 2, "tokens_entree": 1000, "tokens_sortie": 500,
               "cout_usd": 0.257},
        "p2": {"appels_modele": 1, "tokens_entree": 10, "tokens_sortie": 5,
               "cout_usd": 0.0},
    },
    "portes": {"default/t1": "P7"},
}  # fmt: skip


def scene_tableau(tmp_path, nom: str = "default"):
    db = M.board(tmp_path, nom)
    M.carte(
        db,
        "t1",
        statut="running",
        assigne="p1",
        titre="Écrire le rapport",
        corps="CORPS-JAMAIS-LU",
        cree=M.epoque(600),
        debut=M.epoque(500),
        projet="proj-a",
        tenant="quete-1",
    )
    M.carte(
        db,
        "t2",
        statut="blocked",
        assigne=None,
        titre="Choisir la date",
        cree=M.epoque(590),
        genre_blocage="needs_input",
    )
    M.carte(
        db,
        "t3",
        statut="triage",
        assigne=None,
        titre=f"Clé {M.faux_secret()} à tourner",
        cree=M.epoque(580),
    )
    M.carte(
        db, "t4", statut="done", assigne="p1", cree=M.epoque(570), fin=M.epoque(100)
    )
    M.carte(db, "t5", statut="archived", assigne="p1", cree=M.epoque(560))
    M.carte(
        db,
        "t6",
        statut="blocked",
        assigne="p2",
        cree=M.epoque(550),
        genre_blocage="dependency",
    )
    M.evenement_carte(db, "t1", "commented", M.epoque(30))
    return db  # fmt: skip


def item(ident, titre, statut, assigne, projet=None, tenant=None, porte=None):
    return {"id": ident, "titre": titre, "statut": statut, "assigne": assigne,
            "projet": projet, "tenant": tenant, "porte": porte}  # fmt: skip


LISTE = [
    item("t1", "Écrire le rapport", "running", "p1", "proj-a", "quete-1", "P7"),
    item("t2", "Choisir la date", "blocked", None),
    item("t3", "Clé [masqué] à tourner", "triage", None),
    item("t6", "Une carte", "blocked", "p2"),
]
VALEUR_TABLEAU = {
    "cartes": 6,
    "ouvertes": 4,
    "par_statut": {"running": 1, "blocked": 2, "triage": 1, "done": 1, "archived": 1},
    "par_assigne": {"p1": 1, "sans_assigne": 2, "p2": 1},
    "attente": [
        {
            "id": "t2",
            "titre": "Choisir la date",
            "statut": "blocked",
            "raison": "needs_input",
        },
        {
            "id": "t3",
            "titre": "Clé [masqué] à tourner",
            "statut": "triage",
            "raison": "triage",
        },
    ],
    "liste": LISTE,
}


# ---------------------------------------------------------------- A1-1


def test_a1_1_tout_absent_rien_ne_leve(tmp_path):
    reg = M.reglages(tmp_path)
    inst = M.instant(reg)
    assert inst["format"] == 1
    assert M.heure(inst["genere_le"]) == M.MAINTENANT.replace(microsecond=0)
    assert list(inst["sources"]) == [
        "flux",
        "tableau:default",
        "pulse",
        "armurerie",
        "personnel",
    ]
    for nom, src in inst["sources"].items():
        assert set(src) == CLES_SOURCE, nom
        assert src["statut"] == "coupee", nom
        assert src["valeur"] is None, nom
        assert isinstance(src["raison"], str) and 0 < len(src["raison"]) <= 200, nom
        assert src["lu_a"] == inst["genere_le"], nom
    json.dumps(inst)


def test_a1_1_l_ordre_avec_les_couts_et_deux_boards(tmp_path):
    reg = M.reglages(tmp_path, {"boards": ["default", "b2"],
                                "couts": {"fichier": str(tmp_path / "c.jsonl")}})  # fmt: skip
    noms = list(M.instant(reg)["sources"])
    assert noms == ["flux", "tableau:default", "tableau:b2", "couts", "pulse",
                    "armurerie", "personnel"]  # fmt: skip


def test_a1_1_les_cles_de_chaque_source_lisible(tmp_path):
    scene_flux(tmp_path)
    scene_tableau(tmp_path)
    inst = M.instant(M.reglages(tmp_path, {"prix": table_prix(tmp_path)}))
    for nom in ("flux", "tableau:default"):
        src = inst["sources"][nom]
        assert set(src) == CLES_SOURCE
        assert src["raison"] is None
        assert isinstance(src["age_s"], int)


# ---------------------------------------------------------------- A1-2


def test_a1_2_peremption_du_flux_a_deux_valeurs(tmp_path):
    scene_flux(tmp_path)
    prix = table_prix(tmp_path)
    ok = M.instant(M.reglages(tmp_path, {"prix": prix}))["sources"]["flux"]
    assert ok["statut"] == "ok"
    assert ok["age_s"] == 300
    assert M.heure(ok["heure"]) == M.MAINTENANT - timedelta(minutes=5)
    vieux = M.instant(
        M.reglages(tmp_path, {"prix": prix, "peremption_s": {"flux": 60}})
    )["sources"]["flux"]
    assert vieux["statut"] == "perimee"
    assert vieux["valeur"] == ok["valeur"]
    assert vieux["raison"] is None


def test_a1_2_peremption_du_tableau_a_deux_valeurs(tmp_path):
    scene_tableau(tmp_path)
    a = M.instant(M.reglages(tmp_path))["sources"]["tableau:default"]
    assert a["statut"] == "ok" and a["age_s"] == 1800
    b = M.instant(M.reglages(tmp_path, {"peremption_s": {"tableau": 60}}))
    assert b["sources"]["tableau:default"]["statut"] == "perimee"


def test_a1_2_flux_sans_evenement_perime_sans_heure(tmp_path):
    M.dossier_flux(tmp_path).mkdir(parents=True)
    src = M.instant(M.reglages(tmp_path))["sources"]["flux"]
    assert src["statut"] == "perimee"
    assert src["heure"] is None and src["age_s"] is None
    assert src["valeur"]["evenements"] == 0
    assert src["valeur"]["jours"] == []
    sans = M.instant(M.reglages(tmp_path, {"peremption_s": {"flux": None}}))
    assert sans["sources"]["flux"]["statut"] == "ok"


def test_a1_2_une_source_coupee_ne_touche_pas_les_autres(tmp_path):
    scene_flux(tmp_path)
    M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(M.ts(60)))
    reg = M.reglages(
        tmp_path, {"prix": table_prix(tmp_path), "boards": ["default", "absent"]}
    )
    scene_tableau(tmp_path)
    src = M.instant(reg)["sources"]
    assert src["tableau:absent"]["statut"] == "coupee"
    assert src["tableau:absent"]["valeur"] is None
    assert src["tableau:default"]["valeur"] == VALEUR_TABLEAU
    assert src["flux"]["valeur"] == VALEUR_FLUX
    assert src["pulse"]["statut"] == "ok"


def test_a1_2_age_nul_pour_une_heure_future(tmp_path):
    M.ecrire_flux(tmp_path, M.JOUR, [{"ts": M.ts(-10), "type": "outil", "source": "a"}])
    src = M.instant(M.reglages(tmp_path))["sources"]["flux"]
    assert src["age_s"] == 0 and src["statut"] == "ok"


# ---------------------------------------------------------------- A1-3


def test_a1_3_le_flux_chiffre_par_chiffre(tmp_path):
    scene_flux(tmp_path)
    src = M.instant(M.reglages(tmp_path, {"prix": table_prix(tmp_path)}))["sources"][
        "flux"
    ]
    assert src["valeur"] == VALEUR_FLUX


def test_a1_3_les_jours_a_deux_valeurs(tmp_path):
    scene_flux(tmp_path, avec_veille=True)
    prix = table_prix(tmp_path)
    un = M.instant(M.reglages(tmp_path, {"prix": prix}))["sources"]["flux"]["valeur"]
    deux = M.instant(M.reglages(tmp_path, {"prix": prix, "flux": {"jours": 2}}))[
        "sources"
    ]["flux"]["valeur"]
    assert un["jours"] == [M.JOUR.isoformat()]
    assert deux["jours"] == [M.VEILLE.isoformat(), M.JOUR.isoformat()]
    assert deux["evenements"] == un["evenements"] + 2
    assert deux["par_type"]["outil"] == un["par_type"]["outil"] + 2


def test_a1_3_la_table_des_prix_a_deux_valeurs(tmp_path):
    scene_flux(tmp_path)
    sans = M.instant(M.reglages(tmp_path))["sources"]["flux"]["valeur"]
    assert sans["appels_sans_cout"] == 2
    assert sans["cout_usd"] == pytest.approx(0.25, abs=1e-9)
    double = M.instant(M.reglages(tmp_path, {"prix": table_prix(tmp_path, 4.0, 20.0)}))[
        "sources"
    ]["flux"]["valeur"]
    assert double["appels_sans_cout"] == 1
    assert double["cout_usd"] == pytest.approx(0.264, abs=1e-9)
    assert double["par_profil"]["p1"]["cout_usd"] == pytest.approx(0.264, abs=1e-9)


def test_a1_3_flux_absent_coupe(tmp_path):
    src = M.instant(M.reglages(tmp_path))["sources"]["flux"]
    assert src["statut"] == "coupee" and src["valeur"] is None


# ---------------------------------------------------------------- A1-4


def test_a1_4_le_tableau_chiffre_par_chiffre(tmp_path):
    scene_flux(tmp_path)
    scene_tableau(tmp_path)
    src = M.instant(M.reglages(tmp_path, {"prix": table_prix(tmp_path)}))["sources"]
    tab = src["tableau:default"]
    assert tab["valeur"] == VALEUR_TABLEAU
    assert M.heure(tab["heure"]).timestamp() == M.epoque(30)


def test_a1_4_aucune_colonne_de_contenu(tmp_path):
    scene_tableau(tmp_path)
    texte = json.dumps(M.instant(M.reglages(tmp_path)), ensure_ascii=False)
    for marque in ("CORPS-JAMAIS-LU", "RESULTAT-JAMAIS-LU", "CHARGE-JAMAIS-LUE"):
        assert marque not in texte


def test_a1_4_la_base_reste_intacte(tmp_path):
    db = scene_tableau(tmp_path)
    avant = hashlib.sha256(db.read_bytes()).hexdigest()
    M.instant(M.reglages(tmp_path))
    assert hashlib.sha256(db.read_bytes()).hexdigest() == avant


def test_a1_4_les_boards_a_deux_valeurs(tmp_path):
    scene_tableau(tmp_path)
    db2 = M.board(tmp_path, "b2")
    M.carte(db2, "u1", statut="ready", assigne="p9", cree=M.epoque(20))
    un = M.instant(M.reglages(tmp_path))["sources"]
    assert "tableau:b2" not in un
    deux = M.instant(M.reglages(tmp_path, {"boards": ["default", "b2"]}))["sources"]
    assert deux["tableau:b2"]["valeur"]["par_assigne"] == {"p9": 1}
    socle = M.instant(M.reglages(tmp_path, boards={"production": ["b2"]}))["sources"]
    assert [n for n in socle if n.startswith("tableau:")] == ["tableau:b2"]


def test_a1_4_titre_max_a_deux_valeurs(tmp_path):
    scene_tableau(tmp_path)
    court = M.instant(M.reglages(tmp_path, {"tableau": {"titre_max": 8}}))
    liste = court["sources"]["tableau:default"]["valeur"]["liste"]
    assert liste[0]["titre"] == "Écrire l"
    assert all(len(x["titre"]) <= 8 for x in liste)
    assert liste[2]["titre"] == "Clé [mas"


def test_a1_4_max_cartes_a_deux_valeurs(tmp_path):
    scene_tableau(tmp_path)
    un = M.instant(M.reglages(tmp_path, {"tableau": {"max_cartes": 1}}))
    val = un["sources"]["tableau:default"]["valeur"]
    assert [x["id"] for x in val["liste"]] == ["t1"]
    assert val["ouvertes"] == 4
    assert len(val["attente"]) == 2


def test_a1_4_board_vide_sans_heure(tmp_path):
    M.board(tmp_path)
    src = M.instant(M.reglages(tmp_path))["sources"]["tableau:default"]
    assert src["heure"] is None and src["statut"] == "ok"
    assert src["valeur"]["cartes"] == 0 and src["valeur"]["liste"] == []


def test_a1_4_base_illisible_coupe(tmp_path):
    chemin = M.base_du_board(tmp_path, "default")
    chemin.parent.mkdir(parents=True)
    chemin.write_bytes(b"ceci n'est pas une base sqlite" * 50)
    src = M.instant(M.reglages(tmp_path))["sources"]["tableau:default"]
    assert src["statut"] == "coupee" and src["valeur"] is None


# ---------------------------------------------------------------- A1-5


def ecrire_couts(tmp_path, lignes):
    fichier = tmp_path / "couts.jsonl"
    fichier.write_text(
        "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lignes),
        encoding="utf-8",
    )
    return str(fichier)


LIGNE_COUTS = {
    "ts": M.ts(30), "key_usage": {"x": 1}, "hermes_est_today": 1.5,
    "or_real_today": 2.25, "rate_per_h": 0.1, "note": "texte", "actif": True,
}  # fmt: skip


def test_a1_5_sans_fichier_aucune_source(tmp_path):
    assert "couts" not in M.instant(M.reglages(tmp_path))["sources"]


def test_a1_5_la_derniere_ligne_lisible(tmp_path):
    fichier = ecrire_couts(
        tmp_path, [{"ts": M.ts(90), "rate_per_h": 9.0}, LIGNE_COUTS, "cassée{"]
    )
    src = M.instant(M.reglages(tmp_path, {"couts": {"fichier": fichier}}))["sources"][
        "couts"
    ]
    assert src["valeur"] == {
        "hermes_est_today": 1.5,
        "or_real_today": 2.25,
        "rate_per_h": 0.1,
    }
    assert M.heure(src["heure"]) == M.MAINTENANT - timedelta(minutes=30)
    assert src["statut"] == "ok" and src["age_s"] == 1800


def test_a1_5_champs_a_deux_valeurs(tmp_path):
    fichier = ecrire_couts(tmp_path, [LIGNE_COUTS])
    reg = M.reglages(
        tmp_path, {"couts": {"fichier": fichier, "champs": ["or_real_today", "note"]}}
    )
    assert M.instant(reg)["sources"]["couts"]["valeur"] == {"or_real_today": 2.25}


def test_a1_5_heure_en_secondes(tmp_path):
    fichier = ecrire_couts(tmp_path, [{"ts": M.epoque(45), "a": 1}])
    src = M.instant(M.reglages(tmp_path, {"couts": {"fichier": fichier}}))["sources"][
        "couts"
    ]
    assert M.heure(src["heure"]).timestamp() == M.epoque(45)
    assert src["valeur"] == {"a": 1}


def test_a1_5_fichier_absent_ou_illisible_coupe(tmp_path):
    absent = M.instant(
        M.reglages(tmp_path, {"couts": {"fichier": str(tmp_path / "non.jsonl")}})
    )
    assert absent["sources"]["couts"]["statut"] == "coupee"
    casse = ecrire_couts(tmp_path, ["{", "pas du json"])
    illisible = M.instant(M.reglages(tmp_path, {"couts": {"fichier": casse}}))
    assert illisible["sources"]["couts"]["statut"] == "coupee"
    assert illisible["sources"]["couts"]["valeur"] is None


# ---------------------------------------------------------------- A1-6


def test_a1_6_pulse_et_armurerie_aux_lieux_par_defaut(tmp_path):
    M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(M.ts(60)))
    arm = M.ecrire_json(M.lieu_armurerie(tmp_path), M.catalogue_armurerie())
    t = M.date_fichier(arm, 90)
    src = M.instant(M.reglages(tmp_path))["sources"]
    assert src["pulse"]["valeur"] == {
        "total": 7, "par_categorie": {"cron_hermes": 4, "launchagents": 3}, "a_qualifier": 2,
    }  # fmt: skip
    assert M.heure(src["pulse"]["heure"]) == M.MAINTENANT - timedelta(minutes=60)
    assert src["armurerie"]["valeur"] == {
        "total": 11, "par_type": {"skill": 7, "outil": 4}, "profils": 3, "anomalies": 1,
    }  # fmt: skip
    assert abs(M.heure(src["armurerie"]["heure"]).timestamp() - t) < 1.5
    assert src["armurerie"]["age_s"] in (5399, 5400)


def test_a1_6_pulse_sans_heure_prend_la_date_du_fichier(tmp_path):
    fichier = M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(None))
    t = M.date_fichier(fichier, 30)
    src = M.instant(M.reglages(tmp_path))["sources"]["pulse"]
    assert abs(M.heure(src["heure"]).timestamp() - t) < 1.5


def test_a1_6_les_lieux_a_deux_valeurs(tmp_path):
    ailleurs_p = M.ecrire_json(tmp_path / "x" / "p.json", M.catalogue_pulse(M.ts(1)))
    ailleurs_a = M.ecrire_json(tmp_path / "x" / "a.json", M.catalogue_armurerie())
    defaut = M.instant(M.reglages(tmp_path))["sources"]
    assert defaut["pulse"]["statut"] == "coupee"
    assert defaut["armurerie"]["statut"] == "coupee"
    reg = M.reglages(
        tmp_path,
        {"catalogues": {"pulse": str(ailleurs_p), "armurerie": str(ailleurs_a)}},
    )
    regle = M.instant(reg)["sources"]
    assert regle["pulse"]["valeur"]["total"] == 7
    assert regle["armurerie"]["valeur"]["total"] == 11


def test_a1_6_catalogue_illisible_ou_sans_resume_coupe(tmp_path):
    M.lieu_pulse(tmp_path).parent.mkdir(parents=True)
    M.lieu_pulse(tmp_path).write_text("{ pas du json", encoding="utf-8")
    M.ecrire_json(M.lieu_armurerie(tmp_path), {"format": 1, "profils": []})
    src = M.instant(M.reglages(tmp_path))["sources"]
    assert src["pulse"]["statut"] == "coupee"
    assert src["armurerie"]["statut"] == "coupee"


def test_a1_6_peremption_des_catalogues(tmp_path):
    M.ecrire_json(M.lieu_pulse(tmp_path), M.catalogue_pulse(M.ts(60 * 72)))
    src = M.instant(M.reglages(tmp_path))["sources"]["pulse"]
    assert src["statut"] == "perimee"


# ---------------------------------------------------------------- A1-7

FICHE = {
    "cas": "CAS-TIERS-DUPONT", "horodatage": "2026-11-17T10:00:00+01:00",
    "verdict": "VERDICT-INTIME", "manquants": ["PIECE-SECRETE"],
    "fiche": "/quelque/part/FICHE-PRIVEE.md",
}  # fmt: skip


def test_a1_7_un_compteur_et_rien_d_autre(tmp_path):
    M.registre_personnel(tmp_path, [FICHE, dict(FICHE, cas="AUTRE-CAS")])
    inst = M.instant(M.reglages(tmp_path))
    src = inst["sources"]["personnel"]
    assert src["valeur"] == {"fiches": 2}
    assert src["statut"] == "ok" and src["heure"] == src["lu_a"] and src["age_s"] == 0
    texte = json.dumps(inst, ensure_ascii=False)
    for marque in ("CAS-TIERS-DUPONT", "AUTRE-CAS", "VERDICT-INTIME", "PIECE-SECRETE",
                   "FICHE-PRIVEE", str(tmp_path / "personnel")):  # fmt: skip
        assert marque not in texte


def test_a1_7_registre_absent_zero(tmp_path):
    (tmp_path / "personnel").mkdir()
    src = M.instant(M.reglages(tmp_path))["sources"]["personnel"]
    assert src["valeur"] == {"fiches": 0} and src["statut"] == "ok"


def test_a1_7_dossier_absent_coupe_sans_chemin(tmp_path):
    src = M.instant(M.reglages(tmp_path))["sources"]["personnel"]
    assert src["statut"] == "coupee"
    assert str(tmp_path / "personnel") not in src["raison"]


def test_a1_7_module_personnel_inactif(tmp_path):
    M.registre_personnel(tmp_path, [FICHE])
    reg = M.reglages(tmp_path, personnel={"actif": False})
    assert "personnel" not in M.instant(reg)["sources"]


# ---------------------------------------------------------------- A1-8


def test_a1_8_aucun_secret_nulle_part(tmp_path):
    secret = M.faux_secret()
    scene_tableau(tmp_path)
    M.ecrire_flux(tmp_path, M.JOUR, [{"ts": M.ts(3), "type": secret, "source": "a"}])
    fichier = ecrire_couts(tmp_path, [dict(LIGNE_COUTS, note=secret)])
    inst = M.instant(M.reglages(tmp_path, {"couts": {"fichier": fichier}}))
    texte = json.dumps(inst, ensure_ascii=False)
    for motif in config.SOCLE["secrets"]["motifs"]:
        assert not re.search(motif, texte), motif
    assert inst["sources"]["flux"]["valeur"]["par_type"] == {"[masqué]": 1}


# ---------------------------------------------------------------- A1-9


@pytest.mark.parametrize(
    ("ajout", "cle"),
    [
        ({"flux": {"jours": 0}}, "orion.flux.jours"),
        ({"flux": {"jours": True}}, "orion.flux.jours"),
        ({"flux": {"jours": "2"}}, "orion.flux.jours"),
        ({"tableau": {"titre_max": 0}}, "orion.tableau.titre_max"),
        ({"tableau": {"max_cartes": 2.5}}, "orion.tableau.max_cartes"),
        ({"peremption_s": {"flux": -5}}, "orion.peremption_s.flux"),
        ({"peremption_s": {"pulse": "x"}}, "orion.peremption_s.pulse"),
    ],
)
def test_a1_9_reglage_refuse_nomme_la_cle(tmp_path, ajout, cle):
    with pytest.raises(config.ReglagesInvalides) as exc:
        M.instant(M.reglages(tmp_path, ajout))
    assert cle in str(exc.value)


def test_a1_9_reglages_partiels_prennent_les_defauts(tmp_path):
    scene_tableau(tmp_path)
    reg = M.reglages(tmp_path)
    del reg["orion"]
    inst = M.instant(reg)
    assert list(inst["sources"])[:2] == ["flux", "tableau:default"]
    assert inst["sources"]["tableau:default"]["valeur"] == dict(
        VALEUR_TABLEAU, liste=[dict(x, porte=None) for x in LISTE]
    )
