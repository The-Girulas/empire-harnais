"""Les gestes de la création, rendus à blanc : les refus (code 1) et le garde (C8-13).

Faits de Hermes v0.22.5 (code installé, `~/.hermes/hermes-agent`) :
- `-p <nom>` sur un profil absent rend 1 (hermes_cli/main.py:631-648) : `profile create` part
  donc sous `-p default`, et tous les autres gestes sous `-p <profil créé>` ;
- `config set` d'une clé sans point peut écrire dans le `.env` (hermes_cli/config.py:871-881) ;
- une clé dont la dernière partie a la forme d'un secret : `_SECRET_CONFIG_KEYS` et
  `_SECRET_CONFIG_KEY_SUFFIXES` (hermes_cli/config.py:2952-2958) ;
- `cron create <horaire> [<prompt>]` : deux positionnels, que l'argparse de Hermes lirait comme
  une option s'ils commençaient par un tiret (hermes_cli/subcommands/cron.py:23-27).
"""

from __future__ import annotations

import copy
import os
import re
import shlex
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.creation import pose
from empire_harnais.creation.fiche import Fiche, Refus, nom_de_secret, valeurs_secretes
from empire_harnais.garde import zones
from empire_harnais.garde.hermes_argv import actions_hermes
from empire_harnais.garde.profil_hermes import NOM_PROFIL
from empire_harnais.garde.reglages import Reglages
from empire_harnais.garde.reglages import construire as construire_garde
from empire_harnais.garde.regles import Action, verifier
from empire_harnais.organisation import Refus as RefusOrganisation
from empire_harnais.organisation import recruter
from empire_harnais.organisation import reglages as reglages_organisation

LISTE_FERMEE = ("SOUL.md", "memories/MEMORY.md", "memories/USER.md")
DOSSIERS_SECRETS = frozenset({"secrets", "mcp-tokens", "vault"})
PREFIXES_REFUSES = frozenset({"platforms", "plugins", "memory", "mcp_servers", "gateway"})  # fmt: skip
CLES_SECRETES = frozenset({
    "api_key", "apikey", "key", "token", "access_token", "refresh_token", "id_token",
    "secret", "client_secret", "password", "passwd", "authorization", "private_key",
    "bearer", "jwt",
})  # fmt: skip
SUFFIXES_SECRETS = ("_api_key", "_token", "_secret", "_password", "_key", "_access_key")
CLE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]*(\.[A-Za-z0-9_][A-Za-z0-9_-]*)+$")
NOMBRE = re.compile(r"^-\d+(\.\d+)?$")
DESCRIPTION_CLONE = "Clone d'essai, sans jeton ni routine active."
TITRE_K28 = "le dossier du profil créé existe, aucun profiles/<autre>/profiles (K28)"


@dataclass(frozen=True)
class Plan:
    profil: str
    racine: Path
    foyer: Path
    gestes: tuple[dict[str, Any], ...]


def titre(geste: dict[str, Any]) -> str:
    """Le geste en clair : `hermes -p …`, la copie, ou la vérification."""
    if geste["genre"] == "hermes":
        return "hermes " + shlex.join(geste["argv"])
    if geste["genre"] == "copie":
        return f"copie {geste['source']} vers {geste['cible']}"
    if geste["genre"] == pose.GENRE:
        return pose.titre(geste)
    return f"vérification : {geste['titre']}"


def egares(racine: Path) -> list[str]:
    """K28 : les `<racine>/profiles/<autre>/profiles`, par `lstat` seul."""
    profils = racine / "profiles"
    try:
        noms = sorted(os.listdir(profils))
    except OSError:
        return []
    return [str(profils / n / "profiles") for n in noms if os.path.lexists(profils / n / "profiles")]  # fmt: skip


def _deguisee(texte: str) -> bool:
    """Un texte que l'argparse de Hermes lirait comme une option, et non comme une valeur."""
    return texte.startswith("-") and not NOMBRE.match(texte)


def texte_valeur(v: Any) -> str:
    """C8-8 : un scalaire en texte, une liste ou une table en YAML d'une ligne."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (list, dict)):
        return yaml.safe_dump(v, default_flow_style=True, width=10**9, allow_unicode=True).strip()  # fmt: skip
    return str(v)


def _cle_refusee(cle: str) -> str:
    if "." not in cle:
        return "une clé sans point peut aller au .env (hermes_cli/config.py:871-881)"
    if not CLE.match(cle):
        return "une clé mal formée"
    if cle.split(".", 1)[0].lower() == "terminal":
        return (
            "le terminal se pose par generaux.<profil>.terminal d'empire.yaml, dans "
            "config.yaml, jamais par config set, que Hermes recopie dans le .env "
            "(hermes_cli/config.py:3510-3513)"
        )
    if cle.split(".", 1)[0].lower() in PREFIXES_REFUSES:
        return "une section refusée (platforms, plugins, memory, mcp_servers, gateway)"
    feuille = cle.rsplit(".", 1)[-1].lower().replace("-", "_")
    if feuille in CLES_SECRETES or feuille.endswith(SUFFIXES_SECRETS):
        return "une clé à forme de secret (hermes_cli/config.py:2952-2958)"
    return ""


def _refus_reglages(reglages: dict[str, Any]) -> list[str]:
    refus = []
    for cle, valeur in reglages.items():
        motif = _cle_refusee(cle)
        texte = texte_valeur(valeur)
        if not motif and isinstance(valeur, (list, dict)) and "\n" in texte:
            motif = "une liste ou une table qui ne tient pas sur une ligne de YAML"
        elif not motif and _deguisee(texte):
            motif = "une valeur qui commence par un tiret"
        if motif:
            refus.append(f"réglage {cle} : {motif}")
    return refus


def _refus_routines(routines: tuple[dict[str, Any], ...]) -> list[str]:
    refus = []
    for r in routines:
        if r.get("livraison", "local") != "local":
            refus.append(f"routine {r['nom']} : seule la livraison locale est permise")
        textes = [r["nom"], r["horaire"], r.get("prompt", ""), *r.get("skills", [])]
        if any(_deguisee(t) for t in textes):
            refus.append(f"routine {r['nom']} : un texte qui commence par un tiret")
    return refus


def _refus_nom(nom: str, garde: Reglages, racine: Path) -> list[str]:
    # fullmatch : sous `match`, le `$` du motif admet un saut de ligne final (« forge\n »), que
    # Hermes ramène à « forge » (hermes_cli/profiles.py:382).
    if not NOM_PROFIL.fullmatch(nom):
        return [f"{nom} : un nom hors de ^[a-z0-9][a-z0-9_-]{{0,63}}$"]
    if nom == "default":
        return ["default : le profil par défaut ne se crée pas"]
    if zones.est_en_service(nom, garde):
        return [f"{nom} : un profil en service (garde.profils_en_service)"]
    if os.path.lexists(racine / "profiles" / nom):
        return [f"{nom} : le dossier du profil existe déjà"]
    return []


def _parcourir(base: Path, rel: str, sortie: list[str], refus: list[str]) -> None:
    """C8-7 : les fichiers à copier sous `base/rel`, par `lstat` seul, sans rien ouvrir."""
    chemin = base / rel
    try:
        st = os.lstat(chemin)
    except OSError:
        refus.append(f"{rel} : absent de la source, ou illisible")
        return
    nom = chemin.name.lower()
    if stat.S_ISLNK(st.st_mode):
        refus.append(f"{rel} : un lien symbolique")
    elif stat.S_ISDIR(st.st_mode):
        if nom == ".git" or nom in DOSSIERS_SECRETS:
            refus.append(
                f"{rel} : un dossier refusé (.git, secrets, mcp-tokens, vault)"
            )
        elif nom != "__pycache__":
            for enfant in sorted(os.listdir(chemin)):
                _parcourir(base, f"{rel}/{enfant}", sortie, refus)
    elif not stat.S_ISREG(st.st_mode):
        refus.append(f"{rel} : ni un fichier ordinaire ni un dossier")
    elif nom_de_secret(nom) or nom == ".git":
        refus.append(f"{rel} : un nom de secret, ou un .git")
    elif not nom.endswith(".pyc") and rel not in sortie:
        sortie.append(rel)


def _entree_recrue(entree: str, refus: list[str]) -> str | None:
    """C8-7 : une entrée de `fichiers`, relative à la source, dans la liste permise."""
    nom = entree.rstrip("/")
    if os.path.isabs(entree):
        refus.append(f"{nom} : un chemin absolu")
        return None
    parties = [p for p in Path(entree).parts if p not in ("", ".")]
    if ".." in parties:
        refus.append(f"{nom} : sort de la source")
        return None
    rel = "/".join(parties)
    if rel in LISTE_FERMEE or parties[:1] == ["skills"]:
        return rel
    refus.append(f"{nom} : hors de la liste permise (SOUL.md, memories/MEMORY.md, memories/USER.md, skills/)")  # fmt: skip
    return None


def _pieces(fiche: Fiche, garde: Reglages, refus: list[str]) -> tuple[Path, list[str]]:
    """La source et ses entrées : le profil source d'un clone, ou la source d'une recrue."""
    if fiche.clone_de is not None:
        base = Path(zones.dossier_profil(fiche.clone_de, garde))
        return base, [e for e in (*LISTE_FERMEE, "skills") if os.path.lexists(base / e)]
    if fiche.source is None:
        return Path(), []
    base = Path(os.path.expanduser(fiche.source))
    base = Path(os.path.realpath(fiche.chemin.parent / base))
    entrees = [_entree_recrue(e, refus) for e in fiche.fichiers]
    return base, [e for e in entrees if e is not None]


def _lien_en_chemin(base: Path, rel: str) -> str | None:
    """C8-7 : le premier élément de `rel` au-dessus du dernier qui est un lien symbolique, par
    `lstat` seul ; `_parcourir` juge le dernier et tout ce qui est dessous. La racine de la
    source peut être atteinte par un lien : seul l'intérieur compte."""
    parties = rel.split("/")
    for i in range(1, len(parties)):
        haut = "/".join(parties[:i])
        try:
            if stat.S_ISLNK(os.lstat(base / haut).st_mode):
                return haut
        except OSError:
            return None  # absent : `_parcourir` le dit
    return None


def _fichiers(base: Path, entrees: list[str], refus: list[str]) -> list[str]:
    """Les fichiers à copier ; une pièce de la liste fermée est un fichier, jamais un arbre."""
    sortie: list[str] = []
    for e in entrees:
        lien = _lien_en_chemin(base, e)
        if lien is not None:
            refus.append(f"{lien} : un lien symbolique, sur le chemin de {e}")
            continue
        if e in LISTE_FERMEE and os.path.isdir(base / e):
            refus.append(f"{e} : un dossier, et non un fichier")
            continue
        _parcourir(base, e, sortie, refus)
    return sortie


def _nom_et_source(
    fiche: Fiche, garde: Reglages, reglages: dict
) -> tuple[str, list[str]]:
    if fiche.clone_de is None:
        return fiche.profil or "", []
    source = fiche.clone_de
    if not NOM_PROFIL.fullmatch(source):
        return "", [f"{source} : un nom de source hors de ^[a-z0-9][a-z0-9_-]{{0,63}}$"]
    if not os.path.isdir(zones.dossier_profil(source, garde)):
        return "", [f"{source} : le profil source n'existe pas"]
    suffixe = config.valeur(reglages, "profils.suffixe_essai", config.du_socle("profils.suffixe_essai"))  # fmt: skip
    return f"{source}{suffixe}", []


def _gestes(
    fiche: Fiche, nom: str, base: Path, foyer: Path, fichiers: list[str],
    reglages_poses: dict[str, Any], geste_pose: dict[str, Any] | None,
) -> list[dict]:  # fmt: skip
    """Les gestes dans l'ordre : création, vérification, réglages coupés, copies, `config set`,
    la pose dans `config.yaml` (pose.py, après le dernier `config set`), routines, statut."""
    description = (fiche.description or "").strip() or DESCRIPTION_CLONE
    g: list[dict[str, Any]] = [
        {"genre": "hermes", "argv": ["-p", "default", "profile", "create", nom, "--no-alias",
                                     "--no-skills", "--description", description]},
        {"genre": "verification", "titre": TITRE_K28},
        {"genre": "hermes", "argv": ["-p", nom, "config", "path"]},
        {"genre": "hermes", "argv": ["-p", nom, "memory", "off"]},
        {"genre": "hermes", "argv": ["-p", nom, "curator", "pause"]},
    ]  # fmt: skip
    g += [{"genre": "copie", "source": str(base / r), "cible": str(foyer / r)} for r in fichiers]  # fmt: skip
    for cle, valeur in reglages_poses.items():
        g.append({"genre": "hermes", "argv": ["-p", nom, "config", "set", cle, texte_valeur(valeur)]})  # fmt: skip
    if geste_pose is not None:
        g.append(geste_pose)
    for r in fiche.routines:
        argv = ["-p", nom, "cron", "create", r["horaire"]]
        argv += [r["prompt"]] if r.get("prompt") else []
        argv += ["--name", r["nom"], "--deliver", "local"]
        for s in r.get("skills", []):
            argv += ["--skill", s]
        g.append({"genre": "hermes", "argv": [*argv, "--paused"]})
    g.append({"genre": "hermes", "argv": ["-p", nom, "status"]})
    return g


def _juger(gestes: list[dict[str, Any]], garde: Reglages) -> list[str]:
    """C8-13 : chaque écriture des gestes jugée par le garde, tout ou rien."""
    actions: list[Action] = []
    for geste in gestes:
        if geste["genre"] == "hermes":
            actions += actions_hermes(geste["argv"], garde, garde.racine_hermes)
        elif geste["genre"] == "copie":
            actions.append(Action("ecriture", chemin=geste["cible"], detail="empire creation creer : copie"))  # fmt: skip
        elif geste["genre"] == pose.GENRE:
            actions.append(Action("ecriture", chemin=geste["cible"], detail="empire creation creer : pose"))  # fmt: skip
    verdict = verifier(actions, garde)
    return [] if verdict.accepte else list(dict.fromkeys(f"garde : {m}" for m in verdict.lignes()))  # fmt: skip


def _refus_recrutement(nom: str, reglages: dict[str, Any]) -> list[str]:
    """V2-7 : `organisation.recruter` juge une recrue avant tout geste, sans elle. Sa table
    `generaux.<profil>` et `profils.controleur`, s'il la nomme, ne la rendent pas doublon : ils
    sont posés avant la création (l'existence sur disque reste jugée par K28)."""
    sans = copy.deepcopy(reglages)
    generaux = sans.get("generaux")
    chef = None
    if isinstance(generaux, dict):
        posee = generaux.pop(nom, None)
        chef = reglages_organisation.nom(
            posee.get("chef") if isinstance(posee, dict) else None
        )
    profils = sans.get("profils")
    if isinstance(profils, dict) and reglages_organisation.nom(profils.get("controleur")) == nom:  # fmt: skip
        profils.pop("controleur")
    try:
        return recruter(sans, nom, chef)
    except RefusOrganisation as e:
        return [str(e)]


def construire(fiche: Fiche, reglages: dict[str, Any], motifs: list[re.Pattern[str]]) -> Plan:  # fmt: skip
    """Le plan de la création, ou `Refus` : rien n'est lancé ni écrit ici."""
    secrets = valeurs_secretes(fiche, motifs)
    if secrets:
        raise Refus(secrets)
    garde = construire_garde(reglages)
    racine = Path(garde.racine_hermes)
    refus = _refus_reglages(fiche.reglages) + _refus_routines(fiche.routines)
    if _deguisee((fiche.description or "").strip()):
        refus.append("description : un texte qui commence par un tiret")
    refus += [f"{e} : présent avant la création (K28)" for e in egares(racine)]
    nom, refus_source = _nom_et_source(fiche, garde, reglages)
    if refus_source:
        raise Refus(refus + refus_source)
    refus += _refus_nom(nom, garde, racine)
    if fiche.clone_de is None:  # un clone d'essai n'est pas un recrutement
        refus += _refus_recrutement(nom, reglages)
    base, entrees = _pieces(fiche, garde, refus)
    fichiers = _fichiers(base, entrees, refus)
    # Arbitrages 3, 7 et 19 : le général dont la table se lit (la recrue, ou la source du clone).
    general = fiche.clone_de or nom
    refus += pose.refus(reglages, nom, general, fiche.reglages)
    if refus:
        raise Refus(refus)
    foyer = racine / "profiles" / nom
    reglages_poses = pose.reglages_avec_tours(fiche.reglages, reglages, general)
    geste_pose = pose.geste(reglages, nom, general, foyer)
    gestes = _gestes(fiche, nom, base, foyer, fichiers, reglages_poses, geste_pose)
    refus = _juger(gestes, garde)
    if refus:
        raise Refus(refus)
    return Plan(nom, racine, foyer, tuple(gestes))
