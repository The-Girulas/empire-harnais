"""Les scripts déterministes appelés par un déclencheur, et ce qu'ils réveillent.

Un script de routine se résout dans `<profil>/scripts/` (cron/scheduler_script.py:323-367) ;
un script de crontab ou de launchd est nommé par son chemin. Le texte du script est lu par
`appels.detecter` : seuls les motifs pris dans une commande comptent (un argv, une ligne de
shell), une mention dans une consigne est seulement « citée ». Un script qui réveille un
modèle est « induit » ; un script qui crée une carte du Tableau (`hermes kanban create`)
réveille un modèle « par la chaîne » du dispatcher (`pulse.motifs_chaines`). Un profil
variable de l'argv (`hermes -p <profile> chat`) prend les profils que donne l'annotation du
script (`pulse.profils_scripts`), avec sa source ; un profil écrit en clair reste celui du code.
"""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any

from empire_harnais.pulse.appels import detecter, resumer, texte_normalise
from empire_harnais.pulse.reglages import abreger, developper

__all__ = ["motif_modele", "propager_appels", "recenser_scripts", "texte_normalise"]


def motif_modele(fichier: Path, motifs: list[str]) -> str | None:
    """Le premier appel de modèle pris dans une commande du script, ou None."""
    modele = resumer(detecter(fichier, motifs))["modele"]
    return modele[0] if modele else None


def _chemin(nom: str, declencheur: dict[str, Any], profils: dict[str, Path]) -> Path:
    if declencheur["categorie"] == "cron_hermes":
        dossier = profils.get(declencheur.get("profil") or "", Path("."))
        brut = Path(nom).expanduser()
        return brut if brut.is_absolute() else dossier / "scripts" / nom
    return developper(nom)


def _est_variable(profil: str) -> bool:
    return profil.startswith("<") and profil.endswith(">")


def _profil_lisible(profil: str) -> str:
    """`<profile>` (une variable de l'argv) s'écrit « variable profile »."""
    return f"variable {profil[1:-1]}" if _est_variable(profil) else profil


def annotation_du_script(
    chemin: Path, annotations: list[dict[str, Any]] | None
) -> dict[str, Any] | None:
    """L'entrée de `pulse.profils_scripts` qui vise ce script : nom, ou motif du chemin abrégé."""
    for a in annotations or []:
        motif = str(a.get("script") or "")
        cible = abreger(chemin) if "/" in motif else chemin.name
        if motif and fnmatch.fnmatchcase(cible, motif):
            return a
    return None


def resoudre_profils(
    resume: dict[str, Any], annotation: dict[str, Any] | None
) -> tuple[dict[str, Any], str | None]:
    """Les profils variables remplacés par ceux de l'annotation ; (résumé, source appliquée)."""
    profils = resume["profils"]
    if not annotation or not any(_est_variable(p) for p in profils):
        return resume, None
    fixes = [p for p in profils if not _est_variable(p)]
    donnes = [str(p) for p in annotation.get("profils") or []]
    resolus = list(dict.fromkeys(fixes + donnes))
    return {**resume, "profils": resolus}, str(annotation.get("source") or "")


def qualifier(resume: dict[str, Any]) -> dict[str, Any]:
    """Ce que le catalogue dit d'un script : lance, appel_modele, chaine, profils réveillés."""
    profils = [_profil_lisible(p) for p in resume["profils"]]
    morceaux = []
    if resume["modele"]:
        morceaux.append("appel de modèle : " + " ; ".join(resume["modele"]))
    if resume["chaines"]:
        morceaux.append(
            "crée une carte du Tableau : "
            + " ; ".join(resume.get("cartes") or [])
            + ", réveille "
            + ", ".join(resume["chaines"])
        )
    if resume["cites"]:
        morceaux.append(
            "cité dans un texte, non lancé : " + " ; ".join(resume["cites"])
        )
    if resume["modele"]:
        appel = "induit"
    elif resume["chaines"]:
        appel = "par_chaine"
    else:
        appel = "non"
    return {
        "lance": " ; ".join(morceaux) or "script déterministe",
        "appel_modele": appel,
        "chaine": resume["chaines"],
        "profils_reveilles": profils,
    }


def recenser_scripts(
    declencheurs: list[dict[str, Any]],
    profils: dict[str, Path],
    motifs: list[str],
    chaines: list[dict[str, Any]] | None = None,
    annotations: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    appels: dict[Path, list[dict[str, Any]]] = {}
    for d in declencheurs:
        for nom in d.get("scripts") or []:
            appels.setdefault(_chemin(nom, d, profils), []).append(d)
    sortie = []
    for chemin, appelants in sorted(appels.items(), key=lambda x: str(x[0])):
        existe = chemin.is_file()
        resume, source = resoudre_profils(
            resumer(detecter(chemin, motifs, chaines) if existe else []),
            annotation_du_script(chemin, annotations),
        )
        q = qualifier(resume)
        preuve = abreger(chemin) + (f" ; profils : {source}" if source else "")
        actifs = [a for a in appelants if a["etat"] in ("actif", "installe")]
        reveilles = ", ".join(q["profils_reveilles"]) or None
        sortie.append(
            {
                "id": f"scripts:{abreger(chemin)}",
                "categorie": "scripts",
                "profil": appelants[0].get("profil") or reveilles,
                "nom": chemin.name,
                "cadence": "selon " + ", ".join(a["id"] for a in appelants),
                **q,
                "modele": None,
                "garde": None,
                "etat": ("actif" if actifs else "inactif") if existe else "absent",
                "appele_par": [a["id"] for a in appelants],
                "preuve": preuve,
                "au_releve": False,
            }
        )
    return sortie


def _propager(d: dict[str, Any], scripts: list[dict[str, Any]]) -> dict[str, Any]:
    induits = sorted(s["nom"] for s in scripts if s["appel_modele"] == "induit")
    chaines = sorted({c for s in scripts for c in s.get("chaine") or []})
    profils = list(
        dict.fromkeys(p for s in scripts for p in s.get("profils_reveilles") or [])
    )
    nouveau = dict(d)
    if induits and d["appel_modele"] in ("non", "par_chaine"):
        nouveau.update(appel_modele="induit", modele="par " + ", ".join(induits))
    elif chaines and d["appel_modele"] == "non":
        nouveau.update(
            appel_modele="par_chaine", modele="par la chaîne " + ", ".join(chaines)
        )
    if chaines:
        nouveau["chaine"] = chaines
    if profils and not d.get("profil"):
        nouveau["profil"] = ", ".join(profils)
    return nouveau


def propager_appels(
    declencheurs: list[dict[str, Any]], scripts: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Un déclencheur prend ce que réveillent ses scripts (copie) : modèle, chaîne, profil."""
    par_appelant: dict[str, list[dict[str, Any]]] = {}
    for s in scripts:
        for ident in s["appele_par"]:
            par_appelant.setdefault(ident, []).append(s)
    return [_propager(d, par_appelant.get(d["id"], [])) for d in declencheurs]
