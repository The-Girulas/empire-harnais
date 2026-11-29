"""patch : il lit ses cibles dans son diff (seconde reprise de W4b, voie (a)).

patch 2.0-12u11-Apple (`man patch`, ce Mac, 29 octobre 2026) : `patch [options] [origfile
[patchfile]]` ; « If patchfile is omitted, or is a hyphen, the patch will be read from the
standard input » ; `-i patchfile` le nomme aussi. Les fichiers qu'il écrit sont nommés dans le
diff, relatifs au dossier courant ou à `-d directory`. Essai du 29 octobre (`[source privée]
reprise-w4b2/preuves-w4b2.txt`, cas 4) : `printf -- '--- <f>\\n+++ <f>\\n…' | patch -p0` a
modifié <f> par son chemin absolu, et la forme relative dans le dossier courant.

Le garde juge donc comme un interpréteur : sans fichier de diff dans les mots, le diff est
ailleurs dans le texte (tuyau, `<<<`) et la commande est jugée sur le texte entier ; sinon sur
ses mots. Le dossier où il travaille (`-d`, sinon le dossier courant), le fichier d'origine,
`-o`, `-r` et `-B` sont des écritures. Le contenu d'un diff lu dans un fichier (`-i f`, `< f`)
n'est pas lu : c'est la voie « script écrit puis lancé ».
"""

from __future__ import annotations

from empire_harnais.garde.bash_interpretes import entree_standard
from empire_harnais.garde.bash_lectures import abrege
from empire_harnais.garde.bash_outils import Contexte, inconnue, mots
from empire_harnais.garde.regles import Action

# Les options à valeur, courtes et longues (`man patch`) ; les longues s'abrègent (getopt_long).
_VALEURS = "BDdgFioprVxYz"
_LONGUES = {
    "--prefix": "B", "--ifdef": "D", "--directory": "d", "--get": "g", "--fuzz": "F",
    "--input": "i", "--output": "o", "--strip": "p", "--reject-file": "r",
    "--version-control": "V", "--debug": "x", "--basename-prefix": "Y", "--suffix": "z",
    "--quoting-style": "q",
}  # fmt: skip
_ECRITES = "orB"


def _longue(nom: str) -> str | None:
    """La lettre d'une option longue à valeur, entière ou abrégée ; None sinon."""
    trouvees = [
        lettre for longue, lettre in _LONGUES.items() if abrege(nom, mots(longue))
    ]
    return trouvees[0] if trouvees else None


def lire_patch(args: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """(les valeurs des options, par lettre ; les positionnels)."""
    valeurs: dict[str, list[str]] = {}
    pos: list[str] = []
    i = 0
    while i < len(args):
        a, suivant = args[i], args[i + 1 : i + 2]
        lettre, val, pris = None, "", 0
        if a == "--":
            return valeurs, pos + args[i + 1 :]
        if a.startswith("--"):
            nom, egal, val = a.partition("=")
            lettre = _longue(nom)
            if lettre and not egal:
                val, pris = (suivant or [""])[0], min(1, len(suivant))
        elif a.startswith("-") and a != "-":
            for k, c in enumerate(a[1:], start=1):
                if c in _VALEURS:
                    lettre, val = c, a[k + 1 :] or (suivant or [""])[0]
                    pris = 0 if a[k + 1 :] else min(1, len(suivant))
                    break
        else:
            pos.append(a)
        if lettre:
            valeurs = {**valeurs, lettre: valeurs.get(lettre, []) + [val]}
        i += 1 + pris
    return valeurs, pos


def patch(args: list[str], ctx: Contexte, docs: list[str]) -> list[Action]:
    valeurs, pos = lire_patch(args)
    diffs = valeurs.get("i", []) + pos[1:2]
    sur_entree = not diffs or any(entree_standard(d) for d in diffs)
    dossier = (valeurs.get("d") or ["."])[-1]
    ecrits = [dossier] + pos[:1] + [v for c in _ECRITES for v in valeurs.get(c, [])]
    actions = [ctx.cible(f, "patch") for f in ecrits if f and f != "-"]
    if sur_entree:
        return actions + inconnue("patch", ["patch", ctx.texte], docs, ctx)
    return actions + inconnue("patch", ["patch", *args], docs, ctx)
