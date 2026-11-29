"""Le manifeste de la mise à jour (`profils/<nom>/releve.yaml`) : ce qu'il accepte et refuse."""

from __future__ import annotations

import pytest
import yaml

from empire_harnais.releve.manifeste import (
    ManifesteInvalide,
    lire_manifeste,
    verifier_decisions,
)

SECRETS = [".env", ".env.*", "auth.json", "mcp-tokens", "*.key"]


def _reecrire(source, **changements):
    chemin = source / "releve.yaml"
    donnees = yaml.safe_load(chemin.read_text())
    for cle, valeur in changements.items():
        if valeur is None:
            donnees.pop(cle, None)
        else:
            donnees[cle] = valeur
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True))


def _refus(source) -> str:
    with pytest.raises(ManifesteInvalide) as e:
        lire_manifeste(source, SECRETS)
    return "\n".join(e.value.lignes)


def test_le_manifeste_de_la_poste_est_lu(source):
    m = lire_manifeste(source, SECRETS)
    assert m.profil == "poste"
    assert m.fichiers == ("SOUL.md", "skills/empire/fiche-arme-poste/")
    assert m.reglages == {"agent.max_turns": 60, "plugins.enabled": ["empire"]}
    assert [d.decision for d in m.routines] == [
        "garder",
        "modifier",
        "pause",
        "ajouter",
    ]
    assert m.routines[3].reprendre is True
    assert m.conditions["examen_entree"].is_file()


def test_une_cle_inconnue_est_refusee(source):
    _reecrire(source, memoir={"retraits": []})
    assert "memoir" in _refus(source)


@pytest.mark.parametrize(
    "fichier, motif",
    [
        ("../ailleurs.md", "hors de la source"),
        ("/etc/passwd", "hors de la source"),
        (".env", "secret"),
        ("memories/MEMORY.md", "mémoire"),
        ("cron/jobs.json", "routines"),
        ("config.yaml", "réglages"),
        ("profile.yaml", "description"),
        ("absent.md", "introuvable"),
    ],
)
def test_un_fichier_interdit_ou_absent_est_refuse(source, fichier, motif):
    _reecrire(source, fichiers=["SOUL.md", fichier])
    assert motif in _refus(source)


@pytest.mark.parametrize(
    "cle, motif",
    [
        (
            "OPENROUTER_API_KEY",
            ".env",
        ),  # hermes_cli/config.py:3416-3439 : écrit le .env
        (
            "terminal.backend",
            ".env",
        ),  # hermes_cli/config.py:3510-3513 : synchronise le .env
        ("agent..max_turns", "clé"),
        # Une clé sans point, en toute casse, part au .env selon sa forme
        # (hermes_cli/config.py:871-881, 3416-3424) ; un nom enregistré tapé en minuscules aussi
        # (hermes_cli/config_env_routing.py:36-41).
        ("openrouter_api_key", "config.py:871-881"),
        ("discord_home_channel", "config_env_routing.py:36-41"),
        ("mon_drapeau", ".env"),
        ("Agent.Max_Turns", "clé"),
    ],
)
def test_un_reglage_qui_ecrirait_hors_de_config_yaml_est_refuse(source, cle, motif):
    _reecrire(source, reglages={cle: "x"})
    assert motif in _refus(source)


@pytest.mark.parametrize(
    "routine, motif",
    [
        ({"id": "aaaaaaaaaa01", "decision": "supprimer"}, "decision"),
        ({"decision": "garder"}, "id"),
        (
            {"id": "aaaaaaaaaa02", "decision": "modifier", "changements": {}},
            "changements",
        ),
        (
            {
                "id": "aaaaaaaaaa02",
                "decision": "modifier",
                "changements": {"couleur": "x"},
            },
            "couleur",
        ),
        ({"decision": "ajouter", "nom": "x", "prompt": "p"}, "schedule"),
        ({"decision": "ajouter", "nom": "x", "schedule": "every 1h"}, "prompt"),
    ],
)
def test_une_decision_de_routine_mal_formee_est_refusee(source, routine, motif):
    _reecrire(source, routines=[routine])
    assert motif in _refus(source)


def test_sans_profil_ni_conditions_refuse(source):
    _reecrire(source, profil=None, conditions=None)
    texte = _refus(source)
    assert "profil" in texte and "conditions" in texte


def test_chaque_routine_existante_a_sa_decision(source):
    m = lire_manifeste(source, SECRETS)
    assert verifier_decisions(m, ["aaaaaaaaaa01", "aaaaaaaaaa02", "aaaaaaaaaa03"]) == []
    manques = verifier_decisions(
        m, ["aaaaaaaaaa01", "aaaaaaaaaa02", "aaaaaaaaaa03", "bbbbbbbbbb04"]
    )
    assert manques == [
        "routine bbbbbbbbbb04 : aucune décision (garder, modifier, pause)"
    ]
    manques = verifier_decisions(m, ["aaaaaaaaaa01", "aaaaaaaaaa02"])
    assert manques == [
        "routine aaaaaaaaaa03 : décision pour une routine absente du profil"
    ]


def test_une_routine_decidee_deux_fois_est_refusee(source):
    _reecrire(source, routines=[{"id": "aaaaaaaaaa01", "decision": "garder"},
                                {"id": "aaaaaaaaaa01", "decision": "pause"}])  # fmt: skip
    assert "deux fois" in _refus(source)


def test_l_empreinte_de_la_source_change_avec_un_fichier(source):
    a = lire_manifeste(source, SECRETS).empreinte_source
    (source / "SOUL.md").write_text("autre\n")
    assert lire_manifeste(source, SECRETS).empreinte_source != a


def test_un_dossier_de_fichiers_qui_porte_un_secret_est_refuse(source):
    """Un dossier de `fichiers` est posé fichier par fichier : un secret dedans serait écrit dans
    le profil, hors du point de retour git (qui exclut les secrets)."""
    (source / "skills" / "empire" / "fiche-arme-poste" / ".env.local").write_text(
        "X=1\n"
    )
    assert "secret" in _refus(source)


# ------------------------------------------------ manque 1 : un réglage à forme de secret en clair


@pytest.mark.parametrize(
    "reglages, cle",
    [
        ({"model.api_key": "sk-x"}, "model.api_key"),
        ({"auxiliary.x.api_key": "sk-x"}, "auxiliary.x.api_key"),
        ({"platforms.discord.token": "sk-x"}, "platforms.discord.token"),
        ({"mcp_servers.gh": {"env": {"GITHUB_TOKEN": "sk-x"}}}, "mcp_servers.gh.env.GITHUB_TOKEN"),
        ({"model.api_key": "${OPENROUTER_API_KEY}sk-x"}, "model.api_key"),
    ],
)  # fmt: skip
def test_un_reglage_a_forme_de_secret_en_clair_est_refuse(source, reglages, cle):
    """Règle de Hermes (hermes_cli/config.py:2952-2971) ; seule une référence ${VAR} passe
    (config.py:2962). Le motif nomme la clé, jamais la valeur."""
    _reecrire(source, reglages=reglages)
    texte = _refus(source)
    assert (
        f"reglages : {cle} : " in texte
        and "forme de secret" in texte
        and "${VAR}" in texte
    )
    assert "sk-x" not in texte


def test_une_reference_var_est_acceptee(source):
    reglages = {
        "model.api_key": "${OPENROUTER_API_KEY}",
        "mcp_servers.gh": {"env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}},
    }
    _reecrire(source, reglages=reglages)
    assert lire_manifeste(source, SECRETS).reglages == reglages


# Reprise de B3b : une chaîne que Hermes ouvre en table (manque 1 non tenu pour cette forme).
# Hermes l'ouvre quand `_looks_structured_value` est vrai (hermes_cli/config.py:3158-3176), par
# yaml.safe_load (config.py:3226-3241) : c'est la table ouverte qu'il écrit dans config.yaml.
FORMES_OUVERTES = {
    "flux": "{env: {GITHUB_TOKEN: ghp_x}}",
    "json": '{"env": {"GITHUB_TOKEN": "ghp_x"}}',
    "bloc": "env:\n  GITHUB_TOKEN: ghp_x\n",
}


@pytest.mark.parametrize("forme", sorted(FORMES_OUVERTES))
def test_une_chaine_que_hermes_ouvre_en_table_est_jugee_ouverte(source, forme):
    _reecrire(source, reglages={"mcp_servers.gh": FORMES_OUVERTES[forme]})
    texte = _refus(source)
    assert "reglages : mcp_servers.gh.env.GITHUB_TOKEN : " in texte
    assert "forme de secret" in texte and "ghp_x" not in texte


@pytest.mark.parametrize(
    "cle, valeur, chemin",
    [
        ("providers.liste", "- name: a\n  api_key: ghp_x\n", "providers.liste.0.api_key"),
        ("providers.liste", '[{"name": "a", "api_key": "ghp_x"}]', "providers.liste.0.api_key"),
        # Ouverte une seconde fois, au fond d'une table native : prudence, Hermes ne le ferait pas.
        ("mcp_servers.gh", {"env": "{GITHUB_TOKEN: ghp_x}"}, "mcp_servers.gh.env.GITHUB_TOKEN"),
        # Une ligne : Hermes la garde en chaîne ; la relève l'ouvre quand même (prudence).
        ("mcp_servers.gh.env", "GITHUB_TOKEN: ghp_x", "mcp_servers.gh.env.GITHUB_TOKEN"),
    ],
)  # fmt: skip
def test_une_liste_ou_une_table_cachee_dans_une_chaine_est_ouverte(
    source, cle, valeur, chemin
):
    _reecrire(source, reglages={cle: valeur})
    texte = _refus(source)
    assert f"reglages : {chemin} : " in texte and "ghp_x" not in texte


def test_une_chaine_structuree_illisible_est_refusee_sans_etre_redite(source):
    """Hermes la refuserait (config.py:3230-3237) ; la relève la refuse dès la préparation."""
    _reecrire(source, reglages={"mcp_servers.gh": "{env: {GITHUB_TOKEN: ghp_x}"})
    texte = _refus(source)
    assert "reglages : mcp_servers.gh : " in texte and "illisible" in texte
    assert "ghp_x" not in texte


def test_une_chaine_structuree_sans_secret_ou_en_reference_passe(source):
    reglages = {
        "mcp_servers.gh": "{env: {GITHUB_TOKEN: '${GITHUB_TOKEN}'}}",
        "mcp_servers.fs": "command: npx\nargs:\n  - -y\n",
        "agent.note": "Rappel : relire le plan.",
    }
    _reecrire(source, reglages=reglages)
    assert lire_manifeste(source, SECRETS).reglages == reglages


# Reprise de B3b : une clé qui finit par « \n » passait `re.match(...$)` ; sa feuille « api_key\n »
# échappait à la règle des secrets. Hermes la refuse (config.py:3409-3410), trop tard pour le titre.
@pytest.mark.parametrize(
    "cle", ["model.api_key\n", "model.api_key\r\n", "model.api_key ", "model.\tapi_key", "model.api_key\x00"]
)  # fmt: skip
def test_une_cle_qui_porte_un_blanc_ou_un_controle_est_refusee(source, cle):
    _reecrire(source, reglages={cle: "sk-PLAIN-1234567890"})
    texte = _refus(source)
    assert f"reglages : {cle!r} : clé illisible" in texte
    assert "sk-PLAIN" not in texte and "1234567890" not in texte


def test_un_manifeste_illisible_ne_redit_pas_son_contenu(source):
    """Une erreur YAML de PyYAML recopie la ligne fautive : le motif n'en garde que le numéro."""
    (source / "releve.yaml").write_text(
        "profil: poste\nreglages: {model.api_key: sk-x: y}\n"
    )
    texte = _refus(source)
    assert "releve.yaml" in texte and "sk-x" not in texte


# ------------------------------------------------ manque 3 : les liens symboliques de la source

SECRET_DEHORS = "SECRET_DEHORS_JAMAIS_LU"


@pytest.fixture
def dehors(tmp_path):
    """Un magasin hors de la source : un fichier illisible (lu, il lèverait PermissionError) et
    un fichier lisible, avec un faux secret."""
    d = tmp_path / "magasin"
    d.mkdir()
    (d / ".env").write_text(f"JETON={SECRET_DEHORS}\n")
    (d / ".env").chmod(0)
    (d / "lisible.md").write_text(f"{SECRET_DEHORS}\n")
    yield d
    (d / ".env").chmod(0o600)


def test_un_lien_vers_un_magasin_sous_un_dossier_de_fichiers_est_refuse_sans_etre_lu(
    source, dehors
):
    fiche = source / "skills" / "empire" / "fiche-arme-poste"
    (fiche / "notes.md").symlink_to(dehors / ".env")
    texte = _refus(source)
    assert "skills/empire/fiche-arme-poste/notes.md" in texte
    assert "lien symbolique" in texte and "sort de la source" in texte
    assert SECRET_DEHORS not in texte and str(dehors) not in texte


@pytest.mark.parametrize(
    "cas", ["fichier_dehors", "entree_lien", "dossier_lien", "lien_interne"]
)
def test_tout_lien_de_la_source_est_refuse(source, dehors, cas):
    fiche = source / "skills" / "empire" / "fiche-arme-poste"
    if cas == "fichier_dehors":
        (fiche / "notes.md").symlink_to(dehors / "lisible.md")
        rel = "skills/empire/fiche-arme-poste/notes.md"
    elif cas == "entree_lien":
        (source / "SOUL.md").unlink()
        (source / "SOUL.md").symlink_to(dehors / "lisible.md")
        rel = "SOUL.md"
    elif cas == "dossier_lien":
        (fiche / "refs").symlink_to(dehors, target_is_directory=True)
        rel = "skills/empire/fiche-arme-poste/refs"
    else:
        (fiche / "copie.md").symlink_to("../../../SOUL.md")
        rel = "skills/empire/fiche-arme-poste/copie.md"
    texte = _refus(source)
    assert f"source : {rel} : lien symbolique" in texte
    assert ("dans la source" if cas == "lien_interne" else "sort de la source") in texte
    assert SECRET_DEHORS not in texte


def test_un_manifeste_qui_est_un_lien_n_est_pas_lu(source, dehors):
    (source / "releve.yaml").unlink()
    (source / "releve.yaml").symlink_to(dehors / ".env")
    texte = _refus(source)
    assert "releve.yaml" in texte and "lien symbolique" in texte
    assert SECRET_DEHORS not in texte


def test_l_empreinte_de_la_source_ne_suit_aucun_lien(source, dehors):
    """Un lien vers un fichier illisible ne lève pas : sa cible n'est jamais ouverte ; changer la
    cible change l'empreinte."""
    from empire_harnais.releve.source import empreinte_source

    lien = source / "preuves" / "lien.md"
    lien.symlink_to(dehors / ".env")
    a = empreinte_source(source)
    lien.unlink()
    lien.symlink_to(dehors / "lisible.md")
    assert empreinte_source(source) != a


def test_un_lien_glisse_apres_le_controle_n_est_jamais_lu(source, dehors):
    """Défense en profondeur : la pose lit sans suivre de lien (O_NOFOLLOW, chemin vérifié)."""
    from empire_harnais.releve.source import LienRefuse, fichiers, lire

    fiche = source / "skills" / "empire" / "fiche-arme-poste"
    (fiche / "notes.md").symlink_to(dehors / ".env")
    with pytest.raises(LienRefuse):
        fichiers(source, "skills/empire/fiche-arme-poste")
    with pytest.raises(LienRefuse):
        lire(source, "skills/empire/fiche-arme-poste/notes.md")
    (source / "skills" / "relais").symlink_to(
        source / "skills" / "empire", target_is_directory=True
    )
    with pytest.raises(LienRefuse):
        lire(source, "skills/relais/fiche-arme-poste/SKILL.md")
    mode = (source / "SOUL.md").stat().st_mode & 0o777
    assert lire(source, "SOUL.md") == ((source / "SOUL.md").read_bytes(), mode)
