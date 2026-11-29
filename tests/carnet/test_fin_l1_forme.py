"""L1-1 à L1-5 : la forme du carnet, la reprise sans question, la tête d'abord, la marque du
fait rapporté et le contrôle des faits (R05, R33 ; EX-234, EX-235, EX-250).

Spécification : [source privée].
"""

from __future__ import annotations

import copy
import hashlib

import pytest

from .conftest import (
    CARTE,
    CRITERES,
    ENONCE_RAPPORTE,
    ENONCE_VERIFIE,
    ETAT_CONNU,
    LIRE,
    OBJECTIF,
    ORDRE,
    PREUVE_RELATIVE,
    PROCHAINE,
    RESUME,
    TS,
    VERIFIER,
)


def _nomme(raisons: list[str], *morceaux: str) -> bool:
    """Une raison au moins contient chacun des morceaux."""
    return any(all(m in r for m in morceaux) for r in raisons)


def _statut(**champs):
    def changer(c):
        c["statut"].update(champs)

    return changer


def _poser(cle, valeur):
    def changer(c):
        c[cle] = valeur

    return changer


# ------------------------------------------------------------------ L1-1, la forme


def test_l1_1_un_carnet_complet_est_accepte(C, carnet, dossier):
    assert C.controler(carnet, base=dossier) == []
    assert C.VERSION == 1


@pytest.mark.parametrize("cle", ORDRE)
def test_l1_1_chaque_cle_obligatoire_absente_est_refusee(C, carnet, dossier, cle):
    del carnet[cle]
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, cle), raisons


def _vider_journal(nom, champ):
    def changer(c):
        c[nom][0][champ] = ""

    return changer


def _ts_sans_fuseau(c):
    c["progression"][0]["ts"] = "2026-11-18T10:00:00"


REFUS_FORME = [
    ("cle_en_trop", _poser("note", "en trop"), ("note",)),
    ("version_2", _poser("version", 2), ("version",)),
    ("carte_hors_forme", _poser("carte", "t 1/x"), ("carte",)),
    ("niveau_inconnu", _poser("niveau", "bataille"), ("niveau",)),
    ("objectif_vide", _poser("objectif", ""), ("objectif",)),
    ("objectif_blanc", _poser("objectif", "   "), ("objectif",)),
    ("aucun_critere", _poser("criteres", []), ("criteres",)),
    ("critere_blanc", _poser("criteres", ["La suite passe", "  "]), ("criteres",)),
    ("etat_inconnu", _statut(etat="perdu"), ("etat",)),
    ("etape_0", _statut(etape=0), ("etape",)),
    ("etape_13", _statut(etape=13), ("etape",)),
    ("resume_vide", _statut(resume=""), ("resume",)),
    ("prochaine_action_vide", _statut(prochaine_action=" "), ("prochaine_action",)),
    ("maj_sans_fuseau", _statut(maj="2026-11-18T10:00:00"), ("maj",)),
    ("ts_sans_fuseau", _ts_sans_fuseau, ("progression", "ts")),
    ("progression_vide", _vider_journal("progression", "texte"), ("progression",)),
    ("surprise_vide", _vider_journal("surprises", "texte"), ("surprises",)),
    ("decision_vide", _vider_journal("decisions", "decision"), ("decisions",)),
    ("raison_vide", _vider_journal("decisions", "raison"), ("decisions",)),
    ("resultat_vide", _vider_journal("resultats", "texte"), ("resultats",)),
    ("bloque_sans_attend", _statut(etat="bloque", attend=None), ("attend",)),
    ("en_attente_sans_attend", _statut(etat="en_attente", attend=""), ("attend",)),
]


@pytest.mark.parametrize(
    "changer,morceaux", [r[1:] for r in REFUS_FORME], ids=[r[0] for r in REFUS_FORME]
)
def test_l1_1_les_refus_de_forme(C, carnet, dossier, changer, morceaux):
    changer(carnet)
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, *morceaux), raisons


def test_l1_1_fini_sans_resultat_est_refuse(C, carnet, dossier):
    carnet["statut"]["etat"] = "fini"
    assert C.controler(carnet, base=dossier) == []
    carnet["resultats"] = []
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, "resultats"), raisons


@pytest.mark.parametrize("etat", ["bloque", "en_attente"])
def test_l1_1_bloque_ou_en_attente_avec_attend_est_accepte(C, carnet, dossier, etat):
    carnet["statut"].update(
        etat=etat, attend="la réponse de l'orchestrateur sur le format"
    )
    assert C.controler(carnet, base=dossier) == []


def test_l1_1_attend_absent_en_cours_est_accepte(C, carnet, dossier):
    del carnet["statut"]["attend"]
    assert C.controler(carnet, base=dossier) == []


# ------------------------------------------------------- L1-2, la reprise sans question


def _prise(champ, valeur):
    def changer(c):
        if valeur is KeyError:
            del c["prise_de_poste"][champ]
        else:
            c["prise_de_poste"][champ] = valeur

    return changer


REFUS_PRISE = [
    ("lire_vide", _prise("lire", []), "lire"),
    ("lire_absent", _prise("lire", KeyError), "lire"),
    ("verifier_vide", _prise("verifier", []), "verifier"),
    ("verifier_absent", _prise("verifier", KeyError), "verifier"),
    ("etat_connu_vide", _prise("etat_connu", ""), "etat_connu"),
    ("etat_connu_absent", _prise("etat_connu", KeyError), "etat_connu"),
]


@pytest.mark.parametrize(
    "changer,cle", [r[1:] for r in REFUS_PRISE], ids=[r[0] for r in REFUS_PRISE]
)
def test_l1_2_une_prise_de_poste_incomplete_est_refusee(
    C, carnet, dossier, changer, cle
):
    changer(carnet)
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, cle), raisons


def _ce_qui_va_en_tete(carnet: dict) -> list[str]:
    s = carnet["statut"]
    p = carnet["prise_de_poste"]
    morceaux = [carnet["carte"], carnet["objectif"], *carnet["criteres"]]
    morceaux += [s["etat"], str(s["etape"]), s["resume"], s["prochaine_action"]]
    if s.get("attend"):
        morceaux.append(s["attend"])
    return morceaux + [*p["lire"], *p["verifier"], p["etat_connu"]]


def test_l1_2_la_tete_porte_tout_ce_qu_il_faut_pour_reprendre(C, carnet):
    tete = C.tete(carnet)
    for morceau in _ce_qui_va_en_tete(carnet):
        assert morceau in tete, morceau
    for attendu in (
        CARTE,
        OBJECTIF,
        *CRITERES,
        RESUME,
        PROCHAINE,
        *LIRE,
        *VERIFIER,
        ETAT_CONNU,
    ):
        assert attendu in tete, attendu


def test_l1_2_la_tete_dit_ce_qu_on_attend(C, carnet):
    attente = "la réponse de l'orchestrateur sur le format"
    carnet["statut"].update(etat="bloque", attend=attente)
    assert attente in C.tete(carnet)


def test_l1_2_la_fiche_commence_par_la_tete_puis_les_journaux_et_les_faits(C, carnet):
    tete = C.tete(carnet)
    fiche = C.rendre(carnet)
    assert fiche.startswith(tete)
    reste = fiche[len(tete) :]
    for texte in (
        carnet["progression"][0]["texte"],
        carnet["surprises"][0]["texte"],
        carnet["decisions"][0]["decision"],
        carnet["decisions"][0]["raison"],
        carnet["resultats"][0]["texte"],
        ENONCE_VERIFIE,
        ENONCE_RAPPORTE,
    ):
        assert texte in reste, texte


# ---------------------------------------------------------------- L1-3, la tête d'abord


def test_l1_3_la_tete_reste_dans_les_2000_premiers_caracteres(C, carnet, dossier):
    carnet["progression"] = [
        {"ts": TS, "texte": f"Incrément {n} : un pas vérifié, sa sortie relue"}
        for n in range(1, 301)
    ]
    assert C.controler(carnet, base=dossier) == []
    fiche = C.rendre(carnet)
    assert len(fiche) > 4000
    for morceau in _ce_qui_va_en_tete(carnet):
        assert morceau in fiche[:2000], morceau


def test_l1_3_une_tete_trop_longue_est_refusee_selon_tete_max(C, carnet, dossier):
    carnet["objectif"] = "x" * 2500
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, "tete_max"), raisons
    large = {"carnet": {"tete_max": 6000}}
    assert C.controler(carnet, base=dossier, reglages=large) == []


# ------------------------------------- L1-4, le fait vérifié tel quel, le rapporté marqué


def _ligne(fiche: str, enonce: str) -> str:
    lignes = [ligne for ligne in fiche.splitlines() if enonce in ligne]
    assert len(lignes) == 1, lignes
    return lignes[0]


def test_l1_4_le_fait_verifie_s_ecrit_tel_quel(C, carnet):
    ligne = _ligne(C.rendre(carnet), ENONCE_VERIFIE)
    assert "Hypothèse :" not in ligne


def test_l1_4_le_fait_rapporte_porte_la_marque_puis_son_origine(C, carnet):
    ligne = _ligne(C.rendre(carnet), ENONCE_RAPPORTE)
    marque = ligne.find("Hypothèse :")
    enonce = ligne.find(ENONCE_RAPPORTE)
    origine = ligne.find("compte_rendu")
    assert 0 <= marque < enonce < origine, ligne


def test_l1_4_la_marque_est_un_reglage(C, carnet):
    reglages = {"carnet": {"marque_hypothese": "Hypothesis:"}}
    fiche = C.rendre(carnet, reglages=reglages)
    assert "Hypothèse :" not in fiche
    rapporte = _ligne(fiche, ENONCE_RAPPORTE)
    assert 0 <= rapporte.find("Hypothesis:") < rapporte.find(ENONCE_RAPPORTE)
    assert "Hypothesis:" not in _ligne(fiche, ENONCE_VERIFIE)


# ---------------------------------------------------------- L1-5, le contrôle des faits


def _fait(n, **champs):
    def changer(c):
        c["faits"][n].update(champs)

    return changer


def _sans(n, cle):
    def changer(c):
        del c["faits"][n][cle]

    return changer


def _doublon(c):
    c["faits"].append(copy.deepcopy(c["faits"][0]))


REFUS_FAITS = [
    ("verifie_sans_preuve", _sans(0, "preuve"), "f1"),
    ("nature_inconnue", _fait(0, preuve={"nature": "memoire", "reference": "x"}), "f1"),
    (
        "fichier_absent",
        _fait(0, preuve={"nature": "fichier", "chemin": "preuves/absent.txt"}),
        "f1",
    ),
    (
        "sha256_faux",
        _fait(
            0,
            preuve={"nature": "fichier", "chemin": PREUVE_RELATIVE, "sha256": "0" * 64},
        ),
        "f1",
    ),
    (
        "commande_vide",
        _fait(0, preuve={"nature": "commande", "commande": "", "sortie": "ok"}),
        "f1",
    ),
    (
        "sortie_vide",
        _fait(0, preuve={"nature": "commande", "commande": "ls", "sortie": " "}),
        "f1",
    ),
    (
        "url_sans_schema",
        _fait(0, preuve={"nature": "url", "url": "www.exemple.org/x"}),
        "f1",
    ),
    ("url_ftp", _fait(0, preuve={"nature": "url", "url": "ftp://exemple.org/x"}), "f1"),
    ("url_sans_hote", _fait(0, preuve={"nature": "url", "url": "https://"}), "f1"),
    ("rapporte_sans_origine", _sans(1, "origine"), "f2"),
    ("origine_inconnue", _fait(1, origine="rumeur"), "f2"),
    (
        "rapporte_avec_preuve",
        _fait(1, preuve={"nature": "commande", "commande": "ls", "sortie": "x"}),
        "f2",
    ),
    ("marque_inconnue", _fait(1, marque="probable"), "f2"),
    ("doublon", _doublon, "f1"),
]


@pytest.mark.parametrize(
    "changer,ident", [r[1:] for r in REFUS_FAITS], ids=[r[0] for r in REFUS_FAITS]
)
def test_l1_5_les_refus_des_faits_nomment_le_fait(C, carnet, dossier, changer, ident):
    changer(carnet)
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, ident), raisons


def test_l1_5_une_preuve_de_fichier_avec_la_bonne_empreinte_est_acceptee(
    C, carnet, dossier
):
    octets = (dossier / PREUVE_RELATIVE).read_bytes()
    carnet["faits"][0]["preuve"] = {
        "nature": "fichier",
        "chemin": PREUVE_RELATIVE,
        "sha256": hashlib.sha256(octets).hexdigest(),
    }
    carnet["faits"].append(
        {
            "id": "f3",
            "enonce": "La documentation est publiée",
            "marque": "verifie",
            "preuve": {"nature": "url", "url": "https://exemple.org/doc"},
        }
    )
    assert C.controler(carnet, base=dossier) == []


def test_l1_5_un_chemin_relatif_se_lit_sous_la_base(C, carnet, dossier, tmp_path):
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    raisons = C.controler(carnet, base=ailleurs)
    assert _nomme(raisons, "resultats"), raisons
    carnet["resultats"][0]["preuve"]["chemin"] = str(dossier / PREUVE_RELATIVE)
    assert C.controler(carnet, base=ailleurs) == []


def test_l1_5_une_preuve_de_resultat_suit_les_memes_regles(C, carnet, dossier):
    carnet["resultats"][0]["preuve"] = {
        "nature": "commande",
        "commande": "ls",
        "sortie": "",
    }
    raisons = C.controler(carnet, base=dossier)
    assert _nomme(raisons, "resultats"), raisons
