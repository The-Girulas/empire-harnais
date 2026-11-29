"""Le rejeu d'une version de doctrine de l'orchestrateur sur son banc (V2-8, V28-9 ; R66, EX-082).

Une candidate passe d'abord le fil-piège sans phrase (`fil_piege.verifier`, avec `banc.marqueurs`,
`banc.motifs` et `banc.taille_max_octets`) : un constat l'écarte, sans note ni commit. Sinon la note
de `orchestrateur_note.noter` se compare au meilleur rapport adopté du dossier des rejeux : adoptée
si aucun rapport adopté n'existe, ou si le taux passe strictement le plancher sans régression ;
sinon écartée. Une candidate jouée et écartée est commitée dans l'archive (`rejeu.archiver`) ;
adoptée avec une version en place, la version en place l'est. Le rapport ne s'écrase jamais.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from empire_harnais import config

from . import cas as cs
from . import fil_piege as fp
from . import orchestrateur_base as ob
from . import orchestrateur_note as on
from . import rejeu as rj


def _dossier(chemin: Any, nom: str) -> Path:
    dossier = Path(chemin).expanduser()
    if not dossier.is_dir():
        raise ValueError(f"{nom} : {dossier} n'est pas un dossier")
    return dossier


def _constats(version: Path, reglages: dict[str, Any]) -> list[fp.Constat]:
    marqueurs = tuple(config.valeur(reglages, "banc.marqueurs", None) or ())
    motifs = tuple(config.valeur(reglages, "banc.motifs", None) or ())
    taille = int(config.valeur(reglages, "banc.taille_max_octets", 2_000_000))
    return list(fp.verifier([version], (), marqueurs, motifs, taille).constats)


def _meilleur_adopte(anciens: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Le rapport adopté au plus haut taux (le plus récent à égalité)."""
    adoptes = [
        r
        for r in anciens
        if r.get("verdict_banc") == rj.ADOPTE
        and rj._nombre(r.get("taux_reussite")) is not None
    ]
    meilleur = None
    for r in adoptes:
        if meilleur is None or r["taux_reussite"] >= meilleur["taux_reussite"]:
            meilleur = r
    return meilleur


def rejouer(
    reglages: dict[str, Any],
    *,
    cibles: Any,
    candidate: Path,
    resultats: Path,
    archive: Path,
    en_place: Path | None = None,
) -> rj.Rejeu:
    """Rejoue une candidate à partir des fiches obtenues ; écrit et rend son rapport."""
    regles = rj.amelioration(reglages)
    cible = rj.cible_declaree(cibles, regles.cibles)
    candidate = _dossier(candidate, "candidate")
    en_place = _dossier(en_place, "en_place") if en_place is not None else None
    if en_place is not None and _constats(en_place, reglages):
        raise ValueError(
            "version en place refusée par le fil-piège : rien n'est rejoué"
        )
    k = on.nombre_d_essais(reglages)
    dossier_rejeux = ob.dossier_des_rejeux(reglages)
    anciens = rj.rapports_de(dossier_rejeux)
    plancher = rj.plancher_de(anciens)
    meilleur = _meilleur_adopte(anciens)
    rapport: dict[str, Any] = {
        "cible": cible,
        "version_en_place": cs.empreinte_dossier(en_place) if en_place else None,
        "version_candidate": cs.empreinte_dossier(candidate),
        "cas_reussis": None,
        "cas_echoues": None,
        "taux_reussite": None,
        "plancher": plancher,
        "verdict_banc": rj.ECARTE,
        "commit_archive": None,
        "boucle": None,
        "refus": None,
        "reussis": [],
        "regressions": [],
        "essais": k,
        "jetons": None,
    }

    def commit(version: Path, empreinte: str, issue: str) -> str:
        message = (
            f"archive({ob.ARME}) : version {empreinte[:12]} ({issue}, cible {cible})"
        )
        return rj.archiver(archive, ob.ARME, version, empreinte, message)

    refus_piege = _constats(candidate, reglages)
    if refus_piege:
        # Jamais commitée : le texte en cause entrerait dans git.
        natures = sorted({c.nature for c in refus_piege})
        rapport["refus"] = {"nature": "fil-piege", "constats": natures}
    else:
        note = on.noter(reglages, resultats, essais=k)
        taux = note["taux_reussite"]
        precedents = set((meilleur or {}).get("reussis") or ())
        regressions = sorted(precedents - set(note["reussis"]))
        adopte = meilleur is None or (taux > plancher and not regressions)
        rapport.update(
            cas_reussis=note["cas_reussis"],
            cas_echoues=note["cas_echoues"],
            taux_reussite=taux,
            verdict_banc=rj.ADOPTE if adopte else rj.ECARTE,
            reussis=note["reussis"],
            regressions=regressions,
            jetons=note["jetons"],
        )
        if not adopte and regressions and taux > plancher:
            rapport["refus"] = {"nature": "regression"}
        if not adopte:
            rapport["commit_archive"] = commit(
                candidate, rapport["version_candidate"], rj.ECARTE
            )
        elif en_place is not None:
            rapport["commit_archive"] = commit(
                en_place, rapport["version_en_place"], "remplacee"
            )
    rapport["boucle"] = rj.boucle(anciens, rapport, regles)
    return rj.Rejeu(rj._ecrire_rapport(dossier_rejeux, cible, rapport), rapport)
