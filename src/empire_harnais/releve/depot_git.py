"""Le point de retour git d'une relève : l'équivalent, appelé `git` et nommé comme tel, du
dépôt de configuration du paquet B2 (non livré quand B3 a été écrit ; contrat B3, étape 2).

Le dépôt vit hors du dossier du profil (`git --git-dir=<dossier de relève>/depot.git
--work-tree=<profil>`) : aucun `.git` n'est écrit dans le profil, et un commit ne change aucun
de ses fichiers. Il ne suit qu'une liste blanche (`releve.suivis`, plus les fichiers de la mise
à jour), écrite dans `info/exclude`. `skills/` y entre en entier : les secrets
(`releve.secrets_non_lus`) s'y excluent donc à toute profondeur, en fin de fichier (une ligne
plus bas l'emporte), car git n'applique pas les exclusions des distributions de Hermes
(website/docs/user-guide/profile-distributions.md:93-95).
Aucune configuration de git de la machine n'est lue (ni crochet, ni identité).

Chaque écriture du retour arrière dans le profil (fichier repris ou retiré, dossier recréé ou
retiré) passe d'abord par `juger`, que l'appelant fournit (le garde, A4) et qui lève pour
refuser : rien n'est écrit dans le profil sans verdict (manque 4 du second Contrôleur de B3).
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from empire_harnais import chemins


class PointDeRetourInvalide(RuntimeError):
    """Le dépôt du point de retour ne peut pas être posé, ou une commande git a échoué."""


@dataclass(frozen=True)
class PlanRestauration:
    a_ecrire: dict[str, tuple[str, str]]  # chemin -> (mode git, objet)
    a_retirer: tuple[str, ...]
    imbriques: tuple[str, ...] = field(default=())


_CONFIG = (
    "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.autocrlf=false",
    "-c", "core.quotePath=false", "-c", "commit.gpgsign=false", "-c", "user.name=empire-releve",
    "-c", "user.email=releve@empire.invalid",
)  # fmt: skip


def _ligne_secret(motif: str) -> str:
    """Un motif de secret en ligne d'`info/exclude`, au même sens que `empreinte.est_secret` :
    un nom (sans « / ») et « **/a/b » valent à toute profondeur chez git aussi ; un chemin
    « a/b » s'ancre à la racine du profil."""
    m = motif.strip()
    if m.startswith("**/") or "/" not in m:
        return m
    return "/" + m.lstrip("/")


def exclusions(suivis: Iterable[str], secrets: Iterable[str] = ()) -> str:
    """`info/exclude` en liste blanche : tout est exclu, sauf les chemins suivis, et les secrets
    sont exclus partout, même sous un chemin suivi.

    Un dossier suivi (« skills/ ») entre entier, sauf ses entrées cachées de premier niveau,
    comptabilité de Hermes (profile-distributions.md, « Create a .gitignore »). Un chemin plus
    profond ouvre chacun de ses dossiers parents, un à un (git ne réinclut rien sous un dossier
    exclu)."""
    entrees = sorted({s.strip().lstrip("./") for s in suivis if s.strip()})
    dossiers = [e for e in entrees if e.endswith("/")]
    lignes, ouverts = ["/*"], set()
    for e in entrees:
        if any(e != d and e.startswith(d) for d in dossiers):
            continue  # déjà couvert par un dossier suivi entier
        parties = e.rstrip("/").split("/")
        for i in range(1, len(parties)):
            parent = "/".join(parties[:i])
            if parent not in ouverts:
                lignes += [f"!/{parent}/", f"/{parent}/*"]
                ouverts.add(parent)
        if e.endswith("/"):
            lignes += [f"!/{e}", f"/{e}.*"]
        else:
            lignes.append(f"!/{e}")
    lignes += [_ligne_secret(m) for m in secrets if m.strip()]
    return "\n".join(lignes) + "\n"


def creer_dossiers(dossier: Path, juger: Callable[[Path], None]) -> None:
    """Crée les dossiers manquants jusqu'à `dossier`, du haut vers le bas, chacun jugé avant
    son mkdir."""
    manquants, d = [], Path(dossier)
    while not d.exists() and not d.is_symlink() and d != d.parent:
        manquants.append(d)
        d = d.parent
    for m in reversed(manquants):
        juger(m)
        m.mkdir()


def objet_git(octets: bytes) -> str:
    """L'identifiant git d'un contenu (dépôt SHA-1) : sha1(« blob <taille>\\0 » + octets)."""
    return hashlib.sha1(b"blob %d\0" % len(octets) + octets).hexdigest()


class PointDeRetour:
    def __init__(
        self,
        git_dir: Path,
        work_tree: Path,
        suivis: Iterable[str],
        delai_s: float,
        secrets: Iterable[str] = (),
    ):
        self.git_dir = Path(git_dir)
        self.work_tree = Path(work_tree)
        self.suivis = tuple(suivis)
        self.delai_s = delai_s
        self.secrets = tuple(secrets)

    def _env(self, index: str | None = None) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_DIR=str(self.git_dir), GIT_WORK_TREE=str(self.work_tree),
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
            LC_ALL="C",
        )  # fmt: skip
        if index:
            env["GIT_INDEX_FILE"] = index
        return env

    def _git(self, *args: str, index: str | None = None) -> bytes:
        try:
            r = subprocess.run(
                ["git", *_CONFIG, *args], env=self._env(index), capture_output=True,
                timeout=self.delai_s, cwd=self.work_tree, check=False,
            )  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as e:
            raise PointDeRetourInvalide(f"git {args[0]} : {e}") from e
        if r.returncode != 0:
            raise PointDeRetourInvalide(
                f"git {args[0]} : {r.stderr.decode(errors='replace').strip()}"
            )
        return r.stdout

    def initialiser(self) -> None:
        cible = self.git_dir.resolve()
        if chemins.sous(cible, self.work_tree, si_doute=True):  # volume réel (V2)
            raise PointDeRetourInvalide(
                f"le dépôt du point de retour doit vivre hors du dossier du profil ({cible})"
            )
        self.git_dir.mkdir(parents=True, exist_ok=True)
        self._git("init", "-q")
        (self.git_dir / "info").mkdir(exist_ok=True)
        # Un dépôt imbriqué (ex. ~/.hermes/skills/.git sur la production) ne se suit pas :
        # git en ferait un lien de sous-module, sans contenu. Il est exclu et signalé.
        imbriques = "".join(f"/{p}/\n" for p in self.depots_imbriques())
        (self.git_dir / "info" / "exclude").write_text(
            exclusions(self.suivis, self.secrets) + imbriques, encoding="utf-8"
        )

    def commit(self, message: str) -> str:
        self._git("add", "-A", ".")
        self._git("commit", "-q", "--allow-empty", "-m", message)
        return self._git("rev-parse", "HEAD").decode().strip()

    def fichiers(self, sha: str) -> dict[str, tuple[str, str]]:
        """Chemin -> (mode, objet) de chaque fichier d'un commit."""
        sortie = self._git("ls-tree", "-r", "-z", "--full-tree", sha)
        resultat = {}
        for entree in filter(None, sortie.split(b"\0")):
            tete, chemin = entree.split(b"\t", 1)
            mode, _type, objet = tete.decode().split()
            resultat[chemin.decode()] = (mode, objet)
        return resultat

    def etat_courant(self) -> dict[str, tuple[str, str]]:
        """Ce qu'un commit prendrait maintenant, calculé sans rien écrire dans le dépôt :
        les fichiers non exclus (index vide et temporaire), hachés comme git les hache."""
        with tempfile.TemporaryDirectory(prefix="releve-index-") as tmp:
            index = os.path.join(tmp, "index")
            sortie = self._git(
                "ls-files", "-z", "--others", "--exclude-standard", index=index
            )
        resultat = {}
        for brut in filter(None, sortie.split(b"\0")):
            rel = brut.decode()
            if rel.endswith("/"):
                continue  # un dépôt imbriqué : signalé par depots_imbriques
            chemin = self.work_tree / rel
            if chemin.is_symlink():
                resultat[rel] = ("120000", objet_git(os.readlink(chemin).encode()))
            else:
                mode = "100755" if os.access(chemin, os.X_OK) else "100644"
                resultat[rel] = (mode, objet_git(chemin.read_bytes()))
        return resultat

    def plan_restauration(
        self, sha_avant: str, exclus: Iterable[str] = ()
    ) -> PlanRestauration:
        exclus = set(exclus)
        avant, courant = self.fichiers(sha_avant), self.etat_courant()
        a_ecrire = {
            p: v for p, v in avant.items() if p not in exclus and courant.get(p) != v
        }
        a_retirer = tuple(
            sorted(p for p in courant if p not in avant and p not in exclus)
        )
        return PlanRestauration(a_ecrire, a_retirer, tuple(self.depots_imbriques()))

    def contenu(self, objet: str) -> bytes:
        return self._git("cat-file", "blob", objet)

    def restaurer(
        self, plan: PlanRestauration, modes: dict[str, int], juger: Callable[[Path], None]
    ) -> None:
        """Chaque fichier reprend ses octets d'avant (et son mode relevé) ; les ajouts partent.
        Chaque dossier recréé, chaque fichier écrit ou retiré est jugé juste avant."""
        for rel, (mode, objet) in sorted(plan.a_ecrire.items()):
            chemin = self.work_tree / rel
            creer_dossiers(chemin.parent, juger)
            octets = self.contenu(objet)
            juger(chemin)
            if chemin.is_symlink() or chemin.exists():
                chemin.unlink()
            if mode == "120000":
                os.symlink(octets.decode(), chemin)
                continue
            tmp = chemin.with_name(f".{chemin.name}.releve.tmp")
            tmp.write_bytes(octets)
            os.chmod(tmp, modes.get(rel, 0o755 if mode == "100755" else 0o644))
            os.replace(tmp, chemin)
        for rel in plan.a_retirer:
            juger(self.work_tree / rel)
            (self.work_tree / rel).unlink(missing_ok=True)

    def retirer_dossiers_neufs(
        self, dossiers_avant: Iterable[str], juger: Callable[[Path], None]
    ) -> list[str]:
        """Les dossiers vides que la relève a laissés sous les chemins suivis partent, chacun
        jugé juste avant son rmdir."""
        # Un dossier d'avant se reconnaît comme le volume lit son nom (V2) : sur le Mac,
        # skills/VIDE est skills/Vide ; le doute le garde (aucun rmdir).
        regle = chemins.regle(self.work_tree)
        connus = {chemins.cle(d, regle, si_doute=True) for d in dossiers_avant}
        retires: list[str] = []
        for s in self.suivis:
            base = self.work_tree / s.rstrip("/")
            if not base.is_dir():
                continue
            for chemin, _sous, _noms in sorted(os.walk(base), key=lambda x: -len(x[0])):
                rel = os.path.relpath(chemin, self.work_tree)
                if any(p.startswith(".") for p in rel.split("/")):
                    continue  # comptabilité de Hermes (skills/.locks…) : jamais touchée
                connu = chemins.cle(rel, regle, si_doute=True) in connus
                if not connu and not os.listdir(chemin):
                    juger(Path(chemin))
                    os.rmdir(chemin)
                    retires.append(rel)
        return retires

    def depots_imbriques(self) -> list[str]:
        """Les dossiers suivis qui portent leur propre `.git` : git n'en suit pas le contenu."""
        trouves = []
        for s in self.suivis:
            base = self.work_tree / s.rstrip("/")
            if not base.is_dir():
                continue
            for chemin, sous, noms in os.walk(base):
                if ".git" in sous or ".git" in noms:
                    trouves.append(os.path.relpath(chemin, self.work_tree))
                    sous[:] = []
        return sorted(trouves)
