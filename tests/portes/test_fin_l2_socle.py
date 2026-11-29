"""Paquet L2 de la fin : le socle vert et son cliquet (R79 ; EX-237).

Critères : [source privée] du dépôt de la campagne, L2-1 à L2-7 et L2-13 pour le
socle. Les réglages passent par un dictionnaire, jamais par `charger()` ; tout chemin est sous
`tmp_path`. Le module s'importe dans chaque test : son absence rend chaque test rouge.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from empire_harnais.flux.ecrire import valider as valider_flux

RACINE = Path(__file__).resolve().parents[2]
BUDGET = RACINE / "src" / "empire_harnais" / "evaluateur" / "budget.py"
SHA_BUDGET = "36476a079770d81b7f4c82d730cf65d84ad3e593b2c9fd0bb3cf143c183ce58e"
MOMENT = datetime(2026, 11, 18, 10, 15, 30, tzinfo=timezone.utc)

NOMS = (
    "rapport_socle",
    "ecrire_rapport_socle",
    "rapports_socle",
    "dernier_rapport",
    "juger_socle",
    "budget_de_carte",
    "depense_de_carte",
    "avertissement_budget",
    "juger_budget",
    "juger_cloture",
    "evenement_socle",
    "evenement_avertissement",
    "MARQUE_AVERTISSEMENT",
    "MARQUE_PARTIEL",
)


def lc():
    return importlib.import_module("empire_harnais.portes.longcours")


def reglages(tmp_path: Path, **long_cours) -> dict:
    base = {
        "socle_instabilite_max": 0.01,
        "socle_rapports": None,
        "socle_niveau_min": "operation",
    }
    return {
        "chemins": {
            "empire": str(tmp_path / "empire"),
            "personnel": str(tmp_path / "personnel"),
            "flux": None,
        },
        "long_cours": {**base, **long_cours},
        "budget": {
            "avertissement": 0.9,
            "au_plafond": "rapport_partiel",
            "campagne": None,
            "facteur_exception": 2.0,
        },
    }


def controle(nom: str, statut: str = "vert") -> dict:
    return {"nom": nom, "statut": statut}


def acquis(nom: str, reverifie: bool = True) -> dict:
    return {"nom": nom, "reverifie": reverifie}


def rapport(
    tmp_path, controles, acquis_=(), *, precedent=None, moment=MOMENT, jalon="J4", **lcr
):
    return lc().rapport_socle(
        jalon=jalon,
        controles=list(controles),
        acquis=list(acquis_),
        maintenant=moment,
        reglages=reglages(tmp_path, **lcr),
        precedent=precedent,
    )


# ------------------------------------------------------------------ L2-1


def test_l2_1_le_module_expose_ses_noms():
    module = lc()
    manquants = [n for n in NOMS if not hasattr(module, n)]
    assert manquants == []
    assert (
        isinstance(module.MARQUE_AVERTISSEMENT, str)
        and module.MARQUE_AVERTISSEMENT.strip()
    )
    assert isinstance(module.MARQUE_PARTIEL, str) and module.MARQUE_PARTIEL.strip()


def test_l2_1_aucun_processus_ni_reseau_et_budget_py_employe_tel_quel():
    lc()
    arbre = ast.parse(Path(lc().__file__).read_text(encoding="utf-8"))
    importes: set[str] = set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Import):
            importes.update(a.name for a in noeud.names)
        elif isinstance(noeud, ast.ImportFrom) and noeud.module:
            importes.add(noeud.module)
            importes.update(f"{noeud.module}.{a.name}" for a in noeud.names)
    interdits = {"subprocess", "socket", "urllib", "http", "requests", "httpx"}
    trouves = {i for i in importes if i.split(".")[0] in interdits}
    assert trouves == set()
    assert any(i.startswith("empire_harnais.evaluateur") for i in importes) or any(
        i.startswith("evaluateur") for i in importes
    ), "longcours.py doit employer empire_harnais.evaluateur (budget.py)"
    assert hashlib.sha256(BUDGET.read_bytes()).hexdigest() == SHA_BUDGET


# ------------------------------------------------------------------ L2-2


def test_l2_2_un_socle_tout_vert_est_vert_et_porte_ses_cles(tmp_path):
    r = rapport(tmp_path, [controle("a"), controle("b")], [acquis("doc")])
    for cle in (
        "jalon",
        "date",
        "vert",
        "controles",
        "acquis",
        "rouges",
        "instables",
        "retires",
        "acquis_non_reverifies",
        "instabilite",
    ):
        assert cle in r, cle
    assert r["jalon"] == "J4"
    assert r["date"] == MOMENT.isoformat()
    assert r["vert"] is True
    assert r["rouges"] == [] and r["retires"] == [] and r["acquis_non_reverifies"] == []
    assert r["instabilite"] == 0


def test_l2_2_un_controle_rouge_rend_le_socle_rouge_et_se_nomme(tmp_path):
    r = rapport(tmp_path, [controle("a"), controle("regression_b", "rouge")])
    assert r["vert"] is False
    assert r["rouges"] == ["regression_b"]


def test_l2_2_un_acquis_non_reverifie_rend_le_socle_rouge(tmp_path):
    r = rapport(tmp_path, [controle("a")], [acquis("doc"), acquis("garde_lu", False)])
    assert r["vert"] is False
    assert r["acquis_non_reverifies"] == ["garde_lu"]


def test_l2_2_un_socle_sans_controle_n_est_jamais_vert(tmp_path):
    r = rapport(tmp_path, [], [acquis("doc")])
    assert r["vert"] is False


def test_l2_2_les_entrees_ne_changent_pas(tmp_path):
    controles = [controle("a"), controle("b", "rouge")]
    acq = [acquis("doc")]
    avant = copy.deepcopy((controles, acq))
    r = lc().rapport_socle(
        jalon="J4",
        controles=controles,
        acquis=acq,
        maintenant=MOMENT,
        reglages=reglages(tmp_path),
    )
    assert (controles, acq) == avant
    r["controles"].append(controle("z"))
    assert len(controles) == 2


@pytest.mark.parametrize(
    ("jalon", "controles", "acq", "nomme"),
    [
        ("../J4", [controle("a")], [], "jalon"),
        ("J4/x", [controle("a")], [], "jalon"),
        ("", [controle("a")], [], "jalon"),
        ("J4", [controle("a", "jaune")], [], "jaune"),
        ("J4", [controle("doublon_x"), controle("doublon_x")], [], "doublon_x"),
        ("J4", [controle("")], [], "nom"),
        ("J4", [controle("a")], [{"nom": "doc", "reverifie": "oui"}], "reverifie"),
    ],
)
def test_l2_2_les_entrees_mal_formees_sont_refusees_et_nommees(
    tmp_path, jalon, controles, acq, nomme
):
    with pytest.raises(ValueError, match=nomme):
        lc().rapport_socle(
            jalon=jalon,
            controles=controles,
            acquis=acq,
            maintenant=MOMENT,
            reglages=reglages(tmp_path),
        )


def test_l2_2_un_moment_sans_fuseau_est_refuse(tmp_path):
    with pytest.raises(ValueError):
        lc().rapport_socle(
            jalon="J4",
            controles=[controle("a")],
            acquis=[],
            maintenant=datetime(2026, 11, 18, 10, 0),
            reglages=reglages(tmp_path),
        )


# ------------------------------------------------------------------ L2-3


def _cent(instables: int) -> list[dict]:
    return [
        controle(f"c{i}", "instable" if i < instables else "vert") for i in range(100)
    ]


def test_l2_3_un_instable_sur_cent_reste_vert_au_seuil_par_defaut(tmp_path):
    r = rapport(tmp_path, _cent(1))
    assert r["vert"] is True
    assert r["instables"] == ["c0"]
    assert r["instabilite"] == pytest.approx(0.01)


def test_l2_3_deux_instables_sur_cent_rendent_rouge_au_seuil_par_defaut(tmp_path):
    r = rapport(tmp_path, _cent(2))
    assert r["vert"] is False
    assert r["rouges"] == []


@pytest.mark.parametrize(("seuil", "vert"), [(0.01, False), (0.5, True)])
def test_l2_3_essai_a_deux_valeurs_de_socle_instabilite_max(tmp_path, seuil, vert):
    r = rapport(tmp_path, _cent(30), socle_instabilite_max=seuil)
    assert r["vert"] is vert


# ------------------------------------------------------------------ L2-4


def test_l2_4_un_controle_retire_rend_rouge_le_cliquet(tmp_path):
    avant = rapport(tmp_path, [controle("a"), controle("b")], [acquis("doc")])
    apres = rapport(
        tmp_path,
        [controle("a")],
        [acquis("doc")],
        precedent=avant,
        moment=MOMENT + timedelta(days=1),
    )
    assert apres["retires"] == ["b"]
    assert apres["vert"] is False


def test_l2_4_un_acquis_retire_rend_rouge_le_cliquet(tmp_path):
    avant = rapport(tmp_path, [controle("a")], [acquis("doc"), acquis("garde_lu")])
    apres = rapport(
        tmp_path,
        [controle("a")],
        [acquis("doc")],
        precedent=avant,
        moment=MOMENT + timedelta(days=1),
    )
    assert apres["retires"] == ["garde_lu"]
    assert apres["vert"] is False


def test_l2_4_un_controle_ajoute_garde_le_socle_vert(tmp_path):
    avant = rapport(tmp_path, [controle("a")])
    apres = rapport(
        tmp_path,
        [controle("a"), controle("defaut_trouve")],
        precedent=avant,
        moment=MOMENT + timedelta(days=1),
    )
    assert apres["retires"] == []
    assert apres["vert"] is True


# ------------------------------------------------------------------ L2-5


def test_l2_5_le_rapport_s_ecrit_date_par_jalon_et_se_relit_a_l_identique(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    r = lc().rapport_socle(
        jalon="J4",
        controles=[controle("a")],
        acquis=[acquis("doc")],
        maintenant=MOMENT,
        reglages=reg,
    )
    chemin = Path(lc().ecrire_rapport_socle(r, reg))
    assert chemin == tmp_path / "rapports" / "socle-J4-20261118T101530Z.json"
    assert json.loads(chemin.read_text(encoding="utf-8")) == r


def test_l2_5_la_date_du_nom_est_en_temps_universel(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    paris = timezone(timedelta(hours=1))
    r = lc().rapport_socle(
        jalon="J4",
        controles=[controle("a")],
        acquis=[],
        maintenant=datetime(2026, 11, 18, 11, 15, 30, tzinfo=paris),
        reglages=reg,
    )
    assert (
        Path(lc().ecrire_rapport_socle(r, reg)).name == "socle-J4-20261118T101530Z.json"
    )


def test_l2_5_un_rapport_ecrit_n_est_jamais_ecrase(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    r = lc().rapport_socle(
        jalon="J4",
        controles=[controle("a")],
        acquis=[],
        maintenant=MOMENT,
        reglages=reg,
    )
    chemin = Path(lc().ecrire_rapport_socle(r, reg))
    contenu = chemin.read_bytes()
    rouge = lc().rapport_socle(
        jalon="J4",
        controles=[controle("a", "rouge")],
        acquis=[],
        maintenant=MOMENT,
        reglages=reg,
    )
    with pytest.raises(FileExistsError):
        lc().ecrire_rapport_socle(rouge, reg)
    assert chemin.read_bytes() == contenu


@pytest.mark.parametrize("valeur", ["nomme", None])
def test_l2_5_essai_a_deux_valeurs_de_socle_rapports(tmp_path, valeur):
    dossier = tmp_path / "ailleurs" / "socle"
    reg = reglages(tmp_path, socle_rapports=str(dossier) if valeur else None)
    (tmp_path / "empire").mkdir()
    r = lc().rapport_socle(
        jalon="J4",
        controles=[controle("a")],
        acquis=[],
        maintenant=MOMENT,
        reglages=reg,
    )
    chemin = Path(lc().ecrire_rapport_socle(r, reg))
    attendu = dossier if valeur else tmp_path / "empire" / "Socle"
    assert chemin.parent == attendu
    assert chemin.is_file()


# ------------------------------------------------------------------ L2-6


def _ecrire(tmp_path, reg, jalon, moment, controles):
    r = lc().rapport_socle(
        jalon=jalon, controles=controles, acquis=[], maintenant=moment, reglages=reg
    )
    return r, Path(lc().ecrire_rapport_socle(r, reg))


def test_l2_6_les_rapports_se_trient_par_leur_date_pas_par_le_fichier(tmp_path):
    import os

    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    recent, chemin_recent = _ecrire(
        tmp_path, reg, "J4", MOMENT + timedelta(days=2), [controle("a")]
    )
    ancien, chemin_ancien = _ecrire(tmp_path, reg, "J3", MOMENT, [controle("a")])
    # Le fichier du rapport ancien est le plus récemment touché : le tri l'ignore.
    os.utime(chemin_recent, (1_000_000, 1_000_000))
    rapports = lc().rapports_socle(reg)
    assert [r["date"] for r in rapports] == [ancien["date"], recent["date"]]
    assert lc().dernier_rapport(reg) == recent


def test_l2_6_le_filtre_par_jalon(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    j3, _ = _ecrire(tmp_path, reg, "J3", MOMENT, [controle("a")])
    _ecrire(tmp_path, reg, "J4", MOMENT + timedelta(days=1), [controle("a")])
    assert lc().rapports_socle(reg, jalon="J3") == [j3]
    assert lc().dernier_rapport(reg, jalon="J3") == j3
    assert lc().dernier_rapport(reg, jalon="J9") is None


def test_l2_6_un_dossier_absent_ne_rend_rien(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "absent"))
    assert lc().rapports_socle(reg) == []
    assert lc().dernier_rapport(reg) is None


def test_l2_6_un_autre_fichier_du_dossier_est_ignore(tmp_path):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    r, _ = _ecrire(tmp_path, reg, "J4", MOMENT, [controle("a")])
    (tmp_path / "rapports" / "notes.txt").write_text("rien", encoding="utf-8")
    assert lc().rapports_socle(reg) == [r]


@pytest.mark.parametrize("contenu", ["{pas du json", json.dumps({"jalon": "J4"})])
def test_l2_6_un_rapport_illisible_leve_et_nomme_son_fichier(tmp_path, contenu):
    reg = reglages(tmp_path, socle_rapports=str(tmp_path / "rapports"))
    _ecrire(tmp_path, reg, "J4", MOMENT, [controle("a")])
    faux = tmp_path / "rapports" / "socle-J4-20261119T000000Z.json"
    faux.write_text(contenu, encoding="utf-8")
    with pytest.raises(ValueError, match=faux.name):
        lc().rapports_socle(reg)


# ------------------------------------------------------------------ L2-7


def test_l2_7_un_socle_vert_laisse_passer_l_operation(tmp_path):
    r = rapport(tmp_path, [controle("a")], [acquis("doc")])
    assert lc().juger_socle(r, niveau="operation", reglages=reglages(tmp_path)) == []


def test_l2_7_un_socle_rouge_retient_et_nomme_chaque_cause(tmp_path):
    r = rapport(
        tmp_path,
        [controle("a"), controle("regression_b", "rouge")],
        [acquis("garde_lu", False)],
    )
    manques = lc().juger_socle(r, niveau="campagne", reglages=reglages(tmp_path))
    texte = "\n".join(manques)
    assert manques
    assert "regression_b" in texte
    assert "garde_lu" in texte


def test_l2_7_un_socle_absent_retient(tmp_path):
    manques = lc().juger_socle(None, niveau="operation", reglages=reglages(tmp_path))
    assert manques
    assert "socle vert absent" in "\n".join(manques)


def test_l2_7_l_instabilite_retient_et_nomme_sa_cle(tmp_path):
    r = rapport(tmp_path, _cent(5))
    manques = lc().juger_socle(r, niveau="operation", reglages=reglages(tmp_path))
    assert "long_cours.socle_instabilite_max" in "\n".join(manques)


def test_l2_7_un_vert_ecrit_sur_un_socle_rouge_ne_passe_pas(tmp_path):
    r = rapport(tmp_path, [controle("a"), controle("regression_b", "rouge")])
    faux = {**r, "vert": True, "rouges": []}
    manques = lc().juger_socle(faux, niveau="operation", reglages=reglages(tmp_path))
    assert "regression_b" in "\n".join(manques)


def test_l2_7_le_cliquet_se_rejuge_avec_le_precedent(tmp_path):
    avant = rapport(tmp_path, [controle("a"), controle("controle_b")])
    # Un rapport écrit sans précédent : ses `retires` sont vides, le jugement les retrouve.
    apres = rapport(tmp_path, [controle("a")], moment=MOMENT + timedelta(days=1))
    assert apres["vert"] is True
    manques = lc().juger_socle(
        apres, niveau="operation", reglages=reglages(tmp_path), precedent=avant
    )
    assert manques
    assert "controle_b" in "\n".join(manques)


@pytest.mark.parametrize("niveau", ["eclair", "quete", None])
def test_l2_7_sous_le_seuil_par_defaut_rien_n_est_juge(tmp_path, niveau):
    r = rapport(tmp_path, [controle("a", "rouge")])
    assert lc().juger_socle(r, niveau=niveau, reglages=reglages(tmp_path)) == []
    assert lc().juger_socle(None, niveau=niveau, reglages=reglages(tmp_path)) == []


@pytest.mark.parametrize(("seuil", "retenue"), [("operation", False), ("quete", True)])
def test_l2_7_essai_a_deux_valeurs_de_socle_niveau_min(tmp_path, seuil, retenue):
    r = rapport(tmp_path, [controle("a", "rouge")])
    reg = reglages(tmp_path, socle_niveau_min=seuil)
    assert bool(lc().juger_socle(r, niveau="quete", reglages=reg)) is retenue
    assert lc().juger_socle(r, niveau="eclair", reglages=reg) == []


def test_l2_7_un_seuil_inconnu_est_refuse_et_nomme(tmp_path):
    r = rapport(tmp_path, [controle("a")])
    with pytest.raises(ValueError, match="long_cours.socle_niveau_min"):
        lc().juger_socle(
            r,
            niveau="operation",
            reglages=reglages(tmp_path, socle_niveau_min="bataille"),
        )


# ------------------------------------------------------------------ L2-13 (socle)


@pytest.mark.parametrize(
    ("controles", "statut"),
    [([controle("a")], "vert"), ([controle("secret_b", "rouge")], "rouge")],
)
def test_l2_13_l_evenement_du_socle_passe_le_flux_et_ne_porte_que_des_noms(
    tmp_path, controles, statut
):
    reg = reglages(tmp_path)
    r = rapport(tmp_path, controles)
    evenement = lc().evenement_socle(r)
    assert evenement == {
        "type": "socle_rapport",
        "statut": statut,
        "source": "longcours",
    }
    assert valider_flux(evenement, reg) == []
