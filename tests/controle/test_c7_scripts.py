"""C7-14 à C7-19 · La recherche de R19 : aucun script n'écrit directement à un bot.

Tests d'acceptation de l'auteur neuf, écrits avant le code (`[source privée]`).
La crontab ne se lit pas par un agent : la recherche part du relevé du Monarque, ici un fichier
bâti sous `tmp_path`. Seul `watchdog.sh` peut écrire, et seulement par `hermes send`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from .test_c7_montage import (
    SH_WATCHDOG_CURL,
    SH_WATCHDOG_SEND,
    arbre_recherche,
    ecrire,
    ecrire_config,
    ecrire_yaml,
    faux_secret,
    instantane,
    lancer_json,
    lancer_texte,
    par_chemin,
    sans_processus,  # noqa: F401  (la fixture de C7-21)
    voies,
)


def _chercher(capsys, tmp_path: Path, arbre: dict, *extra: str):
    cfg = ecrire_config(tmp_path, arbre["hermes"])
    return lancer_json(
        capsys, "scripts", "--config", str(cfg), "--crontab", str(arbre["crontab"]),
        "--racine", str(arbre["tetris"]), *extra,
    )  # fmt: skip


def test_c7_14_ce_qui_est_lu(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)
    hermes = arbre["hermes"]

    _, rapport = _chercher(capsys, tmp_path, arbre)

    assert rapport["resume"]["fichiers_lus"] == len(arbre["lus"])
    fichiers = par_chemin(rapport)
    chemins = set(fichiers)
    jamais = [
        hermes / "scripts" / ".brouillon.sh",
        hermes / "scripts" / "__pycache__" / "vieux.py",
        hermes / "profiles" / "poste" / "skills" / ".archive" / "vieille" / "SKILL.md",
        hermes / "profiles" / "poste" / "skills" / ".hub" / "quarantaine" / "SKILL.md",
        hermes / "profiles" / "logs" / "scripts" / "trace.sh",
        arbre["tetris"] / ".venv" / "lib" / "client.py",
        arbre["tetris"] / "venv-nlp" / "lib" / "client.py",
        arbre["tetris"] / "node_modules" / "x" / "index.js",
    ]
    assert not chemins & {str(p) for p in jamais}
    boite_imap = fichiers[str(hermes / "profiles" / "poste" / "skills" / "email" / "courriel-imap"
                         / "SKILL.md")]  # fmt: skip
    assert (boite_imap["origine"], boite_imap["profil"]) == ("skills", "poste")
    ref = fichiers[str(hermes / "scripts" / "mail_digest_ref.py")]
    assert (ref["origine"], ref["profil"]) == ("scripts", "default")
    gate = fichiers[
        str(hermes / "profiles" / "chasseur" / "scripts" / "veille_gate.sh")
    ]
    assert (gate["origine"], gate["profil"]) == ("scripts", "chasseur")
    mail_watch = fichiers[str(arbre["mail_watch"])]
    assert (mail_watch["origine"], mail_watch["profil"]) == ("crontab", None)
    routeur = fichiers[str(arbre["tetris"] / "ingestion" / "router.py")]
    assert (routeur["origine"], routeur["profil"]) == ("racine", None)
    assert str(hermes / "scripts" / "propre.py") not in chemins
    assert [f["chemin"] for f in rapport["fichiers"]] == sorted(chemins)


def test_c7_15_les_voies_d_ecriture(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)
    hermes = arbre["hermes"]

    _, rapport = _chercher(capsys, tmp_path, arbre)

    fichiers = par_chemin(rapport)

    def ecritures(chemin: Path) -> set[str]:
        return voies(fichiers[str(chemin)]["ecritures"])

    assert ecritures(arbre["mail_watch"]) == {"hermes_chat", "hermes_send"}
    assert ecritures(arbre["digest"]) == {"hermes_chat"}
    assert ecritures(hermes / "scripts" / "mail_digest_ref.py") == {"hermes_chat"}
    assert ecritures(arbre["gardien"]) == {"api_discord"}
    assert ecritures(hermes / "profiles" / "chasseur" / "scripts" / "alerte.sh") == {
        "api_telegram"
    }
    assert ecritures(hermes / "scripts" / "relais" / "deliver-repair.py") == {
        "relais_bot"
    }
    assert ecritures(arbre["tetris"] / "ingestion" / "router.py") == {"api_discord"}
    boite_imap = (
        hermes / "profiles" / "poste" / "skills" / "email" / "courriel-imap" / "SKILL.md"
    )
    assert ecritures(boite_imap) == {"hermes_chat"}
    for chemin in (arbre["mail_watch"], arbre["digest"], boite_imap):
        assert fichiers[str(chemin)]["statut"] == "direct"
    for ecriture in fichiers[str(arbre["mail_watch"])]["ecritures"]:
        assert set(ecriture) >= {"voie", "motif"}
        assert "hermes" in ecriture["motif"]


def test_c7_15_une_citation_n_est_pas_une_ecriture(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    doc = par_chemin(rapport)[str(arbre["hermes"] / "scripts" / "doc.py")]
    assert doc["ecritures"] == []
    assert voies(doc["citations"]) == {"hermes_chat"}
    assert doc["statut"] == "conforme"


def test_c7_15_send_list_n_ecrit_pas(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    liste = str(arbre["hermes"] / "scripts" / "liste.sh")
    fichier = par_chemin(rapport).get(liste)
    assert fichier is None or fichier["ecritures"] == []


def test_c7_15_le_branchement_carte(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    carte = par_chemin(rapport)[
        str(arbre["hermes"] / "scripts" / "orion-watcher.py")
    ]
    assert voies(carte["branchements"]) == {"carte"}
    assert carte["ecritures"] == []
    assert carte["statut"] == "conforme"


@pytest.mark.parametrize(
    ("texte", "statut", "voie"),
    [
        (SH_WATCHDOG_SEND, "exception", "hermes_send"),
        (SH_WATCHDOG_CURL, "direct", "api_discord"),
    ],
    ids=["par-hermes-send", "par-curl-vers-discord"],
)
def test_c7_16_l_exception_du_gardien(tmp_path, capsys, texte, statut, voie):
    arbre = arbre_recherche(tmp_path, watchdog=texte)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    gardien = par_chemin(rapport)[str(arbre["gardien"])]
    assert voies(gardien["ecritures"]) == {voie}
    assert gardien["statut"] == statut


def test_c7_16_un_autre_script_qui_envoie_reste_direct(tmp_path, capsys):
    """`hermes send` n'est excepté que dans `watchdog.sh` : ailleurs, même seul, il reste
    direct."""
    arbre = arbre_recherche(tmp_path)
    annonce = ecrire(arbre["hermes"] / "scripts" / "annonce.sh", SH_WATCHDOG_SEND)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    fichier = par_chemin(rapport)[str(annonce)]
    assert voies(fichier["ecritures"]) == {"hermes_send"}
    assert fichier["statut"] == "direct"
    assert par_chemin(rapport)[str(arbre["mail_watch"])]["statut"] == "direct"


def test_c7_17_le_releve_de_la_crontab(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)

    _, rapport = _chercher(capsys, tmp_path, arbre)

    assert rapport["crontab"] == [
        {"ligne": 2, "etat": "actif", "nom": "watchdog.sh", "scripts": [str(arbre["gardien"])]},
        {"ligne": 3, "etat": "actif", "nom": "mail_watch.py",
         "scripts": [str(arbre["mail_watch"])]},
        {"ligne": 4, "etat": "actif", "nom": "empire_digest.py",
         "scripts": [str(arbre["digest"])]},
        {"ligne": 5, "etat": "commente", "nom": "disparu.py",
         "scripts": [str(arbre["disparu"])]},
    ]  # fmt: skip
    fichiers = par_chemin(rapport)
    assert fichiers[str(arbre["mail_watch"])]["declencheurs"] == [
        {"type": "crontab", "ligne": 3, "etat": "actif"}
    ]
    assert str(arbre["disparu"]) in rapport["introuvables"]


def test_c7_17_les_routines(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)
    hermes = arbre["hermes"]

    _, rapport = _chercher(capsys, tmp_path, arbre)

    gate = par_chemin(rapport)[str(hermes / "profiles" / "chasseur" / "scripts"
                                   / "veille_gate.sh")]  # fmt: skip
    assert gate["declencheurs"] == [
        {
            "type": "routine",
            "profil": "chasseur",
            "routine": "5585eb74d3fa",
            "etat": "actif",
        }
    ]
    assert gate["ecritures"] == []
    assert gate["statut"] == "conforme"
    assert str(arbre["absent"]) in rapport["introuvables"]


def test_c7_18_les_explications(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)
    hermes = arbre["hermes"]
    explications = ecrire_yaml(
        tmp_path / "explications.yaml",
        {
            "explications": [
                {"chemin": "*/skills/autonomous-ai-agents/hermes-agent/*",
                 "raison": "la doc de la ligne de commande de Hermes, pas une consigne"},
                {"chemin": "*/Officine/messager/mail_watch.py", "voie": "hermes_send",
                 "raison": "l'alerte d'abandon, rebranchée à la relève de la Poste"},
            ]
        },
    )  # fmt: skip

    code, rapport = _chercher(
        capsys, tmp_path, arbre, "--explications", str(explications)
    )

    fichiers = par_chemin(rapport)
    doc = fichiers[str(hermes / "skills" / "autonomous-ai-agents" / "hermes-agent"
                       / "SKILL.md")]  # fmt: skip
    assert doc["statut"] == "explique"
    assert all(e["explique"] is True for e in doc["ecritures"])
    assert doc["ecritures"][0]["raison"].startswith("la doc de la ligne de commande")
    mail_watch = fichiers[str(arbre["mail_watch"])]
    assert mail_watch["statut"] == "direct"
    par_voie = {e["voie"]: e for e in mail_watch["ecritures"]}
    assert par_voie["hermes_send"]["explique"] is True
    assert not par_voie["hermes_chat"].get("explique", False)
    assert rapport["resume"]["expliques"] == 1
    assert code == 1


@pytest.mark.parametrize(
    "entree",
    [{"chemin": "*/watchdog.sh"}, {"raison": "sans motif de chemin"}],
    ids=["sans-raison", "sans-chemin"],
)
def test_c7_18_une_explication_mal_formee_rend_2(tmp_path, capsys, entree):
    arbre = arbre_recherche(tmp_path)
    explications = ecrire_yaml(
        tmp_path / "explications.yaml", {"explications": [entree]}
    )
    cfg = ecrire_config(tmp_path, arbre["hermes"])

    code, _, erreur = lancer_texte(
        capsys, "scripts", "--config", str(cfg), "--explications", str(explications)
    )

    assert code == 2
    assert erreur.strip()


def test_c7_19_les_codes_et_le_resume(tmp_path, capsys):
    arbre = arbre_recherche(tmp_path)

    code, rapport = _chercher(capsys, tmp_path, arbre)

    statuts = [f["statut"] for f in rapport["fichiers"]]
    assert rapport["resume"]["directs"] == statuts.count("direct")
    assert rapport["resume"]["exceptions"] == statuts.count("exception")
    assert rapport["resume"]["expliques"] == statuts.count("explique")
    assert code == 1

    propre = tmp_path / "propre"
    hermes = propre / "hermes"
    ecrire_yaml(hermes / "config.yaml", {"model": {"default": "modele-essai"}})
    ecrire(hermes / "scripts" / "carte.py",
           (arbre["hermes"] / "scripts" / "orion-watcher.py").read_text(encoding="utf-8"))  # fmt: skip
    gardien = ecrire(propre / "externe" / "watchdog.sh", SH_WATCHDOG_SEND)
    crontab = ecrire(propre / "crontab.txt", f"*/5 * * * * {gardien}\n")
    cfg = ecrire_config(propre, hermes)

    code_propre, rapport_propre = lancer_json(
        capsys, "scripts", "--config", str(cfg), "--crontab", str(crontab)
    )

    assert {f["statut"] for f in rapport_propre["fichiers"]} == {
        "conforme",
        "exception",
    }
    assert rapport_propre["resume"]["directs"] == 0
    assert code_propre == 0


@pytest.mark.parametrize("option", ["--crontab", "--racine", "--explications"])
def test_c7_19_un_fichier_introuvable_rend_2(tmp_path, capsys, option):
    arbre = arbre_recherche(tmp_path)
    cfg = ecrire_config(tmp_path, arbre["hermes"])
    absent = tmp_path / "absent" / "fichier"

    code, _, erreur = lancer_texte(
        capsys, "scripts", "--config", str(cfg), option, str(absent)
    )

    assert code == 2
    assert str(absent) in erreur


def test_c7_21_rien_ne_fuit_ni_ne_change(tmp_path, capsys, sans_processus):
    """Le faux secret est dans une ligne de la crontab et dans le motif d'un script."""
    arbre = arbre_recherche(tmp_path)
    secret = faux_secret()
    ecrire(
        arbre["hermes"] / "scripts" / "jeton.sh",
        f"#!/bin/sh\nhermes --token {secret} -p poste chat -Q --query-file /tmp/q.txt\n",
    )
    cfg = ecrire_config(tmp_path, arbre["hermes"])
    avant = {cle: instantane(arbre[cle]) for cle in ("hermes", "externe", "tetris")}
    crontab_avant = arbre["crontab"].read_bytes()
    argv = ("scripts", "--config", str(cfg), "--crontab", str(arbre["crontab"]),
            "--racine", str(arbre["tetris"]))  # fmt: skip

    code_json, sortie_json, erreur_json = lancer_texte(capsys, *argv, "--json")
    code_texte, sortie, erreur = lancer_texte(capsys, *argv)

    rapport = json.loads(sortie_json)
    jeton = par_chemin(rapport)[str(arbre["hermes"] / "scripts" / "jeton.sh")]
    assert voies(jeton["ecritures"]) == {"hermes_chat"}
    assert secret not in sortie_json + erreur_json + sortie + erreur
    assert {cle: instantane(arbre[cle]) for cle in avant} == avant
    assert arbre["crontab"].read_bytes() == crontab_avant
    assert (code_json, code_texte) == (1, 1)
