"""Correction de la vague 2, part des branchements : les routines (arbitrages 12, 15, 16).

- 12 : le briefing cède au point de situation dès le cycle en huit temps, et la Vigie retient,
  sous le canal silencieux, ce que `crise.silence.router` ne laisse pas passer ;
- 15 : `empire enlisement garde-fous` lit `contexte.ecarts_compaction` ; la relance de V2-6 ne
  touche pas une carte bloquée en `needs_input` (celle de C2) ;
- 16 : la routine de suivi joue les propositions de la Maréchale et relit, une fois par
  fenêtre, le ledger du curateur de chaque profil.
Sans Hermes : les commandes passent par une doublure, les bases sont des copies d'essai.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import yaml

from empire_harnais import flux as F
from empire_harnais.routines import briefings, cli, ledger, propositions, relance
from empire_harnais.routines import contexte, veille

from .test_v2_6_montage import Doublure, lus_de, refus_porte

# ---------------------------------------------------------------- arbitrage 12


def _mode(scene, mode: str, ts: str = "2026-11-02T08:00:00Z") -> None:
    crise = Path(scene.reglages["chemins"]["empire"]) / "Crise"
    crise.mkdir(parents=True, exist_ok=True)
    ligne = {"acte": "declaration", "mode": mode, "ts": ts, "chef_cellule": "default"}
    with (crise / "registre-modes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(ligne) + "\n")


def test_12_le_briefing_cede_en_crise_et_rend_ses_alertes_apres(routines, scene):
    routines.deposer(
        scene.etat, {"niveau": "N3", "texte": "repere-attente", "source": "essai"}
    )
    routines.vigie(scene.reglages, scene.etat)
    _mode(scene, "crise")
    assert briefings.briefing(scene.reglages, scene.etat, "matin") == ""
    _mode(scene, "veille", "2026-11-03T08:00:00Z")
    texte = briefings.briefing(scene.reglages, scene.etat, "matin")
    assert "repere-attente" in texte


def test_12_deux_valeurs_du_seuil_le_briefing_suit_la_cle(routines, scene):
    """Essai à deux valeurs : `crise.seuils_outils.cycle_huit_temps` 3 puis 2, en alerte."""
    _mode(scene, "alerte")
    trois = scene.avec({"crise": {"seuils_outils": {"cycle_huit_temps": 3}}})
    deux = scene.avec({"crise": {"seuils_outils": {"cycle_huit_temps": 2}}})
    assert briefings.briefing(trois, scene.etat, "midi").startswith("Briefing du midi")
    assert briefings.briefing(deux, scene.etat, "midi") == ""


def test_12_la_vigie_retient_sous_le_silence(routines, scene):
    _mode(scene, "crise")
    for niveau, texte, sorte in (
        ("N1", "repere-passe", None),
        ("N2", "repere-coupe", None),
        ("N2", "repere-de-la-crise", "crise_point"),
    ):
        alerte = {"niveau": niveau, "texte": texte, "source": "essai"}
        if sorte:
            alerte["sorte"] = sorte
        routines.deposer(scene.etat, alerte)
    sortie = veille.vigie(scene.reglages, scene.etat)
    assert "repere-passe" in sortie
    assert "repere-coupe" not in sortie and "repere-de-la-crise" not in sortie
    _mode(scene, "veille", "2026-11-03T08:00:00Z")
    texte = briefings.briefing(scene.reglages, scene.etat, "matin")
    assert "repere-coupe" in texte and "repere-de-la-crise" in texte


def test_12_hors_crise_la_vigie_est_celle_d_a2(routines, scene):
    routines.deposer(
        scene.etat, {"niveau": "N2", "texte": "repere-n2", "source": "essai"}
    )
    assert "repere-n2" in veille.vigie(scene.reglages, scene.etat)


def test_12_un_registre_illisible_ne_retient_rien(routines, scene):
    crise = Path(scene.reglages["chemins"]["empire"]) / "Crise"
    crise.mkdir(parents=True)
    (crise / "registre-modes.jsonl").write_text("pas du json\n", encoding="utf-8")
    routines.deposer(
        scene.etat, {"niveau": "N2", "texte": "repere-n2", "source": "essai"}
    )
    assert "repere-n2" in veille.vigie(scene.reglages, scene.etat)
    assert briefings.briefing(scene.reglages, scene.etat, "soir").startswith("Briefing")


# ---------------------------------------------------------------- arbitrage 15


def _profil(scene, profil: str, contenu: dict) -> None:
    dossier = scene.hermes / "profiles" / profil
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "config.yaml").write_text(yaml.safe_dump(contenu), encoding="utf-8")


def test_15_les_ecarts_de_compaction_par_profil(scene):
    reglages = scene.avec(
        {"hermes": {"compression": {"enabled": True, "tail_mode": "lean"}}}
    )
    lus = {
        "scribe": {"compression": {"enabled": True, "tail_mode": "lean"}},
        "veilleur": {"compression": {"enabled": False}},
    }
    rendu = contexte.verifier_compaction(reglages, lus)
    assert rendu["scribe"] == []
    assert (
        "compression.enabled : autre valeur que celle d'empire.yaml (veilleur)"
        in rendu["veilleur"]
    )
    assert (
        "compression.tail_mode : absente du config.yaml du profil (veilleur)"
        in rendu["veilleur"]
    )


def test_15_deux_valeurs_sans_hermes_compression_rien_n_est_juge(scene):
    lus = {"veilleur": {}}
    assert contexte.verifier_compaction(scene.reglages, lus) == {"veilleur": []}
    posee = scene.avec({"hermes": {"compression": {"enabled": True}}})
    assert contexte.verifier_compaction(posee, lus)["veilleur"]


def test_15_la_commande_garde_fous_lit_la_compaction(
    scene, tmp_path, capsys, monkeypatch
):
    reglages = scene.avec(
        {
            "generaux": {"veilleur": {}},
            "hermes": {
                "compression": {"enabled": True, "tail_mode": "lean"},
                "tool_loop_guardrails": {"hard_stop_enabled": True},
                "agent": {"stall_guards": True},
            },
        }
    )
    monkeypatch.setattr(cli, "_reglages", lambda _chemin: reglages)
    from empire_harnais.routines import enlisement

    attendus = enlisement.garde_fous(reglages)["veilleur"]
    base: dict = {}
    for cle, valeur in attendus.items():
        noeud = base
        *tete, fin = cle.split(".")
        for part in tete:
            noeud = noeud.setdefault(part, {})
        noeud[fin] = valeur
    _profil(scene, "veilleur", base)
    capsys.readouterr()
    code = cli._garde_fous(argparse.Namespace(config=None, json=True))
    rapport = json.loads(capsys.readouterr().out)
    assert code == 1
    assert any(
        e.startswith("compression.enabled : absente") for e in rapport["veilleur"]
    )
    base["compression"] = {"enabled": True, "tail_mode": "lean"}
    _profil(scene, "veilleur", base)
    code = cli._garde_fous(argparse.Namespace(config=None, json=True))
    assert code == 0 and json.loads(capsys.readouterr().out) == {"veilleur": []}


def _bloquer(t, carte: str, nature: str | None) -> None:
    with closing(sqlite3.connect(t.chemin)) as con:
        con.execute("UPDATE tasks SET block_kind = ? WHERE id = ?", (nature, carte))
        con.commit()


def test_15_la_relance_ne_touche_pas_une_carte_en_needs_input(scene):
    t = scene.tableau()
    t.carte("t_c2", statut="blocked")
    t.carte("t_dep", statut="blocked")
    _bloquer(t, "t_c2", "needs_input")
    _bloquer(t, "t_dep", "dependency")
    refus_porte(scene, "t_c2", "P6")
    refus_porte(scene, "t_dep", "P6")
    d = Doublure()
    p = relance.agir(scene.reglages, lus_de(scene.reglages), {}, executer=d)
    assert [a.carte for a in p.actes] == ["t_dep"]
    assert all(argv[-1] == "t_dep" for argv in d.appels)


def test_15_les_natures_se_lisent_et_une_base_sans_colonne_n_en_donne_aucune(scene):
    from empire_harnais.routines.tableau import lire_board

    t = scene.tableau()
    t.carte("t_x", statut="blocked")
    _bloquer(t, "t_x", "needs_input")
    assert lire_board(scene.reglages, "default").natures == {"t_x": "needs_input"}
    with closing(sqlite3.connect(t.chemin)) as con:
        con.execute("ALTER TABLE tasks DROP COLUMN block_kind")
        con.commit()
    assert lire_board(scene.reglages, "default").natures == {}


# ---------------------------------------------------------------- arbitrage 16


def _coordination(scene, carte: str, domaine: str = "courrier") -> None:
    F.ecrire(
        {
            "ts": "2026-11-01T12:00:00+00:00",
            "type": "coordination",
            "source": "marechale",
            "profil": "default",
            "carte": carte,
            "etape": domaine,
            "statut": "main",
        },
        scene.reglages,
    )


def test_16_la_proposition_devient_sa_carte_une_fois(scene):
    _coordination(scene, "t_1")
    _coordination(scene, "t_2")
    d = Doublure()
    p = propositions.agir(scene.reglages, {}, source="amadeus_suivi", executer=d)
    (argv,) = d.appels
    assert argv[argv.index("--board") + 2] == "create"
    assert argv[argv.index("--idempotency-key") + 1] == "marechale-playbook-courrier"
    (alerte,) = p.alertes
    assert alerte["source"] == "amadeus_suivi" and alerte["niveau"] == "N4"
    encore = propositions.agir(scene.reglages, p.memoire, source="x", executer=d)
    assert len(d.appels) == 1 and not encore.alertes


def test_16_deux_valeurs_du_seuil_de_la_marechale(scene):
    """Essai à deux valeurs : `organisation.marechale_seuil` 2 puis 3, deux cartes."""
    _coordination(scene, "t_1")
    _coordination(scene, "t_2")
    trois = scene.avec({"organisation": {"marechale_seuil": 3}})
    d = Doublure()
    assert not propositions.agir(trois, {}, source="s", executer=d).actes
    assert propositions.agir(scene.reglages, {}, source="s", executer=d).actes


def _ledger(scene, profil: str | None, lignes: list[dict]) -> None:
    foyer = scene.hermes if profil is None else scene.hermes / "profiles" / profil
    (foyer / "skills").mkdir(parents=True, exist_ok=True)
    texte = "".join(json.dumps(x) + "\n" for x in lignes)
    (foyer / "skills" / ".curator_ledger.jsonl").write_text(texte, encoding="utf-8")


def test_16_le_ledger_se_copie_hors_de_hermes_puis_se_relit(scene):
    reglages = scene.avec({"generaux": {"scribe": {}}})
    retrait = {
        "id": "l1", "ts": "2026-11-05T10:00:00Z", "actor": "curator",
        "action": "archive", "skill": "x", "evidence": "secret-de-preuve",
    }  # fmt: skip
    _ledger(scene, "scribe", [retrait])
    _ledger(scene, None, [])
    maintenant = 1793966400.0  # 2026-11-06T12:00:00Z
    alertes, memoire = ledger.agir(reglages, {}, scene.etat, maintenant, source="s")
    (alerte,) = alertes
    assert "scribe" in alerte["texte"] and "1 à relire" in alerte["texte"]
    assert "secret-de-preuve" not in alerte["texte"]
    copie = scene.etat / "ledgers" / "scribe.jsonl"
    assert copie.is_file() and oct(copie.stat().st_mode & 0o777) == "0o600"
    assert memoire["dernier"] == "2026-11-06T12:00:00Z"
    encore, _ = ledger.agir(
        reglages, memoire, scene.etat, maintenant + 3600, source="s"
    )
    assert encore == []


def test_16_deux_valeurs_de_la_fenetre_du_ledger(scene):
    """Essai à deux valeurs : `organisation.ledger_fenetre` 1sem puis 1j, deux jours après."""
    _ledger(
        scene,
        "scribe",
        [{"id": "l1", "ts": "2026-11-06T10:00:00Z", "actor": "curator"}],
    )
    memoire = {"dernier": "2026-11-04T12:00:00Z"}
    maintenant = 1793966400.0  # deux jours après
    semaine = scene.avec(
        {"generaux": {"scribe": {}}, "organisation": {"ledger_fenetre": "1sem"}}
    )
    jour = scene.avec(
        {"generaux": {"scribe": {}}, "organisation": {"ledger_fenetre": "1j"}}
    )
    assert ledger.agir(semaine, memoire, scene.etat, maintenant, source="s")[0] == []
    assert ledger.agir(jour, memoire, scene.etat, maintenant, source="s")[0]


def test_16_le_suivi_qui_agit_joue_les_deux(routines, scene):
    reglages = scene.avec({"generaux": {"scribe": {}}})
    _coordination(scene, "t_1")
    _coordination(scene, "t_2")
    _ledger(
        scene, "scribe", [{"id": "l1", "ts": "2026-11-05T10:00:00Z", "action": "purge"}]
    )
    d = Doublure()
    neuves = routines.suivre(
        reglages, scene.etat, maintenant=1793966400.0, actes=True, executer=d
    )
    sortes = {a.get("sorte") for a in neuves}
    assert {propositions.SORTE, ledger.SORTE} <= sortes
    assert any(argv[argv.index("--board") + 2] == "create" for argv in d.appels)
