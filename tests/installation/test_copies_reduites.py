"""HR-1 et HR-4 : chaque copie réduite de `src/empire_harnais` qu'un test du harnais bâtit
porte tout module d'`empire_harnais` qu'importent, de proche en proche, les modules qu'elle
copie.

Le défaut (paquet HR, premier lancement de B2) : les copies réduites de
`tests/portes/test_hermes_reel.py` et de `tests/registres/test_resolution.py` n'ont pas
`decision`, que `patron/regles.py` importe depuis HQ. Dans le vrai Hermes, le plugin refuse
tout : « No module named 'empire_harnais.decision' ». Ces tests ne tournent que hors du bac.
Celui-ci tourne sous le bac, sans Hermes ni `sandbox-exec`.

La voie :
- chaque copie se bâtit par la fonction même de son test, dans un dossier temporaire. La
  fonction se lit dans son fichier par `ast`, avec les seules définitions du module dont elle
  a besoin (imports, constantes, fonctions qu'elle appelle). Le module n'est pas importé : son
  en-tête, qui cherche l'interpréteur de la passerelle sous `~/.hermes/installs`, ne tourne pas ;
- premier juge, les imports écrits : chaque import d'`empire_harnais` d'un module de la copie,
  en tête de module ou dans une fonction (l'import tardif des leçons, `registres/ancre.py`),
  nomme un module que la copie porte. Un import sous un `try` qui rattrape l'ImportError est
  facultatif à dessein et ne compte pas : l'observateur dans le tic (`flux/tic.py`), que la
  copie du flux ne porte pas (`tests/installation/test_montages_reduits.py`) ;
- second juge, l'import réel : un sous-processus `python -I -S`, qui n'a sur son chemin que la
  copie, la bibliothèque standard et les `site-packages` (sans leurs `.pth` : l'installation
  éditable du `.venv` ne s'invite pas), importe chaque module de la copie, un `__main__` mis à
  part, puis vérifie que chaque module du harnais chargé vient de la copie. Une erreur qu'une
  copie entière rend aussi n'est pas celle de la réduction : elle ne compte pas.
"""

from __future__ import annotations

import __future__
import ast
import builtins
import json
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest

DEPOT = Path(__file__).resolve().parents[2]
SRC = DEPOT / "src"
RACINE = "empire_harnais"
# Les copies réduites que bâtissent les tests du harnais, chacune par sa fonction :
# (fichier du test, fonction qui bâtit la copie dans le dossier qu'on lui donne).
MONTAGES = {
    "portes": ("tests/portes/test_hermes_reel.py", "harnais_reduit"),
    "registres": ("tests/registres/test_resolution.py", "_harnais_et_plugin"),
    "observateur": ("tests/observateur/hermes_reel.py", "harnais_reduit"),
    "flux": ("tests/flux/test_hermes_reel.py", "harnais_reduit"),
    "irreversible": ("tests/irreversible/test_hermes_reel.py", "harnais_reduit"),
}
# Un `try` dont un rattrapage prend l'ImportError rend ses imports facultatifs.
RATTRAPENT_IMPORT = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}
SANS_CACHE = shutil.ignore_patterns("__pycache__")
SITES = sorted({sysconfig.get_paths()[cle] for cle in ("purelib", "platlib")})

# ------------------------------------------------- la fonction même du test, lue par ast


def _noms_lies(instruction: ast.stmt) -> list[str]:
    """Les noms qu'une instruction de tête de module lie."""
    if isinstance(instruction, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [instruction.name]
    if isinstance(instruction, ast.Import):
        return [a.asname or a.name.split(".")[0] for a in instruction.names]
    if isinstance(instruction, ast.ImportFrom):
        return [a.asname or a.name for a in instruction.names if a.name != "*"]
    cibles = []
    if isinstance(instruction, ast.Assign):
        cibles = instruction.targets
    elif isinstance(instruction, (ast.AnnAssign, ast.AugAssign)):
        cibles = [instruction.target]
    return [
        n.id
        for cible in cibles
        for n in ast.walk(cible)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
    ]


def _noms_lus(instruction: ast.stmt) -> set[str]:
    return {
        n.id
        for n in ast.walk(instruction)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }


def _fichier_du_module(base: Path) -> Path | None:
    for candidat in (base.with_name(base.name + ".py"), base / "__init__.py"):
        if candidat.is_file():
            return candidat
    return None


class _Mandataire:
    """Un module relatif (`from . import x as y`) dont chaque nom se lit à la demande."""

    def __init__(self, fichier: _Fichier) -> None:
        self._fichier = fichier

    def __getattr__(self, nom: str):
        return self._fichier.nom(nom)


class _Fichier:
    """Un fichier de test lu par `ast`. Un nom s'y obtient en exécutant ses seules définitions
    utiles, dans l'ordre du fichier ; le reste du module ne tourne pas."""

    _lus: dict[Path, _Fichier] = {}

    @classmethod
    def lire(cls, chemin: Path) -> _Fichier:
        chemin = chemin.resolve()
        if chemin not in cls._lus:
            cls._lus[chemin] = cls(chemin)
        return cls._lus[chemin]

    def __init__(self, chemin: Path) -> None:
        self.chemin = chemin
        self.arbre = ast.parse(chemin.read_text(encoding="utf-8"), filename=str(chemin))
        self.definitions: dict[str, list[ast.stmt]] = {}
        for instruction in self.arbre.body:
            for nom in _noms_lies(instruction):
                self.definitions.setdefault(nom, []).append(instruction)
        futur = any(
            isinstance(i, ast.ImportFrom) and i.module == "__future__"
            for i in self.arbre.body
        )
        self.drapeaux = __future__.annotations.compiler_flag if futur else 0
        self.espace = {
            "__file__": str(chemin),
            "__name__": f"hr1_{chemin.parent.name}_{chemin.stem}",
            "__builtins__": builtins,
        }
        self.faites: set[int] = set()

    def nom(self, nom: str):
        besoins = self._fermeture(nom)
        for instruction in self.arbre.body:
            if id(instruction) in besoins and id(instruction) not in self.faites:
                self.faites.add(id(instruction))
                self._executer(instruction)
        if nom not in self.espace:
            raise LookupError(
                f"{nom} introuvable dans {self.chemin.relative_to(DEPOT)}"
            )
        return self.espace[nom]

    def _fermeture(self, nom: str) -> set[int]:
        """Les instructions de tête dont `nom` a besoin, de proche en proche."""
        vus: set[str] = set()
        a_voir, besoins = [nom], set()
        while a_voir:
            courant = a_voir.pop()
            if courant in vus:
                continue
            vus.add(courant)
            for instruction in self.definitions.get(courant, ()):
                if id(instruction) not in besoins:
                    besoins.add(id(instruction))
                    a_voir.extend(_noms_lus(instruction))
        return besoins

    def _executer(self, instruction: ast.stmt) -> None:
        if isinstance(instruction, ast.ImportFrom) and instruction.level:
            for alias in instruction.names:
                valeur = self._relatif(instruction, alias.name)
                self.espace[alias.asname or alias.name] = valeur
            return
        if (
            isinstance(instruction, ast.ImportFrom)
            and instruction.module == "__future__"
        ):
            return
        module = ast.Module(body=[instruction], type_ignores=[])
        code = compile(
            module, str(self.chemin), "exec", flags=self.drapeaux, dont_inherit=True
        )
        exec(code, self.espace)

    def _relatif(self, instruction: ast.ImportFrom, nom: str):
        base = self.chemin.parent
        for _ in range(instruction.level - 1):
            base = base.parent
        if instruction.module:
            base = base.joinpath(*instruction.module.split("."))
            fichier = _fichier_du_module(base)
            if fichier is not None and nom in _Fichier.lire(fichier).definitions:
                return _Fichier.lire(fichier).nom(nom)
        sous = _fichier_du_module(base / nom)
        if sous is None:
            raise LookupError(
                f"import relatif illisible : {nom} depuis {self.chemin.relative_to(DEPOT)}"
            )
        return _Mandataire(_Fichier.lire(sous))


def _batir(montage: str, dossier: Path) -> list[Path]:
    """La copie du montage, bâtie par sa fonction dans `dossier` ; rend chaque dossier qui
    porte un paquet `empire_harnais` (ce qu'on met sur `sys.path`)."""
    fichier, fonction = MONTAGES[montage]
    dossier.mkdir(parents=True)
    _Fichier.lire(DEPOT / fichier).nom(fonction)(dossier)
    return sorted(p.parent.parent for p in dossier.rglob(f"{RACINE}/__init__.py"))


# ------------------------------------------------------------ premier juge : les imports écrits


def _module_de(fichier: Path, racine: Path) -> tuple[str, bool]:
    parties = fichier.relative_to(racine).with_suffix("").parts
    if parties[-1] == "__init__":
        return ".".join(parties[:-1]), True
    return ".".join(parties), False


def _porte(racine: Path, module: str) -> bool:
    return _fichier_du_module(racine.joinpath(*module.split("."))) is not None


def _du_harnais(nom: str) -> bool:
    return nom == RACINE or nom.startswith(RACINE + ".")


def _prefixes(nom: str) -> list[str]:
    parties = nom.split(".")
    return [".".join(parties[: i + 1]) for i in range(len(parties))]


def _rattrape(essai: ast.Try) -> bool:
    for rattrapage in essai.handlers:
        if rattrapage.type is None:
            return True
        types = (
            rattrapage.type.elts
            if isinstance(rattrapage.type, ast.Tuple)
            else [rattrapage.type]
        )
        for t in types:
            nom = t.attr if isinstance(t, ast.Attribute) else getattr(t, "id", None)
            if nom in RATTRAPENT_IMPORT:
                return True
    return False


def _type_checking(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _import_module_litteral(appel: ast.Call) -> str | None:
    fonction = appel.func
    nom = (
        fonction.attr
        if isinstance(fonction, ast.Attribute)
        else getattr(fonction, "id", "")
    )
    if nom == "import_module" and appel.args:
        premier = appel.args[0]
        if isinstance(premier, ast.Constant) and isinstance(premier.value, str):
            return premier.value
    return None


def _imports(fichier: Path, module: str, paquet: bool) -> list[tuple[str, int]]:
    """Les modules d'`empire_harnais` que `fichier` importe sans repli : (module, ligne)."""
    rendu: list[tuple[str, int]] = []

    def noter(nom: str, ligne: int) -> None:
        if _du_harnais(nom):
            rendu.extend((p, ligne) for p in _prefixes(nom))

    def base_de(noeud: ast.ImportFrom) -> str:
        if not noeud.level:
            return noeud.module or ""
        parties = module.split(".") if paquet else module.split(".")[:-1]
        parties = parties[: len(parties) - (noeud.level - 1)]
        return ".".join([*parties, *([noeud.module] if noeud.module else [])])

    def visiter(noeud: ast.AST, garde: bool) -> None:
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            garde = False  # le corps tourne plus tard, hors du try qui l'entoure
        if isinstance(noeud, (ast.Try, ast.TryStar)):
            for enfant in noeud.body:
                visiter(enfant, garde or _rattrape(noeud))
            for enfant in [*noeud.handlers, *noeud.orelse, *noeud.finalbody]:
                visiter(enfant, garde)
            return
        if isinstance(noeud, ast.If) and _type_checking(noeud.test):
            for enfant in noeud.orelse:
                visiter(enfant, garde)
            return
        if not garde and isinstance(noeud, ast.Import):
            for alias in noeud.names:
                noter(alias.name, noeud.lineno)
        elif not garde and isinstance(noeud, ast.ImportFrom):
            base = base_de(noeud)
            noter(base, noeud.lineno)
            for alias in noeud.names:
                sous = f"{base}.{alias.name}"
                if alias.name != "*" and _du_harnais(base) and _porte(SRC, sous):
                    noter(sous, noeud.lineno)
        elif not garde and isinstance(noeud, ast.Call):
            litteral = _import_module_litteral(noeud)
            if litteral:
                noter(litteral, noeud.lineno)
        for enfant in ast.iter_child_nodes(noeud):
            visiter(enfant, garde)

    visiter(
        ast.parse(fichier.read_text(encoding="utf-8"), filename=str(fichier)), False
    )
    return rendu


def _fichiers(racine: Path) -> list[Path]:
    return sorted(
        f for f in (racine / RACINE).rglob("*.py") if "__pycache__" not in f.parts
    )


def _manques_ecrits(racine: Path) -> list[str]:
    """Chaque module importé sans repli que la copie ne porte pas, avec ses importateurs."""
    manques: dict[str, list[str]] = {}
    for fichier in _fichiers(racine):
        module, paquet = _module_de(fichier, racine)
        for cible, ligne in _imports(fichier, module, paquet):
            if not _porte(racine, cible):
                par = manques.setdefault(cible, [])
                if f"{module}:{ligne}" not in par:
                    par.append(f"{module}:{ligne}")
    return [
        f"{cible} (importé par {', '.join(par)})"
        for cible, par in sorted(manques.items())
    ]


# ------------------------------------------------------------- second juge : l'import réel

SONDE = r"""
import importlib, json, os, sys
copie = os.path.realpath(sys.argv[1])
sys.path[:] = [copie, *sys.path, *json.loads(sys.argv[2])]
def du_harnais():
    return [n for n in sys.modules if n == "empire_harnais" or n.startswith("empire_harnais.")]
def origine(module):
    chemin = getattr(module, "__file__", None)
    if chemin is None:
        chemin = next(iter(getattr(module, "__path__", None) or []), "")
    return os.path.realpath(chemin)
rendu = {}
for nom in json.loads(sys.argv[3]):
    try:
        importlib.import_module(nom)
        erreur = None
    except BaseException as e:
        erreur = type(e).__name__ + " : " + str(e)[:300]
    hors = sorted(
        n + " : " + origine(sys.modules[n])
        for n in du_harnais()
        if not origine(sys.modules[n]).startswith(copie + os.sep)
    )
    rendu[nom] = {"erreur": erreur, "hors": hors}
print(json.dumps(rendu, ensure_ascii=False))
"""


def _sonder(racine: Path, dossier: Path) -> dict[str, dict]:
    """Chaque module de la copie importé dans un `python -I -S` qui n'a qu'elle pour harnais."""
    modules = [
        m
        for m in (_module_de(f, racine)[0] for f in _fichiers(racine))
        if m.rsplit(".", 1)[-1] != "__main__"
    ]
    fini = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", SONDE, str(racine),
         json.dumps([s for s in SITES if Path(s).is_dir()]), json.dumps(modules)],
        cwd=dossier, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300,
        env={"HOME": str(dossier), "PATH": "/usr/bin:/bin", "LANG": "fr_FR.UTF-8"},
    )  # fmt: skip
    lignes = fini.stdout.strip().splitlines()
    assert lignes, f"sonde muette, code {fini.returncode} : {fini.stderr[-2000:]}"
    return json.loads(lignes[-1])


def _manques_reels(sonde: dict[str, dict], reference: dict[str, dict]) -> list[str]:
    manques = []
    for nom, rendu in sorted(sonde.items()):
        attendu = reference.get(nom, {}).get("erreur")
        if rendu["erreur"] and rendu["erreur"] != attendu:
            manques.append(f"{nom} : {rendu['erreur']}")
        manques += [f"{nom} : hors de la copie : {h}" for h in rendu["hors"]]
    return manques


@pytest.fixture(scope="module")
def entiere(tmp_path_factory) -> tuple[Path, dict[str, dict]]:
    """Une copie entière du paquet et ce que rend sa sonde : la référence du second juge."""
    dossier = tmp_path_factory.mktemp("entiere")
    racine = dossier / "src"
    shutil.copytree(SRC / RACINE, racine / RACINE, ignore=SANS_CACHE)
    return racine, _sonder(racine, dossier)


def _nommer(montage: str) -> str:
    fichier, fonction = MONTAGES[montage]
    return f"la copie réduite de {fichier} ({fonction})"


# ------------------------------------------------------------------------------- les essais


@pytest.mark.parametrize("montage", sorted(MONTAGES))
def test_hr1_chaque_import_ecrit_d_une_copie_reduite_est_dans_la_copie(
    tmp_path, montage
):
    """HR-1, premier juge : les imports écrits des modules de la copie, de proche en proche."""
    copies = _batir(montage, tmp_path / montage)
    assert copies, f"{_nommer(montage)} : la fonction ne bâtit aucun paquet {RACINE}"
    manques = [m for racine in copies for m in _manques_ecrits(racine)]
    assert manques == [], (
        f"{_nommer(montage)} n'a pas ce que ses modules importent : "
        + " ; ".join(manques)
    )


@pytest.mark.parametrize("montage", sorted(MONTAGES))
def test_hr1_chaque_module_d_une_copie_reduite_s_importe_de_la_copie(
    tmp_path, montage, entiere
):
    """HR-1, second juge : chaque module de la copie s'importe d'elle seule."""
    copies = _batir(montage, tmp_path / montage)
    assert copies, f"{_nommer(montage)} : la fonction ne bâtit aucun paquet {RACINE}"
    _, reference = entiere
    manques = [
        m
        for racine in copies
        for m in _manques_reels(_sonder(racine, tmp_path), reference)
    ]
    assert manques == [], (
        f"{_nommer(montage)} : des modules ne s'importent pas d'elle seule : "
        + " ; ".join(manques)
    )


def test_temoin_une_copie_entiere_tient_hr1(entiere):
    """Témoin : une copie entière du paquet tient HR-1 devant les deux juges."""
    racine, sonde = entiere
    assert _manques_ecrits(racine) == []
    assert [m for m in _manques_reels(sonde, {}) if "hors de la copie" in m] == []


def test_temoin_une_copie_sans_decision_est_dite(tmp_path, entiere):
    """Témoin : la copie entière moins `decision`, le défaut de B2. Les deux juges le disent,
    avec l'importateur que nomme la spécification (`patron/regles.py`)."""
    racine = tmp_path / "src"
    shutil.copytree(SRC / RACINE, racine / RACINE, ignore=SANS_CACHE)
    shutil.rmtree(racine / RACINE / "decision")
    ecrits = _manques_ecrits(racine)
    assert any(
        m.startswith(f"{RACINE}.decision (") and f"{RACINE}.patron.regles:" in m
        for m in ecrits
    ), ecrits
    reels = _manques_reels(_sonder(racine, tmp_path), entiere[1])
    assert (
        f"{RACINE}.patron.regles : ModuleNotFoundError : No module named "
        in "\n".join(reels)
        and f"'{RACINE}.decision'" in "\n".join(reels)
    ), reels
