"""A3-4 · La routine d'échantillonnage sur default.

Sur une `kanban.db` synthétique sous `tmp_path` et un faux `hermes` (`commandes.hermes` vers un
script qui note son argv et le corps reçu). Interface du script, lancé par
`sys.executable <script>` : `--config <empire.yaml> --db <kanban.db> --board <slug>
--curseur <fichier> --historique <fichier> --consignes <dossier> --graine <entier>`, plus
`--executer` et `--verdict <fichier>`. Il rend le plan en un objet JSON sur sa sortie :
`graine`, `tirees`, `paquets` (chacun `carte`, `chemin`, `sha256`) et `commandes`.
Un verdict est un fichier JSON : `revue`, `carte`, `general`, `statut`, `constats`.
"""

from __future__ import annotations

import json
from pathlib import Path

from .aides import (
    BOARD,
    CHAMPS_AJOUT,
    MODULE,
    RACINE,
    SCRIPTS_DEFAULT,
    a_forme_de_secret,
    argv_attendu,
    carte,
    entree_de_la_routine,
    fiche,
    instantane,
    nom_de_la_grille,
    plan,
    routine_passage,
    script_de_la_routine,
)


def _cartes() -> list[dict]:
    """t1 tirée (routine, intensité 1, échantillon nul) ; t2 d'intensité 0 ; t3 pas finie ;
    t4 d'intensité 2 (porte P7)."""
    en_cours = carte("t3", routine_passage(zone_dangereuse=True))
    en_cours["status"] = "running"
    return [
        carte("t1", routine_passage(), "chasseur"),
        carte("t2", fiche("eclair_reversible"), "chasseur"),
        en_cours,
        carte("t4", fiche("livrable"), "juriste"),
    ]


# ---------------------------------------------------------------- l'entrée et le script


def test_a3_4_l_entree_ajouter_et_ses_champs():
    """A3-4 : une entrée « ajouter » sous `profils/default/routines/controle/`, qui porte
    `decision: ajouter`, `nom`, `schedule` et `script`, et aucune autre clé que les champs
    d'ajout figés au commit ea3806f ; aucune valeur de secret."""
    _, entree = entree_de_la_routine()
    assert entree["decision"] == "ajouter"
    for champ in ("nom", "schedule", "script"):
        assert isinstance(entree.get(champ), str) and entree[champ].strip(), champ
    assert set(entree) - CHAMPS_AJOUT == set()
    assert not a_forme_de_secret(json.dumps(entree, ensure_ascii=False, default=str))


def test_a3_4_le_script_est_relatif_aux_scripts_de_hermes():
    """A3-4 : `script` nomme le script du paquet, relatif à `$HERMES_HOME/scripts/`, sous
    `profils/default/scripts/controle/`."""
    _, entree = entree_de_la_routine()
    nom = entree["script"]
    assert not nom.startswith(("/", "~")) and ".." not in Path(nom).parts
    script = script_de_la_routine()
    assert script.is_file()
    assert script.resolve().is_relative_to((SCRIPTS_DEFAULT / "controle").resolve())
    assert not a_forme_de_secret(script.read_text(encoding="utf-8"))


def test_a3_4_la_base_s_ouvre_en_lecture_seule():
    """A3-4 : la `kanban.db` est ouverte en lecture seule (`mode=ro`)."""
    textes = [script_de_la_routine().read_text(encoding="utf-8")]
    textes += [f.read_text(encoding="utf-8") for f in sorted(MODULE.rglob("*.py"))]
    assert any("mode=ro" in t for t in textes)


def test_a3_4_la_doc_dit_les_commandes_la_convention_et_les_limites():
    """A3-4 : `docs/controle.md` dit les commandes, la convention `controle:` et les limites
    de la section « Hors du bac et hors du paquet »."""
    texte = (RACINE / "docs" / "controle.md").read_text(encoding="utf-8")
    for mot in ("--executer", "--verdict", "controle:", "B1"):
        assert mot in texte, mot


# ---------------------------------------------------------------- à blanc et --executer


def test_a3_4_a_blanc_rend_le_plan_et_n_ecrit_rien(banc):
    """A3-4 : à blanc par défaut, le script rend le plan (graine, cartes tirées, paquets,
    commandes) ; l'arbre de `tmp_path` est le même avant et après."""
    banc.cartes(_cartes())
    avant = instantane(banc.racine)
    sortie = plan(banc.lancer())
    assert instantane(banc.racine) == avant
    assert banc.appels() == []
    assert {"graine", "tirees", "paquets", "commandes"} <= set(sortie)
    assert sortie["graine"] == 7
    assert sortie["tirees"] == ["t1"]
    assert len(sortie["commandes"]) == 1


def test_a3_4_executer_lance_kanban_create_pour_chaque_carte_tiree(banc):
    """A3-4 : avec `--executer`, pour chaque carte tirée, l'argv de `kanban create` vers
    `profils.controleur`, avec chaque skill d'A3-11 et `--idempotency-key revue-<id>`."""
    banc.cartes(_cartes())
    base_avant = banc.base.read_bytes()
    sortie = plan(banc.lancer("--executer"))
    appels = banc.appels()
    assert len(appels) == 1
    argv_attendu(appels[0]["argv"], "t1", "controleur", [nom_de_la_grille()])
    assert sortie["tirees"] == ["t1"]
    assert banc.base.read_bytes() == base_avant


def test_a3_4_executer_consigne_le_paquet_recu_par_body_file(banc):
    """A3-4 et A3-6 : `--body-file` est le paquet consigné ; ses octets sont ceux que le faux
    `hermes` a reçus, et le plan porte leur SHA-256."""
    import hashlib

    banc.cartes(_cartes())
    sortie = plan(banc.lancer("--executer"))
    (appel,) = banc.appels()
    chemin = Path(appel["argv"][6])
    assert chemin.resolve().is_relative_to(banc.consignes.resolve())
    octets = chemin.read_bytes()
    assert octets.hex() == appel["corps_hex"]
    (paquet,) = [p for p in sortie["paquets"] if p["carte"] == "t1"]
    assert paquet["sha256"] == hashlib.sha256(octets).hexdigest()


def test_a3_4_un_second_passage_ne_tire_rien_et_ne_lance_rien(banc):
    """A3-4 : un second passage sur la même base ne tire rien de plus et ne lance aucune
    commande."""
    banc.cartes(_cartes())
    plan(banc.lancer("--executer"))
    assert len(banc.appels()) == 1
    second = plan(banc.lancer("--executer"))
    assert second["tirees"] == []
    assert len(banc.appels()) == 1


def test_a3_4_la_carte_du_controleur_ne_lui_est_jamais_confiee(banc):
    """A3-4 : une carte dont l'assigné est `profils.controleur` n'est jamais confiée à
    `profils.controleur`, et la sortie la nomme."""
    banc.cartes(
        [carte("auto_jugee", routine_passage(zone_dangereuse=True), "controleur")]
    )
    sortie = banc.lancer("--executer")
    assert sortie.returncode == 0, sortie.stderr
    assert all("revue-auto_jugee" not in a["argv"] for a in banc.appels())
    assert "auto_jugee" in sortie.stdout


def test_a3_4_le_script_ne_lit_que_cinq_colonnes(banc):
    """A3-4 : d'une carte, le script ne lit que `id`, `assignee`, `status`, `body` et
    `completed_at` : un témoin dans les autres colonnes n'entre ni au paquet ni à l'argv."""
    banc.cartes(_cartes())
    sortie = banc.lancer("--executer")
    assert sortie.returncode == 0, sortie.stderr
    (appel,) = banc.appels()
    vus = appel["corps"] + json.dumps(appel["argv"]) + sortie.stdout
    for temoin in (
        "TEMOIN-TITRE-t1",
        "TEMOIN-AUTEUR-t1",
        "TEMOIN-ESPACE-t1",
        "TEMOIN-RESUME-t1",
    ):
        assert temoin not in vus, temoin


# ---------------------------------------------------------------- le verdict


def _verdict(banc, statut: str = "ecarts") -> Path:
    chemin = banc.racine / "verdict.json"
    constats = []
    if statut == "ecarts":
        constats = [
            {
                "severite": "P1",
                "constat": "la zone dangereuse n'est pas tirée",
                "preuve": "test_echantillon.py rouge",
                "cause": "le tirage saute la zone",
            }
        ]
    verdict = {
        "revue": "revue-t1",
        "carte": "t1",
        "general": "chasseur",
        "statut": statut,
        "constats": constats,
    }
    chemin.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
    return chemin


def test_a3_4_le_verdict_ajoute_son_lot_une_seule_fois(banc):
    """A3-4 : `--verdict <fichier>` lit un verdict (A3-8) et ajoute son lot à l'historique
    (A3-2), une seule fois par carte de revue."""
    banc.cartes([])
    verdict = _verdict(banc)
    for _ in range(2):
        sortie = banc.lancer("--executer", "--verdict", str(verdict))
        assert sortie.returncode == 0, sortie.stderr
    lignes = [
        json.loads(x)
        for x in banc.historique.read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    assert len(lignes) == 1
    ligne = lignes[0]
    assert (ligne["general"], ligne["carte"], ligne["resultat"]) == (
        "chasseur",
        "t1",
        "refuse",
    )
    assert ligne["etat_avant"] == "renforce"
    assert banc.appels() == []


def test_a3_4_l_argv_vise_le_board_donne(banc):
    """A3-4 : `--board <board>` de l'argv est celui que le script reçoit."""
    banc.cartes(_cartes())
    plan(banc.lancer("--executer"))
    (appel,) = banc.appels()
    assert appel["argv"][1:3] == ["--board", BOARD]
