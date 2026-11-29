"""Doublure de `hermes`, pour éprouver la relève sans toucher un vrai Hermes.

Ce n'est pas une doublure de notre code : elle tient la place de Hermes, que les tests
rapides ne lancent pas (le vrai est éprouvé dans `test_essai_hermes_isole.py`). Elle écrit
les fichiers comme le code installé (v0.22.5) les écrit :
- `backup -o <dossier> --keep 0` : une archive zip de la racine, nommée
  `hermes-backup-<horodatage>.zip` (hermes_cli/backup.py:550-568) ;
- `-p P config set K V` : config.yaml du profil, valeur convertie (bool, nombre, liste ou table
  en YAML) (hermes_cli/config.py:3207-3241), copie `backups/config/config.yaml.good.<ts>`
  avant l'écriture (hermes_cli/config_backups.py:44-71) ;
- `profile describe P --text T` : `description` de profile.yaml (hermes_cli/profiles.py:959-972) ;
- `-p P cron pause|resume|edit|create|run|rm` : jobs.json sous la forme de create_job
  (cron/jobs.py:1868-1905), pause et reprise (cron/jobs.py:2128-2178), sérialisation
  (cron/jobs.py:1536-1538) ;
- `profile delete P -y` : le dossier du profil part ;
- `-p P gateway restart` : jamais joué, seulement noté.
- `config set` répond comme Hermes : « ✓ Set <clé> = <valeur> in <chemin> », la valeur d'une clé à
  forme de secret masquée en gardant quatre caractères de chaque bout (hermes_cli/config.py:
  3520-3526 ; agent/redact.py:646-654).
Chaque appel est noté (argv) dans DOUBLURE_JOURNAL. DOUBLURE_ECHEC fait échouer un appel
dont l'argv contient ce texte, en recopiant l'argv entier sur stderr (le pire cas : une erreur
qui redit la valeur) ; DOUBLURE_LENTE le fait durer 30 s (délai dépassé) ; DOUBLURE_TUER tue
net (SIGKILL) le processus qui l'a lancé.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import secrets
import shutil
import signal
import sys
import time
import zipfile
from pathlib import Path

import yaml


def _maintenant() -> str:
    return dt.datetime.now().astimezone().isoformat()


def _racine() -> Path:
    """La racine que nomme HERMES_HOME, comme `profile_root_for_env_home`
    (hermes_cli/profiles.py:2431-2439 de Hermes installé) : le grand-parent d'une valeur
    `<racine>/profiles/<nom>`, la valeur elle-même sinon. Correction du pilote le 12/11,
    pour que la doublure suive le vrai Hermes sous la garde de M10."""
    home = Path(os.environ["HERMES_HOME"])
    return home.parent.parent if home.parent.name == "profiles" else home


def _profil(nom: str) -> Path:
    return _racine() if nom == "default" else _racine() / "profiles" / nom


def _structuree(texte: str) -> bool:
    """`_looks_structured_value` (hermes_cli/config.py:3158-3176)."""
    if texte.lstrip()[:1] in ("[", "{"):
        return True
    if "\n" not in texte:
        return False
    for ligne in texte.splitlines():
        item = ligne.strip()
        if item == "-" or item.startswith("- "):
            return True
        tete, sep, _ = item.partition(": ")
        if sep and tete and " " not in tete and not tete.startswith("#"):
            return True
        if item.endswith(":") and " " not in item[:-1] and item[:-1]:
            return True
    return False


def _valeur(texte: str):
    """`_coerce_config_set_value` (config.py:3207-3241), hors des clés à défaut texte."""
    bas = texte.strip().lower()
    if bas in ("true", "false", "null"):
        return {"true": True, "false": False, "null": None}[bas]
    for convertir in (int, float):
        try:
            return convertir(texte)
        except ValueError:
            pass
    if not _structuree(texte):
        return texte
    ouverte = yaml.safe_load(texte)
    return ouverte if isinstance(ouverte, (list, dict)) else texte


# _is_secret_config_key de Hermes pour une clé pointée (hermes_cli/config.py:2952-2971).
_CLES_SECRETES = {
    "api_key", "apikey", "key", "token", "access_token", "refresh_token", "id_token", "secret",
    "client_secret", "password", "passwd", "authorization", "private_key", "bearer", "jwt",
}  # fmt: skip
_SUFFIXES_SECRETS = (
    "_api_key",
    "_token",
    "_secret",
    "_password",
    "_key",
    "_access_key",
)


def _affichage(cle: str, valeur):
    """La valeur que Hermes écrit à l'écho de `config set` (config.py:3520-3526)."""
    feuille = cle.rsplit(".", 1)[-1].lower().replace("-", "_")
    secrete = feuille in _CLES_SECRETES or feuille.endswith(_SUFFIXES_SECRETS)
    if not (secrete and isinstance(valeur, str) and valeur):
        return valeur
    return "***" if len(valeur) < 12 else f"{valeur[:4]}...{valeur[-4:]}"  # mask_secret


def config_set(profil: Path, cle: str, texte: str) -> None:
    chemin = profil / "config.yaml"
    sauvegardes = profil / "backups" / "config"
    sauvegardes.mkdir(parents=True, exist_ok=True)
    if chemin.exists():
        shutil.copy2(
            chemin, sauvegardes / f"config.yaml.good.{time.strftime('%Y%m%d-%H%M%S')}"
        )
    donnees = yaml.safe_load(chemin.read_text()) if chemin.exists() else {}
    noeud = donnees = donnees or {}
    parties = cle.split(".")
    for p in parties[:-1]:
        noeud = noeud.setdefault(p, {})
    noeud[parties[-1]] = valeur = _valeur(texte)
    chemin.write_text(yaml.safe_dump(donnees, sort_keys=False, allow_unicode=True))
    print(f"✓ Set {cle} = {_affichage(cle, valeur)} in {chemin}")


def _jobs(profil: Path) -> list[dict]:
    chemin = profil / "cron" / "jobs.json"
    return json.loads(chemin.read_text())["jobs"] if chemin.exists() else []


def _sauver(profil: Path, jobs: list[dict]) -> None:
    chemin = profil / "cron" / "jobs.json"
    chemin.parent.mkdir(exist_ok=True)
    texte = json.dumps(
        {"jobs": jobs, "updated_at": _maintenant()}, indent=2, ensure_ascii=False
    )
    chemin.write_text(texte, encoding="utf-8")


def _options(args: list[str]) -> tuple[list[str], dict[str, object]]:
    positions, options, i = [], {}, 0
    while i < len(args):
        a = args[i]
        if a in ("--paused", "-y", "--yes", "--no-agent"):
            options[a] = True
        elif a.startswith("-"):
            options.setdefault(a, [])
            options[a].append(args[i + 1])
            i += 1
        else:
            positions.append(a)
        i += 1
    return positions, options


def cron(profil: Path, action: str, args: list[str]) -> None:
    pos, opt = _options(args)
    jobs = _jobs(profil)
    if action == "create":
        ident = secrets.token_hex(6)
        paused = bool(opt.get("--paused"))
        jobs.append({
            "id": ident, "name": (opt.get("--name") or [None])[0],
            "prompt": pos[1] if len(pos) > 1 else "", "skills": [], "skill": None,
            "schedule": {"kind": "cron", "expr": pos[0], "display": pos[0]},
            "schedule_display": pos[0], "repeat": {"times": None, "completed": 0},
            "enabled": not paused, "state": "paused" if paused else "scheduled",
            "paused_at": _maintenant() if paused else None,
            "paused_reason": (opt.get("--paused-reason") or [None])[0] if paused else None,
            "created_at": _maintenant(), "next_run_at": None if paused else _maintenant(),
            "last_run_at": None, "deliver": (opt.get("--deliver") or [None])[0],
        })  # fmt: skip
        _sauver(profil, jobs)
        print(f"Created job: {ident}")
        return
    cible = next(j for j in jobs if j["id"] == pos[0])
    if action == "pause":
        cible.update(
            enabled=False, state="paused", paused_at=_maintenant(), paused_reason=None
        )
    elif action == "resume":
        cible.update(
            enabled=True, state="scheduled", paused_at=None, paused_reason=None
        )
        cible["next_run_at"] = cible.get("next_run_at") or _maintenant()
    elif action == "run":
        cible.update(enabled=True, state="scheduled", next_run_at=_maintenant())
    elif action == "edit":
        for option, champ in (
            ("--prompt", "prompt"),
            ("--name", "name"),
            ("--deliver", "deliver"),
        ):
            if option in opt:
                cible[champ] = opt[option][-1]
        if "--schedule" in opt:
            s = opt["--schedule"][-1]
            cible.update(
                schedule={"kind": "cron", "expr": s, "display": s}, schedule_display=s
            )
            if cible.get("state") != "paused":  # recalculé (cron/jobs.py:2063-2065)
                cible["next_run_at"] = _maintenant()
    elif action in ("rm", "remove", "delete"):
        jobs = [j for j in jobs if j["id"] != pos[0]]
    _sauver(profil, jobs)


def main(argv: list[str]) -> int:
    with open(os.environ["DOUBLURE_JOURNAL"], "a", encoding="utf-8") as f:
        f.write(
            json.dumps({"argv": argv, "home": os.environ.get("HERMES_HOME")}) + "\n"
        )
    echec = os.environ.get("DOUBLURE_ECHEC")
    if echec and any(echec in a for a in argv):
        print("échec simulé : " + " ".join(argv), file=sys.stderr)
        return 1
    lente = os.environ.get("DOUBLURE_LENTE")
    if lente and any(lente in a for a in argv):
        time.sleep(30)
    tuer = os.environ.get("DOUBLURE_TUER")
    if tuer and any(tuer in a for a in argv):
        os.kill(os.getppid(), signal.SIGKILL)  # la relève qui l'a lancée meurt net
        return 1
    profil = "default"
    if argv[:1] == ["-p"]:
        profil, argv = argv[1], argv[2:]
    commande, reste = argv[0], argv[1:]
    if commande == "backup":
        _, opt = _options(reste)
        dossier = Path(opt["-o"][0] if "-o" in opt else opt["--output"][0])
        nom = dossier / f"hermes-backup-{time.strftime('%Y-%m-%d-%H%M%S')}.zip"
        with zipfile.ZipFile(nom, "w") as z:
            z.writestr("racine.txt", str(_racine()))
        print(f"Backup complete: {nom}")
    elif commande == "config" and reste[0] == "set":
        config_set(_profil(profil), reste[1], reste[2])
    elif commande == "profile" and reste[0] == "describe":
        _, opt = _options(reste[2:])
        chemin = _profil(reste[1]) / "profile.yaml"
        meta = yaml.safe_load(chemin.read_text()) if chemin.exists() else {}
        meta.update(description=opt["--text"][0], description_auto=False)
        chemin.write_text(yaml.safe_dump(meta, sort_keys=False, allow_unicode=True))
    elif commande == "profile" and reste[0] == "delete":
        shutil.rmtree(_profil(reste[1]))
    elif commande == "cron":
        cron(_profil(profil), reste[0], reste[1:])
    elif commande == "gateway":
        print("doublure : passerelle jamais jouée")
    else:
        print(f"doublure : commande inconnue {argv}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
