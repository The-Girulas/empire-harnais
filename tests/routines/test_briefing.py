"""A2-7, les briefings : pour chaque carte ouverte des boards du suivi (statut ni `done` ni
`archived`), une ligne qui porte son identifiant et son estimation courante, la plus récente,
avec sa date (AAAA-MM-JJ, la fin du run qui la porte), ou « sans estimation » ; puis les alertes
en attente. L'estimation est le champ `estimation_courante` d'une sortie d'étape nommée par les
métadonnées d'un run de la carte (`patron.passation.chemin_sortie`). Son texte passe au masque
des secrets du socle. Une alerte paraît dans un seul briefing.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from .conftest import DONNEES, faux_secret
from .tableau import JOUR, T0


def _sortie_etape_9(dossier: Path, nom: str, estimation: str) -> Path:
    """Une sortie d'étape 9 (les livrables et leurs preuves, contrats.yaml:476-512), valide au
    contrôle d'étape du patron au niveau quete (tour et outils obligatoires compris)."""
    dossier.mkdir(parents=True, exist_ok=True)
    livrable = dossier / f"{nom}.txt"
    livrable.write_text("le livrable\n", encoding="utf-8")
    entete = {
        "etape": 9,
        "niveau": "quete",
        "tour": 1,
        "sources": ["la carte d'essai"],
        "outils": {
            "tests_avant": "les tests écrits avant le code",
            "carnet_de_marche": "le carnet tenu",
        },
        "livrables": [{"nom": "le livrable", "chemin": str(livrable)}],
        "preuves": [{"nature": "source", "reference": "la carte d'essai"}],
        "estimation_courante": estimation,
        "changements_perimetre": [],
    }
    chemin = dossier / f"{nom}.md"
    chemin.write_text(
        "---\n"
        + yaml.safe_dump(entete, allow_unicode=True, sort_keys=False)
        + "---\nNotes.\n",
        encoding="utf-8",
    )
    return chemin


def _estimer(t, carte: str, estimations: list[dict], dossier: Path) -> None:
    """Un run clos par carte et par estimation, ses métadonnées nommant la sortie."""
    for i, e in enumerate(estimations):
        fin = T0 + e["fin_jours"] * JOUR
        sortie = _sortie_etape_9(dossier, f"{carte}-{i}", e["estimation_courante"])
        run = t.run(
            carte,
            statut="review",
            issue="review_requested",
            debut=fin - 3600,
            fin=fin,
            metadata={"patron": {"sortie": str(sortie)}},
        )
        t.evenement(carte, "review_requested", {}, a=fin, run=run)


def _ligne(sortie: str, carte: str) -> str:
    lignes = [x for x in sortie.splitlines() if carte in x]
    assert lignes, f"aucune ligne du briefing ne nomme {carte}"
    return "\n".join(lignes)


def test_a2_7_le_briefing_cite_l_estimation_la_plus_recente_et_jamais_l_autre(
    routines, scene
):
    """A2-7 : sur des estimations figées, deux par carte et datées, le briefing cite la plus
    récente, avec sa date, et jamais l'autre ; une carte sans estimation est dite telle ; une
    carte close ou archivée n'y est pas."""
    figees = yaml.safe_load((DONNEES / "estimations.yaml").read_text(encoding="utf-8"))
    t = scene.tableau()
    t.carte("t_estimee", statut="running", abonnee=True)
    t.carte("t_sans", statut="ready", abonnee=True)
    t.carte("t_fermee", statut="done", abonnee=True)
    t.carte("t_archivee", statut="archived", abonnee=True)
    for carte in ("t_estimee", "t_fermee", "t_archivee"):
        _estimer(t, carte, figees[carte], scene.racine / "sorties")
    sortie = routines.briefing(scene.reglages, scene.etat, "matin")
    estimee = _ligne(sortie, "t_estimee")
    assert "estimation-recente-deux-jours" in estimee
    assert "2026-11-08" in estimee, (
        "la date de l'estimation (fin du run, AAAA-MM-JJ) manque"
    )
    assert "estimation-ancienne-quatre-jours" not in sortie
    assert "sans estimation" in _ligne(sortie, "t_sans")
    for close in ("t_fermee", "t_archivee"):
        assert close not in sortie, f"{close} n'est pas une carte ouverte"
    assert "estimation-de-carte" not in sortie


def test_a2_7_les_cartes_viennent_avant_les_alertes_en_attente(routines, scene):
    """A2-7 : dans cet ordre, les cartes ouvertes, puis les alertes en attente."""
    scene.tableau().carte("t_ouverte", statut="ready", abonnee=True)
    routines.deposer(
        scene.etat, {"niveau": "N3", "texte": "repere-alerte-ordre", "source": "essai"}
    )
    routines.vigie(scene.reglages, scene.etat)
    sortie = routines.briefing(scene.reglages, scene.etat, "matin")
    assert "t_ouverte" in sortie and "repere-alerte-ordre" in sortie
    assert sortie.index("t_ouverte") < sortie.index("repere-alerte-ordre")


def test_a2_7_une_alerte_n3_parait_au_premier_briefing_puis_plus(routines, scene):
    """A2-7 : une alerte N3 paraît au premier briefing, puis plus."""
    routines.deposer(
        scene.etat,
        {"niveau": "N3", "texte": "repere-une-seule-fois", "source": "essai"},
    )
    routines.vigie(scene.reglages, scene.etat)
    assert "repere-une-seule-fois" in routines.briefing(
        scene.reglages, scene.etat, "matin"
    )
    assert "repere-une-seule-fois" not in routines.briefing(
        scene.reglages, scene.etat, "soir"
    )


def test_a2_7_le_texte_de_l_estimation_passe_au_masque_des_secrets(routines, scene):
    """A2-7 : le texte de l'estimation passe au masque des secrets du socle
    (`pulse.masque.masquer_texte`, `secrets.motifs`)."""
    secret = faux_secret()
    t = scene.tableau()
    t.carte("t_secrete", statut="running", abonnee=True)
    _estimer(
        t,
        "t_secrete",
        [{"estimation_courante": "trois jours " + secret, "fin_jours": 2}],
        scene.racine / "sorties",
    )
    sortie = routines.briefing(scene.reglages, scene.etat, "matin")
    assert "t_secrete" in sortie
    assert secret not in sortie
