"""Enregistre les fixtures réelles de Pulse depuis la machine (lecture seule).

    uv run --no-sync python tests/pulse/enregistrer.py [--j0 <inventaire-pulse.md>] [--explications <f>] [--parties code,scripts]

Ne garde que des champs listés, masqués : aucun prompt, aucune origine, aucune valeur de
variable, aucune cible de livraison au-delà de la plateforme, aucun jeton. Écrit sous
`tests/pulse/donnees/machine/` : l'arbre Hermes réduit, les plists réduits (un plist que
plistlib refuse est relu par plutil et garde son défaut de syntaxe), la crontab, des extraits
du code installé à numéros de ligne conservés, les verrous des backends du Desktop, le relevé
brut (`releve/`), l'extrait de J0, les explications. `--parties` n'en refait qu'une partie.
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import shutil
import sys
from pathlib import Path
from xml.parsers.expat import ExpatError

import yaml

from empire_harnais import config
from empire_harnais.pulse import reglages as rg
from empire_harnais.pulse import releve as releve_mod
from empire_harnais.pulse.masque import masquer_cible, masquer_texte
from empire_harnais.pulse.recenser import lire_crontab
from empire_harnais.pulse.src_launchd import lire_par_plutil

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extraits

ICI = Path(__file__).resolve().parent
PARTIES = ("hermes", "plists", "code", "desktop", "scripts", "crontab", "releve", "j0")
CHAMPS_JOB = ("id", "name", "schedule", "schedule_display", "enabled", "state", "paused_at", "no_agent",
              "script", "monitor_script", "monitor_url", "model", "provider", "skills", "skill", "workdir")  # fmt: skip
CLES_PLIST = (
    "Label",
    "RunAtLoad",
    "KeepAlive",
    "StartInterval",
    "StartCalendarInterval",
    "WatchPaths",
    "QueueDirectories",
    "Disabled",
)


def _job(job: dict, motifs: list[str]) -> dict:
    garde = {k: job[k] for k in CHAMPS_JOB if k in job}
    garde["deliver"] = masquer_cible(job.get("deliver"))
    return garde


def _config(dossier: Path) -> dict:
    with open(dossier / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    sortie: dict = {}
    modele = cfg.get("model")
    if isinstance(modele, dict) and modele.get("default"):
        sortie["model"] = {"default": modele["default"]}
    elif isinstance(modele, str):
        sortie["model"] = modele
    for cle in ("kanban", "curator"):
        if isinstance(cfg.get(cle), dict):
            sortie[cle] = {
                k: v
                for k, v in cfg[cle].items()
                if isinstance(v, (bool, int, float)) or v is None
            }
    wh = (
        ((cfg.get("platforms") or {}).get("webhook") or {})
        if isinstance(cfg.get("platforms"), dict)
        else {}
    )
    if wh:
        routes = (wh.get("extra") or {}).get("routes") or {}
        sortie["platforms"] = {
            "webhook": {
                "enabled": bool(wh.get("enabled")),
                "extra": {"routes": {r: {} for r in routes}},
            }
        }
    return sortie


def _extrait_script(source: Path, cible: Path, reglages: dict) -> None:
    extraits.extrait_script(
        source,
        cible,
        rg.v(reglages, "motifs_modele", []) or [],
        rg.v(reglages, "motifs_chaines", []) or [],
        rg.motifs_secrets(reglages),
    )


def arbre_hermes(reglages: dict, sortie: Path) -> None:
    secrets = rg.motifs_secrets(reglages)
    racine = rg.dossier_hermes(reglages)
    for profil, dossier in rg.profils(reglages).items():
        cible = (
            sortie / "hermes"
            if profil == "default"
            else sortie / "hermes" / "profiles" / profil
        )
        (cible / "cron").mkdir(parents=True, exist_ok=True)
        jobs_fichier = dossier / "cron" / "jobs.json"
        jobs = (
            json.loads(jobs_fichier.read_text(encoding="utf-8")).get("jobs", [])
            if jobs_fichier.is_file()
            else []
        )
        (cible / "cron" / "jobs.json").write_text(
            json.dumps(
                {"jobs": [_job(j, secrets) for j in jobs]}, ensure_ascii=False, indent=1
            )
            + "\n"
        )
        (cible / "config.yaml").write_text(
            yaml.safe_dump(_config(dossier), allow_unicode=True, sort_keys=True)
        )
        for job in jobs:
            for nom in {job.get("script"), job.get("monitor_script")} - {None}:
                _extrait_script(
                    dossier / "scripts" / nom, cible / "scripts" / nom, reglages
                )
    etat = json.loads((racine / "gateway_state.json").read_text(encoding="utf-8"))
    plateformes = {
        k: {"state": (v or {}).get("state")}
        for k, v in (etat.get("platforms") or {}).items()
    }
    (sortie / "hermes" / "gateway_state.json").write_text(
        json.dumps({"platforms": plateformes}, indent=1) + "\n"
    )
    if (racine / "kanban.db").is_file():
        (sortie / "hermes" / "kanban.db").write_text(
            ""
        )  # seule l'existence compte (board default)
    for fiche in sorted((racine / "kanban" / "boards").glob("*/board.json")):
        meta = json.loads(fiche.read_text(encoding="utf-8"))
        cible = (
            sortie / "hermes" / "kanban" / "boards" / fiche.parent.name / "board.json"
        )
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(
            json.dumps(
                {"slug": meta.get("slug"), "archived": bool(meta.get("archived"))}
            )
            + "\n"
        )


def _reduire(d: dict, secrets: list[str]) -> dict:
    reduit = {k: d[k] for k in CLES_PLIST if k in d}
    args = d.get("ProgramArguments") or ([d["Program"]] if d.get("Program") else [])
    reduit["ProgramArguments"] = [masquer_texte(str(a), secrets) for a in args]
    if d.get("EnvironmentVariables"):
        reduit["EnvironmentVariables"] = {
            k: "<masqué>" for k in d["EnvironmentVariables"]
        }
    return reduit


def _defaut_reproduit(original: bytes, xml: bytes) -> bytes:
    """Le plist réduit, avec le défaut qui fait refuser l'original par expat (pas par plutil)."""
    if b'.dtd"\\>' in original[:400]:
        return xml.replace(b'.dtd">', b'.dtd"\\>', 1)
    commentaire = b"<!-- defaut d'origine reproduit : un double tiret -- dans un commentaire -->\n"
    return xml.replace(b"<dict>", b"<dict>\n" + commentaire, 1)


def _plist_reduit(f: Path, secrets: list[str]) -> bytes:
    try:
        with open(f, "rb") as h:
            return plistlib.dumps(_reduire(plistlib.load(h), secrets))
    except (OSError, ValueError, plistlib.InvalidFileException, ExpatError):
        pass
    d = lire_par_plutil(f)
    if d is None:
        return "plist illisible à l'enregistrement (contenu non recopié)\n".encode()
    return _defaut_reproduit(f.read_bytes(), plistlib.dumps(_reduire(d, secrets)))


def plists(reglages: dict, sortie: Path) -> None:
    secrets = rg.motifs_secrets(reglages)
    for brut, nom in zip(
        rg.dossiers_launchd(reglages),
        ("LaunchAgents", "LaunchAgents-systeme", "LaunchDaemons"),
    ):
        dossier = rg.developper(brut)
        if not dossier.is_dir():
            continue
        fichiers = [f for f in dossier.iterdir() if f.is_file()] + [
            f
            for d in dossier.iterdir()
            if d.is_dir()
            for f in d.iterdir()
            if f.is_file()
        ]
        for f in fichiers:
            if not (f.name.endswith(".plist") or f.name.endswith(".disabled")):
                continue
            cible = sortie / "launchd" / nom / f.relative_to(dossier)
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(_plist_reduit(f, secrets))
            os.utime(cible, (f.stat().st_mtime, f.stat().st_mtime))


def code(reglages: dict, sortie: Path) -> None:
    """Extraits du code installé, numéros de ligne conservés (tests/pulse/extraits.py)."""
    source = rg.dossier_code(reglages)
    tampon = json.loads((source / "install-stamp.json").read_text(encoding="utf-8-sig"))
    cible = sortie / "hermes-agent"
    if cible.exists():
        shutil.rmtree(cible)
    cible.mkdir(parents=True)
    (cible / "install-stamp.json").write_text(
        json.dumps({k: tampon.get(k) for k in ("baseVersion", "commit")}) + "\n"
    )
    ecrits = extraits.ecrire_code(source, cible, reglages["pulse"])
    (cible / "LISEZMOI.md").write_text(
        f"Extraits de hermes-agent v{tampon.get('baseVersion')} (commit {str(tampon.get('commit'))[:10]}),"
        " enregistrés par tests/pulse/enregistrer.py.\n\nChaque `<fichier>.txt` garde à leur numéro"
        " d'origine les lignes que Pulse lit (signatures, constantes, appels de tâches, bloc des"
        " corvées, motifs déclarés) ; les autres lignes sont vidées.\n\n"
        + "".join(f"- `{e}`\n" for e in ecrits),
        encoding="utf-8",
    )


def desktop(reglages: dict, sortie: Path) -> None:
    """Les verrous des backends du Desktop : profil, pid, démarrage ; jamais les jetons."""
    racine = rg.dossier_hermes(reglages)
    cible = sortie / "hermes" / "desktop-ssh"
    if cible.exists():
        shutil.rmtree(cible)
    for fiche in sorted((racine / "desktop-ssh").glob("*/backend.lock.json")):
        meta = json.loads(fiche.read_text(encoding="utf-8"))
        garde = {k: meta.get(k) for k in ("profile", "pid", "startedAt")}
        (cible / fiche.parent.name).mkdir(parents=True, exist_ok=True)
        (cible / fiche.parent.name / "backend.lock.json").write_text(
            json.dumps(garde) + "\n"
        )


def scripts_externes(reglages: dict, sortie: Path) -> None:
    for script in (
        "~/src/Officine/messager/mail_watch.py",
        "~/src/Officine/messager/empire_digest.py",
        "~/src/watchdog.sh",
    ):
        nom = Path(script).name
        _extrait_script(
            rg.developper(script), sortie / "scripts-externes" / nom, reglages
        )


def scripts_hermes(reglages: dict, sortie: Path) -> None:
    """Réécrit les extraits des scripts de routines déjà enregistrés (sans toucher jobs.json)."""
    for profil, dossier in rg.profils(reglages).items():
        cible = (
            sortie / "hermes"
            if profil == "default"
            else sortie / "hermes" / "profiles" / profil
        )
        for extrait in (
            sorted((cible / "scripts").glob("*"))
            if (cible / "scripts").is_dir()
            else []
        ):
            _extrait_script(dossier / "scripts" / extrait.name, extrait, reglages)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--j0", default="[source privée]")
    p.add_argument(
        "--explications", default="[source privée]"
    )
    p.add_argument("--sortie", default=str(ICI / "donnees" / "machine"))
    p.add_argument(
        "--parties",
        default=",".join(PARTIES),
        help="parties à réenregistrer, séparées par des virgules : "
        + ", ".join(PARTIES),
    )
    args = p.parse_args(argv)
    parties = set(args.parties.split(","))
    reglages = config.charger()
    sortie = Path(args.sortie)
    if parties >= set(PARTIES) and sortie.exists():
        shutil.rmtree(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    if "hermes" in parties:
        arbre_hermes(reglages, sortie)
    if "plists" in parties:
        plists(reglages, sortie)
    if "code" in parties:
        code(reglages, sortie)
    if "desktop" in parties:
        desktop(reglages, sortie)
    if "scripts" in parties:
        scripts_externes(reglages, sortie)
        scripts_hermes(reglages, sortie)
    if "crontab" in parties:
        (sortie / "crontab.txt").write_text(
            masquer_texte(lire_crontab(), rg.motifs_secrets(reglages))
        )
    if "releve" in parties:
        releve_mod.enregistrer(releve_mod.capturer(reglages), sortie / "releve")
    if "j0" in parties:
        j0 = rg.developper(args.j0).read_text(encoding="utf-8").splitlines()
        debut, fin = (
            j0.index("## 3. Les routines Hermes"),
            j0.index("## 6. La mécanique interne de la passerelle"),
        )
        (sortie / "j0-extrait.md").write_text(
            "\n".join(j0[:5] + [""] + j0[debut:fin]) + "\n", encoding="utf-8"
        )
        shutil.copy(rg.developper(args.explications), sortie / "explications.yaml")
    print(f"fixtures enregistrées : {sortie} ({', '.join(sorted(parties))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
