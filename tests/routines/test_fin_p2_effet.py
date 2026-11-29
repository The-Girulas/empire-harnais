"""P2-1 à P2-8, le briefing par l'effet (R83 ; EX-244).

Le briefing commence par l'effet : les parcours vérifiés du registre de recette, les verdicts,
les défauts trouvés à la recette, le burn-up des vérifiés, le coût par élément vérifié ; puis
l'activité (cartes closes, appels d'outil) ; puis les cartes ouvertes et les alertes. Un
brassage (activité forte, effet plat) est signalé en tête de l'effet.
Spécification : `[source privée]` de la campagne.
"""

from __future__ import annotations

from .conftest import blocs
from .test_fin_p2_montage import (
    ECHEC,
    ENTETE,
    HEURE,
    JOUR,
    T0,
    VERT,
    VERT_PARTIEL,
    bloc,
    briefer,
    ecrire_registre,
    effet,  # noqa: F401 (montage)
    fuseau,  # noqa: F401 (montage)
    gestes,
    ligne_de,
    ligne_flux,
    nombres,
    scene_effet,
    statuts,
    sur,
)

EFFET = "Effet :"
ACTIVITE = "Activité depuis le dernier briefing :"


def test_fin_p2_1_l_effet_ouvre_le_briefing_avant_l_activite_les_cartes_et_les_alertes(
    routines, effet, tmp_path
):
    """P2-1 : la ligne de tête, puis l'effet (deuxième paragraphe), puis l'activité, puis les
    cartes ouvertes, puis les alertes en attente."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=2)
    scene.tableau().carte("t_ouverte", statut="ready", abonnee=True)
    routines.deposer(
        scene.etat, {"niveau": "N3", "texte": "repere-alerte-p2", "source": "essai"}
    )
    routines.vigie(reglages, scene.etat)
    sortie = briefer(routines, reglages, scene, T0 + JOUR)
    morceaux = blocs(sortie)
    assert morceaux[0] == "Briefing du matin."
    assert morceaux[1].splitlines()[0] == EFFET, "l'effet est le deuxième paragraphe"
    positions = [
        sortie.index(EFFET),
        sortie.index(ACTIVITE),
        sortie.index("Cartes ouvertes :"),
        sortie.index("Alertes en attente :"),
    ]
    assert positions == sorted(positions)
    assert sortie.index("t_ouverte") < sortie.index("repere-alerte-p2")


def test_fin_p2_2_compter_recette_lit_les_tableaux_du_registre(effet, tmp_path):
    """P2-2 : seuls les tableaux d'en-tête ID ... Statut comptent ; un identifiant vu deux fois
    compte une fois ; le préfixe se juge sans espaces autour et sans casse."""
    chemin = tmp_path / "recette.md"
    chemin.write_text(
        "# Registre\n\n## Un\n\n"
        + ENTETE
        + f"| R01 | a | p | J1 | {VERT} |\n"
        + f"| R02 | b | p | J1 | {VERT_PARTIEL} |\n"
        + f"| R03 | c | p | J1 | {ECHEC} |\n"
        + "\n## Deux\n\n"
        + ENTETE
        + "| R04 | d | p | J2 |   AU VERT (preuve : x)   |\n"
        + "| R05 | e | p | J2 | impossible (raison) |\n"
        + f"| R06 | f | p | J2 | {ECHEC} |\n"
        + f"| R03 | c bis | p | J2 | {VERT} |\n"
        + "\n## Le plan\n\n| Clé | Paquet | Statut |\n| --- | --- | --- |\n"
        + f"| P2 | le briefing | {VERT} |\n",
        encoding="utf-8",
    )
    assert effet.compter_recette(chemin, ["au vert"]) == (3, 6)
    assert effet.compter_recette(chemin, ["au vert ("]) == (2, 6)
    assert effet.compter_recette(chemin, ["impossible", "au vert pour"]) == (2, 6)


def test_fin_p2_2_les_parcours_verifies_et_leur_gain_depuis_le_dernier_briefing(
    routines, effet, tmp_path
):
    """P2-2 : « V sur N (premier relevé) », puis le gain signé depuis le briefing précédent."""
    scene, reglages, registre = scene_effet(tmp_path, verifies=3, total=6)
    premier = bloc(briefer(routines, reglages, scene, T0 + JOUR), EFFET)
    ligne = ligne_de(premier, "- Parcours vérifiés : ")
    assert ligne == "- Parcours vérifiés : 3 sur 6 (premier relevé)"
    ecrire_registre(registre, statuts(4, 6))
    second = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
    ligne = ligne_de(second, "- Parcours vérifiés : ")
    assert ligne == "- Parcours vérifiés : 4 sur 6 (+1 depuis le dernier briefing)"
    troisieme = bloc(briefer(routines, reglages, scene, T0 + 3 * JOUR), EFFET)
    ligne = ligne_de(troisieme, "- Parcours vérifiés : ")
    assert ligne == "- Parcours vérifiés : 4 sur 6 (+0 depuis le dernier briefing)"


def test_fin_p2_3_verdicts_et_defauts_comptes_dans_la_fenetre(
    routines, effet, tmp_path
):
    """P2-3 : verdicts et défauts comptés après le briefing précédent et au plus maintenant ;
    `noter` écrit la ligne au flux, source recette."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1)
    avant = T0 + JOUR - HEURE
    ligne_flux(scene, avant, type="verdict", statut="accepte")
    ligne_flux(scene, avant, type="defaut", statut="trouve")
    premier = bloc(briefer(routines, reglages, scene, T0 + JOUR), EFFET)
    assert ligne_de(premier, "- Verdicts depuis le dernier briefing : ") == (
        "- Verdicts depuis le dernier briefing : 1 acceptés, 0 refusés"
    )
    assert ligne_de(
        premier, "- Défauts trouvés à la recette depuis le dernier briefing : "
    ).endswith(": 1")

    entre = T0 + 2 * JOUR - HEURE
    effet.noter(reglages, "verdict", "refuse", maintenant=entre)
    effet.noter(reglages, "verdict", "refuse", maintenant=entre)
    effet.noter(reglages, "verdict", "accepte", carte="t_demo", maintenant=entre)
    for _ in range(3):
        effet.noter(reglages, "defaut", "trouve", maintenant=entre)
    ligne_flux(scene, entre, type="verdict", statut="inconnu")
    ligne_flux(scene, T0 + 3 * JOUR, type="defaut", statut="trouve")  # après maintenant
    second = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
    assert ligne_de(second, "- Verdicts depuis le dernier briefing : ") == (
        "- Verdicts depuis le dernier briefing : 1 acceptés, 2 refusés"
    )
    assert ligne_de(
        second, "- Défauts trouvés à la recette depuis le dernier briefing : "
    ).endswith(": 3")


def test_fin_p2_3_noter_ecrit_une_ligne_de_recette_et_refuse_le_reste(effet, tmp_path):
    """P2-3 : `noter` écrit type, statut et source `recette` ; une autre sorte ou un autre
    statut est refusé, sans rien écrire."""
    from .conftest import lignes_du_flux

    scene, reglages, _ = scene_effet(tmp_path, verifies=1)
    effet.noter(reglages, "defaut", "trouve", maintenant=T0)
    lignes = lignes_du_flux(scene.flux)
    assert [(x["type"], x["statut"], x["source"]) for x in lignes] == [
        ("defaut", "trouve", "recette")
    ]
    for sorte, statut in (
        ("verdict", "trouve"),
        ("defaut", "accepte"),
        ("commit", "ok"),
        ("verdict", "peut-etre"),
    ):
        try:
            effet.noter(reglages, sorte, statut, maintenant=T0)
        except ValueError:
            pass
        else:
            raise AssertionError(f"noter({sorte!r}, {statut!r}) devait être refusé")
    assert len(lignes_du_flux(scene.flux)) == 1


def test_fin_p2_4_le_burn_up_garde_le_dernier_releve_de_chaque_jour(
    routines, effet, tmp_path
):
    """P2-4 : un relevé par briefing ; la ligne garde le dernier de chaque jour, du plus ancien
    au plus récent, le briefing courant compris."""
    scene, reglages, registre = scene_effet(tmp_path, verifies=1)
    briefer(routines, reglages, scene, T0)  # 2026-11-01, 1
    ecrire_registre(registre, statuts(2, 10))
    briefer(routines, reglages, scene, T0 + JOUR)  # 2026-11-02, 2
    ecrire_registre(registre, statuts(3, 10))
    briefer(routines, reglages, scene, T0 + JOUR + 6 * HEURE, "soir")  # 2026-11-02, 3
    ecrire_registre(registre, statuts(5, 10))
    sortie = briefer(routines, reglages, scene, T0 + 2 * JOUR)  # 2026-11-03, 5
    ligne = ligne_de(bloc(sortie, EFFET), "- Burn-up des vérifiés : ")
    assert ligne == "- Burn-up des vérifiés : 2026-11-01 1, 2026-11-02 3, 2026-11-03 5"


def test_fin_p2_5_le_cout_par_element_verifie(routines, effet, tmp_path):
    """P2-5 : les `cout_usd` des `appel_modele` du flux, du début de la campagne à maintenant,
    divisés par les vérifiés, à deux décimales ; les appels sans coût sont dits."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=4, campagne=True)
    ligne_flux(scene, T0 - 3 * JOUR, type="appel_modele", cout_usd=100.0)  # avant
    for cout in (1.0, 2.0, 3.0):
        ligne_flux(scene, T0 + HEURE, type="appel_modele", cout_usd=cout)
    ligne_flux(scene, T0 + HEURE, type="appel_modele")
    ligne_flux(scene, T0 + HEURE, type="session", cout_usd=50.0)
    sortie = briefer(routines, reglages, scene, T0 + JOUR)
    ligne = ligne_de(bloc(sortie, EFFET), "- Coût par élément vérifié : ")
    assert ligne == (
        "- Coût par élément vérifié : 1.50 USD (6.00 USD pour 4 vérifiés)"
        " ; 1 appels sans coût"
    )


def test_fin_p2_5_sans_element_verifie_pas_de_division(routines, effet, tmp_path):
    """P2-5 : sans élément vérifié, la ligne le dit, avec la dépense ; jamais de division."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=0)
    ligne_flux(scene, T0, type="appel_modele", cout_usd=2.5)
    sortie = briefer(routines, reglages, scene, T0 + JOUR)
    ligne = ligne_de(bloc(sortie, EFFET), "- Coût par élément vérifié : ")
    assert (
        ligne == "- Coût par élément vérifié : sans élément vérifié (2.50 USD dépensés)"
    )


def test_fin_p2_6_l_activite_compte_les_cartes_closes_et_les_appels_d_outil(
    routines, effet, tmp_path
):
    """P2-6 : cartes closes et appels d'outil réussis de la fenêtre, rien d'autre."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1)
    gestes(scene, T0 + JOUR - HEURE, closes=2, outils=5)
    briefer(routines, reglages, scene, T0 + JOUR)
    entre = T0 + 2 * JOUR - HEURE
    gestes(scene, entre, closes=4, outils=26)
    for statut in ("erreur", "bloque"):
        ligne_flux(scene, entre, type="outil", statut=statut, outil="terminal")
    ligne_flux(scene, entre, type="carte", statut="creee")
    ligne_flux(scene, entre, type="appel_modele", cout_usd=0.1)
    gestes(scene, T0 + 2 * JOUR + HEURE, closes=7, outils=7)  # après maintenant
    sortie = briefer(routines, reglages, scene, T0 + 2 * JOUR)
    activite = bloc(sortie, ACTIVITE)
    assert ligne_de(activite, "- Cartes closes : ") == "- Cartes closes : 4"
    assert ligne_de(activite, "- Appels d'outil : ") == "- Appels d'outil : 26"


def test_fin_p2_7_un_brassage_simule_est_signale_en_tete_de_l_effet(
    routines, effet, tmp_path
):
    """P2-7, le cas simulé de R83 : 30 gestes, aucun vérifié de plus : le brassage est la
    première ligne de l'effet ; au premier briefing, jamais."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=3)
    gestes(scene, T0 + JOUR - HEURE, closes=10, outils=90)
    premier = bloc(briefer(routines, reglages, scene, T0 + JOUR), EFFET)
    assert not any("Brassage" in x for x in premier), "jamais au premier briefing"
    gestes(scene, T0 + 2 * JOUR - HEURE, closes=4, outils=26)
    second = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
    assert second[0] == (
        "- Brassage : activité forte (30 gestes), effet plat (+0 vérifiés)"
        " depuis le dernier briefing"
    )


def test_fin_p2_7_un_effet_qui_monte_n_est_pas_du_brassage(routines, effet, tmp_path):
    """P2-7 : la même activité avec deux vérifiés de plus n'est pas du brassage."""
    scene, reglages, registre = scene_effet(tmp_path, verifies=3)
    briefer(routines, reglages, scene, T0 + JOUR)
    gestes(scene, T0 + 2 * JOUR - HEURE, closes=4, outils=26)
    ecrire_registre(registre, statuts(5, 10))
    second = bloc(briefer(routines, reglages, scene, T0 + 2 * JOUR), EFFET)
    assert not any("Brassage" in x for x in second)
    assert nombres(ligne_de(second, "- Parcours vérifiés : "))[:3] == ["5", "10", "+2"]


def test_fin_p2_8_sans_registre_le_briefing_le_dit_et_parait(routines, effet, tmp_path):
    """P2-8 : registre non réglé, puis réglé mais absent : la ligne le dit, sans parcours, sans
    burn-up, sans coût par élément vérifié, sans brassage ; le reste du briefing paraît."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=None)
    briefer(routines, reglages, scene, T0 + JOUR)
    gestes(scene, T0 + 2 * JOUR - HEURE, closes=10, outils=90)
    sortie = briefer(routines, reglages, scene, T0 + 2 * JOUR)
    lignes = bloc(sortie, EFFET)
    assert "- Registre de recette non réglé (effet.recette)" in lignes
    for absente in ("- Parcours", "- Burn-up", "- Coût par élément", "- Brassage"):
        assert not any(x.startswith(absente) for x in lignes), absente
    assert ligne_de(bloc(sortie, ACTIVITE), "- Cartes closes : ").endswith(": 10")
    assert "Cartes ouvertes :" in sortie and "Alertes en attente :" in sortie

    ailleurs, absent, _ = scene_effet(tmp_path / "absent", verifies=None)
    absent = sur(absent, {"effet": {"recette": str(tmp_path / "nulle-part.md")}})
    sortie = briefer(routines, absent, ailleurs, T0 + 3 * JOUR)
    assert "- Registre de recette introuvable (effet.recette)" in bloc(sortie, EFFET)
