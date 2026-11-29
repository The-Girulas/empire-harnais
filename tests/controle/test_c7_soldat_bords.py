"""Les essais du soldat de C7 : les bords que les tests de l'auteur ne jugent pas.

Ils ne remplacent aucun test d'acceptation (`test_c7_*.py` de l'auteur, que le soldat ne
récrit pas). Chacun tient une lecture du soldat, nommée dans sa docstring.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from empire_harnais import config
from empire_harnais.controle import generaux_scripts

from .test_c7_montage import (
    SH_WATCHDOG_SEND,
    arbre_recherche,
    ecrire,
    ecrire_config,
    ecrire_flux,
    ecrire_yaml,
    faux_secret,
    iso,
    lancer_json,
    lancer_texte,
    ligne_flux,
    par_chemin,
    par_profil,
    profil,
    soul_de,
    voies,
)

SH_GARDIEN_DOUBLE = SH_WATCHDOG_SEND + (
    'curl -s "https://discord.com/api/v10/channels/$SALON/messages" -d "x"\n'
)


def _scripts(capsys, tmp_path: Path, arbre: dict, *extra: str):
    cfg = ecrire_config(tmp_path, arbre["hermes"])
    return lancer_json(
        capsys,
        "scripts",
        "--config",
        str(cfg),
        "--crontab",
        str(arbre["crontab"]),
        *extra,
    )


def test_soldat_le_motif_est_masque_avant_le_rendu(tmp_path):
    """C7-21 : le motif passe par `masquer_texte` dans la recherche même, pas seulement au
    masque final de la commande."""
    secret = faux_secret()
    fichier = ecrire(
        tmp_path / "jeton.sh", f"hermes --token {secret} -p poste chat -Q\n"
    )
    motifs = config.du_socle("secrets.motifs")

    trouve = generaux_scripts.examiner(fichier, motifs)

    (ecriture,) = trouve["ecritures"]
    assert ecriture["voie"] == "hermes_chat"
    assert secret not in ecriture["motif"]
    assert "<masqué>" in ecriture["motif"]


def test_soldat_le_gardien_a_deux_voies_reste_direct_meme_explique(tmp_path, capsys):
    """C7-16, lecture du soldat : l'exception ne vaut que si chaque écriture de `watchdog.sh`
    est `hermes_send`. Une seconde voie, même expliquée, laisse l'envoi direct."""
    arbre = arbre_recherche(tmp_path, watchdog=SH_GARDIEN_DOUBLE)
    explications = ecrire_yaml(
        tmp_path / "explications.yaml",
        {"explications": [{"chemin": "*/watchdog.sh", "voie": "api_discord",
                           "raison": "le curl, retiré à la relève"}]},
    )  # fmt: skip

    code, rapport = _scripts(
        capsys, tmp_path, arbre, "--explications", str(explications)
    )

    gardien = par_chemin(rapport)[str(arbre["gardien"])]
    assert voies(gardien["ecritures"]) == {"hermes_send", "api_discord"}
    assert gardien["statut"] == "direct"
    assert code == 1


def test_soldat_une_voie_inconnue_rend_2(tmp_path, capsys):
    """C7-18, lecture du soldat : une voie qui n'est pas une voie d'écriture ne range rien ;
    elle est refusée au lieu d'être un filtre muet."""
    arbre = arbre_recherche(tmp_path)
    explications = ecrire_yaml(
        tmp_path / "explications.yaml",
        {"explications": [{"chemin": "*", "voie": "carte", "raison": "r"}]},
    )
    cfg = ecrire_config(tmp_path, arbre["hermes"])

    code, _, erreur = lancer_texte(
        capsys, "scripts", "--config", str(cfg), "--explications", str(explications)
    )

    assert code == 2
    assert "voie inconnue" in erreur


def test_soldat_des_routines_illisibles_rendent_2(tmp_path, capsys):
    """C7-17, lecture du soldat : un `jobs.json` illisible refuse le verdict, nommé."""
    arbre = arbre_recherche(tmp_path)
    jobs = ecrire(arbre["hermes"] / "profiles" / "chasseur" / "cron" / "jobs.json", "{")
    cfg = ecrire_config(tmp_path, arbre["hermes"])

    code, _, erreur = lancer_texte(capsys, "scripts", "--config", str(cfg))

    assert code == 2
    assert str(jobs) in erreur


def test_soldat_une_ligne_sans_script_ne_recopie_rien(tmp_path, capsys):
    """C7-17 et C7-21 : une ligne sans script nomme son premier mot ; une affectation y garde
    son nom, jamais sa valeur, même hors des motifs de secrets."""
    hermes = tmp_path / "hermes"
    ecrire_yaml(hermes / "config.yaml", {"model": {"default": "modele-essai"}})
    crontab = ecrire(tmp_path / "crontab.txt", "0 * * * * CLE=valeur-claire commande\n")
    cfg = ecrire_config(tmp_path, hermes)

    code, rapport = lancer_json(
        capsys, "scripts", "--config", str(cfg), "--crontab", str(crontab)
    )

    (tir,) = rapport["crontab"]
    assert tir["nom"] == "CLE=<masqué>"
    assert "valeur-claire" not in str(rapport)
    assert code == 0


def test_soldat_l_origine_la_plus_haute_l_emporte(tmp_path, capsys):
    """C7-14 : un script de `scripts/` que nomme aussi la crontab garde l'origine `scripts`
    et reçoit le déclencheur de la crontab."""
    arbre = arbre_recherche(tmp_path)
    ref = arbre["hermes"] / "scripts" / "mail_digest_ref.py"
    crontab = ecrire(tmp_path / "releves" / "double.txt", f"*/5 * * * * {ref}\n")
    cfg = ecrire_config(tmp_path, arbre["hermes"])

    _, rapport = lancer_json(
        capsys, "scripts", "--config", str(cfg), "--crontab", str(crontab)
    )

    fichier = par_chemin(rapport)[str(ref)]
    assert (fichier["origine"], fichier["profil"]) == ("scripts", "default")
    assert fichier["declencheurs"] == [{"type": "crontab", "ligne": 1, "etat": "actif"}]


def test_soldat_les_dossiers_que_hermes_ne_lit_pas(tmp_path, capsys):
    """C7-3, lecture du soldat : les dossiers que Hermes saute en cherchant les skills
    (`agent/skill_utils.py:24-32`) ne donnent aucune skill installée."""
    hermes = tmp_path / "hermes"
    profil(
        hermes,
        "poste",
        soul_de(120, ["sauvegarde", "appui", "arme"]),
        skills=(
            (".curator_backups/sauvegarde", "sauvegarde"),
            ("empire/arme/references/appui", "appui"),
            ("empire/arme", "arme"),
        ),
    )
    cfg = ecrire_config(tmp_path, hermes)

    _, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    assert par_profil(rapport)["poste"]["skills_absentes"] == ["sauvegarde", "appui"]


def test_soldat_un_statut_inconnu_est_ignore(tmp_path, capsys):
    """C7-10 : un `message_agent` à un statut hors de la liste n'est ni parti, ni non parti,
    ni illisible."""
    flux = ecrire_flux(
        tmp_path / "flux.jsonl", [ligne_flux(0, "poste", statut="inconnu")]
    )
    cfg = ecrire_config(tmp_path)

    code, rapport = lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux)
    )

    assert (rapport["echanges"], rapport["non_partis"], rapport["illisibles"]) == (
        [],
        [],
        0,
    )
    assert code == 0


def test_soldat_le_registre_a_date_yaml(tmp_path, capsys):
    """C7-12 : un `ts` écrit en date YAML à fuseau trace ; sans fuseau, il ne trace rien."""
    flux = ecrire_flux(
        tmp_path / "flux.jsonl", [ligne_flux(0, "poste"), ligne_flux(0, "juriste")]
    )
    texte = (
        "# Les échanges\n\n## E-1 · à fuseau\n\n```yaml\nid: E-1\nprofil: poste\n"
        f"ts: {iso(60)}\n```\n\n## E-2 · sans fuseau\n\n```yaml\nid: E-2\n"
        "profil: juriste\nts: 2026-11-20 09:01:00\n```\n"
    )
    registre = ecrire(tmp_path / "registre.md", texte)
    cfg = ecrire_config(tmp_path)

    code, rapport = lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux),
        "--registre", str(registre),
    )  # fmt: skip

    traces = {e["profil"]: e["traces"] for e in rapport["echanges"]}
    assert traces["poste"] == [
        {"type": "registre", "registre": str(registre), "entree": "E-1"}
    ]
    assert traces["juriste"] == []
    assert code == 1


def test_soldat_un_delai_negatif_rend_2(tmp_path, capsys):
    flux = ecrire_flux(tmp_path / "flux.jsonl", [ligne_flux(0, "poste")])
    cfg = ecrire_config(tmp_path)

    code, _, erreur = lancer_texte(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux), "--delai-s", "-1"
    )

    assert code == 2
    assert "--delai-s" in erreur


def test_soldat_une_base_sans_commentaires_rend_2(tmp_path, capsys):
    """C7-13, lecture du soldat : une base sans `task_comments` est nommée, code 2."""
    flux = ecrire_flux(tmp_path / "flux.jsonl", [ligne_flux(0, "poste", carte="t_1")])
    base = tmp_path / "vide.db"
    con = sqlite3.connect(base)
    con.execute("CREATE TABLE autre (id INTEGER)")
    con.commit()
    con.close()
    cfg = ecrire_config(tmp_path)

    code, _, erreur = lancer_texte(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux),
        "--kanban", str(base),
    )  # fmt: skip

    assert code == 2
    assert str(base) in erreur
