"""L'empreinte d'un dossier de profil, fichier par fichier, et la comparaison octet pour octet.

Un fichier ordinaire : son SHA-256 et son mode. Un secret (motifs `releve.secrets_non_lus`,
tirés des magasins de Hermes, à toute profondeur) : jamais ouvert, seulement sa taille, sa date
et son mode (os.lstat ne lit pas le contenu ; un dossier secret est parcouru, ses fichiers non).
Un lien symbolique : sa cible. Un fichier spécial (socket, file nommée, périphérique) : jamais
ouvert, seulement son type et son mode, sans taille ni date ; le socket que la passerelle récrit à
son redémarrage ne fait donc pas d'écart (paquet HS, HS-1). Les dossiers sont relevés aussi, pour
voir un dossier laissé vide par une relève défaite.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from empire_harnais import chemins


def _commence_par(parties: list[str], motif: str) -> bool:
    """Les premières parties du chemin répondent, une à une, à celles du motif."""
    base = motif.rstrip("/").split("/")
    return len(parties) >= len(base) and all(
        fnmatch.fnmatchcase(p, b) for p, b in zip(parties, base)
    )


def est_secret(rel: str, motifs: Iterable[str]) -> bool:
    """Un motif sans « / » vise un nom de fichier ou de dossier, à toute profondeur ; un motif
    « **/a/b » vise le chemin a/b à toute profondeur ; un autre motif avec « / » vise un chemin
    relatif à la racine du profil. Chacun couvre aussi ce qu'il contient. La casse est repliée,
    comme Hermes le fait pour ses magasins (hermes_cli/profiles.py:200-206)."""
    parties = rel.casefold().split("/")
    for m in (x.casefold() for x in motifs):
        if m.startswith("**/"):
            if any(_commence_par(parties[i:], m[3:]) for i in range(len(parties))):
                return True
        elif "/" in m:
            if _commence_par(parties, m):
                return True
        elif any(fnmatch.fnmatchcase(p, m) for p in parties):
            return True
    return False


def _sha256(chemin: str) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


_SPECIAUX = (
    (stat.S_ISSOCK, "socket"),
    (stat.S_ISFIFO, "file_nommee"),
    (stat.S_ISCHR, "peripherique_caractere"),
    (stat.S_ISBLK, "peripherique_bloc"),
)


def type_special(st_mode: int) -> str | None:
    """Le type d'un fichier qui n'est ni ordinaire, ni dossier, ni lien ; None sinon. Un tel
    fichier ne s'ouvre jamais : un socket refuse l'ouverture, une file nommée la bloque."""
    if stat.S_ISREG(st_mode) or stat.S_ISDIR(st_mode) or stat.S_ISLNK(st_mode):
        return None
    return next((nom for est, nom in _SPECIAUX if est(st_mode)), "special")


def _fiche(chemin: str, rel: str, secrets: Iterable[str]) -> dict[str, Any]:
    st = os.lstat(chemin)
    mode = oct(st.st_mode & 0o7777)
    if stat.S_ISLNK(st.st_mode):
        return {"lien": os.readlink(chemin)}
    if special := type_special(st.st_mode):
        return {"type": special, "mode": mode}
    if est_secret(rel, secrets):
        return {
            "secret": True,
            "taille": st.st_size,
            "mtime_ns": st.st_mtime_ns,
            "mode": mode,
        }
    return {"sha256": _sha256(chemin), "mode": mode}


# Sautés à toute profondeur : l'historique d'un dépôt imbriqué et les caches de code.
SAUTES_PARTOUT = frozenset({".git", "__pycache__", "node_modules"})
# `default` vit à la racine de Hermes : son empreinte ne prend ni les autres profils, ni le
# code et les environnements que Hermes range à la racine (hermes_cli/backup.py:66-80,
# hermes_constants.py:286, hermes_cli/home_data_layout.py:6), ni le Tableau, commun à tous.
RACINE_HORS_DEFAULT = frozenset(
    {
        "profiles",
        "hermes-agent",
        "installs",
        "tools",
        "cache",
        "models",
        "runtimes",
        "node",
        "kanban",
    }
)


def empreinte(
    dossier: str | os.PathLike,
    secrets: Iterable[str],
    racine_sautee: Iterable[str] = (),
) -> dict[str, Any]:
    """{"fichiers": {rel: fiche}, "dossiers": [rel...]} ; les liens ne sont jamais suivis.
    `racine_sautee` : noms de premier niveau laissés hors de l'empreinte."""
    racine = os.fspath(dossier)
    motifs, hors_racine = tuple(secrets), set(racine_sautee)
    fichiers: dict[str, dict[str, Any]] = {}
    dossiers: list[str] = []
    for chemin, sous, noms in os.walk(racine, followlinks=False):
        rel_dir = os.path.relpath(chemin, racine)
        prefixe = "" if rel_dir == "." else rel_dir + "/"
        sous[:] = [
            d
            for d in sous
            if d not in SAUTES_PARTOUT and not (rel_dir == "." and d in hors_racine)
        ]
        for d in list(sous):
            if os.path.islink(os.path.join(chemin, d)):
                sous.remove(d)
                noms.append(d)
            else:
                dossiers.append(prefixe + d)
        for nom in noms:
            rel = prefixe + nom
            fichiers[rel] = _fiche(os.path.join(chemin, nom), rel, motifs)
    return {"fichiers": dict(sorted(fichiers.items())), "dossiers": sorted(dossiers)}


@dataclass(frozen=True)
class Ecart:
    chemin: str
    nature: str  # modifie, ajoute, retire, mode, dossier_ajoute, dossier_retire
    domaine: str  # releve (un chemin suivi par la relève) ou hors_releve

    def ligne(self) -> str:
        return f"{self.chemin} : {self.nature} ({self.domaine})"


def _ignore(rel: str, motifs: Iterable[str], dossier: bool = False) -> bool:
    cle = rel + "/" if dossier else rel
    return any(fnmatch.fnmatchcase(cle, m) for m in motifs)


def dans_les_suivis(
    rel: str, suivis: Iterable[str], regle: chemins.Regle = chemins.INCONNUE
) -> bool:
    """Vrai si `rel` est l'un des chemins suivis ou se trouve dessous, lus comme le volume du
    profil les lit (`regle`, mesurée par `chemins.regle`) ; sans règle, le doute replie la
    casse : un écart compte alors pour la relève (V2)."""
    cle = chemins.cle(rel, regle, si_doute=True)
    for s in suivis:
        base = chemins.cle(s.rstrip("/"), regle, si_doute=True)
        if cle == base or cle.startswith(base + "/"):
            return True
    return False


def _nature(a: dict[str, Any], b: dict[str, Any]) -> str | None:
    if a.get("secret") or b.get("secret"):
        cle = ("taille", "mtime_ns", "secret")
        return None if all(a.get(k) == b.get(k) for k in cle) else "modifie"
    if any(a.get(k) != b.get(k) for k in ("lien", "sha256", "type")):
        return "modifie"
    return None if a.get("mode") == b.get("mode") else "mode"


def comparer(
    avant: dict[str, Any],
    apres: dict[str, Any],
    reecrits: Iterable[str],
    suivis: Iterable[str],
    regle: chemins.Regle = chemins.INCONNUE,
) -> list[Ecart]:
    """Les écarts entre deux empreintes, hors des fichiers que Hermes réécrit seul."""
    motifs, suivis = tuple(reecrits), tuple(suivis)
    fa, fb = avant["fichiers"], apres["fichiers"]
    ecarts: list[tuple[str, str]] = []
    for rel in sorted(set(fa) | set(fb)):
        if _ignore(rel, motifs):
            continue
        if rel not in fb:
            ecarts.append((rel, "retire"))
        elif rel not in fa:
            ecarts.append((rel, "ajoute"))
        elif nature := _nature(fa[rel], fb[rel]):
            ecarts.append((rel, nature))
    da, db = set(avant["dossiers"]), set(apres["dossiers"])
    for rel in sorted(da ^ db):
        if not _ignore(rel, motifs, dossier=True):
            ecarts.append((rel, "dossier_ajoute" if rel in db else "dossier_retire"))
    return [
        Ecart(
            rel, n, "releve" if dans_les_suivis(rel, suivis, regle) else "hors_releve"
        )
        for rel, n in sorted(ecarts)
    ]
