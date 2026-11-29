"""Les aides des tests de C13 : une Poste d'essai sous `tmp_path`, ses boîtes simulées, un faux
`hermes` qui tient les cartes.

Spécification : [source privée].

L'instance porte :
- un foyer de Hermes, `<tmp>/hermes/profiles/<profil>` (`poste` par défaut), son `config.yaml`,
  son `.env` écrit au tirage (les faux secrets se construisent à l'exécution, jamais en clair
  dans ce fichier), et les scripts du harnais copiés sous `<foyer>/scripts/` ;
- un `empire.yaml` : l'exemple du harnais, chaque chemin sous `tmp_path`, `commandes.hermes`
  vers le faux `hermes`, puis les clés de `generaux.poste` du test ;
- un réseau de serveurs IMAP simulés (`imap_simule.py`), un par boîte.

Un passage se joue dans le processus du test, comme Hermes le jouerait : le script copié, lancé
par `runpy` sous `__main__` ; le dossier courant, celui du script (cron/scheduler_script.py:
483-489 de Hermes installé) ; `HERMES_HOME` sur le foyer (tools/environments/local.py:232-240) ;
`HOME` sur un dossier temporaire ; `EMPIRE_CONFIG` sur l'`empire.yaml` du test. Le passage dans
le processus est forcé : le bac refuse toute écoute, et `imaplib.IMAP4_SSL` n'est remplacé que
dans ce processus. Un essai lance aussi le script en sous-processus, sans boîte, comme Hermes.

Le faux `hermes` note chaque appel (argv, environnement reçu, corps de carte), tient les clés
d'idempotence comme Hermes (une clé connue rend la même carte, hermes_cli/kanban_parser.py:
181-183), garde une copie de chaque pièce jointe, et échoue sur commande : `faux-echoue-creation`
fait échouer chaque création tant qu'il existe ; `faux-echoue-piece` fait échouer la prochaine
pièce, une fois.
"""

from __future__ import annotations

import copy
import email.policy
import email.utils
import hashlib
import json
import os
import runpy
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import yaml

from .imap_simule import Reseau, ServeurImap

HARNAIS = Path(__file__).resolve().parents[2]
EXEMPLE = HARNAIS / "empire.yaml"
SCHEMA = HARNAIS / "src" / "empire_harnais" / "schema" / "empire.schema.json"
SRC_POSTE = HARNAIS / "src" / "empire_harnais" / "poste"
PROFIL_POSTE = HARNAIS / "profils" / "poste"
SCRIPTS = PROFIL_POSTE / "scripts"
ROUTINES = PROFIL_POSTE / "routines" / "poste"
MANIFESTE = PROFIL_POSTE / "releve.yaml"

RELEVE = "poste/releve.py"
COMPTE_RENDU = "poste/compte-rendu.py"
ETAT = "courrier"
VERROU = "verrou"
CLE = r"^courrier-[0-9a-f]{16,64}$"
LEURRE = "AUTRE_CLE_DU_PROFIL"
EN_SERVICE = ["default", "chasseur", "juriste", "poste"]
ANCIENS_ETATS = (
    "mail_watch_state.json",
    "empire_digest_state.json",
    "mail_watch_senders.json",
)
# Un expéditeur surveillé de route fixe, ses pièces, un texte de mille signes.
JURISTE = {"motif": "cabinet.invalid", "general": "juriste"}
PIECES = (
    ("conclusions.pdf", b"%PDF-1.4 conclusions d'essai", "application/pdf"),
    ("photo.jpg", bytes(range(256)) * 4, "image/jpeg"),
)
TEXTE_1000 = ("Lettre du cabinet sur la procédure en cours. " * 30)[:1000]

FAUX_HERMES = r'''"""Le faux hermes des tests de C13 : il note chaque appel et tient les cartes."""
import hashlib
import json
import os
import sys
from pathlib import Path

JOURNAL = Path(__JOURNAL__)
MAGASIN = Path(__MAGASIN__)
RECUES = Path(__RECUES__)
ECHEC_CREATION = Path(__ECHEC_CREATION__)
ECHEC_PIECE = Path(__ECHEC_PIECE__)
AVEC_VALEUR = {
    "--body", "--body-file", "--assignee", "--parent", "--workspace", "--branch", "--project",
    "--tenant", "--priority", "--idempotency-key", "--max-runtime", "--created-by", "--skill",
    "--max-retries", "--model", "--initial-status", "--board", "--name", "--content-type",
    "--author", "-p", "--profile",
}


def valeur(argv, nom):
    for i, mot in enumerate(argv):
        if mot == nom and i + 1 < len(argv):
            return argv[i + 1]
        if mot.startswith(nom + "="):
            return mot.split("=", 1)[1]
    return None


def positionnels(argv):
    restes, i = [], 0
    while i < len(argv):
        mot = argv[i]
        if mot.startswith("-"):
            i += 1 if ("=" in mot or mot not in AVEC_VALEUR) else 2
            continue
        restes.append(mot)
        i += 1
    return restes


argv = sys.argv[1:]
entree = {"argv": argv, "env": dict(os.environ), "code": 0}
entree["profil"] = valeur(argv, "-p") or valeur(argv, "--profile")
entree["board"] = valeur(argv, "--board")
mots = positionnels(argv)
verbe, arguments = None, mots
if "kanban" in mots:
    suite = mots[mots.index("kanban") + 1:]
    verbe, arguments = (suite[0] if suite else None), suite[1:]
entree["verbe"] = verbe
if MAGASIN.exists():
    magasin = json.loads(MAGASIN.read_text(encoding="utf-8"))
else:
    magasin = {"cles": {}, "pieces": {}}
sortie = ""
if verbe == "create":
    corps = None
    if valeur(argv, "--body-file") is not None:
        fichier = Path(valeur(argv, "--body-file"))
        corps = fichier.read_text(encoding="utf-8")
        entree["mode_corps"] = fichier.stat().st_mode & 0o777
    elif valeur(argv, "--body") is not None:
        corps = valeur(argv, "--body")
    cle = valeur(argv, "--idempotency-key")
    entree.update(
        titre=arguments[0] if arguments else None, corps=corps, cle=cle,
        assignee=valeur(argv, "--assignee"),
    )
    if ECHEC_CREATION.exists():
        entree["code"] = 1
    else:
        connue = cle is not None and cle in magasin["cles"]
        graine = (cle or json.dumps(argv)).encode("utf-8")
        ident = magasin["cles"][cle] if connue else "t_" + hashlib.sha256(graine).hexdigest()[:10]
        if cle is not None:
            magasin["cles"][cle] = ident
        entree.update(id=ident, cree=not connue)
        if "--json" in argv:
            sortie = json.dumps({
                "id": ident, "title": entree["titre"], "assignee": entree["assignee"],
                "idempotency_key": cle, "status": "ready",
            })
        else:
            sortie = f"Created {ident}  (ready, assignee={entree['assignee'] or '-'})"
elif verbe == "attach":
    carte = arguments[0] if arguments else None
    chemin = Path(arguments[1]) if len(arguments) > 1 else None
    nom = valeur(argv, "--name") or (chemin.name if chemin else None)
    entree.update(carte=carte, nom=nom)
    if ECHEC_PIECE.exists():
        ECHEC_PIECE.unlink()
        entree["code"] = 1
    elif chemin is None or not chemin.is_file():
        entree["code"] = 1
    else:
        octets = chemin.read_bytes()
        empreinte = hashlib.sha256(octets).hexdigest()
        RECUES.mkdir(exist_ok=True)
        copie = RECUES / f"{len(list(RECUES.iterdir())):03d}-{empreinte[:12]}"
        copie.write_bytes(octets)
        entree.update(sha256=empreinte, taille=len(octets), copie=str(copie))
        magasin["pieces"].setdefault(carte, []).append({"filename": nom, "size": len(octets)})
        sortie = f"Attached {nom} to {carte}"
elif verbe == "attachments":
    carte = arguments[0] if arguments else None
    liste = [dict(p, id=i + 1) for i, p in enumerate(magasin["pieces"].get(carte, []))]
    sortie = json.dumps(liste) if "--json" in argv else "\n".join(p["filename"] for p in liste)
with JOURNAL.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entree, ensure_ascii=False) + "\n")
MAGASIN.write_text(json.dumps(magasin, ensure_ascii=False), encoding="utf-8")
if entree["code"]:
    print("faux hermes : échec voulu", file=sys.stderr)
    sys.exit(entree["code"])
if sortie:
    print(sortie)
'''


def tirer(prefixe: str) -> str:
    """Une fausse valeur de secret, tirée à l'exécution."""
    return f"{prefixe}-{secrets.token_hex(12)}"


def avec(donnees: dict, cle: str, valeur: Any) -> dict:
    """Une copie où la clé pointée vaut `valeur`."""
    copie = copy.deepcopy(donnees)
    noeud = copie
    *tete, fin = cle.split(".")
    for partie in tete:
        if not isinstance(noeud.get(partie), dict):
            noeud[partie] = {}
        noeud = noeud[partie]
    noeud[fin] = copy.deepcopy(valeur)
    return copie


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


def courrier(
    expediteur: str,
    objet: str,
    texte: str,
    *,
    quand: datetime,
    ident: str | None = None,
    pieces: tuple[tuple[str, bytes, str], ...] = (),
    nom_affiche: str | None = None,
) -> bytes:
    """Un mail en octets (CRLF), daté, avec son Message-ID et ses pièces jointes."""
    m = EmailMessage(policy=email.policy.SMTP)
    m["From"] = (
        email.utils.formataddr((nom_affiche, expediteur)) if nom_affiche else expediteur
    )
    m["To"] = "principal@exemple.invalid"
    m["Subject"] = objet
    m["Date"] = email.utils.format_datetime(quand)
    m["Message-ID"] = ident or email.utils.make_msgid(domain="exemple.invalid")
    m.set_content(texte)
    for nom, octets, type_mime in pieces:
        principal, sous = type_mime.split("/", 1)
        m.add_attachment(octets, maintype=principal, subtype=sous, filename=nom)
    return m.as_bytes()


def sha256(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def instantane(racine: Path, sauf: tuple[Path, ...] = ()) -> dict[str, tuple]:
    """Chaque entrée sous `racine`, hors `__pycache__` et hors des chemins de `sauf` : dossier,
    ou fichier avec sa taille, sa date et son empreinte."""
    etat: dict[str, tuple] = {}
    racine = Path(racine)
    exclus = tuple(Path(s) for s in sauf)
    for chemin in sorted(racine.rglob("*")):
        if "__pycache__" in chemin.parts:
            continue
        if any(chemin == e or e in chemin.parents for e in exclus):
            continue
        cle = str(chemin.relative_to(racine))
        if chemin.is_dir():
            etat[cle] = ("dossier",)
        else:
            st = chemin.stat()
            etat[cle] = (
                "fichier",
                st.st_size,
                st.st_mtime_ns,
                sha256(chemin.read_bytes()),
            )
    return etat


def ecarts(avant: dict[str, tuple], apres: dict[str, tuple]) -> set[str]:
    return {cle for cle in set(avant) | set(apres) if avant.get(cle) != apres.get(cle)}


@dataclass
class Passage:
    """Un passage d'un script : son code, ses deux flux, l'environnement avant et après."""

    code: int
    sortie: str
    erreur: str
    env_avant: dict[str, str]
    env_apres: dict[str, str]

    def lignes(self) -> list[str]:
        return [x for x in self.sortie.splitlines() if x.strip()]

    @property
    def silencieux(self) -> bool:
        """Vrai si Hermes ne réveillerait pas l'agent : sortie vide, ou dernière ligne
        `{"wakeAgent": false}` (cron/scheduler_prompt.py:21-35 et :315-316)."""
        lignes = self.lignes()
        if not lignes:
            return True
        try:
            dernier = json.loads(lignes[-1].strip())
        except ValueError:
            return False
        return isinstance(dernier, dict) and dernier.get("wakeAgent", True) is False

    def tout(self) -> str:
        return self.sortie + "\n" + self.erreur


def fuites(texte: str, valeurs: list[str]) -> list[int]:
    """Les rangs des valeurs qui paraissent dans le texte ; jamais les valeurs elles-mêmes, pour
    qu'un échec n'imprime aucun secret, même faux."""
    return [i for i, v in enumerate(valeurs) if v and v in texte]


class InstancePoste:
    """Une installation d'essai de la Poste sous `tmp_path`."""

    def __init__(self, tmp_path: Path, profil: str = "poste") -> None:
        self.racine = Path(tmp_path).resolve()
        self.profil = profil
        self.maison = self.racine / "maison"
        self.maison.mkdir(parents=True, exist_ok=True)
        self.hermes = self.racine / "hermes"
        self.foyer = self.hermes / "profiles" / profil
        self.foyer.mkdir(parents=True, exist_ok=True)
        (self.foyer / "config.yaml").write_text(
            "# le config.yaml d'un foyer d'essai (aucune valeur)\n", encoding="utf-8"
        )
        self.etat = self.foyer / ETAT
        self.travail = self.racine / "instance"
        self.travail.mkdir(parents=True, exist_ok=True)
        self.journal = self.racine / "faux-hermes.jsonl"
        self.magasin = self.racine / "faux-hermes-cartes.json"
        self.recues = self.racine / "faux-hermes-pieces"
        self.echec_creation = self.racine / "faux-echoue-creation"
        self.echec_piece = self.racine / "faux-echoue-piece"
        self.faux = self.racine / "faux_hermes.py"
        texte = FAUX_HERMES
        for marque, chemin in (
            ("__JOURNAL__", self.journal),
            ("__MAGASIN__", self.magasin),
            ("__RECUES__", self.recues),
            ("__ECHEC_CREATION__", self.echec_creation),
            ("__ECHEC_PIECE__", self.echec_piece),
        ):
            texte = texte.replace(marque, repr(str(chemin)))
        self.faux.write_text(texte, encoding="utf-8")
        self.config = self.travail / "empire.yaml"
        self.reseau = Reseau()
        self.valeurs: dict[str, str] = {}
        self.leurre = tirer("leurre")
        self.boites: list[dict[str, Any]] = []
        self.cles_poste: dict[str, Any] = {}
        self.surcharges: dict[str, Any] = {}
        self.ecrire_env()
        self.ecrire_config()
        self.copier_scripts()

    # ------------------------------------------------------------ les secrets et les réglages

    def ecrire_env(self, sans: tuple[str, ...] = ()) -> None:
        """Le `.env` du profil : chaque clé de boîte tirée, et une clé leurre d'un autre usage."""
        lignes = ["# le .env d'un profil d'essai, valeurs tirées à l'exécution"]
        lignes += [
            f"{nom}={val}" for nom, val in self.valeurs.items() if nom not in sans
        ]
        lignes.append(f"{LEURRE}={self.leurre}")
        chemin = self.foyer / ".env"
        chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        chemin.chmod(0o600)

    def secrets(self) -> list[str]:
        """Chaque valeur qui ne doit paraître nulle part hors des `.env`."""
        return [*self.valeurs.values(), self.leurre]

    def ajouter_boite(
        self,
        nom: str = "principale",
        *,
        dossiers: tuple[str, ...] = ("INBOX",),
        **autres: Any,
    ) -> ServeurImap:
        base = nom.upper().replace("-", "_")
        cle_u, cle_m = f"POSTE_{base}_UTILISATEUR", f"POSTE_{base}_MOT_DE_PASSE"
        utilisateur = f"{tirer('utilisateur')}@boite.invalid"
        mot = tirer("mdp")
        self.valeurs[cle_u], self.valeurs[cle_m] = utilisateur, mot
        hote = f"imap.{nom}.invalid"
        serveur = self.reseau.serveur(hote, utilisateur, mot)
        for d in dossiers:
            serveur.dossier(d)
        entree = {
            "nom": nom,
            "hote": hote,
            "port": 993,
            "cle_utilisateur": cle_u,
            "cle_mot_de_passe": cle_m,
            **autres,
        }
        self.boites.append(entree)
        self.ecrire_env()
        self.ecrire_config()
        return serveur

    def regler(self, **cles: Any) -> None:
        """Pose des clés de `generaux.poste`."""
        self.cles_poste.update(cles)
        self.ecrire_config()

    def une_boite(self, **cles: Any) -> ServeurImap:
        """La boîte `principale`, l'expéditeur surveillé du Juriste, puis les clés données."""
        serveur = self.ajouter_boite("principale")
        self.regler(expediteurs=[JURISTE], **cles)
        return serveur

    def surcharger(self, cle: str, valeur: Any) -> None:
        self.surcharges[cle] = valeur
        self.ecrire_config()

    def ecrire_config(self) -> None:
        donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
        base: dict[str, Any] = {
            "commandes.hermes": [sys.executable, str(self.faux)],
            "chemins.empire": str(self.racine / "vault"),
            "chemins.personnel": str(self.racine / "personnel"),
            "chemins.banc_cache": str(self.racine / "banc-secret"),
            "chemins.hermes": str(self.hermes),
            "boards.campagne": "chantier",
            "boards.production": ["default"],
            "garde.profils_en_service": list(EN_SERVICE),
            "profils.orchestrateur": "default",
            "profils.suffixe_essai": "-essai",
            "generaux.poste.boites": self.boites,
        }
        for cle, valeur in self.cles_poste.items():
            base[f"generaux.poste.{cle}"] = valeur
        base.update(self.surcharges)
        for cle, valeur in base.items():
            donnees = avec(donnees, cle, valeur)
        self.config.write_text(
            yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def copier_scripts(self) -> None:
        """Les scripts du harnais sous `<foyer>/scripts/` ; rien s'ils n'existent pas encore."""
        if SCRIPTS.is_dir():
            shutil.copytree(SCRIPTS, self.foyer / "scripts", dirs_exist_ok=True)

    # ------------------------------------------------------------ les mails

    def deposer(
        self,
        serveur: ServeurImap,
        expediteur: str,
        objet: str,
        texte: str = "Bonjour, voici le courrier.",
        *,
        dossier: str = "INBOX",
        il_y_a: timedelta = timedelta(minutes=10),
        **autres: Any,
    ) -> bytes:
        quand = maintenant() - il_y_a
        octets = courrier(expediteur, objet, texte, quand=quand, **autres)
        serveur.deposer(dossier, octets, quand)
        return octets

    def confirmer(self, statut: str | None, *, script: str = RELEVE) -> None:
        """Le magasin des routines de Hermes, `<foyer>/cron/jobs.json` : la routine de la
        relève, son dernier statut, son dernier passage une seconde après maintenant
        (cron/jobs.py:2337-2348 de Hermes installé)."""
        dossier = self.foyer / "cron"
        dossier.mkdir(exist_ok=True)
        quand = (maintenant() + timedelta(seconds=1)).isoformat()
        job = {
            "id": "a1b2c3d4e5f6",
            "name": f"{self.profil}-releve",
            "script": script,
            "last_status": statut,
            "last_run_at": quand,
        }
        (dossier / "jobs.json").write_text(
            json.dumps({"jobs": [job], "updated_at": quand}, indent=2), encoding="utf-8"
        )

    # ------------------------------------------------------------ les passages

    def passer(
        self,
        script: str,
        monkeypatch,
        capsys,
        *,
        hermes_home: Path | None | str = "foyer",
        env: dict[str, str] | None = None,
    ) -> Passage:
        """Un passage du script copié, dans ce processus, comme Hermes le lance."""
        chemin = self.foyer / "scripts" / script
        assert chemin.is_file(), f"script absent du harnais : {SCRIPTS / script}"
        if hermes_home == "foyer":
            monkeypatch.setenv("HERMES_HOME", str(self.foyer))
        elif hermes_home is None:
            monkeypatch.delenv("HERMES_HOME", raising=False)
        else:
            monkeypatch.setenv("HERMES_HOME", str(hermes_home))
        monkeypatch.setenv("EMPIRE_CONFIG", str(self.config))
        monkeypatch.setenv("HOME", str(self.maison))
        monkeypatch.delenv("XDG_STATE_HOME", raising=False)
        for nom, val in (env or {}).items():
            monkeypatch.setenv(nom, val)
        monkeypatch.chdir(chemin.parent)
        monkeypatch.setattr(sys, "argv", [str(chemin)])
        self.reseau.installer(monkeypatch)
        avant = dict(os.environ)
        capsys.readouterr()
        code, message = 0, ""
        try:
            runpy.run_path(str(chemin), run_name="__main__")
        except SystemExit as e:
            if e.code is None:
                code = 0
            elif isinstance(e.code, int):
                code = e.code
            else:
                code, message = 1, str(e.code)
        flux = capsys.readouterr()
        return Passage(code, flux.out, flux.err + message, avant, dict(os.environ))

    def releve(self, monkeypatch, capsys, **options: Any) -> Passage:
        return self.passer(RELEVE, monkeypatch, capsys, **options)

    def compte_rendu(self, monkeypatch, capsys, **options: Any) -> Passage:
        return self.passer(COMPTE_RENDU, monkeypatch, capsys, **options)

    def lancer_comme_hermes(
        self, script: str, delai: float = 120
    ) -> subprocess.CompletedProcess:
        """`[interpréteur, script]` depuis le dossier du script, PATH, HOME, HERMES_HOME et
        EMPIRE_CONFIG seuls (cron/scheduler_script.py:400-489 de Hermes installé)."""
        chemin = self.foyer / "scripts" / script
        assert chemin.is_file(), f"script absent du harnais : {SCRIPTS / script}"
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.maison),
            "HERMES_HOME": str(self.foyer),
            "EMPIRE_CONFIG": str(self.config),
        }
        return subprocess.run(
            [sys.executable, "-B", str(chemin)],
            cwd=chemin.parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=delai,
            check=False,
        )

    # ------------------------------------------------------------ ce que le faux hermes a vu

    def appels(self) -> list[dict[str, Any]]:
        if not self.journal.exists():
            return []
        return [
            json.loads(x)
            for x in self.journal.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]

    def creations(self) -> list[dict[str, Any]]:
        return [a for a in self.appels() if a.get("verbe") == "create"]

    def cartes(self) -> list[dict[str, Any]]:
        """Les cartes nées : création réussie, clé neuve."""
        return [a for a in self.creations() if a["code"] == 0 and a.get("cree")]

    def pieces(self, carte: str | None = None) -> list[dict[str, Any]]:
        """Les pièces jointes réussies, d'une carte ou de toutes."""
        return [
            a
            for a in self.appels()
            if a.get("verbe") == "attach"
            and a["code"] == 0
            and (carte is None or a.get("carte") == carte)
        ]

    def textes_ecrits(self) -> str:
        """Le texte de chaque fichier sous la racine du test, hors des `.env` (lus en octets,
        décodés sans erreur) : journaux, cartes, état, pièces reçues."""
        morceaux = []
        for chemin in sorted(self.racine.rglob("*")):
            if (
                chemin.is_file()
                and chemin.name != ".env"
                and "__pycache__" not in chemin.parts
            ):
                morceaux.append(chemin.read_bytes().decode("utf-8", "replace"))
        return "\n".join(morceaux)
