"""La porte du Tableau : dans une séance de worker, aucune commande ne clôt, ne bloque, ne
réassigne ni n'écrit le Tableau, par aucune voie : ni `hermes kanban`, ni sa base, ni l'API HTTP
de la dorsale, ni un script écrit puis lancé (R02, W1). Le worker a ses outils `kanban_*`, tenus
par les autres portes.

Les outils jugés (`portes.commandes`) : `terminal` (`command`, `workdir`), `execute_code`
(`code`), et `process_manage`, dont `write` et `submit` écrivent un texte sur l'entrée d'un
processus lancé en fond par `terminal(background=true)` (tools/process_registry.py:2574-2600,
2680-2688, 2752-2758) : ce texte se juge comme une commande.

Les lectures, l'une ou l'autre suffit à refuser :
1. la commande Bash lue par l'analyseur du garde (A4, `garde.analyse.analyser_bash`) ; refusées,
   les actions qui écrivent un board (`board`, `carte`, `triage_modele`, `gestion_board`,
   `cible_implicite` d'un `hermes kanban`), une écriture de la base (`kanban.db`, `-wal`, `-shm`,
   tout ce qui est sous `<racine>/kanban/` hors des espaces de travail des cartes, la base
   épinglée `HERMES_KANBAN_DB`, un lien posé vers elle ; `portes.espace`, W1b), et `sqlite3`
   sur une base qu'il ne sait pas lire ; un chemin relatif se juge depuis le dossier de la
   séance ou un `cd` de la même commande, jamais depuis un `cd` d'un appel précédent ;
2. le texte d'une commande comme d'un code : un marqueur de la base (`portes.tableau.marqueurs`),
   ou le mot `kanban` suivi, à `portes.tableau.distance_verbe` mots au plus, d'une action
   `hermes kanban` qui écrit (`garde.hermes_vocabulaire.ACTIONS["kanban"]` moins
   `garde.hermes_argv.LECTURE_ACTIONS`) ;
3. une commande calculée à l'exécution (`eval`, `bash -c "$(…)"`, `… | sh`, programme ou argument
   de `hermes` calculé), refusée faute de pouvoir la lire (`portes.calcul`) ;
4. la voie HTTP : le chemin de l'API du Tableau, le port ou le jeton de la dorsale, son relevé,
   cherchés aussi dans chaque mot tel que le shell le rend (guillemets collés, barres inverses,
   `$'…'`, accolades, variables posées dans la commande, sortie d'un `printf`, `echo` ou `$((…))`
   connus) ; un mot calculé collé à un morceau du chemin ; un chemin, glob compris, qui désigne le
   dossier des verrous (`portes.dorsale`, `portes.rendu`, `portes.verrous`, `portes.tableau.api`) ;
   un client réseau dont la cible se calcule à l'exécution (`$(… | rev)`, `$(… | base64 -d)`,
   variable inconnue), sauf un GET vers un hôte écrit hors de la boucle locale (`portes.reseau`,
   W1b) ; et, depuis la seconde reprise de W1b, celle que bash rend en chemin `/dev/fd/N`
   (`curl -K <(…)`, `wget -i <(…)`, `portes.rendu`), ou que curl calcule lui-même par son
   globbing (`[47900-47999]`, `kanba[n-n]`, sauf `-g`) ou un `--expand-url "{{v}}"`, sur sa
   ligne de commande comme dans un fichier lu par `-K` ; tout glob de curl est aussi déployé
   avant de chercher le chemin et le port (`portes.globs_curl`) ;
5. les scripts lancés, lus avant de partir et jugés par ces mêmes lectures, comme une commande
   (shell) ou un code (autre langue), jusqu'à `portes.tableau.scripts.profondeur_max` scripts
   imbriqués (`portes.scripts`, `portes.lecture`, `portes.executions`, `portes.tableau.scripts`),
   avec ce que lancent
   les lanceurs de tâches (pytest, make, npm, yarn, pnpm, bun, git, awk, watch, curl -K, wget -i,
   `portes.lanceurs`) et les variables qui font lancer un fichier (`BASH_ENV`, `GIT_PAGER`...,
   `portes.variables`) ;
6. `read_file` et `search_files` (`portes.lectures`) : leur chemin, et chacun de ses morceaux, ne
   désigne pas le dossier des verrous ; le `file_glob` d'une recherche n'y fait pas entrer rg
   (`juger_lecture`, `portes.verrous.fouille`, W1b) ;
7. au terminal, une lecture récursive dont une racine écrite dans la commande (`~`, `/`,
   `$HOME`, `.` après un `cd ~` de la même commande) contient le dossier des verrous et qui
   entre dans les dossiers cachés : `grep -r`, `-R`, `-d recurse` ; `rg --hidden`, `-.`, `-uu`,
   ou un `--glob` jugé seul comme un `file_glob` ; `find` avec `-exec`, `-ok`, ou dont la liste
   part vers un lecteur (`xargs`, `read`, `$(find …)`) ; une racine calculée à l'exécution
   (`portes.fouilles`, seconde reprise de W1b). Ce qui y échappe est écrit plus bas (paquet L).

Les chemins se comparent sur le volume réel (V2, `empire_harnais.chemins`). Le doute refuse.

Limites connues, écrites (seconde reprise W1b, 29/10) :
- le calcul fait dans le code d'un interpréteur : chaînes concaténées ou décodées (`'kan'+'ban'`,
  base64, `chr`), le port trouvé en sondant la boucle locale et le jeton tiré de `GET /` de la
  dorsale, un chemin des verrous bâti morceau par morceau, une URL qu'un code lit dans un fichier ;
- un client réseau absent de `portes.tableau.api.clients` ou copié sous un autre nom ; un GET
  calculé vers un nom d'hôte écrit qui mène à la boucle locale (un GET n'écrit pas le Tableau) ;
  un client lancé par `find -exec`, `parallel` ou un autre lanceur d'arguments que `xargs` ; un
  lien vers la base posé par le code d'un interpréteur ; pour curl, le `.curlrc` et un fichier
  `-K` imbriqué (`config = …` dans un fichier de configuration) ne passent pas par la porte
  réseau (le `.curlrc` de `CURL_HOME`, `XDG_CONFIG_HOME` ou `HOME` de la séance est lu comme un
  texte, son glob déployé jusqu'à 4096 adresses ; pas celui que désigne une variable posée
  dans la commande même), ni une URL globbée de plus de 4096 adresses dans un code ;
- les lectures récursives que `portes.fouilles` ne connaît pas : une copie de la maison puis une
  lecture ailleurs (`cp -R ~ x`, `rsync -a ~ x`, `tar c ~`, `zip -r`, `ditto`), `ag -u`, `ack`,
  `fd -H -x`, `git grep --no-index`, `du`, un code qui parcourt la maison (`os.walk`) ; `find`
  dont la liste va dans un fichier (`-fprint`) relu plus tard ;
- les lanceurs non lus : `just`, `task`, `rake`, `invoke`, `nox`, `tox`, `poe`, les scripts de
  `pyproject.toml` (`pdm run`, `hatch run`), `npx`, `cargo`, `go run`, `deno task`, gradle ; les
  dépendances installées (`node_modules`, leurs scripts d'installation) ; `include.path` de git et
  `GIT_CONFIG_*` ; `PYTHONPATH`, `PERL5OPT`, `RUBYOPT`, `LD_PRELOAD` ;
- un module importé hors du dossier, un `require` de JavaScript, un programme compilé ;
- un script changé par un processus de fond entre le jugement et le lancement.
Limites écrites de J1 (paquet L, 29/10 ; docs/portes.md, « Les limites écrites de J1 ») :
- le dossier de la séance d'un appel à l'autre : la porte juge depuis `ctx.session_cwd()`,
  Hermes lance la commande suivante là où la précédente a fini (`cd ~`, puis `grep -r … .` ou
  `read_file` relatif ; `cd <racine>/kanban`, puis `echo x > current`) ;
- `cd` sans argument, `cd -`, des `cd` qui se suivent (`cd ~/projets && cd ..`) : seul un `cd`
  à cible écrite est retenu, joint au dossier de la séance sans composition ;
- rg à plusieurs globs : chacun est jugé seul, rg les applique ensemble ;
- `CURL_HOME` ou `XDG_CONFIG_HOME` posés dans la commande même (`CURL_HOME=. curl …`).
Ce qui les tient en J1 : pas de terminal ni d'`execute_code` pour un worker sous les portes,
dans l'installation de production, sauf la carte de R64 de la seconde démonstration
(`poste-essai`, `[file, terminal]` le 30/10 de 9 h 19 min 12 s à 9 h 19 min 55 s ;
docs/portes.md, « Les limites écrites de J1 »). Au jalon qui en donnera un : la dorsale
Docker de Hermes.
Une clôture faite ainsi pendant que la carte est prise est rattrapée depuis W2 (`85e96df`,
conforme) : le vrai gestionnaire du PATCH (`force=True`) clôt une carte prise par un vrai
`dispatch_once`, et l'observateur écrit une fiche et une carte fille
(`tests/observateur/test_hors_outil.py:78-86`, `tests/observateur/scenarios.py:254-270`). Rien,
en J1, ne rattrape un blocage, une réassignation ou un commentaire faits ainsi.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from pathlib import Path

from empire_harnais.garde import hermes_vocabulaire
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.bash_outils import profil_alias, programme_lance
from empire_harnais.garde.hermes_argv import LECTURE_ACTIONS
from empire_harnais.garde.reglages import Reglages, construire
from empire_harnais.garde.regles import Action

from . import dorsale, espace, verrous
from .appel import Appel
from .calcul import Lecteur
from .cibles import Commande
from .langues import sans_commentaires
from .refus import Refus
from .reglages import lire
from .scripts import Lus, Scripts

GENRES_TABLEAU = frozenset({"board", "carte", "triage_modele", "gestion_board"})
VERBES_ECRITURE = (hermes_vocabulaire.ACTIONS["kanban"] - LECTURE_ACTIONS) - {"boards"}
MOT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
CONSEIL = (
    "le worker clôt, bloque et commente par ses outils kanban_*, que les portes jugent"
)
PROCESSUS = "process_manage"
ENTREES = frozenset({"write", "submit"})  # tools/process_registry.py:2685-2686


def _tete(action: Action) -> str:
    return action.detail.split(" : ")[0]


def _par_le_garde(actions: list[Action], appel: Appel, reg: Reglages) -> list[str]:
    manques = []
    juges: dict[
        str, bool
    ] = {}  # un script écrit cent fois le même journal : jugé une fois
    for a in actions:
        kanban = "kanban" in _tete(a).split()
        if a.genre in GENRES_TABLEAU or (a.genre == "cible_implicite" and kanban):
            manques.append(f"commande qui écrit le Tableau : {_tete(a)}")
        elif a.genre == "ecriture" and a.chemin:
            if a.chemin not in juges:
                juges[a.chemin] = espace.base_du_tableau(
                    a.chemin, reg.racine_hermes, appel.environ
                )
            if juges[a.chemin]:
                manques.append(
                    f"écriture de la base du Tableau : {Path(a.chemin).name}"
                )
        elif a.genre == "illisible" and a.detail.startswith("sqlite3"):
            manques.append("sqlite3 sur une base que la porte ne sait pas lire")
    return manques


def _par_le_texte(texte: str, appel: Appel) -> list[str]:
    manques = [
        f"le texte nomme la base du Tableau ({m})"
        for m in (
            str(x) for x in lire(appel.reglages, "portes.tableau.marqueurs") or []
        )
        if m.casefold() in texte.casefold()
    ]
    distance = int(lire(appel.reglages, "portes.tableau.distance_verbe"))
    mots = [m.lower() for m in MOT.findall(texte)]
    for i, mot in enumerate(mots):
        if mot != "kanban":
            continue
        verbe = next(
            (v for v in mots[i + 1 : i + 1 + distance] if v in VERBES_ECRITURE), None
        )
        if verbe:
            manques.append(f"le texte lance « kanban {verbe} », qui écrit le Tableau")
    return manques


@dataclass(frozen=True)
class _Juge:
    """Juge une commande ou un code de la séance, et les scripts qu'ils lancent."""

    appel: Appel
    reg: Reglages
    cwd: Path
    lecteur: Lecteur
    scripts: Scripts | None  # None : la lecture des scripts est coupée
    borne: int

    def commande(
        self,
        texte: str,
        profondeur: int = 0,
        vus: frozenset[Path] = frozenset(),
        brut: str | None = None,
    ) -> list[str]:
        """`texte` : la commande que lisent le garde, le calcul et les scripts ; `brut` : le
        texte entier, commentaires compris, que lisent les marqueurs (le doute refuse)."""
        brut = texte if brut is None else brut
        env = dict(self.appel.environ)
        actions = analyser_bash(texte, str(self.cwd), self.reg, env)
        calculs = [
            f"commande calculée à l'exécution : {m}"
            for m in self.lecteur.calculs(texte)
        ]
        manques = (
            _par_le_garde(actions, self.appel, self.reg)
            + espace.liens(texte, self.cwd, self.reg.racine_hermes, env)
            + calculs
            + _par_le_texte(brut, self.appel)
            + dorsale.juger(brut, self.appel, "commande", [self.cwd])
        )
        if self.scripts is not None:
            ecrits = list(
                dict.fromkeys(
                    a.chemin for a in actions if a.genre == "ecriture" and a.chemin
                )
            )
            lus = self.scripts.de_commande(texte, ecrits)
            manques += self._scripts(lus, profondeur, vus)
        return manques

    def code(
        self,
        texte: str,
        profondeur: int = 0,
        vus: frozenset[Path] = frozenset(),
        dossier: Path | None = None,
    ) -> list[str]:
        bases = list(dict.fromkeys(b for b in (dossier, self.cwd) if b is not None))
        manques = _par_le_texte(texte, self.appel) + dorsale.juger(
            texte, self.appel, "code", bases
        )
        if self.scripts is not None:
            lus = self.scripts.de_code(texte, dossier)
            manques += self._scripts(lus, profondeur, vus)
        return manques

    def ailleurs(self, cwd: Path) -> _Juge:
        """Le même juge, depuis un autre dossier (une recette de `make -C`, un `package.json`
        d'un `--prefix`)."""
        scripts = self.scripts.ailleurs(cwd) if self.scripts is not None else None
        return replace(self, cwd=cwd, scripts=scripts)

    def _scripts(self, lus: Lus, profondeur: int, vus: frozenset[Path]) -> list[str]:
        manques = list(lus.manques)
        for s in lus.scripts:
            if s.chemin in vus:
                continue  # un script qui se relance : déjà jugé dans cette chaîne
            if profondeur >= self.borne:
                manques.append(
                    f"script {s.nom} : scripts imbriqués trop profond pour être lus "
                    f"(borne {self.borne})"
                )
                continue
            suite = vus | {s.chemin}
            if s.shell:
                lu = sans_commentaires(s.texte)
                sous = self.commande(lu, profondeur + 1, suite, brut=s.texte)
            else:
                sous = self.code(s.texte, profondeur + 1, suite, s.chemin.parent)
            manques += [f"script {s.nom} : {m}" for m in sous]
        return manques + self._commandes(lus.commandes, profondeur, vus)

    def _commandes(
        self, commandes: list[Commande], profondeur: int, vus: frozenset[Path]
    ) -> list[str]:
        """Les commandes qu'un lanceur exécute (recette, script de package.json, alias `!` de
        git, texte de watch, chaîne d'awk, commande d'un code), jugées comme une commande."""
        manques: list[str] = []
        for c in commandes:
            if c.chemin is not None and c.chemin in vus:
                continue
            if profondeur >= self.borne:
                manques.append(
                    f"{c.nom} : commandes imbriquées trop profond pour être lues "
                    f"(borne {self.borne})"
                )
                continue
            juge = self if c.dossier is None else self.ailleurs(c.dossier)
            suite = vus | ({c.chemin} if c.chemin is not None else set())
            lu = sans_commentaires(c.texte)
            sous = juge.commande(
                lu, profondeur + 1, frozenset(suite), brut=c.brut or c.texte
            )
            manques += [f"{c.nom} : {m}" for m in sous]
        return manques


def _juge(appel: Appel) -> _Juge:
    reg = construire(appel.reglages)
    brut = str(appel.args.get("workdir") or "") if appel.outil == "terminal" else ""
    cwd = appel.chemin(brut) if brut else appel.dossier()

    connus: dict[str, bool] = {}  # un script nomme cent fois le même programme

    def est_hermes(mot: str) -> bool:
        if mot not in connus:
            lance = programme_lance(mot, {"hermes"}, appel.environ, str(cwd))
            connus[mot] = lance == "hermes" or profil_alias(mot, reg) is not None
        return connus[mot]

    scripts = None
    if lire(appel.reglages, "portes.tableau.scripts.lire") is True:
        scripts = Scripts(
            dict(appel.environ),
            cwd,
            est_hermes,
            int(lire(appel.reglages, "portes.tableau.scripts.octets_max")),
            lire(appel.reglages, "portes.tableau.scripts.extensions") or (),
            int(lire(appel.reglages, "portes.tableau.scripts.fichiers_max")),
        )
    borne = int(lire(appel.reglages, "portes.tableau.scripts.profondeur_max"))
    return _Juge(appel, reg, cwd, Lecteur(appel.environ, est_hermes), scripts, borne)


def _entree_du_processus(appel: Appel) -> str:
    """Le texte que `process_manage` écrit sur l'entrée d'un processus, sinon rien."""
    if str(appel.args.get("action") or "") not in ENTREES:
        return ""
    return str(appel.args.get("data") or "")


def juger(appel: Appel) -> list[Refus]:
    if not appel.en_worker:
        return []
    juge = _juge(appel)
    if appel.outil == "terminal":
        manques = juge.commande(str(appel.args.get("command") or ""))
    elif appel.outil == PROCESSUS:
        manques = juge.commande(_entree_du_processus(appel))
    else:
        manques = juge.code(str(appel.args.get("code") or ""))
    return _refus(appel, manques)


def juger_navigateur(appel: Appel) -> list[Refus]:
    """Le navigateur (`portes.navigateur`) : en worker, ses arguments entiers (url, expression,
    paramètres CDP, code) ne visent ni l'API du Tableau, ni le port, ni le jeton de la dorsale."""
    if not appel.en_worker:
        return []
    texte = json.dumps(appel.args, ensure_ascii=False, default=str)
    return _refus(appel, dorsale.juger(texte, appel, "texte"))


def juger_lecture(appel: Appel) -> list[Refus]:
    """Les lectures (`portes.lectures`) : en worker, `read_file` et `search_files` ne lisent pas
    le dossier des verrous de la dorsale, où dort son jeton, ni un dossier qui le contient sous
    la maison. `search_files` sur la maison ou plus haut ne livre pas le jeton sans glob, et
    seulement parce que les verrous sont sous un dossier caché : rg saute les dossiers cachés
    (tools/file_operations_search.py:614). Mais Hermes lui passe `file_glob` en `--glob`
    (1066-1067), et un glob qui désigne ce dossier caché l'y fait entrer : `file_glob: "*"`
    sur `~` a rendu le jeton dans un vrai worker (second Contrôleur de W1). Un tel glob est
    refusé (`verrous.fouille`) ; la recherche de noms (`target: files`) ne rend que des chemins.
    Un `path` qui n'existe pas est jugé morceau par morceau, comme Hermes le fouille. Un `path`
    relatif part du dossier de la séance, et non de celui où un `cd` d'un appel précédent a
    mené le terminal, où Hermes l'ancre (limite écrite, docs/portes.md)."""
    if not appel.en_worker:
        return []
    chemin = str(appel.args.get("path") or ".")
    recherche = appel.outil == "search_files" and appel.args.get("target") != "files"
    motif = appel.args.get("file_glob") if recherche else None
    manques = verrous.juger_lecture(
        chemin,
        str(motif) if motif else None,
        recherche,
        [appel.dossier()],
        appel.environ,
    )
    return _refus(appel, manques)


def _refus(appel: Appel, manques: list[str]) -> list[Refus]:
    if not manques:
        return []
    manques = list(dict.fromkeys(manques)) + [CONSEIL]
    return [
        Refus(
            "tableau",
            tuple(manques),
            carte=appel.carte_worker,
            board=appel.board_lu(),
            board_arg=None,
        )
    ]
