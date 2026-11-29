"""HP-2 : aucun chemin fondé sur `__file__` ne remonte au-dessus de `src/empire_harnais/`.

L'export installe le paquet en copie (`uv sync --frozen --offline --no-editable`) : il vit
alors dans `site-packages`, et ce qui est au-dessus de `empire_harnais/` n'est plus la racine
du dépôt (diagnostic de B1-a, `PATRON_HARNAIS`). Le contrôle est statique, par `ast`, sans
import du harnais. Il lit chaque fichier `.py` de `src/` et suit, depuis `__file__` (ou le
`__file__` d'un module du paquet) : `Path(...)` et ses parentes, `.parent` répété,
`.parents[k]`, `os.path.dirname`, `/ ".."`, `joinpath`, `os.path.join`, `with_name`, et les
noms liés à une telle expression dans le même fichier. Une expression qui monte plus haut que
le dossier `empire_harnais/` est refusée, nommée par son fichier et sa ligne.
"""

from __future__ import annotations

import ast
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[2]
SRC = DEPOT / "src"
PAQUET = SRC / "empire_harnais"

# Une remontée qu'on ne sait pas compter (indice variable ou négatif) : refusée.
INCONNU = -(10**6)
CONSTRUCTEURS = {
    "Path",
    "PurePath",
    "PosixPath",
    "PurePosixPath",
    "WindowsPath",
    "PureWindowsPath",
}
# Appels qui gardent le dossier visé : méthode d'un chemin ou fonction de os.path.
NEUTRES = {
    "resolve",
    "absolute",
    "expanduser",
    "with_suffix",
    "with_stem",
    "realpath",
    "abspath",
    "normpath",
    "fspath",
    "str",
}


def _nom(fonction: ast.expr) -> str | None:
    if isinstance(fonction, ast.Name):
        return fonction.id
    if isinstance(fonction, ast.Attribute):
        return fonction.attr
    return None


def _profondeur_module(parties: tuple[str, ...]) -> int | None:
    """Profondeur, sous `empire_harnais/`, du fichier d'un module du paquet ; None sinon."""
    if not parties or parties[0] != "empire_harnais":
        return None
    reste = parties[1:]
    if PAQUET.joinpath(*reste, "__init__.py").is_file():
        return len(reste) + 1
    if reste and PAQUET.joinpath(*reste[:-1], reste[-1] + ".py").is_file():
        return len(reste)
    return None


def _modules_importes(arbre: ast.AST, rel: Path) -> dict[str, tuple[str, ...]]:
    """Les noms du fichier liés à un module (ou à un nom) importé, en parties pointées."""
    paquet = ("empire_harnais", *rel.parts[:-1])
    noms: dict[str, tuple[str, ...]] = {}
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            for a in n.names:
                parties = tuple(a.name.split("."))
                if a.asname:
                    noms[a.asname] = parties
                else:
                    noms[parties[0]] = parties[:1]
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = paquet[: len(paquet) - (n.level - 1)] if n.level > 1 else paquet
            else:
                base = ()
            base = base + (tuple(n.module.split(".")) if n.module else ())
            for a in n.names:
                noms[a.asname or a.name] = base + (a.name,)
    return noms


class _Lecteur:
    """Les remontées d'un fichier : la marge est le nombre de dossiers qu'on peut encore
    monter sans quitter `empire_harnais/` ; une marge négative sort du paquet."""

    def __init__(self, arbre: ast.AST, rel: Path, profondeur: int):
        self.profondeur = profondeur
        self.modules = _modules_importes(arbre, rel)
        self.alias: dict[str, int] = {}
        liaisons = []
        for n in ast.walk(arbre):
            if isinstance(n, ast.Assign):
                cibles = [c.id for c in n.targets if isinstance(c, ast.Name)]
                liaisons += [(c, n.value) for c in cibles]
            elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
                if isinstance(n.target, ast.Name):
                    liaisons.append((n.target.id, n.value))
        for _ in range(4):  # un alias peut en suivre un autre
            for nom, valeur in liaisons:
                r = self.marge(valeur)
                if r is not None:
                    self.alias[nom] = min(r[0], self.alias.get(nom, r[0]))

    def _module(self, noeud: ast.expr) -> tuple[str, ...] | None:
        attributs: list[str] = []
        while isinstance(noeud, ast.Attribute):
            attributs.insert(0, noeud.attr)
            noeud = noeud.value
        if isinstance(noeud, ast.Name) and noeud.id in self.modules:
            return self.modules[noeud.id] + tuple(attributs)
        return None

    @staticmethod
    def _joindre(r: tuple[int, int], parts: list[ast.expr]) -> tuple[int, int]:
        marge, basse = r
        for p in parts:
            if isinstance(p, ast.Constant) and isinstance(p.value, str):
                morceaux = p.value.split("/")
            else:
                morceaux = ["x"]  # une part inconnue descend d'un dossier
            for m in morceaux:
                if m in ("", "."):
                    continue
                marge += -1 if m == ".." else 1
                basse = min(basse, marge)
        return marge, basse

    def marge(self, n: ast.AST) -> tuple[int, int] | None:
        """(marge finale, marge la plus basse) de l'expression ; None hors de `__file__`."""
        if isinstance(n, ast.Name):
            if n.id == "__file__":
                return self.profondeur, self.profondeur
            if n.id in self.alias:
                return self.alias[n.id], self.alias[n.id]
            return None
        if isinstance(n, ast.Attribute):
            if n.attr == "__file__":
                parties = self._module(n.value)
                d = _profondeur_module(parties) if parties else None
                return (d, d) if d is not None else None
            if n.attr == "parent":
                r = self.marge(n.value)
                return None if r is None else (r[0] - 1, min(r[1], r[0] - 1))
            return None
        if isinstance(n, ast.Subscript):
            if isinstance(n.value, ast.Attribute) and n.value.attr == "parents":
                r = self.marge(n.value.value)
                if r is None:
                    return None
                k = n.slice
                if (
                    isinstance(k, ast.Constant)
                    and isinstance(k.value, int)
                    and k.value >= 0
                ):
                    m = r[0] - (k.value + 1)
                else:
                    m = INCONNU
                return m, min(r[1], m)
            return None
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            r = self.marge(n.left)
            return None if r is None else self._joindre(r, [n.right])
        if isinstance(n, ast.Call):
            return self._appel(n)
        return None

    def _appel(self, n: ast.Call) -> tuple[int, int] | None:
        nom = _nom(n.func)
        methode = n.func.value if isinstance(n.func, ast.Attribute) else None
        premier = n.args[0] if n.args else None
        if nom in CONSTRUCTEURS:
            r = self.marge(premier) if premier is not None else None
            return None if r is None else self._joindre(r, n.args[1:])
        if nom == "dirname" and premier is not None:
            r = self.marge(premier)
            return None if r is None else (r[0] - 1, min(r[1], r[0] - 1))
        if nom == "join" and premier is not None:
            r = self.marge(premier)
            return None if r is None else self._joindre(r, n.args[1:])
        if nom == "joinpath" and methode is not None:
            r = self.marge(methode)
            return None if r is None else self._joindre(r, list(n.args))
        if nom == "with_name" and methode is not None:
            r = self.marge(methode)
            return None if r is None else (r[0], min(r[1], r[0] - 1))
        if nom in NEUTRES:
            r = self.marge(methode) if methode is not None else None
            if r is None and premier is not None:
                r = self.marge(premier)
            return r
        return None


def remontees(texte: str, rel: Path) -> list[int]:
    """Les lignes du fichier `rel` (relatif à `empire_harnais/`) qui en sortent."""
    arbre = ast.parse(texte)
    profondeur = len(rel.parts) if rel.parts[:1] != ("..",) else 0
    lecteur = _Lecteur(arbre, rel, profondeur)
    lignes = set()
    for n in ast.walk(arbre):
        r = lecteur.marge(n)
        if r is not None and r[1] < 0:
            lignes.add(n.lineno)
    return sorted(lignes)


def _rel(fichier: Path) -> Path:
    """Le chemin du fichier sous `empire_harnais/` ; hors du paquet, `..` (tout parent sort)."""
    try:
        return fichier.relative_to(PAQUET)
    except ValueError:
        return Path("..", fichier.name)


# Le détecteur sur des cas écrits ici : (fichier sous empire_harnais/, source, lignes refusées).
CAS = (
    ("releve/x.py", 'P = Path(__file__).resolve().parents[3] / "skills"\n', [1]),
    ("releve/x.py", "P = Path(__file__).parent.parent\n", []),
    ("releve/x.py", "P = Path(__file__).parent.parent.parent\n", [1]),
    ("releve/x.py", "P = Path(__file__).resolve().parents[1]\n", []),
    ("releve/x.py", "ICI = Path(__file__).resolve().parent\nP = ICI.parents[1]\n", [2]),
    ("releve/x.py", 'P = Path(__file__).parent / ".." / ".."\n', [1]),
    ("releve/x.py", 'P = Path(__file__).parent.joinpath("../..")\n', [1]),
    ("releve/x.py", 'P = Path(__file__).with_name("a.yaml")\n', []),
    ("releve/x.py", "P = Path(__file__).parents[i]\n", [1]),
    (
        "config.py",
        "P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n",
        [1],
    ),
    ("config.py", 'P = os.path.join(os.path.dirname(__file__), "..")\n', [1]),
    (
        "releve/x.py",
        "import empire_harnais\nP = Path(empire_harnais.__file__).parent.parent\n",
        [2],
    ),
    (
        "releve/x.py",
        "from empire_harnais.releve import liste\nP = Path(liste.__file__).parent\n",
        [],
    ),
    ("releve/x.py", 'P = Path("skills") / "patron"\n', []),
)


def test_hp2_aucun_chemin_fonde_sur_file_ne_sort_de_empire_harnais():
    """HP-2 : dans `src/`, aucune expression fondée sur `__file__` ne remonte au-dessus de
    `src/empire_harnais/`. D'abord le détecteur sur ses cas, puis le dépôt."""
    faux = [
        (rel, source, attendu, remontees(source, Path(rel)))
        for rel, source, attendu in CAS
        if remontees(source, Path(rel)) != attendu
    ]
    assert faux == [], f"le détecteur se trompe : {faux}"

    fichiers = sorted(SRC.rglob("*.py"))
    assert PAQUET / "releve" / "preparation.py" in fichiers, f"src/ illisible : {SRC}"
    sorties = [
        f"{fichier.relative_to(SRC)}:{ligne}"
        for fichier in fichiers
        for ligne in remontees(fichier.read_text(encoding="utf-8"), _rel(fichier))
    ]
    assert sorties == [], (
        "chemins fondés sur __file__ qui sortent de src/empire_harnais/ : "
        + ", ".join(sorties)
    )
