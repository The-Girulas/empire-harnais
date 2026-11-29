"""Ce qu'un script réveille : un modèle, directement, ou une chaîne (une carte du Tableau).

Un motif (`pulse.motifs_modele`, `pulse.motifs_chaines`) ne compte comme appel que s'il est
pris dans une commande :
- Python, lu par `ast` : une liste ou un tuple de chaînes et de noms (un argv), ou le texte
  passé à `os.system` / `subprocess.*`, ou l'argument de `sh -c` dans un argv ;
- shell : chaque ligne découpée par `shlex` (un argument qui contient un blanc est un texte) ;
- tout autre fichier, ou un Python illisible : le texte normalisé entier, compté comme appel.
Un motif trouvé dans un autre texte (une consigne pour l'agent, une docstring) est « cité ».
Dans un argv, un nom de variable s'écrit `<nom>` : `hermes -p <profile> chat`.
Le texte du script n'est jamais recopié, seulement le motif trouvé et sa source.
"""

from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path
from typing import Any

TAILLE_MAX = 2_000_000
NORMALISER = re.compile(r"[\"'\[\],()]")
PROFIL = re.compile(r"(?:^|\s)(?:-p|--profile)[\s=]+(\S+)")
SHELLS = ("sh", "bash", "zsh")
EXECUTEURS = {
    "system",
    "run",
    "Popen",
    "call",
    "check_call",
    "check_output",
    "getoutput",
}
SUFFIXES_SHELL = (".sh", ".bash", ".zsh")


def texte_normalise(texte: str) -> str:
    """Guillemets, virgules, crochets et parenthèses ôtés ; blancs réduits à une espace."""
    return " ".join(NORMALISER.sub(" ", texte).split())


def _profil(motif: str) -> str | None:
    m = PROFIL.search(motif)
    return m.group(1) if m else None


def _chercher(
    texte: str,
    direct: bool,
    source: str,
    motifs: list[str],
    chaines: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    sortie = []
    for motif in motifs:
        for m in re.finditer(motif, texte):
            trouve = " ".join(m.group(0).split()[:8])
            sortie.append({"motif": trouve, "profil": _profil(trouve), "direct": direct,
                           "chaine": None, "source": source})  # fmt: skip
    for c in chaines:
        for m in re.finditer(str(c.get("motif") or "(?!)"), texte):
            trouve = " ".join(m.group(0).split()[:8])
            sortie.append({"motif": trouve, "profil": _profil(trouve), "direct": direct,
                           "chaine": c.get("chaine"), "source": source})  # fmt: skip
    return sortie


# ---------------------------------------------------------------- Python


def _jeton(noeud: ast.AST) -> str:
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return "<texte>" if any(c.isspace() for c in noeud.value) else noeud.value
    if isinstance(noeud, ast.Name):
        return f"<{noeud.id}>"
    return "<expr>"


def _argv_shell(elements: list[ast.AST]) -> list[ast.AST]:
    """Dans `[..., "sh", "-c", "commande"]`, la commande est un appel, pas une citation."""
    sortie = []
    for i, e in enumerate(elements[:-1]):
        precedent = elements[i - 1] if i else None
        if (
            isinstance(e, ast.Constant) and e.value == "-c"
            and isinstance(precedent, ast.Constant)
            and str(precedent.value).rsplit("/", 1)[-1] in SHELLS
        ):  # fmt: skip
            sortie.append(elements[i + 1])
    return sortie


def _commandes_texte(arbre: ast.AST) -> set[int]:
    """Les chaînes passées comme commande : os.system("..."), subprocess.run("...", shell=True)."""
    ids: set[int] = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and n.args:
            nom = getattr(n.func, "attr", None) or getattr(n.func, "id", None)
            if nom in EXECUTEURS and isinstance(
                n.args[0], (ast.Constant, ast.JoinedStr)
            ):
                ids.add(id(n.args[0]))
        if isinstance(n, (ast.List, ast.Tuple)):
            ids.update(id(x) for x in _argv_shell(list(n.elts)))
    return ids


def _texte_de(noeud: ast.AST) -> str | None:
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return noeud.value
    if isinstance(noeud, ast.JoinedStr):
        return "".join(
            v.value if isinstance(v, ast.Constant) else "<expr>" for v in noeud.values
        )
    return None


def _python(
    source: str, motifs: list[str], chaines: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    arbre = ast.parse(source)
    commandes = _commandes_texte(arbre)
    internes = {
        id(v) for n in ast.walk(arbre) if isinstance(n, ast.JoinedStr) for v in n.values
    }
    sortie: list[dict[str, Any]] = []
    for n in ast.walk(arbre):
        if isinstance(n, (ast.List, ast.Tuple)) and n.elts:
            argv = " ".join(_jeton(e) for e in n.elts)
            segment = ast.get_source_segment(source, n) or argv
            sortie += _chercher(argv, True, segment, motifs, chaines)
        texte = _texte_de(n)
        if texte is not None and id(n) not in internes:
            direct = id(n) in commandes
            if not direct and not any(c.isspace() for c in texte):
                continue  # un seul jeton : déjà vu dans son argv
            sortie += _chercher(
                texte_normalise(texte), direct, ast.get_source_segment(source, n) or texte,
                motifs, chaines,
            )  # fmt: skip
    return sortie


# ---------------------------------------------------------------- shell


def _lignes_shell(source: str) -> list[str]:
    return source.replace("\\\n", " ").splitlines()


def _shell(
    source: str, motifs: list[str], chaines: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    sortie: list[dict[str, Any]] = []
    for brute in _lignes_shell(source):
        try:
            jetons = shlex.split(brute, comments=True)
        except ValueError:
            sortie += _chercher(texte_normalise(brute), True, brute, motifs, chaines)
            continue
        commande = " ".join("<texte>" if " " in j else j for j in jetons)
        sortie += _chercher(commande, True, brute.strip(), motifs, chaines)
        for i, j in enumerate(jetons):
            if " " not in j:
                continue
            direct = i > 0 and jetons[i - 1] == "-c"
            sortie += _chercher(
                texte_normalise(j), direct, brute.strip(), motifs, chaines
            )
    return sortie


# ---------------------------------------------------------------- entrée


def detecter(
    fichier: Path, motifs: list[str], chaines: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Les appels et citations trouvés dans un script : motif, profil, direct, chaîne, source."""
    try:
        if fichier.stat().st_size > TAILLE_MAX:
            return []
        source = fichier.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    chaines = chaines or []
    if fichier.suffix == ".py":
        try:
            return _python(source, motifs, chaines)
        except (SyntaxError, ValueError):
            pass
    elif fichier.suffix in SUFFIXES_SHELL:
        return _shell(source, motifs, chaines)
    return _chercher(texte_normalise(source), True, "", motifs, chaines)


def resumer(detections: list[dict[str, Any]]) -> dict[str, Any]:
    """Appels directs (modèle, chaînes), profils réveillés, citations ; sans doublon."""
    directs = [d for d in detections if d["direct"]]
    modele = list(dict.fromkeys(d["motif"] for d in directs if not d["chaine"]))
    chaines = list(dict.fromkeys(d["chaine"] for d in directs if d["chaine"]))
    cartes = list(dict.fromkeys(d["motif"] for d in directs if d["chaine"]))
    profils = list(
        dict.fromkeys(d["profil"] for d in directs if d["profil"] and not d["chaine"])
    )
    cites = list(dict.fromkeys(d["motif"] for d in detections if not d["direct"]))
    return {"modele": modele, "chaines": chaines, "cartes": cartes, "profils": profils,
            "cites": cites}  # fmt: skip
