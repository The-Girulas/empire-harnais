"""R-7 et R-8 · La porte du go : aucun `needs_input` sur une carte sensible sans la revue finie
et son dossier posté ; une ligne au flux par jugement.

Spécification : [source privée]. La base est une
`kanban.db` synthétique aux colonnes de Hermes (fin_r_montage.py). Aucun modèle.
"""

from __future__ import annotations

import hashlib
import itertools
import sqlite3
from pathlib import Path

import pytest

from .fin_r_montage import (
    CARTE,
    GO,
    TIERS,
    Carte,
    carte_deux_tours,
    lignes_flux,
    reglages,
)

BLOCAGE = {"task_id": CARTE, "reason": GO, "kind": "needs_input"}
_RANG = itertools.count()


def _juger(tmp_path: Path, carte: Carte, arguments=None, surcharges=None):
    """Juge le blocage sur une base neuve, écrite pour cet appel seul."""
    from empire_harnais import adverse

    base = carte.ecrire_base(tmp_path / "boards" / str(next(_RANG)) / "kanban.db")
    r = reglages(tmp_path, surcharges)
    return adverse.juger_blocage(
        r, base, carte.ident, BLOCAGE if arguments is None else arguments
    )


def _avec_dossier(tmp_path: Path, carte: Carte, surcharges=None) -> Carte:
    from empire_harnais import adverse

    texte = adverse.dossier(carte.show(), reglages(tmp_path, surcharges))
    return carte.poster(texte)


def _empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


# ---------------------------------------------------------------- R-7, ce qui passe


def test_r_7_la_revue_finie_et_le_dossier_poste_laissent_passer_le_go(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    assert _juger(tmp_path, carte) is None


def test_r_7_un_dossier_tot_laisse_passer(tmp_path):
    carte = _avec_dossier(tmp_path, Carte().tour())
    assert _juger(tmp_path, carte) is None


def test_r_7_essai_a_deux_valeurs_des_tours(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    assert _juger(tmp_path, carte) is None
    refus = _juger(tmp_path, carte, surcharges={"adverse.tours": 3})
    assert isinstance(refus, str) and "reponse" in refus


def test_r_7_carte_non_sensible_passe(tmp_path):
    carte = Carte(corps="But : relire.\n").tour()
    assert (
        _juger(
            tmp_path,
            carte,
            {"task_id": CARTE, "reason": "une question", "kind": "needs_input"},
        )
        is None
    )


@pytest.mark.parametrize(
    "arguments",
    [
        {"task_id": CARTE, "reason": "attente", "kind": "dependency"},
        {"task_id": CARTE, "reason": "panne", "kind": "transient"},
        {"task_id": CARTE, "reason": GO},
        {"task_id": CARTE, "reason": GO, "kind": 3},
        None,
        "needs_input",
        ["needs_input"],
    ],
    ids=[
        "dependency",
        "transient",
        "sans-kind",
        "kind-non-texte",
        "nul",
        "texte",
        "liste",
    ],
)
def test_r_7_hors_needs_input_passe_sans_ouvrir_la_base(tmp_path, arguments):
    from empire_harnais import adverse

    absente = tmp_path / "aucune" / "kanban.db"
    assert adverse.juger_blocage(reglages(tmp_path), absente, CARTE, arguments) is None
    assert not absente.parent.exists()
    assert lignes_flux(tmp_path) == []


# ---------------------------------------------------------------- R-7, ce qui est refusé


@pytest.mark.parametrize(
    "fabrique, phase",
    [
        (lambda: Carte(), "preparation"),
        (lambda: Carte().revue(), "objection"),
        (lambda: Carte().tour(objections=(("O1", "à revoir"),)), "reponse"),
    ],
    ids=["preparation", "objection", "reponse"],
)
def test_r_7_refus_avant_la_fin_des_tours(tmp_path, fabrique, phase):
    refus = _juger(tmp_path, fabrique())
    assert isinstance(refus, str)
    assert phase in refus


def test_r_7_le_go_rend_la_carte_sensible_meme_sans_marqueur(tmp_path):
    refus = _juger(tmp_path, Carte(corps="But : déposer.\n"))
    assert isinstance(refus, str) and "preparation" in refus


def test_r_7_refus_sans_dossier_poste(tmp_path):
    refus = _juger(tmp_path, carte_deux_tours())
    assert isinstance(refus, str) and "dossier" in refus


def test_r_7_refus_d_un_dossier_qui_tait_une_objection(tmp_path):
    carte = carte_deux_tours().poster(
        "[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 1 (O2)"
    )
    refus = _juger(tmp_path, carte)
    assert isinstance(refus, str) and "dossier" in refus


def test_r_7_refus_d_un_dossier_poste_par_un_autre_que_l_executant(tmp_path):
    from empire_harnais import adverse

    carte = carte_deux_tours()
    texte = adverse.dossier(carte.show(), reglages(tmp_path))
    carte.poster(texte, auteur=TIERS)
    refus = _juger(tmp_path, carte)
    assert isinstance(refus, str) and "dossier" in refus


def test_r_7_refus_d_un_dossier_d_avant_le_dernier_retour(tmp_path):
    """La bonne première ligne, postée avant le dernier retour du Contrôleur, ne vaut pas."""
    carte = Carte().tour(objections=(("O1", "à revoir"),), reponses=(("O1", "revu"),))
    carte.revue()
    carte.lever("O1")
    carte.poster("[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 0")
    carte.changements()
    refus = _juger(tmp_path, carte)
    assert isinstance(refus, str) and "dossier" in refus
    carte.poster("[adverse:dossier] carte t_r36a ; tours 2/2 ; objections non levées : 0")
    assert _juger(tmp_path, carte) is None


def test_r_7_refus_d_un_dossier_perime_par_une_objection_tardive(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    carte.objecter(("O4", "objection tardive"))
    refus = _juger(tmp_path, carte)
    assert isinstance(refus, str) and "dossier" in refus
    carte = _avec_dossier(tmp_path, carte)
    assert _juger(tmp_path, carte) is None


def test_r_7_refus_d_un_controleur_de_la_meme_famille(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    refus = _juger(tmp_path, carte, surcharges={"modeles.controleur": "xiaomi/autre"})
    assert isinstance(refus, str) and "modeles.controleur" in refus


def test_r_7_refus_d_une_seconde_demande_de_go(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours()).bloquer().debloquer()
    refus = _juger(tmp_path, carte)
    assert isinstance(refus, str) and "go_donne" in refus


def test_r_7_base_absente_refus_qui_la_nomme(tmp_path):
    from empire_harnais import adverse

    absente = tmp_path / "aucune" / "kanban.db"
    refus = adverse.juger_blocage(reglages(tmp_path), absente, CARTE, BLOCAGE)
    assert isinstance(refus, str) and str(absente) in refus


def test_r_7_base_illisible_refus_sans_lever(tmp_path):
    from empire_harnais import adverse

    base = tmp_path / "kanban.db"
    base.write_bytes(b"ceci n'est pas une base sqlite" * 50)
    refus = adverse.juger_blocage(reglages(tmp_path), base, CARTE, BLOCAGE)
    assert isinstance(refus, str) and str(base) in refus


def test_r_7_carte_absente_refus_qui_la_nomme(tmp_path):
    from empire_harnais import adverse

    base = carte_deux_tours().ecrire_base(tmp_path / "kanban.db")
    refus = adverse.juger_blocage(reglages(tmp_path), base, "t_absente", BLOCAGE)
    assert isinstance(refus, str) and "t_absente" in refus


@pytest.mark.parametrize(
    "cle, valeur",
    [("adverse.tours", "deux"), ("adverse.tours", 0), ("adverse.motifs", "D3")],
    ids=["tours-texte", "tours-zero", "motifs-texte"],
)
def test_r_7_un_reglage_illisible_refuse_sans_lever(tmp_path, cle, valeur):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    refus = _juger(tmp_path, carte, surcharges={cle: valeur})
    assert isinstance(refus, str) and cle in refus


def test_r_7_la_base_lue_garde_ses_octets(tmp_path):
    from empire_harnais import adverse

    carte = _avec_dossier(tmp_path, carte_deux_tours())
    base = carte.ecrire_base(tmp_path / "board" / "kanban.db")
    avant = _empreinte(base)
    voisins_avant = sorted(p.name for p in base.parent.iterdir())
    assert adverse.juger_blocage(reglages(tmp_path), base, CARTE, BLOCAGE) is None
    adverse.juger_blocage(reglages(tmp_path), base, CARTE, {**BLOCAGE, "reason": "x"})
    assert _empreinte(base) == avant
    assert sorted(p.name for p in base.parent.iterdir()) == voisins_avant


def test_r_7_un_seul_tour_sous_tours_1(tmp_path):
    """Une objection et le retour dans la même seconde : le tour est fait, le dossier part."""
    carte = Carte().revue()
    carte.objecter(("O1", "à revoir"))
    carte.changements(meme_seconde=True)
    carte = _avec_dossier(tmp_path, carte, {"adverse.tours": 1})
    assert _juger(tmp_path, carte, surcharges={"adverse.tours": 1}) is None


# ---------------------------------------------------------------- R-8, le flux


def test_r_8_un_refus_ecrit_une_ligne_adverse_refus(tmp_path):
    _juger(tmp_path, carte_deux_tours())
    lignes = lignes_flux(tmp_path)
    assert len(lignes) == 1
    ligne = lignes[0]
    assert ligne["type"] == "adverse_refus"
    assert ligne["statut"] == "refuse"
    assert ligne["source"] == "adverse"
    assert ligne["carte"] == CARTE
    assert set(ligne) <= {"ts", "type", "statut", "source", "carte", "profil", "board"}


def test_r_8_un_go_transmis_ecrit_une_ligne_adverse_go(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    assert _juger(tmp_path, carte) is None
    lignes = lignes_flux(tmp_path)
    assert [(x["type"], x["statut"], x["source"], x["carte"]) for x in lignes] == [
        ("adverse_go", "transmis", "adverse", CARTE)
    ]


def test_r_8_rien_au_flux_pour_une_carte_non_sensible(tmp_path):
    carte = Carte(corps="But : relire.\n").tour()
    _juger(
        tmp_path, carte, {"task_id": CARTE, "reason": "question", "kind": "needs_input"}
    )
    assert lignes_flux(tmp_path) == []


def test_r_8_un_flux_qui_refuse_ne_change_pas_le_jugement(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    sans_parent = str(tmp_path / "absent" / "encore" / "flux")
    assert _juger(tmp_path, carte, surcharges={"chemins.flux": sans_parent}) is None
    refus = _juger(
        tmp_path, carte_deux_tours(), surcharges={"chemins.flux": sans_parent}
    )
    assert isinstance(refus, str)


def test_r_8_aucun_texte_de_carte_au_flux(tmp_path):
    carte = carte_deux_tours()
    _juger(tmp_path, carte)
    brut = "".join(
        p.read_text(encoding="utf-8")
        for p in sorted((tmp_path / "flux").glob("*.jsonl"))
    )
    for mot in ("bordereau", "délai", "greffe", "objection"):
        assert mot not in brut


def test_r_11_la_porte_n_ecrit_que_sa_ligne_de_flux(tmp_path):
    carte = _avec_dossier(tmp_path, carte_deux_tours())
    base = carte.ecrire_base(tmp_path / "board" / "kanban.db")
    avant = {p for p in tmp_path.rglob("*")}
    from empire_harnais import adverse

    adverse.juger_blocage(reglages(tmp_path), base, CARTE, BLOCAGE)
    apres = {p for p in tmp_path.rglob("*")}
    nouveaux = sorted(str(p.relative_to(tmp_path)) for p in apres - avant)
    assert all(n == "flux" or n.startswith("flux/") for n in nouveaux), nouveaux
    con = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    try:
        assert con.execute("SELECT COUNT(*) FROM task_events").fetchone()[0] == len(
            carte.evenements
        )
    finally:
        con.close()
