"""controle-etape : les douze sorties valides passent ; un test par cas de refus (EX-059)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from empire_harnais.patron.controle_etape import controler_fichier, verifier_sortie
from empire_harnais.patron.documents import ErreurDocument

from .exemples import REGLAGES, copie, ecrire_md


def _verifier(
    n: int, sortie: dict, dossier: Path, reglages: dict | None = None
) -> list[str]:
    return verifier_sortie(n, sortie, reglages=reglages or {}, base=dossier)


@pytest.mark.parametrize("n", range(1, 13))
def test_sortie_valide_acceptee(n: int, sorties: dict, dossier: Path):
    assert _verifier(n, sorties[n], dossier, REGLAGES) == []


@pytest.mark.parametrize("n", range(1, 13))
def test_fichier_valide_accepte(n: int, sorties: dict, dossier: Path):
    chemin = ecrire_md(dossier / f"sortie-{n}.md", sorties[n])
    assert controler_fichier(chemin, reglages=REGLAGES).manques == []


def test_refus_champ_absent(sorties, dossier):
    sortie = copie(sorties[2])
    del sortie["destination"]
    assert _verifier(2, sortie, dossier) == ["champ absent : destination"]


def test_refus_champ_vide(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["titre"] = "   "
    assert _verifier(1, sortie, dossier) == ["champ vide : titre"]


def test_refus_champ_imbrique_absent(sorties, dossier):
    sortie = copie(sorties[1])
    del sortie["tolerances"]["qualite"]
    assert _verifier(1, sortie, dossier) == ["champ absent : tolerances.qualite"]


def test_refus_type(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["intensite_controle"] = "trois"
    assert _verifier(1, sortie, dossier) == [
        "type attendu entier : intensite_controle = « trois »"
    ]


def test_refus_hors_bornes(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["confiance"] = 1.4
    assert _verifier(1, sortie, dossier) == ["hors bornes : confiance = 1.4 (de 0 à 1)"]


def test_refus_valeur_non_permise(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["terrain"] = "flou"
    assert _verifier(1, sortie, dossier) == [
        "valeur non permise : terrain = « flou » (permis : clair, complique, complexe, chaotique)"
    ]


def test_refus_liste_vide(sorties, dossier):
    sortie = copie(sorties[2])
    sortie["hors_perimetre"] = []
    assert _verifier(2, sortie, dossier) == ["liste vide : hors_perimetre"]


def test_refus_date_invalide(sorties, dossier):
    sortie = copie(sorties[2])
    sortie["echeance"] = "demain"
    assert _verifier(2, sortie, dossier) == [
        "date attendue (AAAA-MM-JJ) : echeance = « demain »"
    ]


def test_refus_booleen_non_permis(sorties, dossier):
    sortie = copie(sorties[12])
    sortie["demobilisation"]["acces_revoques"] = False
    assert _verifier(12, sortie, dossier) == [
        "valeur non permise : demobilisation.acces_revoques = « False » (permis : True)"
    ]


def test_refus_sans_source(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = []
    assert _verifier(3, sortie, dossier) == ["source absente : sources (au moins une)"]


def test_refus_source_introuvable(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = [str(dossier / "absent.md")]
    assert _verifier(3, sortie, dossier) == [
        f"source introuvable : {dossier / 'absent.md'}"
    ]


def test_refus_chemin_de_livrable_introuvable(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["livrables"][0]["chemin"] = str(dossier / "absent.pdf")
    assert _verifier(9, sortie, dossier) == [
        f"chemin introuvable : livrables[0].chemin = {dossier / 'absent.pdf'}"
    ]


def test_refus_etape_differente(sorties, dossier):
    sortie = copie(sorties[2])
    sortie["etape"] = 3
    assert _verifier(2, sortie, dossier) == ["étape attendue 2 : la sortie dit 3"]


def test_refus_etape_inconnue(sorties, dossier):
    assert _verifier(13, sorties[2], dossier) == ["étape inconnue : 13 (de 1 à 12)"]


@pytest.mark.parametrize("etape", [True, False, 1.0, 2.0, "1", None])
def test_refus_etape_non_entiere(etape, sorties, dossier):
    """bool et float ne passent pas pour un entier : True ne vaut pas l'étape 1."""
    assert verifier_sortie(etape, sorties[1], reglages={}, base=dossier) == [
        f"étape inconnue : {etape} (de 1 à 12)"
    ]


def test_sortie_yaml_sans_egard_a_la_casse(sorties, dossier):
    """Une sortie `.YAML` (fichier YAML entier) se lit comme une `.yaml`."""
    chemin = dossier / "mission.YAML"
    chemin.write_text(yaml.safe_dump(sorties[2], allow_unicode=True), encoding="utf-8")
    assert controler_fichier(chemin, reglages={}).manques == []


def test_refus_sortie_illisible(dossier):
    assert _verifier(2, ["pas", "un", "dictionnaire"], dossier) == [
        "sortie illisible : un dictionnaire YAML est attendu"
    ]


def test_refus_condition_non_tenue(sorties, dossier):
    sortie = copie(sorties[5])
    del sortie["manques"][0]["a_qui"]
    assert _verifier(5, sortie, dossier) == [
        "champ exigé : manques[0].a_qui (sort = demande)"
    ]


def test_refus_accord_du_monarque_manquant(sorties, dossier):
    sortie = copie(sorties[5])
    sortie["manques"][1]["engage_argent"] = True
    assert _verifier(5, sortie, dossier) == [
        "champ exigé : manques[1].accord_monarque (engage_argent = True)"
    ]


def test_refus_condition_au_premier_niveau(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["carte_assemblage"] = True
    assert _verifier(9, sortie, dossier) == [
        "champ exigé : assemblage (carte_assemblage = True)"
    ]


def test_refus_commande_sans_vue_rouge(sorties, dossier):
    sortie = copie(sorties[9])
    del sortie["preuves"][0]["vue_rouge"]
    assert _verifier(9, sortie, dossier) == [
        "champ exigé : preuves[0].vue_rouge (nature = commande)"
    ]


# Un refus par type de formes.py, au message exact.


@pytest.mark.parametrize(
    ("n", "champ", "valeur", "attendu"),
    [
        (1, "titre", [1], "type attendu texte : titre = « [1] »"),
        (1, "confiance", "haute", "type attendu nombre : confiance = « haute »"),
        (1, "urgence", "non", "type attendu booleen : urgence = « non »"),
        (2, "hors_perimetre", "rien", "type attendu liste : hors_perimetre = « rien »"),
        (1, "tolerances", "x", "type attendu objet : tolerances = « x »"),
        (1, "outils", ["a"], "type attendu dictionnaire : outils = « ['a'] »"),
    ],
)
def test_refus_type_par_forme(sorties, dossier, n, champ, valeur, attendu):
    sortie = copie(sorties[n])
    sortie[champ] = valeur
    assert _verifier(n, sortie, dossier) == [attendu]


def test_refus_source_vide_dans_la_liste(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = [str(dossier / "rythme.md"), ""]
    assert _verifier(3, sortie, dossier) == ["champ vide : sources[1]"]


def test_refus_source_relative_introuvable(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = ["inexistant/relatif.md"]
    assert _verifier(3, sortie, dossier) == [
        f"source introuvable : inexistant/relatif.md ({dossier / 'inexistant' / 'relatif.md'})"
    ]


def test_source_relative_resolue_contre_le_dossier(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = ["rythme.md", "./rythme.md", "carte de la demande"]
    assert _verifier(3, sortie, dossier) == []


def test_source_url_ou_texte_libre_acceptee(sorties, dossier):
    sortie = copie(sorties[3])
    sortie["sources"] = ["https://exemple.org/page", "entretien du 28 octobre"]
    assert _verifier(3, sortie, dossier) == []


# controler_fichier : un fichier qui ne se lit pas est une erreur d'usage nommée (documents.py).


def test_fichier_sans_champ_etape(tmp_path):
    chemin = ecrire_md(tmp_path / "x.md", {"titre": "sans étape"})
    with pytest.raises(ErreurDocument) as e:
        controler_fichier(chemin, reglages={})
    assert str(e.value) == "étape absente du frontmatter de x.md (champ etape)"


def test_fichier_frontmatter_non_ferme(tmp_path):
    chemin = tmp_path / "x.md"
    chemin.write_text("---\netape: 2\n", encoding="utf-8")
    with pytest.raises(ErreurDocument) as e:
        controler_fichier(chemin, reglages={})
    assert str(e.value) == "frontmatter non fermé : une ligne `---` manque"


def test_fichier_frontmatter_yaml_invalide(tmp_path):
    chemin = tmp_path / "x.md"
    chemin.write_text("---\netape: [2\n---\n", encoding="utf-8")
    with pytest.raises(ErreurDocument) as e:
        controler_fichier(chemin, reglages={})
    assert str(e.value) == (
        "frontmatter YAML invalide : expected ',' or ']', but got '<stream end>' "
        "(ligne 2, colonne 10)"
    )


def test_fichier_yaml_seul_invalide(tmp_path):
    chemin = tmp_path / "x.yaml"
    chemin.write_text("etape: 2\ntitre: [a\n", encoding="utf-8")
    with pytest.raises(ErreurDocument) as e:
        controler_fichier(chemin, reglages={})
    assert str(e.value) == (
        "YAML invalide : expected ',' or ']', but got '<stream end>' (ligne 3, colonne 1)"
    )


def test_mention_interdite_sans_accents(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["titre"] = "Rythme A PRECISER"
    assert _verifier(1, sortie, dossier) == [
        "mention interdite : « à préciser » (titre)"
    ]


def test_mention_interdite_accents_dans_le_reglage(sorties, dossier):
    sortie = copie(sorties[1])
    sortie["titre"] = "Rythme à définir"
    reglages = {"patron": {"mentions_interdites": ["a definir"]}}
    assert _verifier(1, sortie, dossier, reglages) == [
        "mention interdite : « a definir » (titre)"
    ]


# Le niveau imposé par la carte (EX-056) : il prime sur celui que déclare la sortie.


def test_niveau_impose_prime(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["niveau"] = "eclair"
    del sortie["outils"]
    assert _verifier(9, sortie, dossier) == []
    manques = verifier_sortie(9, sortie, {}, base=dossier, niveau="operation")
    assert manques[0] == "niveau attendu operation : la sortie dit eclair"
    assert "outil obligatoire absent : assemblage (seuil : operation)" in manques


def test_niveau_impose_inconnu_refuse(sorties, dossier):
    assert verifier_sortie(9, sorties[9], {}, base=dossier, niveau="titan") == [
        "niveau inconnu : titan (permis : eclair, quete, operation, campagne)"
    ]


def test_niveau_impose_garde_le_manque_de_forme(sorties, dossier):
    """Une sortie sans niveau reste refusée pour son champ absent, pas réécrite."""
    sortie = copie(sorties[2])
    del sortie["niveau"]
    manques = verifier_sortie(2, sortie, {}, base=dossier, niveau="operation")
    assert "champ absent : niveau" in manques


def test_fichier_outils_exiges_au_niveau_impose(sorties, dossier):
    sortie = copie(sorties[9])
    sortie["niveau"] = "eclair"
    chemin = ecrire_md(dossier / "execution.md", sortie)
    assert controler_fichier(chemin, reglages={}).outils_exiges == []
    r = controler_fichier(chemin, reglages={}, etape=9, niveau="operation")
    assert r.outils_exiges == [
        "tests_avant",
        "gel_critere",
        "carnet_de_marche",
        "enlisement_budgets_releve",
        "socle_vert",
        "assemblage",
    ]
    assert r.manques == ["niveau attendu operation : la sortie dit eclair"]
