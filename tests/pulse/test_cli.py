"""`empire pulse …` de bout en bout, par la vraie ligne de commande et un empire.yaml réel."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from empire_harnais.cli import main

from .conftest import MACHINE


def _config(tmp_path: Path, **pulse) -> Path:
    (tmp_path / "Empire").mkdir(exist_ok=True)
    reglages = {
        "chemins": {
            "hermes": str(MACHINE / "hermes"),
            "empire": str(tmp_path / "Empire"),
            "services_demarrage": [
                str(MACHINE / "launchd" / "LaunchAgents"),
                str(MACHINE / "launchd" / "LaunchDaemons"),
            ],
        },
        "pulse": {
            "hermes_code": str(MACHINE / "hermes-agent"),
            "launchd": {
                "domaine_systeme": [str(MACHINE / "launchd" / "LaunchDaemons")],
            },
            **pulse,
        },
    }
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(reglages, allow_unicode=True), encoding="utf-8")
    return fichier


def _recenser(tmp_path: Path, config: Path, *extra: str) -> int:
    return main(["pulse", "recenser", "--config", str(config), "--sortie", str(tmp_path / "A9"),
                 "--crontab", str(MACHINE / "crontab.txt"), *extra])  # fmt: skip


def test_recenser_ecrit_le_catalogue_et_les_changements_depuis_j0(tmp_path, capsys):
    config = _config(tmp_path)
    code = _recenser(
        tmp_path,
        config,
        "--base",
        str(MACHINE / "j0-extrait.md"),
        "--explications",
        str(MACHINE / "explications.yaml"),
    )
    assert code == 0
    catalogue = json.loads(
        (tmp_path / "A9" / "catalogue.json").read_text(encoding="utf-8")
    )
    assert len(catalogue["changements"]["changements"]) == 9
    md = (tmp_path / "A9" / "catalogue.md").read_text(encoding="utf-8")
    assert "## Ce qui a changé depuis la base" in md and "fiche C2 de midi" in md
    assert "déclencheurs recensés" in capsys.readouterr().out


def test_ecarts_zero_non_explique_et_rapport_ecrit(tmp_path, capsys):
    config = _config(tmp_path)
    assert _recenser(tmp_path, config) == 0
    code = main(["pulse", "ecarts", "--config", str(config), "--catalogue", str(tmp_path / "A9" / "catalogue.json"),
                 "--releve", str(MACHINE / "releve"), "--explications", str(MACHINE / "explications.yaml"),
                 "--sortie", str(tmp_path / "A9")])  # fmt: skip
    assert code == 0
    assert "0 non expliqués" in capsys.readouterr().out
    rapport = json.loads((tmp_path / "A9" / "ecarts.json").read_text(encoding="utf-8"))
    assert rapport["resume"]["non_expliques"] == 0
    assert "Aucun." in (tmp_path / "A9" / "ecarts.md").read_text(encoding="utf-8")


def test_ecarts_sans_explications_rend_zero_sur_le_releve_reel(tmp_path):
    config = _config(tmp_path)
    assert _recenser(tmp_path, config) == 0
    code = main(["pulse", "ecarts", "--config", str(config), "--catalogue",
                 str(tmp_path / "A9" / "catalogue.json"), "--releve", str(MACHINE / "releve")])  # fmt: skip
    assert code == 0


def test_ecarts_refuse_un_ecart_non_explique_en_json(tmp_path, capsys):
    config = _config(tmp_path)
    assert _recenser(tmp_path, config) == 0
    releve = tmp_path / "releve"
    shutil.copytree(MACHINE / "releve", releve)
    with open(releve / "launchctl.txt", "a", encoding="utf-8") as f:
        f.write("-\t0\tcom.essai.inconnu\n")
    capsys.readouterr()
    code = main(["pulse", "ecarts", "--config", str(config), "--json", "--catalogue",
                 str(tmp_path / "A9" / "catalogue.json"), "--releve", str(releve)])  # fmt: skip
    assert code == 1
    rapport = json.loads(capsys.readouterr().out)
    assert [e["cle"] for e in rapport["ecarts"] if not e["explique"]] == [
        "com.essai.inconnu"
    ]


def test_le_reglage_explications_de_empire_yaml_est_lu(tmp_path):
    explications = tmp_path / "explications.yaml"
    regle = {"categorie": "launchagents", "type": "absent_du_catalogue", "cle": "com.essai.*",
             "raison": "essai", "source": "test"}  # fmt: skip
    explications.write_text(yaml.safe_dump({"regles": [regle]}), encoding="utf-8")
    config = _config(tmp_path, explications=str(explications))
    assert _recenser(tmp_path, config) == 0
    releve = tmp_path / "releve"
    shutil.copytree(MACHINE / "releve", releve)
    with open(releve / "launchctl.txt", "a", encoding="utf-8") as f:
        f.write("-\t0\tcom.essai.inconnu\n")
    code = main(["pulse", "ecarts", "--config", str(config), "--catalogue", str(tmp_path / "A9" / "catalogue.json"),
                 "--releve", str(releve)])  # fmt: skip
    assert (
        code == 0
    )  # la règle du fichier réglé explique l'écart que le test précédent refuse


def test_ecarts_ecrit_une_ligne_au_flux(tmp_path):
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    code = main(["pulse", "ecarts", "--config", str(config), "--catalogue", str(tmp_path / "A9" / "catalogue.json"),
                 "--releve", str(MACHINE / "releve"), "--flux"])  # fmt: skip
    assert code == 0
    lignes = [
        json.loads(lg)
        for f in (tmp_path / "Empire" / "Flux").glob("*.jsonl")
        for lg in f.read_text().splitlines()
    ]
    assert [(e["type"], e["statut"], e["source"]) for e in lignes] == [
        ("pulse_ecarts", "ok", "pulse")
    ]


def test_erreur_d_usage_si_la_base_manque(tmp_path, capsys):
    config = _config(tmp_path)
    assert _recenser(tmp_path, config, "--base", str(tmp_path / "absent.md")) == 2
    assert "introuvable" in capsys.readouterr().out


# ---------------------------------------------------------------- relevé incomplet

PROFILS_DU_RELEVE = ("default", "chasseur", "juriste", "poste")
FICHIERS_DU_RELEVE = {"launchctl.txt", "crontab.txt", "profils.txt", "kanban-boards.txt"} | {
    f"{type_}-{p}.txt" for p in PROFILS_DU_RELEVE for type_ in ("cron", "webhook")
}  # fmt: skip


def _ecarts_json(
    tmp_path: Path, config: Path, releve: Path, capsys
) -> tuple[int, dict]:
    capsys.readouterr()
    code = main(["pulse", "ecarts", "--config", str(config), "--json", "--catalogue",
                 str(tmp_path / "A9" / "catalogue.json"), "--releve", str(releve)])  # fmt: skip
    return code, json.loads(capsys.readouterr().out)


def _non_expliques(rapport: dict) -> set[tuple[str, str, str]]:
    return {
        (e["categorie"], e["cle"], e["type"])
        for e in rapport["ecarts"]
        if not e["explique"]
    }


def test_un_releve_vide_est_refuse(tmp_path, capsys):
    """Un dossier vide ne prouve rien : chaque fichier attendu manque, l'écart est refusé."""
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    vide = tmp_path / "vide"
    vide.mkdir()
    code, rapport = _ecarts_json(tmp_path, config, vide, capsys)
    assert code == 1
    manquants = {
        cle
        for cat, cle, type_ in _non_expliques(rapport)
        if (cat, type_) == ("releve", "releve_incomplet")
    }
    assert manquants == FICHIERS_DU_RELEVE


def test_le_releve_reel_prive_de_cron_juriste_est_refuse(tmp_path, capsys):
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    releve = tmp_path / "releve"
    shutil.copytree(MACHINE / "releve", releve)
    (releve / "cron-juriste.txt").unlink()
    code, rapport = _ecarts_json(tmp_path, config, releve, capsys)
    assert code == 1
    assert _non_expliques(rapport) == {
        ("releve", "cron-juriste.txt", "releve_incomplet"),
        ("cron_hermes", "juriste", "releve_incomplet"),
    }


def test_les_fichiers_attendus_suivent_pulse_sources(tmp_path, capsys):
    """Sans routines ni webhooks dans pulse.sources : ni profils.txt, ni cron-*.txt attendus."""
    config = _config(tmp_path, sources=["launchagents", "crontab", "kanban"])
    assert _recenser(tmp_path, config) == 0
    releve = tmp_path / "releve"
    releve.mkdir()
    for nom in ("launchctl.txt", "crontab.txt", "kanban-boards.txt"):
        shutil.copy2(MACHINE / "releve" / nom, releve / nom)
    code, rapport = _ecarts_json(tmp_path, config, releve, capsys)
    assert [e for e in rapport["ecarts"] if e["type"] == "releve_incomplet"] == []
    assert code == 0


# ---------------------------------------------------------------- capture en échec ou vide

# Le texte exact de releve._executer quand la commande ne part pas (OSError, délai dépassé).
ECHEC_POSTE = "# commande en échec : hermes -p poste cron list --all (TimeoutExpired)\n"
# Une sortie de `cron list` sans bloc ni phrase : l'avertissement seul du magasin illisible
# (hermes_cli/cron.py:180-182 et 433-444, Hermes v0.22.5).
MAGASIN_ILLISIBLE = (
    "⚠ Cron store /x/cron is NOT writable (EACCES) — scheduled jobs are being skipped\n"
)


def _releve_altere(tmp_path: Path, nom: str, texte: str) -> Path:
    """Une copie du relevé réel où un seul fichier est remplacé."""
    releve = tmp_path / "releve"
    shutil.copytree(MACHINE / "releve", releve)
    (releve / nom).write_text(texte, encoding="utf-8")
    return releve


def test_une_capture_en_echec_de_cron_poste_est_refusee(tmp_path, capsys):
    """poste n'a aucune routine au catalogue : sans ce refus, l'échec passait sans écart."""
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    releve = _releve_altere(tmp_path, "cron-poste.txt", ECHEC_POSTE)
    code, rapport = _ecarts_json(tmp_path, config, releve, capsys)
    assert code == 1
    assert ("releve", "cron-poste.txt", "releve_incomplet") in _non_expliques(rapport)
    # la capture en échec vaut une capture absente : les routines de poste ne sont pas comparées
    assert _non_expliques(rapport) == {
        ("releve", "cron-poste.txt", "releve_incomplet"),
        ("cron_hermes", "poste", "releve_incomplet"),
    }


def test_une_capture_vide_de_cron_poste_est_refusee(tmp_path, capsys):
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    releve = _releve_altere(tmp_path, "cron-poste.txt", "")
    code, rapport = _ecarts_json(tmp_path, config, releve, capsys)
    assert code == 1
    assert ("releve", "cron-poste.txt", "releve_incomplet") in _non_expliques(rapport)


@pytest.mark.parametrize(
    ("nom", "texte"),
    [
        ("cron-poste.txt", MAGASIN_ILLISIBLE),
        ("cron-juriste.txt", "Traceback (most recent call last):\n  ...\nOSError: x\n"),
        ("cron-default.txt", "  \n\n"),
        ("launchctl.txt", "# commande en échec : launchctl list (FileNotFoundError)\n"),
        ("webhook-juriste.txt", ""),
        ("profils.txt", "# commande en échec : hermes profile list (TimeoutExpired)\n"),
        ("kanban-boards.txt", ""),
    ],
    ids=["cron-sans-bloc-ni-phrase", "cron-trace", "cron-blanc", "launchctl-echec",
         "webhook-vide", "profils-echec", "kanban-vide"],
)  # fmt: skip
def test_toute_capture_attendue_illisible_est_refusee(tmp_path, capsys, nom, texte):
    """Aucune règle d'explication ne couvre une capture illisible (INEXPLICABLES)."""
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    code, rapport = _ecarts_json(
        tmp_path, config, _releve_altere(tmp_path, nom, texte), capsys
    )
    assert code == 1
    assert ("releve", nom, "releve_incomplet") in _non_expliques(rapport)


def test_le_releve_reel_complet_reste_accepte(tmp_path, capsys):
    """Garde-fou : chaque capture réelle est lisible (poste dit « No scheduled jobs in profile »)."""
    config = _config(tmp_path, explications=str(MACHINE / "explications.yaml"))
    assert _recenser(tmp_path, config) == 0
    code, rapport = _ecarts_json(tmp_path, config, MACHINE / "releve", capsys)
    assert code == 0
    assert [e for e in rapport["ecarts"] if e["type"] == "releve_incomplet"] == []
