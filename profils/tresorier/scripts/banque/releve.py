"""tresorier-banque : la routine bancaire sans modèle du Trésorier (N35, AP34).

Lancée par Hermes sans agent (`no_agent: true`), par son propre interpréteur, depuis
`<foyer>/scripts/banque/`, née en pause, livrée en `local`. Elle seule lance la synchro de la
banque, donc elle seule touche à la clé : la clé ne passe ni par le modèle, ni par une carte, ni
par un argument. Ce script ne la lit jamais ; le programme de synchro la lit.

Un passage :
1. lit `generaux.tresorier.banque` de l'instance (`dossier`, `synchro`, `depot`) ; sans cette clé,
   code 2, la clé nommée, rien n'est lancé ;
2. lance la synchro, depuis le dossier des finances ;
3. cherche du neuf sous `depot` (`git status`) ; rien de neuf, une sortie vide, code 0 ;
4. lance `hledger check` ;
5. ouvre une seule carte au Trésorier, clé d'idempotence tirée du contenu neuf (un second passage
   sur le même neuf rend la même carte) ;
6. commite le seul dépôt, et seulement si `hledger check` est vert et la carte ouverte.

Un neuf qui porte un nom de secret n'est jamais commité. Une panne sort en code 1, son motif
masqué sur la sortie d'erreur.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

PROFIL = "tresorier"
NOM = "tresorier-banque"
CLE_INSTANCE = "generaux.tresorier.banque"
DELAI_SYNCHRO_S = 1800
DELAI_COURT_S = 300


def _harnais() -> None:
    """Rend le harnais importable comme le plugin `empire` (plugins/empire/__init__.py) :
    installé, sinon `EMPIRE_HARNAIS_SRC`, sinon le dépôt."""
    try:
        import empire_harnais  # noqa: F401
    except ImportError:
        src = os.environ.get("EMPIRE_HARNAIS_SRC") or "~/src/empire-harnais/src"
        chemin = os.path.expanduser(src)
        if chemin not in sys.path:
            sys.path.append(chemin)


_harnais()
from empire_harnais import config  # noqa: E402
from empire_harnais.creation.fiche import nom_de_secret  # noqa: E402
from empire_harnais.pulse.masque import masquer_motifs  # noqa: E402


class Refus(Exception):
    """Un manque de réglage ou de lieu : code 2, rien n'est lancé de plus."""


class Echec(Exception):
    """Une panne : code 1."""


def _charger() -> dict:
    """Les réglages de l'instance. La clé `generaux.tresorier.banque` est au schéma : une
    banque mal formée fait lever `ReglagesInvalides` au chargement ; `_banque` garde ses refus."""
    return config.charger()


def _banque(reglages: dict) -> tuple[Path, list[str], str]:
    brut = ((reglages.get("generaux") or {}).get(PROFIL) or {}).get("banque")
    if not isinstance(brut, dict):
        raise Refus(f"{CLE_INSTANCE} absent de l'instance")
    dossier, synchro, depot = (
        brut.get("dossier"),
        brut.get("synchro"),
        brut.get("depot"),
    )
    if not isinstance(dossier, str) or not dossier.strip():
        raise Refus(f"{CLE_INSTANCE}.dossier : un chemin est attendu")
    if not (
        isinstance(synchro, list)
        and synchro
        and all(isinstance(x, str) and x for x in synchro)
    ):
        raise Refus(
            f"{CLE_INSTANCE}.synchro : une commande (liste de textes) est attendue"
        )
    parties = Path(depot).parts if isinstance(depot, str) else ()
    if not parties or Path(depot).is_absolute() or ".." in parties:
        raise Refus(f"{CLE_INSTANCE}.depot : un chemin relatif au dossier est attendu")
    racine = Path(dossier).expanduser()
    if not (racine / ".git").exists():
        raise Refus(f"{CLE_INSTANCE}.dossier : pas un dépôt git")
    return racine, list(synchro), str(depot)


def _lancer(argv: list[str], cwd: Path, delai: int, env: dict | None = None):
    try:
        return subprocess.run(
            argv,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as e:
        raise Echec(f"{argv[0]} : {type(e).__name__}") from None


def _queue(texte: str, lignes: int = 5) -> str:
    return " / ".join([x for x in texte.splitlines() if x.strip()][-lignes:])


def _neufs(dossier: Path, depot: str) -> list[str]:
    """Les chemins neufs ou changés sous `depot`, par `git status`, sans rien ouvrir."""
    fait = _lancer(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", depot],
        dossier,
        DELAI_COURT_S,
    )
    if fait.returncode != 0:
        raise Echec("git status : code " + str(fait.returncode))
    jetons = [x for x in fait.stdout.split("\0") if x]
    chemins: list[str] = []
    saut = False
    for jeton in jetons:
        if saut:
            saut = False
            continue
        chemins.append(jeton[3:])
        saut = jeton[0] in "RC"
    return sorted(chemins)


def _cle(dossier: Path, chemins: list[str]) -> str:
    """La clé d'idempotence : le contenu neuf, pas l'heure."""
    h = hashlib.sha256()
    for rel in chemins:
        h.update(rel.encode() + b"\0")
        fichier = dossier / rel
        if fichier.is_file():
            h.update(hashlib.sha256(fichier.read_bytes()).digest())
    return "banque-" + h.hexdigest()[:24]


def _journal(dossier: Path) -> list[str]:
    """Les arguments de `-f` : aucun si `LEDGER_FILE` est posé, sinon l'unique `*.journal` du
    dossier."""
    if os.environ.get("LEDGER_FILE", "").strip():
        return []
    trouves = sorted(dossier.glob("*.journal"))
    if len(trouves) != 1:
        raise Refus(
            "le dossier des finances doit porter un seul fichier *.journal, ou LEDGER_FILE"
        )
    return ["-f", str(trouves[0])]


def _carte(reglages: dict, titre: str, corps: str, cle: str) -> str:
    production = config.valeur(
        reglages, "boards.production", config.du_socle("boards.production")
    )
    env = dict(os.environ)
    if isinstance(production, list) and production:
        env["HERMES_KANBAN_BOARD"] = str(production[0])
    argv = [
        *config.commande_hermes(reglages),
        "-p",
        PROFIL,
        "kanban",
        "create",
        titre,
        "--body",
        corps,
        "--assignee",
        PROFIL,
        "--idempotency-key",
        cle,
    ]
    fait = _lancer(argv, Path.cwd(), DELAI_COURT_S, env)
    if fait.returncode != 0:
        raise Echec("la carte n'a pas été ouverte : code " + str(fait.returncode))
    return _queue(fait.stdout, 1)


def _passage(reglages: dict) -> str:
    dossier, synchro, depot = _banque(reglages)
    fait = _lancer(synchro, dossier, DELAI_SYNCHRO_S)
    if fait.returncode != 0:
        raise Echec(f"la synchro a échoué (code {fait.returncode}) : {_queue(fait.stderr or fait.stdout)}")  # fmt: skip
    neufs = _neufs(dossier, depot)
    if not neufs:
        return ""
    secrets = [x for x in neufs if any(nom_de_secret(p) or p == "secrets" for p in Path(x).parts)]  # fmt: skip
    if secrets:
        raise Echec(
            f"{len(secrets)} chemin(s) neuf(s) à nom de secret : rien n'est commité"
        )
    verif = _lancer(["hledger", *_journal(dossier), "check"], dossier, DELAI_COURT_S)
    vert = verif.returncode == 0
    etat = "vert" if vert else f"rouge (code {verif.returncode})"
    corps = "\n".join(
        [
            "Critères : fini quand chaque dépôt neuf est classé au journal avec sa pièce, "
            "ou rendu avec son motif.",
            "",
            f"{len(neufs)} dépôt(s) neuf(s) sous {depot} :",
            *[f"- {x}" for x in neufs],
            "",
            f"hledger check : {etat}.",
            "Le dépôt est commité après le passage vert seulement."
            if vert
            else "Rien n'est commité tant que hledger check n'est pas vert.",
        ]
    )
    id_carte = _carte(reglages, f"Banque · {len(neufs)} dépôt(s) neuf(s)", corps, _cle(dossier, neufs))  # fmt: skip
    if not vert:
        raise Echec(f"hledger check rouge (code {verif.returncode}) : aucun commit ; carte {id_carte}")  # fmt: skip
    ajout = _lancer(["git", "add", "-A", "--", depot], dossier, DELAI_COURT_S)
    commit = _lancer(
        [
            "git",
            "commit",
            "-q",
            "-m",
            f"Banque : {len(neufs)} dépôt(s) neuf(s)",
            "--",
            depot,
        ],
        dossier,
        DELAI_COURT_S,
    )
    if ajout.returncode != 0 or commit.returncode != 0:
        raise Echec("le commit du dépôt a échoué")
    return f"{NOM} : {len(neufs)} dépôt(s) neuf(s), hledger check vert, commité ; carte {id_carte}\n"  # fmt: skip


def principal() -> int:
    motifs = [str(m) for m in config.du_socle("secrets.motifs")]
    try:
        texte = _passage(_charger())
    except Refus as e:
        print(
            f"{NOM} : {masquer_motifs(str(e), motifs)} ; rien n'est lancé",
            file=sys.stderr,
        )
        return 2
    except config.ReglagesInvalides as e:
        print(
            f"{NOM} : réglages refusés : {masquer_motifs(str(e), motifs)}",
            file=sys.stderr,
        )
        return 2
    except Echec as e:
        print(f"{NOM} : {masquer_motifs(str(e), motifs)}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001 (toute panne sort en échec, masquée)
        print(
            f"{NOM} : {type(e).__name__} : {masquer_motifs(str(e), motifs)}",
            file=sys.stderr,
        )
        return 1
    sys.stdout.write(texte)
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
