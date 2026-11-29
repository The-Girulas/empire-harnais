"""Ce qui lance une autre commande sans écrire soi-même : sudo, env, rtk, nohup… (A4, W4b).

Le garde retire ces préfixes pour juger la commande qu'ils lancent. Depuis W4b, rien n'est
retiré sans être lu :
- `env` (macOS 14.8.4, `man env` : `env [-0iv] [-u name] [-P altpath] [-S string]
  [name=value ...] utility`) : ses affectations sont rendues pour être jugées
  (`bash_affectations`) ; `-S string` coupe la chaîne en mots, qui forment la commande (essai
  du 29 octobre 2026 : `env -S "touch <f>"` a créé <f>, `[source privée]
  preuves-w4b.txt`, cas 2) ; `-u`, `-P`, `-C` prennent une valeur.
- `sudo` (`man sudo`) : `-e` (sudoedit) écrit les fichiers qu'il nomme ; `-s` ou `-i` sans
  commande ouvre un shell qui lit l'entrée standard ; `-C -D -g -h -p -R -r -T -t -U -u`
  prennent une valeur. Sur ce Mac, sudo demande un mot de passe (« a password is required ») :
  ces formes ne passent pas sans le Monarque, le garde les lit quand même.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable

from empire_harnais.garde.bash_affectations import AFFECTATION
from empire_harnais.garde.bash_ecrivains import MOTS_CLES
from empire_harnais.garde.bash_outils import apres_options, mots

PREFIXES = mots(
    "sudo doas nohup time command builtin exec nice timeout stdbuf caffeinate"
)
PREFIXES_VALEURS = mots("-n -u -g -k -s -C -i -o -e")
_ENV_VALEURS = "uPSC"
_ENV_LONGUES = mots("--unset --chdir --split-string")
_SUDO_VALEURS = "CDghpRrTtUu"
_SUDO_LONGUES = mots("--close-from --chdir --group --host --prompt --chroot --role")
_SUDO_LONGUES |= mots("--command-timeout --type --other-user --user")
# Deux lanceurs de macOS (`man arch`, `man xcrun`) : `arch [-arch nom] [-d var] [-e var=val]
# [-x86_64|-arm64…] prog`, et `xcrun [--sdk nom] [--toolchain nom] outil` (`-f`/`--find` ne
# fait que chercher l'outil, sans le lancer).
LANCEURS = mots("arch xcrun")
_LANCEUR_VALEURS = {
    "arch": mots("-arch -d -e"),
    "xcrun": mots("-sdk --sdk -toolchain --toolchain"),
}
# Les lanceurs de paquets (seconde reprise de W4b, manque 5) : `uvx` (uv 0.10.9, `uvx --help`),
# `npx` (npm 11.19.0, `npx --help`), `bunx`, `bun x` et `deno x` (bun 1.4.0, deno 2.9.6) lancent
# la commande qu'on leur nomme, prise dans un paquet (`python@3.12`, `node@20`) ; `npx -c|--call
# '<ligne>'` lance une ligne de shell. Essai du 29 octobre 2026 (`[source privée]
# preuves-w4b2.txt`, cas 5) : `… | uvx --offline python` et `… | npx --offline node` ont écrit
# leur témoin. La commande lancée est jugée comme si elle était écrite seule.
PAQUETS = mots("uvx npx bunx")
LANCEURS |= PAQUETS
_PAQUET_VALEURS = {
    "uvx": mots(
        "--from -w --with --with-editable --with-requirements -c --constraints -b"
    )
    | mots(
        "--build-constraints --overrides --env-file --python-platform --torch-backend"
    )
    | mots("--index --default-index -i --index-url --extra-index-url -f --find-links")
    | mots("--index-strategy --keyring-provider -P --upgrade-package --resolution")
    | mots("--prerelease --fork-strategy --exclude-newer --exclude-newer-package")
    | mots("--no-sources-package --reinstall-package --link-mode -C --config-setting")
    | mots("--config-settings-package --no-build-isolation-package --no-build-package")
    | mots("--no-binary-package --cache-dir --refresh-package -p --python --color")
    | mots("--allow-insecure-host --directory --project --config-file"),
    "npx": mots("-p --package -w --workspace --allow-scripts"),
    "bunx": mots("-p --package"),
}
_VERSION = re.compile(r"[@=<>~!]")


def sans_prefixes(
    mots_: list[str], nom_de: Callable[[str], str]
) -> tuple[list[str], list[str]]:
    """(la commande lancée, les affectations posées par `env`)."""
    affectations: list[str] = []
    while mots_:
        nom = nom_de(mots_[0])
        if nom in MOTS_CLES:
            mots_ = mots_[1:]
        elif nom == "sudo":
            mots_ = _sudo(mots_[1:])
        elif nom in PREFIXES:
            mots_ = apres_options(mots_[1:], PREFIXES_VALEURS)
            if nom == "timeout" and mots_:
                mots_ = mots_[1:]
        elif nom == "env":
            mots_, posees = _env(mots_[1:])
            affectations += posees
        elif nom == "rtk":
            mots_ = mots_[2:] if mots_[1:2] == ["proxy"] else mots_[1:]
        elif nom in PAQUETS:
            mots_ = _paquet(nom, mots_[1:])
        elif nom in ("bun", "deno") and mots_[1:2] == ["x"]:
            mots_ = _paquet("bunx", mots_[2:])
        elif nom in LANCEURS:
            mots_ = _lanceur(nom, mots_[1:])
        else:
            return mots_, affectations
    return mots_, affectations


def _env(args: list[str]) -> tuple[list[str], list[str]]:
    """(la commande, les affectations) d'`env` ; `-S` remplace sa chaîne par ses mots."""
    affectations: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        nom, egal, valeur = a.partition("=")
        if a == "--":
            return args[i + 1 :], affectations
        if a.startswith("--") and nom in _ENV_LONGUES:
            pris = 0 if egal else 1
            valeur = valeur if egal else "".join(args[i + 1 : i + 2])
        elif a.startswith("-") and len(a) > 1 and a[1] in _ENV_VALEURS:
            nom, pris = a[:2], 0 if len(a) > 2 else 1
            valeur = a[2:] or "".join(args[i + 1 : i + 2])
        elif a.startswith("-") and a != "-":
            i += 1
            continue
        elif AFFECTATION.match(a):
            affectations.append(a)
            i += 1
            continue
        else:
            return args[i:], affectations
        if nom in ("-S", "--split-string"):
            args = args[:i] + _couper(valeur) + args[i + 1 + pris :]
            continue
        i += 1 + pris
    return [], affectations


def _lanceur(nom: str, args: list[str]) -> list[str]:
    """La commande qu'`arch` ou `xcrun` lance ; aucune pour `xcrun -f|--find`."""
    if nom == "xcrun" and {"-f", "--find"} & set(args):
        return []
    return apres_options(args, _LANCEUR_VALEURS[nom])


def _paquet(nom: str, args: list[str]) -> list[str]:
    """La commande qu'un lanceur de paquets lance, sans la version de son paquet ; `sh -c
    '<ligne>'` pour `npx -c|--call`."""
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        option, egal, valeur = args[i].partition("=")
        if option == "--":
            i += 1
            break
        if nom == "npx" and option in ("-c", "--call"):
            return ["sh", "-c", valeur if egal else "".join(args[i + 1 : i + 2])]
        i += 2 if option in _PAQUET_VALEURS[nom] and not egal else 1
    reste = args[i:]
    if not reste:
        return []
    tete = "@" if reste[0].startswith("@") else ""
    return [tete + _VERSION.split(reste[0][len(tete) :], maxsplit=1)[0]] + reste[1:]


def _couper(chaine: str) -> list[str]:
    try:
        return shlex.split(chaine)
    except ValueError:
        return chaine.split()


def _sudo(args: list[str]) -> list[str]:
    """La commande que sudo lance : `sudoedit <fichiers>` pour `-e`, `sh -s` pour un shell
    sans commande, sinon la suite."""
    edite = shell = False
    i = 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        a = args[i]
        if a == "--":
            i += 1
            break
        if a.startswith("--"):
            nom, egal, _ = a.partition("=")
            edite = edite or nom == "--edit"
            shell = shell or nom in ("--shell", "--login")
            i += 2 if nom in _SUDO_LONGUES and not egal else 1
            continue
        pris = 0
        for k, lettre in enumerate(a[1:], start=1):
            edite = edite or lettre == "e"
            shell = shell or lettre in "si"
            if lettre in _SUDO_VALEURS:
                pris = 0 if a[k + 1 :] else 1
                break
        i += 1 + pris
    reste = args[i:]
    if edite:
        return ["sudoedit"] + reste
    return ["sh", "-s"] if shell and not reste else reste
