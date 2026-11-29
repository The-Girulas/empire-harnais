"""La porte du rédacteur : `write_file` et `patch` sur un registre.

Deux refus, sous la même porte :
- le rédacteur (A10) : un registre ne s'écrit que par son rédacteur déclaré
  (`registres.redacteur.refus_du_redacteur(chemin, auteur)`), où qu'il soit ;
- l'ancrage (W3, R63 ; EX-088) : dans la Bibliothèque, un registre ou un livrable déclaré ne
  s'écrit que par l'écriture ancrée, jamais par ces outils, qui n'y contrôlent pas l'empreinte de
  la version lue au moment d'écrire (`registres.ancrage.refus_hors_ancre`, qui dit pourquoi).

Formes de Hermes v0.22.5 (tools/file_tools.py:1175-1260) : `write_file` a `path` et `content` ;
`patch` a `path` en mode remplacement, ou, en mode `patch`, un texte V4A dont les en-têtes nomment
chaque fichier touché (tools/patch_parser.py:51-56 : Update, Add, Delete, Move a -> b ; un Add
n'écrit que ses lignes `+`, 374-375). `path` est pris tel quel (tools/file_tools.py:1339, 1359),
un en-tête V4A sans ses blancs (patch_parser.py:91-92). L'auteur est le profil pour lequel tourne
l'appel (`hermes_cli.profiles.current_profile_name`, hermes_cli/profiles.py:2053-2071).

Un chemin relatif (reprise de W3b, R63) : Hermes l'ancre sur le dossier que le terminal de la
séance a enregistré après sa dernière commande (`get_session_cwd(task_id)`,
tools/file_tools_paths.py:264-278, 131-144 ; tools/terminal_tool_result.py:212-224), et non sur
le dossier de la séance que voit la porte (`ctx.session_cwd()`, hermes_cli/plugin_session.py:
33-40, qu'un `cd` ne change jamais). La porte juge donc un chemin relatif contre la base même de
Hermes (`registres.resolution.Resolveur`, par `_resolve_path_for_task` avec le task_id de
l'appel) quand elle la lit : dans le processus de Hermes, le task_id connu. `Appel` ne porte pas
encore ce task_id (portes/crochet.py le laisse dans la charge du crochet) : tant qu'il manque, un
`write_file` ou un `patch` qui nomme un chemin relatif est refusé par prudence, et le message dit
d'écrire le chemin absolu. Le même chemin reste jugé aussi depuis le dossier de la séance.

Chaque écriture se juge sur le contenu qu'elle laissera (reprise de W3) : le contenu d'un
`write_file` ; le fichier en place après un remplacement (`old_string` tel quel, une fois, ou
partout avec `replace_all`) ; chaque fichier après les opérations V4A, dans l'ordre et sur une
vue du disque (un Add hors de la Bibliothèque puis un Move dedans). Quand le texte cherché ne
se trouve pas tel quel (Hermes cherche aussi de façon approchée), le contenu ne se calcule pas :
`registres.ancrage.refus_incertain` juge alors le texte ajouté et le fichier d'avant.

Chaque chemin se lit et se classe tel que Hermes le résout avant d'écrire (W3b, R63 ;
registres/resolution.py) : plein (liens et `..` résolus, tools/file_tools_paths.py:157-173) pour
write_file, le remplacement, Update et Add ; entrée (dossier résolu, dernier nom gardé, 317-324)
pour Delete et Move. Les deux formes de chaque chemin touché sont jugées : `<Bibliothèque>/
absent/../decisions.md`, que le noyau n'ouvre pas, est decisions.md, que Hermes écrit.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from empire_harnais.registres import resolution
from empire_harnais.registres.ancrage import refus_hors_ancre, refus_incertain
from empire_harnais.registres.redacteur import refus_du_redacteur

from . import gel
from .appel import Appel
from .refus import Refus

EN_TETES_V4A = re.compile(
    r"^\*\*\*\s*(?:Update|Add|Delete)\s+File:\s*(.+?)\s*$", re.MULTILINE
)
DEPLACEMENT_V4A = re.compile(
    r"^\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+?)\s*$", re.MULTILINE
)
MSG_RELATIF = (
    "{brut} : chemin relatif refusé par prudence. Hermes l'ancre sur le dossier où le terminal "
    "de la séance s'est arrêté (un `cd` le déplace), et la porte ne lit pas ce dossier ici. "
    "Récris l'appel avec le chemin absolu."
)
# La lecture de parse_v4a_patch (tools/patch_parser.py:49-56, 59-121), dans le même ordre.
DEBUT_V4A = re.compile(r"^\*\*\*\s*Begin\s+Patch\s*$")
FIN_V4A = re.compile(r"^\*\*\*\s*End\s+Patch\s*$")
OPERATIONS_V4A = (
    ("update", re.compile(r"\*\*\*\s*Update\s+File:\s*(.+)")),
    ("add", re.compile(r"\*\*\*\s*Add\s+File:\s*(.+)")),
    ("delete", re.compile(r"\*\*\*\s*Delete\s+File:\s*(.+)")),
    ("move", re.compile(r"\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+)")),
)


@dataclass
class Operation:
    """Une opération V4A : sa sorte, son chemin (et sa cible), ses morceaux de (préfixe, ligne)."""

    sorte: str
    chemin: str
    cible: str | None = None
    morceaux: list[list[tuple[str, str]]] = field(default_factory=list)


@dataclass(frozen=True)
class Inconnu:
    """Un contenu qui ne se calcule pas (texte approché) : le texte ajouté, et ce qu'on sait du
    fichier d'avant (None s'il est inconnu lui aussi)."""

    ajout: str
    avant: str | None


@dataclass
class Neufs:
    """Ce que l'appel laissera à chaque chemin : les contenus calculés, et les inconnus."""

    contenus: dict[Path, list[str]] = field(default_factory=dict)
    inconnus: dict[Path, list[Inconnu]] = field(default_factory=dict)

    def noter(self, chemin: Path, etat: str | Inconnu) -> None:
        if isinstance(etat, Inconnu):
            self.inconnus.setdefault(chemin, []).append(etat)
        else:
            self.contenus.setdefault(chemin, []).append(etat)


def _variantes(brut: object) -> list[str]:
    """`path` tel que Hermes le prend (brut, blancs compris), puis sans ses blancs."""
    if not isinstance(brut, str) or not brut.strip():
        return []
    return list(dict.fromkeys((brut, brut.strip())))


def chemins_touches(appel: Appel) -> list[str]:
    """Les chemins que l'appel écrit, tels que donnés (relatifs compris) : `path` brut et sans ses
    blancs, les en-têtes V4A sans les leurs."""
    chemins = _variantes(appel.args.get("path"))
    texte = appel.args.get("patch")
    if appel.outil == "patch" and isinstance(texte, str):
        chemins += EN_TETES_V4A.findall(texte)
        for source, cible in DEPLACEMENT_V4A.findall(texte):
            chemins += [source, cible]
    return list(dict.fromkeys(chemins))


def _operation(ligne: str) -> Operation | None:
    for sorte, motif in OPERATIONS_V4A:
        if trouve := motif.match(ligne):
            cible = trouve.group(2).strip() if sorte == "move" else None
            return Operation(sorte, trouve.group(1).strip(), cible)
    return None


def operations_v4a(texte: str) -> list[Operation]:
    """Les opérations d'un texte V4A, lues comme parse_v4a_patch les lit."""
    lignes = [ligne.removesuffix("\r") for ligne in texte.split("\n")]
    debut, fin = -1, len(lignes)
    for i, ligne in enumerate(lignes):
        if DEBUT_V4A.match(ligne):
            debut = i
        elif FIN_V4A.match(ligne):
            fin = i
            break
    ops: list[Operation] = []
    courante, morceau = None, None
    for ligne in lignes[debut + 1 : fin]:
        neuve = _operation(ligne)
        if neuve is not None:
            _clore(courante, morceau, ops)
            courante, morceau = neuve, ([] if neuve.sorte == "add" else None)
            if neuve.sorte in ("delete", "move"):
                ops.append(neuve)
                courante = None
        elif ligne.startswith("@@"):
            if courante is not None:
                if morceau:
                    courante.morceaux.append(morceau)
                morceau = []
        elif courante is not None and ligne:
            morceau = [] if morceau is None else morceau
            if ligne[0] in "+- ":
                morceau.append((ligne[0], ligne[1:]))
            elif ligne[0] != "\\":
                morceau.append((" ", ligne))  # une ligne de contexte implicite
    _clore(courante, morceau, ops)
    return ops


def _clore(courante: Operation | None, morceau: list | None, ops: list) -> None:
    if courante is not None:
        if morceau:
            courante.morceaux.append(morceau)
        ops.append(courante)


def base_de_l_appel(appel: Appel) -> resolution.Resolveur:
    """La base où Hermes ancrera les chemins de cet appel. Le task_id viendra de la charge du
    crochet (`Appel.task_id`, besoin du pilote : portes/appel.py et portes/crochet.py sont hors
    de ce paquet) ; tant qu'il manque, la base de Hermes n'est pas lue."""
    tache = getattr(appel, "task_id", None)
    return resolution.Resolveur(task_id=tache, dossier=appel.dossier())


def _lire(chemin: Path) -> str | None:
    """Le contenu au chemin que Hermes résout (un `..` sous un dossier absent compris)."""
    try:
        return resolution.plein(chemin).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _ajoutees(morceaux: list[list[tuple[str, str]]]) -> str:
    return "\n".join(ligne for m in morceaux for prefixe, ligne in m if prefixe == "+")


def _mettre_a_jour(avant: str, morceaux: list[list[tuple[str, str]]]) -> str | None:
    """Le contenu après les morceaux d'un Update, si chacun se trouve tel quel ; None sinon
    (Hermes cherche aussi un texte approché, ou place un ajout seul par un indice :
    tools/patch_parser.py:428-438)."""
    for morceau in morceaux:
        cherche = "\n".join(ligne for p, ligne in morceau if p != "+")
        remplace = "\n".join(ligne for p, ligne in morceau if p != "-")
        if cherche and cherche == remplace:
            continue
        if not cherche or cherche not in avant:
            return None
        avant = avant.replace(cherche, remplace, 1)
    return avant


def _remplacer(avant: str, args: dict) -> str | Inconnu:
    """Le contenu après un patch en remplacement ; Inconnu si old_string n'y est pas tel quel."""
    ancien, neuf = args.get("old_string"), args.get("new_string")
    neuf = neuf if isinstance(neuf, str) else ""
    if not isinstance(ancien, str) or not ancien or ancien not in avant:
        return Inconnu(neuf, avant)
    return avant.replace(ancien, neuf, -1 if args.get("replace_all") is True else 1)


def _simuler(base: resolution.Resolveur, ops: list[Operation], neufs: Neufs) -> None:
    """Les opérations dans l'ordre, sur une vue du disque (apply_v4a_operations les applique
    ainsi, tools/patch_parser.py:301-330) : un Add puis un Move se suivent."""
    vue: dict[Path, str | Inconnu | None] = {}

    def lire(p: Path) -> str | Inconnu | None:
        return vue[p] if p in vue else _lire(p)

    for op in ops:
        entree = op.sorte in ("delete", "move")
        chemin = (base.entree if entree else base.plein)(op.chemin)
        if op.sorte == "delete":
            vue[chemin] = None
            continue
        if op.sorte == "add":
            etat = _ajoutees(op.morceaux)
        elif op.sorte == "move":
            etat, vue[chemin] = lire(chemin), None
            chemin = base.entree(op.cible or "")
        else:
            avant, ajout = lire(chemin), _ajoutees(op.morceaux)
            if isinstance(avant, Inconnu):
                etat = Inconnu(avant.ajout + "\n" + ajout, avant.avant)
            elif avant is not None:
                apres = _mettre_a_jour(avant, op.morceaux)
                etat = apres if apres is not None else Inconnu(ajout, avant)
            else:
                etat = None
        vue[chemin] = etat
        if etat is not None:
            neufs.noter(chemin, etat)


def contenus_neufs(appel: Appel, base: resolution.Resolveur | None = None) -> Neufs:
    """Ce que l'appel laissera à chaque chemin : le contenu d'un `write_file`, le fichier en place
    après un remplacement, et chaque fichier après les opérations V4A ; un Inconnu quand le texte
    cherché ne s'y trouve pas tel quel. Les chemins sont ceux de `base` (la base de l'appel)."""
    base = base or base_de_l_appel(appel)
    neufs = Neufs()
    contenu = appel.args.get("content")
    for brut in _variantes(appel.args.get("path")):
        if appel.outil == "write_file" and isinstance(contenu, str):
            neufs.noter(base.plein(brut), contenu)
        elif appel.outil == "patch" and "old_string" in appel.args:
            p = base.plein(brut)
            avant = _lire(p)
            if avant is not None:
                neufs.noter(p, _remplacer(avant, appel.args))
    texte = appel.args.get("patch")
    if appel.outil == "patch" and isinstance(texte, str):
        _simuler(base, operations_v4a(texte), neufs)
    return neufs


def _refus_du_chemin(chemin: Path, appel: Appel, neufs: Neufs) -> list[str]:
    manques = []
    for contenu in neufs.contenus.get(chemin) or [None]:
        manques += refus_hors_ancre(chemin, appel.reglages, contenu)
    for inconnu in neufs.inconnus.get(chemin, []):
        manques += refus_incertain(chemin, appel.reglages, inconnu.ajout, inconnu.avant)
    return manques


def juger(appel: Appel) -> list[Refus]:
    """La porte du rédacteur, puis la porte `gel` (J2, A6-4 : le fichier des critères gelés de la
    carte du worker, `portes.gel`), sur les mêmes chemins touchés et les mêmes formes."""
    base = base_de_l_appel(appel)
    touches = chemins_touches(appel)
    return _redacteur(appel, base, touches) + gel.juger_ecriture(appel, touches, base)


def _redacteur(
    appel: Appel, base: resolution.Resolveur, touches: list[str]
) -> list[Refus]:
    profil = appel.hermes.profil()
    neufs = contenus_neufs(appel, base)
    manques = []
    for brut in touches:
        if not base.lisible(brut):  # la base de Hermes ne se lit pas : prudence
            manques.append(MSG_RELATIF.format(brut=brut.strip()))
        # Chaque forme que Hermes peut écrire : le chemin plein et, si un lien la fait
        # différer, l'entrée (resolution.py) ; le refus de l'une suffit. Un chemin relatif
        # illisible garde aussi son jugement depuis le dossier de la séance.
        for chemin in base.formes(brut):
            manques += refus_du_redacteur(chemin, profil)
            manques += _refus_du_chemin(chemin, appel, neufs)
    if not manques:
        return []
    return [
        Refus(
            "redacteur",
            tuple(dict.fromkeys(manques)),
            carte=appel.carte_worker,
            board=appel.board_lu() if appel.en_worker else None,
        )
    ]
