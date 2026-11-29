"""Les scripts qu'une commande de worker lance, lus avant qu'ils partent (W1, R02).

Avant W1, un script écrit dans un fichier puis lancé (`bash f.sh`, `python3 f.py`) échappait à la
porte du Tableau : elle ne lisait que le texte de la commande. Or `pre_tool_call` part avant
l'outil (model_tools.py:776-790 ; agent/tool_executor.py:671-684) : le fichier est sur le disque,
tel que l'outil le lancera. La porte le lit (`portes.lecture`), et `tableau` juge son contenu
comme la commande (shell) ou le code (autre langue) qu'il est.

Ce qu'une commande Bash lance (découpage du garde, A4, `garde.bash.decouper`) :
- un interpréteur et son fichier : `bash f.sh`, `sh < f.sh`, `source f.sh`, `. f.sh`,
  `python3 f.py`, `python3 -m f` (un module du dossier), `node f.js` ; son script lu sur l'entrée
  (`python3 - < f.py`, `sh /dev/stdin < f.sh`) ; derrière `uv run`, `poetry run`, `xargs`,
  `find -exec` ou `watch -x` ; le code d'un `-c` se relit comme une commande ou un code ;
- un fichier lancé lui-même : `./f.sh`, `/tmp/x/f.py`, ou un nom trouvé dans le PATH, lu s'il est
  un texte (son `#!` dit sa langue ; sans `#!`, `/bin/sh` le lit). Un programme compilé n'est pas lu ;
- ce qu'un lanceur de tâches exécute sans que la commande le nomme (`portes.lanceurs`) : pytest,
  make, npm, yarn, pnpm, bun, git, awk, watch.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from empire_harnais.garde.bash import Simple, decouper, substitutions
from empire_harnais.garde.bash_outils import apres_options, mots, positionnels

from . import lanceurs, variables
from .calcul import JETON, OPTION_CODE, SOURCES, XARGS_VALEURS, Lecteur, masquer
from .calcul import _famille as famille_de
from .calcul import _programme as programme_de
from .cibles import RIEN, Cible, Trouve
from .lecture import Lecture, Lus, Script
from .rendu import masquer_processus

__all__ = ["Lus", "Script", "Scripts"]

PROFONDEUR_COMMANDE = 8
VALEURS = {
    "shell": mots("-o -O +o +O"),
    "python": mots("-W -X --check-hash-based-pycs"),
    "node": mots("-r --require --import --loader --input-type"),
    "ruby": mots("-I -r"),
    "php": mots("-d -c"),
    "osascript": mots("-l"),
}
LANCEURS = mots("uv poetry pipenv pdm rye hatch")
LANCEUR_VALEURS = mots(
    "--with --with-editable --with-requirements --python -p --project --directory "
    "--env-file --package --extra --group --index --index-url --extra-index-url -f "
    "--find-links --config-file --cache-dir -e --env"
)
INTEGRES = mots("cd echo printf export test [ true false pwd read set unset shift exit")


def _sur_l_entree(script: str) -> bool:
    """`-`, `/dev/stdin`, `/dev/fd/N` : l'interpréteur lit son script sur son entrée."""
    return script == "-" or script.startswith(("/dev/", "/proc/"))


class Scripts(Lecture):
    """Lit ce qu'une commande ou un code lance, depuis le dossier `cwd` de la séance."""

    def __init__(
        self,
        environ: dict[str, str],
        cwd: Path,
        est_hermes: Callable[[str], bool],
        octets_max: int,
        extensions: Iterable[str],
        fichiers_max: int = 400,
    ):
        super().__init__(environ, cwd, est_hermes, octets_max, extensions, fichiers_max)
        self.lecteur = Lecteur(environ, est_hermes)

    def ailleurs(self, cwd: Path) -> Scripts:
        """Les mêmes réglages, depuis un autre dossier (une recette de `make -C`)."""
        return Scripts(
            self.environ, cwd, self.est_hermes, self.octets_max, self.extensions,
            self.fichiers_max,
        )  # fmt: skip

    def de_commande(self, texte: str, ecrits: Iterable[str] = ()) -> Lus:
        """Ce que la commande lance ; `ecrits` : les chemins qu'elle écrit (le garde)."""
        lus = Lus()
        trouve = self._cibles(texte, 0)
        for cible in dict.fromkeys(trouve.cibles):
            self.lire_cible(cible, list(ecrits), lus)
        for code in trouve.codes:
            autre = self.de_code(code)
            lus.scripts += autre.scripts
            lus.manques += autre.manques
            lus.commandes += autre.commandes
        lus.commandes += list(trouve.commandes)
        lus.manques += list(trouve.manques)
        return lus

    def _cibles(self, texte: str, profondeur: int) -> Trouve:
        if profondeur >= PROFONDEUR_COMMANDE:
            return RIEN
        trouve = RIEN
        # `<(…)` et `>(…)` : un chemin connu à l'exécution seulement, comme `$(…)` ; sans ce
        # masque, le découpage du garde coupe la commande à `<(` (seconde reprise de W1b).
        internes: list[str] = []
        texte = masquer_processus(texte, lambda x: internes.append(x) or JETON)
        for interne in internes + substitutions(texte):
            trouve += self._cibles(interne, profondeur + 1)
        try:
            simples = decouper(masquer(texte))
        except ValueError:
            return trouve  # illisible : le garde et le calcul en jugent
        for s in simples:
            trouve += variables.lancees(s.mots, self.lecteur.developper)
            trouve += self._simple(
                s, programme_de(s.mots, self.lecteur.nom), profondeur
            )
        return trouve

    def _simple(self, s: Simple, mots_: list[str], profondeur: int) -> Trouve:
        if not mots_:
            return RIEN
        tete = self.lecteur.developper(mots_[0])
        args = [self.lecteur.developper(a) for a in mots_[1:]]
        # Calculé : la lecture du calcul le refuse ; hermes : le garde juge ses arguments.
        if "$" in tete or self.est_hermes(tete):
            return RIEN
        nom = self.lecteur.nom(tete)
        if nom in SOURCES:
            p = positionnels(args)
            return Trouve(cibles=(Cible(p[0], "shell"),)) if p else RIEN
        if nom in LANCEURS and args[:1] == ["run"]:
            reste = apres_options(args[1:], LANCEUR_VALEURS)
            if reste and reste[0].endswith(
                ".py"
            ):  # `uv run f.py` : Python lance le fichier
                return Trouve(cibles=(Cible(reste[0], "python"),))
            return self._simple(s, reste, profondeur)
        if nom == "xargs":
            return self._simple(s, apres_options(args, XARGS_VALEURS), profondeur)
        if nom == "find":
            return self._find(s, args, profondeur)
        if nom == "watch":
            return lanceurs.watch(
                args, lambda reste: self._simple(s, reste, profondeur)
            )
        famille = famille_de(nom)
        if famille:
            return self._interprete(famille, s, args, profondeur)
        if nom in INTEGRES and "/" not in tete:
            return RIEN
        lui = Trouve(cibles=(Cible(tete, None, nu="/" not in tete),))
        tache = lanceurs.lanceur(nom)
        return lui + tache(self, args) if tache else lui

    def _find(self, s: Simple, args: list[str], profondeur: int) -> Trouve:
        trouve = RIEN
        for i, a in enumerate(args):
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                fins = (
                    j for j in range(i + 1, len(args)) if args[j] in (";", "\\;", "+")
                )
                trouve += self._simple(
                    s, args[i + 1 : next(fins, len(args))], profondeur
                )
        return trouve

    def _interprete(
        self, famille: str, s: Simple, args: list[str], profondeur: int
    ) -> Trouve:
        valeurs = VALEURS.get(famille, frozenset())
        i = 0
        while i < len(args) and args[i].startswith("-") and args[i] not in ("-", "--"):
            a, suivant = args[i], args[i + 1] if i + 1 < len(args) else None
            if OPTION_CODE[famille].match(a):
                return self._code(famille, suivant, profondeur) if suivant else RIEN
            if famille == "python" and a == "-m":
                return self._module(suivant, args[i + 2 :]) if suivant else RIEN
            i += 2 if a in valeurs else 1
        script = positionnels(args, valeurs)
        if script and not _sur_l_entree(script[0]):
            return Trouve(cibles=(Cible(script[0], famille),))
        return self._entree(famille, s, profondeur)

    def _entree(self, famille: str, s: Simple, profondeur: int) -> Trouve:
        """L'interpréteur lit son script sur son entrée : le fichier de `<`, la chaîne de `<<<`,
        un document en ligne. Un tube ou un `<(…)` : la lecture du calcul en juge."""
        trouve = RIEN
        for op, cible in s.redirections:
            if op == "<":
                trouve += Trouve(cibles=(Cible(cible, famille),))
            elif op == "<<<":
                trouve += self._code(famille, cible, profondeur)
        for document in s.documents:
            trouve += self._code(famille, document, profondeur)
        return trouve

    def _code(self, famille: str, code: str, profondeur: int) -> Trouve:
        if famille == "shell":
            return self._cibles(code, profondeur + 1)
        return Trouve(codes=(code,))

    def _module(self, module: str, args: list[str]) -> Trouve:
        """`python3 -m a.b` : un module du dossier, s'il y est ; `-m pytest` : ce que pytest
        recueille."""
        if module in lanceurs.PYTEST:
            return lanceurs.pytest(self, args)
        chemin = self.module_local(module)
        return Trouve(cibles=(Cible(str(chemin), "python"),)) if chemin else RIEN
