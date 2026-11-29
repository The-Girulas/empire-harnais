"""M10 · Tout appel de hermes du harnais garde son profil.

Source : `[source privée]`, M10 (bloquant B1 de la porte P4 de B1, et ses
cas semblables, `[source privée]`). Hermes v0.22.5, sur une exception imprévue
de `resolve_profile_env`, écrit « Warning: profile override failed (...), using default » et rend
sans toucher `HERMES_HOME` (`hermes_cli/main.py:652-655` installé) ; un profil collant disparu
donne « Error: Saved profile '...' no longer exists » (`hermes_cli/main.py:645`).

- M10-1 : `garde/profil_hermes.py`, `environnement(argv, racine, base)` et
  `verifier(profil, sortie, erreur)`, pour `default`, `default-essai`, `--profile=controleur` et
  sans profil.
- M10-2 : les huit lanceurs (la relève et les sept cas semblables). Pour chacun, une commande
  factice qui écrit chaque marque, sur la sortie ou sur l'erreur, et rend 0 : l'appel est refusé ;
  sans marque, le comportement d'avant. L'environnement de l'appel passe par `environnement`. Et
  la recherche de `HERMES_HOME=` ne trouve plus que l'utilitaire.
- M10-3 : `docs/portes.md` dit la garde, sa raison et les huit lanceurs.

Le faux `hermes` est un script sous `tmp_path` (le réglage `commandes.hermes`, que lit aussi le
garde pour la relève) : il note son argv et ses variables `HERMES_*`, écrit la marque voulue, et
rend 0. Aucun test ne lance Hermes ni `sandbox-exec`, n'ouvre le réseau ni n'appelle un modèle.
Le module neuf s'importe dans les tests de M10-1 seulement : un lanceur se juge à son
comportement, quel que soit le lieu de sa garde.
"""

from __future__ import annotations

import copy
import importlib
import json
import os
import re
import secrets
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais import config

HARNAIS = Path(__file__).resolve().parents[2]
EXEMPLE = HARNAIS / "empire.yaml"
DOC = HARNAIS / "docs" / "portes.md"
UTILITAIRE = HARNAIS / "src" / "empire_harnais" / "garde" / "profil_hermes.py"
MODULE = "empire_harnais.garde.profil_hermes"

# Les huit lanceurs de M10 (criteres-ter.md, M10), sous src/empire_harnais/.
HUIT = (
    "releve/operations.py",
    "controle/routine.py",
    "lanceurs/signaux.py",
    "lanceurs/echantillonnage.py",
    "observateur/actions.py",
    "playbooks/executer.py",
    "pulse/releve.py",
    "routines/relais.py",
)

# Une variable HERMES_* héritée de l'appelant : elle ne doit jamais atteindre hermes (M10-1).
SENTINELLE = "HERMES_SENTINELLE_M10"
EN_SERVICE = ["default", "chasseur", "juriste", "poste"]

# Les deux marques de M10-1, dans les lignes que Hermes écrit (hermes_cli/main.py:645, :654).
# Le témoin, construit à l'exécution, tient la place d'une valeur : il ne sort jamais au message.
TEMOIN = "temoin-" + secrets.token_hex(6)
MARQUES = {
    "profile override failed": (
        f"Warning: profile override failed (panne {TEMOIN}), using default"
    ),
    "Saved profile": (
        f"Error: Saved profile '{TEMOIN}' no longer exists. "
        "Switch back with: hermes profile use default"
    ),
}
CAS_MARQUES = [
    pytest.param(marque, flux, id=f"{marque.replace(' ', '-')}-{flux}")
    for marque in MARQUES
    for flux in ("stdout", "stderr")
]

FAUX_HERMES = '''\
"""Le faux hermes de M10 : note argv et variables HERMES_*, écrit la marque voulue, rend 0."""
import json
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
JOURNAL = ICI / "faux-hermes.jsonl"
MARQUE = ICI / "faux-marque.json"
argv = sys.argv[1:]
env = {k: v for k, v in os.environ.items() if k.startswith("HERMES_")}
with JOURNAL.open("a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": argv, "env": env}) + "\\n")
if MARQUE.is_file():
    voulu = json.loads(MARQUE.read_text(encoding="utf-8"))
    flux = sys.stderr if voulu["flux"] == "stderr" else sys.stdout
    print(voulu["ligne"], file=flux, flush=True)
if "profile" in argv and "list" in argv:
    print(" Profile          Model")
    print(" --------------------------")
    print(" * default        modele-temoin")
    print("   default-essai  modele-temoin")
elif "cron" in argv and "list" in argv:
    print("No scheduled jobs in profile.")
elif "--json" in argv:
    rang = len(JOURNAL.read_text(encoding="utf-8").splitlines())
    print(json.dumps({"id": "t_m10_" + str(rang)}))
else:
    print("ligne temoin")
sys.exit(0)
'''

# Les colonnes de la table `tasks` de Hermes v0.22.5 (hermes_cli/kanban_db.py:776-798), celles
# des bases synthétiques des tests d'A3 et de M2 (tests/controle/aides.py, tests/lanceurs/aides.py).
COLONNES_TASKS = (
    "id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT, status TEXT NOT NULL, "
    "priority INTEGER DEFAULT 0, created_by TEXT, created_at INTEGER NOT NULL, "
    "started_at INTEGER, completed_at INTEGER, "
    "workspace_kind TEXT NOT NULL DEFAULT 'scratch', workspace_path TEXT, result TEXT, "
    "idempotency_key TEXT"
)
CARTE_FINIE = "t_m10_fini"

# La fiche de décision de R69, à la forme des tests de M2 (tests/lanceurs/test_signaux.py).
SEUIL = 17
FICHE = {
    "id": "fiche-m10-0001",
    "palier": "D2",
    "proposant": "default",
    "signaux": [
        {
            "quoi": "retard du fournisseur",
            "seuil": SEUIL,
            "reponse": "basculer vers B",
            "responsable": "general-essai",
        }
    ],
    "criteres_arret": ["si l'atelier n'a pas ouvert au 1er février, on arrête"],
}

# Un playbook valide, à la forme des tests des playbooks (tests/playbooks/conftest.py, _BASE).
PLAYBOOK = {
    "playbook": "essai-m10",
    "version": 1,
    "pilote": "general",
    "parametres": {"periode": {"requis": True}},
    "cartes": [
        {
            "id": "cadrage",
            "etape": 2,
            "titre": "Cadrer {periode}",
            "assignee": "general",
            "porte": "P1",
        },
        {
            "id": "faire",
            "etape": 9,
            "assignee": "general",
            "parents": ["cadrage"],
            "porte": "P6",
        },
        {
            "id": "revue",
            "etape": 10,
            "assignee": "controleur",
            "parents": ["faire"],
            "porte": "P7",
        },
        {
            "id": "remise",
            "etape": 11,
            "assignee": "general",
            "parents": ["revue"],
            "porte": "P8",
            "monarque": True,
        },
    ],
}
PROFILS_PLAYBOOK = frozenset({"default", "general", "controleur"})


# ---------------------------------------------------------------- le banc


def _avec(donnees: dict, cle: str, valeur: Any) -> dict:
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


class Banc:
    """Une installation d'essai sous `tmp_path` : une racine de Hermes (`default` à la racine,
    `default-essai` et `poste-essai` sous `profiles/`), le faux `hermes`, et `empire.yaml`
    (l'exemple du harnais, chaque chemin sous `tmp_path`, `commandes.hermes` vers le faux)."""

    def __init__(self, tmp_path: Path) -> None:
        self.racine = Path(tmp_path).resolve()
        self.hermes = self.racine / "hermes"
        (self.hermes / "config.yaml").parent.mkdir(parents=True, exist_ok=True)
        (self.hermes / "config.yaml").write_text("# racine d'essai\n", encoding="utf-8")
        for nom in ("default-essai", "poste-essai"):
            foyer = self.hermes / "profiles" / nom
            foyer.mkdir(parents=True, exist_ok=True)
            (foyer / "config.yaml").write_text("# foyer d'essai\n", encoding="utf-8")
        self.foyer = self.hermes / "profiles" / "default-essai"
        self.faux = self.racine / "faux_hermes.py"
        self.faux.write_text(FAUX_HERMES, encoding="utf-8")
        self.journal = self.racine / "faux-hermes.jsonl"
        self.marque = self.racine / "faux-marque.json"
        self.config = self.racine / "empire.yaml"
        self.ecrire_config()

    def ecrire_config(self) -> None:
        donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
        surcharges = {
            "commandes.hermes": [sys.executable, str(self.faux)],
            "chemins.empire": str(self.racine / "vault"),
            "chemins.personnel": str(self.racine / "personnel"),
            "chemins.banc_cache": str(self.racine / "banc-secret"),
            "chemins.hermes": str(self.hermes),
            "boards.campagne": "chantier",
            "boards.production": ["default"],
            "garde.profils_en_service": list(EN_SERVICE),
            "garde.dossier_autorisations": str(self.racine / "autorisations"),
            "garde.journal": str(self.racine / "garde" / "journal.jsonl"),
            "garde.dossier_alias": str(self.racine / "bin-alias"),
            "releve.dossier": str(self.racine / "releves"),
            "playbooks.dossier_verrous": str(self.racine / "verrous"),
            "profils.orchestrateur": "default",
            "profils.suffixe_essai": "-essai",
            "profils.controleur": "controleur",
        }
        for cle, valeur in surcharges.items():
            donnees = _avec(donnees, cle, valeur)
        self.config.write_text(
            yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def reglages(self) -> dict[str, Any]:
        return config.charger(self.config)

    def marquer(self, marque: str, flux: str) -> None:
        """Le faux écrira la ligne de cette marque sur ce flux, puis rendra 0."""
        self.marque.write_text(
            json.dumps({"ligne": MARQUES[marque], "flux": flux}), encoding="utf-8"
        )

    def appels(self) -> list[dict[str, Any]]:
        if not self.journal.exists():
            return []
        return [
            json.loads(x)
            for x in self.journal.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]

    def script(self, relatif: str) -> Path:
        """Le chemin d'un lanceur copié sous `<foyer>/scripts/` (le lanceur ne lit que son
        chemin : le foyer est deux crans au-dessus)."""
        chemin = self.foyer / "scripts" / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(
            "# le lanceur de M2, tenu ici par son chemin\n", encoding="utf-8"
        )
        return chemin

    def carte_finie(self, chemin: Path) -> Path:
        """Une `kanban.db` synthétique qui porte une carte finie sans fiche de contrôle : le
        tirage d'A3 la tire toujours (controle/echantillon.py:7)."""
        chemin.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(chemin)
        try:
            con.execute(f"CREATE TABLE tasks ({COLONNES_TASKS})")
            con.execute(
                "INSERT INTO tasks (id, title, body, assignee, status, created_by, "
                "created_at, completed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    CARTE_FINIE,
                    f"Carte {CARTE_FINIE}",
                    "# Le travail\n\nUne carte finie, sans fiche de contrôle.\n",
                    "chasseur",
                    "done",
                    "chasseur",
                    1_700_000_000,
                    1_800_000_000,
                ),
            )
            con.commit()
        finally:
            con.close()
        return chemin


@pytest.fixture(autouse=True)
def isole(monkeypatch, tmp_path):
    """Chaque test hors de la machine : HOME et dossier courant sous `tmp_path`, aucun
    `empire.yaml` réel, et un appelant qui porte une variable HERMES_* et un HERMES_HOME
    ailleurs, comme un shell ou une passerelle d'un autre profil."""
    for nom in [n for n in os.environ if n.startswith("HERMES_")]:
        monkeypatch.delenv(nom)
    monkeypatch.setenv(SENTINELLE, "heritee")
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "ailleurs" / "foyer-herite"))
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    (tmp_path / "maison").mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def banc(tmp_path) -> Banc:
    return Banc(tmp_path)


def _appel(fonction):
    """(valeur, None), ou (None, l'exception) : un refus peut être une exception."""
    try:
        return fonction(), None
    except Exception as e:  # noqa: BLE001
        return None, e


def _vise_le_profil(env: dict[str, str], profil: str) -> bool:
    """HERMES_HOME est `<racine>/profiles/<profil>` (la forme que Hermes reconnaît,
    hermes_cli/main.py:606)."""
    home = env.get("HERMES_HOME")
    return (
        bool(home)
        and Path(home).name == profil
        and Path(home).parent.name == "profiles"
    )


def _sans_heritage(banc: Banc) -> None:
    appels = banc.appels()
    assert appels, "le faux hermes n'a pas été lancé"
    for appel in appels:
        assert SENTINELLE not in appel["env"], (
            f"une variable HERMES_* héritée atteint hermes : {appel['argv']}"
        )


def _appels_du_profil(banc: Banc, profil: str) -> list[dict[str, Any]]:
    trouves = []
    for appel in banc.appels():
        argv = appel["argv"]
        if any(argv[i : i + 2] == ["-p", profil] for i in range(len(argv) - 1)):
            trouves.append(appel)
    assert trouves, f"aucun appel du faux hermes ne nomme -p {profil}"
    return trouves


# ---------------------------------------------------------------- M10-1 · l'utilitaire


def _profil_hermes():
    """Le module neuf, importé dans le test : son absence est un échec du test, nommé."""
    try:
        return importlib.import_module(MODULE)
    except ImportError as e:
        pytest.fail(f"M10-1 : le module {MODULE} manque ({e})")


CAS_ENVIRONNEMENT = [
    pytest.param(
        ["hermes", "-p", "default-essai", "kanban", "list"],
        ("profiles", "default-essai"),
        id="default-essai",
    ),
    pytest.param(
        [
            sys.executable,
            "/chemin/faux_hermes.py",
            "-p",
            "default-essai",
            "cron",
            "list",
        ],
        ("profiles", "default-essai"),
        id="default-essai-commande-en-deux-mots",
    ),
    pytest.param(["hermes", "-p", "default", "cron", "list"], (), id="default"),
    pytest.param(
        ["hermes", "--profile=controleur", "cron", "list"],
        ("profiles", "controleur"),
        id="profile-egal-controleur",
    ),
    pytest.param(
        ["hermes", "--profile", "controleur", "cron", "list"],
        ("profiles", "controleur"),
        id="profile-controleur",
    ),
    pytest.param(["hermes", "kanban", "boards", "list"], (), id="sans-profil"),
]


@pytest.mark.parametrize(("argv", "sous"), CAS_ENVIRONNEMENT)
def test_m10_1_environnement_pose_hermes_home_et_retire_l_heritage(
    tmp_path, argv, sous
):
    """M10-1 : une copie de `base` sans aucune variable HERMES_* héritée, avec HERMES_HOME sur
    `<racine>/profiles/<profil>` pour un profil nommé autre que `default`, sur `<racine>` pour
    `default` ou sans profil nommé ; les autres variables restent ; `base` ne bouge pas."""
    profil_hermes = _profil_hermes()
    racine = tmp_path / "hermes"
    racine.mkdir(exist_ok=True)
    base = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path / "maison"),
        "LANG": "fr_FR.UTF-8",
        "HERMES_HOME": str(tmp_path / "ailleurs" / "profiles" / "chasseur"),
        "HERMES_PROFILE": "chasseur",
        "HERMES_KANBAN_DB": str(tmp_path / "autre.db"),
        SENTINELLE: "heritee",
    }
    avant = dict(base)
    rendu = profil_hermes.environnement(list(argv), racine, base)
    assert base == avant, "environnement a modifié la base reçue"
    assert rendu is not base
    attendu = racine.joinpath(*sous)
    assert Path(rendu["HERMES_HOME"]).resolve() == attendu.resolve()
    reste = {k: v for k, v in rendu.items() if k != "HERMES_HOME"}
    assert reste == {k: v for k, v in base.items() if not k.startswith("HERMES_")}


PROFILS_VERIFIER = [
    pytest.param("default", id="default"),
    pytest.param("default-essai", id="default-essai"),
    pytest.param("controleur", id="profile-egal-controleur"),
    pytest.param(None, id="sans-profil"),
]


@pytest.mark.parametrize("profil", PROFILS_VERIFIER)
@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_1_verifier_leve_une_erreur_dediee_sur_chaque_marque(profil, marque, flux):
    """M10-1 : la sortie ou l'erreur porte une marque : une erreur dédiée (pas une exception
    du langage) ; son message nomme le profil et la marque, jamais une valeur de la ligne."""
    profil_hermes = _profil_hermes()
    sortie = MARQUES[marque] + "\n" if flux == "stdout" else "Created t_1\n"
    erreur = MARQUES[marque] + "\n" if flux == "stderr" else ""
    with pytest.raises(Exception) as info:
        profil_hermes.verifier(profil, sortie, erreur)
    assert type(info.value).__module__ != "builtins", (
        f"une exception du langage ({type(info.value).__name__}), pas une erreur dédiée"
    )
    message = str(info.value)
    assert marque in message
    if profil is not None:
        assert profil in message
    assert TEMOIN not in message


@pytest.mark.parametrize("profil", PROFILS_VERIFIER)
def test_m10_1_verifier_laisse_passer_une_sortie_sans_marque(profil):
    """M10-1 : sans marque, `verifier` ne lève pas, sortie et erreur vides ou ordinaires."""
    profil_hermes = _profil_hermes()
    profil_hermes.verifier(profil, "", "")
    profil_hermes.verifier(
        profil,
        '{"id": "t_1"}\nNo scheduled jobs in profile.\n',
        "Warning: this profile has no gateway configured\n",
    )


# ---------------------------------------------------------------- M10-2 · les huit lanceurs


def test_m10_2_hermes_home_n_est_pose_que_par_l_utilitaire():
    """M10-2 : `/usr/bin/grep -rn 'HERMES_HOME=' src plugins --include='*.py'` ne trouve plus
    que l'utilitaire (la même recherche, en Python)."""
    assert UTILITAIRE.is_file(), f"l'utilitaire manque : {UTILITAIRE}"
    trouves = []
    for dossier in ("src", "plugins"):
        for fichier in sorted((HARNAIS / dossier).rglob("*.py")):
            texte = fichier.read_text(encoding="utf-8", errors="replace")
            for numero, ligne in enumerate(texte.splitlines(), 1):
                if "HERMES_HOME=" in ligne:
                    trouves.append(f"{fichier.relative_to(HARNAIS)}:{numero}")
    hors = [
        t
        for t in trouves
        if not t.startswith("src/empire_harnais/garde/profil_hermes.py:")
    ]
    assert hors == [], f"HERMES_HOME= posé hors de l'utilitaire : {hors}"


# ------------------------------------------------ 1. la relève (releve/operations.py)

ARGV_RELEVE = ["-p", "poste-essai", "cron", "list"]


def _jouer_releve(banc: Banc):
    from empire_harnais.releve.dossier import DossierReleve
    from empire_harnais.releve.operations import Contexte, lancer_hermes
    from empire_harnais.releve.reglages import construire

    R = construire(banc.reglages())
    ctx = Contexte(
        "poste-essai", R, DossierReleve(R.dossier_releve("poste-essai")), "preparer"
    )
    return _appel(lambda: lancer_hermes(ctx, list(ARGV_RELEVE)))


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_releve_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : `lancer_hermes` refuse un appel dont la sortie porte une marque, code 0 compris."""
    banc.marquer(marque, flux)
    rendu, exc = _jouer_releve(banc)
    assert exc is not None, f"appel accepté malgré « {marque} » sur {flux} : {rendu!r}"
    assert banc.appels(), "le faux hermes n'a pas été lancé"


def test_m10_2_releve_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, `lancer_hermes` rend la dernière ligne de la sortie."""
    rendu, exc = _jouer_releve(banc)
    assert exc is None, exc
    assert rendu == "No scheduled jobs in profile."


def test_m10_2_releve_l_environnement_vise_le_profil_nomme(banc):
    """M10-2 : l'appel `-p poste-essai` part avec HERMES_HOME sur `<racine>/profiles/poste-essai`
    (plus sur la racine), sans variable HERMES_* héritée."""
    _, exc = _jouer_releve(banc)
    assert exc is None, exc
    _sans_heritage(banc)
    for appel in _appels_du_profil(banc, "poste-essai"):
        assert _vise_le_profil(appel["env"], "poste-essai"), appel["env"]


# ------------------------------------------------ 2. la routine d'échantillonnage (controle/routine.py)


def _jouer_routine(banc: Banc):
    from empire_harnais.controle import routine

    base = banc.carte_finie(banc.racine / "routine" / "kanban.db")
    etat = banc.racine / "routine" / "etat"
    consignes = banc.racine / "routine" / "consignes"
    etat.mkdir(parents=True)
    consignes.mkdir()
    curseur = etat / "curseur.json"
    argv = [
        "--config", str(banc.config), "--db", str(base), "--board", "chantier",
        "--curseur", str(curseur), "--historique", str(etat / "historique.jsonl"),
        "--consignes", str(consignes), "--graine", "7", "--executer",
    ]  # fmt: skip
    code, exc = _appel(lambda: routine.principal(argv))
    return code, exc, curseur


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_routine_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : la routine d'A3 refuse `kanban create` marqué : code non nul ou exception, et le
    curseur n'avance pas sur la carte."""
    banc.marquer(marque, flux)
    code, exc, curseur = _jouer_routine(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    assert exc is not None or code != 0, f"appel accepté malgré « {marque} » sur {flux}"
    assert not curseur.exists(), "le curseur a avancé sur une carte refusée"


def test_m10_2_routine_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, la routine rend 0 et avance son curseur."""
    code, exc, curseur = _jouer_routine(banc)
    assert exc is None and code == 0, (exc, code)
    assert json.loads(curseur.read_text(encoding="utf-8"))["id"] == CARTE_FINIE


def test_m10_2_routine_l_environnement_sans_heritage(banc):
    """M10-2 : l'appel de la routine part sans variable HERMES_* héritée."""
    _, exc, _ = _jouer_routine(banc)
    assert exc is None, exc
    _sans_heritage(banc)


# ------------------------------------------------ 3. le lanceur du signal (lanceurs/signaux.py)


def _jouer_signaux(banc: Banc):
    from empire_harnais.lanceurs import signaux
    from empire_harnais.routines.etat import dossier_etat

    script = banc.script("decision/suivre-signaux.py")
    decision = Path(dossier_etat(banc.reglages(), banc.foyer)) / "decision"
    (decision / "fiches").mkdir(parents=True)
    (decision / "fiches" / f"{FICHE['id']}.yaml").write_text(
        yaml.safe_dump(FICHE, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    observation = {
        "fiche": FICHE["id"],
        "signal": FICHE["signaux"][0]["quoi"],
        "valeur": SEUIL,
    }
    (decision / "observations.jsonl").write_text(
        json.dumps(observation, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    code, exc = _appel(lambda: signaux.principal(script, []))
    posees = decision / "posees.json"
    cles = json.loads(posees.read_text(encoding="utf-8")) if posees.exists() else []
    return code, exc, cles


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_signaux_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : le lanceur du signal refuse `kanban create` marqué : code non nul ou exception,
    et la clé n'entre pas dans `posees.json`."""
    banc.marquer(marque, flux)
    code, exc, cles = _jouer_signaux(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    assert exc is not None or code != 0, f"appel accepté malgré « {marque} » sur {flux}"
    assert cles == [], "la clé d'un appel refusé a été notée"


def test_m10_2_signaux_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, le lanceur rend 0 et note la clé posée."""
    code, exc, cles = _jouer_signaux(banc)
    assert exc is None and code == 0, (exc, code)
    assert len(cles) == 1


def test_m10_2_signaux_l_environnement_vise_le_profil_du_foyer(banc):
    """M10-2 : l'appel `-p default-essai` part avec HERMES_HOME sur
    `<racine>/profiles/default-essai`, sans variable HERMES_* héritée."""
    _, exc, _ = _jouer_signaux(banc)
    assert exc is None, exc
    _sans_heritage(banc)
    for appel in _appels_du_profil(banc, "default-essai"):
        assert _vise_le_profil(appel["env"], "default-essai"), appel["env"]


# ------------------------------------------------ 4. le lanceur de l'échantillonnage (lanceurs/echantillonnage.py)


def _jouer_echantillonnage(banc: Banc):
    from empire_harnais.lanceurs import echantillonnage
    from empire_harnais.routines.etat import dossier_etat

    script = banc.script("controle/echantillonner.py")
    banc.carte_finie(banc.hermes / "kanban" / "boards" / "chantier" / "kanban.db")
    curseur = (
        Path(dossier_etat(banc.reglages(), banc.foyer)) / "controle" / "curseur.json"
    )
    code, exc = _appel(lambda: echantillonnage.principal(script))
    return code, exc, curseur


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_echantillonnage_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : le lanceur de l'échantillonnage refuse `kanban create` marqué : code non nul ou
    exception, et le curseur n'avance pas sur la carte."""
    banc.marquer(marque, flux)
    code, exc, curseur = _jouer_echantillonnage(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    assert exc is not None or code != 0, f"appel accepté malgré « {marque} » sur {flux}"
    assert not curseur.exists(), "le curseur a avancé sur une carte refusée"


def test_m10_2_echantillonnage_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, le lanceur rend 0 et avance son curseur."""
    code, exc, curseur = _jouer_echantillonnage(banc)
    assert exc is None and code == 0, (exc, code)
    assert json.loads(curseur.read_text(encoding="utf-8"))["id"] == CARTE_FINIE


def test_m10_2_echantillonnage_l_environnement_vise_le_profil_du_foyer(banc):
    """M10-2 : l'appel `-p default-essai` part avec HERMES_HOME sur
    `<racine>/profiles/default-essai`, sans variable HERMES_* héritée."""
    _, exc, _ = _jouer_echantillonnage(banc)
    assert exc is None, exc
    _sans_heritage(banc)
    for appel in _appels_du_profil(banc, "default-essai"):
        assert _vise_le_profil(appel["env"], "default-essai"), appel["env"]


# ------------------------------------------------ 5. l'observateur (observateur/actions.py)


def _jouer_observateur(banc: Banc):
    from empire_harnais.observateur import actions

    reglages = banc.reglages()
    return _appel(
        lambda: actions.creer_fille(
            reglages,
            "chantier",
            titre="Fille de M10",
            corps="Le corps témoin de M10.",
            assigne="chasseur",
            parent="t_mere_m10",
        )
    )


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_observateur_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : `creer_fille` refuse `kanban create` marqué : il lève, ne rend aucun identifiant."""
    banc.marquer(marque, flux)
    rendu, exc = _jouer_observateur(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    assert exc is not None, f"appel accepté malgré « {marque} » sur {flux} : {rendu!r}"


def test_m10_2_observateur_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, `creer_fille` rend l'identifiant de la carte."""
    rendu, exc = _jouer_observateur(banc)
    assert exc is None, exc
    assert isinstance(rendu, str) and rendu.startswith("t_m10_")


def test_m10_2_observateur_l_environnement_sans_heritage(banc):
    """M10-2 : l'appel de l'observateur part sans variable HERMES_* héritée."""
    _, exc = _jouer_observateur(banc)
    assert exc is None, exc
    _sans_heritage(banc)


# ------------------------------------------------ 6. les playbooks (playbooks/executer.py)


def _jouer_playbook(banc: Banc):
    from empire_harnais.playbooks.executer import executer
    from empire_harnais.playbooks.instancier import planifier

    reglages = banc.reglages()
    plan = planifier(
        copy.deepcopy(PLAYBOOK),
        instance="m10",
        board="chantier",
        parametres={"periode": "T1"},
        profils=PROFILS_PLAYBOOK,
        reglages=reglages,
    )
    return _appel(lambda: executer(plan, reglages=reglages))


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_playbook_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : `executer` refuse `kanban create` marqué : il lève, ne rend aucun identifiant."""
    banc.marquer(marque, flux)
    rendu, exc = _jouer_playbook(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    assert exc is not None, f"appel accepté malgré « {marque} » sur {flux} : {rendu!r}"


def test_m10_2_playbook_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, `executer` rend un identifiant par carte du plan."""
    rendu, exc = _jouer_playbook(banc)
    assert exc is None, exc
    assert sorted(rendu) == sorted(c["id"] for c in PLAYBOOK["cartes"])


def test_m10_2_playbook_l_environnement_sans_heritage(banc):
    """M10-2 : chaque appel du playbook part sans variable HERMES_* héritée."""
    _, exc = _jouer_playbook(banc)
    assert exc is None, exc
    _sans_heritage(banc)


# ------------------------------------------------ 7. le relevé de Pulse (pulse/releve.py)


def _jouer_pulse(banc: Banc):
    from empire_harnais.pulse import releve

    reglages = config.fusionner(
        banc.reglages(), {"pulse": {"sources": ["cron_hermes"]}}
    )
    return _appel(lambda: releve.capturer(reglages))


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_pulse_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : le relevé refuse `profile list` marqué : il lève, ou la capture est en échec
    (`defaut_de_capture` la dit illisible, comme une commande qui n'a pas pu tourner)."""
    from empire_harnais.pulse.releve import defaut_de_capture

    banc.marquer(marque, flux)
    textes, exc = _jouer_pulse(banc)
    assert banc.appels(), "le faux hermes n'a pas été lancé"
    if exc is None:
        assert (
            defaut_de_capture("profils.txt", textes.get("profils.txt", "")) is not None
        ), f"capture acceptée malgré « {marque} » sur {flux}"


def test_m10_2_pulse_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, le relevé porte la liste des profils et la liste des routines de
    chacun, toutes lisibles."""
    from empire_harnais.pulse.releve import defaut_de_capture

    textes, exc = _jouer_pulse(banc)
    assert exc is None, exc
    assert set(textes) == {"profils.txt", "cron-default.txt", "cron-default-essai.txt"}
    for nom, texte in textes.items():
        assert defaut_de_capture(nom, texte) is None, (nom, texte)


def test_m10_2_pulse_l_environnement_vise_le_profil_nomme(banc):
    """M10-2 : l'appel `-p default-essai cron list` part avec HERMES_HOME sur
    `<racine>/profiles/default-essai`, et aucun appel ne porte de variable HERMES_* héritée."""
    _, exc = _jouer_pulse(banc)
    assert exc is None, exc
    _sans_heritage(banc)
    for appel in _appels_du_profil(banc, "default-essai"):
        assert _vise_le_profil(appel["env"], "default-essai"), appel["env"]


# ------------------------------------------------ 8. le relais (routines/relais.py)

# Le relais ne lance pas `commandes.hermes` : il lance le script d'origine par l'interpréteur
# (routines/relais.py:51-60). La commande factice est donc ce script d'origine, qui écrit la
# marque voulue (lecture de l'auteur des tests, à juger : rapport, points au pilote).
ORIGINE = """\
import json
import sys
from pathlib import Path

MARQUE = Path({marque!r})
if MARQUE.is_file():
    voulu = json.loads(MARQUE.read_text(encoding="utf-8"))
    flux = sys.stderr if voulu["flux"] == "stderr" else sys.stdout
    print(voulu["ligne"], file=flux, flush=True)
print("alerte temoin de M10")
with open({compte!r}, "a", encoding="utf-8") as f:
    f.write("lance\\n")
"""


def _jouer_relais(banc: Banc):
    from empire_harnais.routines import relais
    from empire_harnais.routines.etat import lire_boite

    origine = banc.racine / "origine" / "origine_m10.py"
    origine.parent.mkdir()
    compte = banc.racine / "origine-lancements.txt"
    origine.write_text(
        ORIGINE.format(marque=str(banc.marque), compte=str(compte)), encoding="utf-8"
    )
    etat = banc.racine / "etat-relais"
    etat.mkdir()
    code, exc = _appel(lambda: relais.relayer(banc.reglages(), etat, origine, delai=60))
    lances = (
        len(compte.read_text(encoding="utf-8").splitlines()) if compte.exists() else 0
    )
    return code, exc, lire_boite(etat), lances


@pytest.mark.parametrize(("marque", "flux"), CAS_MARQUES)
def test_m10_2_relais_refuse_l_appel_marque(banc, marque, flux):
    """M10-2 : le relais refuse une origine dont la sortie porte une marque, code 0 compris :
    code non nul ou exception."""
    banc.marquer(marque, flux)
    code, exc, _, lances = _jouer_relais(banc)
    assert lances == 1, "l'origine n'a pas été lancée une fois"
    assert exc is not None or code != 0, f"appel accepté malgré « {marque} » sur {flux}"


def test_m10_2_relais_sans_marque_comme_avant(banc):
    """M10-2 : sans marque, le relais rend 0 et l'origine qui parle donne une alerte N2."""
    code, exc, boite, lances = _jouer_relais(banc)
    assert exc is None and code == 0, (exc, code)
    assert lances == 1
    assert [a["niveau"] for a in boite] == ["N2"]
    assert "alerte temoin de M10" in boite[0]["texte"]


# ---------------------------------------------------------------- M10-3 · la doc


def test_m10_3_la_doc_des_portes_dit_la_garde_sa_raison_et_les_huit_lanceurs():
    """M10-3 : une section de `docs/portes.md` dit la garde (l'utilitaire, HERMES_HOME), sa
    raison (les deux marques du repli de Hermes) et les huit lanceurs."""
    texte = DOC.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## ", texte)[1:]
    mots = (
        "profil_hermes",
        "HERMES_HOME",
        "profile override failed",
        "Saved profile",
        *HUIT,
    )
    meilleure = max(sections, key=lambda s: sum(m in s for m in mots), default="")
    manquants = [m for m in mots if m not in meilleure]
    assert manquants == [], f"aucune section de docs/portes.md ne dit : {manquants}"
