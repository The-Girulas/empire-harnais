"""C8-6, C8-7, C8-8, C8-9, C8-10, C8-13 : les refus, au code 1, sans rien lancer ni écrire.

Chaque refus est joué avec `--executer` : il doit arrêter tout avant le premier geste.
Spécification : `[source privée]`.
"""

from __future__ import annotations

import os

import pytest

from .conftest import (
    creer,
    etat,
    fausse_cle,
    faux_jeton,
    fiche_clone,
    fiche_forge,
    journal,
    lancer,
    secret,
)


def _refuse(capsys, cfg, fiche, hermes, tmp_path) -> dict:
    avant = etat(hermes)
    code, d = creer(capsys, fiche, cfg, "--executer")
    assert code == 1, d
    assert d["donnees"]["refus"], "le refus doit se dire"
    assert journal(tmp_path) == [], "un refus ne lance aucun geste"
    assert etat(hermes) == avant, "un refus n'écrit rien sous la racine de Hermes"
    return d


@pytest.mark.parametrize(
    "nom", ["Forge", "-forge", "forge!", "a" * 65, "default", "juriste"]
)
def test_c8_6_un_nom_refuse(
    nom, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = ecrire_fiche(fiche_forge(source_forge, profil=nom))
    _refuse(capsys, cfg, fiche, hermes, tmp_path)


def test_c8_6_un_profil_deja_present(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    (hermes / "profiles" / "forge").mkdir()
    _refuse(capsys, cfg, ecrire_fiche(fiche_forge(source_forge)), hermes, tmp_path)


def test_c8_6_un_clone_deja_present(capsys, cfg, ecrire_fiche, hermes, tmp_path):
    (hermes / "profiles" / "poste-essai").mkdir()
    _refuse(capsys, cfg, ecrire_fiche(fiche_clone()), hermes, tmp_path)


def test_c8_6_un_clone_d_une_source_absente(
    capsys, cfg, ecrire_fiche, hermes, tmp_path
):
    _refuse(capsys, cfg, ecrire_fiche(fiche_clone(clone_de="absent")), hermes, tmp_path)


ENTREES_HORS_LISTE = [
    ".env", "auth.json", "config.yaml", "profile.yaml", "cron/jobs.json", "plugins/freelance/",
    "../evasion.md", "notes.md",
]  # fmt: skip


@pytest.mark.parametrize("entree", ENTREES_HORS_LISTE)
def test_c8_7_une_entree_hors_liste_est_refusee(
    entree, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    (source_forge / "config.yaml").write_text("platforms: {}\n")
    (source_forge / "profile.yaml").write_text("description: x\n")
    (source_forge / "cron").mkdir()
    (source_forge / "cron" / "jobs.json").write_text('{"jobs": []}\n')
    (source_forge / "plugins" / "freelance").mkdir(parents=True)
    (source_forge / "plugins" / "freelance" / "plugin.yaml").write_text(
        "name: freelance\n"
    )
    (source_forge / "notes.md").write_text("notes\n")
    (source_forge.parent / "evasion.md").write_text("hors de la source\n")
    secret(source_forge / ".env", f"AUTRE={fausse_cle()}\n")
    secret(source_forge / "auth.json", "{}")
    fiche = fiche_forge(source_forge, fichiers=["SOUL.md", entree])
    d = _refuse(capsys, cfg, ecrire_fiche(fiche), hermes, tmp_path)
    assert entree.rstrip("/") in " ".join(d["donnees"]["refus"]), (
        "le refus nomme l'entrée"
    )


def test_c8_7_un_chemin_absolu_est_refuse(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = fiche_forge(source_forge, fichiers=[str(source_forge / "SOUL.md")])
    _refuse(capsys, cfg, ecrire_fiche(fiche), hermes, tmp_path)


SECRETS_DANS_UN_ARBRE = [
    ".env", ".env.local", "auth.json", "auth.json.bak", "credentials.json", "token.json",
    "secrets/cle.txt", "mcp-tokens/serveur.json", "vault/vault.key",
]  # fmt: skip


@pytest.mark.parametrize("nom", SECRETS_DANS_UN_ARBRE)
def test_c8_7_un_secret_dans_l_arbre_d_une_recrue(
    nom, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    secret(source_forge / "skills" / "empire" / "fiche-arme-forge" / nom, "x\n")
    _refuse(capsys, cfg, ecrire_fiche(fiche_forge(source_forge)), hermes, tmp_path)


@pytest.mark.parametrize("nom", [".env", "auth.json", "secrets/cle.txt"])
def test_c8_7_un_secret_dans_l_arbre_d_un_clone(
    nom, capsys, cfg, ecrire_fiche, hermes, poste, tmp_path
):
    secret(poste / "skills" / "email" / "courriel-imap" / nom, "x\n")
    _refuse(capsys, cfg, ecrire_fiche(fiche_clone()), hermes, tmp_path)


def test_c8_7_un_lien_dans_un_arbre_copie(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    lien = source_forge / "skills" / "empire" / "fiche-arme-forge" / "lien.md"
    os.symlink(source_forge / "SOUL.md", lien)
    _refuse(capsys, cfg, ecrire_fiche(fiche_forge(source_forge)), hermes, tmp_path)


def test_c8_7_un_git_dans_un_arbre_copie(
    capsys, cfg, ecrire_fiche, hermes, poste, tmp_path
):
    (poste / "skills" / ".git").mkdir()
    (poste / "skills" / ".git" / "config").write_text("[core]\n")
    _refuse(capsys, cfg, ecrire_fiche(fiche_clone()), hermes, tmp_path)


def test_c8_7_une_file_nommee_dans_un_arbre_copie(
    capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    os.mkfifo(source_forge / "skills" / "empire" / "fiche-arme-forge" / "file")
    _refuse(capsys, cfg, ecrire_fiche(fiche_forge(source_forge)), hermes, tmp_path)


CLES_REFUSEES = [
    "platforms.telegram.enabled", "plugins.enabled", "memory.provider",
    "mcp_servers.jurisprudence.enabled", "gateway.standalone", "custom_providers.0.api_key",
    "model.token", "dashboard.secret", "x.client_secret", "agent.db_password", "x.webhook_key",
    "OPENROUTER_API_KEY", "TELEGRAM_ALLOWED_USERS",
]  # fmt: skip


@pytest.mark.parametrize("cle", CLES_REFUSEES)
def test_c8_8_une_cle_refusee(
    cle, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    fiche = fiche_forge(source_forge, reglages={"agent.max_turns": 30, cle: "valeur"})
    d = _refuse(capsys, cfg, ecrire_fiche(fiche), hermes, tmp_path)
    assert cle in " ".join(d["donnees"]["refus"]), "le refus nomme la clé"


def test_c8_8_une_cle_refusee_aussi_pour_un_clone(
    capsys, cfg, ecrire_fiche, hermes, tmp_path
):
    fiche = fiche_clone(reglages={"platforms.telegram.enabled": True})
    _refuse(capsys, cfg, ecrire_fiche(fiche), hermes, tmp_path)


def _avec_secret(source, ou: str, valeur: str) -> dict:
    if ou == "reglage":
        return fiche_forge(source, reglages={"agent.note": valeur})
    if ou == "description":
        return fiche_forge(source, description=f"La Forge {valeur}")
    return fiche_forge(
        source,
        routines=[{"nom": "r", "horaire": "every 1h", "prompt": f"Utilise {valeur}"}],
    )


@pytest.mark.parametrize("ou", ["reglage", "description", "routine"])
@pytest.mark.parametrize("fabrique", [faux_jeton, fausse_cle])
def test_c8_9_une_valeur_a_forme_de_secret(
    ou, fabrique, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    valeur = fabrique()
    fiche = ecrire_fiche(_avec_secret(source_forge, ou, valeur))
    avant = etat(hermes)
    code, sortie = lancer(capsys, fiche, cfg, "--json", "--executer")
    assert code == 1, sortie
    assert valeur not in sortie, "la sortie JSON ne recopie jamais la valeur"
    code, sortie = lancer(capsys, fiche, cfg)
    assert code == 1 and valeur not in sortie, "la sortie texte non plus"
    assert journal(tmp_path) == [] and etat(hermes) == avant


@pytest.mark.parametrize("livraison", ["telegram", "discord", "origin", "telegram:123"])
def test_c8_10_une_livraison_non_locale(
    livraison, capsys, cfg, ecrire_fiche, source_forge, hermes, tmp_path
):
    routines = [{"nom": "r", "horaire": "every 1h", "livraison": livraison}]
    fiche = ecrire_fiche(fiche_forge(source_forge, routines=routines))
    _refuse(capsys, cfg, fiche, hermes, tmp_path)


def test_c8_13_le_garde_refuse_une_copie(
    capsys, ecrire_config, ecrire_fiche, source_forge, hermes, tmp_path
):
    """Le dossier des autorisations posé sous le profil créé : le garde refuse d'y écrire
    (garde/zones.py, `autorisations`). Le refus porte sur une copie, pas sur le nom."""
    cfg = ecrire_config(
        garde={"dossier_autorisations": str(hermes / "profiles" / "forge" / "skills")}
    )
    _refuse(capsys, cfg, ecrire_fiche(fiche_forge(source_forge)), hermes, tmp_path)
