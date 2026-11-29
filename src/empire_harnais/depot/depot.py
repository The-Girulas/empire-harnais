"""Préparer, contrôler, commiter et envoyer le dépôt de configuration de Hermes.

Rien n'est versionné en production avant la première relève : ces fonctions sont appelées par
le pilote (et par la relève, B3) ; les tests les jouent sur des arbres synthétiques.

En mode ensemble, aucune n'écrit sous chemins.hermes : le dossier git est ailleurs (refus
sinon), les règles vont dans <git_dir>/info/exclude, l'index se prépare dans une copie
temporaire, et l'index réel n'est remplacé qu'après un commit accepté.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais.depot import crochets, fuites, regles
from empire_harnais.depot import reglages as rg
from empire_harnais.depot.examen import Refus, examiner_index
from empire_harnais.depot.git import (
    EmplacementRefuse,
    Git,
    GitEnPanne,
    initialiser,
    verifier_emplacement,
)

FICHIER_REGLAGES = "empire-depot.json"


@dataclass
class Rapport:
    accepte: bool = True
    refus: list[Refus] = field(default_factory=list)
    fichiers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def ajouter(self, autre: Rapport) -> None:
        self.accepte = self.accepte and autre.accepte
        self.refus += autre.refus
        self.fichiers += autre.fichiers
        self.notes += autre.notes

    def lignes(self) -> list[str]:
        return [*self.notes, *(r.message() for r in self.refus)]

    def en_dict(self) -> dict[str, Any]:
        return {
            "accepte": self.accepte,
            "refus": [r.en_dict() for r in self.refus],
            "fichiers": len(self.fichiers),
            "notes": self.notes,
        }


def _refuse(type_: str, detail: str, chemin: str = "") -> Rapport:
    return Rapport(False, [Refus(type_, chemin, detail)])


def _git(cible: rg.Cible, reglages: dict[str, Any]) -> Git:
    return Git(cible.git_dir, cible.work_tree, None, rg.v(reglages, "delai_s"))


def _verifier(cible: rg.Cible, reglages: dict[str, Any]) -> None:
    if rg.mode(reglages) == rg.ENSEMBLE:
        verifier_emplacement(cible.git_dir, rg.hermes(reglages))


# ---------------------------------------------------------------- préparer


def _initialiser(cible: rg.Cible, reglages: dict[str, Any]) -> Git:
    g = _git(cible, reglages)
    if not (cible.git_dir / "HEAD").is_file():
        if cible.git_dir.exists() and any(cible.git_dir.iterdir()):
            raise EmplacementRefuse(
                f"{cible.git_dir} existe et n'est pas un dossier git"
            )
        initialiser(cible.git_dir, rg.v(reglages, "branche"), rg.v(reglages, "delai_s"))
    g.run("config", "core.bare", "false")
    g.run("config", "core.worktree", str(cible.work_tree))
    # Un core.hooksPath global ferait sauter nos crochets : celui du dépôt l'emporte.
    g.run("config", "core.hooksPath", str(cible.git_dir / "hooks"))
    return g


def _preparer_cible(cible: rg.Cible, reglages: dict[str, Any]) -> Rapport:
    try:
        _verifier(cible, reglages)
        _initialiser(cible, reglages)
    except (EmplacementRefuse, GitEnPanne) as exc:
        return _refuse("emplacement", str(exc), str(cible.git_dir))
    cible.fichier_regles.parent.mkdir(parents=True, exist_ok=True)
    cible.fichier_regles.write_text(regles.rendre(reglages), encoding="utf-8")
    copie = cible.git_dir / FICHIER_REGLAGES
    figes = {"depot": reglages.get("depot", {}), "chemins": reglages.get("chemins", {})}
    copie.write_text(json.dumps(figes, ensure_ascii=False, indent=1), encoding="utf-8")
    crochets.ecrire(cible.git_dir, copie)
    return Rapport(notes=[f"dépôt prêt : {cible.git_dir} (arbre {cible.work_tree})"])


def preparer(reglages: dict[str, Any]) -> Rapport:
    """Crée (ou remet à jour) chaque dépôt : dossier git, règles, crochets. Aucun commit."""
    rapport = Rapport()
    cibles = rg.cibles(reglages)
    if rg.mode(reglages) == rg.ENSEMBLE:
        try:
            verifier_emplacement(cibles[0].git_dir, rg.hermes(reglages))
        except EmplacementRefuse as exc:
            return _refuse("emplacement", str(exc), str(cibles[0].git_dir))
    for cible in cibles:
        rapport.ajouter(_preparer_cible(cible, reglages))
    return rapport


# ---------------------------------------------------------------- contrôler et commiter


def _pret(cible: rg.Cible, reglages: dict[str, Any]) -> Rapport | None:
    """Un refus si le dépôt n'est pas prêt ou si ses règles ne sont plus celles des réglages."""
    try:
        _verifier(cible, reglages)
    except EmplacementRefuse as exc:
        return _refuse("emplacement", str(exc), str(cible.git_dir))
    if not (cible.git_dir / "HEAD").is_file():
        return _refuse(
            "non_prepare", f"{cible.git_dir} : lancer `empire depot preparer`"
        )
    try:
        actuelles = cible.fichier_regles.read_text(encoding="utf-8")
    except OSError:
        actuelles = ""
    if actuelles != regles.rendre(reglages):
        return _refuse(
            "regles_perimees", "les règles du dépôt ont changé : relancer preparer"
        )
    return None


def _indexer(g: Git, pathspec: list[str]) -> list[Refus]:
    fini = g.run("add", "-A", "--", *pathspec, check=False)
    if fini.returncode == 0:
        return []
    imbriques = [
        ligne.split("'")[1].rstrip("/")
        for ligne in fini.stderr.splitlines()
        if "does not have a commit checked out" in ligne and "'" in ligne
    ]
    if imbriques:
        return [Refus("depot_imbrique", c) for c in imbriques]
    return [Refus("git", "", fini.stderr.strip()[:500])]


def _examiner(cible: rg.Cible, reglages, profil, message: str | None) -> Rapport:
    pret = _pret(cible, reglages)
    if pret:
        return pret
    g = _git(cible, reglages)
    with tempfile.TemporaryDirectory(prefix="empire-depot-index-") as tmp:
        index = Path(tmp) / "index"
        if (cible.git_dir / "index").is_file():
            shutil.copy2(cible.git_dir / "index", index)
        gt = g.avec_index(index)
        refus = _indexer(gt, rg.pathspec(reglages, profil))
        fichiers: list[str] = []
        if not refus:
            refus, fichiers = examiner_index(gt, reglages)
        rapport = Rapport(not refus, refus, fichiers)
        if refus:
            # Les objets écrits par `git add` ne sont plus atteignables : on les efface, pour
            # qu'aucun contenu refusé ne reste dans le dossier git.
            g.run("prune", "--expire=now", check=False)
        elif message is not None:
            try:
                rapport.notes.append(_commettre(gt, cible, message))
            except GitEnPanne as exc:  # identité absente, verrou pris…
                g.run("prune", "--expire=now", check=False)
                return Rapport(False, [Refus("git", "", str(exc))], fichiers)
        return rapport


def _commettre(gt: Git, cible: rg.Cible, message: str) -> str:
    if not gt.changes():
        return "rien à commettre"
    # L'examen vient de juger exactement cet index : le crochet pre-commit referait le même.
    gt.run("commit", "-q", "--no-verify", "-m", message)
    os.replace(gt.index, cible.git_dir / "index")
    return "commit " + gt.run("rev-parse", "--short=12", "HEAD").stdout.strip()


def _profil_connu(reglages: dict[str, Any], profil: str | None) -> bool:
    return profil is None or profil in rg.profils(rg.hermes(reglages))


def controler(reglages: dict[str, Any], profil: str | None = None) -> Rapport:
    """Ce que le prochain commit contiendrait, et chaque refus. Ni l'index ni l'historique ne bougent."""
    return _parcourir(reglages, profil, None)


def commiter(
    reglages: dict[str, Any], message: str, profil: str | None = None
) -> Rapport:
    """Indexe (tout, ou un seul profil), examine, et ne commet que si rien n'est refusé."""
    return _parcourir(reglages, profil, message)


def _parcourir(reglages, profil, message) -> Rapport:
    if not _profil_connu(reglages, profil):
        return _refuse("profil", f"profil inconnu : {profil}")
    rapport = Rapport()
    for cible in rg.cibles(reglages, profil):
        rapport.ajouter(_examiner(cible, reglages, profil, message))
    return rapport


# ---------------------------------------------------------------- envoyer


def envoyer(
    reglages: dict[str, Any], distant: str, branche: str | None = None
) -> Rapport:
    """Scanne chaque commit à envoyer, puis pousse ; refus sur la moindre fuite. Geste du pilote."""
    branche = branche or rg.v(reglages, "branche")
    rapport = Rapport()
    for cible in rg.cibles(reglages):
        pret = _pret(cible, reglages)
        if pret:
            rapport.ajouter(pret)
            continue
        rapport.ajouter(
            _envoyer_cible(_git(cible, reglages), reglages, distant, branche)
        )
    return rapport


def _envoyer_cible(g: Git, reglages, distant: str, branche: str) -> Rapport:
    suivi = f"refs/remotes/{distant}/{branche}"
    deja = g.run("rev-parse", "--verify", "-q", suivi, check=False).returncode == 0
    plage = f"{suivi}..{branche}" if deja else branche
    try:
        trouvees = fuites.scanner_historique(g, plage, reglages)
    except fuites.ScanImpossible as exc:
        return _refuse("scan", str(exc))
    if trouvees:
        return Rapport(
            False, [Refus("fuite", f.fichier, f.ligne_texte()) for f in trouvees]
        )
    fini = g.run("push", "-q", distant, f"{branche}:{branche}", check=False)
    if fini.returncode != 0:
        return _refuse("git", fini.stderr.strip()[:500])
    return Rapport(notes=[f"envoyé : {branche} vers {distant}"])
