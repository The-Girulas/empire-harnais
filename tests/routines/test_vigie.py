"""A2-5, la Vigie : elle lit les alertes de la boîte après son curseur et les range par niveau.
Un niveau de `alertes.discord` sort sur sa sortie standard ; un niveau de `alertes.briefing`
attend le briefing ; un niveau de `alertes.registre` ne garde que sa ligne au flux. Chaque
alerte laisse une ligne au flux, sans texte. Un bloc de la sortie est un paragraphe, séparé des
autres par une ligne vide.
"""

from __future__ import annotations

import re

import pytest

from .conftest import alertes_du_flux, blocs

REPERES = {
    "N1": "repere-niveau-un",
    "N2": "repere-niveau-deux",
    "N3": "repere-niveau-trois",
    "N4": "repere-niveau-quatre",
    "N5": "repere-niveau-cinq",
}


def _boite_de_chaque_niveau(routines, scene) -> None:
    for niveau, texte in REPERES.items():
        alerte = {"niveau": niveau, "texte": texte, "source": "essai"}
        if niveau in ("N1", "N3"):
            alerte["carte"] = f"t_{niveau.lower()}"
        routines.deposer(scene.etat, alerte)


def test_a2_5_seuls_n1_et_n2_sortent_sur_la_sortie_de_la_vigie(routines, scene):
    """A2-5 : une boîte figée avec une alerte de chaque niveau : la sortie porte N1 et N2,
    jamais N3, N4 ni N5."""
    _boite_de_chaque_niveau(routines, scene)
    sortie = routines.vigie(scene.reglages, scene.etat)
    assert REPERES["N1"] in sortie and REPERES["N2"] in sortie
    for niveau in ("N3", "N4", "N5"):
        assert REPERES[niveau] not in sortie, (
            f"{niveau} est sorti sur la sortie de la Vigie"
        )


def test_a2_5_sans_n1_ni_n2_la_sortie_est_vide(routines, scene):
    """A2-5 : une boîte sans N1 ni N2 : sortie vide (Hermes ne livre rien, cron.md:927)."""
    for niveau in ("N3", "N4", "N5"):
        routines.deposer(
            scene.etat, {"niveau": niveau, "texte": REPERES[niveau], "source": "essai"}
        )
    assert routines.vigie(scene.reglages, scene.etat).strip() == ""


def test_a2_5_une_alerte_sort_une_seule_fois(routines, scene):
    """A2-5 : un second passage, sans alerte neuve, rend une sortie vide."""
    _boite_de_chaque_niveau(routines, scene)
    assert routines.vigie(scene.reglages, scene.etat).strip()
    assert routines.vigie(scene.reglages, scene.etat).strip() == ""


def test_a2_5_chaque_alerte_laisse_une_ligne_au_flux_sans_texte(routines, scene):
    """A2-5 : une ligne au flux par alerte, de tout niveau, par `flux.ecrire` : type `alerte`,
    statut son niveau, sa carte s'il y en a une, sa source ; aucun texte d'alerte au flux."""
    _boite_de_chaque_niveau(routines, scene)
    routines.vigie(scene.reglages, scene.etat)
    lignes = alertes_du_flux(scene.flux)
    assert sorted(x["statut"] for x in lignes) == ["N1", "N2", "N3", "N4", "N5"]
    for ligne in lignes:
        assert ligne.get("source"), "une ligne d'alerte sans source"
        attendue = (
            f"t_{ligne['statut'].lower()}" if ligne["statut"] in ("N1", "N3") else None
        )
        assert ligne.get("carte") == attendue
    octets = b"".join(f.read_bytes() for f in scene.flux.glob("*.jsonl"))
    for texte in REPERES.values():
        assert texte.encode("utf-8") not in octets, "un texte d'alerte est au flux"


def test_a2_5_un_niveau_du_registre_ne_garde_que_sa_ligne_au_flux(routines, scene):
    """A2-5 : un N5 ne sort ni à la Vigie ni au briefing ; seule sa ligne de flux reste. Les N3
    et N4 attendent le briefing (ici celui du soir)."""
    _boite_de_chaque_niveau(routines, scene)
    routines.vigie(scene.reglages, scene.etat)
    soir = routines.briefing(scene.reglages, scene.etat, "soir")
    assert REPERES["N3"] in soir and REPERES["N4"] in soir
    for niveau in ("N1", "N2", "N5"):
        assert REPERES[niveau] not in soir, f"{niveau} est sorti au briefing"
    assert "N5" in [x["statut"] for x in alertes_du_flux(scene.flux)]


def test_a2_5_un_niveau_regroupe_sort_en_un_seul_bloc_avec_son_compte(routines, scene):
    """A2-5 : N2 est à `regroupe: true` dans l'exemple : trois N2 sortent en un seul bloc, qui
    porte leur compte."""
    textes = ["repere-alpha", "repere-beta", "repere-gamma"]
    for texte in textes:
        routines.deposer(
            scene.etat, {"niveau": "N2", "texte": texte, "source": "essai"}
        )
    morceaux = blocs(routines.vigie(scene.reglages, scene.etat))
    assert len(morceaux) == 1, morceaux
    assert all(t in morceaux[0] for t in textes)
    assert re.search(r"\b3\b", morceaux[0]), "le bloc regroupé ne porte pas son compte"


def test_a2_5_un_niveau_non_regroupe_sort_une_alerte_par_bloc(routines, scene):
    """A2-5 : N1 est à `regroupe: false` : trois N1 sortent en trois blocs, un texte chacun."""
    textes = ["repere-alpha", "repere-beta", "repere-gamma"]
    for texte in textes:
        routines.deposer(
            scene.etat, {"niveau": "N1", "texte": texte, "source": "essai"}
        )
    morceaux = blocs(routines.vigie(scene.reglages, scene.etat))
    assert len(morceaux) == 3, morceaux
    for morceau in morceaux:
        assert sum(t in morceau for t in textes) == 1


@pytest.mark.parametrize(
    ("dessus", "niveau"),
    [
        ({"alertes": {"registre": []}}, "N5"),
        ({"alertes": {"briefing": ["N2", "N3", "N4"]}}, "N2"),
    ],
    ids=["dans_aucune_liste", "dans_deux_listes"],
)
def test_a2_5_un_niveau_dans_aucune_ou_deux_listes_est_refuse_et_nomme(
    routines, scene, dessus, niveau
):
    """A2-5 : un réglage où un niveau n'est dans aucune des trois listes, ou dans deux, est
    refusé, et le motif nomme le niveau."""
    with pytest.raises(ValueError, match=niveau):
        routines.vigie(scene.avec(dessus), scene.etat)
