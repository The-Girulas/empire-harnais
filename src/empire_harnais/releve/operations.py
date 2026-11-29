"""Le moteur de la relève : des opérations jugées par le garde, jouées à blanc ou pour de bon.

Chaque opération dit son étape et son point de la liste cochée, ce qu'elle fait en clair, et
les écritures qu'elle ferait (des `Action` du garde, A4). Avant tout : les vérifications
préalables, puis le garde sur toutes les écritures ; un seul refus, et rien n'est fait.
Pendant l'exécution, chaque écriture est rejugée juste avant d'être faite (une autorisation
peut échoir en route), et chaque opération est chronométrée au journal de la relève.

Un dossier créé dans le profil est une écriture comme une autre : jugé avant son mkdir. Le titre
d'une commande et le journal n'écrivent jamais la valeur d'un réglage à forme de secret (« *** »,
secrets_reglages.argv_affiche), ni ce que Hermes en redit (manque 2 du second Contrôleur de B3).
"""

from __future__ import annotations

import dataclasses
import os
import shlex
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais.garde import adaptateurs, journal, profil_hermes
from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.regles import Action, Verdict, verifier
from empire_harnais.releve.depot_git import creer_dossiers
from empire_harnais.releve.dossier import DossierReleve
from empire_harnais.releve.empreinte import RACINE_HORS_DEFAULT, empreinte
from empire_harnais.releve.manifeste import Manifeste
from empire_harnais.releve.reglages import Reglages
from empire_harnais.releve.secrets_reglages import argv_affiche

# Ce qu'une autorisation lève (garde/regles.py, garde/autorisations.py) : la relève en fait
# ses cibles requises. Tout autre motif est un refus que nulle autorisation ne lève.
LEVABLES = frozenset(
    {
        "profil_en_service",
        "config_racine",
        "services_demarrage",
        "crontab",
        "autorisation_echue",
    }
)


class Echec(RuntimeError):
    """Une opération n'a pas pu se faire, ou une vérification a échoué."""


@dataclass(frozen=True)
class Resultat:
    code: int
    lignes: list[str]
    donnees: dict[str, Any] = field(default_factory=dict)


@dataclass
class Contexte:
    profil: str
    R: Reglages
    dossier: DossierReleve
    action: str  # preparer, appliquer, defaire, cloturer
    executer: bool = False
    redemarrer: bool = True
    etat: dict[str, Any] = field(default_factory=dict)
    manifeste: Manifeste | None = None
    fiches: tuple[str, ...] = ()
    # Le profil dont la relève se joue : lui-même, ou, sur l'essai (A7-8), celui que le manifeste
    # relève (default) quand `profil` est son profil d'essai (default-essai).
    origine: str = ""
    empire: dict[str, Any] = field(default_factory=dict)  # les réglages d'empire.yaml
    # B1, M8 : `interpreter` et `workdir` des routines à script `.py`, donnés à `preparer` ou
    # relus du plan par `appliquer` (interpreteur.py) ; vide : les argv d'avant M8.
    champs_routines: dict[str, str] = field(default_factory=dict)

    @property
    def dossier_profil(self) -> Path:
        return self.R.dossier_profil(self.profil)

    @property
    def nom_origine(self) -> str:
        return self.origine or self.profil

    @property
    def dossier_origine(self) -> Path:
        return self.R.dossier_profil(self.nom_origine)

    @property
    def essai(self) -> bool:
        """La relève à blanc : celle de `origine`, jouée sur son profil d'essai."""
        return self.nom_origine != self.profil

    @property
    def tiree_d_un_releve(self) -> bool:
        """Le manifeste porte l'empreinte d'un relevé neuf (A7-2) : la relève de J2."""
        return self.manifeste is not None and self.manifeste.releve_sha256 is not None


@dataclass
class Operation:
    etape: int
    point: str
    titre: str
    ecritures: tuple[Action, ...] = ()
    faire: Callable[[], str | None] | None = None
    prealable: bool = (
        False  # vérification en lecture seule, jouée avant tout, même à blanc
    )
    temoin: str | None = (
        None  # commande écrite, non jouée (règle 11 dans un Hermes isolé)
    )


def empreinte_profil(ctx: Contexte) -> dict[str, Any]:
    """L'empreinte du dossier du profil ; pour `default` (la racine), sans les autres profils
    ni le code de Hermes."""
    sautee = RACINE_HORS_DEFAULT if ctx.profil == "default" else ()
    return empreinte(ctx.dossier_profil, ctx.R.secrets, racine_sautee=sautee)


def titre_hermes(argv: list[str]) -> str:
    """La commande en clair, sauf la valeur d'un réglage à forme de secret, qui devient « *** »."""
    return "hermes " + " ".join(shlex.quote(a) for a in argv_affiche(argv))


def actions_de(ctx: Contexte, argv: list[str]) -> tuple[Action, ...]:
    return tuple(actions_hermes(argv, ctx.R.garde, str(ctx.dossier.chemin)))


def ecriture(chemin: Path | str) -> Action:
    return Action("ecriture", chemin=str(chemin), detail="empire releve")


def _verdicts(ops: Iterable[Operation], reg_garde) -> list[tuple[Action, Verdict]]:
    return [(a, verifier(a, reg_garde)) for op in ops for a in op.ecritures]


def consigner(ctx: Contexte, action: Action, verdict: Verdict) -> None:
    """Le verdict au journal du garde (R13), sans contenu : le genre de l'écriture, ses motifs."""
    journal.consigner(
        ctx.R.garde, journal.entree("releve", verdict, action.genre, "empire releve")
    )


def cibles_requises(
    ops: Iterable[Operation], ctx: Contexte
) -> tuple[list[str], list[str]]:
    """(cibles qu'une autorisation doit ouvrir, refus que nulle autorisation ne lève).
    Ces refus-là sont de vrais refus : rejugés avec les autorisations déposées, ils vont au
    journal du garde. Les cibles ne sont qu'un calcul (sans autorisation) : rien n'en est noté."""
    with tempfile.TemporaryDirectory(prefix="releve-sans-autorisation-") as vide:
        reg = dataclasses.replace(ctx.R.garde, dossier_autorisations=vide)
        verdicts = _verdicts(ops, reg)
    motifs = [m for _, v in verdicts for m in v.motifs]
    for action, v in verdicts:
        if any(m.code not in LEVABLES for m in v.motifs):
            consigner(ctx, action, verifier(action, ctx.R.garde))
    cibles = sorted({m.cible for m in motifs if m.code in LEVABLES})
    refus = sorted({m.message for m in motifs if m.code not in LEVABLES})
    return cibles, refus


def juger(ops: list[Operation], ctx: Contexte) -> list[str]:
    """Les refus du garde sur toutes les écritures, avec l'autorisation déposée ; chaque refus
    va au journal du garde."""
    verdicts = _verdicts(ops, ctx.R.garde)
    for action, v in verdicts:
        if not v.accepte:
            consigner(ctx, action, v)
    ctx.fiches = tuple(sorted({f for _, v in verdicts for f in v.autorisations}))
    return list(dict.fromkeys(m.message for _, v in verdicts for m in v.motifs))


def env_hermes(ctx: Contexte, commande: list[str]) -> dict[str, str]:
    """L'environnement d'un appel `hermes` (M10, garde/profil_hermes.py) : aucune variable
    HERMES_* héritée (elle épinglerait une autre base, comme HERMES_KANBAN_DB), et HERMES_HOME
    sur le foyer du profil que nomme la commande, sous la racine réglée (chemins.hermes) : le
    repli de Hermes sur une exception de `-p` retombe sur ce profil, jamais sur default."""
    env = profil_hermes.environnement(commande, ctx.R.racine, os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


# Ce que la relève écrit à la place de la sortie de Hermes pour un réglage à forme de secret :
# Hermes en garde quatre caractères de chaque bout à l'écho (hermes_cli/config.py:3520-3526).
SORTIE_MASQUEE = "sortie de Hermes masquée, réglage à forme de secret"


def lancer_hermes(ctx: Contexte, argv: list[str], toute: bool = False) -> str:
    """Rejuge l'appel par l'enrobage du garde (journalisé), puis le lance ; rend sa dernière ligne
    (`toute` : la sortie entière). Aucun message n'écrit l'argv brut : un délai dépassé
    (subprocess.TimeoutExpired le recopie) ne dit que sa durée ; la sortie d'un réglage à forme de
    secret est masquée. À blanc, le dossier de la relève n'existe pas : la commande, une lecture
    (`--version`), part alors du dossier courant."""
    cwd = str(ctx.dossier.chemin) if ctx.dossier.chemin.is_dir() else None
    code, verdict = adaptateurs.enrober_hermes(
        argv, ctx.R.garde, executer=False, cwd=cwd
    )
    if code != 0:
        raise Echec("garde : " + " ".join(verdict.lignes()))
    titre, masque = titre_hermes(argv), argv_affiche(argv) != list(argv)
    commande = [*ctx.R.garde.commande_hermes, *argv]
    try:
        r = subprocess.run(
            commande, env=env_hermes(ctx, commande), capture_output=True,
            text=True, timeout=ctx.R.delai_s, cwd=cwd, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        raise Echec(f"{titre} : délai de {ctx.R.delai_s:g} s dépassé") from None
    except (
        OSError
    ) as e:  # le programme introuvable ou refusé : son chemin, jamais l'argv
        programme = f" ({e.filename})" if e.filename else ""
        raise Echec(f"{titre} : {e.strerror or type(e).__name__}{programme}") from None
    try:  # M10 : les deux flux, quel que soit le code de retour
        profil_hermes.verifier(profil_hermes.profil_nomme(commande), r.stdout, r.stderr)
    except profil_hermes.ProfilIncertain as e:
        raise Echec(f"{titre} : {e}") from None
    sortie = (r.stdout or "").strip().splitlines()
    if r.returncode != 0:
        erreur = ((r.stderr or "").strip().splitlines() or sortie or [""])[-1]
        raise Echec(
            f"{titre} : code {r.returncode} ({SORTIE_MASQUEE if masque else erreur})"
        )
    if masque:
        return SORTIE_MASQUEE
    if toute:
        return r.stdout or ""
    return sortie[-1] if sortie else ""


def juger_ecriture(ctx: Contexte, chemin: Path) -> None:
    action = ecriture(chemin)
    verdict = verifier(action, ctx.R.garde)
    consigner(ctx, action, verdict)
    if not verdict.accepte:
        raise Echec("garde : " + " ".join(verdict.lignes()))


def juge(ctx: Contexte) -> Callable[[Path], None]:
    """Le juge d'une écriture du profil, pour le point de retour (depot_git) : lève Echec."""
    return lambda chemin: juger_ecriture(ctx, Path(chemin))


def prejuger(ctx: Contexte, chemins: Iterable[Path]) -> None:
    """Tout ou rien : chaque écriture jugée avant la première ; un refus (consigné au journal du
    garde) arrête tout. Les verdicts acceptés se consignent quand l'écriture se fait."""
    refus: list[str] = []
    for chemin in chemins:
        action = ecriture(chemin)
        verdict = verifier(action, ctx.R.garde)
        if not verdict.accepte:
            consigner(ctx, action, verdict)
            refus += verdict.lignes()
    if refus:
        raise Echec("garde : " + " ".join(dict.fromkeys(refus)))


def poser_fichier(ctx: Contexte, cible: Path, octets: bytes, mode: int) -> None:
    """Une écriture dans le profil : jugée, dossiers manquants jugés puis créés, puis
    remplacement atomique."""
    juger_ecriture(ctx, cible)
    creer_dossiers(cible.parent, juge(ctx))
    tmp = cible.with_name(f".{cible.name}.releve.tmp")
    tmp.write_bytes(octets)
    os.chmod(tmp, mode)
    os.replace(tmp, cible)


def _jouer_une(ctx: Contexte, op: Operation) -> dict[str, Any]:
    ligne = {
        "action": ctx.action,
        "etape": op.etape,
        "point": op.point,
        "titre": op.titre,
    }
    if op.temoin is not None:
        return {**ligne, "statut": "temoin", "commande": op.temoin, "duree_ms": 0}
    debut = time.monotonic()
    detail = op.faire() if op.faire else None
    duree = round((time.monotonic() - debut) * 1000)
    statut = "verifie" if op.prealable else "fait"
    return {
        **ligne,
        "statut": statut,
        "duree_ms": duree,
        **({"detail": detail} if detail else {}),
    }


def jouer(
    ctx: Contexte, ops: list[Operation]
) -> tuple[list[dict[str, Any]], str | None]:
    """Joue les opérations dans l'ordre ; s'arrête au premier échec. (journal, échec ou None)."""
    faites: list[dict[str, Any]] = []
    for op in ops:
        try:
            ligne = _jouer_une(ctx, op)
        except Exception as e:  # toute panne arrête la relève et se dit
            ligne = {"action": ctx.action, "etape": op.etape, "point": op.point,
                     "titre": op.titre, "statut": "echec", "detail": str(e)}  # fmt: skip
            ctx.dossier.journaliser(ligne)
            faites.append(ligne)
            return faites, f"étape {op.etape}, {op.point} : {e}"
        ctx.dossier.journaliser(ligne)
        faites.append(ligne)
    return faites, None


def verifier_prealables(ops: list[Operation]) -> list[str]:
    manques = []
    for op in ops:
        if op.prealable and op.faire:
            try:
                op.faire()
            except Echec as e:
                manques.append(str(e))
    return manques


def lignes_plan(ops: list[Operation]) -> list[str]:
    lignes, etape = [], None
    for op in ops:
        if op.etape != etape:
            etape = op.etape
            lignes.append(f"Étape {etape}")
        marque = (
            "témoin"
            if op.temoin is not None
            else ("vérifié" if op.prealable else "à blanc")
        )
        lignes.append(f"  [{marque}] {op.titre}")
    return lignes


def lignes_journal(faites: list[dict[str, Any]]) -> list[str]:
    lignes, durees = [], {}
    for x in faites:
        if x["statut"] == "temoin":
            lignes.append(f"  [témoin] {x['commande']} : écrite, non jouée")
            continue
        duree = f" {x['duree_ms']} ms" if "duree_ms" in x else ""
        detail = f" ({x['detail']})" if x.get("detail") else ""
        lignes.append(f"  [{x['statut']}{duree}] {x['titre']}{detail}")
        durees[x["etape"]] = durees.get(x["etape"], 0) + x.get("duree_ms", 0)
    if durees:
        lignes.append(
            "Durées : "
            + " ; ".join(f"étape {e} : {d} ms" for e, d in sorted(durees.items()))
        )
    return lignes
