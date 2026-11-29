"""Les comptes rendus des généraux, lus par les briefings de la Maréchale (C13-10, P8).

Un général dont `generaux.<général>.compte_rendu` n'est pas vide a ses routines sans agent
`<général>-compte-rendu-<HHMM>`, livrées en `local` : Hermes garde chaque passage dans
`<chemins.hermes>/profiles/<général>/cron/output/<id>/<AAAA-MM-JJ_HH-MM-SS>.md`
(cron/jobs.py:3384-3395), à l'en-tête `# Cron Job: <nom>` (cron/scheduler.py:1501-1508), puis
`---` et la sortie, `**Status:** silent` pour un passage muet, `**Status:** script failed` pour
un échec (scheduler.py:1563-1574). Personne d'autre n'est prévenu : le briefing montre chaque
document pas encore montré, muet exclu, échec compris, dans l'ordre des passages, une seule
fois ; jamais le document d'une autre routine. Sa mémoire garde, par dossier de routine, le nom
du dernier document examiné.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.poste import reglages as poste

MEMOIRE = "comptes_rendus"
TETE = "# Cron Job: "
MUET = "**Status:** silent"
ECHEC = "**Status:** script failed"
SEPARATEUR = "\n---\n"
LECTURE_TETE = 512


@dataclass(frozen=True)
class Document:
    general: str
    routine: str
    passage: str
    texte: str
    echec: bool

    def lignes(self) -> list[str]:
        quand = self.passage.replace("_", " ", 1)
        if len(quand) > 10:
            quand = quand[:11] + quand[11:].replace("-", ":")
        etat = ", échec du script" if self.echec else ""
        tete = f"- {self.general}, {self.routine}, {quand}{etat} :"
        return [tete, *(f"  {x}" if x.strip() else "" for x in self.texte.splitlines())]


def _generaux(reglages: dict[str, Any]) -> list[str]:
    table = config.valeur(reglages, "generaux", None)
    if not isinstance(table, dict):
        return []
    return [g for g in sorted(table) if poste.compte_rendu(reglages, str(g))]


def _nom(chemin: Path) -> str | None:
    """Le nom de la routine, tiré de la première ligne du document."""
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            premiere = f.readline(LECTURE_TETE)
    except OSError:
        return None
    return premiere[len(TETE) :].strip() if premiere.startswith(TETE) else None


def _document(general: str, routine: str, chemin: Path) -> Document | None:
    """Le document d'un passage, None s'il est muet ou illisible."""
    try:
        texte = chemin.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    # Le premier repère après l'en-tête dit la sorte du passage : muet, échec ou sortie.
    reperes = [(texte.find(r), r) for r in (MUET, ECHEC, SEPARATEUR) if r in texte]
    if not reperes:
        return None
    position, repere = min(reperes)
    if repere == MUET:
        return None
    corps = texte[position + len(repere) :].strip()
    if not corps:
        return None
    return Document(general, routine, chemin.stem, corps, repere == ECHEC)


def a_montrer(reglages: dict[str, Any], memoire: dict[str, Any]) -> list[Document]:
    """Les documents pas encore montrés, dans l'ordre des passages ; la mémoire avance."""
    racine = config.chemin_reglage(reglages, "chemins.hermes")
    vus = dict(memoire.get(MEMOIRE) or {})
    suivis: dict[str, str] = {}
    trouves: list[tuple[str, str, Document]] = []
    for general in _generaux(reglages):
        sortie = racine / "profiles" / general / "cron" / "output"
        prefixe = f"{general}-compte-rendu-"
        dossiers = (
            sorted(d for d in sortie.iterdir() if d.is_dir()) if sortie.is_dir() else []
        )
        for dossier in dossiers:
            cle = f"{general}/{dossier.name}"
            dernier = str(vus.get(cle, ""))
            for chemin in sorted(dossier.glob("*.md")):
                if chemin.name <= dernier:
                    continue
                dernier = chemin.name
                routine = _nom(chemin)
                if routine is None or not routine.startswith(prefixe):
                    continue
                doc = _document(general, routine, chemin)
                if doc is not None:
                    trouves.append((chemin.name, cle, doc))
            if dernier:
                suivis[cle] = dernier
    memoire[MEMOIRE] = suivis
    return [doc for _, _, doc in sorted(trouves, key=lambda x: (x[0], x[1]))]
