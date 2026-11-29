"""La lecture des fichiers qu'une commande ou un code de worker lance (porte du Tableau, W1, R02).

Ce qu'un code nomme (`execute_code`, un script non shell) : chaque mot de ses chaînes (lues par
`ast` pour Python, entre guillemets sinon) qui désigne un fichier existant à extension de script
(`portes.tableau.scripts.extensions`) ou qui commence par `#!` ; les modules Python du dossier
qu'il importe (`pytest_plugins` compris). Ce qu'un code Python exécute (`portes.executions`) :
le fichier passé à `exec`, `compile`, `runpy.run_path` ou à un chargeur, ou ouvert par `open`
ou `Path` dans un code qui appelle `exec`, est lu comme du Python quelle que soit son extension
(`exec(open('charge.txt').read())`) ; une commande de `os.system` ou `subprocess` écrite en clair
est rendue au juge, sinon les fichiers que nomme l'appel sont lus dans la langue de son premier
mot. Un code qui nomme un script pour le lire seulement le fait juger aussi (`read_file` reste
libre) ; un code qui lit seulement un fichier de données ne le fait pas lire.
Refusés faute de lecture : un script absent au moment du jugement, un script que la même commande
écrit, nommé par une variable inconnue, trop grand (`portes.tableau.scripts.octets_max`), illisible.
Le lanceur `hermes` et ses alias ne sont pas lus : le garde juge leurs arguments.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from empire_harnais import chemins

from .calcul import JETON
from .cibles import Cible, Commande
from .executions import executions
from .langues import imports, mots_des_chaines, shell_par_entete

ENTETE = 8192
SHELLS = (".sh", ".bash", ".zsh", ".ksh", ".command")


@dataclass(frozen=True)
class Script:
    nom: str  # tel que la commande ou le code l'écrit
    chemin: Path
    shell: bool  # lu comme une commande Bash ; sinon comme un code
    texte: str


@dataclass
class Lus:
    scripts: list[Script] = field(default_factory=list)
    manques: list[str] = field(default_factory=list)
    commandes: list[Commande] = field(default_factory=list)


class Lecture:
    """Lit les fichiers depuis le dossier `cwd` de la séance, avec ses bornes."""

    def __init__(
        self,
        environ: dict[str, str],
        cwd: Path,
        est_hermes: Callable[[str], bool],
        octets_max: int,
        extensions: Iterable[str],
        fichiers_max: int = 400,
    ):
        self.environ, self.cwd, self.est_hermes = environ, cwd, est_hermes
        self.octets_max, self.fichiers_max = octets_max, fichiers_max
        self.extensions = frozenset(e.lower() for e in extensions)

    # --- les fichiers ---

    def lire_texte(self, chemin: Path) -> tuple[str | None, str | None]:
        """(texte, None) ; (None, None) pour un programme compilé ; (None, manque) sinon."""
        try:
            with open(chemin, "rb") as f:
                tete = f.read(ENTETE)
                if b"\0" in tete:
                    return None, None
                taille = os.fstat(f.fileno()).st_size
                if taille > self.octets_max:
                    return (
                        None,
                        f"trop grand pour être lu ({taille} octets, borne {self.octets_max})",
                    )
                brut = tete + f.read(self.octets_max + 1 - len(tete))
        except OSError as e:
            return None, f"illisible ({type(e).__name__})"
        return brut.decode("utf-8", errors="replace"), None

    @staticmethod
    def fichiers_module(module: str, bases: Iterable[Path]) -> Iterator[Path]:
        rel = Path(*module.split("."))
        for base in bases:
            for chemin in (
                base / f"{rel}.py",
                base / rel / "__main__.py",
                base / rel / "__init__.py",
            ):
                if chemin.is_file():
                    yield chemin

    def module_local(self, module: str) -> Path | None:
        """Le fichier d'un module du dossier, s'il y est (sinon un module installé : None)."""
        return next(self.fichiers_module(module, (self.cwd,)), None)

    def _resoudre(self, cible: Cible) -> Path | None:
        """Le fichier que le shell lancerait, absent compris ; None pour un nom nu introuvable."""
        if cible.nu:
            return self._dans_le_path(cible.mot)
        chemin = Path(os.path.expanduser(cible.mot))
        chemin = chemin if chemin.is_absolute() else self.cwd / chemin
        if cible.famille == "shell" and "/" not in cible.mot and not chemin.exists():
            return self._dans_le_path(cible.mot) or chemin  # bash cherche aussi le PATH
        return chemin

    def _dans_le_path(self, nom: str) -> Path | None:
        for dossier in self.environ.get("PATH", os.defpath).split(os.pathsep):
            base = Path(dossier or ".")
            chemin = (base if base.is_absolute() else self.cwd / base) / nom
            if chemin.is_file() and os.access(chemin, os.X_OK):
                return chemin
        return None

    def lire_cible(self, cible: Cible, ecrits: list[str], lus: Lus) -> None:
        mot = cible.mot
        if "$" in mot or JETON in mot:
            lus.manques.append(
                f"script {mot} nommé par un calcul : illisible avant qu'il parte"
            )
            return
        chemin = self._resoudre(cible)
        if chemin is None:
            return  # un programme introuvable : le shell ne lancera rien
        if any(chemins.meme(chemin, e, si_doute=True) for e in ecrits):
            lus.manques.append(
                f"script {mot} écrit par la même commande : illisible avant qu'il parte"
            )
            return
        if not chemin.exists():
            lus.manques.append(f"script {mot} absent au moment du jugement : illisible")
            return
        if self.est_hermes(str(chemin)):
            return
        self._ajouter(mot, chemin, cible.famille, lus)

    def _ajouter(self, mot: str, chemin: Path, famille: str | None, lus: Lus) -> None:
        texte, manque = self.lire_texte(chemin)
        if manque:
            lus.manques.append(f"script {mot} {manque}")
        elif texte is not None:
            shell = famille == "shell" if famille else shell_par_entete(texte)
            lus.scripts.append(Script(mot, chemin.resolve(), shell, texte))

    # --- un code (execute_code, un script non shell) ---

    def de_code(self, texte: str, dossier: Path | None = None) -> Lus:
        """Les scripts qu'un code nomme dans ses chaînes, ses modules Python du dossier, et les
        commandes qu'il lance écrites en clair."""
        lus = Lus()
        # Un chemin relatif d'une chaîne part du dossier du processus ; un module importé, du
        # dossier du script d'abord (sys.path[0]).
        bases = tuple(dict.fromkeys(b for b in (dossier, self.cwd) if b is not None))
        ex = executions(texte)
        vus: set[Path] = set()
        for mot in mots_des_chaines(texte):
            for base in reversed(bases):
                chemin = self._fichier(mot, base)
                if chemin is None or chemin in vus or self.est_hermes(str(chemin)):
                    continue
                if self._est_script(chemin):
                    vus.add(chemin)
                    self._ajouter(mot, chemin, self._famille_fichier(chemin), lus)
        # Exécutés par le code : lus quelle que soit leur extension.
        executes = [(m, "python") for m in ex.python] + list(ex.fichiers)
        for mot, langue in executes:
            for base in reversed(bases):
                chemin = self._fichier(mot, base)
                if (
                    chemin is not None
                    and chemin not in vus
                    and not self.est_hermes(str(chemin))
                ):
                    vus.add(chemin)
                    self._ajouter(mot, chemin, langue, lus)
        for module in imports(texte):
            for chemin in self.fichiers_module(module, bases):
                if chemin.resolve() not in vus:
                    vus.add(chemin.resolve())
                    self._ajouter(module, chemin, "python", lus)
        lus.commandes += [
            Commande("commande lancée par le code", c, c) for c in ex.commandes
        ]
        return lus

    @staticmethod
    def _fichier(mot: str, base: Path) -> Path | None:
        try:
            chemin = Path(os.path.expanduser(mot))
            chemin = chemin if chemin.is_absolute() else base / chemin
            return chemin.resolve() if chemin.is_file() else None
        except (OSError, ValueError):
            return None

    def _est_script(self, chemin: Path) -> bool:
        if chemin.suffix.lower() in self.extensions:
            return True
        try:
            with open(chemin, "rb") as f:
                return f.read(2) == b"#!"
        except OSError:
            return False

    @staticmethod
    def _famille_fichier(chemin: Path) -> str | None:
        if chemin.suffix.lower() in SHELLS:
            return "shell"
        return "python" if chemin.suffix.lower() == ".py" else None
