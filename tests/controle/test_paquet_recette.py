"""A3-7 · Le paquet de recette d'un jalon (R90), sur une recette synthétique de trois lignes
écrite sous `tmp_path`.

Interface : `paquet_recette(recette, lignes, preuves, reports) -> dict` ; `recette` est le
chemin d'un `[source privée]` (tableau `| ID | Exigence | Preuve attendue | Jalon | Statut |`),
`lignes` la liste des identifiants, `preuves` et `reports` des tables identifiant vers entrée.
Le paquet porte `lignes`, dans l'ordre donné, chacune `id`, `exigence`, `preuve_attendue` et
`jalon`, cellule pour cellule. Il se consigne par `consigner` (A3-6). Un refus lève
`ValueError`, qui nomme ce qui est refusé.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .aides import faux_secret

CELLULES = {
    "R01": (
        "Une vraie Quête est jouée de bout en bout, « chaque porte » tenue par du code",
        "la carte racine, ses cartes filles, et `flux/AAAA-MM-JJ.jsonl`",
        "J5",
        "vérifié par le Contrôleur neuf TEMOIN-STATUT-UN",
    ),
    "R02": (
        "Le harnais est réglé par `empire.yaml` ; changer une valeur change le comportement",
        "le dépôt, sa suite de tests verte, et deux essais à deux valeurs",
        "J2, puis J3",
        "au vert pour J1 (preuve : verdicts.json) TEMOIN-STATUT-DEUX",
    ),
    "R03": (
        "Une décision D2 est menée au protocole, fiche écrite avant le résultat",
        "la fiche de décision, le mémoire de dissidence et sa réponse",
        "J2",
        "en échec TEMOIN-STATUT-TROIS",
    ),
}


@pytest.fixture
def recette(tmp_path: Path) -> Path:
    lignes = [
        "# Recette d'essai",
        "",
        "| ID | Exigence | Preuve attendue | Jalon | Statut |",
        "| --- | --- | --- | --- | --- |",
    ]
    for ident, (exigence, preuve, jalon, statut) in CELLULES.items():
        lignes.append(f"| {ident} | {exigence} | {preuve} | {jalon} | {statut} |")
    chemin = tmp_path / "recette.md"
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return chemin


PREUVES = {"R01": {"chemin": "[source privée]"}, "R02": "le relevé des clés"}
REPORTS = {"R03": "la part de J3 reportée par le Monarque"}


def test_a3_7_chaque_ligne_recopiee_cellule_pour_cellule(controle, recette):
    """A3-7 : pour chaque ligne, le paquet porte son identifiant, son exigence, sa preuve
    attendue et son jalon, recopiés cellule pour cellule, à l'octet près."""
    paquet = controle.paquet_recette(recette, ["R02", "R01", "R03"], PREUVES, REPORTS)
    assert [x["id"] for x in paquet["lignes"]] == ["R02", "R01", "R03"]
    for ligne in paquet["lignes"]:
        exigence, preuve, jalon, _ = CELLULES[ligne["id"]]
        assert ligne["exigence"].encode() == exigence.encode()
        assert ligne["preuve_attendue"].encode() == preuve.encode()
        assert ligne["jalon"].encode() == jalon.encode()


def test_a3_7_le_paquet_porte_les_preuves_et_les_reports_donnes(controle, recette):
    """A3-7 : les preuves et les reports donnés entrent au paquet."""
    paquet = controle.paquet_recette(recette, ["R01", "R02", "R03"], PREUVES, REPORTS)
    texte = json.dumps(paquet, ensure_ascii=False)
    assert "[source privée]" in texte
    assert "le relevé des clés" in texte
    assert "la part de J3 reportée par le Monarque" in texte


def test_a3_7_la_colonne_statut_n_y_entre_pas(controle, reglages, recette, tmp_path):
    """A3-7 : la colonne Statut n'entre pas au paquet, ni aux octets consignés."""
    paquet = controle.paquet_recette(recette, ["R01", "R02", "R03"], PREUVES, REPORTS)
    texte = json.dumps(paquet, ensure_ascii=False)
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    chemin, _ = controle.consigner(paquet, dossier, reglages)
    octets = Path(chemin).read_bytes()
    assert json.loads(octets) == paquet
    for temoin in ("TEMOIN-STATUT-UN", "TEMOIN-STATUT-DEUX", "TEMOIN-STATUT-TROIS"):
        assert temoin not in texte and temoin.encode() not in octets
    assert "vérifié par le Contrôleur neuf" not in texte


@pytest.mark.parametrize("champ", ["verdicts", "raisonnement", "statut"])
@pytest.mark.parametrize("ou", ["preuves", "reports"])
def test_a3_7_une_entree_qui_porte_un_verdict_est_refusee_nommee(
    controle, recette, champ, ou
):
    """A3-7 : une entrée qui porte `verdicts`, `raisonnement` ou `statut` est refusée, nommée."""
    entree = {"chemin": "[source privée]", champ: "TEMOIN-INTERDIT"}
    preuves = {**PREUVES, "R01": entree} if ou == "preuves" else PREUVES
    reports = {**REPORTS, "R03": entree} if ou == "reports" else REPORTS
    with pytest.raises(ValueError, match=champ):
        controle.paquet_recette(recette, ["R01", "R02", "R03"], preuves, reports)


def test_a3_7_un_identifiant_absent_de_la_recette_est_refuse(controle, recette):
    """A3-7 : un identifiant absent de la recette est refusé."""
    with pytest.raises(ValueError, match="R99"):
        controle.paquet_recette(recette, ["R01", "R99"], PREUVES, REPORTS)


def test_a3_7_le_paquet_est_controle_contre_les_secrets(
    controle, reglages, recette, tmp_path
):
    """A3-7 : le paquet est contrôlé contre les secrets, comme en A3-6 : refusé, non consigné,
    le champ nommé, jamais la valeur."""
    secret = faux_secret()
    preuves = {**PREUVES, "R02": f"la clé {secret}"}
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    with pytest.raises(ValueError) as refus:
        paquet = controle.paquet_recette(
            recette, ["R01", "R02", "R03"], preuves, REPORTS
        )
        controle.consigner(paquet, dossier, reglages)
    assert secret not in str(refus.value)
    assert "preuves" in str(refus.value) or "R02" in str(refus.value)
    assert list(dossier.iterdir()) == []
