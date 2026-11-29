"""Relevé, dans le code installé de Hermes, des sortes d'événements écrites dans `task_events`.

Lecture par AST seulement (aucun import de Hermes, rien n'est exécuté) :
- chaque appel à `_append_event` (hermes_cli/kanban_db.py:1845-1853), la sorte en troisième
  argument ou en argument `kind` ; une sorte non littérale est résolue par trois règles :
  paramètre de la fonction englobante (valeurs passées par chaque appelant), élément d'un
  tuple rendu par une fonction (`_route_block`), champ d'une dataclass (`_DeadWorker`) ;
- chaque `INSERT INTO task_events` écrit à la main (hermes_cli/kanban_transfer.py:279,
  plugins/kanban/dashboard/plugin_api.py:686 et 780).
Une sorte qui ne se résout pas est rendue comme non résolue : le test échoue au lieu de deviner.

La portée d'une écriture est sa transaction : le bloc `with write_txn(...)` qui l'englobe,
sinon la fonction. Un changement d'état y est un `UPDATE tasks SET ... status = ...` (dans la
clause SET), ou l'appel d'une fonction de module du relevé qui en écrit un, directement ou
non (appel résolu par les imports réels du fichier, réexportations comprises).
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

INSERT = re.compile(
    r"INSERT\s+INTO\s+task_events\s*\(([^)]*)\)\s*VALUES\s*\(([^)]*)\)", re.I | re.S
)
SET = re.compile(r"UPDATE\s+tasks\s+SET\s+(.*?)(?:\bWHERE\b|$)", re.I | re.S)
STATUT = re.compile(r"(?<![\w.])status\s*=")
ECRIVAIN = "_append_event"
FONCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
Cle = tuple[str, str]  # (module, nom de fonction)


def fichiers(racine: Path) -> list[Path]:
    """Tout hermes_cli, la liaison worker de la passerelle et l'API du tableau de bord."""
    autres = [
        racine / "gateway" / "session_kanban.py",
        racine / "plugins" / "kanban" / "dashboard" / "plugin_api.py",
    ]
    return sorted((racine / "hermes_cli").glob("*.py")) + [
        f for f in autres if f.is_file()
    ]


def texte(noeud: ast.AST) -> str | None:
    """Le texte d'une chaîne, f-chaînes comprises (une partie calculée devient `{}`)."""
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
        return noeud.value
    if isinstance(noeud, ast.JoinedStr):
        return "".join(
            v.value if isinstance(v, ast.Constant) else "{}" for v in noeud.values
        )
    return None


def change_le_statut(sql: str) -> bool:
    return any(STATUT.search(m.group(1)) for m in SET.finditer(sql))


def nom_appele(appel: ast.Call) -> str | None:
    if isinstance(appel.func, ast.Name):
        return appel.func.id
    if isinstance(appel.func, ast.Attribute):
        return appel.func.attr
    return None


def litteraux(valeurs: list[ast.AST | None]) -> set[str] | None:
    """Les chaînes littérales, ou None dès qu'une valeur n'en est pas une."""
    if not valeurs or not all(
        isinstance(v, ast.Constant) and isinstance(v.value, str) for v in valeurs
    ):
        return None
    return {v.value for v in valeurs}


def argument(appel: ast.Call, nom: str, rang: int) -> ast.AST | None:
    cle = next((k.value for k in appel.keywords if k.arg == nom), None)
    if cle is not None:
        return cle
    return appel.args[rang] if rang < len(appel.args) else None


@dataclass(frozen=True)
class Ecriture:
    """Une écriture dans task_events : où, quelles sortes, dans quelle transaction."""

    fichier: str
    ligne: int
    sortes: frozenset[str]
    portee: ast.AST = field(compare=False, repr=False)


class Code:
    """Le code relevé : arbres, parents, imports, fonctions de module, appels par nom."""

    def __init__(self, racine: Path) -> None:
        self.racine = racine
        self.arbres = {
            f: ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
            for f in fichiers(racine)
        }
        self.module = {
            f: ".".join(f.relative_to(racine).with_suffix("").parts)
            for f in self.arbres
        }
        self.parent: dict[ast.AST, ast.AST] = {}
        self.fichier_de: dict[ast.AST, Path] = {}
        self.de_module: dict[Cle, ast.AST] = {}
        self.classes: dict[str, list[ast.ClassDef]] = defaultdict(list)
        self.fonctions: dict[str, list[ast.AST]] = defaultdict(list)
        self.appels: dict[str, list[ast.Call]] = defaultdict(list)
        self.imports: dict[str, dict[str, tuple[str, str | None]]] = {}
        for chemin, arbre in self.arbres.items():
            self._indexer(chemin, arbre)

    def _indexer(self, chemin: Path, arbre: ast.Module) -> None:
        module = self.module[chemin]
        for noeud in arbre.body:
            if isinstance(noeud, FONCTION):
                self.de_module[(module, noeud.name)] = noeud
        self.imports[module] = self._table_imports(module, arbre)
        for noeud in ast.walk(arbre):
            self.fichier_de[noeud] = chemin
            for enfant in ast.iter_child_nodes(noeud):
                self.parent[enfant] = noeud
            if isinstance(noeud, FONCTION):
                self.fonctions[noeud.name].append(noeud)
            elif isinstance(noeud, ast.ClassDef):
                self.classes[noeud.name].append(noeud)
            elif isinstance(noeud, ast.Call) and nom_appele(noeud):
                self.appels[nom_appele(noeud)].append(noeud)

    def _table_imports(
        self, module: str, arbre: ast.Module
    ) -> dict[str, tuple[str, str | None]]:
        """Nom local -> (module, fonction) ou (module, None) pour un alias de module."""
        connus = set(self.module.values())
        table: dict[str, tuple[str, str | None]] = {}
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                for a in noeud.names:
                    if a.name in connus and a.asname:
                        table[a.asname] = (a.name, None)
            elif isinstance(noeud, ast.ImportFrom):
                base = (
                    ".".join(module.split(".")[: -noeud.level]) if noeud.level else ""
                )
                source = ".".join(p for p in (base, noeud.module or "") if p)
                for a in noeud.names:
                    local = a.asname or a.name
                    if f"{source}.{a.name}" in connus:
                        table[local] = (f"{source}.{a.name}", None)
                    elif source in connus:
                        table[local] = (source, a.name)
        return table

    # ------------------------------------------------------------ appels résolus

    def definition(self, module: str, nom: str, profondeur: int = 0) -> Cle | None:
        """La fonction de module que désigne `nom` dans `module`, réexportations suivies."""
        if (module, nom) in self.de_module:
            return (module, nom)
        cible = self.imports.get(module, {}).get(nom)
        if cible and cible[1] and profondeur < 5:
            return self.definition(cible[0], cible[1], profondeur + 1)
        return None

    def appele(self, appel: ast.Call) -> Cle | None:
        module = self.module[self.fichier_de[appel]]
        if isinstance(appel.func, ast.Name):
            return self.definition(module, appel.func.id)
        if isinstance(appel.func, ast.Attribute) and isinstance(
            appel.func.value, ast.Name
        ):
            alias = self.imports[module].get(appel.func.value.id)
            if alias and alias[1] is None:
                return self.definition(alias[0], appel.func.attr)
        return None

    # ------------------------------------------------------------ ancêtres et portée

    def ancetres(self, noeud: ast.AST):
        while noeud in self.parent:
            noeud = self.parent[noeud]
            yield noeud

    def fonction_de(self, noeud: ast.AST) -> ast.AST | None:
        return next((a for a in self.ancetres(noeud) if isinstance(a, FONCTION)), None)

    def portee(self, noeud: ast.AST) -> ast.AST:
        """Le bloc `with write_txn(...)` le plus proche, sinon la fonction, sinon le module."""
        for a in self.ancetres(noeud):
            if isinstance(a, ast.With) and any(
                isinstance(i.context_expr, ast.Call)
                and nom_appele(i.context_expr) == "write_txn"
                for i in a.items
            ):
                return a
            if isinstance(a, (*FONCTION, ast.Module)):
                return a
        return self.arbres[self.fichier_de[noeud]]

    # ------------------------------------------------------------ résolution des sortes

    def resoudre(self, expr: ast.AST | None, site: ast.AST) -> set[str] | None:
        """Les sortes possibles d'une expression ; None si une valeur n'est pas littérale."""
        if isinstance(expr, ast.Constant):
            return litteraux([expr])
        fonction = self.fonction_de(site)
        if isinstance(expr, ast.Name) and fonction is not None:
            parametres = [a.arg for a in fonction.args.args + fonction.args.kwonlyargs]
            if expr.id in parametres:
                return self._par_parametre(fonction, expr.id)
            return self._par_tuple_rendu(fonction, expr.id)
        if isinstance(expr, ast.Attribute):
            return self._par_champ(expr.attr)
        return None

    def _par_parametre(self, fonction: ast.AST, nom: str) -> set[str] | None:
        """Les valeurs littérales que chaque appelant passe pour ce paramètre."""
        positionnels = [a.arg for a in fonction.args.args]
        rang = positionnels.index(nom) if nom in positionnels else 10**6
        return litteraux(
            [argument(a, nom, rang) for a in self.appels.get(fonction.name, [])]
        )

    def _par_tuple_rendu(self, fonction: ast.AST, nom: str) -> set[str] | None:
        """`a, nom, ... = f(...)` : l'élément de même rang dans chaque `return` de f."""
        for noeud in ast.walk(fonction):
            if not (
                isinstance(noeud, ast.Assign) and isinstance(noeud.value, ast.Call)
            ):
                continue
            for cible in noeud.targets:
                noms = [getattr(e, "id", None) for e in getattr(cible, "elts", [])]
                if nom in noms:
                    rendus = [
                        r.value.elts[noms.index(nom)]
                        if isinstance(r.value, ast.Tuple)
                        else None
                        for f in self.fonctions.get(nom_appele(noeud.value) or "", [])
                        for r in ast.walk(f)
                        if isinstance(r, ast.Return)
                    ]
                    return litteraux(rendus)
        return None

    def _par_champ(self, champ: str) -> set[str] | None:
        """`x.champ` : la valeur de ce champ à chaque construction d'une dataclass qui l'a."""
        valeurs: list[ast.AST | None] = []
        for nom, classes in self.classes.items():
            for classe in classes:
                champs = [
                    s.target.id
                    for s in classe.body
                    if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)
                ]
                if champ in champs:
                    rang = champs.index(champ)
                    valeurs += [
                        argument(a, champ, rang) for a in self.appels.get(nom, [])
                    ]
        return litteraux(valeurs)

    # ------------------------------------------------------------ écritures

    def ecritures(self) -> tuple[list[Ecriture], list[str]]:
        """Toutes les écritures dans task_events, et les sites dont la sorte n'est pas résolue."""
        trouvees: list[Ecriture] = []
        non_resolues: list[str] = []
        for appel in self.appels.get(ECRIVAIN, []):
            expr = (
                appel.args[2] if len(appel.args) > 2 else argument(appel, "kind", 10**6)
            )
            self._noter(appel, self.resoudre(expr, appel), trouvees, non_resolues)
        for arbre in self.arbres.values():
            for noeud in ast.walk(arbre):
                sql = texte(noeud)
                if sql and INSERT.search(sql):
                    self._noter_insert(noeud, sql, trouvees, non_resolues)
        return trouvees, non_resolues

    def _noter(self, noeud, sortes, trouvees, non_resolues) -> None:
        site = f"{self.fichier_de[noeud].relative_to(self.racine)}:{noeud.lineno}"
        if sortes is None:
            non_resolues.append(site)
            return
        fichier, ligne = site.rsplit(":", 1)
        trouvees.append(
            Ecriture(fichier, int(ligne), frozenset(sortes), self.portee(noeud))
        )

    def _noter_insert(self, noeud, sql, trouvees, non_resolues) -> None:
        fonction = self.fonction_de(noeud)
        if fonction is not None and fonction.name == ECRIVAIN:
            return  # l'écrivain lui-même : ses sortes sont relevées à chaque appel
        colonnes, valeurs = (
            [p.strip() for p in g.split(",")] for g in INSERT.search(sql).groups()
        )
        valeur = valeurs[colonnes.index("kind")] if "kind" in colonnes else "?"
        litteral = re.fullmatch(r"'([^']+)'", valeur)
        self._noter(
            noeud, {litteral.group(1)} if litteral else None, trouvees, non_resolues
        )

    # ------------------------------------------------------------ changements d'état

    def fonctions_qui_changent_le_statut(self) -> set[Cle]:
        """Les fonctions de module qui écrivent tasks.status, directement ou par une autre."""

        def directe(f: ast.AST) -> bool:
            return any(change_le_statut(t) for n in ast.walk(f) if (t := texte(n)))

        cles = {cle for cle, f in self.de_module.items() if directe(f)}
        while plus := {
            cle
            for cle, f in self.de_module.items()
            if cle not in cles
            and any(
                isinstance(c, ast.Call) and self.appele(c) in cles for c in ast.walk(f)
            )
        }:
            cles |= plus
        return cles

    def changements(self, portee: ast.AST, changeuses: set[Cle]) -> list[int]:
        """Lignes, dans la portée, des écritures de tasks.status (SQL direct ou appel)."""
        lignes = []
        for noeud in ast.walk(portee):
            sql = texte(noeud)
            if sql and change_le_statut(sql):
                lignes.append(noeud.lineno)
            elif isinstance(noeud, ast.Call) and self.appele(noeud) in changeuses:
                lignes.append(noeud.lineno)
        return sorted(lignes)


def ignorees_apres_un_changement(
    code: Code, ecritures: list[Ecriture], etats: set[str], ignores: set[str]
) -> list[str]:
    """Les écritures d'une sorte ignorée qu'un changement d'état précède dans la même
    transaction sans qu'une sorte d'état n'y porte ce changement : chacune perdrait un
    changement d'état. Le dernier changement avant l'écriture doit être suivi, avant le
    changement suivant, d'une autre écriture dont toutes les sortes sont des états."""
    changeuses = code.fonctions_qui_changent_le_statut()
    fautes = []
    for ecriture in ecritures:
        if not ecriture.sortes & ignores:
            continue
        lignes = code.changements(ecriture.portee, changeuses)
        avant = [ligne for ligne in lignes if ligne < ecriture.ligne]
        if not avant:
            continue
        borne = next((ligne for ligne in lignes if ligne > avant[-1]), 10**9)
        porte = any(
            autre.portee is ecriture.portee
            and autre is not ecriture
            and avant[-1] < autre.ligne < borne
            and autre.sortes <= etats
            for autre in ecritures
        )
        if not porte:
            fautes.append(
                f"{ecriture.fichier}:{ecriture.ligne} {sorted(ecriture.sortes & ignores)} "
                f"suit un changement d'état (ligne {avant[-1]}) sans événement d'état"
            )
    return fautes
