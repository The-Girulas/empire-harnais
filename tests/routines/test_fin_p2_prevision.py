"""P2-9 à P2-13, la prévision de dépassement et la fiche d'exception (R84, la prévision ;
EX-246).

Sur les rythmes moyens depuis le début de la campagne (`effet.campagne`) : la fin projetée des
vérifiés contre la limite de délai (`tolerances.ecart_delai_exception`), la dépense projetée
contre le plafond (`budget.campagne`). Un dépassement prévu, avant qu'il n'arrive, pose une
fiche d'exception datée et une alerte N2 dans la boîte de la Vigie, une seule fois.
Spécification : `[source privée]` de la campagne.

Le cas de base : début le 2026-11-01, échéance le 2026-11-11 (prévu 10 jours), écart toléré
0.5 (limite le 2026-11-16) ; maintenant le 2026-11-04 à 13 h, Paris (écoulé 3.54 jours).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .test_fin_p2_montage import (
    HEURE,
    JOUR,
    T0,
    bloc,
    briefer,
    ecrire_registre,
    effet,  # noqa: F401 (montage)
    fiche_champs,
    fuseau,  # noqa: F401 (montage)
    ligne_de,
    ligne_flux,
    scene_effet,
    statuts,
    sur,
)

MAINTENANT = T0 + 3 * JOUR
EFFET = "Effet :"
ORDRE = [
    "# Fiche d'exception : ",
    "Date : ",
    "Décision attendue : ",
    "Prévision : ",
    "Options :",
    "Recommandation : ",
    "Choix par défaut : ",
    "Heure limite : ",
    "Incertain : ",
]


def _alertes_effet(routines, etat: Path) -> list[dict]:
    return [a for a in routines.boite(etat) if a.get("source") == "amadeus_effet"]


def _fiches(dossier: Path) -> list[str]:
    return sorted(p.name for p in dossier.glob("*.md")) if dossier.is_dir() else []


def _depense(scene, montant: float) -> None:
    ligne_flux(scene, T0 + HEURE, type="appel_modele", cout_usd=montant)


def _fichiers_sous(dossier: Path) -> list[str]:
    return sorted(str(p) for p in dossier.rglob("*"))


def test_fin_p2_9_un_retard_prevu_pose_la_fiche_de_delai(routines, effet, tmp_path):
    """P2-9 : 1 vérifié sur 10 en 3.54 jours : fin projetée le 2026-12-06, après la limite du
    2026-11-16, et maintenant avant elle : une fiche de délai, datée du jour."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1, campagne=True)
    posees = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    assert len(posees) == 1
    fiche = posees[0]
    assert fiche["dimension"] == "delai"
    assert fiche["date"] == "2026-11-04"
    assert fiche["limite"] == "2026-11-16"
    chemin = Path(fiche["fiche"])
    assert chemin == scene.etat / "fiches" / "exception-delai-2026-11-04.md"
    assert chemin.is_file()


@pytest.mark.parametrize("verifies", [6, 0])
def test_fin_p2_9_dans_la_tolerance_ou_sans_verifie_rien_n_est_pose(
    routines, effet, tmp_path, verifies
):
    """P2-9 : 6 vérifiés (fin projetée vers le 2026-11-06) : dans la tolérance ; 0 vérifié :
    pas de rythme, pas de prévision. Ni fiche, ni alerte."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=verifies, campagne=True)
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT) == []
    assert _fiches(scene.etat / "fiches") == []
    assert _alertes_effet(routines, scene.etat) == []


def test_fin_p2_10_une_depense_prevue_au_dela_du_plafond_pose_la_fiche_de_budget(
    routines, effet, tmp_path
):
    """P2-10 : 6 USD en 3.54 jours, 16.94 USD projetés sur 10 jours, plafond 10 : une fiche de
    budget, de limite le jour où la dépense atteindrait le plafond (2026-11-06)."""
    scene, reglages, _ = scene_effet(
        tmp_path, verifies=6, campagne=True, dessus={"budget": {"campagne": 10.0}}
    )
    _depense(scene, 6.0)
    posees = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    assert [(f["dimension"], f["date"], f["limite"]) for f in posees] == [
        ("budget", "2026-11-04", "2026-11-06")
    ]
    assert Path(posees[0]["fiche"]).name == "exception-budget-2026-11-04.md"


@pytest.mark.parametrize(
    ("montant", "plafond"),
    [(3.0, 10.0), (11.0, 10.0), (6.0, None)],
    ids=["dans-la-tolerance", "deja-depasse", "sans-plafond"],
)
def test_fin_p2_10_pas_de_fiche_de_budget_hors_prevision(
    routines, effet, tmp_path, montant, plafond
):
    """P2-10 : 8.47 USD projetés pour 10 : rien ; 11 USD déjà dépensés : dépassement
    constaté, pas de fiche de prévision ; plafond nul : aucune prévision de budget."""
    scene, reglages, _ = scene_effet(
        tmp_path, verifies=6, campagne=True, dessus={"budget": {"campagne": plafond}}
    )
    _depense(scene, montant)
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT) == []
    assert _fiches(scene.etat / "fiches") == []


def test_fin_p2_11_la_fiche_tient_sur_une_page_dans_l_ordre_dit(
    routines, effet, tmp_path
):
    """P2-11 : les lignes de la fiche, dans l'ordre ; au moins deux options ; l'heure limite
    après la date ; une page au plus ; l'alerte N2 de la Vigie qui nomme le fichier."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1, campagne=True)
    (fiche,) = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)
    chemin = Path(fiche["fiche"])
    texte = chemin.read_text(encoding="utf-8")
    lignes = texte.splitlines()
    assert lignes[0] == "# Fiche d'exception : délai"
    positions = []
    for debut in ORDRE:
        trouvees = [i for i, x in enumerate(lignes) if x.startswith(debut)]
        assert trouvees, f"la ligne « {debut} » manque :\n{texte}"
        positions.append(trouvees[0])
    assert positions == sorted(positions), "les lignes de la fiche hors de l'ordre dit"
    options = lignes[positions[4] + 1 : positions[5]]
    assert sum(1 for x in options if x.startswith("- ")) >= 2
    champs = fiche_champs(chemin)
    assert champs["Date"] == "2026-11-04"
    assert champs["Heure limite"] > champs["Date"]
    assert len(lignes) <= 40 and len(texte) <= 3000, "plus d'une page"
    (alerte,) = _alertes_effet(routines, scene.etat)
    assert alerte["niveau"] == "N2"
    assert alerte["sorte"] == "exception_delai"
    assert chemin.name in alerte["texte"]


def test_fin_p2_11_une_seule_fiche_tant_que_la_prevision_reste_au_dela(
    routines, effet, tmp_path
):
    """P2-11 : deux prévisions au-delà : une fiche, une alerte ; revenue dans la tolérance puis
    repartie au-delà : une fiche neuve."""
    scene, reglages, registre = scene_effet(tmp_path, verifies=1, campagne=True)
    assert len(effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT)) == 1
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT + HEURE) == []
    assert _fiches(scene.etat / "fiches") == ["exception-delai-2026-11-04.md"]
    assert len(_alertes_effet(routines, scene.etat)) == 1

    ecrire_registre(registre, statuts(8, 10))
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT + JOUR) == []
    ecrire_registre(registre, statuts(1, 10))
    neuves = effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT + 2 * JOUR)
    assert [f["date"] for f in neuves] == ["2026-11-06"]
    assert _fiches(scene.etat / "fiches") == [
        "exception-delai-2026-11-04.md",
        "exception-delai-2026-11-06.md",
    ]
    assert len(_alertes_effet(routines, scene.etat)) == 2


def test_fin_p2_12_le_briefing_pose_la_fiche_avant_le_depassement(
    routines, effet, tmp_path
):
    """P2-12 : la ligne de prévision du briefing dit le dépassement prévu ; à la fin du
    briefing, la fiche et l'alerte existent, datées avant la limite."""
    scene, reglages, _ = scene_effet(
        tmp_path, verifies=1, campagne=True, dessus={"budget": {"campagne": 10.0}}
    )
    _depense(scene, 6.0)
    lignes = bloc(briefer(routines, reglages, scene, MAINTENANT), EFFET)
    delai = ligne_de(lignes, "- Prévision de délai : ")
    assert delai == (
        "- Prévision de délai : fin projetée le 2026-12-06, limite le 2026-11-16 :"
        " dépassement prévu"
    )
    budget = ligne_de(lignes, "- Prévision de budget : ")
    assert budget == (
        "- Prévision de budget : 16.94 USD projetés, plafond 10.00 USD :"
        " dépassement prévu"
    )
    assert _fiches(scene.etat / "fiches") == [
        "exception-budget-2026-11-04.md",
        "exception-delai-2026-11-04.md",
    ]
    sortes = sorted(a["sorte"] for a in _alertes_effet(routines, scene.etat))
    assert sortes == ["exception_budget", "exception_delai"]
    for nom in _fiches(scene.etat / "fiches"):
        champs = fiche_champs(scene.etat / "fiches" / nom)
        assert champs["Date"] < champs["Heure limite"]


def test_fin_p2_12_dans_la_tolerance_et_sans_campagne(routines, effet, tmp_path):
    """P2-12 : dans la tolérance, la ligne le dit ; sans campagne, une ligne le dit."""
    scene, reglages, _ = scene_effet(tmp_path / "un", verifies=6, campagne=True)
    lignes = bloc(briefer(routines, reglages, scene, MAINTENANT), EFFET)
    assert ligne_de(lignes, "- Prévision de délai : ").endswith(": dans la tolérance")
    scene, reglages, _ = scene_effet(tmp_path / "deux", verifies=6, campagne=False)
    lignes = bloc(briefer(routines, reglages, scene, MAINTENANT), EFFET)
    assert "- Prévision : campagne non réglée (effet.campagne)" in lignes
    assert _fiches(scene.etat / "fiches") == []


def test_fin_p2_13_aucune_fiche_sous_chemins_hermes(routines, effet, tmp_path):
    """P2-13 : `effet.fiches` sous `chemins.hermes`, en clair ou par un lien : refusé, la clé
    nommée, rien d'écrit sous `chemins.hermes`."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1, campagne=True)
    avant = _fichiers_sous(scene.hermes)
    lien = tmp_path / "lien-vers-hermes"
    lien.symlink_to(scene.hermes, target_is_directory=True)
    for dossier in (scene.hermes / "fiches", lien / "fiches"):
        dessus = sur(reglages, {"effet": {"fiches": str(dossier)}})
        with pytest.raises(ValueError, match=r"effet\.fiches"):
            effet.prevoir(dessus, scene.etat, maintenant=MAINTENANT)
        with pytest.raises(ValueError, match=r"effet\.fiches"):
            briefer(routines, dessus, scene, MAINTENANT)
    assert _fichiers_sous(scene.hermes) == avant
    assert _alertes_effet(routines, scene.etat) == []


def test_fin_p2_13_sans_campagne_prevoir_n_ecrit_rien(routines, effet, tmp_path):
    """P2-13 : sans campagne, `prevoir` rend une liste vide et ne crée pas le dossier des
    fiches."""
    scene, reglages, _ = scene_effet(tmp_path, verifies=1, campagne=False)
    assert effet.prevoir(reglages, scene.etat, maintenant=MAINTENANT) == []
    assert not (scene.etat / "fiches").exists()
