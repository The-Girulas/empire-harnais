"""Les montages des tests d'acceptation de l'Armurerie (paquet C3 de J3, R43 et R44).

Écrits par l'auteur neuf des tests, avant le code. Le soldat ne les récrit pas : la
spécification est `[source privée]`, critères C3-1 à C3-18.

Chaque arbre de Hermes est bâti dans un dossier temporaire. Rien n'est lu sur la machine, hors
la déclaration des modèles du module (C3-2). La commande se lance par `register(subparsers)` du
module, comme `empire armurerie ...` le fera après l'intégration (`src/empire_harnais/cli.py`).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

import yaml

DONNEES = Path(__file__).resolve().parent / "donnees"
J0 = DONNEES / "j0-extrait.md"
RACINE_DEPOT = Path(__file__).resolve().parents[2]
TYPES = ("skill", "outil", "mcp", "plugin", "script", "modele", "routine")
REGLE = ("utiliser", "chercher", "creer")


# ---------------------------------------------------------------- la commande


def module_cli() -> Any:
    """Le module de la commande ; l'importer ici fait échouer chaque test pour sa vraie cause."""
    return importlib.import_module("empire_harnais.armurerie.cli")


def analyseur() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    module_cli().register(sub)
    return parser


def lancer(*argv: str) -> int:
    """`empire armurerie <argv>` : le code de sortie."""
    args = analyseur().parse_args(["armurerie", *argv])
    return int(args.func(args) or 0)


def recenser(config: Path, sortie: Path, *extra: str) -> int:
    return lancer("recenser", "--config", str(config), "--sortie", str(sortie), *extra)


def lancer_json(capsys: Any, *argv: str) -> tuple[int, Any]:
    """La commande avec `--json` : le code et le seul document JSON de la sortie standard."""
    capsys.readouterr()
    code = lancer(*argv, "--json")
    return code, json.loads(capsys.readouterr().out)


def catalogue(sortie: Path) -> dict[str, Any]:
    return json.loads((sortie / "catalogue.json").read_text(encoding="utf-8"))


def ids(cat: dict[str, Any], type_: str | None = None) -> set[str]:
    return {a["id"] for a in cat["armes"] if type_ is None or a["type"] == type_}


def par_id(cat: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {a["id"]: a for a in cat["armes"]}


# ---------------------------------------------------------------- l'écriture des montages


def faux_secret() -> str:
    """Un faux secret, bâti à l'exécution : le harnais refuse toute liste blanche de gitleaks.
    Il répond au premier motif du socle (`sk-` suivi de douze signes au moins)."""
    return "sk-" + "".join(("A1b2", "C3d4", "E5f6", "G7h8", "J9k0"))


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def ecrire_yaml(chemin: Path, donnees: Any) -> Path:
    return ecrire(chemin, yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False))


def skill(
    profil: Path,
    categorie: str,
    dossier: str,
    nom: str | None = None,
    description: str = "Une skill d'essai.",
) -> Path:
    """`<profil>/skills/<categorie>/<dossier>/SKILL.md` ; sans `nom`, l'en-tête n'a pas de `name`."""
    entete: dict[str, Any] = {"description": description}
    if nom is not None:
        entete = {"name": nom, **entete}
    texte = "---\n" + yaml.safe_dump(entete, allow_unicode=True, sort_keys=False)
    texte += "---\n\n# " + dossier + "\n\nCorps de la skill.\n"
    return ecrire(profil / "skills" / categorie / dossier / "SKILL.md", texte)


def plugin(
    profil: Path,
    dossier: str,
    nom: str | None = None,
    outils: list[str] | None = None,
    description: str | None = None,
    manifeste: bool = True,
) -> Path:
    racine = profil / "plugins" / dossier
    racine.mkdir(parents=True, exist_ok=True)
    if manifeste:
        donnees: dict[str, Any] = {"name": nom or dossier, "version": "1.0.0"}
        if description is not None:
            donnees["description"] = description
        if outils:
            donnees["provides_tools"] = list(outils)
        ecrire_yaml(racine / "plugin.yaml", donnees)
    return racine


def routines(profil: Path, jobs: list[dict[str, Any]]) -> Path:
    return ecrire(profil / "cron" / "jobs.json", json.dumps({"jobs": jobs}, indent=2))


def script(profil: Path, relatif: str) -> Path:
    return ecrire(profil / "scripts" / relatif, "#!/bin/sh\necho essai\n")


# ---------------------------------------------------------------- l'arbre simple (C3-1 à C3-9)


def arbre_simple(base: Path, secret: str | None = None) -> Path:
    """Trois profils (default, juriste, poste) et un dossier sans `config.yaml`, qui n'est pas
    un profil. Avec `secret`, la valeur se loge où un catalogue naïf la recopierait."""
    hermes = base / "hermes"
    context7: dict[str, Any] = {
        "command": "npx",
        "args": ["-y", "@upstash/context7-mcp"],
    }
    adresse = "https://mcp.exemple.invalid/sse"
    if secret:
        context7["env"] = {"CONTEXT7_API_KEY": secret}
        context7["headers"] = {"Authorization": "Bearer " + secret}
        context7["args"] = ["-y", "@upstash/context7-mcp", "--cle", secret]
        adresse += "?cle=" + secret
    ecrire_yaml(
        hermes / "config.yaml",
        {
            "model": {"default": "modele-essai"},
            "toolsets": ["hermes-cli"],
            "platform_toolsets": {
                "telegram": ["hermes-telegram", "connections"],
                "cron": ["connections"],
            },
            "mcp_servers": {
                "context7": context7,
                "linear": {"url": adresse, "enabled": False},
            },
            "plugins": {"enabled": ["flux-empire"], "disabled": ["company"]},
        },
    )
    skill(hermes, "empire", "marechale", "marechale",
          description=("Clé de service " + secret) if secret else "La Maréchale.")  # fmt: skip
    skill(hermes, "freelance", "judge-fit", "judge-fit")
    skill(hermes, "divers", "sans-nom")
    skill(hermes, ".archive", "vieille", "vieille")
    skill(hermes, ".hub/quarantine", "suspecte", "suspecte")
    plugin(hermes, "flux-empire")
    plugin(hermes, "company", outils=["store"],
           description=("Jeton " + secret) if secret else "Le magasin.")  # fmt: skip
    plugin(hermes, "costtrack", manifeste=False)
    ecrire(hermes / "plugins" / "costtrack" / "dashboard" / "manifest.json", "{}\n")
    (hermes / "plugins" / ".cache").mkdir(parents=True)
    ecrire(hermes / "plugins" / ".install-metadata.json", "{}\n")
    script(hermes, "pulse.py")
    script(hermes, "orion/veilleur.sh")
    script(hermes, ".brouillon.sh")
    script(hermes, "__pycache__/pulse.cpython-314.pyc")
    routines(
        hermes,
        [
            {"id": "a1", "name": "empire-pulse", "enabled": True, "state": "scheduled"},
            {"id": "b2", "name": "reflow-solve", "enabled": False, "state": "paused",
             "paused_at": "2026-10-01T00:00:00Z"},
        ],
    )  # fmt: skip

    juriste = hermes / "profiles" / "juriste"
    ecrire_yaml(
        juriste / "config.yaml",
        {
            "mcp_servers": {
                "jurisprudence": {
                    "command": "npx",
                    "args": ["-y", "mcp-remote", "https://jurisprudence.exemple.invalid/mcp"],
                }
            },
            "plugins": {"enabled": ["cerveau"]},
        },
    )
    skill(juriste, "juriste", "ingestion-pieces", "ingestion-pieces")
    plugin(juriste, "cerveau", outils=["cerveau_status", "cerveau_judge"])
    script(juriste, "cerveau-determinisme.sh")
    routines(
        juriste,
        [
            {
                "id": "c3",
                "name": "cerveau-determinisme",
                "enabled": True,
                "state": "scheduled",
            }
        ],
    )

    poste = hermes / "profiles" / "poste"
    ecrire_yaml(poste / "config.yaml", {})
    skill(poste, "email", "courriel-imap", "courriel-imap")

    brouillon = hermes / "profiles" / "brouillon"
    skill(brouillon, "divers", "fantome", "fantome")
    return hermes


ATTENDU_SIMPLE = {
    "skill": {
        "skill:default:marechale",
        "skill:default:judge-fit",
        "skill:default:sans-nom",
        "skill:juriste:ingestion-pieces",
        "skill:poste:courriel-imap",
    },
    "outil": {
        "outil:default:hermes-cli",
        "outil:default:hermes-telegram",
        "outil:default:connections",
        "outil:default:store",
        "outil:juriste:cerveau_status",
        "outil:juriste:cerveau_judge",
    },
    "mcp": {"mcp:default:context7", "mcp:default:linear", "mcp:juriste:jurisprudence"},
    "plugin": {
        "plugin:default:flux-empire",
        "plugin:default:company",
        "plugin:default:costtrack",
        "plugin:juriste:cerveau",
    },
    "script": {
        "script:default:pulse.py",
        "script:default:orion/veilleur.sh",
        "script:juriste:cerveau-determinisme.sh",
    },
    "routine": {
        "routine:default:empire-pulse",
        "routine:default:reflow-solve",
        "routine:juriste:cerveau-determinisme",
    },
    "modele": {
        "modele:commun:chandra",
        "modele:commun:docling",
        "modele:commun:apple-vision",
    },
}


def modeles(base: Path) -> Path:
    """Une déclaration des modèles sondée dans le dossier temporaire : chandra et apple-vision
    présents, docling absent."""
    dossier = base / "modeles"
    (dossier / "chandra-ocr-2").mkdir(parents=True, exist_ok=True)
    (dossier / "Vision.framework").mkdir(parents=True, exist_ok=True)
    return ecrire_yaml(
        base / "modeles.yaml",
        {
            "modeles": [
                {"nom": "chandra", "preuve": str(dossier / "chandra-ocr-2"),
                 "description": "Chandra OCR 2", "profils": ["juriste"]},
                {"nom": "docling", "preuve": str(dossier / "docling-absent"),
                 "description": "Docling, contre-lecture"},
                {"nom": "apple-vision", "preuve": str(dossier / "Vision.framework"),
                 "description": "Apple Vision"},
            ]
        },
    )  # fmt: skip


def empire_yaml(
    base: Path,
    hermes: Path,
    *,
    onglet: bool = True,
    regle: tuple[str, ...] | list[str] = REGLE,
    nom: str = "empire.yaml",
) -> Path:
    """Un empire.yaml d'essai, lu par le vrai chargeur ; seules diffèrent les valeurs passées."""
    (base / "Empire").mkdir(parents=True, exist_ok=True)
    return ecrire_yaml(
        base / nom,
        {
            "chemins": {"hermes": str(hermes), "empire": str(base / "Empire")},
            "extensions": {"armurerie": {"onglet": onglet, "regle": list(regle)}},
        },
    )


def empreinte_arbre(racine: Path) -> dict[str, tuple]:
    """Chaque entrée sous `racine` : type, taille, date et SHA-256 pour un fichier."""
    etat: dict[str, tuple] = {}
    for dossier, sous, fichiers in os.walk(racine):
        for nom in sous:
            chemin = os.path.join(dossier, nom)
            etat[chemin] = ("dossier", os.lstat(chemin).st_mtime_ns)
        for nom in fichiers:
            chemin = os.path.join(dossier, nom)
            st = os.lstat(chemin)
            contenu = Path(chemin).read_bytes()
            etat[chemin] = ("fichier", st.st_size, st.st_mtime_ns,
                            hashlib.sha256(contenu).hexdigest())  # fmt: skip
    return etat


# ---------------------------------------------------------------- la réplique de J0 (C3-10 à C3-12)

J0_COMPTES: dict[str, dict[str, Any]] = {
    "default": {
        "skill": 97,
        "plugin": 16,
        "mcp": ["context7"],
        "routine": 15,
        "script": 17,
    },
    "chasseur": {"skill": 92, "plugin": 1, "mcp": [], "routine": 2, "script": 2},
    "juriste": {
        "skill": 97,
        "plugin": 2,
        "mcp": ["jurisprudence"],
        "routine": 1,
        "script": 1,
    },
    "poste": {"skill": 85, "plugin": 0, "mcp": [], "routine": 0, "script": 0},
}


def dossier_profil(hermes: Path, profil: str) -> Path:
    return hermes if profil == "default" else hermes / "profiles" / profil


def arbre_j0(base: Path) -> Path:
    """Un arbre aux comptes et aux serveurs MCP du § 1 et du § 4 de l'inventaire de J0."""
    hermes = base / "hermes"
    for profil, c in J0_COMPTES.items():
        dossier = dossier_profil(hermes, profil)
        ecrire_yaml(
            dossier / "config.yaml",
            {"mcp_servers": {n: {"command": "npx"} for n in c["mcp"]}},
        )
        for i in range(c["skill"]):
            skill(dossier, "lot", f"skill-{i:03d}", f"skill-{i:03d}")
        for i in range(c["plugin"]):
            plugin(dossier, f"plugin-{i:02d}")
        routines(
            dossier,
            [
                {"id": f"r{i}", "name": f"routine-{i:02d}", "enabled": True,
                 "state": "scheduled"}
                for i in range(c["routine"])
            ],
        )  # fmt: skip
        for i in range(c["script"]):
            script(dossier, f"script-{i:02d}.sh")
    return hermes


def deriver_de_j0(hermes: Path) -> None:
    """Deux changements depuis J0 : une skill de poste retirée, un serveur MCP ajouté à default."""
    shutil.rmtree(dossier_profil(hermes, "poste") / "skills" / "lot" / "skill-000")
    ecrire_yaml(
        hermes / "config.yaml",
        {
            "mcp_servers": {
                "context7": {"command": "npx"},
                "linear": {"url": "https://x.invalid"},
            }
        },
    )


# ---------------------------------------------------------------- le registre des ajouts (C3-13 à C3-16)

ID_ENTREE = "A-2026-11-17-01"


def entree(**champs: Any) -> dict[str, Any]:
    """Une entrée complète du registre des ajouts ; `champs` remplace des champs entiers."""
    base: dict[str, Any] = {
        "id": ID_ENTREE,
        "date": "2026-11-17",
        "arme": "skill:juriste:nouvelle",
        "justification": {
            "registre": "manques",
            "entree": "M-2026-11-12-03",
            "motif": "Le juriste ne relit pas chaque pièce en entier.",
        },
        "issue": "creer",
        "regle": {
            "utiliser": "lecture-integrale existe chez default, mais diverge de la doctrine.",
            "chercher": "Index du hub et catalogue des plugins : aucun résultat.",
            "creer": "Écrite d'après la fiche d'arme du juriste.",
        },
        "examen": {
            "source": "profils/juriste/skills/nouvelle/SKILL.md",
            "licence": "MIT",
            "acces": "Lecture des pièces ; aucune écriture ; aucun réseau.",
        },
        "essai": {"mode": "banc", "preuve": "[source privée]"},
        "statut": "en_essai",
    }
    base.update(champs)
    return base


def sans(donnees: dict[str, Any], champ: str) -> dict[str, Any]:
    """Une copie sans le champ pointé (`examen.licence`)."""
    copie = json.loads(json.dumps(donnees))
    *parents, feuille = champ.split(".")
    noeud = copie
    for partie in parents:
        noeud = noeud[partie]
    del noeud[feuille]
    return copie


def avec(donnees: dict[str, Any], champ: str, valeur: Any) -> dict[str, Any]:
    """Une copie où le champ pointé vaut `valeur`."""
    copie = json.loads(json.dumps(donnees))
    *parents, feuille = champ.split(".")
    noeud = copie
    for partie in parents:
        noeud = noeud[partie]
    noeud[feuille] = valeur
    return copie


def registre(chemin: Path, entrees: list[dict[str, Any]], entete: bool = True) -> Path:
    """Un registre des ajouts au format des registres du vault (docs/INTERFACES.md, § 5)."""
    morceaux = []
    if entete:
        morceaux.append(
            "---\nregistre: armurerie\nredacteur: default\nrelecture: hebdomadaire\n"
            "lecteurs: [tous]\n---\n"
        )
    morceaux.append("\n# L'Armurerie, les ajouts\n")
    for e in entrees:
        bloc = yaml.safe_dump(e, allow_unicode=True, sort_keys=False)
        morceaux.append(
            f"\n## {e.get('id', 'sans-id')} · Un ajout\n\n```yaml\n{bloc}```\n\nTexte libre.\n"
        )
    return ecrire(chemin, "".join(morceaux))


def champs_manquants(rapport: dict[str, Any]) -> set[tuple[str, str]]:
    return {(m["entree"], m["champ"]) for m in rapport["manques"]}
