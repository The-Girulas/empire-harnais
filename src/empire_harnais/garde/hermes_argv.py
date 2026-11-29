"""Lire un argv de `hermes` : ce qu'il écrit, et où.

Relevé dans la v0.22.5 installée (`hermes --help` et sous-aides, 28 octobre 2026) :
- `-p/--profile` est lu avant argparse, en sautant la valeur des drapeaux de premier niveau,
  jusqu'au premier `--` ou jusqu'à `--args` quand `mcp` puis `add` le précèdent : ce qui suit
  est l'argv du serveur MCP (`hermes_cli/main.py:437-449`, `475-515`, ligne 496 ;
  `hermes_cli/_parser.py:16-26`) ; sans lui, Hermes prend `active_profile` ou `default` :
  la cible est implicite (EX-269) ;
- argparse accepte tout préfixe non ambigu d'une option longue : `HermesArgumentParser` garde
  `allow_abbrev=True` (`hermes_cli/_parser.py:351`, aucun `allow_abbrev` dans `hermes_cli`),
  vérifié sur le parseur réel (`--assig` vaut `--assignee`, `--tools` vaut `--toolsets`) ;
  un préfixe ambigu ou une option inconnue arrête tout (`parse_args`, `main.py:3163`, `3418-3433`) ;
- le Tableau vit à la racine, commun à tous les profils : `-p` n'y change rien, la cible
  d'une écriture est le board (`hermes_cli/kanban_db.py:400-414`) ; sans `--board`, Hermes
  prend `HERMES_KANBAN_BOARD`, puis `<racine>/kanban/current`, puis `default`
  (`hermes_cli/kanban_parser.py:467-474`, `kanban_db.py:417-450`) ;
- une carte s'assigne par `create --assignee`, `swarm --worker/--verifier/--synthesizer`,
  `assign`, `reassign` et `request-review --reviewer`, qui réassigne la carte avant la revue
  (`kanban_parser.py:167`, `224-227`, `251`, `261-263`, `338` ; `kanban_db.py:3262-3270`) ;
- `profile use` écrit `<racine>/active_profile` (`hermes_cli/profiles.py:295-296`) ;
  `profile export` sans `-o` écrit sous `profile-exports/` de la racine (`hermes profile export --help`).
"""

from __future__ import annotations

import os

from empire_harnais.garde import hermes_vocabulaire as vocab
from empire_harnais.garde.reglages import Reglages, absolu, normaliser_profil
from empire_harnais.garde.regles import Action


def _mots(texte: str) -> frozenset[str]:
    return frozenset(texte.split())


# hermes_cli/_parser.py:22-26 : drapeaux de premier niveau qui prennent une valeur.
VALEURS_TOP = _mots("-z --oneshot -m --model --provider --reasoning -t --toolsets")
VALEURS_TOP |= _mots("-r --resume -s --skills --usage-file --in")
OPTIONNELLES_TOP = _mots("-c --continue")
_NOM_PROFIL = vocab.NOM  # hermes_cli/main.py:431

# `hermes --help` (v0.22.5) : commandes de premier niveau qui ne font que lire.
LECTURE_TOP = _mots("status dump insights usage monitoring logs prompt-size journey")
LECTURE_TOP |= _mots("learning memory-graph version completion security help")
# `hermes config` affiche la configuration ; `hermes fallback [list]` la chaîne de repli.
LECTURE_SANS_ACTION = _mots("config fallback")
# Actions de lecture relevées dans les sous-aides (cron, config, kanban, profile, plugins...).
LECTURE_ACTIONS = _mots(
    "list ls show status info current get path env-path check inspect"
)
LECTURE_ACTIONS |= _mots(
    "search browse audit history runs stats tail watch log context"
)
LECTURE_ACTIONS |= _mots("assignees attachments notify-list diagnostics diag pinned")
LECTURE_ACTIONS |= _mots("list-modified diff catalog capabilities")
# Commandes qui touchent toute l'installation (code, sauvegarde, arrêt d'urgence).
INSTALLATION = _mots("update uninstall pause resume backup import")
# Commandes qui écrivent la config.yaml du profil : pour `default`, la configuration racine.
ECRIVENT_CONFIG = _mots("config model moa fallback tools setup memory mcp plugins skin")
ECRIVENT_CONFIG |= _mots("secrets egress migrate codex-runtime portal computer-use")
ECRIVENT_CONFIG |= _mots("whatsapp whatsapp-cloud slack lsp skills")
# `hermes gateway --help` : actions qui installent, lancent ou relancent le service launchd.
GATEWAY_SERVICE = _mots(
    "install uninstall start restart run ensure migrate migrate-legacy"
)

# `hermes kanban --help` : la seule option du groupe qui prend une valeur.
KANBAN_VALEURS = _mots("--board")
# `hermes kanban reassign --help` (kanban_parser.py:261-267) ; `assign` n'a pas d'option.
REASSIGN_VALEURS = _mots("--reason")
# Options qui assignent une carte, par action (kanban_parser.py:167, 224-227, 338).
ASSIGNENT = {
    "create": ("--assignee",),
    "swarm": ("--worker", "--verifier", "--synthesizer"),
    "request-review": ("--reviewer",),
}
# Sur un board de production, refusés (décision du pilote, reprise A4) : `specify` et
# `decompose` appellent le modèle et `decompose` choisit les assignés
# (kanban_specify.py:146-176, kanban_decompose.py:184-190, 317-325) ; `boards rm` (alias
# `remove`, `delete`) et `rename` retirent ou renomment le board (kanban_parser.py:111-120).
TRIAGE_MODELE = _mots("specify decompose")
GESTION_BOARD = _mots("rm remove delete rename")
# `hermes profile <action> --help`.
PROFILE_VALEURS = _mots("--clone-from --description --text --name -o --output")
DESCRIBE_ECRIT = _mots("--text --auto --overwrite --all")


def _option(arg: str) -> str:
    return arg.split("=", 1)[0]


def _designe(arg: str, option: str) -> bool:
    """Vrai si `arg` nomme `option`, en entier ou abrégée comme argparse l'accepte.

    Un préfixe ambigu fait échouer argparse sans rien lancer : le lire comme l'option
    ne peut que refuser davantage.
    """
    nom = _option(arg)
    if nom == option:
        return True
    return (
        option.startswith("--") and nom.startswith("--") and len(nom) > 2
    ) and option.startswith(nom)


def _prend_valeur(arg: str, options: frozenset[str]) -> bool:
    """L'option attend sa valeur dans le mot suivant (ni `=`, ni drapeau)."""
    return "=" not in arg and any(_designe(arg, o) for o in options)


def _dans_mcp_add(argv: list[str], i: int) -> bool:
    """`mcp` puis `add` avant l'indice i, comme `_inside_mcp_add_args` (main.py:437-449)."""
    try:
        argv.index("add", argv.index("mcp", 0, i) + 1, i)
    except ValueError:
        return False
    return True


def _arret(argv: list[str], i: int) -> bool:
    """Hermes cesse de chercher -p à `--` et à `--args` de `mcp add` (main.py:496)."""
    return argv[i] == "--" or (argv[i] == "--args" and _dans_mcp_add(argv, i))


def profil_explicite(argv: list[str]) -> str | None:
    """Le profil nommé par `-p`/`--profile`, lu comme `_scan_profile_flag` (main.py:475-515)."""
    i = 0
    while i < len(argv):
        arg = argv[i]
        if _arret(argv, i):
            return None
        if arg in ("-p", "--profile") and i + 1 < len(argv):
            valeur = argv[i + 1].strip().casefold()
            return valeur if _NOM_PROFIL.match(valeur) else None
        if arg.startswith("--profile="):
            valeur = arg.split("=", 1)[1].strip().casefold()
            return valeur if _NOM_PROFIL.match(valeur) else None
        prend = (
            "=" not in arg
            and i + 1 < len(argv)
            and (
                arg in VALEURS_TOP
                or (arg in OPTIONNELLES_TOP and not argv[i + 1].startswith("-"))
            )
        )
        i += 2 if prend else 1
    return None


def _commande(argv: list[str]) -> tuple[str | None, list[str]]:
    """(commande, arguments qui la suivent), drapeaux de premier niveau et `-p` sautés.

    Les drapeaux se lisent comme argparse (abrégés compris) ; `-p` n'est retiré par Hermes
    qu'avant l'arrêt de sa lecture (`--`, `--args` de `mcp add`).
    """
    i, arrete = 0, False
    while i < len(argv):
        arg = argv[i]
        arrete = arrete or _arret(argv, i)
        suivant_libre = i + 1 < len(argv) and not argv[i + 1].startswith("-")
        avec_valeur = (
            (arg in ("-p", "--profile") and not arrete)
            or _prend_valeur(arg, VALEURS_TOP)
            or (_prend_valeur(arg, OPTIONNELLES_TOP) and suivant_libre)
        )
        if avec_valeur:
            i += 2
        elif arg.startswith("-"):
            i += 1
        else:
            return arg, argv[i + 1 :]
    return None, []


def positionnels(args: list[str], valeurs: frozenset[str]) -> list[str]:
    """Les arguments positionnels, en sautant la valeur des options connues (même abrégées)."""
    sortie, i = [], 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            return sortie + args[i + 1 :]
        if arg.startswith("-"):
            i += 2 if _prend_valeur(arg, valeurs) else 1
            continue
        sortie.append(arg)
        i += 1
    return sortie


def _valeurs_de(args: list[str], option: str) -> list[str]:
    """Les valeurs données à `option` (`--opt v`, `--opt=v`, ou un préfixe non ambigu)."""
    trouvees = []
    for i, arg in enumerate(args):
        if not _designe(arg, option):
            continue
        if "=" in arg:
            trouvees.append(arg.split("=", 1)[1])
        elif i + 1 < len(args):
            trouvees.append(args[i + 1])
    return trouvees


def _lecture(
    argv: list[str], commande: str | None, action: str | None, reste: list[str]
) -> bool:
    avant_fin = argv[: argv.index("--")] if "--" in argv else argv
    if {"-h", "--help"} & set(avant_fin) or (
        commande is None and {"--version", "-V"} & set(avant_fin)
    ):
        return True
    if commande in LECTURE_TOP:
        return True
    if commande == "doctor":
        return not ({"--fix", "--ack"} & {_option(a) for a in reste})
    if commande == "profile" and action == "describe":
        return not (DESCRIBE_ECRIT & {_option(a) for a in reste})
    if action is None:
        return commande in LECTURE_SANS_ACTION
    return action in LECTURE_ACTIONS


def actions_hermes(
    argv: list[str], reg: Reglages, cwd: str, profil_alias: str | None = None
) -> list[Action]:
    """Les actions d'écriture d'un appel `hermes` (argv sans le nom du binaire). Vide : lecture."""
    profil = profil_alias or profil_explicite(argv)
    commande, reste = _commande(argv)
    groupe = positionnels(
        reste, KANBAN_VALEURS if commande == "kanban" else frozenset()
    )
    action = groupe[0] if groupe else None
    detail = resume(argv)
    if _lecture(argv, commande, action, reste):
        return []
    if commande == "kanban":
        return _kanban(reste, reg, detail)
    if commande == "profile":
        return _profile(action, reste, reg, cwd, detail)
    if commande in INSTALLATION:
        return [Action("profil", profil="default", detail=detail)]
    if profil is None:
        return [Action("cible_implicite", detail=f"{detail} : profil non nommé")]
    actions = [Action("profil", profil=profil, detail=detail)]
    if normaliser_profil(profil) == "default" and commande in ECRIVENT_CONFIG:
        actions.append(Action("config_racine", detail=detail))
    if commande == "gateway" and (
        action in GATEWAY_SERVICE or normaliser_profil(profil) == "default"
    ):
        actions.append(Action("service", detail=detail))
    return actions


def _tete_kanban(reste: list[str]) -> tuple[str | None, list[str]]:
    """(board nommé ou None, arguments qui suivent les options du groupe `kanban`)."""
    tete: list[str] = []
    for arg in reste:
        if not arg.startswith("-") and not (
            tete and _prend_valeur(tete[-1], KANBAN_VALEURS)
        ):
            break
        tete.append(arg)
    boards = _valeurs_de(tete, "--board")  # argparse garde la dernière valeur
    return (boards[-1] if boards else None), reste[len(tete) :]


def _kanban(reste: list[str], reg: Reglages, detail: str) -> list[Action]:
    board, args = _tete_kanban(reste)
    action, apres = (args[0], args[1:]) if args else (None, [])
    if action == "boards":
        return _boards(apres, reg, detail)
    if board is None:
        return [Action("cible_implicite", detail=f"{detail} : board non nommé")]
    return _cartes(action, apres, board, detail)


def _boards(apres: list[str], reg: Reglages, detail: str) -> list[Action]:
    sous = positionnels(apres, frozenset())
    if sous and sous[0] in ("switch", "use"):
        # Le pointeur de board courant est commun à toute l'installation (kanban_db.py:417-419).
        return [
            Action(
                "ecriture",
                chemin=os.path.join(reg.racine_hermes, "kanban", "current"),
                detail=detail,
            )
        ]
    board = sous[1] if len(sous) > 1 else None
    genre = "gestion_board" if sous[:1] and sous[0] in GESTION_BOARD else "board"
    return [Action(genre, board=board, detail=detail)]


def _cartes(
    action: str | None, apres: list[str], board: str, detail: str
) -> list[Action]:
    if action in TRIAGE_MODELE:
        return [Action("triage_modele", board=board, detail=detail)]
    assignes: list[str] = []
    if action in ("assign", "reassign"):
        assignes = positionnels(apres, REASSIGN_VALEURS)[1:2]
    for option in ASSIGNENT.get(action or "", ()):
        valeurs = _valeurs_de(apres, option)
        if option == "--worker":  # PROFILE:TITLE[:SKILL,SKILL] (kanban_parser.py:224)
            valeurs = [v.split(":", 1)[0] for v in valeurs]
        assignes += valeurs
    if not assignes:
        return [Action("board", board=board, detail=detail)]
    return [Action("carte", board=board, assigne=a, detail=detail) for a in assignes]


def _profile(
    action: str | None, reste: list[str], reg: Reglages, cwd: str, detail: str
) -> list[Action]:
    pos = positionnels(reste, PROFILE_VALEURS)[1:]
    if action == "use":
        return [
            Action(
                "ecriture",
                chemin=os.path.join(reg.racine_hermes, "active_profile"),
                detail=detail,
            )
        ]
    if action == "export":
        sorties = _valeurs_de(reste, "-o") + _valeurs_de(reste, "--output")
        chemin = (
            absolu(sorties[-1], cwd)
            if sorties
            else os.path.join(reg.racine_hermes, "profile-exports")
        )
        return [Action("ecriture", chemin=chemin, detail=detail)]
    if action in ("import", "install"):
        noms = _valeurs_de(reste, "--name")
        pos = noms[-1:]
    if action == "describe" and "--all" in reste:
        pos = list(reg.profils_en_service)
    if action == "rename":
        pos = pos[:2]
    else:
        pos = pos[:1]
    if not pos:
        return [Action("cible_implicite", detail=f"{detail} : profil non nommé")]
    return [Action("profil", profil=p, detail=detail) for p in pos]


def resume(argv: list[str]) -> str:
    """`hermes` suivi des seuls mots d'un vocabulaire connu, sans aucun contenu.

    Gardés : `-p <profil>` (forme validée par `profil_explicite`), la commande et son
    action relevées dans les aides (`hermes_vocabulaire`), `--board <slug>` à la forme d'un
    slug. Tout autre mot (prompt, titre, message, nom libre) devient « ? ».
    """
    mots = ["hermes"]
    profil = profil_explicite(argv)
    if profil:
        mots += ["-p", profil]
    commande, reste = _commande(argv)
    if commande is None:
        return " ".join(mots + ["chat"])
    mots.append(vocab.connu(commande, vocab.COMMANDES))
    if commande not in vocab.COMMANDES:
        return " ".join(mots)
    kanban = commande == "kanban"
    board = _tete_kanban(reste)[0] if kanban else None
    mots += ["--board", vocab.nom(board)] if board else []
    suite = positionnels(reste, KANBAN_VALEURS if kanban else frozenset())
    if suite:
        mots.append(vocab.connu(suite[0], vocab.ACTIONS[commande]))
    if kanban and suite[:1] == ["boards"] and len(suite) > 1:
        mots.append(vocab.connu(suite[1], vocab.ACTIONS_BOARDS))
    return " ".join(mots)
