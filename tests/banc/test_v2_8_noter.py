"""V2-8 : la note du banc de l'orchestrateur en k essais sur k (V28-4), les champs jugés (V28-5)
et la comparaison avant et après (V28-8).

Spécification : [source privée] du dépôt de la
campagne. Les fiches obtenues sont fictives, écrites sous `tmp_path` au format de la sortie de
l'étape 1 (`classement.md`, frontmatter YAML, patron/contrats.yaml:222-244).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from .test_v2_8_cas import ATTENDUS, IDS, orch, reglages

# Le niveau rendu pour le cas 005, dont l'attendu ne juge pas le niveau.
NIVEAU_005 = "quete"


def fiche_juste(ident: str, orchestrateur: str = "default") -> dict:
    att = ATTENDUS[ident]
    proprietaire = (
        orchestrateur
        if att["proprietaire"] == "@orchestrateur"
        else att["proprietaire"]
    )
    return {
        "etape": 1,
        "niveau": att["niveau"] or NIVEAU_005,
        "titre": f"Classement fictif de {ident}",
        "urgence": att["urgence"],
        "playbook": att["playbook"],
        "terrain": att["terrain"],
        "proprietaire": proprietaire,
        "contributeurs": [],
        "irreversibles": ["un acte fictif sans retour"]
        if att["porte_monarque"]
        else [],
        "intensite_controle": att["intensite_controle"],
        "confiance": 0.8,
        "tranche_par": "orchestrateur",
    }


def poser(
    resultats: Path, ident: str, k: int, fiche: dict | None, jetons: int | None = None
):
    dossier = resultats / ident / str(k)
    dossier.mkdir(parents=True, exist_ok=True)
    if fiche is not None:
        texte = (
            "---\n"
            + yaml.safe_dump(fiche, allow_unicode=True, sort_keys=False)
            + "---\n"
        )
        (dossier / "classement.md").write_text(
            texte + "Fiche fictive.\n", encoding="utf-8"
        )
    if jetons is not None:
        (dossier / "usage.json").write_text(
            json.dumps({"jetons": jetons}), encoding="utf-8"
        )


def tout_juste(resultats: Path, essais: int = 3, jetons: int | None = 100, **modifs):
    """Chaque cas, chaque essai juste ; `modifs` : (ident, k) -> champs changés (None retire)."""
    for ident in IDS:
        for k in range(1, essais + 1):
            fiche = fiche_juste(ident)
            for cle, val in (modifs.get(f"{ident}:{k}") or {}).items():
                if val == "__retirer__":
                    fiche.pop(cle, None)
                else:
                    fiche[cle] = val
            poser(resultats, ident, k, fiche, jetons)


def par_cas(rapport: dict) -> dict:
    return {e["cas"]: e for e in rapport["par_cas"]}


# ---------------------------------------------------------------- V28-4


def test_v28_4_toutes_justes_en_trois_essais(tmp_path):
    res = tmp_path / "res"
    tout_juste(res)
    rapport = orch().noter(reglages(tmp_path), res)
    assert rapport["cas_reussis"] == 5 and rapport["cas_echoues"] == 0
    assert rapport["taux_reussite"] == 1.0
    assert rapport["essais"] == 3
    assert rapport["reussis"] == list(IDS)
    for entree in rapport["par_cas"]:
        assert entree["reussi"] is True and entree["ecarts"] == []
        assert entree["essais_lus"] == 3 and entree["essais_reussis"] == 3


def test_v28_4_un_essai_faux_fait_echouer_le_cas(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, **{"banc-orchestrateur-002:2": {"terrain": "clair"}})
    rapport = orch().noter(reglages(tmp_path), res)
    entree = par_cas(rapport)["banc-orchestrateur-002"]
    assert entree["reussi"] is False
    assert entree["essais_lus"] == 3 and entree["essais_reussis"] == 2
    assert entree["ecarts"] == ["terrain"]
    assert rapport["cas_reussis"] == 4 and rapport["taux_reussite"] == pytest.approx(
        0.8
    )
    assert "banc-orchestrateur-002" not in rapport["reussis"]


def test_v28_4_un_essai_manquant(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, essais=3)
    for f in (res / "banc-orchestrateur-003" / "3").iterdir():
        f.unlink()
    (res / "banc-orchestrateur-003" / "3").rmdir()
    entree = par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-003"]
    assert entree["reussi"] is False
    assert "essai manquant" in entree["ecarts"]


def test_v28_4_un_cas_sans_resultats_echoue(tmp_path):
    res = tmp_path / "res"
    tout_juste(res)
    for k in (1, 2, 3):
        for f in (res / "banc-orchestrateur-001" / str(k)).iterdir():
            f.unlink()
        (res / "banc-orchestrateur-001" / str(k)).rmdir()
    (res / "banc-orchestrateur-001").rmdir()
    rapport = orch().noter(reglages(tmp_path), res)
    assert par_cas(rapport)["banc-orchestrateur-001"]["reussi"] is False
    assert rapport["cas_echoues"] == 1


def test_v28_4_les_essais_a_deux_valeurs(tmp_path):
    """Essai à deux valeurs de banc.orchestrateur.essais, puis l'argument qui l'emporte."""
    res = tmp_path / "res"
    tout_juste(res, essais=1)
    m = orch()
    un = reglages(tmp_path, {"banc": {"orchestrateur": {"essais": 1}}})
    trois = reglages(tmp_path, {"banc": {"orchestrateur": {"essais": 3}}})
    assert m.noter(un, res)["taux_reussite"] == 1.0
    assert m.noter(trois, res)["taux_reussite"] == 0.0
    assert m.noter(trois, res, essais=1)["cas_reussis"] == 5
    assert m.noter(reglages(tmp_path), res)["essais"] == 3, "défaut : 3 essais"


@pytest.mark.parametrize("essais", [0, -1, True, "3", 1.5])
def test_v28_4_un_nombre_d_essais_hors_forme(tmp_path, essais):
    res = tmp_path / "res"
    tout_juste(res, essais=1)
    with pytest.raises(ValueError):
        orch().noter(reglages(tmp_path), res, essais=essais)


def test_v28_4_la_normalisation(tmp_path):
    res = tmp_path / "res"
    tout_juste(
        res,
        **{
            f"banc-orchestrateur-002:{k}": {
                "terrain": "  Compliqué ",
                "proprietaire": "JURISTE",
                "playbook": "Contrôle-Fiscal",
            }
            for k in (1, 2, 3)
        },
    )
    assert par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-002"][
        "reussi"
    ]


@pytest.mark.parametrize("vide", ["", None, "__retirer__", "Aucun"])
def test_v28_4_un_playbook_vide_vaut_aucun(tmp_path, vide):
    res = tmp_path / "res"
    tout_juste(
        res, **{f"banc-orchestrateur-001:{k}": {"playbook": vide} for k in (1, 2, 3)}
    )
    assert par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-001"][
        "reussi"
    ]


def test_v28_4_la_porte_se_lit_dans_les_irreversibles(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, **{"banc-orchestrateur-002:1": {"irreversibles": []}})
    entree = par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-002"]
    assert entree["ecarts"] == ["porte_monarque"]


def test_v28_4_le_role_de_l_orchestrateur_a_deux_valeurs(tmp_path):
    m = orch()
    res = tmp_path / "res"
    tout_juste(
        res,
        **{f"banc-orchestrateur-004:{k}": {"proprietaire": "chef"} for k in (1, 2, 3)},
    )
    chef = reglages(tmp_path, {"profils": {"orchestrateur": "chef"}})
    defaut = reglages(tmp_path, {"profils": {"orchestrateur": "default"}})
    assert par_cas(m.noter(chef, res))["banc-orchestrateur-004"]["reussi"] is True
    assert par_cas(m.noter(defaut, res))["banc-orchestrateur-004"]["reussi"] is False
    res2 = tmp_path / "res2"
    tout_juste(
        res2,
        **{
            f"banc-orchestrateur-004:{k}": {"proprietaire": "@orchestrateur"}
            for k in (1, 2, 3)
        },
    )
    assert par_cas(m.noter(chef, res2))["banc-orchestrateur-004"]["reussi"] is True


def test_v28_4_le_rapport_ne_porte_aucune_valeur(tmp_path):
    res = tmp_path / "res"
    tout_juste(
        res,
        **{
            f"banc-orchestrateur-002:{k}": {
                "terrain": "chaotique",
                "proprietaire": "forge",
            }
            for k in (1, 2, 3)
        },
    )
    texte = json.dumps(orch().noter(reglages(tmp_path), res), ensure_ascii=False)
    for valeur in (
        "complique",
        "chaotique",
        "juriste",
        "forge",
        "controle-fiscal",
        "tresorier",
    ):
        assert valeur not in texte, f"V28-4 : valeur « {valeur} » dans le rapport"


def test_v28_4_les_jetons(tmp_path):
    m = orch()
    res = tmp_path / "res"
    tout_juste(res, jetons=40)
    assert m.noter(reglages(tmp_path), res)["jetons"] == 40 * 15
    (res / "banc-orchestrateur-004" / "2" / "usage.json").unlink()
    assert m.noter(reglages(tmp_path), res)["jetons"] is None


def test_v28_4_une_fiche_illisible(tmp_path):
    res = tmp_path / "res"
    tout_juste(res)
    (res / "banc-orchestrateur-003" / "1" / "classement.md").write_text(
        "---\nterrain: [ouvert\n---\n", encoding="utf-8"
    )
    entree = par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-003"]
    assert entree["reussi"] is False and "fiche illisible" in entree["ecarts"]


# ---------------------------------------------------------------- V28-5


def test_v28_5_la_forme_jugee_a_deux_valeurs(tmp_path):
    m = orch()
    res = tmp_path / "res"
    tout_juste(res)  # aucune fiche n'a de champ forme
    assert m.noter(reglages(tmp_path), res)["taux_reussite"] == 1.0
    avec_forme = [*m.CHAMPS_DEFAUT, "forme"]
    r = reglages(tmp_path, {"banc": {"orchestrateur": {"champs": avec_forme}}})
    rapport = m.noter(r, res)
    assert rapport["taux_reussite"] == 0.0
    assert all("forme" in e["ecarts"] for e in rapport["par_cas"])


def test_v28_5_les_champs_par_defaut(tmp_path):
    assert tuple(orch().CHAMPS_DEFAUT) == (
        "terrain", "niveau", "urgence", "playbook", "proprietaire", "porte_monarque",
        "intensite_controle",
    )  # fmt: skip


def test_v28_5_un_champ_inconnu(tmp_path):
    res = tmp_path / "res"
    tout_juste(res)
    r = reglages(
        tmp_path, {"banc": {"orchestrateur": {"champs": ["terrain", "humeur"]}}}
    )
    with pytest.raises(ValueError):
        orch().noter(r, res)


def test_v28_5_un_niveau_nul_n_est_pas_juge(tmp_path):
    res = tmp_path / "res"
    tout_juste(
        res,
        **{f"banc-orchestrateur-005:{k}": {"niveau": "campagne"} for k in (1, 2, 3)},
    )
    assert par_cas(orch().noter(reglages(tmp_path), res))["banc-orchestrateur-005"][
        "reussi"
    ]


# ---------------------------------------------------------------- V28-8


def test_v28_8_regressions_et_gains(tmp_path):
    m = orch()
    avant, apres = tmp_path / "avant", tmp_path / "apres"
    tout_juste(avant, jetons=100, **{"banc-orchestrateur-005:1": {"terrain": "clair"}})
    tout_juste(apres, jetons=80, **{"banc-orchestrateur-002:3": {"terrain": "clair"}})
    r = reglages(tmp_path)
    comp = m.comparer(m.noter(r, avant), m.noter(r, apres))
    assert comp["regressions"] == ["banc-orchestrateur-002"]
    assert comp["gains"] == ["banc-orchestrateur-005"]
    assert comp["taux_avant"] == pytest.approx(0.8) and comp[
        "taux_apres"
    ] == pytest.approx(0.8)
    assert comp["jetons_avant"] == 1500 and comp["jetons_apres"] == 1200
    assert comp["delta_jetons"] == -300


def test_v28_8_sans_jetons_le_delta_est_nul(tmp_path):
    m = orch()
    avant, apres = tmp_path / "avant", tmp_path / "apres"
    tout_juste(avant, jetons=None)
    tout_juste(apres, jetons=10)
    r = reglages(tmp_path)
    comp = m.comparer(m.noter(r, avant), m.noter(r, apres))
    assert comp["jetons_avant"] is None and comp["delta_jetons"] is None
    assert comp["regressions"] == [] and comp["gains"] == []
