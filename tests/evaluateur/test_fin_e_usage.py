"""Paquet E de la fin : l'usage réel par type de tâche et par profil, recoupé avec costtrack (R45 ;
EX-075, EX-252).

Critères : [source privée] du dépôt de la campagne, E-1 (pour `usage`) et E-2 à
E-8. Les réglages passent par un dictionnaire, jamais par `charger()` ; le flux et le journal de
costtrack sont synthétiques, sous `tmp_path`. Le module s'importe dans chaque test : son absence
rend chaque test rouge.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib
import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import valider as valider_flux

RACINE = Path(__file__).resolve().parents[2]
EVALUATEUR = RACINE / "src" / "empire_harnais" / "evaluateur"
PARIS = timezone(timedelta(hours=1))
INTERDITS = (
    "subprocess",
    "socket",
    "urllib",
    "http",
    "requests",
    "httpx",
    "hermes_cli",
)
SHA_BUDGET = "36476a079770d81b7f4c82d730cf65d84ad3e593b2c9fd0bb3cf143c183ce58e"

DEFAUTS_DECLARES = {
    "evaluateur.usage.types": [{"type": "carte", "avec_carte": True}],
    "evaluateur.usage.type_defaut": "autres",
    "evaluateur.usage.jours_min": 7,
    "evaluateur.usage.costtrack": None,
    "evaluateur.usage.ecart_max": 0.1,
    "evaluateur.rapports": None,
    "evaluateur.index.poids_par": "jetons",
    "evaluateur.index.signaux": {},
    "evaluateur.index.signaux_defaut": ["artificial_analysis_intelligence_index"],
    "evaluateur.recommandation.marge_note": 5,
}


def us():
    return importlib.import_module("empire_harnais.evaluateur.usage")


def reglages(tmp_path: Path, *, flux="flux", **usage) -> dict:
    return {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "hermes": str(tmp_path / "hermes"),
            "flux": None if flux is None else str(tmp_path / flux),
        },
        "evaluateur": {"usage": dict(usage)},
    }


def d(jour: int, heure: int = 12) -> datetime:
    return datetime(2026, 11, jour, heure, 0, 0, tzinfo=PARIS)


def appel(jour: int, heure: int = 12, **champs) -> dict:
    ligne = {
        "ts": d(jour, heure).isoformat(timespec="milliseconds"),
        "type": "appel_modele",
        "statut": "ok",
        "source": "post_api_request",
    }
    ligne.update(champs)
    return ligne


def ecrire_lignes(fichier: Path, lignes: list) -> Path:
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(
        "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lignes),
        encoding="utf-8",
    )
    return fichier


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


def test_e1_usage_expose_ses_noms():
    module = us()
    for nom in (
        "DEFAUTS", "type_de_tache", "lire_appels", "usage_reel", "lire_costtrack",
        "recouper", "rapport_usage", "ecrire_rapport_usage", "evenement_usage",
    ):  # fmt: skip
        assert hasattr(module, nom), nom


def test_e1_usage_n_importe_rien_qui_lance_ou_sorte():
    us()
    assert not imports_de(Path(us().__file__)) & set(INTERDITS)


def test_e1_les_defauts_sont_ceux_de_la_table_declaree():
    assert us().DEFAUTS == DEFAUTS_DECLARES


def test_e1_budget_py_garde_son_empreinte():
    us()
    donnees = (EVALUATEUR / "budget.py").read_bytes()
    assert hashlib.sha256(donnees).hexdigest() == SHA_BUDGET


# ------------------------------------------------------------------ E-2

REGLES_INSTANCE = [
    {"type": "veille", "profils": ["chasseur"]},
    {"type": "orchestration", "avec_carte": True},
    {"type": "tableau-b", "boards": ["b"], "avec_carte": False},
    {"type": "conversation", "avec_carte": False, "profils": ["default"]},
]


def test_e2_les_regles_par_defaut(tmp_path):
    r = reglages(tmp_path)
    assert us().type_de_tache({"carte": "t_1", "profil": "juriste"}, r) == "carte"
    assert us().type_de_tache({"profil": "juriste"}, r) == "autres"
    assert us().type_de_tache({"carte": "", "profil": "juriste"}, r) == "autres"


def test_e2_la_premiere_regle_satisfaite_l_emporte(tmp_path):
    r = reglages(tmp_path, types=REGLES_INSTANCE)
    t = us().type_de_tache
    assert t({"profil": "chasseur", "carte": "t_1"}, r) == "veille"
    assert t({"profil": "juriste", "carte": "t_1"}, r) == "orchestration"
    assert t({"profil": "juriste", "board": "b"}, r) == "tableau-b"
    assert t({"profil": "default"}, r) == "conversation"
    assert t({"profil": "juriste", "board": "c"}, r) == "autres"


def test_e2_toutes_les_conditions_d_une_regle_doivent_tenir(tmp_path):
    r = reglages(
        tmp_path, types=[{"type": "x", "profils": ["poste"], "avec_carte": True}]
    )
    assert us().type_de_tache({"profil": "poste"}, r) == "autres"
    assert us().type_de_tache({"profil": "juriste", "carte": "t_1"}, r) == "autres"
    assert us().type_de_tache({"profil": "poste", "carte": "t_1"}, r) == "x"


def test_e2_une_regle_sans_condition_prend_tout(tmp_path):
    r = reglages(tmp_path, types=[{"type": "tout"}])
    assert us().type_de_tache({}, r) == "tout"


@pytest.mark.parametrize("defaut", ["autres", "divers"])
def test_e2_le_type_par_defaut_est_reglable(tmp_path, defaut):
    r = reglages(tmp_path, types=[], type_defaut=defaut)
    assert us().type_de_tache({"carte": "t_1"}, r) == defaut


@pytest.mark.parametrize(
    "usage, cle",
    [
        ({"types": [{"type": "x", "profil": ["a"]}]}, "evaluateur.usage.types"),
        ({"types": [{"profils": ["a"]}]}, "evaluateur.usage.types"),
        ({"types": [{"type": "T1"}]}, "evaluateur.usage.types"),
        ({"types": [{"type": "x", "profils": "chasseur"}]}, "evaluateur.usage.types"),
        ({"types": [{"type": "x", "boards": [""]}]}, "evaluateur.usage.types"),
        ({"types": [{"type": "x", "avec_carte": "oui"}]}, "evaluateur.usage.types"),
        ({"types": [], "type_defaut": "Hors Forme"}, "evaluateur.usage.type_defaut"),
    ],
    ids=[
        "cle-inconnue",
        "type-absent",
        "type-hors-forme",
        "profils-texte",
        "board-vide",
        "avec-carte-texte",
        "defaut-hors-forme",
    ],  # fmt: skip
)
def test_e2_une_regle_malformee_est_refusee_et_nommee(tmp_path, usage, cle):
    with pytest.raises(ValueError) as erreur:
        us().type_de_tache({"profil": "a"}, reglages(tmp_path, **usage))
    assert cle in str(erreur.value)


# ------------------------------------------------------------------ E-3


def test_e3_les_appels_de_la_fenetre_tries_par_date(tmp_path):
    flux = tmp_path / "flux"
    ecrire_lignes(
        flux / "2026-11-12.jsonl",
        [
            appel(12, 15, modele="m2"),
            {"type": "outil", "source": "post_tool_call"},
            "",
            appel(12, 9, modele="m1"),
        ],
    )
    ecrire_lignes(
        flux / "2026-11-10.jsonl",
        [appel(10, 12, modele="m0"), appel(9, 23, modele="avant")],
    )
    ecrire_lignes(flux / "notes.txt", ["pas du flux"])
    ecrire_lignes(flux / "2026-11-17.jsonl", [appel(17, 12, modele="a-la-fin")])
    lus = us().lire_appels(reglages(tmp_path), debut=d(10), fin=d(17))
    assert [x["modele"] for x in lus] == ["m0", "m1", "m2"]


def test_e3_le_debut_est_compris_la_fin_exclue(tmp_path):
    ecrire_lignes(
        tmp_path / "flux" / "a.jsonl",
        [appel(10, 12, modele="debut"), appel(17, 12, modele="fin")],
    )
    lus = us().lire_appels(reglages(tmp_path), debut=d(10), fin=d(17))
    assert [x["modele"] for x in lus] == ["debut"]


def test_e3_sans_chemins_flux_le_dossier_flux_de_l_empire(tmp_path):
    ecrire_lignes(tmp_path / "empire" / "Flux" / "a.jsonl", [appel(11, modele="m")])
    lus = us().lire_appels(reglages(tmp_path, flux=None), debut=d(10), fin=d(17))
    assert [x["modele"] for x in lus] == ["m"]


def test_e3_un_dossier_absent_rend_une_liste_vide(tmp_path):
    assert us().lire_appels(reglages(tmp_path), debut=d(10), fin=d(17)) == []


def test_e3_une_fenetre_renversee_ou_sans_fuseau_est_refusee(tmp_path):
    r = reglages(tmp_path)
    with pytest.raises(ValueError):
        us().lire_appels(r, debut=d(17), fin=d(10))
    with pytest.raises(ValueError):
        us().lire_appels(r, debut=datetime(2026, 11, 10), fin=d(17))


def test_e3_une_ligne_illisible_nomme_le_fichier_et_la_ligne(tmp_path):
    fichier = ecrire_lignes(tmp_path / "flux" / "a.jsonl", [appel(11), "{pas du json"])
    with pytest.raises(ValueError) as erreur:
        us().lire_appels(reglages(tmp_path), debut=d(10), fin=d(17))
    assert f"{fichier}:2" in str(erreur.value)


@pytest.mark.parametrize(
    "ts",
    [None, "pas une date", "2026-11-11T12:00:00"],
    ids=["absent", "illisible", "sans-fuseau"],
)
def test_e3_un_appel_sans_date_lisible_est_nomme(tmp_path, ts):
    ligne = appel(11)
    if ts is None:
        del ligne["ts"]
    else:
        ligne["ts"] = ts
    fichier = ecrire_lignes(
        tmp_path / "flux" / "a.jsonl", [appel(11), appel(12), ligne]
    )
    with pytest.raises(ValueError) as erreur:
        us().lire_appels(reglages(tmp_path), debut=d(10), fin=d(17))
    assert f"{fichier}:3" in str(erreur.value)


# ------------------------------------------------------------------ E-4

APPELS = [
    appel(11, profil="chasseur", modele="m/a", tokens_entree=1000, tokens_sortie=100,
          cout_usd=0.1),
    appel(11, profil="chasseur", modele="m/a", tokens_entree=3000, tokens_sortie=300,
          cout_usd=0.2),
    appel(12, profil="juriste", carte="t_1", modele="m/b", tokens_entree=5000,
          tokens_sortie=50),
    appel(12, profil="juriste", carte="t_1", modele="m/b", tokens_entree=True,
          tokens_sortie=-3, cout_usd="0.5"),
    appel(13, carte="t_2", tokens_entree="12", cout_usd=0.3),
]  # fmt: skip


def test_e4_le_total(tmp_path):
    total = us().usage_reel(APPELS, reglages(tmp_path))["total"]
    assert total["appels"] == 5
    assert total["tokens_entree"] == 9000
    assert total["tokens_sortie"] == 450
    assert total["appels_sans_tokens"] == 2
    assert total["cout_usd"] == 0.6
    assert total["appels_sans_cout"] == 2
    assert total["entree_max"] == 5000
    assert total["modeles"] == {"m/a": 2, "m/b": 2, "inconnu": 1}


def test_e4_par_type_et_par_profil(tmp_path):
    u = us().usage_reel(APPELS, reglages(tmp_path))
    assert set(u["par_type"]) == {"carte", "autres"}
    assert u["par_type"]["autres"]["appels"] == 2
    assert u["par_type"]["autres"]["cout_usd"] == 0.3
    assert u["par_type"]["carte"]["appels"] == 3
    assert u["par_type"]["carte"]["entree_max"] == 5000
    assert set(u["par_profil"]) == {"chasseur", "juriste", "inconnu"}
    assert u["par_profil"]["juriste"]["modeles"] == {"m/b": 2}
    assert u["par_profil"]["inconnu"]["cout_usd"] == 0.3
    assert u["par_type_profil"]["carte"]["juriste"]["appels"] == 2
    assert u["par_type_profil"]["carte"]["inconnu"]["appels"] == 1
    assert u["par_type_profil"]["autres"]["chasseur"]["tokens_entree"] == 4000


def test_e4_les_regles_de_l_instance_changent_les_types(tmp_path):
    u = us().usage_reel(APPELS, reglages(tmp_path, types=REGLES_INSTANCE))
    assert set(u["par_type"]) == {"veille", "orchestration"}
    assert u["par_type"]["veille"]["appels"] == 2


def test_e4_les_entrees_ne_changent_pas(tmp_path):
    avant = copy.deepcopy(APPELS)
    us().usage_reel(APPELS, reglages(tmp_path))
    assert avant == APPELS


def test_e4_aucun_appel_rend_un_total_nul(tmp_path):
    u = us().usage_reel([], reglages(tmp_path))
    assert u["total"]["appels"] == 0
    assert u["total"]["cout_usd"] == 0
    assert u["total"]["entree_max"] == 0
    assert u["par_type"] == {}


# ------------------------------------------------------------------ E-5


def ts(jour: int, heure: int = 12) -> float:
    return d(jour, heure).timestamp()


def journal(tmp_path: Path, releves: list) -> Path:
    return ecrire_lignes(tmp_path / "hermes" / "cost-log.jsonl", releves)


def test_e5_sans_journal_regle_rien(tmp_path):
    assert us().lire_costtrack(reglages(tmp_path), debut=d(10), fin=d(17)) is None


def test_e5_la_depense_de_la_fenetre(tmp_path):
    fichier = journal(
        tmp_path,
        [
            {"ts": ts(9), "key_usage": 1.0},
            {"ts": ts(10, 13), "key_usage": 10.1, "hermes_est_today": 4.5},
            {"ts": ts(12), "key_usage": None},
            {"ts": "hier", "key_usage": 11.0},
            {"ts": ts(14), "key_usage": 10.2},
            {"ts": ts(16, 23), "key_usage": 10.3},
            {"ts": ts(17, 13), "key_usage": 99.0},
        ],
    )
    r = reglages(tmp_path, costtrack=str(fichier))
    ct = us().lire_costtrack(r, debut=d(10), fin=d(17))
    assert ct["source"] == str(fichier)
    assert ct["releves"] == 3
    assert ct["depense_usd"] == 0.2
    assert datetime.fromisoformat(ct["premier"]) == datetime.fromtimestamp(
        ts(10, 13), UTC
    )
    assert datetime.fromisoformat(ct["dernier"]) == datetime.fromtimestamp(
        ts(16, 23), UTC
    )


def test_e5_seuls_ts_et_key_usage_sont_lus(tmp_path):
    fichier = journal(
        tmp_path,
        [
            {
                "ts": ts(11),
                "key_usage": 2.0,
                "or_real_today": {"date": "SENTINELLE-OR"},
            },
            {"ts": ts(12), "key_usage": 3.0, "hermes_est_today": 777.4321},
        ],
    )
    ct = us().lire_costtrack(
        reglages(tmp_path, costtrack=str(fichier)), debut=d(10), fin=d(17)
    )
    texte = json.dumps(ct)
    assert "SENTINELLE-OR" not in texte
    assert "777.4321" not in texte
    assert set(ct) == {"source", "releves", "premier", "dernier", "depense_usd"}


@pytest.mark.parametrize(
    "releves",
    [
        [{"ts": ts(11), "key_usage": 2.0}],
        [{"ts": ts(11), "key_usage": 5.0}, {"ts": ts(12), "key_usage": 1.0}],
    ],
    ids=["un-releve", "compteur-en-baisse"],
)
def test_e5_une_depense_inconnue_vaut_none(tmp_path, releves):
    fichier = journal(tmp_path, releves)
    ct = us().lire_costtrack(
        reglages(tmp_path, costtrack=str(fichier)), debut=d(10), fin=d(17)
    )
    assert ct["depense_usd"] is None


def test_e5_un_journal_nomme_absent_est_nomme(tmp_path):
    absent = tmp_path / "rien" / "cost-log.jsonl"
    with pytest.raises(FileNotFoundError) as erreur:
        us().lire_costtrack(
            reglages(tmp_path, costtrack=str(absent)), debut=d(10), fin=d(17)
        )
    assert str(absent) in str(erreur.value)


def test_e5_une_ligne_illisible_nomme_le_fichier_et_la_ligne(tmp_path):
    fichier = journal(tmp_path, [{"ts": ts(11), "key_usage": 2.0}, "{cassé"])
    with pytest.raises(ValueError) as erreur:
        us().lire_costtrack(
            reglages(tmp_path, costtrack=str(fichier)), debut=d(10), fin=d(17)
        )
    assert f"{fichier}:2" in str(erreur.value)


# ------------------------------------------------------------------ E-6


def usage_de(cout: float) -> dict:
    return {"total": {"cout_usd": cout}}


def ct_de(depense) -> dict:
    return {
        "source": "x",
        "releves": 2,
        "premier": "a",
        "dernier": "b",
        "depense_usd": depense,
    }


def test_e6_sans_costtrack_non_recoupe(tmp_path):
    rc = us().recouper(usage_de(1.0), None, reglages(tmp_path))
    assert rc["concorde"] is None
    assert "evaluateur.usage.costtrack" in rc["raison"]
    assert rc["flux_usd"] == 1.0


def test_e6_une_depense_inconnue_non_recoupee(tmp_path):
    rc = us().recouper(usage_de(1.0), ct_de(None), reglages(tmp_path))
    assert rc["concorde"] is None
    assert "relevés" in rc["raison"]


def test_e6_l_ecart_et_la_concordance(tmp_path):
    rc = us().recouper(usage_de(1.05), ct_de(1.0), reglages(tmp_path))
    assert rc["flux_usd"] == 1.05
    assert rc["costtrack_usd"] == 1.0
    assert rc["ecart_usd"] == pytest.approx(0.05)
    assert rc["ecart_relatif"] == pytest.approx(0.05)
    assert rc["seuil"] == 0.1
    assert rc["concorde"] is True
    assert rc["raison"] is None


@pytest.mark.parametrize("seuil, attendu", [(0.1, False), (0.5, True)])
def test_e6_le_seuil_est_reglable(tmp_path, seuil, attendu):
    rc = us().recouper(usage_de(1.3), ct_de(1.0), reglages(tmp_path, ecart_max=seuil))
    assert rc["ecart_relatif"] == pytest.approx(0.3)
    assert rc["seuil"] == seuil
    assert rc["concorde"] is attendu


def test_e6_une_depense_de_costtrack_nulle(tmp_path):
    nul = us().recouper(usage_de(0.0), ct_de(0.0), reglages(tmp_path))
    assert nul["ecart_relatif"] == 0
    assert nul["concorde"] is True
    ecart = us().recouper(usage_de(1.0), ct_de(0.0), reglages(tmp_path))
    assert ecart["ecart_relatif"] is None
    assert ecart["concorde"] is False


# ------------------------------------------------------------------ E-7

MAINTENANT = datetime(2026, 11, 17, 13, 0, 0, tzinfo=PARIS)


def semaine(tmp_path: Path) -> None:
    ecrire_lignes(
        tmp_path / "flux" / "2026-11-11.jsonl",
        [
            appel(11, profil="juriste", carte="t_sentinelle1", outil="outil-sentinelle",
                  etape="etape-sentinelle", modele="m/b", tokens_entree=100,
                  tokens_sortie=10, cout_usd=0.4),
            appel(12, profil="chasseur", modele="m/a", tokens_entree=50, tokens_sortie=5,
                  cout_usd=0.6),
        ],
    )  # fmt: skip


def test_e7_le_rapport_d_une_semaine(tmp_path):
    semaine(tmp_path)
    fichier = journal(tmp_path, [{"ts": ts(10, 13), "key_usage": 5.0},
                                 {"ts": ts(16), "key_usage": 6.0}])  # fmt: skip
    r = reglages(tmp_path, costtrack=str(fichier))
    rapport = us().rapport_usage(r, debut=d(10), fin=d(17), maintenant=MAINTENANT)
    assert set(rapport) == {
        "debut", "fin", "genere", "jours", "semaine_complete", "usage", "recoupement",
    }  # fmt: skip
    assert datetime.fromisoformat(rapport["debut"]) == d(10)
    assert datetime.fromisoformat(rapport["fin"]) == d(17)
    assert datetime.fromisoformat(rapport["genere"]) == MAINTENANT
    assert rapport["jours"] == 7
    assert rapport["semaine_complete"] is True
    assert rapport["usage"]["total"]["appels"] == 2
    assert rapport["usage"]["total"]["cout_usd"] == 1.0
    assert rapport["usage"]["par_profil"]["juriste"]["modeles"] == {"m/b": 1}
    assert rapport["recoupement"]["costtrack_usd"] == 1.0
    assert rapport["recoupement"]["concorde"] is True


def test_e7_le_rapport_ne_porte_ni_outil_ni_etape_ni_carte(tmp_path):
    semaine(tmp_path)
    rapport = us().rapport_usage(
        reglages(tmp_path), debut=d(10), fin=d(17), maintenant=MAINTENANT
    )
    texte = json.dumps(rapport)
    for sentinelle in ("t_sentinelle1", "outil-sentinelle", "etape-sentinelle"):
        assert sentinelle not in texte


@pytest.mark.parametrize("jours_min, attendu", [(7, False), (1, True)])
def test_e7_la_semaine_complete_suit_jours_min(tmp_path, jours_min, attendu):
    r = reglages(tmp_path, jours_min=jours_min)
    rapport = us().rapport_usage(r, debut=d(10), fin=d(16), maintenant=MAINTENANT)
    assert rapport["jours"] == 6
    assert rapport["semaine_complete"] is attendu


def test_e7_une_date_sans_fuseau_est_refusee(tmp_path):
    with pytest.raises(ValueError):
        us().rapport_usage(
            reglages(tmp_path),
            debut=d(10),
            fin=d(17),
            maintenant=datetime(2026, 11, 17),
        )


@pytest.mark.parametrize("nomme", [True, False], ids=["dossier-nomme", "null"])
def test_e7_le_rapport_ecrit_relu_jamais_ecrase(tmp_path, nomme):
    semaine(tmp_path)
    r = reglages(tmp_path)
    attendu_dossier = tmp_path / "empire" / "Evaluateur"
    if nomme:
        attendu_dossier = tmp_path / "ailleurs" / "rapports"
        r["evaluateur"]["rapports"] = str(attendu_dossier)
    rapport = us().rapport_usage(r, debut=d(10), fin=d(17), maintenant=MAINTENANT)
    chemin = Path(us().ecrire_rapport_usage(rapport, r))
    assert chemin == attendu_dossier / "usage-20261117T120000Z.json"
    assert json.loads(chemin.read_text(encoding="utf-8")) == rapport
    with pytest.raises(FileExistsError):
        us().ecrire_rapport_usage(rapport, r)


# ------------------------------------------------------------------ E-8


@pytest.mark.parametrize(
    "concorde, statut", [(True, "concorde"), (False, "ecart"), (None, "non_recoupe")]
)
def test_e8_l_evenement_d_usage(tmp_path, concorde, statut):
    rapport = {
        "usage": {
            "total": {"cout_usd": 12.5},
            "par_profil": {"juriste-sentinelle": {}},
        },
        "recoupement": {"concorde": concorde, "flux_usd": 12.5},
    }
    ev = us().evenement_usage(rapport)
    assert ev == {"type": "usage_rapport", "statut": statut, "source": "evaluateur"}
    assert valider_flux(ev, reglages(tmp_path)) == []
