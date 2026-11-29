"""M2-2 · Le lanceur du signal de R69, sans argument.

`profils/default/scripts/decision/suivre-signaux.py` appelle `principal(__file__)`. Sous
`<dossier d'état>/decision/`, il lit :
- `fiches/*.yaml` : une fiche de décision par fichier (`id`, `palier`, `signaux`,
  `criteres_arret`), à la forme que lit `decision.suivi.suivre_signaux` ;
- `observations.jsonl` : une ligne `{fiche, signal, valeur}` par observation ;
- `posees.json` : la liste des clés déjà posées.

Pour chaque fiche, `suivre_signaux` forme une demande par signal franchi. La pose écrit le corps
(le `corps` de la demande, puis la ligne « Niveau d'alerte : <niveau> ») sous
`<dossier d'état>/decision/corps/`, en 0600, puis lance `<commandes.hermes> -p <profil du
foyer> kanban --board <boards.campagne> create <titre> --initial-status blocked --body-file
<corps> --assignee <assigné> --idempotency-key <clé> --json`. La carte naît bloquée (M2-9) :
aucun worker ne part sur elle avant qu'un humain ou le bloc la débloque. Une clé n'entre dans
`posees.json` qu'après un code 0 ; un échec arrête le passage, code 1. `--dossier`, seule,
écrit le chemin de `<dossier d'état>/decision` et ne crée rien.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.decision.suivi import suivre_signaux
from empire_harnais.garde import profil_hermes

from . import commun

DECISION = "decision"
FICHES = "fiches"
OBSERVATIONS = "observations.jsonl"
POSEES = "posees.json"
CORPS = "corps"
OPTION_DOSSIER = "--dossier"
# M2-9 : la carte naît bloquée (`hermes_cli/kanban_parser.py:216` de Hermes v0.22.5).
NAIT_BLOQUEE = ("--initial-status", "blocked")


# ---------------------------------------------------------------- la lecture


def lire_fiches(dossier: Path) -> list[dict[str, Any]]:
    """Les fiches de `fiches/*.yaml`, dans l'ordre des noms ; chacune une table avec `id`."""
    fiches = []
    for chemin in sorted((dossier / FICHES).glob("*.yaml")):
        fiche = yaml.safe_load(chemin.read_text(encoding="utf-8"))
        if not isinstance(fiche, dict) or fiche.get("id") in (None, ""):
            raise ValueError(f"{chemin.name} : une fiche (table) avec son id attendue")
        fiches.append(fiche)
    return fiches


def lire_observations(dossier: Path) -> list[dict[str, Any]]:
    """Les lignes de `observations.jsonl` ; chacune une table qui nomme sa fiche."""
    chemin = dossier / OBSERVATIONS
    if not chemin.is_file():
        return []
    observations = []
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        if not ligne.strip():
            continue
        observation = json.loads(ligne)
        if not isinstance(observation, dict) or "fiche" not in observation:
            raise ValueError(
                f"{OBSERVATIONS}, ligne {numero} : {{fiche, signal, valeur}}"
            )
        observations.append(observation)
    return observations


def lire_posees(chemin: Path) -> set[str]:
    if not chemin.is_file():
        return set()
    cles = json.loads(chemin.read_text(encoding="utf-8"))
    if not isinstance(cles, list) or not all(isinstance(c, str) for c in cles):
        raise ValueError(f"{POSEES} : une liste de clés (textes) attendue")
    return set(cles)


# ---------------------------------------------------------------- l'écriture


def ecrire_prive(chemin: Path, texte: str) -> None:
    """Écrit `texte` en 0600, même sur un fichier qui existait."""
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texte)


def noter_posees(chemin: Path, cles: set[str]) -> None:
    """`posees.json` récrit d'un coup (un fichier provisoire, puis `os.replace`)."""
    provisoire = chemin.with_name(f".{chemin.name}.part")
    ecrire_prive(
        provisoire, json.dumps(sorted(cles), ensure_ascii=False, indent=2) + "\n"
    )
    os.replace(provisoire, chemin)


def corps_de_la_carte(demande: dict[str, Any]) -> str:
    return f"{demande['corps']}\n\nNiveau d'alerte : {demande['niveau']}\n"


# ---------------------------------------------------------------- la pose


class Poseur:
    """La pose d'une demande : le corps, la commande, puis la clé notée après un code 0."""

    def __init__(
        self, ctx: commun.Contexte, board: str, assigne: str, dossier: Path
    ) -> None:
        self.ctx = ctx
        self.board = board
        self.assigne = assigne
        self.dossier = dossier
        self.hermes = config.commande_hermes(ctx.reglages)
        self.racine = config.chemin_reglage(ctx.reglages, "chemins.hermes")
        self.posees = lire_posees(dossier / POSEES)

    def argv(self, demande: dict[str, Any], corps: Path) -> list[str]:
        return [
            *self.hermes, "-p", self.ctx.profil, "kanban", "--board", self.board,
            "create", demande["titre"], *NAIT_BLOQUEE, "--body-file", str(corps),
            "--assignee", self.assigne, "--idempotency-key", demande["cle"], "--json",
        ]  # fmt: skip

    def __call__(self, demande: dict[str, Any]) -> None:
        cle = demande["cle"]
        dossier_corps = self.dossier / CORPS
        dossier_corps.mkdir(exist_ok=True, mode=0o700)
        corps = (
            dossier_corps / f"{hashlib.sha256(cle.encode('utf-8')).hexdigest()[:24]}.md"
        )
        ecrire_prive(corps, corps_de_la_carte(demande))
        argv = self.argv(demande, corps)
        try:
            fait = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=commun.DELAI_COMMANDE_S,
                check=False,
                env=profil_hermes.environnement(argv, self.racine, os.environ),
            )
            code: int | str = fait.returncode
            # M10 : les deux flux, quel que soit le code de retour.
            profil_hermes.verifier(self.ctx.profil, fait.stdout, fait.stderr)
        except (OSError, subprocess.TimeoutExpired) as e:
            code, fait = type(e).__name__, None
        except profil_hermes.ProfilIncertain as e:
            code = f"un refus ({e})"
        if code != 0:
            raise commun.Arret(
                commun.REFUS,
                f"kanban create a rendu {code} pour « {demande['titre']} » : clé non notée, "
                "le passage suivant la relance",
            )
        self.posees.add(cle)
        noter_posees(self.dossier / POSEES, self.posees)
        commun.dire(
            f"carte posée : {demande['titre']} ({_ident(fait.stdout)})",
            self.ctx.reglages,
        )


def _ident(sortie: str) -> str:
    try:
        rendu = json.loads(sortie)
    except (TypeError, json.JSONDecodeError):
        return "identifiant non lu"
    return str(rendu.get("id")) if isinstance(rendu, dict) else "identifiant non lu"


def passage(ctx: commun.Contexte, board: str, assigne: str) -> None:
    """Un passage sur chaque fiche ; s'arrête au premier échec de `hermes`."""
    dossier = ctx.etat / DECISION
    if not dossier.is_dir():
        return
    fiches = lire_fiches(dossier)
    observations = lire_observations(dossier)
    connues = {str(f["id"]) for f in fiches}
    inconnues = sorted({str(o["fiche"]) for o in observations} - connues)
    if inconnues:
        raise ValueError(f"{OBSERVATIONS} : fiche inconnue {', '.join(inconnues)}")
    poser = Poseur(ctx, board, assigne, dossier)
    for fiche in fiches:
        siennes = [o for o in observations if str(o["fiche"]) == str(fiche["id"])]
        suivre_signaux(
            fiche, siennes, ctx.reglages, poser=poser, deja=frozenset(poser.posees)
        )


# ---------------------------------------------------------------- la commande


def principal(fichier: str | Path, argv: list[str] | None = None) -> int:
    """Codes : 0 accepté, 1 refusé ou commande ratée, 2 erreur d'usage ou d'environnement."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    reglages = None
    try:
        if arguments not in ([], [OPTION_DOSSIER]):
            raise commun.Arret(
                commun.USAGE, f"usage : suivre-signaux.py [{OPTION_DOSSIER}]"
            )
        ctx = commun.contexte(fichier)
        reglages = ctx.reglages
        if arguments == [OPTION_DOSSIER]:
            commun.dire(str(ctx.etat / DECISION), reglages)
            return 0
        board = commun.board_de_campagne(reglages)
        assigne = commun.assigne_du_signal(ctx.profil, reglages)
        commun.garder(ctx.profil, assigne, reglages)
        passage(ctx, board, assigne)
    except commun.Arret as arret:
        commun.dire(f"suivre-signaux : {arret}", reglages, sys.stderr)
        return arret.code
    except (KeyError, ValueError, OSError, yaml.YAMLError) as e:
        commun.dire(f"suivre-signaux : {type(e).__name__} : {e}", reglages, sys.stderr)
        return commun.REFUS
    return 0
