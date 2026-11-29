"""Le crochet de l'irréversible dans le vrai Hermes v0.22.5 : plugin chargé par son chargeur,
crochet appelé par son répartiteur, Tableau écrit par son code du Kanban. Et la carte née du
classement (X64), posée par le vrai module du Kanban (hermes_reel_classement.py).

L'essai tourne dans l'interpréteur de la passerelle (environnement le plus récent sous
~/.hermes/installs), avec un HERMES_HOME temporaire, sous `sandbox-exec` qui refuse toute
écriture dans les dossiers de production. Aucun modèle n'est appelé.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from installation.copie_reduite import SOCLE, copier_harnais_reduit

from .conftest import ecrire_empire

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parents[1]
MAISON = Path.home()
RACINE_HERMES = MAISON / ".hermes" / "hermes-agent"
BAC_A_SABLE = Path("/usr/bin/sandbox-exec")
# Les dossiers du bac de la règle 11 corrigée ([source privée], vague 4 bis ; [source privée]).
INTERDITS = (
    MAISON / ".hermes",
    MAISON / "Carnet",
    MAISON / "Empire",
    MAISON / "Projets",
    MAISON / ".config" / "empire",
    MAISON / ".local",
    MAISON / "Library" / "LaunchAgents",
)


def interprete_passerelle() -> Path | None:
    surcharge = os.environ.get("EMPIRE_HERMES_PYTHON")
    if surcharge:
        return Path(surcharge)
    environnements = sorted(
        (MAISON / ".hermes" / "installs").glob("*/environments/*/"),
        key=lambda d: d.stat().st_mtime,
        reverse=True,
    )
    return next(
        (
            e / "venv" / "bin" / "python"
            for e in environnements
            if (e / "venv" / "bin" / "python").is_file()
        ),
        None,
    )


PYTHON = interprete_passerelle()
pytestmark = pytest.mark.skipif(
    PYTHON is None or not BAC_A_SABLE.is_file() or not RACINE_HERMES.is_dir(),
    reason="Hermes installé ou sandbox-exec absent sur cette machine",
)


def harnais_reduit(tmp_path: Path) -> Path:
    """Le socle, le schéma et les modules que l'irréversible appelle (flux, garde ; patron,
    dont classement.py lit la fiche par patron/documents.py, X64 ; decision, que les règles du
    patron importent, HQ-7), et ce qu'ils importent, de proche en proche (HR) : l'observateur
    par irreversible/branchement.py, la relève par garde/etat.py, entre autres."""
    src = tmp_path / "harnais" / "src" / "empire_harnais"
    copier_harnais_reduit(src, (*SOCLE, "schema", "flux", "garde", "irreversible", "patron",
                                "decision"))  # fmt: skip
    return src.parent


def preparer(racine: Path) -> dict[str, str]:
    home = racine / "home"
    (home / "plugins").mkdir(parents=True)
    shutil.copytree(ICI / "plugin_essai", home / "plugins" / "essai-irreversible",
                    ignore=shutil.ignore_patterns("__pycache__"))  # fmt: skip
    fichier = ecrire_empire(racine, {"chemins": {"hermes": str(home)}})
    reglages_plugin = {
        "harnais_src": str(harnais_reduit(racine)),
        "empire_config": str(fichier),
    }
    config = {
        "plugins": {
            "enabled": ["essai-irreversible"],
            "entries": {"essai-irreversible": {"settings": reglages_plugin}},
        }
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        "XDG_STATE_HOME": str(racine / "etat"),
        # Le lanceur ne prépare pas de runtime neuf pour ce dossier (hermes_cli/venv_sync.py:374).
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }


def lancer(racine: Path, script: str = "hermes_reel.py") -> subprocess.CompletedProcess:
    profil = "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{chemin.resolve()}"))'
        for chemin in INTERDITS
        if chemin.exists()
    )
    commande = [
        str(BAC_A_SABLE),
        "-p",
        profil,
        str(PYTHON),
        "-I",
        "-B",
        str(ICI / script),
        str(RACINE_HERMES),
    ]
    return subprocess.run(
        commande,
        env=preparer(racine),
        cwd=racine,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_le_crochet_tient_l_irreversible_dans_le_vrai_hermes(racine):
    resultat = lancer(racine)
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    rapport = json.loads(resultat.stdout.strip().splitlines()[-1])
    (plugin,) = rapport["plugins"]
    assert plugin["enabled"] and plugin["error"] is None
    assert rapport["crochets"] == 1
    assert rapport["etapes"] == [True, True, True]
    r = rapport["resultats"]
    for refus in (
        "sans_go",
        "chasseur_hors_liste",
        "autre_profil_depot",
        "go_autre_carte",
    ):
        assert (
            isinstance(r[refus], str) and "Action irréversible refusée" in r[refus]
        ), refus
    assert (
        "message_agent" in r["sans_go"] and "depot_formulaire" in r["autre_profil_depot"]
    )
    assert r["chasseur_depot"] is None
    assert r["go_par_carte"] is None
    assert r["lecture"] is None
    assert "Déblocage refusé" in r["deblocage_refuse"]
    # B5b : le connecteur, le script d'envoi au terminal (même pour le Chasseur), la routine.
    assert "connecteur" in r["connecteur"]
    assert "depot_formulaire" in r["depot_terminal_default"]
    assert "deposit_app" in r["depot_terminal_chasseur"]
    # Reprise : le même script nommé dans une autre casse (APFS, même fichier) est bloqué aussi.
    assert "depot_formulaire" in r["depot_terminal_casse"]
    assert r["routine_lecture"] is None and "routine" in r["routine_creation"]
    assert all("CONTENU" not in str(v) for v in r.values())
    assert all("app_123" not in str(v) for v in r.values())
    # Le fait réfuté de B5, mesuré : le détecteur ne voit rien, le garde approuve sans personne.
    a = rapport["approbations"]
    assert a["sans_deny"] == {"detecte": [False, None, None], "approuve": True}
    # La parade proposée tient le terminal ; une commande ordinaire passe toujours.
    assert a["avec_deny"] == {"approuve": False, "deny": True}
    assert a["ls_avec_deny"] is True
    assert a["casse_avec_deny"] is True  # les motifs deny ne tiennent pas à la casse
    brut = "".join(
        f.read_text(encoding="utf-8")
        for f in (racine / "Empire" / "Flux").glob("*.jsonl")
    )
    lignes = [json.loads(x) for x in brut.splitlines()]
    assert [x["statut"] for x in lignes] == [
        "bloque", "permis_exception", "bloque", "bloque", "permis_go", "bloque", "bloque",
        "bloque", "bloque", "bloque", "bloque", "bloque",
        "bloque", "bloque", "bloque", "bloque", "bloque",  # W3 : les cinq voies de default
        "bloque", "bloque", "bloque", "bloque", "bloque", "bloque",  # W3, reprise : six refus
        "bloque", "bloque", "bloque", "bloque", "bloque",  # W3b : l'attente, cinq refus
    ]  # fmt: skip
    assert [x["outil"] for x in lignes[7:]] == [
        "connectors__gmail__send_email", "terminal", "terminal", "terminal", "cronjob_manage",
        "kanban_unblock", "terminal", "terminal", "terminal", "execute_code",
        "terminal", "terminal", "terminal", "terminal", "terminal", "process_manage",
        "kanban_schedule", "terminal", "kanban_unblock", "terminal", "message_agent",
    ]  # fmt: skip
    assert "CONTENU" not in brut
    assert "kanban unblock" not in brut and "PATCH" not in brut and "urllib" not in brut
    assert "%74" not in brut and "cat /tmp" not in brut and "proc_abcd" not in brut


def test_un_agent_ne_leve_pas_sa_carte_needs_input_dans_le_vrai_hermes(racine):
    """W3, R64 : le rouge par le vrai code (sans crochet, le terminal et HTTP lèvent la carte de
    `default` et forgent son go), puis les cinq voies refusées par le crochet."""
    resultat = lancer(racine)
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    w3 = json.loads(resultat.stdout.strip().splitlines()[-1])["w3"]
    trou = w3["trou"]
    assert trou["cli"].startswith("Unblocked ") and trou["http"] == 200
    assert trou["statuts"] == ["ready", "ready"]
    assert trou["go_forge"] == [True, True]
    for voie, message in w3["refus"].items():
        assert isinstance(message, str) and "Déblocage refusé" in message, voie
    assert w3["apres"] == ["blocked"]


def test_les_contournements_du_controleur_dans_le_vrai_hermes(racine):
    """W3, reprise : le rouge par le vrai code (le découpage de `/kanban` lève `"unbl"ock` et
    `unbloc\\k` ; le routeur du Tableau sert `%74asks` et `./tasks`), puis chaque contournement
    refusé par le crochet chargé par le vrai gestionnaire ; la carte reste bloquée."""
    resultat = lancer(racine)
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    reprise = json.loads(resultat.stdout.strip().splitlines()[-1])["reprise"]
    trou = reprise["trou"]
    assert all(s.startswith("Unblocked ") for s in trou["cli"]), trou["cli"]
    assert trou["http"] == [200, 200]
    assert trou["statuts"] == ["ready"] * 4
    r = reprise["refus"]
    for voie in (
        "guillemets",
        "antislash",
        "http_point",
        "http_pourcent",
        "process_morceau_2",
    ):
        assert isinstance(r[voie], str) and "Déblocage refusé" in r[voie], voie
    assert "indirection" in r["indirection"] and "prudence" in r["indirection"]
    assert r["process_morceau_1"] is None and r["mur_en_clair"] is None
    assert reprise["apres"] == ["blocked"]


def test_la_voie_de_l_attente_dans_le_vrai_hermes(racine):
    """W3b, R64 : schedule puis unblock. Le rouge par le vrai code (sans crochet, la carte
    needs_input de `default` passe en attente puis se lève) ; le go de cette carte n'est pas
    accordé ; devant le crochet, la mise en attente est refusée, la carte déjà en attente ne
    se lève pas, et le worker d'une carte levée après une attente n'a pas le go."""
    resultat = lancer(racine)
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    attente = json.loads(resultat.stdout.strip().splitlines()[-1])["attente"]
    rouge = attente["rouge"]
    assert rouge["cli"][0].startswith("Scheduled ") and rouge["cli"][1].startswith(
        "Unblocked "
    )
    assert rouge["statut"] == ["ready"] and rouge["go"] is False
    r = attente["refus"]
    for voie in (
        "outil_schedule",
        "terminal_schedule",
        "outil_unblock",
        "terminal_unblock",
    ):
        assert isinstance(r[voie], str) and "Déblocage refusé" in r[voie], voie
    assert (
        isinstance(r["go_du_worker"], str)
        and "Action irréversible refusée" in r["go_du_worker"]
    )
    assert attente["statuts"] == ["blocked", "scheduled"]
    assert attente["echappee"][0].startswith("Scheduled ")
    assert attente["echappee"][1].startswith("Unblocked ")


def test_la_carte_nee_du_classement_dans_le_vrai_hermes(racine):
    """X64, R64 : par le vrai code du Kanban (hermes_reel_classement.py), deux irréversibles
    donnent deux cartes, une seule fois ; un second passage n'en donne aucune, une sortie sans
    irréversible non plus, ni une carte archivée par le Monarque. Aucune n'a d'assigné, aucune
    n'est réclamée par le répartiteur ; toutes attendent le Monarque ; levée par lui, la carte
    porte le go de sa classe, et d'aucune autre."""
    resultat = lancer(racine, "hermes_reel_classement.py")
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    c = json.loads(resultat.stdout.strip().splitlines()[-1])
    assert [p[0] for p in c["premier"]] == c["cles"] and len(c["cles"]) == 2
    assert all(classee for _, classee in c["premier"])
    assert c["comptes"] == [0, 0]
    for vue, cle in zip(c["cartes"], c["cles"]):
        attendue = {"statut": "blocked", "assigne": None, "genre": "needs_input",
                    "cle": cle, "auteur": "empire-irreversible"}  # fmt: skip
        assert vue == attendue
    assert c["raisons"][0].startswith("[go:message_agent] ")
    assert c["raisons"][1].startswith("[go:depot_ats] ")
    assert c["reclamees"] == [False, False] and c["attendues"] is True
    assert c["suite"] == {"leve": True, "pretes": False, "archive": True,
                          "apres_archive": 0, "total": 2}  # fmt: skip
    assert c["go"] == [True, False]


# ------------------------------------------------------------- R64b : le branchement (B7)


def preparer_empire(racine: Path) -> dict[str, str]:
    """Comme `preparer`, pour le plugin `empire` du dépôt, copié tel quel, et le harnais entier
    (le plugin charge les portes, que le harnais réduit n'a pas). La commande
    hermes des réglages est inoffensive : aucun `hermes` ne part de l'essai."""
    home = racine / "home"
    (home / "plugins").mkdir(parents=True)
    sans_caches = shutil.ignore_patterns("__pycache__")
    shutil.copytree(
        DEPOT / "plugins" / "empire", home / "plugins" / "empire", ignore=sans_caches
    )
    src = racine / "harnais-entier" / "src"
    shutil.copytree(
        DEPOT / "src" / "empire_harnais", src / "empire_harnais", ignore=sans_caches
    )
    plus = {
        "chemins": {"hermes": str(home)},
        "commandes": {"hermes": ["/usr/bin/false"]},
    }
    fichier = ecrire_empire(racine, plus)
    reglages_plugin = {"harnais_src": str(src), "empire_config": str(fichier)}
    config = {
        "plugins": {
            "enabled": ["empire"],
            "entries": {"empire": {"settings": reglages_plugin}},
        }
    }
    (home / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return {
        "HOME": str(MAISON),
        "PATH": "/usr/bin:/bin",
        "HERMES_HOME": str(home),
        "HERMES_KANBAN_HOME": str(home),
        "XDG_STATE_HOME": str(racine / "etat"),
        "HERMES_DISABLE_LAZY_INSTALLS": "1",
    }


def lancer_empire(racine: Path, script: str) -> subprocess.CompletedProcess:
    """Comme `lancer`, avec le plugin `empire` (`preparer_empire`) : le même bac, le même
    interpréteur."""
    profil = "(version 1)(allow default)" + "".join(
        f'(deny file-write* (subpath "{chemin.resolve()}"))'
        for chemin in INTERDITS
        if chemin.exists()
    )
    commande = [
        str(BAC_A_SABLE),
        "-p",
        profil,
        str(PYTHON),
        "-I",
        "-B",
        str(ICI / script),
        str(RACINE_HERMES),
    ]
    return subprocess.run(
        commande,
        env=preparer_empire(racine),
        cwd=racine,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_le_branchement_du_classement_dans_le_vrai_hermes(racine):
    """R64b, B7 : le chemin du crochet par le vrai code (hermes_reel_branchement.py). Le plugin
    `empire` est chargé par le vrai chargeur ; une carte d'étape 1 close par le vrai
    `complete_task` émet `kanban_task_completed`, et chaque acte de sa fiche a sa carte, née
    bloquée, `needs_input`, sans assigné, que le répartiteur ne réclame pas. Le crochet émis
    une seconde fois n'en crée aucune de plus ; une carte d'une autre étape non plus, ni une
    carte d'étape 1 dont la fiche est absente."""
    resultat = lancer_empire(racine, "hermes_reel_branchement.py")
    assert resultat.returncode == 0, resultat.stderr[-3000:]
    b = json.loads(resultat.stdout.strip().splitlines()[-1])
    plugin = b["plugin"]
    assert plugin["enabled"] and plugin["error"] is None
    assert plugin["rappels"] and not any("Panne" in nom for nom in plugin["rappels"])
    assert b["clos"] == [True, True, True]
    attendue = {"statut": "blocked", "assigne": None, "genre": "needs_input",
                "cle_du_classement": True, "nee_bloquee": True}  # fmt: skip
    assert sorted(b["nees"], key=lambda vue: str(vue["acte"])) == [
        {"acte": 0, **attendue},
        {"acte": 1, **attendue},
    ]
    assert b["comptes"] == {"second": 2, "autre_etape": 2, "fiche_absente": 2}
    assert b["reclamees"] is False
