"""A2-2, l'environnement nettoyé : chaque script tourne lancé par l'interpréteur, dans un
environnement réduit à PATH et à un HOME temporaire, copié sous `<foyer>/scripts/amadeus/` ; il
tire son foyer de son propre chemin et trouve `empire.yaml` par `config.charger()` ; la base du
Tableau est lue sans être changée ; l'état vit hors du vault, de tout dépôt et de
`chemins.hermes`, un dossier par profil ; ni réseau, ni secret, ni `hermes`.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from .conftest import HARNAIS, MODULE, RELAIS, SCRIPTS, Foyer, ajout_nomme, decisions_de
from .tableau import Tableau

# Le motif d'un import ou d'un appel réseau, et d'un lancement de la commande hermes du socle.
RESEAU = re.compile(r"\bsocket\b|\burllib\b|\bhttp\.client\b")
HERMES = re.compile(r"commande_hermes|commandes\.hermes|CLE_COMMANDE_HERMES")
DOTENV = re.compile(r"""['"][^'"\n]*\.env['"]|dotenv""")
VARIABLE_SECRETE = re.compile(r"(environ|getenv)[^\n]*(KEY|TOKEN|SECRET|PASSWORD)")
LECTURE_SEULE = re.compile(r"ouvrir_lecture_seule|mode=ro")
# L'enlisement (fin L3) lance la commande hermes du socle, par ses actes : seul exempté de la
# recherche HERMES, pas des autres (demande de L3, intégration de la fin).
EXEMPTS_HERMES = {"enlisement.py"}


def _empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def _sources() -> list[Path]:
    fichiers = sorted(MODULE.rglob("*.py")) + sorted(SCRIPTS.glob("*.py"))
    assert any(f.is_relative_to(MODULE) for f in fichiers), (
        f"aucun module sous {MODULE}"
    )
    assert any(f.is_relative_to(SCRIPTS) for f in fichiers), (
        f"aucun script sous {SCRIPTS}"
    )
    return fichiers


def _dans(chemin: Path, dossier: Path) -> bool:
    return chemin.resolve().is_relative_to(dossier.resolve())


def test_a2_2_chaque_script_tourne_dans_un_environnement_reduit(
    routines, tmp_path, monkeypatch
):
    """A2-2 : chaque script, copié sous `<foyer>/scripts/amadeus/` d'un dossier temporaire et
    lancé par l'interpréteur avec PATH et HOME seuls, rend 0 et sa sortie attendue ; la base du
    Tableau garde son empreinte SHA-256 ; le signal du suivi est dans la boîte du dossier d'état
    que nomme `dossier_etat` pour ce foyer."""
    foyer = Foyer(
        tmp_path,
        moments=("matin", "midi", "soir"),
        heures=("08:30", "12:30", "21:30"),
    )
    tableau = Tableau(foyer.foyer)
    tableau.carte("t_triage", statut="triage", abonnee=True)
    tableau.evenement(
        "t_triage", "created", {"assignee": "default", "status": "triage"}
    )
    for _relais, origine in RELAIS.values():
        (foyer.foyer / "scripts" / origine).write_text(
            "import sys\nsys.exit(0)\n", encoding="utf-8"
        )
    avant = _empreinte(tableau.chemin)

    decisions = decisions_de(routines.rendre(foyer.reglages()))
    script = {n: ajout_nomme(decisions, n)["script"] for n in (
        "amadeus-suivi", "amadeus-vigie", "amadeus-briefing-matin",
        "amadeus-briefing-midi", "amadeus-briefing-soir",
    )}  # fmt: skip

    r = foyer.lancer(script["amadeus-suivi"])
    assert r.returncode == 0, r.stderr
    r = foyer.lancer(script["amadeus-vigie"])
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "", "un N3 ne sort pas sur la sortie de la Vigie"
    r = foyer.lancer(script["amadeus-briefing-matin"])
    assert r.returncode == 0, r.stderr
    assert "t_triage" in r.stdout
    for moment in ("midi", "soir"):
        r = foyer.lancer(script[f"amadeus-briefing-{moment}"])
        assert r.returncode == 0, r.stderr
    for relais, _origine in RELAIS.values():
        r = foyer.lancer(f"amadeus/{relais}")
        assert r.returncode == 0, r.stderr
        assert r.stdout == "", "un relais dont le script d'origine se tait n'écrit rien"
    assert _empreinte(tableau.chemin) == avant, "la base du Tableau a changé"

    etat = foyer.etat(routines, monkeypatch)
    assert not _dans(etat, foyer.foyer)
    assert [
        a["niveau"] for a in routines.boite(etat) if a.get("carte") == "t_triage"
    ] == ["N3"]


def test_a2_2_deux_foyers_donnent_deux_dossiers_d_etat_hors_vault_depot_et_hermes(
    routines, scene, monkeypatch
):
    """A2-2 : le dossier d'état est un par profil, tiré du foyer ; il n'est ni sous le vault
    (`chemins.empire`), ni sous `chemins.hermes`, ni sous un dépôt git ; deux appels sur le même
    foyer nomment le même dossier."""
    monkeypatch.setenv("HOME", str(scene.racine / "maison"))
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    racine = scene.hermes
    default = routines.dossier_etat(scene.reglages, racine)
    essai = routines.dossier_etat(scene.reglages, racine / "profiles" / "essai")
    assert default != essai
    assert routines.dossier_etat(scene.reglages, racine) == default
    vault = Path(scene.reglages["chemins"]["empire"])
    for dossier in (default, essai):
        assert not _dans(dossier, vault), f"{dossier} est sous le vault"
        assert not _dans(dossier, racine), f"{dossier} est sous chemins.hermes"
        assert not _dans(dossier, HARNAIS), f"{dossier} est sous le dépôt du harnais"
        assert not any((p / ".git").exists() for p in Path(dossier).resolve().parents)


def test_a2_2_ni_reseau_ni_secret_ni_hermes_dans_le_module_et_les_scripts():
    """A2-2 : une recherche dans le module et les scripts ne trouve ni socket, ni urllib, ni
    http.client, ni lancement de `commandes.hermes`, ni lecture d'un `.env` ou d'une variable
    de secret ; les bases s'ouvrent en lecture seule (`flux.sessions.ouvrir_lecture_seule`)."""
    lecture_seule = False
    for fichier in _sources():
        texte = fichier.read_text(encoding="utf-8")
        for motif, quoi in (
            (RESEAU, "le réseau"),
            (HERMES, "la commande hermes"),
            (DOTENV, "un .env"),
            (VARIABLE_SECRETE, "une variable de secret"),
        ):
            if motif is HERMES and fichier.name in EXEMPTS_HERMES:
                continue
            trouve = motif.search(texte)
            assert trouve is None, (
                f"{fichier.name} : {quoi} ({trouve.group(0) if trouve else ''})"
            )
        lecture_seule = lecture_seule or bool(LECTURE_SEULE.search(texte))
    assert lecture_seule, "aucune ouverture en lecture seule des bases du Tableau"
