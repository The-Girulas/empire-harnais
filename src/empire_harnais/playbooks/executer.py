"""instancier-playbook --executer : lance le plan, une commande Hermes après l'autre.

Faits Hermes v0.22.5 (~/.hermes/hermes-agent, commit bf0203a) :
- qui peut lancer : un processus hors de tout worker Kanban et de tout sous-agent délégué
  (le shell du Monarque, une session interactive d'Amadeus). Dans un worker dispatché, le
  dispatcher injecte HERMES_KANBAN_TASK et HERMES_KANBAN_DB (kanban_db_dispatch.py:2812,
  2848-2852) ; un descendant délégué garde HERMES_DELEGATED_CHILD_CONTEXT et
  HERMES_KANBAN_DB (agent/delegation_context.py:122-138). Hermes y fait passer l'épingle
  avant le `--board` explicite (kanban_db.py:539-553 ; agent/delegation_context.py:76-93) :
  les cartes iraient dans le board du worker, pas dans celui du plan, et le refus du
  board de production serait contourné sans bruit. D'où le refus ci-dessous.
  HERMES_KANBAN_DB seule ne passe pas avant `--board` (kanban_db.py:553) ; elle est
  refusée quand même, par prudence : c'est le dispatcher qui la pose pour ses workers ;
- la clé d'idempotence est vérifiée hors du verrou d'écriture : deux créations simultanées
  peuvent doubler (hermes_cli/kanban_db.py:1224-1232) ; d'où le verrou local ci-dessous,
  une seule instanciation à la fois pour un même board, playbook et instance ;
- `--json` imprime la carte créée ou retrouvée, dont `id`, en JSON indenté
  (hermes_cli/kanban.py:382-383 ; kanban_output.py:16-22, 38-39) ;
- un parent inconnu fait échouer la création (hermes_cli/kanban_db_graph.py:40-42) : les
  `--parent` reçoivent donc les identifiants rendus par les créations précédentes.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import IO, Any

from empire_harnais.garde import profil_hermes
from empire_harnais.playbooks import reglages as R
from empire_harnais.playbooks.instancier import Commande, Plan, Refus

# Les variables qui épinglent Hermes sur le board d'un worker (voir la docstring) ;
# Hermes ne les lit que non vides (kanban_db.py:551 ; delegation_context.py:91-93).
EPINGLES_KANBAN = (
    "HERMES_KANBAN_TASK",
    "HERMES_KANBAN_DB",
    "HERMES_DELEGATED_CHILD_CONTEXT",
)
# Un détenteur qui supprime le verrou en sortie peut faire rater la prise : on reprend.
ESSAIS_VERROU = 3


class ErreurExecution(Exception):
    """Une commande Hermes a échoué ; `ids` garde les cartes déjà créées ou retrouvées."""

    def __init__(self, carte: str, message: str, ids: Mapping[str, str]):
        self.carte, self.message, self.ids = carte, message, dict(ids)
        super().__init__(f"carte « {carte} » : {message}")


def epingles_posees(env: Mapping[str, str] | None = None) -> list[str]:
    """Les variables d'épingle Kanban présentes et non vides."""
    env = os.environ if env is None else env
    return [v for v in EPINGLES_KANBAN if env.get(v)]


def _controle_epingles(plan: Plan) -> None:
    posees = epingles_posees()
    if posees:
        accord = "posée" if len(posees) == 1 else "posées"
        raise Refus(
            [
                f"--executer refusé : {', '.join(posees)} {accord}. Hermes ignorerait "
                f"--board et écrirait dans le board épinglé du worker, pas dans « {plan.board} »"
            ]
        )


def dossier_verrous(reglages: dict[str, Any] | None) -> Path:
    """`playbooks.dossier_verrous`, sinon le dossier temporaire du système."""
    dossier = R.lire(reglages, "dossier_verrous")
    return Path(str(dossier)).expanduser() if dossier else Path(tempfile.gettempdir())


@contextlib.contextmanager
def verrou(plan: Plan, reglages: dict[str, Any] | None = None) -> Iterator[None]:
    """Une seule instanciation à la fois pour un même board, playbook et instance.

    Le fichier est supprimé en sortie, verrou encore tenu : qui l'avait ouvert juste
    avant voit, une fois le verrou pris, que le chemin ne mène plus à son fichier.
    """
    occupe = (
        f"une instanciation de « {plan.playbook} » / « {plan.instance} » "
        f"sur « {plan.board} » tourne déjà"
    )
    dossier = dossier_verrous(reglages)
    chemin = (
        dossier / f"empire-playbook-{plan.board}-{plan.playbook}-{plan.instance}.lock"
    )
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        f = _prendre(chemin, occupe)
    except OSError as e:
        raise Refus([f"dossier des verrous « {dossier} » inutilisable ({e})"]) from e
    try:
        yield
    finally:
        chemin.unlink(missing_ok=True)
        f.close()


def _prendre(chemin: Path, occupe: str) -> IO[str]:
    """Ouvre et verrouille le fichier ; Refus s'il est tenu ailleurs."""
    for _ in range(ESSAIS_VERROU):
        f = open(chemin, "a", encoding="utf-8")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            f.close()
            raise Refus([occupe]) from e
        if _meme_fichier(f, chemin):
            return f
        f.close()
    raise Refus([occupe])


def _meme_fichier(f: IO[str], chemin: Path) -> bool:
    try:
        return os.path.samestat(os.fstat(f.fileno()), os.stat(chemin))
    except FileNotFoundError:
        return False


def executer(
    plan: Plan, delai: float | None = None, reglages: dict[str, Any] | None = None
) -> dict[str, str]:
    """Lance les commandes dans l'ordre ; rend carte -> identifiant Hermes.

    Relancer le même plan rend les mêmes identifiants : la clé d'idempotence fait que
    Hermes retrouve les cartes déjà créées au lieu d'en créer d'autres.
    """
    _controle_epingles(plan)
    delai = float(delai or R.lire(reglages, "delai_commande_s"))
    racine = R.chemin(reglages, "chemins.hermes", "~/.hermes")
    ids: dict[str, str] = {}
    with verrou(plan, reglages):
        for commande in plan.commandes:
            ids = {**ids, commande.carte: _creer(commande, ids, delai, racine)}
    return ids


def _creer(
    commande: Commande, ids: Mapping[str, str], delai: float, racine: Path
) -> str:
    argv = commande.resoudre(ids)
    try:
        r = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
            env=profil_hermes.environnement(argv, racine, os.environ),
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErreurExecution(commande.carte, f"lancement impossible ({e})", ids) from e
    try:  # M10 : les deux flux, quel que soit le code de retour
        profil_hermes.verifier(profil_hermes.profil_nomme(argv), r.stdout, r.stderr)
    except profil_hermes.ProfilIncertain as e:
        raise ErreurExecution(commande.carte, str(e), ids) from None
    if r.returncode != 0:
        raise ErreurExecution(
            commande.carte, f"code {r.returncode} : {_court(r.stderr or r.stdout)}", ids
        )
    try:
        debut = r.stdout.index("{")
        identifiant = json.JSONDecoder().raw_decode(r.stdout[debut:])[0]["id"]
    except (ValueError, KeyError, TypeError) as e:
        raise ErreurExecution(
            commande.carte, f"sortie JSON illisible : {_court(r.stdout)}", ids
        ) from e
    if not isinstance(identifiant, str) or not identifiant:
        raise ErreurExecution(commande.carte, "identifiant absent de la sortie", ids)
    return identifiant


def _court(texte: str, limite: int = 300) -> str:
    texte = " ".join(texte.split())
    return texte if len(texte) <= limite else texte[:limite] + "…"
