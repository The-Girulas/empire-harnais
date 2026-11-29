"""Paquet V2-7, V27-10 à V27-13 : les jetons de domaine (PI-7, T4), `{{appel}}` dans le gabarit
et `monarque` retiré du rendu (D-3, A1), la signature du principal dans les pièces, aucun nom
d'instance dans les fichiers de la Maréchale et des pièces (N01).

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Les modules s'importent dans
les tests : tant qu'un critère manque, chaque test échoue seul.
"""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import pytest

from .conftest import EMPIRE, MODULE, RACINE

PIECES = RACINE / "src" / "empire_harnais" / "personnel" / "pieces.py"
GABARIT = MODULE / "gabarit.md"
LIGNE_TRANCHER = "- Trancher l'irréversible, que tranche {{appel}}."


def instance():
    return importlib.import_module("empire_harnais.marechale.instance")


def reglages(
    generaux=None, titre="la Présidente", nom="Ada Martin", orchestrateur="chef-essai"
):
    return {
        "principal": {"nom": nom, "titre": titre},
        "generaux": generaux if generaux is not None else {},
        "profils": {"orchestrateur": orchestrateur},
        "organisation": {"contexte_soul_pages": 1},
    }


def _litteraux_hors_docstring(fichier: Path) -> set[str]:
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(arbre):
        if isinstance(
            n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            if (
                n.body
                and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)
                and isinstance(n.body[0].value.value, str)
            ):
                docs.add(id(n.body[0].value))
    return {
        n.value
        for n in ast.walk(arbre)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docs
    }


# ---------------------------------------------------------------- V27-10 : les jetons de domaine


def test_v27_10_la_liste_fermee():
    i = instance()
    liste = i.JETONS_DE_DOMAINE
    assert isinstance(liste, tuple)
    assert "seuil_alerte" in liste
    assert all(isinstance(j, str) and re.fullmatch(r"[a-z_]+", j) for j in liste)
    assert not set(liste) & set(i.JETONS)


def test_v27_10_essai_seuil_alerte_500_et_800():
    """R39, `generaux.<profil>.seuil_alerte` : deux valeurs, deux textes rendus."""
    texte = "Au-delà de {{seuil_alerte}} euros, je demande."
    for valeur in (500, 800):
        r = reglages({"tresorier": {"seuil_alerte": valeur}})
        rendu = instance().rendre(texte, r, "tresorier")
        assert rendu.motifs == ()
        assert rendu.texte == f"Au-delà de {valeur} euros, je demande."


def test_v27_10_une_valeur_en_texte_est_rognee():
    r = reglages({"tresorier": {"seuil_alerte": "  cinq cents euros "}})
    rendu = instance().rendre("Seuil : {{seuil_alerte}}.", r, "tresorier")
    assert rendu.texte == "Seuil : cinq cents euros."


def test_v27_10_un_nombre_reel_est_ecrit_par_str():
    r = reglages({"tresorier": {"seuil_alerte": 12.5}})
    assert instance().rendre("{{seuil_alerte}}", r, "tresorier").texte == str(12.5)


@pytest.mark.parametrize(
    "general",
    [{}, {"seuil_alerte": None}, {"seuil_alerte": ""}, {"seuil_alerte": True},
     {"seuil_alerte": [500]}, {"seuil_alerte": {"montant": 500}}],
    ids=["absente", "nulle", "vide", "booleenne", "liste", "table"],
)  # fmt: skip
def test_v27_10_une_valeur_absente_ou_mal_formee_fait_refuser(general):
    r = reglages({"tresorier": general})
    rendu = instance().rendre("Seuil : {{seuil_alerte}}.", r, "tresorier")
    assert rendu.texte is None
    assert rendu.motifs == (
        "clé absente des réglages : generaux.tresorier.seuil_alerte",
    )


def test_v27_10_jamais_la_valeur_d_un_autre_general_ni_du_principal():
    r = reglages({"tresorier": {"seuil_alerte": 500}, "juriste": {}})
    r["principal"]["seuil_alerte"] = 900
    rendu = instance().rendre("{{seuil_alerte}}", r, "juriste")
    assert rendu.texte is None
    assert rendu.motifs == ("clé absente des réglages : generaux.juriste.seuil_alerte",)


def test_v27_10_un_jeton_libre_reste_refuse():
    """Jamais un jeton libre : `{{couleur}}` est refusé même si la clé du général existe."""
    r = reglages({"tresorier": {"couleur": "bleu", "seuil_alerte": 500}})
    rendu = instance().rendre("{{couleur}} {{seuil_alerte}}", r, "tresorier")
    assert rendu.texte is None
    assert rendu.motifs == ("jeton inconnu : {{couleur}}",)


def test_v27_10_appel_et_nom_inchanges_a_cote():
    r = reglages({"tresorier": {"seuil_alerte": 500}})
    rendu = instance().rendre(
        "Je préviens {{appel}} au-delà de {{seuil_alerte}}.", r, "tresorier"
    )
    assert rendu.texte == "Je préviens la Présidente au-delà de 500."


def test_v27_10_le_profil_rendu_porte_les_jetons_de_domaine(tmp_path):
    source = tmp_path / "source"
    (source / "skills" / "arme").mkdir(parents=True)
    (source / "SOUL.md").write_text("Seuil : {{seuil_alerte}}.\n", encoding="utf-8")
    (source / "skills" / "arme" / "SKILL.md").write_text(
        "{{appel}} : {{seuil_alerte}}\n", encoding="utf-8"
    )
    sortie = tmp_path / "sortie"
    r = reglages({"tresorier": {"seuil_alerte": 800}})
    assert instance().rendre_profil(source, sortie, r, "tresorier") == []
    assert (sortie / "SOUL.md").read_text(encoding="utf-8") == "Seuil : 800.\n"
    assert (sortie / "skills" / "arme" / "SKILL.md").read_text(
        encoding="utf-8"
    ) == "La Présidente : 800\n"


# ---------------------------------------------------------------- V27-11 : le gabarit


def test_v27_11_monarque_hors_des_cles_du_rendu():
    cles = importlib.import_module("empire_harnais.marechale.cles")
    assert "monarque" not in cles.CLES_DU_RENDU


def test_v27_11_aucun_code_de_la_marechale_ne_lit_monarque():
    fichiers = [p for p in MODULE.rglob("*.py") if "__pycache__" not in p.parts]
    for f in fichiers:
        assert "monarque" not in _litteraux_hors_docstring(f), f.name


def test_v27_11_le_gabarit_porte_appel():
    texte = GABARIT.read_text(encoding="utf-8")
    assert "${monarque}" not in texte
    assert LIGNE_TRANCHER in texte.splitlines()


def _sans_monarque() -> dict:
    from empire_harnais import config

    r = config.charger(EMPIRE)
    r.pop("monarque", None)
    return r


def test_v27_11_le_rendu_se_passe_de_monarque():
    rendu = importlib.import_module("empire_harnais.marechale.rendu")
    res = rendu.rendre(_sans_monarque())
    assert res.motifs == ()
    assert LIGNE_TRANCHER in res.texte.splitlines()


def test_v27_11_la_valeur_de_monarque_ne_parait_plus():
    rendu = importlib.import_module("empire_harnais.marechale.rendu")
    r = _sans_monarque()
    r["monarque"] = "Alix Martin"
    res = rendu.rendre(r)
    assert res.texte is not None, res.motifs
    assert "Alix Martin" not in res.texte


def test_v27_11_essai_principal_titre_dans_la_soul_rendue():
    """La ligne rendue par `instance.rendre` pour l'orchestrateur dit `principal.titre` :
    deux titres, deux lignes."""
    from empire_harnais import config

    rendu = importlib.import_module("empire_harnais.marechale.rendu")
    base = _sans_monarque()
    soul = rendu.rendre(base).texte
    assert soul is not None
    orch = str(config.valeur(base, "profils.orchestrateur"))
    for titre in ("la Présidente", "le Patron"):
        r = dict(base)
        r["principal"] = {"nom": "Ada Martin", "titre": titre}
        r["generaux"] = {}
        fini = instance().rendre(soul, r, orch)
        assert fini.motifs == ()
        assert (
            f"- Trancher l'irréversible, que tranche {titre}."
            in fini.texte.splitlines()
        )


# ---------------------------------------------------------------- V27-12 : la signature


def pieces():
    return importlib.import_module("empire_harnais.personnel.pieces")


def preglages(nom="Ada Martin", monarque="Autre Nom"):
    return {
        "principal": {"nom": nom, "titre": "la Présidente"},
        "monarque": monarque,
        "profils": {"controleur": "juge-essai"},
        "personnel": {
            "sure": 4,
            "raisons_a_redire": 3,
            "refroidissement": ["24h", "72h", "2sem"],
            "temoins": {"min": 2, "max": 3},
            "regret_horizons": ["1sem", "1an", "10ans"],
        },
    }


def fiche(signataire: str) -> dict:
    """Les six pièces, chacune signée de `signataire` (le plaidoyer du Contrôleur, sa réponse
    de `signataire`)."""
    return {
        "reversibilite": "peu_couteuse",
        "decision_chaude": {"choix": "rester", "date": "2026-11-01T10:00:00Z"},
        "options_principales": ["rester"],
        "sure": {"reponses": ["oui"] * 4, "signataire": signataire},
        "raisons_redites": {"raisons": ["a", "b", "c"], "argument_contre": "x",
                            "signataire": signataire},
        "rejeu": {"choix": "rester", "date": "2026-11-05T10:00:00Z", "signataire": signataire},
        "plaidoyer": {"texte": "contre", "signataire": "juge-essai",
                      "reponse": {"texte": "réponse", "signataire": signataire}},
        "temoins": {"par_option": {"rester": ["t1", "t2"]}, "signataire": signataire},
        "regret": {"horizons": ["1sem", "1an", "10ans"], "signataire": signataire},
    }  # fmt: skip


def test_v27_12_signee_du_principal_tout_passe():
    manquants, motifs = pieces().juger_pieces(fiche("Ada Martin"), preglages())
    assert (manquants, motifs) == ([], [])


def test_v27_12_signee_de_la_valeur_de_monarque_tout_est_refuse():
    manquants, motifs = pieces().juger_pieces(fiche("Autre Nom"), preglages())
    assert manquants == list(pieces().PIECES)
    for piece in pieces().PIECES:
        assert any(m.startswith(f"{piece} : ") and "sign" in m for m in motifs), piece


def test_v27_12_essai_principal_nom_deux_valeurs():
    """R39, `principal.nom` dans les pièces : la même fiche, deux noms, deux verdicts."""
    f = fiche("Bea Durand")
    assert pieces().juger_pieces(f, preglages(nom="Bea Durand")) == ([], [])
    manquants, _ = pieces().juger_pieces(f, preglages(nom="Ada Martin"))
    assert "sure" in manquants


def test_v27_12_principal_nom_nul_fait_tout_refuser():
    manquants, _ = pieces().juger_pieces(fiche("Ada Martin"), preglages(nom=None))
    assert manquants == list(pieces().PIECES)


def test_v27_12_aucun_motif_ne_dit_monarque():
    _, motifs = pieces().juger_pieces(fiche("Personne"), preglages())
    sans_reponse = fiche("Personne")
    sans_reponse["plaidoyer"]["reponse"] = {}
    _, motifs2 = pieces().juger_pieces(sans_reponse, preglages())
    assert motifs and motifs2
    assert not [m for m in motifs + motifs2 if "monarque" in m.lower()]


def test_v27_12_les_litteraux_des_pieces():
    litteraux = _litteraux_hors_docstring(PIECES)
    assert "principal.nom" in litteraux
    assert "monarque" not in litteraux


# ---------------------------------------------------------------- V27-13 : l'agnosticisme


def test_v27_13_n01_aucun_profil_ecrit_en_dur_dans_les_pieces():
    for lit in _litteraux_hors_docstring(PIECES):
        assert lit != "default", lit
        assert "amadeus" not in lit.lower(), lit


@pytest.mark.parametrize(
    "fichier",
    [GABARIT, MODULE / "cles.py", MODULE / "rendu.py", MODULE / "instance.py", PIECES],
    ids=["gabarit", "cles", "rendu", "instance", "pieces"],
)
def test_v27_13_aucun_nom_d_instance(fichier):
    texte = fichier.read_text(encoding="utf-8")
    for motif in (r"(?i)dupont", r"(?i)amadeus", r"(?i)monarque", r"/Users/"):
        assert not re.search(motif, texte), f"{fichier.name} : {motif}"
