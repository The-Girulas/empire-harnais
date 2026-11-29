"""Paquet E de la fin : l'évaluateur à une sortie de modèle, réelle ou simulée (R46 ; EX-252,
EX-347).

Critères : [source privée] du dépôt de la campagne, E-1 (pour `selection`) et E-9 à
E-19. Les réglages passent par un dictionnaire, jamais par `charger()`. L'index, le rapport d'usage
et le dossier de Hermes sont synthétiques, sous `tmp_path` : aucun appel réel, aucun modèle joué.
Le module s'importe dans chaque test : son absence rend chaque test rouge.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import valider as valider_flux

RACINE = Path(__file__).resolve().parents[2]
EVALUATEUR = RACINE / "src" / "empire_harnais" / "evaluateur"
PARIS = timezone(timedelta(hours=1))
MAINTENANT = datetime(2026, 11, 18, 13, 0, 0, tzinfo=PARIS)
INTERDITS = (
    "subprocess",
    "socket",
    "urllib",
    "http",
    "requests",
    "httpx",
    "hermes_cli",
)


def se():
    return importlib.import_module("empire_harnais.evaluateur.selection")


def reglages(
    tmp_path: Path, *, selection=None, index=None, recommandation=None, **autres
):
    r = {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "hermes": str(tmp_path / "hermes"),
            "flux": str(tmp_path / "flux"),
        },
        "modeles": {
            "selection": {
                "critere": "qualite_prix",
                "origine": "toute",
                "index": {"source": "artificial_analysis", "pondere_par_usage": True,
                          "fichier": None},
                **(selection or {}),
            }
        },
        "evaluateur": {
            "index": {"poids_par": "jetons", "signaux": {}, "signaux_defaut": ["aa"],
                      **(index or {})},
            "recommandation": {"marge_note": 5, **(recommandation or {})},
        },
        "banc": {"armes": ["juriste", "forge"]},
        "profils": {"suffixe_essai": "-essai"},
    }  # fmt: skip
    for cle, valeur in autres.items():
        r[cle] = valeur
    return r


MODELES = {
    "a/fort": {"signaux": {"aa": 80, "code": 60}, "prix": {"entree": 3, "sortie": 15},
               "contexte": 200000, "origine": "us"},
    "b/moyen": {"signaux": {"aa": 60, "code": 50}, "prix": {"entree": 1, "sortie": 2},
                "contexte": 128000, "origine": "cn"},
    "c/faible": {"signaux": {"aa": 40, "code": 20}, "prix": {"entree": 0.1, "sortie": 0.5},
                 "contexte": 64000, "origine": "cn"},
    "d/sans-prix": {"signaux": {"aa": 70}, "prix": {}, "contexte": 100000, "origine": "cn"},
    "e/econome": {"signaux": {"aa": 55, "code": 30}, "prix": {"entree": 0.2, "sortie": 0.4},
                  "contexte": 64000, "origine": "cn"},
}  # fmt: skip


def index_de(modeles=None, releve="2026-11-18") -> dict:
    return {"releve": releve, "modeles": copy.deepcopy(modeles or MODELES)}


def ecrire_index(tmp_path: Path, donnees, nom="index.json") -> Path:
    fichier = tmp_path / "index" / nom
    fichier.parent.mkdir(parents=True, exist_ok=True)
    texte = donnees if isinstance(donnees, str) else json.dumps(donnees)
    fichier.write_text(texte, encoding="utf-8")
    return fichier


def agg(appels, entree, sortie, cout, entree_max, modeles) -> dict:
    return {
        "appels": appels, "tokens_entree": entree, "tokens_sortie": sortie,
        "appels_sans_tokens": 0, "cout_usd": cout, "appels_sans_cout": 0,
        "entree_max": entree_max, "modeles": dict(modeles),
    }  # fmt: skip


def rapport_usage(par_type=None, semaine_complete=True) -> dict:
    par_type = par_type or {
        "veille": agg(100, 1_000_000, 100_000, 2.0, 50_000, {"b/moyen": 100}),
        "juridique": agg(10, 2_000_000, 200_000, 8.0, 150_000, {"a/fort": 10}),
    }
    return {
        "debut": "2026-11-10T12:00:00+01:00", "fin": "2026-11-17T12:00:00+01:00",
        "genere": "2026-11-17T13:00:00+01:00", "jours": 7.0,
        "semaine_complete": semaine_complete,
        "usage": {"total": {}, "par_type": par_type, "par_profil": {}, "par_type_profil": {}},
        "recoupement": {"concorde": None},
    }  # fmt: skip


def imports_de(chemin: Path) -> set[str]:
    arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    noms: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            noms.update(a.name.split(".")[0] for a in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            noms.add(noeud.module.split(".")[0])
    return noms


# ------------------------------------------------------------------ E-1


def test_e1_selection_expose_ses_noms():
    module = se()
    for nom in (
        "charger_index", "sorties", "notes", "poids", "score_pondere", "frontiere",
        "recommander", "planifier_rejeu", "ecrire_plan_rejeu", "empreintes_config",
        "evaluer", "ecrire_rapport_evaluation", "evenement_evaluation",
    ):  # fmt: skip
        assert hasattr(module, nom), nom


def test_e1_selection_n_importe_rien_qui_lance_ou_sorte():
    se()
    assert not imports_de(Path(se().__file__)) & set(INTERDITS)


# ------------------------------------------------------------------ E-9


def test_e9_l_index_lu(tmp_path):
    donnees = index_de()
    donnees["modeles"]["f/nu"] = {}
    fichier = ecrire_index(tmp_path, donnees)
    index = se().charger_index(reglages(tmp_path), fichier)
    assert index["releve"] == "2026-11-18"
    assert index["modeles"]["a/fort"]["signaux"] == {"aa": 80, "code": 60}
    assert index["modeles"]["a/fort"]["prix"] == {"entree": 3, "sortie": 15}
    assert index["modeles"]["a/fort"]["contexte"] == 200000
    assert index["modeles"]["b/moyen"]["origine"] == "cn"
    assert index["modeles"]["f/nu"] == {
        "signaux": {}, "prix": {}, "contexte": None, "origine": None,
    }  # fmt: skip


def test_e9_sans_chemin_la_cle_du_fichier(tmp_path):
    fichier = ecrire_index(tmp_path, index_de())
    r = reglages(tmp_path, selection={"index": {"fichier": str(fichier)}})
    assert set(se().charger_index(r)["modeles"]) == set(MODELES)


def test_e9_sans_chemin_ni_cle_refuse_et_nomme(tmp_path):
    with pytest.raises(ValueError) as erreur:
        se().charger_index(reglages(tmp_path))
    assert "modeles.selection.index.fichier" in str(erreur.value)


@pytest.mark.parametrize(
    "fautif, modele",
    [
        ("{pas du json", None),
        ({"releve": "x"}, None),
        ({"releve": "x", "modeles": {}}, None),
        ({"releve": "x", "modeles": {"a fort": {}}}, "a fort"),
        ({"releve": "x", "modeles": {"z/z": {"signaux": {"aa": "haut"}}}}, "z/z"),
        ({"releve": "x", "modeles": {"z/z": {"signaux": {"aa": math.inf}}}}, "z/z"),
        ({"releve": "x", "modeles": {"z/z": {"prix": {"entree": -1}}}}, "z/z"),
        ({"releve": "x", "modeles": {"z/z": {"contexte": 0}}}, "z/z"),
        ({"releve": "x", "modeles": {"z/z": {"contexte": 1.5}}}, "z/z"),
    ],
    ids=["illisible", "sans-modeles", "modeles-vide", "identifiant-hors-forme",
         "signal-texte", "signal-infini", "prix-negatif", "contexte-nul", "contexte-decimal"],
)  # fmt: skip
def test_e9_un_index_malforme_est_refuse_et_nomme(tmp_path, fautif, modele):
    fichier = ecrire_index(tmp_path, fautif)
    with pytest.raises(ValueError) as erreur:
        se().charger_index(reglages(tmp_path), fichier)
    assert str(fichier) in str(erreur.value)
    if modele:
        assert modele in str(erreur.value)


# ------------------------------------------------------------------ E-10


def test_e10_les_sorties_d_un_index_a_l_autre():
    avant = index_de({k: MODELES[k] for k in ("a/fort", "b/moyen")})
    apres = index_de()
    assert se().sorties(avant, apres) == ["c/faible", "d/sans-prix", "e/econome"]
    assert se().sorties(apres, apres) == []


# ------------------------------------------------------------------ E-11


def test_e11_les_notes_et_les_couts_par_type(tmp_path):
    n = se().notes(index_de(), rapport_usage(), reglages(tmp_path))
    assert set(n) == {"veille", "juridique"}
    veille = n["veille"]
    assert set(veille) == set(MODELES)
    assert veille["a/fort"]["note"] == 100
    assert veille["b/moyen"]["note"] == 50
    assert veille["c/faible"]["note"] == 0
    assert veille["d/sans-prix"]["note"] == 75
    assert veille["e/econome"]["note"] == 37.5
    assert veille["a/fort"]["cout_usd"] == 4.5
    assert veille["b/moyen"]["cout_usd"] == 1.2
    assert veille["c/faible"]["cout_usd"] == 0.15
    assert veille["e/econome"]["cout_usd"] == 0.24
    assert veille["d/sans-prix"]["cout_usd"] is None
    assert [m for m in sorted(veille) if veille[m]["eligible"]] == [
        "a/fort", "b/moyen", "c/faible", "e/econome",
    ]  # fmt: skip
    assert any("prix absent" in x for x in veille["d/sans-prix"]["raisons"])


def test_e11_le_contexte_exige_par_type(tmp_path):
    donnees = index_de()
    donnees["modeles"]["e/econome"]["contexte"] = None
    juridique = se().notes(donnees, rapport_usage(), reglages(tmp_path))["juridique"]
    assert juridique["a/fort"]["eligible"] is True
    assert juridique["a/fort"]["cout_usd"] == 9.0
    assert juridique["b/moyen"]["eligible"] is False
    assert any("contexte insuffisant" in x for x in juridique["b/moyen"]["raisons"])
    assert any("contexte inconnu" in x for x in juridique["e/econome"]["raisons"])


def test_e11_deux_signaux_pour_un_type(tmp_path):
    r = reglages(tmp_path, index={"signaux": {"juridique": ["aa", "code"]}})
    n = se().notes(index_de(), rapport_usage(), r)
    juridique = n["juridique"]
    assert juridique["a/fort"]["note"] == 100
    assert juridique["b/moyen"]["note"] == 62.5
    assert juridique["c/faible"]["note"] == 0
    assert juridique["e/econome"]["note"] == 31.25
    assert juridique["d/sans-prix"]["note"] is None
    assert any("signal absent : code" in x for x in juridique["d/sans-prix"]["raisons"])
    assert n["veille"]["b/moyen"]["note"] == 50


def test_e11_l_origine_filtre_les_candidats(tmp_path):
    r = reglages(tmp_path, selection={"origine": "cn"})
    veille = se().notes(index_de(), rapport_usage(), r)["veille"]
    assert set(veille) == {"b/moyen", "c/faible", "d/sans-prix", "e/econome"}
    assert veille["d/sans-prix"]["note"] == 100
    assert veille["b/moyen"]["note"] == pytest.approx(66.6667, abs=1e-4)
    assert veille["e/econome"]["note"] == 50
    assert veille["c/faible"]["note"] == 0


def test_e11_des_signaux_tous_egaux_valent_un(tmp_path):
    egaux = {k: {**v, "signaux": {"aa": 42}} for k, v in MODELES.items()}
    veille = se().notes(index_de(egaux), rapport_usage(), reglages(tmp_path))["veille"]
    assert {m: x["note"] for m, x in veille.items()} == {m: 100 for m in MODELES}


# ------------------------------------------------------------------ E-12


@pytest.mark.parametrize(
    "poids_par, attendu",
    [
        ("jetons", {"veille": 1 / 3, "juridique": 2 / 3}),
        ("appels", {"veille": 10 / 11, "juridique": 1 / 11}),
        ("cout", {"veille": 0.2, "juridique": 0.8}),
    ],
)
def test_e12_les_poids_suivent_la_mesure(tmp_path, poids_par, attendu):
    p = se().poids(rapport_usage(), reglages(tmp_path, index={"poids_par": poids_par}))
    assert p == pytest.approx(attendu, abs=1e-9)
    assert sum(p.values()) == pytest.approx(1, abs=1e-9)


def test_e12_sans_ponderation_des_poids_egaux(tmp_path):
    r = reglages(tmp_path, selection={"index": {"pondere_par_usage": False}})
    assert se().poids(rapport_usage(), r) == pytest.approx(
        {"veille": 0.5, "juridique": 0.5}
    )


def test_e12_une_mesure_nulle_des_poids_egaux(tmp_path):
    nul = rapport_usage({"x": agg(0, 0, 0, 0, 0, {}), "y": agg(0, 0, 0, 0, 0, {})})
    assert se().poids(nul, reglages(tmp_path)) == pytest.approx({"x": 0.5, "y": 0.5})


def test_e12_une_mesure_inconnue_est_refusee_et_nommee(tmp_path):
    with pytest.raises(ValueError) as erreur:
        se().poids(rapport_usage(), reglages(tmp_path, index={"poids_par": "tokens"}))
    assert "evaluateur.index.poids_par" in str(erreur.value)


# ------------------------------------------------------------------ E-13


def test_e13_le_score_pondere(tmp_path):
    n = se().notes(index_de(), rapport_usage(), reglages(tmp_path))
    scores = se().score_pondere(n, {"veille": 1 / 3, "juridique": 2 / 3})
    assert scores["a/fort"] == 100
    assert scores["b/moyen"] is None
    assert scores["d/sans-prix"] is None
    seule_veille = se().score_pondere(n, {"veille": 1.0, "juridique": 0.0})
    assert seule_veille["b/moyen"] == 50
    assert seule_veille["e/econome"] == 37.5
    assert seule_veille["d/sans-prix"] is None


def test_e13_le_score_mele_les_types(tmp_path):
    r = reglages(tmp_path, index={"signaux": {"juridique": ["aa", "code"]}})
    donnees = index_de()
    donnees["modeles"]["b/moyen"]["contexte"] = 200000
    n = se().notes(donnees, rapport_usage(), r)
    scores = se().score_pondere(n, {"veille": 0.25, "juridique": 0.75})
    assert scores["b/moyen"] == pytest.approx(0.25 * 50 + 0.75 * 62.5, abs=1e-4)


# ------------------------------------------------------------------ E-14


def note(n, cout, eligible=True) -> dict:
    return {"note": n, "cout_usd": cout, "eligible": eligible, "raisons": []}


def test_e14_la_frontiere_des_non_domines(tmp_path):
    veille = se().notes(index_de(), rapport_usage(), reglages(tmp_path))["veille"]
    assert se().frontiere(veille) == ["a/fort", "b/moyen", "c/faible", "e/econome"]
    assert se().frontiere(
        {
            "x": note(50, 2.0),
            "y": note(60, 1.0),
            "z": note(90, 5.0),
            "w": note(99, 0.1, False),
        }
    ) == ["y", "z"]


def test_e14_deux_egaux_restent_sur_la_frontiere():
    assert se().frontiere({"p": note(50, 1.0), "q": note(50, 1.0), "r": note(50, 1.5)}) == [
        "p", "q",
    ]  # fmt: skip


# ------------------------------------------------------------------ E-15


def reco(
    tmp_path, *, critere="qualite_prix", marge=5, signaux=None, banc=None, rapport=None
):
    r = reglages(
        tmp_path,
        selection={"critere": critere},
        recommandation={"marge_note": marge},
        index={"signaux": signaux or {}},
    )
    rapport = rapport or rapport_usage()
    n = se().notes(index_de(), rapport, r)
    return se().recommander(n, rapport, r, banc=banc)


def test_e15_qualite_prix(tmp_path):
    rec = reco(tmp_path)
    veille = rec["veille"]
    assert set(veille) == {"en_place", "recommande", "frontiere", "critere", "raison"}
    assert veille["en_place"] == "b/moyen"
    assert veille["critere"] == "qualite_prix"
    assert veille["frontiere"] == ["a/fort", "b/moyen", "c/faible", "e/econome"]
    assert veille["recommande"] == "e/econome"
    assert rec["juridique"]["en_place"] == "a/fort"
    assert rec["juridique"]["recommande"] == "a/fort"


def test_e15_qualite_d_abord(tmp_path):
    rec = reco(tmp_path, critere="qualite_d_abord")
    assert rec["veille"]["recommande"] == "a/fort"
    assert rec["veille"]["critere"] == "qualite_d_abord"


@pytest.mark.parametrize("marge, attendu", [(5, "b/moyen"), (50, "c/faible")])
def test_e15_prix_d_abord_et_sa_marge(tmp_path, marge, attendu):
    assert (
        reco(tmp_path, critere="prix_d_abord", marge=marge)["veille"]["recommande"]
        == attendu
    )


def test_e15_prix_d_abord_sans_note_en_place(tmp_path):
    rapport = rapport_usage(
        {
            "veille": agg(
                100, 1_000_000, 100_000, 2.0, 50_000, {"inconnu/hors-index": 100}
            )
        }
    )
    rec = reco(tmp_path, critere="prix_d_abord", rapport=rapport)
    assert rec["veille"]["en_place"] == "inconnu/hors-index"
    assert rec["veille"]["recommande"] == "c/faible"


def test_e15_le_banc_ecarte_une_regression(tmp_path):
    rec = reco(tmp_path, banc={"e/econome": 0.5, "b/moyen": 0.8})
    assert rec["veille"]["recommande"] == "b/moyen"
    assert "e/econome" not in rec["veille"]["frontiere"]
    rec = reco(tmp_path, banc={"e/econome": None, "b/moyen": 0.8})
    assert rec["veille"]["recommande"] == "e/econome"


def test_e15_les_egalites(tmp_path):
    r = reglages(tmp_path, selection={"critere": "qualite_d_abord"})
    rapport = rapport_usage({"t": agg(4, 10, 10, 0.1, 5, {"q": 2, "p": 2})})
    n = {
        "t": {
            "p": note(80, 2.0),
            "q": note(80, 1.0),
            "s": note(80, 1.0),
            "o": note(70, 0.1),
        }
    }
    rec = se().recommander(n, rapport, r)["t"]
    assert rec["en_place"] == "p"
    assert rec["recommande"] == "q"


def test_e15_aucun_eligible(tmp_path):
    r = reglages(tmp_path)
    rapport = rapport_usage({"t": agg(0, 0, 0, 0, 0, {})})
    rec = se().recommander({"t": {"x": note(None, 1.0, False)}}, rapport, r)["t"]
    assert rec["en_place"] is None
    assert rec["recommande"] is None
    assert isinstance(rec["raison"], str) and rec["raison"]


def test_e15_un_critere_inconnu_est_refuse_et_nomme(tmp_path):
    with pytest.raises(ValueError) as erreur:
        reco(tmp_path, critere="le_moins_cher")
    assert "modeles.selection.critere" in str(erreur.value)


# ------------------------------------------------------------------ E-16


@pytest.mark.parametrize("suffixe", ["-essai", "-banc", None])
def test_e16_le_rejeu_planifie_sans_rien_lancer(tmp_path, suffixe):
    r = reglages(tmp_path)
    if suffixe is None:
        del r["profils"]
    else:
        r["profils"]["suffixe_essai"] = suffixe
    plan = se().planifier_rejeu("x/y", r, maintenant=MAINTENANT)
    attendu = suffixe or "-essai"
    assert plan["modele"] == "x/y"
    assert datetime.fromisoformat(plan["genere"]) == MAINTENANT
    assert plan["statut"] == "planifie"
    assert plan["lance"] is False
    assert plan["armes"] == [
        {"arme": "juriste", "profil": f"juriste{attendu}"},
        {"arme": "forge", "profil": f"forge{attendu}"},
    ]


def test_e16_le_plan_ecrit_jamais_ecrase(tmp_path):
    r = reglages(tmp_path)
    plan = se().planifier_rejeu("x/y:free", r, maintenant=MAINTENANT)
    chemin = Path(se().ecrire_plan_rejeu(plan, r))
    assert (
        chemin
        == tmp_path / "empire" / "Evaluateur" / "rejeu-x_y_free-20261118T120000Z.json"
    )
    assert json.loads(chemin.read_text(encoding="utf-8")) == plan
    with pytest.raises(FileExistsError):
        se().ecrire_plan_rejeu(plan, r)


# ------------------------------------------------------------------ E-17


def hermes(tmp_path: Path) -> dict[str, str]:
    racine = tmp_path / "hermes"
    contenus = {
        "config.yaml": "model: racine\n",
        "profiles/juriste/config.yaml": "model: juriste\n",
        "profiles/poste/config.yaml": "model: poste\n",
    }
    for rel, texte in contenus.items():
        (racine / rel).parent.mkdir(parents=True, exist_ok=True)
        (racine / rel).write_text(texte, encoding="utf-8")
    (racine / "profiles" / "juriste" / "autre.yaml").write_text(
        "x: 1\n", encoding="utf-8"
    )
    return {rel: hashlib.sha256(t.encode()).hexdigest() for rel, t in contenus.items()}


def test_e17_les_empreintes_des_config_yaml(tmp_path):
    attendu = hermes(tmp_path)
    assert se().empreintes_config(reglages(tmp_path)) == attendu


def test_e17_un_dossier_absent_rend_un_dictionnaire_vide(tmp_path):
    assert se().empreintes_config(reglages(tmp_path)) == {}


# ------------------------------------------------------------------ E-18

# Des valeurs brutes reconnaissables, que le rapport ne doit jamais porter.
BRUTS = {
    "a/fort": {"signaux": {"aa": 81.7351}, "prix": {"entree": 3.0917, "sortie": 15.0917},
               "contexte": 200000, "origine": "us"},
    "b/moyen": {"signaux": {"aa": 61.7351}, "prix": {"entree": 1.0917, "sortie": 2.0917},
                "contexte": 200000, "origine": "cn"},
    "e/econome": {"signaux": {"aa": 41.7351}, "prix": {"entree": 0.2917, "sortie": 0.4917},
                  "contexte": 200000, "origine": "cn"},
}  # fmt: skip


def evaluer(tmp_path, **options):
    hermes(tmp_path)
    return se().evaluer(
        sortie="e/econome",
        index=index_de(BRUTS),
        rapport=rapport_usage(),
        reglages=reglages(tmp_path),
        maintenant=MAINTENANT,
        **options,
    )


def test_e18_le_rapport_d_evaluation(tmp_path):
    rapport = evaluer(tmp_path)
    assert set(rapport) == {
        "sortie", "genere", "releve_index", "semaine_complete", "poids", "notes", "scores",
        "recommandations", "rejeu", "recommandation_seulement", "configs",
    }  # fmt: skip
    assert rapport["sortie"] == "e/econome"
    assert datetime.fromisoformat(rapport["genere"]) == MAINTENANT
    assert rapport["releve_index"] == "2026-11-18"
    assert rapport["semaine_complete"] is True
    assert rapport["recommandation_seulement"] is True
    assert rapport["poids"] == pytest.approx({"veille": 1 / 3, "juridique": 2 / 3})
    assert rapport["notes"]["veille"]["e/econome"]["note"] == 0
    assert rapport["notes"]["veille"]["a/fort"]["note"] == 100
    assert rapport["scores"]["a/fort"] == 100
    assert rapport["recommandations"]["veille"]["en_place"] == "b/moyen"
    assert rapport["rejeu"]["modele"] == "e/econome"
    assert rapport["rejeu"]["lance"] is False


def test_e18_les_config_yaml_inchanges(tmp_path):
    rapport = evaluer(tmp_path)
    attendu = se().empreintes_config(reglages(tmp_path))
    assert len(attendu) == 3
    assert rapport["configs"] == {
        "avant": attendu,
        "apres": attendu,
        "inchangees": True,
    }


def test_e18_un_config_yaml_change_pendant_l_evaluation_se_voit(tmp_path, monkeypatch):
    releves = iter([{"config.yaml": "1"}, {"config.yaml": "2"}])
    monkeypatch.setattr(se(), "empreintes_config", lambda reglages: next(releves))
    rapport = evaluer(tmp_path)
    assert rapport["configs"] == {
        "avant": {"config.yaml": "1"}, "apres": {"config.yaml": "2"}, "inchangees": False,
    }  # fmt: skip


def test_e18_aucune_valeur_brute_de_l_index(tmp_path):
    texte = json.dumps(evaluer(tmp_path))
    for brut in (
        "81.7351",
        "61.7351",
        "41.7351",
        "3.0917",
        "15.0917",
        "0.4917",
        "0.2917",
    ):
        assert brut not in texte


def test_e18_une_sortie_absente_de_l_index_est_refusee(tmp_path):
    with pytest.raises(ValueError) as erreur:
        se().evaluer(
            sortie="z/inconnu", index=index_de(BRUTS), rapport=rapport_usage(),
            reglages=reglages(tmp_path), maintenant=MAINTENANT,
        )  # fmt: skip
    assert "z/inconnu" in str(erreur.value)


def test_e18_le_rapport_ecrit_jamais_ecrase(tmp_path):
    r = reglages(tmp_path)
    rapport = evaluer(tmp_path)
    chemin = Path(se().ecrire_rapport_evaluation(rapport, r))
    assert chemin == (
        tmp_path
        / "empire"
        / "Evaluateur"
        / "evaluation-e_econome-20261118T120000Z.json"
    )
    assert json.loads(chemin.read_text(encoding="utf-8")) == rapport
    with pytest.raises(FileExistsError):
        se().ecrire_rapport_evaluation(rapport, r)


# ------------------------------------------------------------------ E-19


@pytest.mark.parametrize(
    "recommandes, statut",
    [({"veille": "e/econome", "juridique": "a/fort"}, "retenu"),
     ({"veille": "b/moyen", "juridique": None}, "ecarte")],
)  # fmt: skip
def test_e19_l_evenement_d_evaluation(tmp_path, recommandes, statut):
    rapport = {
        "sortie": "e/econome",
        "scores": {"e/econome": 42.4242},
        "recommandations": {
            t: {"en_place": "b/moyen", "recommande": m, "frontiere": [], "critere": "x",
                "raison": None}
            for t, m in recommandes.items()
        },
    }  # fmt: skip
    ev = se().evenement_evaluation(rapport)
    assert ev == {
        "type": "evaluation_modele", "statut": statut, "modele": "e/econome",
        "source": "evaluateur",
    }  # fmt: skip
    assert valider_flux(ev, reglages(tmp_path)) == []
