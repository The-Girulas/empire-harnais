"""L'état des profils en service (W4, R13) : `empire garde etat`, avant et après un geste.

Pour chaque profil en service (`garde.profils_en_service` ; `default` est la racine de Hermes),
l'empreinte SHA-256 de chaque élément de `garde.etat.elements` (`config.yaml`, `SOUL.md`,
`plugins`, `skills`). Un dossier est relevé par l'empreinte de la relève
(`empire_harnais.releve.empreinte.empreinte`, son API publique) : un fichier par son SHA-256 et
son mode, un lien par sa cible (jamais suivi), un secret jamais ouvert (taille, date, mode), un
fichier spécial (socket, file nommée, périphérique) jamais ouvert (type, mode).
Aucune valeur ne sort : seulement des noms, des empreintes et des comptes.

Les secrets : `releve.secrets_non_lus` (lecture croisée, chez son propriétaire) et un plancher
du garde, les noms de la règle 3 de la campagne, qu'aucun réglage ne retire.
"""

from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import stat
from typing import Any

from empire_harnais.garde.reglages import _valeur, construire, defauts
from empire_harnais.garde.zones import dossier_profil
from empire_harnais.releve.empreinte import empreinte, est_secret, type_special

SECRETS_PLANCHER = (
    ".env",
    ".env.*",
    "auth.json",
    "token.json",
    "credentials.json",
    "secrets",
)


def secrets(reglages: dict[str, Any]) -> tuple[str, ...]:
    lus = _valeur(reglages, "releve.secrets_non_lus", []) or []
    return tuple(dict.fromkeys([*SECRETS_PLANCHER, *map(str, lus)]))


def _reglage_etat(reglages: dict[str, Any], cle: str) -> list[str]:
    valeurs = [
        str(x)
        for x in _valeur(reglages, f"garde.etat.{cle}", defauts()["garde"]["etat"][cle])
    ]
    if cle == "elements" and any("/" in v or v in ("", ".", "..") for v in valeurs):
        # Le schéma le refuse déjà ; ici pour des réglages partiels non validés.
        raise ValueError(
            f"garde.etat.elements : un nom par élément, sans « / » ({valeurs})"
        )
    return valeurs


def _sha(objet: Any) -> str:
    brut = json.dumps(objet, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


def _exclu(rel: str, exclus: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(p, m) for p in rel.split("/") for m in exclus)


def _fichier(chemin: str, nom: str, motifs: tuple[str, ...]) -> dict[str, Any]:
    st = os.lstat(chemin)
    if stat.S_ISLNK(st.st_mode):
        return {"type": "lien", "cible": os.readlink(chemin)}
    mode = oct(st.st_mode & 0o7777)
    if special := type_special(st.st_mode):  # jamais ouvert (paquet HS, HS-1 et HS-3)
        return {"type": special, "mode": mode}
    if est_secret(nom, motifs):
        return {
            "type": "secret",
            "taille": st.st_size,
            "mtime_ns": st.st_mtime_ns,
            "mode": mode,
        }
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return {"type": "fichier", "sha256": h.hexdigest(), "mode": mode}


def _dossier(
    chemin: str, motifs: tuple[str, ...], exclus: list[str], detail: bool
) -> dict[str, Any]:
    brut = empreinte(chemin, motifs)
    fichiers = {r: f for r, f in brut["fichiers"].items() if not _exclu(r, exclus)}
    dossiers = [d for d in brut["dossiers"] if not _exclu(d, exclus)]
    parties: dict[str, dict[str, Any]] = {}
    for rel, fiche in fichiers.items():
        parties.setdefault(rel.split("/")[0], {})[rel] = fiche
    for rel in dossiers:
        parties.setdefault(rel.split("/")[0], {})
    sortie: dict[str, Any] = {
        "type": "dossier",
        "sha256": _sha({"fichiers": fichiers, "dossiers": dossiers}),
        "fichiers": len(fichiers),
        "secrets": sum(1 for f in fichiers.values() if f.get("secret")),
        "liens": sum(1 for f in fichiers.values() if "lien" in f),
        "parties": {
            p: _sha(
                {
                    "fichiers": c,
                    "dossiers": [d for d in dossiers if d.split("/")[0] == p],
                }
            )
            for p, c in sorted(parties.items())
        },
    }
    if detail:
        sortie["detail"] = fichiers
    return sortie


def _element(dossier: str, nom: str, motifs, exclus, detail: bool) -> dict[str, Any]:
    chemin = os.path.join(dossier, nom)
    if not os.path.lexists(chemin):
        return {"type": "absent"}
    if os.path.isdir(chemin) and not os.path.islink(chemin):
        return _dossier(chemin, motifs, exclus, detail)
    return _fichier(chemin, nom, motifs)


def relever(
    reglages: dict[str, Any],
    detail: bool = False,
    maintenant: dt.datetime | None = None,
) -> dict[str, Any]:
    """Le relevé de l'état des profils en service, sans aucune valeur."""
    reg = construire(reglages)
    motifs = secrets(reglages)
    elements, exclus = (
        _reglage_etat(reglages, "elements"),
        _reglage_etat(reglages, "exclus"),
    )
    profils = {}
    for p in reg.profils_en_service:
        dossier = dossier_profil(p, reg)
        profils[p] = {
            "dossier": dossier,
            "elements": {
                e: _element(dossier, e, motifs, exclus, detail) for e in elements
            },
        }
    moment = maintenant or dt.datetime.now().astimezone()
    return {
        "releve": "empire garde etat",
        "date": moment.isoformat(timespec="seconds"),
        "racine": reg.racine_hermes,
        "elements": elements,
        "exclus": exclus,
        "profils": profils,
    }


def _parties(avant: dict[str, Any], apres: dict[str, Any]) -> list[str]:
    pa, pb = avant.get("parties", {}), apres.get("parties", {})
    lignes = []
    for p in sorted(set(pa) | set(pb)):
        if p not in pb:
            lignes.append(f"{p} retirée")
        elif p not in pa:
            lignes.append(f"{p} ajoutée")
        elif pa[p] != pb[p]:
            lignes.append(f"{p} modifiée")
    return lignes


def _detail(nom: str, avant: dict[str, Any], apres: dict[str, Any]) -> list[str]:
    da, db = avant.get("detail"), apres.get("detail")
    if da is None or db is None:
        return []
    lignes = []
    for rel in sorted(set(da) | set(db)):
        if rel not in db:
            lignes.append(f"{nom}/{rel} retiré")
        elif rel not in da:
            lignes.append(f"{nom}/{rel} ajouté")
        elif da[rel] != db[rel]:
            lignes.append(f"{nom}/{rel} modifié")
    return lignes


def _ecarts_element(
    p: str, nom: str, a: dict[str, Any], b: dict[str, Any]
) -> list[str]:
    if {k: v for k, v in a.items() if k != "detail"} == {
        k: v for k, v in b.items() if k != "detail"
    }:
        return []
    if a.get("type") == "dossier" and b.get("type") == "dossier":
        parties = _parties(a, b)
        tete = f"{p} : {nom} a changé" + (f" ({', '.join(parties)})" if parties else "")
        return [tete] + [f"{p} : {ligne}" for ligne in _detail(nom, a, b)]
    if a.get("type") != b.get("type"):
        return [f"{p} : {nom} a changé ({a.get('type')} avant, {b.get('type')} après)"]
    return [f"{p} : {nom} a changé"]


def comparer(avant: dict[str, Any], apres: dict[str, Any]) -> list[str]:
    """Les écarts entre deux relevés, un par ligne ; vide s'ils sont identiques."""
    ecarts = []
    if avant.get("racine") != apres.get("racine"):
        ecarts.append(
            f"racine différente : {avant.get('racine')} puis {apres.get('racine')}"
        )
    pa, pb = avant.get("profils", {}), apres.get("profils", {})
    for p in sorted(set(pa) | set(pb)):
        if p not in pa or p not in pb:
            quand = "d'avant" if p not in pa else "d'après"
            ecarts.append(f"{p} : absent du relevé {quand}")
            continue
        ea, eb = pa[p]["elements"], pb[p]["elements"]
        absent = {"type": "non relevé"}
        for nom in sorted(set(ea) | set(eb)):
            ecarts += _ecarts_element(p, nom, ea.get(nom, absent), eb.get(nom, absent))
    return ecarts
