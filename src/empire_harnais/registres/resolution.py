"""Le chemin tel que Hermes le résout, pour juger l'écriture qu'il fera (W3b, R63).

Hermes v0.22.5 rend absolu puis résout le chemin d'un outil de fichiers avant d'écrire
(tools/file_tools_paths.py:157-173, `_anchor` : `Path(text).resolve()` sur l'hôte). `resolve`
lit les liens et les `..` dans l'ordre, même sous un dossier absent :
`<Bibliothèque>/absent/../decisions.md` écrit `<Bibliothèque>/decisions.md`. Le noyau, lui,
refuse d'ouvrir ce chemin brut (FileNotFoundError). Le second Contrôleur de W3 a forgé ainsi un
registre par le vrai `patch`, car la porte lisait le chemin brut. Ce module donne les deux formes
que Hermes écrit :
- le chemin plein, pour `write_file`, `patch` en remplacement, et les Update et Add de V4A
  (`_resolve_path_for_task`, 307-314) ;
- l'entrée, pour Delete et Move (source et cible) : le dossier résolu, le dernier nom gardé, car
  ces opérations visent le lien lui-même et non sa cible (`_resolve_entry_for_task`, 317-324 ;
  `split_entry`, agent/runtime_self_protection.py:154-163 ; tools/file_tools.py:155-174).

La base d'un chemin relatif (reprise de W3b). Hermes l'ancre sur le dossier que le terminal de
la séance enregistre après chaque commande : `_resolve_base_dir`, puis
`_authoritative_workspace_root`, puis `get_session_cwd(task_id)` (tools/file_tools_paths.py:
264-278, 131-144 ; `record_session_cwd`, tools/terminal_tool_result.py:212-224). Un `terminal cd`
la déplace ; le dossier de la séance que voit un plugin (`ctx.session_cwd()`,
hermes_cli/plugin_session.py:33-40) ne bouge pas. Le Contrôleur de W3b a écrit ainsi un registre
par `cd <Bibliothèque>` puis `patch path=registre2.md`. `Resolveur` lit cette base par les
fonctions mêmes de Hermes, avec le task_id de l'appel (celui que reçoit l'outil,
model_tools.py:779-781 et 827, None rendu "" pour le crochet, 651-653 ; `kw.get("task_id") or
"default"`, tools/file_tools.py:1317, 1356),
quand il tourne dans le processus qui a chargé les outils de fichiers. Sinon (task_id inconnu,
hôte des plugins, harnais hors de Hermes) la base n'est pas lisible : `lisible` le dit, et la
porte refuse le chemin relatif par prudence.

Un `~` se développe ici par la maison du processus, chez Hermes par la maison du profil
(`_expand_tilde`, tools/file_tools_paths.py:32-49). Avec la base de Hermes, les deux sont jugés.
Le doute ne fait jamais sortir un chemin.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

# Posée dans l'hôte des plugins, hors du processus de Hermes (hermes_cli/plugin_isolation.py:89-91).
HOTE_DES_PLUGINS = "HERMES_PLUGIN_HOST_PROCESS"
# Le module des chemins des outils de fichiers ; jamais importé ici : chargé, c'est que ce
# processus porte les outils de Hermes (tools/file_tools.py:30-32 l'importe).
MODULE_DE_HERMES = "tools.file_tools_paths"


def absolu(chemin: str | os.PathLike, dossier: str | os.PathLike | None = None) -> str:
    """Absolu et `~` développé, sans rien résoudre (les `..` restent : le noyau les lirait). Un
    chemin relatif part de `dossier`, sinon du dossier du processus."""
    texte = os.path.expanduser(os.fspath(chemin))
    if os.path.isabs(texte):
        return texte
    return os.path.join(os.fspath(dossier) if dossier else os.getcwd(), texte)


def plein(chemin: str | os.PathLike) -> Path:
    """Le chemin que Hermes écrit : liens et `..` résolus (Path.resolve)."""
    return Path(os.path.realpath(absolu(chemin)))


def _separer(texte: str) -> tuple[str, str]:
    """`split_entry` de Hermes : séparateurs finaux et `.` retirés, puis os.path.split."""
    parent, nom = os.path.split(texte.rstrip(os.sep) or texte[:1])
    if nom == "." and parent:
        return _separer(parent)
    return parent, nom


def entree(chemin: str | os.PathLike) -> Path:
    """L'entrée que visent Delete et Move : le dossier résolu, le dernier nom gardé."""
    parent, nom = _separer(absolu(chemin))
    if nom in ("", ".", ".."):
        return plein(chemin)
    return Path(os.path.realpath(parent or os.sep)) / nom


def formes(chemin: str | os.PathLike) -> tuple[Path, ...]:
    """Le chemin plein, puis l'entrée si elle diffère (un lien en dernier nom)."""
    return tuple(dict.fromkeys((plein(chemin), entree(chemin))))


def est_relatif(brut: str) -> bool:
    """Vrai si Hermes ancre ce chemin sur sa base (ni absolu ni `~`)."""
    return not os.path.isabs(os.path.expanduser(brut))


def fonctions_de_hermes() -> tuple[Callable, Callable] | None:
    """`_resolve_path_for_task` et `_resolve_entry_for_task` du processus, ou None s'il n'a pas
    chargé les outils de fichiers de Hermes ou s'il est l'hôte des plugins."""
    if os.environ.get(HOTE_DES_PLUGINS) == "1":
        return None
    module = sys.modules.get(MODULE_DE_HERMES)
    vers_plein = getattr(module, "_resolve_path_for_task", None)
    vers_entree = getattr(module, "_resolve_entry_for_task", None)
    if callable(vers_plein) and callable(vers_entree):
        return vers_plein, vers_entree
    return None


class Resolveur:
    """Les chemins d'un appel tels que Hermes les résoudra.

    `task_id` : celui de l'appel (None s'il est inconnu ; vide, Hermes lit `default`). `dossier` :
    le dossier de la séance, repli d'un chemin relatif quand la base de Hermes n'est pas lisible
    (la porte refuse alors ce chemin par prudence ; le repli garde le jugement d'avant)."""

    def __init__(
        self, task_id: str | None = None, dossier: str | os.PathLike | None = None
    ):
        self.task_id = task_id
        self.dossier = dossier
        self._hermes = fonctions_de_hermes() if task_id is not None else None
        self._vus: dict[tuple[str, int], Path | None] = {}

    def _par_hermes(self, brut: str, sorte: int) -> Path | None:
        """La forme que rendent les fonctions de Hermes (0 : plein, 1 : entrée), ou None."""
        if self._hermes is None:
            return None
        cle = (brut, sorte)
        if cle not in self._vus:
            try:
                rendu = self._hermes[sorte](brut, self.task_id or "default")
                self._vus[cle] = Path(os.fspath(rendu))
            except Exception:  # Hermes n'a pas su : la base n'est pas lue
                self._vus[cle] = None
        return self._vus[cle]

    def lisible(self, brut: str) -> bool:
        """Faux pour un chemin relatif dont la base de Hermes ne se lit pas d'ici."""
        return not est_relatif(brut) or self._par_hermes(brut, 0) is not None

    def plein(self, brut: str) -> Path:
        """Le chemin plein (write_file, remplacement, Update, Add)."""
        return self._par_hermes(brut, 0) or plein(absolu(brut, self.dossier))

    def entree(self, brut: str) -> Path:
        """L'entrée (Delete, Move)."""
        return self._par_hermes(brut, 1) or entree(absolu(brut, self.dossier))

    def formes(self, brut: str) -> tuple[Path, ...]:
        """Chaque forme à juger : celles de Hermes si sa base se lit, et, pour un chemin absolu,
        aussi les nôtres (un `~` développé par la maison du processus) ; le refus de l'une
        suffit."""
        vues = [self.plein(brut), self.entree(brut)]
        if not est_relatif(brut):
            vues += formes(brut)
        return tuple(dict.fromkeys(vues))
