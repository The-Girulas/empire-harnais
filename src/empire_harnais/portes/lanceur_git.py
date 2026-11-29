"""`git` vu de la porte du Tableau : ce qu'il lance de lui-même (W1, R02).

git lance des commandes shell écrites hors de la ligne de commande (git-config(1)) :
- un alias qui commence par `!` (« alias.* ») : `git -c alias.x='!…' x`, ou un alias de
  `.git/config`, de `~/.gitconfig` ou de `$XDG_CONFIG_HOME/git/config` ;
- les clés qui portent une commande (`core.pager`, `core.editor`, `core.sshCommand`,
  `core.fsmonitor`, `sequence.editor`, `diff.external`, `gpg.program`, `pager.<cmd>`,
  `diff.<pilote>.textconv`, `filter.<pilote>.clean|smudge|process`, `merge.<pilote>.driver`,
  `credential.helper` qui commence par `!`) ;
- les crochets exécutables de `.git/hooks/` ou de `core.hooksPath` (githooks(5)).
La porte rend ces commandes au juge, et lit chaque crochet comme un script lancé lui-même.
Restent hors de portée, écrits comme limites : `include.path` et `includeIf` des fichiers de
configuration, les variables `GIT_CONFIG_*` et `--config-env`.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .cibles import Cible, Commande, Trouve
from .lanceur_make import valeur_d_option

CLES_COMMANDE = re.compile(
    r"^(core\.(pager|editor|sshcommand|fsmonitor|askpass)|sequence\.editor|diff\.external"
    r"|gpg\.program|gpg\.\w+\.program|pager\.[^.]+|diff\.[^.]+\.(textconv|command)"
    r"|filter\.[^.]+\.(clean|smudge|process)|merge\.[^.]+\.driver)$"
)
VALEURS_GLOBALES = (
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--exec-path",
    "--config-env",
)
SECTION = re.compile(
    r'^\s*\[\s*([A-Za-z0-9.-]+)(?:\s+"((?:[^"\\]|\\.)*)")?\s*\]\s*(.*)$'
)
ENTREE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9-]*)\s*(?:=\s*(.*))?$")


def _sans_guillemets(valeur: str) -> str:
    valeur = re.sub(r"\s[#;].*$", "", valeur.strip())
    if len(valeur) >= 2 and valeur[0] == valeur[-1] == '"':
        valeur = valeur[1:-1]
    return valeur.replace('\\"', '"').replace("\\\\", "\\")


def lire_config(texte: str) -> list[tuple[str, str]]:
    """Les entrées (`section.sous-section.clé` en minuscules sauf la sous-section, valeur)."""
    entrees: list[tuple[str, str]] = []
    section = ""
    for ligne in texte.splitlines():
        if ligne.lstrip().startswith(("#", ";")):
            continue
        if m := SECTION.match(ligne):
            section = m.group(1).lower() + (f".{m.group(2)}" if m.group(2) else "")
            ligne = m.group(3)
        if (m := ENTREE.match(ligne)) and section:
            entrees.append(
                (
                    f"{section}.{m.group(1).lower()}",
                    _sans_guillemets(m.group(2) or "true"),
                )
            )
    return entrees


def _options(
    args: list[str], cwd: Path
) -> tuple[Path, list[tuple[str, str]], list[str]]:
    """Le dossier (`-C`), les paires de `-c`, et la commande et ses arguments."""
    dossier, paires, i = cwd, [], 0
    while i < len(args) and args[i].startswith("-"):
        d, pas = valeur_d_option(args, i, "-C", ())
        c, pas_c = valeur_d_option(args, i, "-c", ())
        if d is not None:
            dossier, i = dossier / os.path.expanduser(d), i + pas
        elif c is not None:
            cle, _, valeur = c.partition("=")
            paires.append((cle.lower(), valeur if "=" in c else "true"))
            i += pas_c
        else:
            i += 2 if args[i] in VALEURS_GLOBALES else 1
    return dossier, paires, args[i:]


def _depot(dossier: Path) -> Path | None:
    """Le dossier git du dépôt qui contient `dossier` (`.git`, ou le fichier `gitdir:`)."""
    for d in [dossier, *dossier.parents]:
        point = d / ".git"
        if point.is_dir():
            return point
        if point.is_file():
            try:
                texte = point.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
            if texte.startswith("gitdir:"):
                return (d / texte[7:].strip()).resolve()
    return None


def _configs(ctx, depot: Path | None) -> list[Path]:
    maison = Path(ctx.environ.get("HOME") or os.path.expanduser("~"))
    xdg = ctx.environ.get("XDG_CONFIG_HOME") or str(maison / ".config")
    fichiers = [maison / ".gitconfig", Path(xdg) / "git" / "config"]
    return fichiers + ([depot / "config"] if depot else [])


def _commandes(
    paires: list[tuple[str, str]], commande: list[str], origine: str
) -> list[Commande]:
    sous = commande[0].lower() if commande else ""
    trouvees = []
    for cle, valeur in paires:
        if cle == f"alias.{sous}" and valeur.startswith("!"):
            trouvees.append(Commande(f"git {origine} {cle}", valeur[1:], valeur))
        elif cle.startswith("alias.") and valeur.startswith("!") and origine == "-c":
            trouvees.append(Commande(f"git -c {cle}", valeur[1:], valeur))
        elif CLES_COMMANDE.match(cle) or (
            cle == "credential.helper" and valeur.startswith("!")
        ):
            trouvees.append(
                Commande(f"git {origine} {cle}", valeur.lstrip("!"), valeur)
            )
    return trouvees


def _crochets(dossier: Path) -> list[Cible]:
    try:
        noms = sorted(os.listdir(dossier))
    except OSError:
        return []
    return [
        Cible(str(dossier / n), None)
        for n in noms
        if not n.endswith(".sample")
        and (dossier / n).is_file()
        and os.access(dossier / n, os.X_OK)
    ]


def lancer(ctx, args: list[str]) -> Trouve:
    """Ce que `git args` lance de lui-même : alias `!`, commandes de configuration, crochets."""
    dossier, paires, commande = _options(args, ctx.cwd)
    depot = _depot(dossier)
    commandes = _commandes(paires, commande, "-c")
    lues: list[
        tuple[str, str]
    ] = []  # globale, puis XDG, puis le dépôt : la dernière gagne
    manques: list[str] = []
    for fichier in _configs(ctx, depot):
        if not fichier.is_file():
            continue
        texte, manque = ctx.lire_texte(fichier)
        if manque:
            manques.append(f"git : {fichier.name} {manque}")
            continue
        entrees = lire_config(texte or "")
        lues += entrees
        commandes += _commandes(entrees, commande, fichier.name)
    crochets = dict(lues + paires).get("core.hookspath")
    if crochets:
        base = depot.parent if depot else dossier
        crochets_dir = base / os.path.expanduser(crochets)
    else:
        crochets_dir = depot / "hooks" if depot else None
    cibles = _crochets(crochets_dir) if crochets_dir else []
    return Trouve(
        cibles=tuple(cibles), commandes=tuple(commandes), manques=tuple(manques)
    )
