"""La relance d'une carte refusée (J3, paquet C2 ; choix 5 de J3 et décision du 15/11).

Une carte est refusée dans deux cas, et seulement deux :
- la porte de clôture refuse son `kanban_complete` ou son `kanban_request_review` (`PORTE`) ;
  un refus de panne juge le harnais et non le travail : il ne compte pas. Il se reconnaît à la
  tête de son message, que le harnais pose et que l'agent n'écrit pas (`panne_de_porte`) ;
- le Contrôleur appelle `kanban_request_changes` (`CONTROLEUR`) : Hermes clôt la revue et rend la
  carte à son exécutant (hermes_cli/kanban_db.py:3411-3478). Aucun crochet de Hermes ne part sur
  `changes_requested` : le seul moment sûr est le `pre_tool_call` de cet outil.

Au premier refus, la carte est relancée une fois : la raison est inscrite sur elle par un
commentaire natif, que Hermes met dans le contexte du worker suivant (`build_worker_context`,
kanban_db.py:3899-3920). Au second, de l'une ou l'autre source, plus de relance : la carte est
bloquée en `needs_input`, qu'aucun agent ne lève (irreversible/deblocage.py), et une alerte entre
dans la boîte de la Vigie du profil orchestrateur, à un niveau de `alertes.discord`. Chaque refus
au-delà bloque encore et alerte encore : rien ne rend la carte au travail, sauf le Monarque.

Le compte se lit sur le Tableau : les commentaires de l'auteur `AUTEUR` dont la première ligne est
l'en-tête de la relance. Il tient donc d'un processus et d'un profil à l'autre. Hermes écrit
l'auteur d'un commentaire d'agent depuis son profil, jamais depuis ses arguments
(tools/kanban_tools.py:139-150, 963-972) : un agent ne compte pas un refus en recopiant le texte.

Une panne d'un geste ne lève pas et ne rouvre rien : un commentaire qui échoue au premier refus
laisse la relance partir ; un blocage qui échoue au second n'empêche ni l'arrêt ni l'alerte ; un
compte illisible arrête par prudence (l'alerte vient plus tôt, jamais plus tard).

La raison du blocage ne porte jamais le marqueur du go (`irreversible.marqueur_go`) : un déblocage
du Monarque ne vaut jamais go d'un acte irréversible (irreversible/carte.py). Chaque texte écrit
par la relance est masqué (`secrets.motifs`) et privé de ce marqueur.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import reglages as rg
from empire_harnais.portes.crochet import FERMEE, SourceReglages
from empire_harnais.portes.refus import Refus
from empire_harnais.pulse.masque import masquer_motifs
from empire_harnais.routines import etat as etat_routines
from empire_harnais.routines import reglages as reglages_routines

# Le profil racine de Hermes, qui ne se renomme pas (un fait de Hermes, EX-615).
PROFIL_RACINE = "default"

logger = logging.getLogger(__name__)

PORTE = "porte"
CONTROLEUR = "controleur"
SOURCES = (PORTE, CONTROLEUR)
NOMS = {PORTE: "porte de clôture", CONTROLEUR: "Contrôleur"}
# L'auteur des commentaires de la relance : distinct de celui des portes (`empire-portes`).
AUTEUR = "empire-relance"
RELANCES = 1  # une seule relance (choix 5 de J3) : le refus de rang RELANCES + 1 arrête
KIND = "needs_input"
SOURCE_ALERTE = "empire_relance"
SORTE_ALERTE = "relance"
NIVEAU_PREFERE = "N2"  # l'arrêt et l'escalade sont des N2 (docs/routines.md:53-58)
RAISON_MAX = 300
RAISONS_MAX = 5
ENTETE = "Relance de l'Empire, refus {rang} (source : {source})."
LIGNE_ENTETE = re.compile(
    r"^Relance de l'Empire, refus [0-9]+ \(source : (porte|controleur)\)\.$"
)
SEPARATEUR = "\nRaison :\n"
MARQUE_GO = "[go:"
NEUTRE = "(marqueur retiré)"
OUTILS_DE_CLOTURE = frozenset({"kanban_complete", "kanban_request_review"})
OUTIL_CHANGEMENTS = "kanban_request_changes"
# Les têtes d'un refus de panne des portes. Les réglages illisibles et le plugin en panne
# ouvrent leur message sur `FERMEE` (portes/crochet.py, `_panne_reglages` ; plugins/empire,
# `Panne`). Un juge qui lève donne le refus de la porte `panne` (`_refus_panne`), dont le
# message s'ouvre sur son titre (portes/refus.py, `message`). La tête vient du harnais. Le
# reste du message recopie des chemins que l'agent choisit : une sous-chaîne n'est pas une
# marque (intégration de J3, controleur-c2.json, mineure 1).
TETES_DE_PANNE = (FERMEE, f"{Refus('panne', ()).titre()} : ")

CONSIGNE_PREMIER = (
    "Une seule relance : corrige ce que dit la raison, puis clos de nouveau. Au second refus, "
    "la carte sera bloquée et le Monarque prévenu."
)
CONSIGNE_ARRET = "Plus de relance : la carte attend la décision du Monarque."
SUITE_PREMIER = {
    PORTE: (
        "Relance de l'Empire : premier refus de cette carte, une seule relance. La raison est "
        "inscrite sur la carte. Corrige ce qui manque, puis clos de nouveau. Au second refus, "
        "la carte sera bloquée et le Monarque prévenu."
    ),
    CONTROLEUR: (
        "Relance de l'Empire : premier refus de cette carte. Elle repart une fois à son "
        "exécutant, ta raison inscrite sur elle. Au second refus, elle sera bloquée et le Monarque "
        "prévenu."
    ),
}


@dataclass(frozen=True)
class Suite:
    """Ce que rend un refus : `arretee` faux au premier, vrai ensuite ; `message`, le texte
    rendu à l'agent ; puis le rang du refus et l'issue des deux gestes de l'arrêt."""

    arretee: bool
    message: str
    rang: int | None = None
    bloquee: bool | None = None
    alertee: bool | None = None


def _cause(erreur: BaseException) -> str:
    return f"{type(erreur).__name__} : {str(erreur)[:200]}"


def sans_go(texte: str, reglages: dict[str, Any]) -> str:
    """Le texte privé du marqueur du go, quelle que soit sa casse : le préfixe du gabarit
    `irreversible.marqueur_go` et celui du socle (`[go:`)."""
    gabarit = str(config.valeur(reglages, "irreversible.marqueur_go", "[go:{classe}]"))
    prefixes = {MARQUE_GO, gabarit.split("{classe}", 1)[0]}
    for prefixe in sorted(p for p in prefixes if p.strip()):
        texte = re.sub(re.escape(prefixe), NEUTRE, texte, flags=re.IGNORECASE)
    return texte


def propre(texte: Any, reglages: dict[str, Any]) -> str:
    """Le texte tel que la relance l'écrit : masqué par `secrets.motifs`, sans marqueur du go."""
    texte = str(texte or "").strip()
    try:
        texte = masquer_motifs(texte, reglages_routines.motifs_secrets(reglages))
    except Exception as e:  # motifs illisibles : le go est retiré quand même
        logger.warning("relance : motifs de secrets illisibles (%s)", _cause(e))
    return sans_go(texte, reglages)


def commentaire(rang: int, source: str, raison: str) -> str:
    consigne = CONSIGNE_PREMIER if rang <= RELANCES else CONSIGNE_ARRET
    entete = ENTETE.format(rang=rang, source=source)
    return f"{entete}\n{consigne}{SEPARATEUR}{raison}"


def refus_inscrits(commentaires: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """(source, raison) de chaque refus déjà compté : les commentaires de `AUTEUR` dont la
    première ligne est l'en-tête de la relance, dans l'ordre."""
    refus = []
    for auteur, corps in commentaires:
        if str(auteur or "").strip() != AUTEUR or not isinstance(corps, str):
            continue
        trouve = LIGNE_ENTETE.match(corps.strip().split("\n", 1)[0].strip())
        if trouve:
            raison = corps.split(SEPARATEUR, 1)[1] if SEPARATEUR in corps else ""
            refus.append((trouve.group(1), raison.strip()))
    return refus


def _court(texte: str, longueur: int = RAISON_MAX) -> str:
    texte = " ".join(texte.split())
    return texte if len(texte) <= longueur else texte[:longueur].rstrip() + " [...]"


def foyer_orchestrateur(reglages: dict[str, Any]) -> Path:
    """Le HERMES_HOME du profil orchestrateur : la racine de Hermes pour `default`, sinon
    `<racine>/profiles/<nom>` (la règle de `routines.etat.dossier_etat`)."""
    racine = rg.dossier_hermes(reglages)
    # N01 : le nom de l'orchestrateur se lit par sa clé, son défaut au socle ; `default` reste le
    # nom du profil racine de Hermes, qui ne se renomme pas (un fait de Hermes).
    nom = str(
        config.valeur(
            reglages, "profils.orchestrateur", config.du_socle("profils.orchestrateur")
        )
    )
    return racine if nom == PROFIL_RACINE else racine / "profiles" / nom


def niveau_discord(reglages: dict[str, Any]) -> str:
    """Un niveau de `alertes.discord` : N2 s'il y est, sinon le premier qui y est."""
    try:
        routage = reglages_routines.routage(reglages)
    except Exception as e:  # routage refusé : le niveau de l'arrêt, dit au journal
        logger.error("relance : routage des alertes illisible (%s)", _cause(e))
        return NIVEAU_PREFERE
    discord = [
        n
        for n in reglages_routines.NIVEAUX
        if routage.get(n) == reglages_routines.CLE_DISCORD
    ]
    if NIVEAU_PREFERE in discord or not discord:
        return NIVEAU_PREFERE
    return discord[0]


def texte_alerte(
    board: str, carte: str, refus: list[tuple[str, str]], issue: str
) -> str:
    """Le texte de l'alerte : la carte, le board, l'issue de l'arrêt, puis les raisons, de la
    première à la dernière (la première et les dernières au plus, chacune bornée)."""
    gardes = list(enumerate(refus, start=1))
    if len(gardes) > RAISONS_MAX:
        gardes = gardes[:1] + gardes[-(RAISONS_MAX - 1) :]
    lignes = [
        f"Relance de l'Empire : la carte {carte} du board {board} est refusée "
        f"{len(refus)} fois. Plus de relance : {issue}. Elle attend ta décision.",
        "Raisons :",
    ]
    lignes += [f"{rang}. {NOMS.get(s, s)} : {_court(r)}" for rang, (s, r) in gardes]
    if len(refus) > len(gardes):
        lignes.append(
            f"({len(refus) - len(gardes)} raison(s) intermédiaire(s) omise(s))"
        )
    return "\n".join(lignes)


def _deposer(reglages: dict[str, Any], alerte: dict[str, Any]) -> None:
    """L'alerte dans la boîte de la Vigie de l'orchestrateur ; une carte ou un board qu'elle
    refuserait comme identifiant reste dans le texte, et l'alerte part sans eux."""
    etat = etat_routines.dossier_etat(reglages, foyer_orchestrateur(reglages))
    try:
        etat_routines.deposer(etat, alerte)
    except ValueError:
        sans = {k: v for k, v in alerte.items() if k not in ("carte", "board")}
        etat_routines.deposer(etat, sans)


def _arreter(
    tableau: Any,
    reglages: dict[str, Any],
    *,
    board: str,
    carte: str,
    refus: list[tuple[str, str]],
    illisible: str | None,
) -> tuple[bool, str | None, bool, str | None]:
    """Les deux gestes de l'arrêt, chacun sans lever : le blocage, puis l'alerte."""
    sources = ", ".join(NOMS.get(s, s) for s, _r in refus)
    raison = sans_go(
        f"Relance de l'Empire : carte refusée {len(refus)} fois ({sources}). Plus de relance "
        "automatique : la décision revient au Monarque, prévenu par la Vigie. Les raisons sont "
        "dans les commentaires de la carte.",
        reglages,
    )
    bloquee, panne_blocage = False, None
    try:
        bloquee = tableau.bloquer(board, carte, raison, KIND) is not False
        panne_blocage = None if bloquee else "aucun changement (déjà bloquée ?)"
    except Exception as e:  # blocage en échec : l'arrêt et l'alerte tiennent
        logger.error("relance : carte %s/%s non bloquée (%s)", board, carte, _cause(e))
        panne_blocage = _cause(e)
    issue = (
        "elle est bloquée en needs_input"
        if bloquee
        else f"son blocage a échoué ({panne_blocage})"
    )
    if illisible:
        issue += f", le compte des refus ne se lisant pas ({illisible})"
    alerte = {
        "niveau": niveau_discord(reglages),
        "texte": propre(texte_alerte(board, carte, refus, issue), reglages),
        "source": SOURCE_ALERTE,
        "carte": carte,
        "board": board,
        "sorte": SORTE_ALERTE,
    }
    try:
        _deposer(reglages, alerte)
        return bloquee, panne_blocage, True, None
    except Exception as e:  # l'alerte ne part pas : le message le dit
        logger.error(
            "relance : alerte de %s/%s non déposée (%s)", board, carte, _cause(e)
        )
        return bloquee, panne_blocage, False, _cause(e)


def _message_arret(source: str, rang: int, issue: tuple) -> str:
    bloquee, panne_blocage, alertee, panne_alerte = issue
    phrases = [f"Relance de l'Empire : refus {rang} de cette carte, plus de relance."]
    if source == CONTROLEUR:
        phrases.append("Elle n'est pas rendue à son exécutant.")
    if bloquee:
        phrases.append("Elle est bloquée en attente du Monarque (needs_input).")
    else:
        phrases.append(f"Son blocage a échoué ({panne_blocage}).")
    if alertee:
        phrases.append("Le Monarque est prévenu par la Vigie.")
    else:
        phrases.append(
            f"L'alerte n'a pas pu partir ({panne_alerte}) : préviens le pilote."
        )
    phrases.append(
        "Ne la rouvre pas et ne refais pas ce geste : la décision revient au Monarque."
    )
    return " ".join(phrases)


def refuser(
    tableau: Any,
    reglages: dict[str, Any],
    *,
    board: str,
    carte: str,
    source: str,
    raison: str,
) -> Suite:
    """Compte le refus de `carte` sur `board` et rend la `Suite` : relance au premier refus,
    arrêt (blocage `needs_input` et alerte) ensuite. Lève `ValueError` pour une source autre
    que `PORTE` ou `CONTROLEUR` ; une panne d'un geste ne lève pas."""
    if source not in SOURCES:
        raise ValueError(
            f"relance : source {source!r}, attendu {PORTE} ou {CONTROLEUR}"
        )
    raison = propre(raison, reglages) or "(raison vide)"
    try:
        anciens, illisible = refus_inscrits(tableau.commentaires(board, carte)), None
    except Exception as e:  # compte illisible : arrêt par prudence
        logger.error("relance : refus de %s/%s non lus (%s)", board, carte, _cause(e))
        anciens, illisible = [], _cause(e)
    rang = len(anciens) + 1
    try:
        tableau.commenter(board, carte, AUTEUR, commentaire(rang, source, raison))
    except Exception as e:  # la relance part quand même ; le journal le dit
        logger.error(
            "relance : refus de %s/%s non inscrit (%s)", board, carte, _cause(e)
        )
    if rang <= RELANCES and illisible is None:
        return Suite(arretee=False, message=SUITE_PREMIER[source], rang=rang)
    refus = [*anciens, (source, raison)]
    issue = _arreter(
        tableau, reglages, board=board, carte=carte, refus=refus, illisible=illisible
    )
    return Suite(
        arretee=True,
        message=_message_arret(source, rang, issue),
        rang=rang,
        bloquee=issue[0],
        alertee=issue[2],
    )


# ---------------------------------------------------------------- le Tableau de Hermes


class TableauHermes:
    """Les trois gestes de la relance par Hermes v0.22.5, chaque import différé : le plugin se
    charge sans Hermes. La base est celle que l'outil ouvrirait (`connect_closing(board=...)`,
    hermes_cli/kanban_db_connect.py:788-800 ; `HERMES_KANBAN_DB` épinglé d'abord)."""

    def __init__(self, environ: Mapping[str, str] | None = None):
        self._environ = environ

    @property
    def environ(self) -> Mapping[str, str]:
        return self._environ if self._environ is not None else os.environ

    def commentaires(self, board: str, carte: str) -> list[tuple[str, str]]:
        """`list_comments_after`, dans l'ordre des identifiants (kanban_db.py:1703-1712)."""
        from hermes_cli import kanban_db, kanban_db_connect

        with kanban_db_connect.connect_closing(board=board) as conn:
            lignes = kanban_db.list_comments_after(conn, carte, after_id=0)
        return [(c.author, c.body) for c in lignes]

    def commenter(self, board: str, carte: str, auteur: str, corps: str) -> None:
        """`add_comment` (kanban_db.py:1670-1685), la voie de `kanban_comment`."""
        from hermes_cli import kanban_db, kanban_db_connect

        with kanban_db_connect.connect_closing(board=board) as conn:
            kanban_db.add_comment(conn, carte, author=auteur, body=corps)

    def bloquer(self, board: str, carte: str, raison: str, kind: str) -> bool:
        """`block_task` (kanban_db.py:3124-3215) ; le run du worker quand la carte est la
        sienne, comme `kanban_block` (tools/kanban_tools.py:812-837)."""
        from hermes_cli import kanban_db, kanban_db_connect

        with kanban_db_connect.connect_closing(board=board) as conn:
            return bool(
                kanban_db.block_task(
                    conn,
                    carte,
                    reason=raison,
                    kind=kind,
                    expected_run_id=self._run(carte),
                )
            )

    def _run(self, carte: str) -> int | None:
        if (self.environ.get("HERMES_KANBAN_TASK") or "").strip() != carte:
            return None
        try:
            return int((self.environ.get("HERMES_KANBAN_RUN_ID") or "").strip())
        except ValueError:
            return None


# ---------------------------------------------------------------- le crochet du plugin


def panne_de_porte(message: str) -> bool:
    """Le message de blocage des portes est-il un refus de panne ? Vrai s'il s'ouvre sur l'une
    des `TETES_DE_PANNE`, jamais pour ce texte placé plus loin."""
    return message.startswith(TETES_DE_PANNE)


def _bloque(directive: Any) -> bool:
    return (
        isinstance(directive, dict)
        and directive.get("action") == "block"
        and isinstance(directive.get("message"), str)
    )


def _texte(valeur: Any) -> str | None:
    texte = str(valeur).strip() if valeur is not None else ""
    return texte or None


def _board_courant() -> str | None:
    """Le board courant de Hermes (`get_current_board`, kanban_db.py:422-425), ou None hors de
    Hermes ou s'il ne se lit pas."""
    try:
        from hermes_cli import kanban_db

        return _texte(kanban_db.get_current_board())
    except Exception:  # hors de Hermes, ou board courant illisible : `default`
        return None


class Crochet:
    """Le rappel `pre_tool_call` des portes, enveloppé par la relance (le plugin `empire`).

    La porte juge d'abord. Un refus de clôture compté rend le message de la porte suivi de celui
    de la `Suite` ; la clôture reste refusée. `kanban_request_changes` que la porte laisse passer
    est compté : au premier refus l'appel passe, ensuite il est refusé. La carte d'un appel est
    `task_id`, sinon `HERMES_KANBAN_TASK` ; son board `board`, sinon `HERMES_KANBAN_BOARD`,
    sinon `default` (hermes_cli/kanban_db_dispatch.py:2812, 2852)."""

    def __init__(
        self,
        portes: Callable[..., Any],
        chemin_config: str | None,
        tableau: Any = None,
        environ: Mapping[str, str] | None = None,
    ):
        self.portes = portes
        self.source = SourceReglages(chemin_config)
        self.tableau = tableau if tableau is not None else TableauHermes(environ)
        self._environ = environ

    @property
    def environ(self) -> Mapping[str, str]:
        return self._environ if self._environ is not None else os.environ

    def pre_tool_call(
        self, tool_name: str = "", args: Any = None, **charge: Any
    ) -> dict | None:
        directive = self.portes(tool_name=tool_name, args=args, **charge)
        outil = str(tool_name or "")
        args = args if isinstance(args, dict) else {}
        if outil in OUTILS_DE_CLOTURE:
            return self._cloture(args, directive)
        if outil == OUTIL_CHANGEMENTS and directive is None:
            return self._changements(args)
        return directive

    def _carte(self, args: dict) -> tuple[str | None, str]:
        """La carte et le board où l'outil agit : en worker, le board épinglé l'emporte (Hermes
        y ignore `board=`, portes/appel.py, `board_effectif`) ; hors worker, sans board nommé,
        le board courant de Hermes (`kanban_db_path`, hermes_cli/kanban_db.py:562-565), puis
        `default`. Le compte se lit ainsi sur la carte que l'outil touche."""
        worker = _texte(self.environ.get("HERMES_KANBAN_TASK"))
        carte = _texte(args.get("task_id")) or worker
        epingle = _texte(self.environ.get("HERMES_KANBAN_BOARD"))
        board = (
            (epingle if worker else None)
            or _texte(args.get("board"))
            or epingle
            or _board_courant()
            or "default"
        )
        return carte, board

    def _cloture(self, args: dict, directive: Any) -> Any:
        if not _bloque(directive) or panne_de_porte(directive["message"]):
            return directive  # porte ouverte, ou refus de panne : rien à compter
        carte, board = self._carte(args)
        if carte is None:
            return directive
        try:
            suite = refuser(self.tableau, self.source(), board=board, carte=carte,
                            source=PORTE, raison=directive["message"])  # fmt: skip
        except Exception as e:  # la relance en panne : la clôture reste refusée
            logger.exception(
                "relance : refus de porte de %s/%s non compté", board, carte
            )
            return {
                "action": "block",
                "message": f"{directive['message']}\n\n(relance en panne : {_cause(e)})",
            }
        return {
            "action": "block",
            "message": f"{directive['message']}\n\n{suite.message}",
        }

    def _changements(self, args: dict) -> dict | None:
        raison = _texte(args.get("reason"))
        carte, board = self._carte(args)
        if raison is None or carte is None:
            return None  # Hermes refuse lui-même l'appel sans raison ni carte
        try:
            suite = refuser(self.tableau, self.source(), board=board, carte=carte,
                            source=CONTROLEUR, raison=raison)  # fmt: skip
        except Exception as e:  # la relance en panne : la carte n'est pas rendue
            logger.exception(
                "relance : refus du Contrôleur de %s/%s non compté", board, carte
            )
            return {
                "action": "block",
                "message": (
                    f"Relance de l'Empire en panne ({_cause(e)}) : kanban_request_changes "
                    "refusé par prudence, la carte n'est pas rendue. Bloque-la par kanban_block "
                    "(kind needs_input) avec ta raison, et préviens le pilote."
                ),
            }
        if suite.arretee:
            return {"action": "block", "message": suite.message}
        return None
