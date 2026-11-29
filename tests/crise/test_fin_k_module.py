"""K-14 à K-16 : agnostique et borné, la sous-commande, la doc (spec du paquet K)."""

from __future__ import annotations

import ast
import io
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    T0,
    UTC,
    Horloge,
    crise,
    declarer,
    decision_complete,
    dossier_ecrits,
    reflexion_complete,
    reglages_pour,
    releve,
    temps_complets,
)

HARNAIS = Path(__file__).resolve().parents[2]
PAQUET = HARNAIS / "src" / "empire_harnais" / "crise"
DOC = HARNAIS / "docs" / "crise.md"
INTERDITS = ("Le Monarque", "pegase", "pegase", "Monarque", "Amadeus", "/Users/")


def _fichiers_du_paquet() -> list[Path]:
    assert PAQUET.is_dir(), f"paquet absent : {PAQUET}"
    return sorted(
        p for p in PAQUET.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    )


# ------------------------------------------------------------------ K-14


def test_k_14_le_paquet_et_ses_modules():
    noms = {p.name for p in _fichiers_du_paquet()}
    attendus = {
        "__init__.py", "__main__.py", "modes.py", "registre.py", "horloges.py",
        "periodes.py", "main_courante.py", "gabarits.py", "ecrits.py", "cli.py",
    }  # fmt: skip
    assert attendus <= noms


def test_k_14_agnostique():
    fautes = []
    for p in _fichiers_du_paquet():
        texte = p.read_text(encoding="utf-8")
        fautes += [f"{p.name} : {mot}" for mot in INTERDITS if mot in texte]
    assert fautes == []


def test_k_14_aucun_processus_ni_reseau():
    fautes = []
    for p in _fichiers_du_paquet():
        if p.suffix != ".py":
            continue
        arbre = ast.parse(p.read_text(encoding="utf-8"))
        for noeud in ast.walk(arbre):
            noms: list[str] = []
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif isinstance(noeud, ast.ImportFrom) and noeud.module:
                noms = [noeud.module]
            for nom in noms:
                racine = nom.split(".")[0]
                if racine in (
                    "subprocess",
                    "socket",
                    "urllib",
                    "http",
                    "requests",
                    "httpx",
                ):
                    fautes.append(f"{p.name} : {nom}")
            if isinstance(noeud, ast.Attribute) and noeud.attr in (
                "system",
                "popen",
                "fork",
                "execv",
            ):
                fautes.append(f"{p.name} : {noeud.attr}")
    assert fautes == []


def test_k_14_aucun_defauts_yaml_et_le_chargement_tient():
    assert PAQUET.is_dir(), f"paquet absent : {PAQUET}"
    assert not (PAQUET / "defauts.yaml").exists()
    from empire_harnais import config

    reglages = config.charger(HARNAIS / "empire.yaml")
    assert reglages["crise"]["horloges"]["rgpd"] == ["72h"]


def test_k_14_n_ecrit_que_sous_le_dossier_de_crise_et_le_flux(tmp_path):
    reglages = reglages_pour(tmp_path)
    avant = set(releve(tmp_path))
    h = Horloge()
    declarer(
        reglages, h, "crise", declencheurs=["enjeux_depassent"], departs={"rgpd": T0}
    )
    p = crise("periodes")
    p.ouvrir(tempo="debut", duree="2h", reglages=reglages, horloge=h)
    p.clore(1, temps=temps_complets(), decisions=[decision_complete()],
            reflexion=reflexion_complete(), reglages=reglages, horloge=h.avancer(hours=2))  # fmt: skip
    reg = crise("registre")
    reg.redescendre("alerte", auteur="orchestrateur", raison="stable", reglages=reglages,
                    horloge=h.avancer(hours=1))  # fmt: skip
    reg.redescendre("veille", auteur="orchestrateur", raison="fin", reglages=reglages,
                    horloge=h.avancer(hours=1),
                    criteres_sortie=dict.fromkeys(CRITERES_SORTIE, True))  # fmt: skip
    declarer(reglages, h.avancer(hours=1), "alerte", exercice=True)
    crise("main_courante").ecrire(
        nom="fin", debut=T0, fin=T0 + timedelta(days=1), reglages=reglages
    )
    neufs = set(releve(tmp_path)) - avant
    assert neufs
    hors = [n for n in neufs if not n.startswith(("Empire/Crise/", "Empire/Flux/"))]
    assert hors == []


# ------------------------------------------------------------------ K-15


def principal(argv, reglages):
    sortie = io.StringIO()
    code = crise("cli").principal(argv, reglages=reglages, sortie=sortie)
    return code, sortie.getvalue()


def test_k_15_etat(tmp_path):
    reglages = reglages_pour(tmp_path)
    code, texte = principal(["etat"], reglages)
    assert code == 0 and "veille" in texte
    declarer(reglages, Horloge(), "alerte")
    code, texte = principal(["etat"], reglages)
    assert code == 0 and "alerte" in texte


def test_k_15_echeances(tmp_path):
    code, texte = principal(
        ["echeances", "nis2", "2027-01-31T10:00:00Z"], reglages_pour(tmp_path)
    )
    assert code == 0
    assert texte.splitlines() == [
        "24h 2027-02-01T10:00:00Z",
        "72h 2027-02-03T10:00:00Z",
        "1mois 2027-02-28T10:00:00Z",
    ]


def test_k_15_main_courante(tmp_path):
    reglages = reglages_pour(tmp_path)
    declarer(reglages, Horloge(), "alerte")
    code, texte = principal(
        [
            "main-courante",
            "--debut",
            "2027-03-01T00:00:00Z",
            "--fin",
            "2027-03-02T00:00:00Z",
        ],
        reglages,
    )
    assert code == 0
    assert (
        "2027-03-01T09:00:00Z | orchestrateur | crise.declaration | alerte | - | - | -"
        in texte.splitlines()
    )


def test_k_15_declarer_puis_redescendre(tmp_path):
    reglages = reglages_pour(tmp_path)
    code, texte = principal(
        ["declarer", "alerte", "--auteur", "orchestrateur", "--chef", "orchestrateur",
         "--objectif", "contenir", "--declencheur", "visible_exterieur"],
        reglages,
    )  # fmt: skip
    assert code == 0 and "alerte" in texte
    assert crise("registre").etat(reglages)["mode"] == "alerte"
    argv = ["redescendre", "veille", "--auteur", "orchestrateur", "--raison", "fin"]
    for c in CRITERES_SORTIE:
        argv += ["--critere", c]
    code, texte = principal(argv, reglages)
    assert code == 0 and "veille" in texte
    assert crise("registre").etat(reglages)["mode"] == "veille"


def test_k_15_acte_refuse_rend_2(tmp_path):
    reglages = reglages_pour(tmp_path)
    code, texte = principal(
        ["declarer", "alerte", "--auteur", "orchestrateur", "--chef", "orchestrateur",
         "--objectif", "contenir", "--declencheur", "pluie"],
        reglages,
    )  # fmt: skip
    assert code == 2 and texte.strip()
    assert crise("registre").etat(reglages)["mode"] == "veille"


@pytest.mark.parametrize(
    "argv",
    [["inconnue"], ["echeances", "rgpd"], ["echeances", "rgpd", "hier"], []],
)
def test_k_15_argument_mal_forme_rend_2(tmp_path, argv):
    code, _ = principal(argv, reglages_pour(tmp_path))
    assert code == 2


def test_k_15_verifier(tmp_path):
    reglages = reglages_pour(tmp_path)
    # la sous-commande juge à l'heure réelle : la copie est datée d'avant
    dossier = dossier_ecrits(tmp_path, Horloge(datetime(2026, 1, 1, tzinfo=UTC)))
    code, texte = principal(["verifier", str(dossier)], reglages)
    assert code == 0 and "ÉCHEC" not in texte
    (dossier / "second-canal.md").unlink()
    code, texte = principal(["verifier", str(dossier)], reglages)
    assert code == 1
    assert any(x.startswith("ÉCHEC second-canal.md : ") for x in texte.splitlines())


# ------------------------------------------------------------------ K-16

MOTS_DE_LA_DOC = (
    "declarer", "redescendre", "etat", "veille_du_chef", "echeances", "ouvrir", "clore",
    "verifier_decision", "produire", "gabarit", "verifier_liste_urgence",
    "verifier_marche_manuelle", "faire_copie", "verifier_copie", "verifier_scenario",
    "verifier_retex", "verifier_second_canal", "verifier_dossier",
    "crise.declaration", "crise.redescente", "crise.calculateur", "crise.periode",
    "crise.reflexion", "crise.decision", "crise-exercice",
    "empire crise etat", "main-courante", "verifier",
    "crise.dossier", "crise.declencheurs", "crise.scenarios", "crise.cycle",
    "crise.redescente.saut_max", "crise.sortie.criteres",
    "crise.seuils_outils.calculateur_echeances",
    "Le flux est la seule source de la main courante.",
)  # fmt: skip


@pytest.mark.parametrize("mot", MOTS_DE_LA_DOC)
def test_k_16_la_doc(mot):
    assert DOC.is_file(), f"doc absente : {DOC}"
    assert mot in DOC.read_text(encoding="utf-8")
