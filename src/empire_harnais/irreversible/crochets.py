"""Le crochet pre_tool_call de l'irréversible (R64 ; EX-089, EX-107), que le plugin `empire`
(B1) enregistre (docs/INTERFACES.md, § 8). Il rend None (passe) ou {"action": "block",
"message": ...} (hermes_cli/plugins.py:1977-1985 : un block exige un message non vide, et
l'emporte sur tout autre crochet).

Charge reçue (hermes_cli/plugins.py:1957-1961) : tool_name, args, task_id, session_id,
tool_call_id, turn_id, api_request_id, middleware_trace, plus telemetry_schema_version
(hermes_cli/plugins_dispatch.py:272-273). Seuls `tool_name` et `args` sont lus ; aucun argument
n'est recopié, ni au message ni au flux.

Avant tout, les sources du go sont protégées (`_proteger`) : aucun outil n'écrit dans le dossier
des autorisations (sources.py), et le crochet refuse la levée d'une carte qui attend le Monarque
par `kanban_unblock`, au terminal, par le code et par HTTP, ainsi que sa mise en attente
(`kanban_schedule`, `schedule`, W3b), quand le texte de l'appel en nomme la voie (W3,
deblocage.py, qui écrit sa limite : un texte encodé lui échappe) ; seule une
autorisation `irreversible:deblocage` la permet, et elle ne couvre que le déblocage.

Le jugement, pour un outil d'une classe dont l'approbateur est le Monarque :
1. l'exception déclarée du profil (generaux.<profil>.actions_sans_porte), sous ses plafonds ;
2. une autorisation du garde en cours de validité (cible irreversible:<classe>) ;
3. une carte `needs_input` débloquée par le Monarque (carte.py) ;
sinon le blocage. Les classes `natif` et `aucun` passent : les approbations de Hermes tiennent
les premières (contrat B5). Un appel dont les arguments sont une lecture de sa classe
(`lecture`, table.py) passe aussi, sans ligne (B5b). Un appel d'un lanceur (terminal,
execute_code, process_manage) qui nomme un script d'une classe gardée (deposit_app) est jugé
comme cette classe, sans l'exception du profil : seuls 2 et 3 le permettent (B5b, manque 3).
Chaque verdict sur une classe gardée va au flux (source `irreversible`, statuts `bloque`,
`permis_exception`, `permis_autorisation`, `permis_go`, sans contenu). Toute panne du jugement
ferme la porte et le dit (MSG_PANNE), comme Hermes le fait d'un crochet pre_tool_call qui lève
(website/docs/user-guide/features/hooks.md:592).

Sans réglages valides, la porte se ferme aussi. Si empire.yaml est illisible sans bon réglage
en cache (les défauts des modules seuls), ou si l'instance n'a pas déclaré
`irreversible.classes_instance`, la table de l'instance est inconnue : les outils de ses
plugins (les dépôts du Chasseur) ne sont nommés nulle part. Tout outil qu'aucune classe du
module ne reconnaît est alors bloqué, sauf ceux de `irreversible.outils_surs` (table.py). Les
réglages illisibles n'écrivent pas le flux : les défauts visent ~/empire/Bibliotheque/Flux, pas le flux
voulu (même règle que l'observateur, flux/crochets.py).
"""

from __future__ import annotations

import datetime as dt
import logging
import os
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from functools import partial
from typing import Any

from empire_harnais import config
from empire_harnais.flux import contexte
from empire_harnais.flux.ecrire import IDENTIFIANT, ecrire
from empire_harnais.flux.reglages import attente_verrou_ms, dossier_hermes
from empire_harnais.irreversible import (
    autorisations,
    carte,
    deblocage,
    plafonds,
    sources,
)
from empire_harnais.irreversible.reglages import PANNE_REGLAGES, configurer
from empire_harnais.irreversible.reglages import lire as _reglages
from empire_harnais.irreversible.table import Classe, Table

logger = logging.getLogger(__name__)

MSG_BLOQUE = (
    "Action irréversible refusée : {outil} relève de la classe {classe} ({nature}), qui attend "
    "le go explicite du Monarque. Pour le demander : kanban_block avec kind=needs_input et une "
    "raison qui commence par {marqueur} puis décrit l'acte ; le Monarque débloque la carte pour "
    "dire oui. Ou une autorisation du garde (cible irreversible:{classe}). Ne contourne pas ce refus."
)
MSG_SCRIPT = (
    "Action irréversible refusée : {outil} lance {script}, qui fait l'acte de la classe {classe} "
    "({nature}) hors de son outil ({outils}) et hors de tout plafond. Il attend le go explicite "
    "du Monarque, pour tout profil : kanban_block avec kind=needs_input et une raison qui "
    "commence par {marqueur}, ou une autorisation du garde (cible irreversible:{classe}). Pour "
    "lire ce fichier : read_file. Ne contourne pas ce refus."
)
MSG_PLAFOND = "Plafond du jour atteint pour {profil} ({detail}). "
MSG_PLAFOND_INTENABLE = "Plafond du jour invérifiable (flux non écrit : {erreur}). "
MSG_SOURCE = (
    "Écriture refusée dans le dossier des autorisations : un go ne se donne que par le "
    "Monarque, hors de l'agent."
)
MSG_INVERIFIABLE = "Action irréversible refusée : le go de la classe {classe} n'a pas pu être vérifié ({erreur})."
MSG_PANNE = (
    "Crochet de l'irréversible en panne ({erreur}) : action refusée par prudence."
)
MSG_TABLE_INCONNUE = (
    "Action refusée par prudence : la table de l'instance est inconnue ({raison}). {outil} "
    "n'est dans aucune classe du module ni dans irreversible.outils_surs. Le Monarque répare "
    "empire.yaml (empire config verifier) ; ne contourne pas ce refus."
)
MSG_ECARTEE = (
    "Une autorisation du dossier couvre cette classe, mais son fichier vient de l'utilisateur "
    "des agents ou se laisse modifier par lui : elle ne vaut que déposée par un autre "
    "utilisateur. "
)
_SECONDES = {"s": 1, "min": 60, "h": 3600, "j": 86400, "sem": 7 * 86400}


@dataclass(frozen=True)
class Verdict:
    permis: bool
    statut: str  # libre, natif, lecture, permis_exception, permis_autorisation, permis_go, bloque
    classe: str | None = None
    message: str = ""
    preuve: str = ""  # fiche ou carte : pour la ligne de commande, jamais au flux

    def en_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------- le jugement


def _validite(reglages: dict[str, Any]) -> int | None:
    brut = config.valeur(reglages, "irreversible.validite_go", None)
    m = re.fullmatch(r"(\d+)(s|min|h|j|sem)", str(brut)) if brut else None
    return int(m.group(1)) * _SECONDES[m.group(2)] if m else None


def _profil(reglages: dict[str, Any], environ: Mapping[str, str]) -> str | None:
    return contexte.profil(dossier_hermes(reglages), environ, None)


def _go_par_carte(
    classe: str, reglages: dict, environ: Mapping[str, str], maintenant: dt.datetime
) -> str | None:
    nom = (environ.get("HERMES_KANBAN_TASK") or "").strip()
    if not nom:
        return None
    base = carte.base_du_worker(reglages, environ)
    delai = attente_verrou_ms(reglages)
    evts = carte.evenements(base, nom, delai)
    marque = carte.marqueur(reglages, classe)
    return (
        nom
        if carte.go_accorde(
            evts, marque, int(maintenant.timestamp()), _validite(reglages)
        )
        else None
    )


def _exception(
    classe: Classe, table: Table, profil: str | None, ligne: Any, reglages: dict
) -> Verdict | str | None:
    """Le verdict de l'exception déclarée, le motif d'un plafond atteint, ou None hors exception.
    Sous plafond, compter et écrire la ligne se font sous un même verrou ; sans ligne écrite, le
    plafond n'est plus tenu, et l'exception tombe. `ligne` None : un jugement sans écriture."""
    if profil is None or classe.nom not in table.sans_porte(profil):
        return None
    limites = table.plafonds(profil, classe)
    permis = Verdict(True, "permis_exception", classe.nom)
    if not any(v is not None for v in limites.values()):
        if ligne is not None:
            ligne(permis)
        return permis
    if ligne is None:
        detail = plafonds.depasse(reglages, profil, limites, table.outils_du_plafond)
        return MSG_PLAFOND.format(profil=profil, detail=detail) if detail else permis
    with plafonds.verrou(reglages):
        detail = plafonds.depasse(reglages, profil, limites, table.outils_du_plafond)
        if detail is not None:
            return MSG_PLAFOND.format(profil=profil, detail=detail)
        try:
            ligne(permis, strict=True)
        except Exception as exc:
            return MSG_PLAFOND_INTENABLE.format(erreur=type(exc).__name__)
        return permis


def _juger_classe(
    classe: Classe,
    outil: str,
    table: Table,
    reglages: dict,
    environ: Mapping[str, str],
    maintenant: dt.datetime,
    profil: str | None,
    ligne: Any,
    uid_agents: int | None = None,
    script: str | None = None,
) -> Verdict:
    """Le go d'une classe gardée. `script` : l'acte passe par un script hors de l'outil de la
    classe ; l'exception du profil ne vaut pas (aucun plafond ne s'y tient)."""
    prefixe = ""
    exception = None if script else _exception(classe, table, profil, ligne, reglages)
    if isinstance(exception, Verdict):
        return exception
    if isinstance(exception, str):
        prefixe = exception
    trouvee = autorisations.chercher(classe.nom, reglages, maintenant, uid_agents)
    if trouvee.fiche:
        return Verdict(True, "permis_autorisation", classe.nom, preuve=trouvee.fiche)
    if trouvee.ecartee:
        prefixe += MSG_ECARTEE
    try:
        nom_carte = _go_par_carte(classe.nom, reglages, environ, maintenant)
    except (sqlite3.Error, OSError) as exc:
        message = MSG_INVERIFIABLE.format(classe=classe.nom, erreur=type(exc).__name__)
        return Verdict(False, "bloque", classe.nom, prefixe + message)
    if nom_carte:
        return Verdict(True, "permis_go", classe.nom, preuve=nom_carte)
    gabarit = MSG_SCRIPT if script else MSG_BLOQUE
    message = gabarit.format(
        outil=outil,
        script=script,
        classe=classe.nom,
        nature=classe.nature,
        outils=", ".join(classe.outils) or "aucun outil déclaré",
        marqueur=carte.marqueur(reglages, classe.nom),
    )
    return Verdict(False, "bloque", classe.nom, prefixe + message)


def _juger_scripts(scripts: list[tuple[Classe, str]], juge: Any) -> Verdict:
    """Chaque classe dont un script est nommé attend son go : le premier refus l'emporte."""
    verdict = None
    for classe, script in scripts:
        verdict = juge(classe, script=script)
        if not verdict.permis:
            return verdict
    return verdict


def _ecrivain(
    outil: str, profil: str | None, reglages: dict, environ: Mapping[str, str]
):
    """La fonction qui écrit au flux la ligne d'un verdict, sans contenu."""

    def ligne(verdict: Verdict, strict: bool = False) -> None:
        evenement: dict[str, Any] = {
            "type": "irreversible",
            "statut": verdict.statut,
            "source": "irreversible",
        }
        if profil and IDENTIFIANT.fullmatch(profil):
            evenement["profil"] = profil
        evenement.update(contexte.carte_et_board(environ))
        if IDENTIFIANT.fullmatch(outil):
            evenement["outil"] = outil
        try:
            ecrire(evenement, reglages)
        except Exception as exc:
            if strict:
                raise
            logger.warning("irréversible : ligne du flux non écrite (%s)", exc)

    return ligne


def _trier(
    outil: str, args: dict, table: Table, inconnue: str | None
) -> Verdict | Classe:
    """Ce qui se décide sans profil ni flux (lecture, libre, natif, table inconnue), sinon la
    classe gardée à juger."""
    classe = table.classer(outil)
    if classe is not None and classe.est_lecture(args):
        return Verdict(True, "lecture", classe.nom)
    if classe is None and inconnue and not table.est_sur(outil):
        message = MSG_TABLE_INCONNUE.format(raison=inconnue, outil=outil)
        return Verdict(False, "bloque", None, message)
    if classe is None or classe.approbateur == "aucun":
        return Verdict(True, "libre", classe.nom if classe else None)
    if classe.approbateur == "natif":
        return Verdict(True, "natif", classe.nom)
    return classe


def juger(
    outil: str,
    args: dict[str, Any],
    *,
    reglages: dict[str, Any],
    table: Table | None = None,
    environ: Mapping[str, str] = os.environ,
    maintenant: dt.datetime | None = None,
    profil: str | None = None,
    ecrire_flux: bool = True,
    panne: str | None = None,
    uid_agents: int | None = None,
) -> Verdict:
    """Le verdict d'un appel. `profil` None : celui de la séance (contexte du flux). `panne` :
    les réglages sont les défauts seuls (illisibles) ; rien n'est alors écrit au flux.
    `uid_agents` None : l'utilisateur effectif de ce processus (autorisations.py)."""
    table = table or Table.depuis_reglages(reglages)
    maintenant = maintenant or dt.datetime.now().astimezone()
    verdict = _proteger(outil, args, reglages, environ, maintenant, uid_agents)
    debloque = verdict if verdict is not None and verdict.permis else None
    if debloque is not None:
        # Un déblocage couvert par une autorisation : sa ligne, puis le reste de l'appel, que
        # cette autorisation ne couvre pas (un script d'envoi lancé dans la même commande).
        if ecrire_flux and panne is None:
            profil_lu = profil or _profil(reglages, environ)
            _ecrivain(outil, profil_lu, reglages, environ)(debloque)
        verdict = None
    scripts = table.scripts_nommes(outil, args) if verdict is None else []
    classe = None
    if verdict is None and not scripts:
        tri = _trier(outil, args, table, panne or table.manque())
        if isinstance(tri, Verdict) and tri.permis:
            return debloque or tri
        verdict, classe = (tri, None) if isinstance(tri, Verdict) else (None, tri)
    # Une classe gardée, un script, ou un refus : le profil et la ligne du flux comptent.
    profil = profil or _profil(reglages, environ)
    ecrire_ici = ecrire_flux and panne is None
    ligne = _ecrivain(outil, profil, reglages, environ) if ecrire_ici else None
    if verdict is None:
        juge = partial(_juger_classe, outil=outil, table=table, reglages=reglages,
                       environ=environ, maintenant=maintenant, profil=profil, ligne=ligne,
                       uid_agents=uid_agents)  # fmt: skip
        verdict = _juger_scripts(scripts, juge) if scripts else juge(classe)
        if verdict.statut == "permis_exception":
            return verdict  # sa ligne est déjà écrite, sous le verrou des plafonds
    if ligne is not None:
        ligne(verdict)
    return verdict


def _proteger(
    outil: str,
    args: dict,
    reglages: dict,
    environ: Mapping[str, str],
    maintenant: dt.datetime,
    uid_agents: int | None,
) -> Verdict | None:
    """Ce qui protège les sources du go : une écriture d'autorisation (sources.py) ou la levée
    d'un blocage du Monarque (deblocage.py) ; le refus, le permis d'une autorisation, ou None."""
    if sources.ecrit_une_autorisation(outil, args, reglages):
        return Verdict(False, "bloque", None, MSG_SOURCE)
    jugement = deblocage.juger(outil, args, reglages=reglages, environ=environ,
                               maintenant=maintenant, uid_agents=uid_agents)  # fmt: skip
    if jugement is None:
        return None
    statut = "permis_autorisation" if jugement.permis else "bloque"
    return Verdict(
        jugement.permis, statut, deblocage.CLASSE, jugement.message, jugement.preuve
    )


def pre_tool_call(**charge: Any) -> dict[str, str] | None:
    """Le crochet : None laisse passer, {"action": "block", "message": ...} bloque."""
    outil = charge.get("tool_name")
    if not isinstance(outil, str) or not outil:
        return None
    args = charge.get("args")
    try:
        reglages, table, panne = _reglages()
        verdict = juger(
            outil,
            args if isinstance(args, dict) else {},
            reglages=reglages,
            table=table,
            panne=panne,
        )
    except Exception as exc:
        logger.warning("irréversible : panne du jugement (%s)", exc, exc_info=True)
        return {
            "action": "block",
            "message": MSG_PANNE.format(erreur=type(exc).__name__),
        }
    if verdict.permis:
        return None
    return {"action": "block", "message": verdict.message}


__all__ = ["PANNE_REGLAGES", "Verdict", "configurer", "juger", "pre_tool_call"]
