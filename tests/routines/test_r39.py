"""A2-9 à A2-12, les clés de R39 d'A2 : un essai à deux valeurs par clé, nommé
`test_r39_<racine>__<cle>` (règle 5 des règles communes), qui joue le même cas avec les deux
valeurs et vérifie les deux comportements dits, chacun attendu. Chaque clé se lit par son nom
pointé entier, en littéral, dans `src/empire_harnais/routines/` ([source privée] :
chaînes littérales du code, docstrings exclues). Les réglages passent par un dictionnaire.
"""

from __future__ import annotations

import ast
import re
import shutil
from pathlib import Path

import pytest

from empire_harnais import config

from .conftest import (
    DONNEES,
    MODULE,
    Scene,
    ajout_nomme,
    alertes_du_flux,
    decisions_de,
    niveaux_de,
)
from .tableau import JOUR, T0

# Les 18 clés de `cles_R39` d'A2 ([source privée], paquet A2).
CLES_R39 = [
    "alertes.briefing",
    "alertes.discord",
    "alertes.niveaux",
    "alertes.registre",
    "alertes.seuil_incident",
    "briefings.heures",
    "briefings.moments",
    "canaux.bots_discord",
    "canaux.quotidien",
    "canaux.telegram",
    "canaux.urgent",
    "suivi.intervalle",
    "tolerances.ecart_delai_exception",
    "enlisement.corrections_avant_reconception",
    "enlisement.echecs_avant_releve",
    "enlisement.pilote",
    "enlisement.refus",
    "enlisement.repetitions",
]
# Des seuils d'enlisement hors d'atteinte : seul joue celui que l'essai règle.
HAUTS = {
    "enlisement": {
        "repetitions": 50,
        "echecs_avant_releve": 50,
        "corrections_avant_reconception": 50,
        "refus": {"consecutifs": 50, "total": 50},
        "pilote": {"gestes": 50, "corrections_ratees": 50},
    }
}
TROIS_MOMENTS = {
    "briefings": {
        "moments": ["matin", "midi", "soir"],
        "heures": ["08:30", "12:30", "21:30"],
    }
}


def _refus(cle: str):
    return pytest.raises(ValueError, match=re.escape(cle))


def _alerte(
    routines, etat: Path, niveau: str, texte: str, carte: str | None = None
) -> None:
    alerte = {"niveau": niveau, "texte": texte, "source": "essai"}
    if carte:
        alerte["carte"] = carte
    routines.deposer(etat, alerte)


def _briefings(decisions: list[dict]) -> list[dict]:
    return [
        d
        for d in decisions
        if d.get("decision") == "ajouter"
        and str(d.get("nom", "")).startswith("amadeus-briefing-")
    ]


def _echecs(decisions: list[dict]) -> list[str]:
    """Le `failure_deliver` de chaque routine d'A2 et des deux relais."""
    return [
        d["failure_deliver"]
        if d["decision"] == "ajouter"
        else d["changements"]["failure_deliver"]
        for d in decisions
    ]


# ---------------------------------------------------------------- A2-9, les clés alertes.*


def test_r39_alertes__discord(routines, tmp_path):
    """A2-9, `alertes.discord` : à [N1, N2], une alerte N2 sort sur la sortie de la Vigie ; à
    [N1], avec `alertes.briefing: [N2, N3, N4]`, elle n'y sort pas et paraît au briefing suivant."""
    un = Scene(tmp_path / "un")
    reglages = un.avec({"alertes": {"discord": ["N1", "N2"]}})
    _alerte(routines, un.etat, "N2", "repere-n2-discord")
    assert "repere-n2-discord" in routines.vigie(reglages, un.etat)

    deux = Scene(tmp_path / "deux")
    reglages = deux.avec(
        {"alertes": {"discord": ["N1"], "briefing": ["N2", "N3", "N4"]}}
    )
    _alerte(routines, deux.etat, "N2", "repere-n2-discord")
    assert "repere-n2-discord" not in routines.vigie(reglages, deux.etat)
    assert "repere-n2-discord" in routines.briefing(reglages, deux.etat, "matin")


def test_r39_alertes__briefing(routines, tmp_path):
    """A2-9, `alertes.briefing` : à [N3, N4], une alerte N4 paraît au briefing ; à [N3], avec
    `alertes.registre: [N4, N5]`, elle n'y paraît pas et seule sa ligne de flux reste."""
    un = Scene(tmp_path / "un")
    reglages = un.avec({"alertes": {"briefing": ["N3", "N4"]}})
    _alerte(routines, un.etat, "N4", "repere-n4-briefing", "t_brief")
    routines.vigie(reglages, un.etat)
    assert "repere-n4-briefing" in routines.briefing(reglages, un.etat, "soir")

    deux = Scene(tmp_path / "deux")
    reglages = deux.avec({"alertes": {"briefing": ["N3"], "registre": ["N4", "N5"]}})
    _alerte(routines, deux.etat, "N4", "repere-n4-briefing", "t_brief")
    assert "repere-n4-briefing" not in routines.vigie(reglages, deux.etat)
    assert "repere-n4-briefing" not in routines.briefing(reglages, deux.etat, "soir")
    lignes = alertes_du_flux(deux.flux)
    assert [(x["statut"], x.get("carte")) for x in lignes] == [("N4", "t_brief")]


def test_r39_alertes__registre(routines, tmp_path):
    """A2-9, `alertes.registre` : à [N5], le réglage est accepté et une alerte N5 n'a que sa
    ligne de flux ; à [N4, N5], les deux autres listes de l'exemple gardées, le réglage est
    refusé et le motif nomme N4."""
    un = Scene(tmp_path / "un")
    reglages = un.avec({"alertes": {"registre": ["N5"]}})
    _alerte(routines, un.etat, "N5", "repere-n5-registre", "t_reg")
    assert "repere-n5-registre" not in routines.vigie(reglages, un.etat)
    assert "repere-n5-registre" not in routines.briefing(reglages, un.etat, "soir")
    assert [(x["statut"], x.get("carte")) for x in alertes_du_flux(un.flux)] == [
        ("N5", "t_reg")
    ]

    deux = Scene(tmp_path / "deux")
    reglages = deux.avec({"alertes": {"registre": ["N4", "N5"]}})
    assert reglages["alertes"]["discord"] == ["N1", "N2"]
    assert reglages["alertes"]["briefing"] == ["N3", "N4"]
    _alerte(routines, deux.etat, "N5", "repere-n5-registre", "t_reg")
    with pytest.raises(ValueError, match="N4"):
        routines.vigie(reglages, deux.etat)


def test_r39_alertes__niveaux(routines, tmp_path):
    """A2-9, `alertes.niveaux` : avec `briefings.moments: [matin, midi, soir]`, une alerte N4
    posée entre le briefing du matin et celui de midi : à `N4.delai: briefing_matin_ou_soir`,
    elle paraît au briefing du soir et pas à midi ; à `N4.delai: prochain_briefing`, à midi."""

    def jouer(scene: Scene, delai: str) -> tuple[str, str]:
        reglages = scene.avec(
            config.fusionner(
                TROIS_MOMENTS, {"alertes": {"niveaux": {"N4": {"delai": delai}}}}
            )
        )
        routines.briefing(reglages, scene.etat, "matin")
        _alerte(routines, scene.etat, "N4", "repere-n4-niveaux")
        routines.vigie(reglages, scene.etat)
        midi = routines.briefing(reglages, scene.etat, "midi")
        soir = routines.briefing(reglages, scene.etat, "soir")
        return midi, soir

    midi, soir = jouer(Scene(tmp_path / "un"), "briefing_matin_ou_soir")
    assert "repere-n4-niveaux" not in midi
    assert "repere-n4-niveaux" in soir
    midi, soir = jouer(Scene(tmp_path / "deux"), "prochain_briefing")
    assert "repere-n4-niveaux" in midi
    assert "repere-n4-niveaux" not in soir


def test_r39_alertes__seuil_incident(routines, tmp_path):
    """A2-9, `alertes.seuil_incident` : cinq alertes N1 ou N2 depuis le dernier briefing : à
    null, aucun incident ; à 3, une alerte « incident d'alertes », N1, une seule fois jusqu'au
    briefing suivant."""

    def jouer(scene: Scene, seuil: int | None) -> tuple[str, str]:
        reglages = scene.avec({"alertes": {"seuil_incident": seuil}})
        routines.briefing(reglages, scene.etat, "matin")
        for niveau, lettre in zip(["N1", "N2", "N1", "N2", "N1"], "abcde", strict=True):
            _alerte(routines, scene.etat, niveau, f"repere-rafale-{lettre}")
        premiere = routines.vigie(reglages, scene.etat)
        _alerte(routines, scene.etat, "N1", "repere-rafale-suite")
        seconde = routines.vigie(reglages, scene.etat)
        return premiere.lower(), seconde.lower()

    premiere, seconde = jouer(Scene(tmp_path / "un"), None)
    assert "incident" not in premiere and "incident" not in seconde
    premiere, seconde = jouer(Scene(tmp_path / "deux"), 3)
    assert "incident" in premiere
    assert "incident" not in seconde, (
        "l'incident sort une seule fois jusqu'au briefing suivant"
    )


# ---------------------------------------------------------------- A2-10, canaux.* et briefings.*


def test_r39_canaux__urgent(routines, scene):
    """A2-10, `canaux.urgent` : à discord, le `deliver` de la Vigie et le `failure_deliver` de
    chaque routine d'A2 et des deux relais valent discord ; à desktop, bot-chat."""
    for canal, cible in (("discord", "discord"), ("desktop", "bot-chat")):
        decisions = decisions_de(
            routines.rendre(scene.avec({"canaux": {"urgent": canal}}))
        )
        assert ajout_nomme(decisions, "amadeus-vigie")["deliver"] == cible
        echecs = _echecs(decisions)
        assert len(echecs) == 6 and set(echecs) == {cible}, (canal, echecs)


def test_r39_canaux__quotidien(routines, scene):
    """A2-10, `canaux.quotidien` : à desktop, le `deliver` de chaque briefing vaut bot-chat ; à
    discord, discord."""
    for canal, cible in (("desktop", "bot-chat"), ("discord", "discord")):
        briefings = _briefings(
            decisions_de(routines.rendre(scene.avec({"canaux": {"quotidien": canal}})))
        )
        assert len(briefings) == 2
        assert {d["deliver"] for d in briefings} == {cible}, canal


def test_r39_canaux__bots_discord(routines, scene):
    """A2-10, `canaux.bots_discord` : à 1, avec `canaux.urgent: discord`, le rendu est accepté ;
    à 0, il est refusé et le motif nomme `canaux.bots_discord`."""
    assert routines.rendre(
        scene.avec({"canaux": {"urgent": "discord", "bots_discord": 1}})
    )
    with _refus("canaux.bots_discord"):
        routines.rendre(
            scene.avec({"canaux": {"urgent": "discord", "bots_discord": 0}})
        )


def test_r39_canaux__telegram(routines, scene):
    """A2-10, `canaux.telegram` : avec `canaux.urgent: telegram`, à false le rendu est refusé et
    le motif nomme `canaux.telegram` ; à true, la Vigie a `deliver: telegram`."""
    with _refus("canaux.telegram"):
        routines.rendre(
            scene.avec({"canaux": {"urgent": "telegram", "telegram": False}})
        )
    decisions = decisions_de(
        routines.rendre(
            scene.avec({"canaux": {"urgent": "telegram", "telegram": True}})
        )
    )
    assert ajout_nomme(decisions, "amadeus-vigie")["deliver"] == "telegram"


def test_a2_10_un_canal_hors_des_trois_est_refuse(routines, scene):
    """A2-10 : tout autre canal que desktop, discord et telegram est refusé, la clé nommée."""
    with _refus("canaux.quotidien"):
        routines.rendre(scene.avec({"canaux": {"quotidien": "pigeon"}}))
    with _refus("canaux.urgent"):
        routines.rendre(scene.avec({"canaux": {"urgent": "pigeon"}}))


def test_r39_briefings__moments(routines, scene):
    """A2-10, `briefings.moments` : à [matin, soir], deux routines de briefing ; à [matin], une."""
    deux = scene.avec(
        {"briefings": {"moments": ["matin", "soir"], "heures": ["08:30", "21:30"]}}
    )
    une = scene.avec({"briefings": {"moments": ["matin"], "heures": ["08:30"]}})
    assert len(_briefings(decisions_de(routines.rendre(deux)))) == 2
    briefings = _briefings(decisions_de(routines.rendre(une)))
    assert [d["nom"] for d in briefings] == ["amadeus-briefing-matin"]


def test_r39_briefings__heures(routines, scene):
    """A2-10, `briefings.heures` : à ["08:30", "21:30"], les `schedule` valent `30 8 * * *` et
    `30 21 * * *` ; à ["09:00", "20:00"], `0 9 * * *` et `0 20 * * *`. À null, ou avec un compte
    différent de celui de `briefings.moments`, le rendu est refusé et le motif nomme la clé."""
    for heures, attendus in (
        (["08:30", "21:30"], ("30 8 * * *", "30 21 * * *")),
        (["09:00", "20:00"], ("0 9 * * *", "0 20 * * *")),
    ):
        decisions = decisions_de(
            routines.rendre(scene.avec({"briefings": {"heures": heures}}))
        )
        assert (
            ajout_nomme(decisions, "amadeus-briefing-matin")["schedule"] == attendus[0]
        )
        assert (
            ajout_nomme(decisions, "amadeus-briefing-soir")["schedule"] == attendus[1]
        )
    for heures in (None, ["08:30"]):
        with _refus("briefings.heures"):
            routines.rendre(scene.avec({"briefings": {"heures": heures}}))


# ---------------------------------------------------------------- A2-11


def test_r39_suivi__intervalle(routines, scene):
    """A2-11, `suivi.intervalle` : la cadence d'`amadeus-suivi` et d'`amadeus-vigie`. À 5min, le
    `schedule` vaut `every 5m` ; à 2h, `every 2h`."""
    for intervalle, attendu in (("5min", "every 5m"), ("2h", "every 2h")):
        decisions = decisions_de(
            routines.rendre(scene.avec({"suivi": {"intervalle": intervalle}}))
        )
        assert ajout_nomme(decisions, "amadeus-suivi")["schedule"] == attendu
        assert ajout_nomme(decisions, "amadeus-vigie")["schedule"] == attendu


def test_a2_11_suivi_intervalle_en_jours_et_les_refus(routines, scene):
    """A2-11 : 1j donne `every 1d` ; à null, sous une minute, ou dans une unité autre que min, h
    ou j, le rendu est refusé et le motif nomme `suivi.intervalle`."""
    decisions = decisions_de(
        routines.rendre(scene.avec({"suivi": {"intervalle": "1j"}}))
    )
    assert ajout_nomme(decisions, "amadeus-suivi")["schedule"] == "every 1d"
    for intervalle in (None, "30s", "0min", "1sem"):
        with _refus("suivi.intervalle"):
            routines.rendre(scene.avec({"suivi": {"intervalle": intervalle}}))


def _scene_delai(racine: Path) -> Scene:
    """Une carte née au jour 0 (midi, UTC), dont la fiche de classement figée porte l'échéance du
    jour 6, nommée par les métadonnées d'un run de la carte ; et une carte sans fiche."""
    scene = Scene(racine)
    t = scene.tableau()
    t.carte("t_delai", statut="review", abonnee=True, cree_a=T0)
    fiche = racine / "classement.md"
    shutil.copyfile(DONNEES / "classement.md", fiche)
    run = t.run(
        "t_delai",
        statut="review",
        issue="review_requested",
        debut=T0 + 600,
        fin=T0 + 3600,
        metadata={"patron": {"sortie": str(fiche)}},
    )
    t.evenement("t_delai", "review_requested", {}, a=T0 + 3600, run=run)
    t.carte("t_sans_fiche", statut="review", abonnee=True, cree_a=T0)
    t.evenement("t_sans_fiche", "review_requested", {}, a=T0 + 3600)
    return scene


def test_r39_tolerances__ecart_delai_exception(routines, tmp_path):
    """A2-11, `tolerances.ecart_delai_exception` : une carte créée au jour 0, d'échéance au jour
    6, vue au jour 10 : à 0.5, « fiche d'exception de délai », N3, une seule fois (10 dépasse
    9) ; à 1.0, rien (10 reste sous 12). Une carte sans fiche connue ne donne rien."""
    vu = T0 + 10 * JOUR
    un = _scene_delai(tmp_path / "un")
    reglages = un.avec({"tolerances": {"ecart_delai_exception": 0.5}})
    routines.suivre(reglages, un.etat, maintenant=vu)
    routines.suivre(reglages, un.etat, maintenant=vu + 3600)
    assert niveaux_de(routines, un.etat, "t_delai") == ["N3"]
    assert niveaux_de(routines, un.etat, "t_sans_fiche") == []

    deux = _scene_delai(tmp_path / "deux")
    reglages = deux.avec({"tolerances": {"ecart_delai_exception": 1.0}})
    routines.suivre(reglages, deux.etat, maintenant=vu)
    assert niveaux_de(routines, deux.etat, "t_delai") == []
    assert niveaux_de(routines, deux.etat, "t_sans_fiche") == []


# ---------------------------------------------------------------- A2-12, les clés enlisement.*


def _blocages(t, carte: str, nombre: int) -> None:
    for i in range(nombre):
        t.evenement(
            carte, "blocked", {"reason": "x", "kind": "needs_input", "recurrences": i}
        )
        if i < nombre - 1:
            t.evenement(carte, "unblocked", None)


def _corrections(t, carte: str, nombre: int) -> None:
    for _ in range(nombre):
        t.evenement(carte, "review_requested", {})
        t.evenement(carte, "changes_requested", {"reviewer": "controleur"})


def _enlisement(
    routines, racine: Path, dessus: dict, *, blocages=0, corrections=0, board="default"
):
    """Une carte abonnée du board dit, avec ses blocages et ses corrections ratées ; rend les
    niveaux des signaux de la carte après un passage du suivi."""
    scene = Scene(racine)
    t = scene.tableau(board)
    t.carte("t_enlisee", statut="running", abonnee=True)
    _blocages(t, "t_enlisee", blocages)
    _corrections(t, "t_enlisee", corrections)
    reglages = scene.avec(config.fusionner(HAUTS, dessus))
    routines.suivre(reglages, scene.etat)
    return niveaux_de(routines, scene.etat, "t_enlisee")


def test_r39_enlisement__repetitions(routines, tmp_path):
    """A2-12, `enlisement.repetitions` : avec trois blocages, à 3 le signal « redirection », N3 ;
    à 5, rien."""
    trois = {"enlisement": {"repetitions": 3}}
    cinq = {"enlisement": {"repetitions": 5}}
    assert _enlisement(routines, tmp_path / "un", trois, blocages=3) == ["N3"]
    assert _enlisement(routines, tmp_path / "deux", cinq, blocages=3) == []


def test_a2_12_au_dela_du_seuil_de_repetitions_l_arret_n2(routines, tmp_path):
    """A2-12 : au-delà du seuil de `enlisement.repetitions`, « arrêt », N2 ([source privée])."""
    niveaux = _enlisement(
        routines, tmp_path / "un", {"enlisement": {"repetitions": 3}}, blocages=4
    )
    assert "N2" in niveaux


def test_a2_12_chaque_signal_sort_une_seule_fois_par_carte(routines, tmp_path):
    """A2-12 : un second passage ne redonne pas le signal d'enlisement de la carte."""
    scene = Scene(tmp_path / "un")
    t = scene.tableau()
    t.carte("t_enlisee", statut="running", abonnee=True)
    _blocages(t, "t_enlisee", 3)
    reglages = scene.avec(config.fusionner(HAUTS, {"enlisement": {"repetitions": 3}}))
    routines.suivre(reglages, scene.etat)
    routines.suivre(reglages, scene.etat)
    assert niveaux_de(routines, scene.etat, "t_enlisee") == ["N3"]


def test_r39_enlisement__echecs_avant_releve(routines, tmp_path):
    """A2-12, `enlisement.echecs_avant_releve` : avec deux corrections ratées (événements
    `changes_requested`), à 2 le signal « relève par un exécutant neuf », N3 ; à 4, rien."""
    deux = {"enlisement": {"echecs_avant_releve": 2}}
    quatre = {"enlisement": {"echecs_avant_releve": 4}}
    assert _enlisement(routines, tmp_path / "un", deux, corrections=2) == ["N3"]
    assert _enlisement(routines, tmp_path / "deux", quatre, corrections=2) == []


def test_r39_enlisement__corrections_avant_reconception(routines, tmp_path):
    """A2-12, `enlisement.corrections_avant_reconception` : avec trois corrections ratées, à 3
    le signal « reconception », N2 ; à 5, rien."""
    trois = {"enlisement": {"corrections_avant_reconception": 3}}
    cinq = {"enlisement": {"corrections_avant_reconception": 5}}
    assert _enlisement(routines, tmp_path / "un", trois, corrections=3) == ["N2"]
    assert _enlisement(routines, tmp_path / "deux", cinq, corrections=3) == []


def _scene_refus(racine: Path) -> Scene:
    """Trois cartes abonnées et le flux figé de leurs appels d'outil (`type: outil`,
    `statut: bloque` pour un refus, `ok` pour un appel accepté)."""
    scene = Scene(racine)
    t = scene.tableau()
    for carte in ("t_refus_suite", "t_refus_coupes", "t_refus_total"):
        t.carte(carte, statut="running", abonnee=True)
    scene.flux.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DONNEES / "flux_refus.jsonl", scene.flux / "2026-11-10.jsonl")
    return scene


def _refus_de(routines, racine: Path, refus: dict) -> dict[str, list[str]]:
    scene = _scene_refus(racine)
    reglages = scene.avec(config.fusionner(HAUTS, {"enlisement": {"refus": refus}}))
    routines.suivre(reglages, scene.etat)
    return {
        c: niveaux_de(routines, scene.etat, c)
        for c in ("t_refus_suite", "t_refus_coupes", "t_refus_total")
    }


def test_r39_enlisement__refus(routines, tmp_path):
    """A2-12, `enlisement.refus` : avec trois refus de suite, sans appel accepté entre eux, à
    {consecutifs: 3, total: 20} le signal « escalade », N2 ; à {consecutifs: 5, total: 20}, rien."""
    assert _refus_de(routines, tmp_path / "un", {"consecutifs": 3, "total": 20})[
        "t_refus_suite"
    ] == ["N2"]
    assert (
        _refus_de(routines, tmp_path / "deux", {"consecutifs": 5, "total": 20})[
            "t_refus_suite"
        ]
        == []
    )


def test_a2_12_des_refus_coupes_par_un_appel_accepte_ne_sont_pas_de_suite(
    routines, tmp_path
):
    """A2-12 : trois refus dont deux seulement de suite ne font pas trois refus consécutifs ; le
    total compte tous les refus de la carte."""
    niveaux = _refus_de(routines, tmp_path / "un", {"consecutifs": 3, "total": 20})
    assert niveaux["t_refus_coupes"] == []
    assert niveaux["t_refus_total"] == []
    niveaux = _refus_de(routines, tmp_path / "deux", {"consecutifs": 10, "total": 3})
    assert niveaux["t_refus_total"] == ["N2"]


def test_r39_enlisement__pilote(routines, tmp_path):
    """A2-12, `enlisement.pilote` : sur une carte du board `boards.campagne`, ces seuils
    remplacent ceux du dessus. Avec deux corrections ratées, à {gestes: 3, corrections_ratees: 2}
    le signal « arrêt et fiche d'exception », N2 ; à {gestes: 3, corrections_ratees: 3}, rien."""
    bas = {
        "boards": {"production": ["default"], "campagne": "chantier"},
        "enlisement": {
            "repetitions": 1,
            "echecs_avant_releve": 1,
            "corrections_avant_reconception": 1,
        },
    }
    un = config.fusionner(
        bas, {"enlisement": {"pilote": {"gestes": 3, "corrections_ratees": 2}}}
    )
    deux = config.fusionner(
        bas, {"enlisement": {"pilote": {"gestes": 3, "corrections_ratees": 3}}}
    )
    assert _enlisement(
        routines, tmp_path / "un", un, corrections=2, board="chantier"
    ) == ["N2"]
    assert (
        _enlisement(routines, tmp_path / "deux", deux, corrections=2, board="chantier")
        == []
    )


def test_a2_12_les_gestes_du_pilote_donnent_changer_d_approche_n3(routines, tmp_path):
    """A2-12 : sur le board de campagne, `enlisement.pilote.gestes` blocages donnent « changer
    d'approche », N3, et les seuils du dessus ne jouent pas."""
    dessus = {
        "boards": {"production": ["default"], "campagne": "chantier"},
        "enlisement": {
            "repetitions": 1,
            "pilote": {"gestes": 3, "corrections_ratees": 50},
        },
    }
    assert _enlisement(
        routines, tmp_path / "un", dessus, blocages=3, board="chantier"
    ) == ["N3"]


# ---------------------------------------------------------------- la règle commune d'A2-9 à A2-12


def _chaines(arbre: ast.AST) -> set[str]:
    """Les chaînes littérales du code, docstrings exclues."""
    docstrings: set[int] = set()
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if (
            isinstance(
                noeud, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and corps
        ):
            premier = corps[0]
            if isinstance(premier, ast.Expr) and isinstance(
                premier.value, ast.Constant
            ):
                docstrings.add(id(premier.value))
    return {
        n.value
        for n in ast.walk(arbre)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docstrings
    }


def test_a2_9_a_12_chaque_cle_se_lit_en_litteral_dans_le_module():
    """Règle commune d'A2-9 à A2-12 : chaque clé de `cles_R39` se lit par son nom pointé entier,
    en littéral, dans `src/empire_harnais/routines/` (docstrings exclues)."""
    fichiers = sorted(MODULE.rglob("*.py"))
    assert fichiers, f"aucun module sous {MODULE}"
    litteraux: set[str] = set()
    for fichier in fichiers:
        litteraux |= _chaines(ast.parse(fichier.read_text(encoding="utf-8")))
    manquantes = [c for c in CLES_R39 if c not in litteraux]
    assert not manquantes, f"clés non lues en littéral : {manquantes}"


def test_a2_9_a_12_chaque_cle_a_son_essai_a_deux_valeurs():
    """Règle 5 : un test `test_r39_<racine>__<cle>` par clé de `cles_R39`, ici."""
    noms = {n for n in globals() if n.startswith("test_r39_")}
    attendus = {"test_r39_" + c.replace(".", "__", 1) for c in CLES_R39}
    assert noms == attendus
