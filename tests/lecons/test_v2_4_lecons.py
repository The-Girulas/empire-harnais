"""V2-4 · V24-9 et V24-10 : deux listes de leçons (EX-208) ; le remplacement daté (P35).

Spécification : [source privée], V24-9, V24-10
et V24-11. Clés neuves : `lecons.listes`, `lecons.motifs_dossier`, `lecons.remplacement_seul`.
Absentes, A8 reste tel quel. Posées : chaque leçon porte `liste` et `situation`, une situation
ne nomme jamais un dossier ; une leçon se remplace par une entrée datée, jamais en place.
Interface neuve : `deux_listes(texte, reglages)`. Les voies jugées : `verifier_texte` et
`controle_ecriture`.
"""

from __future__ import annotations

import ast

import pytest

from .conftest import MODULE, lecon, lecons, registre_lecons, reglages, sans_lecon

ENTETE = {"registre": "lecons", "redacteur": "default"}
LISTES = ["procedure", "metier"]
MOTIFS_DOSSIER = [r"(^|[\s(«\"'])[~/][^\s]*/", r"\bt_[0-9a-f]{8}\b"]
CLES = ("lecons.listes", "lecons.motifs_dossier", "lecons.remplacement_seul")


def _r(**cles) -> dict:
    """Les réglages d'A8, plus les clés de V2-4 données (`listes`, `motifs_dossier`,
    `remplacement_seul`) ; une valeur `None` retire la clé."""
    r = reglages()
    for cle, valeur in cles.items():
        if valeur is not None:
            r["lecons"][cle] = valeur
    return r


def _avec_listes(**plus) -> dict:
    return _r(listes=list(LISTES), motifs_dossier=list(MOTIFS_DOSSIER), **plus)


def _classee(ident: str, liste: str = "procedure", **champs) -> dict:
    """Une leçon conforme sous V24-9 : sa liste et sa situation."""
    return lecon(
        ident,
        liste=liste,
        situation="une carte de code dont le contrat change en cours de route",
        **champs,
    )


def _manques(entrees: list[dict], r: dict) -> list[str]:
    return [str(m) for m in lecons().verifier_texte(registre_lecons(entrees), r)]


def _ecriture(avant: list[dict], apres: list[dict], r: dict) -> list[str]:
    ancien = registre_lecons(avant) if avant else None
    nouveau = registre_lecons(apres)
    return [
        str(m) for m in lecons().controle_ecriture(ancien, nouveau, dict(ENTETE), r)
    ]


# ---------------------------------------------------------------- V24-9, deux listes


def test_v24_9_une_lecon_porte_sa_liste_quand_la_regle_est_posee():
    """V24-9 : règle posée, une leçon sans `liste` est refusée (id et champ nommés) ; avec sa
    liste et sa situation, elle passe. Règle absente, A8 tel quel : la même leçon passe."""
    nue = lecon("L-nue")
    manques = _manques([nue], _avec_listes())
    assert any("L-nue" in m and "liste" in m for m in manques), manques
    assert _manques([_classee("L-ok")], _avec_listes()) == []
    assert _manques([lecon("L-nue")], reglages()) == []


def test_v24_9_listes_a_deux_valeurs():
    """V24-11 (R39) : `metier` passe sous `[procedure, metier]`, est refusé sous `[procedure]`."""
    metier = _classee("L-metier", liste="metier")
    assert _manques([metier], _avec_listes()) == []
    seule = _r(listes=["procedure"], motifs_dossier=list(MOTIFS_DOSSIER))
    manques = _manques([metier], seule)
    assert any("L-metier" in m and "liste" in m for m in manques), manques


@pytest.mark.parametrize("genre", ["absent", "vide"])
def test_v24_9_une_lecon_porte_sa_situation(genre):
    """V24-9 : une situation absente ou vide est refusée, id et champ nommés."""
    entree = _classee("L-sit")
    if genre == "absent":
        del entree["situation"]
    else:
        entree["situation"] = "  "
    manques = _manques([entree], _avec_listes())
    assert any("L-sit" in m and "situation" in m for m in manques), manques


@pytest.mark.parametrize(
    "situation",
    [
        "le dossier /home/exemple-dupont/Dossiers/Dupont/ en retard",
        "quand ~/Dossiers/2026/ change",
        "la carte t_0a1b2c3d a échoué",
    ],
)
def test_v24_9_une_situation_ne_nomme_pas_un_dossier(situation):
    """V24-9 : une situation qui répond à `lecons.motifs_dossier` est refusée ; sous
    `motifs_dossier: []`, la même passe (R39)."""
    entree = _classee("L-dos")
    entree["situation"] = situation
    manques = _manques([entree], _avec_listes())
    assert any("L-dos" in m and "situation" in m for m in manques), manques
    libre = _r(listes=list(LISTES), motifs_dossier=[])
    assert _manques([entree], libre) == []


def test_v24_9_pas_de_lecon_n_a_ni_liste_ni_situation():
    """V24-9 : « pas de leçon » n'exige ni liste ni situation, règle posée."""
    r = _avec_listes()
    assert _manques([sans_lecon("L-rien")], r) == []
    manques = _manques([lecon("L-nue", mission="mission-beta")], r)
    assert manques, "la règle posée juge les leçons"


def test_v24_9_motifs_dossier_absente_quand_la_regle_est_posee():
    """V24-9 : `lecons.listes` posée sans `lecons.motifs_dossier` lève `ReglageRefuse`, qui
    nomme la clé."""
    with pytest.raises(lecons().ReglageRefuse, match="lecons.motifs_dossier"):
        lecons().verifier_texte(registre_lecons([_classee("L-ok")]), _r(listes=LISTES))


def test_v24_9_deux_listes_separees():
    """V24-9 : une liste par nom de `lecons.listes`, dans l'ordre du texte, sans « pas de
    leçon » ; chaque élément porte id, mission, situation, lecon, et consigne et gabarit
    s'ils existent."""
    entrees = [
        _classee("L-p1", mission="m1", consigne="Relire le contrat à chaque relance."),
        _classee("L-m1", liste="metier", mission="m2", gabarit="gabarits/contrat.md"),
        sans_lecon("L-rien", mission="m3"),
        _classee("L-p2", mission="m4"),
    ]
    rendu = lecons().deux_listes(registre_lecons(entrees), _avec_listes())
    assert list(rendu) == LISTES
    assert [x["id"] for x in rendu["procedure"]] == ["L-p1", "L-p2"]
    assert [x["id"] for x in rendu["metier"]] == ["L-m1"]
    premier = rendu["procedure"][0]
    assert premier["consigne"] == "Relire le contrat à chaque relance."
    for champ in ("mission", "situation", "lecon"):
        assert premier[champ] == entrees[0][champ], champ
    assert rendu["metier"][0]["gabarit"] == "gabarits/contrat.md"


def test_v24_9_deux_listes_sans_la_regle_est_refusee():
    """V24-9 : `deux_listes` sans `lecons.listes` lève `ReglageRefuse`, qui la nomme."""
    with pytest.raises(lecons().ReglageRefuse, match="lecons.listes"):
        lecons().deux_listes(registre_lecons([lecon("L-un")]), reglages())


def test_v24_9_l_ecriture_ancree_juge_la_liste():
    """V24-9 : `controle_ecriture` refuse l'ajout d'une leçon sans liste, règle posée."""
    manques = _ecriture([], [lecon("L-nue")], _avec_listes())
    assert any("L-nue" in m and "liste" in m for m in manques), manques


# ---------------------------------------------------------------- V24-10, le remplacement daté


def test_v24_10_modifier_en_place_a_deux_valeurs():
    """V24-10 (R39) : sous `remplacement_seul: true`, changer le texte d'une leçon en place est
    refusé, l'id nommé ; sous `false`, A8 tel quel, l'écriture passe."""
    avant = [lecon("L-un")]
    apres = [lecon("L-un", lecon="Écrire le test, puis le code, puis relire.")]
    refus = _ecriture(avant, apres, _r(remplacement_seul=True))
    assert any("L-un" in m for m in refus), refus
    assert _ecriture(avant, apres, _r(remplacement_seul=False)) == []


def test_v24_10_retirer_une_lecon_est_refuse():
    """V24-10 : sous `remplacement_seul: true`, une entrée retirée est refusée, l'id nommé."""
    avant = [lecon("L-un", mission="m1"), lecon("L-deux", mission="m2")]
    refus = _ecriture(
        avant, [lecon("L-deux", mission="m2")], _r(remplacement_seul=True)
    )
    assert any("L-un" in m for m in refus), refus


def test_v24_10_une_entree_datee_remplace_sans_compter_au_plafond():
    """V24-10 : une entrée neuve `remplace: L-un`, datée, de la même mission, passe au plafond
    1 ; `deux_listes` ne rend plus L-un."""
    r = _avec_listes(remplacement_seul=True)
    avant = [_classee("L-un")]
    neuve = _classee("L-deux", remplace="L-un", date="2026-11-18")
    apres = [_classee("L-un"), neuve]
    assert _ecriture(avant, apres, r) == []
    rendu = lecons().deux_listes(registre_lecons(apres), r)
    assert [x["id"] for x in rendu["procedure"]] == ["L-deux"]


@pytest.mark.parametrize(
    "champs, mot",
    [
        ({"remplace": "L-un"}, "date"),
        ({"remplace": "L-un", "date": "le 18 novembre"}, "date"),
        ({"remplace": "L-inconnue", "date": "2026-11-18"}, "L-inconnue"),
    ],
)
def test_v24_10_un_remplacement_sans_date_ou_sans_cible(champs, mot):
    """V24-10 : `remplace` exige une date ISO et un id existant ; le refus nomme l'entrée et
    ce qui manque."""
    r = _r(remplacement_seul=True)
    avant = [lecon("L-un")]
    apres = [lecon("L-un"), lecon("L-deux", **champs)]
    refus = _ecriture(avant, apres, r)
    assert any("L-deux" in m and mot in m for m in refus), refus


# ---------------------------------------------------------------- V24-11, les clés


def _litteraux_du_module() -> set[str]:
    vues: set[str] = set()
    for fichier in sorted(MODULE.rglob("*.py")):
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        docs = {
            id(n.body[0].value)
            for n in ast.walk(arbre)
            if isinstance(
                n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)
            )
            and n.body
            and isinstance(n.body[0], ast.Expr)
            and isinstance(n.body[0].value, ast.Constant)
        }
        vues |= {
            n.value
            for n in ast.walk(arbre)
            if isinstance(n, ast.Constant)
            and isinstance(n.value, str)
            and id(n) not in docs
        }
    return vues


@pytest.mark.parametrize("cle", CLES)
def test_v24_11_la_cle_est_lue_en_litteral(cle):
    """V24-11 : le nom pointé entier est une chaîne littérale hors docstring du module."""
    assert cle in _litteraux_du_module()
