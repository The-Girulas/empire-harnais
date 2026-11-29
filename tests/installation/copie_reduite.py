"""Les copies réduites du harnais que bâtissent les tests réels (paquet HR).

Un test réel tourne hors du bac, dans le vrai Hermes, sur une copie réduite de
`src/empire_harnais` : le socle, le schéma et les modules que l'essai appelle. L'essai ne
dépend pas ainsi des modules qu'il n'appelle pas. Une liste écrite à la main vieillit : au
premier lancement de B2, `patron/regles.py` importait `decision`, que deux copies n'avaient
pas, et le plugin refusait tout.

Ici, la copie se ferme d'elle-même. Chaque module d'`empire_harnais` qu'importe un module
copié, de proche en proche, est copié aussi : en tête de module comme dans une fonction (l'import
tardif des leçons, `registres/ancre.py`). Un import sous un `try` qui rattrape l'ImportError
est facultatif à dessein : il ne tire rien (l'observateur dans le tic, `flux/tic.py`). Un
import sous `if TYPE_CHECKING` ne tourne pas : il ne tire rien non plus.

Le module se lit sans effet : aucun chemin de Hermes, aucune écriture hors de la copie.
"""

from __future__ import annotations

import ast
import shutil
from collections.abc import Iterable
from pathlib import Path

PAQUET = Path(__file__).resolve().parents[2] / "src" / "empire_harnais"
RACINE = "empire_harnais"
# Le socle des copies réduites : le chargeur des réglages, son schéma, les chemins.
SOCLE = ("config", "config_schema", "chemins")
# Un rattrapage qui prend l'un de ces types rend facultatifs les imports de son `try`.
RATTRAPENT_IMPORT = frozenset(
    {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
)
SANS_CACHE = shutil.ignore_patterns("__pycache__")
ESSAIS = tuple(t for t in (ast.Try, getattr(ast, "TryStar", None)) if t is not None)


def copier_harnais_reduit(
    destination: Path, modules: Iterable[str], source: Path = PAQUET
) -> list[str]:
    """Bâtit la copie dans `destination`, le dossier `empire_harnais` de la copie : son
    `__init__.py`, les `modules` nommés (un sous-paquet, ou un fichier du paquet sans son
    `.py`) et ce qu'ils importent sans repli, de proche en proche. Rend les modules copiés."""
    unites = fermeture(modules, source)
    destination.mkdir(parents=True)
    shutil.copy(source / "__init__.py", destination / "__init__.py")
    for unite in unites:
        chemin = _chemin(source, unite)
        if chemin.is_dir():
            shutil.copytree(chemin, destination / unite, ignore=SANS_CACHE)
        else:
            shutil.copy(chemin, destination / chemin.name)
    return unites


def fermeture(modules: Iterable[str], source: Path = PAQUET) -> list[str]:
    """Les modules du paquet que porte une copie qui part de `modules`, triés."""
    a_voir = [*modules, *_tires(source / "__init__.py", source)]
    vues: set[str] = set()
    while a_voir:
        unite = a_voir.pop()
        if unite in vues:
            continue
        vues.add(unite)
        for fichier in _fichiers(_chemin(source, unite)):
            a_voir.extend(u for u in _tires(fichier, source) if u not in vues)
    return sorted(vues)


def _chemin(source: Path, unite: str) -> Path:
    """Le dossier ou le fichier d'un module de tête du paquet."""
    for candidat in (source / unite, source / f"{unite}.py"):
        if candidat.exists() and candidat.name != "__init__.py":
            return candidat
    raise ValueError(f"{unite} : ni sous-paquet ni module de {source}")


def _fichiers(chemin: Path) -> list[Path]:
    if chemin.is_file():
        return [chemin]
    return sorted(f for f in chemin.rglob("*.py") if "__pycache__" not in f.parts)


def _unite(nom: str, source: Path) -> str | None:
    """Le module de tête du paquet que nomme un import absolu, ou None."""
    parties = nom.split(".")
    if parties[0] != RACINE or len(parties) < 2:
        return None
    tete = parties[1]
    if (source / tete).is_dir() or (source / f"{tete}.py").is_file():
        return tete
    return None  # un nom défini dans `__init__.py`, pas un module


def _tires(fichier: Path, source: Path) -> list[str]:
    """Les modules de tête du paquet que `fichier` importe sans repli."""
    parties = [RACINE, *fichier.relative_to(source).with_suffix("").parts]
    paquet = parties[-1] == "__init__"
    module = parties[:-1] if paquet else parties
    noms: list[str] = []

    def base_de(noeud: ast.ImportFrom) -> str:
        if not noeud.level:
            return noeud.module or ""
        base = module if paquet else module[:-1]
        base = base[: len(base) - (noeud.level - 1)]
        return ".".join([*base, *([noeud.module] if noeud.module else [])])

    def visiter(noeud: ast.AST, garde: bool) -> None:
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            garde = False  # le corps tourne plus tard, hors du `try` qui l'entoure
        if isinstance(noeud, ESSAIS):
            for enfant in noeud.body:
                visiter(enfant, garde or _rattrape(noeud))
            for enfant in [*noeud.handlers, *noeud.orelse, *noeud.finalbody]:
                visiter(enfant, garde)
            return
        if isinstance(noeud, ast.If) and _type_checking(noeud.test):
            for enfant in noeud.orelse:
                visiter(enfant, garde)
            return
        if not garde:
            noms.extend(_noms_importes(noeud, base_de))
        for enfant in ast.iter_child_nodes(noeud):
            visiter(enfant, garde)

    visiter(
        ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier)), False
    )
    return sorted({u for u in (_unite(n, source) for n in noms) if u})


def _noms_importes(noeud: ast.AST, base_de) -> list[str]:
    """Les noms absolus qu'importe un noeud : `import`, `from ... import`, `import_module`."""
    if isinstance(noeud, ast.Import):
        return [alias.name for alias in noeud.names]
    if isinstance(noeud, ast.ImportFrom):
        base = base_de(noeud)
        return [base, *(f"{base}.{a.name}" for a in noeud.names if a.name != "*")]
    if isinstance(noeud, ast.Call):
        fonction = noeud.func
        nom = getattr(fonction, "attr", None) or getattr(fonction, "id", "")
        premier = noeud.args[0] if noeud.args else None
        if (
            nom == "import_module"
            and isinstance(premier, ast.Constant)
            and isinstance(premier.value, str)
        ):
            return [premier.value]
    return []


def _rattrape(essai: ast.AST) -> bool:
    for rattrapage in essai.handlers:
        if rattrapage.type is None:
            return True
        types = (
            rattrapage.type.elts
            if isinstance(rattrapage.type, ast.Tuple)
            else [rattrapage.type]
        )
        if any(
            (getattr(t, "attr", None) or getattr(t, "id", None)) in RATTRAPENT_IMPORT
            for t in types
        ):
            return True
    return False


def _type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )
