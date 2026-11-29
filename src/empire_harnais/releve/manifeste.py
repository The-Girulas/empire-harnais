"""Le manifeste de la mise à jour, `profils/<nom>/releve.yaml` (la spécification J1 § 2, étape 3).

    profil: poste
    conditions:                     # étape 1 : les preuves, relatives à la source
      examen_entree: preuves/examen.md
      demonstration: preuves/demo.md
    fichiers: [SOUL.md, skills/empire/fiche-arme/]   # copiés de la source vers le profil
    reglages: {agent.max_turns: 60}                   # hermes -p <profil> config set
    description: "..."                                # hermes profile describe --text
    routines:                                         # une décision par routine existante
      - {id: 6156068dda27, decision: garder}
      - {id: b4f78a926cf9, decision: modifier, changements: {schedule: "0 10 * * *"}}
      - {id: ea702746ff47, decision: pause}
      - {decision: ajouter, nom: x, schedule: "every 2h", prompt: "...", reprendre: true}
    memoire: {retraits: []}         # gestes du pilote, avec l'accord du Monarque (EX-294)
    rebranchements: []              # scripts et tableaux de bord qui visent le profil

Un dossier de `fichiers` finit par « / » : ses fichiers sont posés un à un, ceux du profil
qui n'y sont pas restent (comme la fusion par entrée d'une distribution de profil).

Les clés de J2 (A7), facultatives : un manifeste sans elles reste valide.

    releve_sha256: <64 hex>         # SHA-256 du relevé neuf dont le manifeste est tiré (A7-2)
    description_fichier: description.md   # la description, lue dans ce fichier de la source
    routines_dossiers: [routines/amadeus/]  # un fichier *.yaml par entrée « ajouter »
    outils_par_plateforme: {retirer: [freelance], ajouter: [kanban], sauf: [telegram]}
    gestes: ["..."]                 # gestes du pilote propres à la mise à jour, sans valeur
    conditions: {releve_a_blanc: preuves/journal-essai.jsonl}   # A7-8 (b)
    routines: [{id: a0c744c3f4c9, decision: supprimer}]         # hermes cron remove

Une entrée « ajouter » et les `changements` d'un « modifier » admettent `interpreter` (B1, M8-1),
qui donne `--interpreter` à `cron create` et à `cron edit`.

`command_allowlist` est la seule clé sans point admise dans `reglages` (A7-6 (d)).

Refusés aussi (vague 2 bis, B3b) : un réglage à forme de secret dont la valeur n'est pas une
référence ${VAR} (secrets_reglages.py, règle de Hermes), la valeur jugée telle que Hermes l'écrirait
(une chaîne de forme structurée ouverte en table, secrets_reglages.ouvrir) ; une chaîne de forme
structurée illisible ; une clé qui porte un blanc ou un caractère de contrôle ; tout lien
symbolique de la source (source.py), qui n'est jamais lu. Aucun motif ne recopie une valeur ni un
contenu.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import chemins
from empire_harnais.releve import secrets_reglages, secrets_unis
from empire_harnais.releve.empreinte import dans_les_suivis, est_secret
from empire_harnais.releve.source import (
    LienRefuse,
    empreinte_source,
    liens,
    lire,
    parcourir,
)

CLES = {"profil", "conditions", "fichiers", "reglages", "description", "routines", "memoire",
        "rebranchements", "releve_sha256", "description_fichier", "routines_dossiers",
        "outils_par_plateforme", "gestes"}  # fmt: skip
CONDITIONS = ("examen_entree", "demonstration")
# La preuve d'une relève à blanc défaite et chronométrée sur le profil d'essai (A7-8 (b)).
CONDITION_A_BLANC = "releve_a_blanc"
DECISIONS = ("garder", "modifier", "pause", "supprimer", "ajouter")
OUTILS_PAR_PLATEFORME = ("retirer", "ajouter", "sauf")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")

# Options de `hermes cron edit` (hermes_cli/subcommands/cron.py:95-155). `interpreter` (M8-1) :
# le Python d'un script `.py` (cron.py:151-153), jugé par Hermes au passage seulement
# (cron/scheduler_script.py:369-397).
OPTIONS_EDIT = {
    "schedule": "--schedule", "prompt": "--prompt", "name": "--name", "deliver": "--deliver",
    "failure_deliver": "--failure-deliver", "repeat": "--repeat", "skills": "--skill",
    "script": "--script", "workdir": "--workdir", "model": "--model",
    "provider": "--provider", "reasoning_effort": "--reasoning-effort", "no_agent": None,
    "interpreter": "--interpreter",
}  # fmt: skip
# Options de `hermes cron create` (hermes_cli/subcommands/cron.py:23-93), hors schedule et prompt ;
# `interpreter` (M8-1) : cron.py:80-83.
OPTIONS_AJOUT = {
    "nom": "--name", "deliver": "--deliver", "failure_deliver": "--failure-deliver",
    "repeat": "--repeat", "skills": "--skill", "script": "--script", "workdir": "--workdir",
    "model": "--model", "provider": "--provider", "reasoning_effort": "--reasoning-effort",
    "no_agent": None, "interpreter": "--interpreter",
}  # fmt: skip
_CHAMPS_AJOUT = set(OPTIONS_AJOUT) | {"decision", "schedule", "prompt", "reprendre"}

# Ce que `fichiers` ne pose jamais : chaque chose a sa voie (motif, voie).
_RESERVES = (
    ("memories", "la mémoire est gardée (EX-294) : un retrait est un geste du pilote"),
    ("cron", "les routines passent par leurs décisions (routines:)"),
    ("config.yaml", "les réglages passent par hermes config set (reglages:)"),
    ("profile.yaml", "la description passe par hermes profile describe (description:)"),
)
_CLE_REGLAGE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_-]+)*$")


class ManifesteInvalide(ValueError):
    def __init__(self, lignes: list[str]):
        self.lignes = list(lignes)
        super().__init__("\n".join(self.lignes))


@dataclass(frozen=True)
class Decision:
    decision: str
    id: str | None = None
    changements: dict[str, Any] = field(default_factory=dict)
    ajout: dict[str, Any] = field(default_factory=dict)
    reprendre: bool = False

    @classmethod
    def depuis(cls, brut: object, supprimer: bool = False) -> Decision:
        """Lève ValueError, motif en clair, sur une décision mal formée. `supprimer` : la décision
        du même nom est admise (un manifeste tiré d'un relevé du jour, A7-2 et A7-5)."""
        if not isinstance(brut, dict):
            raise ValueError("une décision est une table")
        d = brut.get("decision")
        admises = (
            DECISIONS if supprimer else tuple(x for x in DECISIONS if x != "supprimer")
        )
        if d == "supprimer" and not supprimer:
            raise ValueError(
                "decision 'supprimer' : admise seulement dans un manifeste tiré d'un relevé "
                "(releve_sha256, A7-2), qui identifie la routine le jour même"
            )
        if d not in admises:
            raise ValueError(f"decision {d!r} inconnue, attendu {', '.join(admises)}")
        if d == "ajouter":
            return cls._ajout(brut)
        if not brut.get("id"):
            raise ValueError(f"decision {d} : id de la routine manquant")
        inconnues = set(brut) - {"decision", "id", "changements"}
        if inconnues:
            raise ValueError(
                f"clés inconnues : {', '.join(sorted(map(str, inconnues)))}"
            )
        changements = brut.get("changements") or {}
        if d == "modifier":
            if not isinstance(changements, dict) or not changements:
                raise ValueError("decision modifier : changements manquants")
            hors = set(changements) - set(OPTIONS_EDIT)
            if hors:
                raise ValueError(
                    f"changements inconnus de hermes cron edit : {', '.join(sorted(hors))}"
                )
        elif changements:
            raise ValueError(f"decision {d} : changements sans objet")
        return cls(d, str(brut["id"]), dict(changements))

    @classmethod
    def _ajout(cls, brut: dict) -> Decision:
        hors = set(brut) - _CHAMPS_AJOUT
        if hors:
            raise ValueError(
                f"clés inconnues de hermes cron create : {', '.join(sorted(map(str, hors)))}"
            )
        for requis in ("nom", "schedule"):
            if not brut.get(requis):
                raise ValueError(f"decision ajouter : {requis} manquant")
        if not (brut.get("prompt") or brut.get("script")):
            raise ValueError("decision ajouter : prompt ou script manquant")
        ajout = {k: v for k, v in brut.items() if k not in ("decision", "reprendre")}
        return cls("ajouter", None, {}, ajout, bool(brut.get("reprendre", False)))


@dataclass(frozen=True)
class Manifeste:
    profil: str
    conditions: dict[str, Path]
    fichiers: tuple[str, ...]
    reglages: dict[str, Any]
    description: str | None
    routines: tuple[Decision, ...]
    retraits: tuple[str, ...]
    rebranchements: tuple[str, ...]
    source: Path
    empreinte_source: str
    releve_sha256: str | None = None
    outils_par_plateforme: dict[str, tuple[str, ...]] = field(default_factory=dict)
    gestes: tuple[str, ...] = ()


def _secrets_dedans(source: Path, nette: str, secrets: tuple[str, ...]) -> list[str]:
    """Les secrets d'un dossier de `fichiers`, posé fichier par fichier dans le profil (par leur
    nom seulement ; un lien n'est pas suivi, il est refusé à part)."""
    base = source / nette
    if base.is_symlink() or not base.is_dir():
        return []
    return [r for r in parcourir(base, source)[0] if est_secret(r, secrets)]


def _reserve(nette: str, destination: Path | None) -> str | None:
    """La voie d'un chemin réservé que `nette` désigne dans le profil, ou None. Il se juge
    sur le volume réel du profil (V2) : sur le Mac, CONFIG.YAML est config.yaml. Sans
    profil connu, la règle est inconnue et le doute refuse."""
    for motif, voie in _RESERVES:
        if destination is None:
            if dans_les_suivis(nette, (motif,), chemins.INCONNUE):
                return voie
        elif chemins.sous(destination / nette, destination / motif, si_doute=True):
            return voie
    return None


def _relatif(rel: Any) -> str | None:
    """Le motif de refus d'un chemin qui doit être relatif à la source, ou None."""
    texte = str(rel)
    parties = Path(texte.rstrip("/")).parts
    if not texte.strip() or texte.startswith(("/", "~")) or ".." in parties:
        return "hors de la source et du profil (chemin relatif attendu)"
    return None


def _fichier(
    rel: Any, source: Path, secrets: tuple[str, ...], destination: Path | None = None
) -> str | None:
    """Le motif de refus d'une entrée de `fichiers`, ou None."""
    if motif := _relatif(rel):
        return motif
    nette = "/".join(Path(str(rel).rstrip("/")).parts)
    if est_secret(nette, secrets):
        return "un secret ne passe jamais par la relève"
    if voie := _reserve(nette, destination):
        return voie
    if not (source / nette).is_symlink() and not (source / nette).exists():
        return f"introuvable dans la source ({source / nette})"
    if dedans := _secrets_dedans(source, nette, secrets):
        return f"un secret ne passe jamais par la relève ({', '.join(dedans)})"
    return None


# Une clé sans point, Hermes la range selon sa forme, en toute casse : au .env si elle a la forme
# d'un identifiant (*_API_KEY, *_TOKEN, *_SECRET, TERMINAL_SSH*, _ENV_CONFIG_KEYS ;
# hermes_cli/config.py:858-881, 3416-3424), au .env aussi si elle a la forme d'une variable ou
# porte un nom enregistré (discord_home_channel ; hermes_cli/config_env_routing.py:36-41 et
# config.py:3429-3436), sinon à la racine de config.yaml. Le point de retour ne suit pas le .env :
# le retour arrière ne le restaurerait pas. La relève n'admet donc que les clés a.b, et une seule
# clé sans point, relue dans le code installé.
_SANS_POINT = (
    "clé sans point : selon sa forme, Hermes l'écrirait dans le .env (hermes_cli/config.py:871-881, "
    "3416-3424 ; hermes_cli/config_env_routing.py:36-41), que le retour arrière ne restaure pas ; "
    "seules les clés a.b sont admises, et command_allowlist"
)
# A7-6 (d) : command_allowlist est au premier niveau de DEFAULT_CONFIG
# (hermes_cli/config_defaults.py:1717), absente de _ENV_CONFIG_KEYS, sans la forme d'un
# identifiant (config.py:858-881) ni d'une variable (config_env_routing.py:25, 36-41), et aucun
# fichier de hermes_cli/ ne nomme COMMAND_ALLOWLIST : Hermes la range à la racine de config.yaml.
# test_j2_cles_hermes.py relit ces faits dans le code installé.
SANS_POINT_ADMISES = frozenset({"command_allowlist"})


def _reglage(cle: Any) -> str | None:
    texte = str(cle)
    if "." not in texte and texte not in SANS_POINT_ADMISES:
        return _SANS_POINT
    if texte.startswith("terminal."):
        return (
            "Hermes le recopierait dans le .env (hermes_cli/config.py:3510-3513) ; le terminal "
            "d'un général se pose par generaux.<profil>.terminal dans empire.yaml, que la relève "
            "écrit elle-même dans config.yaml"
        )
    # fullmatch : `re.match(...$)` accepte un « \n » final, et la feuille « api_key\n » échappait
    # à la règle des secrets (reprise de B3b).
    if not _CLE_REGLAGE.fullmatch(texte):
        return "clé illisible (forme a.b.c, en minuscules, attendue)"
    return None


def _nom_de_cle(cle: Any) -> str:
    """La clé telle qu'un motif la nomme : entre guillemets, échappée, si elle porte un blanc ou
    un caractère de contrôle (une ligne de motif reste une ligne)."""
    texte = str(cle)
    return texte if secrets_reglages.cle_lisible(texte) else repr(texte)


def _reglages(
    brut: dict, erreurs: list[str], regles: secrets_unis.Regles
) -> dict[str, Any]:
    """Les réglages du manifeste ; un motif par clé refusée, jamais la valeur (manque 1 de B3).
    La valeur est jugée ouverte, comme Hermes l'écrirait : une chaîne de forme structurée devient
    la table qu'il en tire (hermes_cli/config.py:3158-3176, 3226-3241). Hermes, lui, reçoit la
    valeur telle qu'écrite au manifeste. Deux règles unies jugent un secret en clair : celle de
    Hermes et le relevé des secrets du dépôt (A7-7 (b), secrets_unis.py)."""
    reglages = brut.get("reglages") or {}
    if not isinstance(reglages, dict):
        erreurs.append("reglages : une table est attendue")
        return {}
    for cle, valeur in reglages.items():
        if motif := _reglage(cle):
            erreurs.append(f"reglages : {_nom_de_cle(cle)} : {motif}")
            continue
        erreurs += [
            f"reglages : {chemin} : {secrets_reglages.MOTIF_ILLISIBLE}"
            for chemin in secrets_reglages.illisibles(str(cle), valeur)
        ]
        de_hermes = secrets_reglages.secrets_en_clair(str(cle), valeur)
        erreurs += [
            f"reglages : {chemin} : {secrets_reglages.MOTIF}" for chemin in de_hermes
        ]
        erreurs += [
            f"reglages : {chemin} : {secrets_unis.MOTIF_DEPOT}"
            for chemin in secrets_unis.refus_du_depot(str(cle), valeur, regles)
            if chemin not in de_hermes
        ]
    return dict(reglages)


def _liens(source: Path) -> list[str]:
    """Un motif par lien de la source (manque 3 de B3) : ni suivi, ni lu, ni posé."""
    return [
        f"source : {rel} : lien symbolique {'qui sort de la source' if sort else 'dans la source'}"
        " ; la relève ne suit aucun lien, poser le fichier lui-même"
        for rel, sort in liens(source)
    ]


def _lire_yaml(source: Path) -> Any:
    """Le manifeste, lu sans suivre de lien ; une erreur YAML ne garde que sa ligne (PyYAML
    recopie la ligne fautive, qui pourrait porter une valeur)."""
    if (source / "releve.yaml").is_symlink():
        raise ManifesteInvalide(
            [
                "releve.yaml : lien symbolique, jamais suivi ni lu ; poser le manifeste lui-même"
            ]
        )
    try:
        return yaml.safe_load(lire(source, "releve.yaml")[0].decode("utf-8")) or {}
    except UnicodeDecodeError:
        raise ManifesteInvalide(["releve.yaml : illisible, UTF-8 attendu"]) from None
    except yaml.YAMLError as e:
        marque = getattr(e, "problem_mark", None)
        ligne = f", ligne {marque.line + 1}" if marque else ""
        raise ManifesteInvalide([f"releve.yaml : YAML illisible{ligne}"]) from None


def _liste(brut: dict, cle: str, erreurs: list[str]) -> list:
    valeur = brut.get(cle) or []
    if not isinstance(valeur, list):
        erreurs.append(f"{cle} : une liste est attendue")
        return []
    return valeur


def _preuve(source: Path, nom: str, valeur: Any, erreurs: list[str]) -> Path:
    chemin = (source / os.path.expanduser(str(valeur))).resolve()
    if not chemin.is_file():
        erreurs.append(f"conditions.{nom} : preuve introuvable ({chemin})")
    return chemin


def _conditions(
    brut: dict, source: Path, erreurs: list[str], exiger: bool = True
) -> dict[str, Path]:
    """Les preuves de l'étape 1. Sur le profil d'essai (`exiger` faux, A7-8 (a)), aucune n'est
    exigée : la relève à blanc est la preuve qu'on prépare."""
    if not exiger:
        return {}
    cond = brut.get("conditions")
    if not isinstance(cond, dict):
        erreurs.append("conditions : manquantes (examen_entree, demonstration)")
        return {}
    preuves: dict[str, Path] = {}
    for nom in CONDITIONS:
        if not cond.get(nom):
            erreurs.append(f"conditions.{nom} : preuve manquante")
            continue
        preuves[nom] = _preuve(source, nom, cond[nom], erreurs)
    if cond.get(CONDITION_A_BLANC):
        preuves[CONDITION_A_BLANC] = _preuve(
            source, CONDITION_A_BLANC, cond[CONDITION_A_BLANC], erreurs
        )
    return preuves


def _texte_de(source: Path, rel: str, cle: str, erreurs: list[str]) -> str | None:
    """Le texte d'un fichier de la source, lu sans suivre de lien ; un motif par manque."""
    if motif := _relatif(rel):
        erreurs.append(f"{cle} : {rel} : {motif}")
        return None
    try:
        return lire(source, str(rel))[0].decode("utf-8")
    except LienRefuse as e:
        erreurs.append(f"{cle} : {e}")
    except UnicodeDecodeError:
        erreurs.append(f"{cle} : {rel} : illisible, UTF-8 attendu")
    except OSError:
        erreurs.append(
            f"{cle} : {rel} : introuvable dans la source ({source / str(rel)})"
        )
    return None


def _description(brut: dict, source: Path, erreurs: list[str]) -> str | None:
    description, fichier = brut.get("description"), brut.get("description_fichier")
    if description is not None and not str(description).strip():
        erreurs.append("description : vide")
    if fichier is None:
        return str(description).strip() if description else None
    if description is not None:
        erreurs.append(
            "description_fichier : la description vient du manifeste ou d'un fichier, pas des deux"
        )
        return None
    texte = _texte_de(source, str(fichier), "description_fichier", erreurs)
    if texte is not None and not texte.strip():
        erreurs.append(f"description_fichier : {fichier} : vide")
    return texte.strip() if texte and texte.strip() else None


def _routines(brut: dict, erreurs: list[str], supprimer: bool) -> list[Decision]:
    decisions, vus = [], set()
    for i, r in enumerate(_liste(brut, "routines", erreurs)):
        try:
            d = Decision.depuis(r, supprimer)
        except ValueError as e:
            erreurs.append(f"routines[{i}] : {e}")
            continue
        if d.id and d.id in vus:
            erreurs.append(f"routines[{i}] : la routine {d.id} est décidée deux fois")
        vus.add(d.id)
        decisions.append(d)
    return decisions


def _entree(
    source: Path, rel: str, erreurs: list[str], supprimer: bool
) -> Decision | None:
    texte = _texte_de(source, rel, "routines_dossiers", erreurs)
    if texte is None:
        return None
    try:
        brut = yaml.safe_load(texte)
    except yaml.YAMLError:  # PyYAML recopie la ligne fautive : rien n'en sort
        erreurs.append(f"routines_dossiers : {rel} : YAML illisible")
        return None
    try:
        return Decision.depuis(brut, supprimer)
    except ValueError as e:
        erreurs.append(f"routines_dossiers : {rel} : {e}")
        return None


def _routines_dossiers(
    brut: dict,
    source: Path,
    erreurs: list[str],
    decisions: list[Decision],
    supprimer: bool,
) -> list[Decision]:
    """Les entrées des dossiers de routines (A7-3) : un fichier *.yaml par entrée, à la forme
    d'une entrée de `routines:`. Une entrée « ajouter » s'ajoute ; une décision sur une routine
    existante n'est admise que si `routines:` ne la décide pas autrement (une seule par routine)."""
    lues: list[Decision] = []
    par_id = {d.id: d for d in decisions if d.id}
    for rel in _liste(brut, "routines_dossiers", erreurs):
        if motif := _relatif(rel):
            erreurs.append(f"routines_dossiers : {rel} : {motif}")
            continue
        nette = "/".join(Path(str(rel).rstrip("/")).parts)
        dossier = source / nette
        if dossier.is_symlink() or not dossier.is_dir():
            erreurs.append(
                f"routines_dossiers : {rel} : introuvable dans la source ({dossier})"
            )
            continue
        for fichier in sorted(p.name for p in dossier.iterdir() if p.suffix == ".yaml"):
            d = _entree(source, f"{nette}/{fichier}", erreurs, supprimer)
            if d is None:
                continue
            deja = par_id.get(d.id) if d.id else None
            if deja is not None and deja != d:
                erreurs.append(
                    f"routines_dossiers : {nette}/{fichier} : la routine {d.id} y est décidée "
                    "autrement que dans routines: ; une seule décision par routine"
                )
            elif deja is None:
                if d.id:
                    par_id[d.id] = d
                lues.append(d)
    return lues


def _ajouts_doubles(decisions: list[Decision]) -> list[str]:
    noms = [d.ajout.get("nom") for d in decisions if d.decision == "ajouter"]
    return [
        f"routines : l'ajout {n} est décidé deux fois"
        for n in sorted({n for n in noms if noms.count(n) > 1})
    ]


def _outils(brut: dict, erreurs: list[str]) -> dict[str, tuple[str, ...]]:
    """`outils_par_plateforme` (A7-6 (b)) : la sélection de chaque plateforme du relevé, sauf
    celles de `sauf`, sans les ensembles de `retirer` et avec ceux d'`ajouter`."""
    valeur = brut.get("outils_par_plateforme")
    if valeur is None:
        return {}
    if not isinstance(valeur, dict):
        erreurs.append("outils_par_plateforme : une table est attendue")
        return {}
    hors = sorted(map(str, set(valeur) - set(OUTILS_PAR_PLATEFORME)))
    if hors:
        erreurs.append(f"outils_par_plateforme : clés inconnues : {', '.join(hors)}")
    sortie: dict[str, tuple[str, ...]] = {}
    for cle in OUTILS_PAR_PLATEFORME:
        noms = valeur.get(cle) or []
        if not isinstance(noms, list) or not all(
            isinstance(n, str) and n for n in noms
        ):
            erreurs.append(
                f"outils_par_plateforme.{cle} : une liste de noms est attendue"
            )
            continue
        sortie[cle] = tuple(noms)
    return sortie


def _gestes(brut: dict, erreurs: list[str]) -> tuple[str, ...]:
    gestes = _liste(brut, "gestes", erreurs)
    if not all(isinstance(g, str) and g.strip() for g in gestes):
        erreurs.append("gestes : une liste de textes est attendue")
        return ()
    return tuple(g.strip() for g in gestes)


def _sha(brut: dict, erreurs: list[str]) -> str | None:
    sha = brut.get("releve_sha256")
    if sha is None:
        return None
    if not _SHA256.fullmatch(str(sha)):
        erreurs.append(
            "releve_sha256 : 64 caractères hexadécimaux attendus (SHA-256 du relevé)"
        )
        return None
    return str(sha)


def lire_manifeste(
    source: str | os.PathLike,
    secrets: tuple[str, ...] | list[str],
    destination: str | os.PathLike | None = None,
    *,
    conditions: bool = True,
    regles: secrets_unis.Regles | None = None,
) -> Manifeste:
    """Lit et contrôle `<source>/releve.yaml` ; lève ManifesteInvalide avec un motif par manque.
    `destination` : le dossier du profil, dont le volume juge les chemins réservés (V2).
    `conditions` faux : aucune preuve d'étape 1 n'est exigée (le profil d'essai, A7-8).
    `regles` : la règle unie des secrets (secrets_unis.regles_depot)."""
    dest = Path(destination) if destination is not None else None
    source = Path(source).resolve()
    brut = _lire_yaml(source)
    if not isinstance(brut, dict):
        raise ManifesteInvalide(["releve.yaml : une table est attendue"])
    erreurs = [f"{c} : clé inconnue" for c in sorted(map(str, set(brut) - CLES))]
    erreurs += _liens(source)
    if not brut.get("profil"):
        erreurs.append("profil : manquant")
    preuves = _conditions(brut, source, erreurs, exiger=conditions)
    fichiers = _liste(brut, "fichiers", erreurs)
    for f in fichiers:
        if motif := _fichier(f, source, tuple(secrets), dest):
            erreurs.append(f"fichiers : {f} : {motif}")
    reglages = _reglages(brut, erreurs, regles or secrets_unis.regles_depot())
    description = _description(brut, source, erreurs)
    supprimer = brut.get("releve_sha256") is not None  # A7-5 : sur un relevé du jour
    decisions = _routines(brut, erreurs, supprimer)
    decisions += _routines_dossiers(brut, source, erreurs, decisions, supprimer)
    erreurs += _ajouts_doubles(decisions)
    outils, gestes, sha = (
        _outils(brut, erreurs),
        _gestes(brut, erreurs),
        _sha(brut, erreurs),
    )
    memoire = brut.get("memoire") or {}
    retraits = memoire.get("retraits") or [] if isinstance(memoire, dict) else []
    if erreurs:
        raise ManifesteInvalide(erreurs)
    return Manifeste(
        profil=str(brut["profil"]).strip().lower(), conditions=preuves,
        fichiers=tuple(str(f) for f in fichiers), reglages=reglages,
        description=description, routines=tuple(decisions), retraits=tuple(map(str, retraits)),
        rebranchements=tuple(map(str, _liste(brut, "rebranchements", []))),
        source=source, empreinte_source=empreinte_source(source),
        releve_sha256=sha, outils_par_plateforme=outils, gestes=gestes,
    )  # fmt: skip


def verifier_decisions(m: Manifeste, ids_existants: list[str]) -> list[str]:
    """Chaque routine existante a sa décision ; chaque décision vise une routine existante."""
    decides = [d.id for d in m.routines if d.id]
    manques = [
        f"routine {i} : aucune décision (garder, modifier, pause)"
        for i in ids_existants if i not in decides
    ]  # fmt: skip
    manques += [
        f"routine {i} : décision pour une routine absente du profil"
        for i in decides if i not in ids_existants
    ]  # fmt: skip
    return manques
