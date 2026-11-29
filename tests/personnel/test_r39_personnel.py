"""A5-12 : les 12 clés `personnel.*`, deux valeurs, deux comportements (R39).

Chaque clé a son test `test_r39_personnel__<clé>` : il joue le cas de la table d'A5-12 avec les
deux valeurs et vérifie les deux comportements, chacun attendu. Chaque clé, et
`profils.controleur`, `principal.nom` et `chemins.personnel`, se lit par son nom pointé entier, en
littéral, dans le code de `src/empire_harnais/personnel/`, hors docstring ([source privée],
règle 5 ; [source privée]). Source : [source privée] ; [source privée].
"""

from __future__ import annotations

from .donnees import (
    SKILL_ANTI_COMPLAISANCE,
    SRC_PERSONNEL,
    Horloge,
    cles_non_lues,
    fiche_chaleur,
    fiche_complete,
    reglages,
)

CLES_LUES = (
    "personnel.actif",
    "personnel.chaleur_comparaison",
    "personnel.chaleur_seuil",
    "personnel.complaisance",
    "personnel.importance",
    "personnel.raisons_a_redire",
    "personnel.refroidissement",
    "personnel.regret_horizons",
    "personnel.revues",
    "personnel.rumination_tours",
    "personnel.sure",
    "personnel.temoins",
    "profils.controleur",
    "principal.nom",  # V2-7 : à la place de monarque
    "chemins.personnel",
)


def _clore(dossier, fiche, surcharges):
    from empire_harnais import personnel

    return personnel.clore(fiche, reglages(dossier, surcharges), horloge=Horloge())


def _chaleur(dossier, fiche, surcharges):
    from empire_harnais import personnel

    verdict = personnel.juger_chaleur(
        fiche, {"choix": "le dire"}, reglages(dossier, surcharges), horloge=Horloge()
    )
    return verdict["verdict"]


def test_a5_12_chaque_cle_est_lue_par_son_nom_pointe_entier():
    """A5-12 : les 12 clés, `profils.controleur`, `principal.nom` et `chemins.personnel` sont écrites
    en littéral, nom pointé entier, dans le code d'exécution de `src/empire_harnais/personnel/`."""
    assert cles_non_lues(SRC_PERSONNEL, CLES_LUES) == []


def test_r39_personnel__actif(dossier):
    """A5-12, `personnel.actif` : décision personnelle sans signe et sans SURE ; `true` :
    clôture refusée, SURE manque ; `false` : verdict « module personnel inactif », aucune
    pièce exigée."""
    fiche = fiche_complete()
    del fiche["sure"]
    actif = _clore(dossier, fiche, {"personnel.actif": True})
    assert (actif["verdict"], actif["manquants"]) == ("refusée", ["sure"])
    inactif = _clore(dossier, fiche, {"personnel.actif": False})
    assert (inactif["verdict"], inactif["manquants"]) == (
        "module personnel inactif",
        [],
    )


def test_r39_personnel__chaleur_comparaison(dossier):
    """A5-12, `personnel.chaleur_comparaison` : chaleur 7, `sans_retour`, seuil 7 ;
    `au_moins` : seule une date admise (le choix refusé) ; `plus_de` : la règle ne retient pas
    le choix."""
    fiche = fiche_chaleur()
    fiche["chaleur"] = 7
    seuil = {"personnel.chaleur_seuil": 7}
    au_moins = _chaleur(
        dossier, fiche, {**seuil, "personnel.chaleur_comparaison": "au_moins"}
    )
    plus_de = _chaleur(
        dossier, fiche, {**seuil, "personnel.chaleur_comparaison": "plus_de"}
    )
    assert (au_moins, plus_de) == ("refusée", "admise")


def test_r39_personnel__chaleur_seuil(dossier):
    """A5-12, `personnel.chaleur_seuil` : chaleur 8, `sans_retour`, `au_moins` ; 7 : seule une
    date admise (le choix refusé) ; 9 : la règle ne retient pas le choix."""
    fiche = fiche_chaleur()
    assert fiche["chaleur"] == 8
    comparaison = {"personnel.chaleur_comparaison": "au_moins"}
    sept = _chaleur(dossier, fiche, {**comparaison, "personnel.chaleur_seuil": 7})
    neuf = _chaleur(dossier, fiche, {**comparaison, "personnel.chaleur_seuil": 9})
    assert (sept, neuf) == ("refusée", "admise")


def test_r39_personnel__complaisance(dossier):
    """A5-12, `personnel.complaisance` : le skill anti-complaisance livré ; `regles: 12` : le
    contrôle du skill passe ; `regles: 13` : refus « 12 règles écrites, 13 exigées »."""
    from empire_harnais import personnel

    skill = SKILL_ANTI_COMPLAISANCE / "SKILL.md"
    douze = personnel.controler_anti_complaisance(
        skill, reglages(dossier, {"personnel.complaisance.regles": 12})
    )
    assert douze["verdict"] == "passe"
    treize = personnel.controler_anti_complaisance(
        skill, reglages(dossier, {"personnel.complaisance.regles": 13})
    )
    assert treize["verdict"] == "refusé"
    assert any("12 règles écrites, 13 exigées" in m for m in treize["motifs"])


def test_r39_personnel__importance(dossier):
    """A5-12, `personnel.importance` : une importance notée 6 ; {min: 0, max: 5} : refus qui
    nomme l'importance ; {min: 0, max: 6} : admise."""
    from empire_harnais import personnel

    fiche = fiche_complete()
    fiche["importances"][0]["importance"] = 6
    refus = personnel.juger_fiche(
        fiche,
        reglages(dossier, {"personnel.importance": {"min": 0, "max": 5}}),
        horloge=Horloge(),
    )
    assert refus["verdict"] == "refusée"
    assert any("importance" in m for m in refus["motifs"])
    admise = personnel.juger_fiche(
        fiche,
        reglages(dossier, {"personnel.importance": {"min": 0, "max": 6}}),
        horloge=Horloge(),
    )
    assert admise["verdict"] == "admise"


def test_r39_personnel__raisons_a_redire(dossier):
    """A5-12, `personnel.raisons_a_redire` : 2 raisons redites, plus l'argument contre ; 3 :
    pièce manquante ; 2 : pièce passée."""
    fiche = fiche_complete()
    fiche["raisons_redites"]["raisons"] = ["raison une", "raison deux"]
    trois = _clore(dossier, fiche, {"personnel.raisons_a_redire": 3})
    assert (trois["verdict"], trois["manquants"]) == ("refusée", ["raisons_redites"])
    deux = _clore(dossier, fiche, {"personnel.raisons_a_redire": 2})
    assert (deux["verdict"], deux["manquants"]) == ("close", [])


def test_r39_personnel__refroidissement(dossier):
    """A5-12, `personnel.refroidissement` : rejeu à froid 48 h après la décision chaude,
    réversibilité `couteuse` (la deuxième durée) ; [24h, 72h, 2sem] : rejeu refusé ;
    [24h, 24h, 2sem] : rejeu admis."""
    fiche = fiche_complete()
    assert fiche["reversibilite"] == "couteuse"
    fiche["decision_chaude"]["date"] = "2026-11-09T10:00:00Z"
    fiche["rejeu"]["date"] = "2026-11-11T10:00:00Z"
    long = _clore(dossier, fiche, {"personnel.refroidissement": ["24h", "72h", "2sem"]})
    assert (long["verdict"], long["manquants"]) == ("refusée", ["rejeu"])
    court = _clore(
        dossier, fiche, {"personnel.refroidissement": ["24h", "24h", "2sem"]}
    )
    assert (court["verdict"], court["manquants"]) == ("close", [])


def test_r39_personnel__regret_horizons(dossier):
    """A5-12, `personnel.regret_horizons` : regret noté à `1sem` et `1an` ;
    [1sem, 1an, 10ans] : pièce manquante, `10ans` nommé ; [1sem, 1an] : pièce passée."""
    fiche = fiche_complete()
    fiche["regret"]["horizons"] = ["1sem", "1an"]
    trois = _clore(
        dossier, fiche, {"personnel.regret_horizons": ["1sem", "1an", "10ans"]}
    )
    assert (trois["verdict"], trois["manquants"]) == ("refusée", ["regret"])
    assert any("10ans" in m for m in trois["motifs"])
    deux = _clore(dossier, fiche, {"personnel.regret_horizons": ["1sem", "1an"]})
    assert (deux["verdict"], deux["manquants"]) == ("close", [])


def test_r39_personnel__revues(dossier):
    """A5-12, `personnel.revues` : décision close le 2026-11-12T10:00:00Z ;
    [2sem, 2mois, 6mois] : 2026-11-26, 2027-01-11, 2027-05-11 ; [1sem] : 2026-11-19 seule."""
    trois = _clore(
        dossier, fiche_complete(), {"personnel.revues": ["2sem", "2mois", "6mois"]}
    )
    assert trois["verdict"] == "close"
    assert [r[:10] for r in trois["revues"]] == [
        "2026-11-26",
        "2027-01-11",
        "2027-05-11",
    ]
    une = _clore(dossier, fiche_complete(), {"personnel.revues": ["1sem"]})
    assert une["verdict"] == "close"
    assert [r[:10] for r in une["revues"]] == ["2026-11-19"]


def test_r39_personnel__rumination_tours(dossier):
    """A5-12, `personnel.rumination_tours` : les deux derniers tours sans fait, option ni valeur
    nouvelle ; 2 : « rumination, arrêt » ; 3 : pas d'arrêt (« poursuivre »)."""
    from empire_harnais import personnel

    fiche = fiche_complete()
    fiche["tours"] = [
        {
            "faits_nouveaux": ["un fait"],
            "options_nouvelles": [],
            "valeurs_nouvelles": [],
        },
        {"faits_nouveaux": [], "options_nouvelles": [], "valeurs_nouvelles": []},
        {"faits_nouveaux": [], "options_nouvelles": [], "valeurs_nouvelles": []},
    ]
    deux = personnel.juger_rumination(
        fiche, reglages(dossier, {"personnel.rumination_tours": 2}), horloge=Horloge()
    )
    trois = personnel.juger_rumination(
        fiche, reglages(dossier, {"personnel.rumination_tours": 3}), horloge=Horloge()
    )
    assert deux["verdict"] == "rumination, arrêt"
    assert trois["verdict"] == "poursuivre"


def test_r39_personnel__sure(dossier):
    """A5-12, `personnel.sure` : SURE à 3 sur 4 ; 4 : pièce manquante ; 3 : pièce passée."""
    fiche = fiche_complete()
    fiche["sure"]["reponses"] = ["oui", "oui", "oui", "non"]
    quatre = _clore(dossier, fiche, {"personnel.sure": 4})
    assert (quatre["verdict"], quatre["manquants"]) == ("refusée", ["sure"])
    trois = _clore(dossier, fiche, {"personnel.sure": 3})
    assert (trois["verdict"], trois["manquants"]) == ("close", [])


def test_r39_personnel__temoins(dossier):
    """A5-12, `personnel.temoins` : une option principale avec 1 témoin ; {min: 2, max: 3} :
    pièce manquante ; {min: 1, max: 3} : pièce passée."""
    fiche = fiche_complete()
    fiche["temoins"]["par_option"]["le dire"] = ["témoin un"]
    deux = _clore(dossier, fiche, {"personnel.temoins": {"min": 2, "max": 3}})
    assert (deux["verdict"], deux["manquants"]) == ("refusée", ["temoins"])
    un = _clore(dossier, fiche, {"personnel.temoins": {"min": 1, "max": 3}})
    assert (un["verdict"], un["manquants"]) == ("close", [])
