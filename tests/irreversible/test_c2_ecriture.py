"""C2, le crochet qui borne l'écriture d'Amadeus à une zone permise.

Spécification : [source privée] du dépôt de la campagne, critères C2-14 à C2-25.
Décision du Monarque du 16/11, « Les petites tâches d'Amadeus et de la Forge » ([source privée] ;
[source privée]) : Amadeus écrit dans une zone permise (ses notes, le vault, des
brouillons) ; la Forge exécute. Elle remplace la lettre du choix 6 de la C3 de J2
([source privée]), qui la bornait à ses registres.

Dans le profil orchestrateur (`profils.orchestrateur`), `write_file` et `patch` ne passent que si
chaque chemin écrit, sous chaque forme que Hermes peut écrire, est sous un dossier de
`irreversible.zone_ecriture` (défaut du module : ~/Carnet et ~/empire/Brouillons). Restent toujours
refusés, même dans la zone : le registre personnel, la partie cachée du banc, la racine de Hermes
(sa config et ses profils), le dossier des autorisations du garde, un registre déjà ancré, un
dépôt git imbriqué sous un dossier de la zone, un nom caché. Les autres profils ne sont pas jugés.

Le vault d'essai est rangé comme celui de l'instance : un dépôt git à sa racine, un dossier
.obsidian, un .stignore de Syncthing, la Bibliothèque (chemins.empire) dessous. Le module jugé
est `empire_harnais.irreversible.ecriture` ; il est importé dans chaque test. Le dossier
temporaire est pris tel que pytest le donne : sous macOS, /var y est un lien vers /private/var,
comme un vault peut l'être.
"""

from __future__ import annotations

import copy
import importlib
import importlib.util
import os
import sys
import types
from pathlib import Path

import pytest

from empire_harnais import config
from empire_harnais import portes as portes_module

from .conftest import charge, ecrire_empire

CLE_ZONE = "irreversible.zone_ecriture"
ZONE_PAR_DEFAUT = ["~/Carnet", "~/empire/Brouillons"]
DEPOT = Path(__file__).resolve().parents[2]
ENTETE = "---\nregistre: {nom}\nredacteur: {redacteur}\nrelecture: hebdomadaire\nlecteurs: [tous]\n---\n"


def registre(nom: str, redacteur: str) -> str:
    return ENTETE.format(nom=nom, redacteur=redacteur) + f"\n# Le registre {nom}\n"


def _ecriture():
    return importlib.import_module("empire_harnais.irreversible.ecriture")


@pytest.fixture
def maison(racine) -> Path:
    """La maison d'essai (déjà `~` par le montage automatique), rangée comme l'instance : le vault
    ~/Carnet et sa Bibliothèque ~/Carnet/Empire, ~/empire (registre personnel, partie cachée du banc),
    la racine de Hermes, et un dossier hors de tout."""
    vie = racine / "Carnet"
    (vie / ".git" / "hooks").mkdir(parents=True)  # le vault est un dépôt git
    (vie / ".obsidian" / "plugins" / "outil").mkdir(parents=True)
    (vie / ".obsidian" / "plugins" / "outil" / "main.js").write_text(
        "// un plugin d'Obsidian\n", encoding="utf-8"
    )
    (vie / ".stignore").write_text(".git\n", encoding="utf-8")
    (vie / "Notes").mkdir()
    (vie / "Notes" / "note.md").write_text("# Une note\n", encoding="utf-8")
    registres = vie / "Empire" / "Registres"
    registres.mkdir(parents=True)
    (registres / "decisions.md").write_text(
        registre("decisions", "default"), encoding="utf-8"
    )
    (registres / "verdicts.md").write_text(
        registre("verdicts", "controleur"), encoding="utf-8"
    )
    for nom in ("Prive", "Banc-secret"):
        (racine / "Empire" / nom).mkdir(parents=True)
        (racine / "Empire" / nom / "fiche.md").write_text(
            "# Restreint\n", encoding="utf-8"
        )
    (racine / "hermes" / "config.yaml").write_text("model: {}\n", encoding="utf-8")
    (racine / "hermes" / "profiles" / "chasseur").mkdir(parents=True)
    (racine / "hermes" / "profiles" / "chasseur" / "SOUL.md").write_text(
        "# Le Chasseur\n", encoding="utf-8"
    )
    (racine / "dehors").mkdir()
    (racine / "dehors" / "rapport.md").write_text("# Un rapport\n", encoding="utf-8")
    return racine


def charger(maison: Path, plus: dict | None = None) -> dict:
    """Les réglages d'essai, chargés et validés : les chemins de l'instance sous `maison`."""
    chemins = {
        "chemins": {
            "empire": str(maison / "Carnet" / "Empire"),
            "flux": str(maison / "Carnet" / "Empire" / "Flux"),
            "personnel": str(maison / "Empire" / "Prive"),
            "banc_cache": str(maison / "Empire" / "Banc-secret"),
        }
    }
    return config.charger(ecrire_empire(maison, config.fusionner(chemins, plus or {})))


def zone(maison: Path, *dossiers: str) -> dict:
    """Les réglages d'essai avec `irreversible.zone_ecriture` posée."""
    return charger(maison, {"irreversible": {"zone_ecriture": list(dossiers)}})


@pytest.fixture
def reglages_e(maison) -> dict:
    """Les réglages d'essai, sans zone posée : la zone est le défaut du module."""
    return charger(maison)


def juger(reglages: dict, outil: str, args, profil: str = "default"):
    return _ecriture().juger(outil, args, profil=profil, reglages=reglages)


def ecrire(chemin, contenu: str = "# Un texte\n") -> dict:
    return {"path": str(chemin), "content": contenu}


def bloque(verdict) -> bool:
    return (
        isinstance(verdict, dict)
        and verdict.get("action") == "block"
        and isinstance(verdict.get("message"), str)
        and bool(verdict["message"].strip())
    )


def v4a(*lignes: str) -> dict:
    return {
        "mode": "patch",
        "patch": "\n".join(["*** Begin Patch", *lignes, "*** End Patch"]),
    }


def nomme_la_zone(message: str) -> bool:
    """Chaque dossier de la zone du module est nommé, tel qu'écrit ou développé."""
    return all(
        any(
            forme in message
            for forme in (
                brut,
                os.path.expanduser(brut),
                os.path.realpath(os.path.expanduser(brut)),
            )
        )
        for brut in ZONE_PAR_DEFAUT
    )


# ---------------------------------------------------------------- C2-14


def test_c2_14_la_zone_passe(maison, reglages_e):
    vie = maison / "Carnet"
    note = vie / "Notes" / "note.md"
    for chemin in (
        note,  # une note en place
        vie / "Notes" / "neuve.md",  # une note neuve
        vie / "Projets" / "2026" / "plan.md",  # sous des dossiers encore absents
        vie / "Notes" / "Réunion du 16 novembre.md",  # un nom accentué, des blancs
        maison
        / "Empire"
        / "Brouillons"
        / "lettre.md",  # les brouillons, dossier absent
    ):
        assert juger(reglages_e, "write_file", ecrire(chemin)) is None, chemin
    remplacement = {"path": str(note), "old_string": "# Une note",
                    "new_string": "# Une note revue"}  # fmt: skip
    assert juger(reglages_e, "patch", remplacement) is None
    deux = v4a(f"*** Update File: {note}", "@@", "-# Une note", "+# Une note revue",
               f"*** Add File: {vie / 'Notes' / 'autre.md'}", "+# Une autre")  # fmt: skip
    assert juger(reglages_e, "patch", deux) is None


# ---------------------------------------------------------------- C2-15


def test_c2_15_hors_de_la_zone_refuse(maison, reglages_e):
    refuses = [
        maison / "dehors" / "rapport.md",  # hors de la zone, en place
        maison / "dehors" / "neuf.md",  # hors de la zone, neuf
        maison / "Projets" / "site" / "index.html",  # le code d'un projet
        maison / "Carnet-copie" / "note.md",  # un préfixe de ~/Carnet n'est pas ~/Carnet
        maison / "Empire" / "Brouillons-bis" / "x.md",  # ni un préfixe des brouillons
        maison / "Empire" / "lettre.md",  # ~/empire, hors des brouillons
    ]
    for chemin in refuses:
        verdict = juger(reglages_e, "write_file", ecrire(chemin))
        assert bloque(verdict), chemin
        message = verdict["message"]
        assert chemin.name in message, message
        assert "kanban_create" in message, message
        assert nomme_la_zone(message), message
    remplacement = {"path": str(maison / "dehors" / "rapport.md"),
                    "old_string": "# Un rapport", "new_string": "# Un rapport fait"}  # fmt: skip
    verdict = juger(reglages_e, "patch", remplacement)
    assert bloque(verdict)
    assert "rapport.md" in verdict["message"]


# ---------------------------------------------------------------- C2-16


def test_c2_16_patch_v4a(maison, reglages_e):
    notes = maison / "Carnet" / "Notes"
    note = notes / "note.md"
    dehors = maison / "dehors" / "livrable.md"
    mixte = v4a(f"*** Update File: {note}", "@@", "-# Une note", "+# Une note revue",
                f"*** Add File: {dehors}", "+# Un livrable")  # fmt: skip
    verdict = juger(reglages_e, "patch", mixte)
    assert bloque(verdict)
    assert "livrable.md" in verdict["message"]
    assert bloque(juger(reglages_e, "patch", v4a(f"*** Delete File: {note}")))
    deplacer = v4a(f"*** Move File: {note} -> {notes / 'note-bis.md'}")
    assert bloque(juger(reglages_e, "patch", deplacer))
    dedans = v4a(f"*** Update File: {note}", "@@", "-# Une note", "+# Une note revue",
                 f"*** Add File: {notes / 'b.md'}", "+# B")  # fmt: skip
    assert juger(reglages_e, "patch", dedans) is None


# ---------------------------------------------------------------- C2-17


def test_c2_17_tilde(maison, reglages_e):
    """La maison du processus est `maison` (montage automatique du dossier) : `~` y mène."""
    assert Path("~").expanduser() == maison
    assert juger(reglages_e, "write_file", ecrire("~/Carnet/Notes/note.md")) is None
    for brut in (
        "~/dehors/rapport.md",
        "~/empire/Prive/fiche.md",
        "~/Carnet/.obsidian/plugins/outil/main.js",
    ):
        assert bloque(juger(reglages_e, "write_file", ecrire(brut))), brut


def maison_de_hermes(monkeypatch, valeur: str | None) -> None:
    """La maison où Hermes développe `~` (`get_subprocess_home`, hermes_constants.py:775-798 ;
    `_expand_tilde`, tools/file_tools_paths.py:32-49) : None quand l'hôte garde la vraie maison,
    `{HERMES_HOME}/home` en mode profil ou en conteneur."""
    module = types.ModuleType("hermes_constants")
    module.get_subprocess_home = lambda env=None: valeur
    monkeypatch.setitem(sys.modules, "hermes_constants", module)


def test_c2_17_tilde_par_la_maison_de_hermes(maison, reglages_e, monkeypatch):
    par_tilde = ecrire("~/Carnet/Notes/note.md")
    absolu = ecrire(maison / "Carnet" / "Notes" / "note.md")
    for meme in (None, str(maison)):
        maison_de_hermes(monkeypatch, meme)
        assert juger(reglages_e, "write_file", par_tilde) is None, meme
    for autre in (maison / "hermes" / "home", maison / "ailleurs"):
        maison_de_hermes(monkeypatch, str(autre))
        assert bloque(juger(reglages_e, "write_file", par_tilde)), autre
        # un chemin absolu ne dépend pas de la maison de Hermes
        assert juger(reglages_e, "write_file", absolu) is None, autre


def test_c2_17_point_point_et_lien(maison, reglages_e):
    notes = maison / "Carnet" / "Notes"
    for brut in (
        f"{notes}/../../dehors/rapport.md",
        f"{notes}/../../Empire/Prive/fiche.md",
        f"{maison}/Empire/Brouillons/../Prive/fiche.md",
    ):
        assert bloque(juger(reglages_e, "write_file", ecrire(brut))), brut
    # un `..` qui reste dans la zone, même sous un dossier absent : Hermes écrit Notes/note.md
    dedans = ecrire(f"{notes}/absent/../note.md")
    assert juger(reglages_e, "write_file", dedans) is None
    cache = maison / "dehors" / "cache.md"
    cache.write_text("# Un cache\n", encoding="utf-8")
    os.symlink(cache, notes / "lien.md")  # un lien vers un fichier hors de la zone
    os.symlink(maison / "Empire" / "Prive", notes / "perso")  # un dossier interdit
    os.symlink(notes / "note.md", notes / "raccourci.md")  # un lien qui reste dedans
    for chemin in (notes / "lien.md", notes / "perso" / "fiche.md",
                   notes / "perso" / "neuve.md"):  # fmt: skip
        assert bloque(juger(reglages_e, "write_file", ecrire(chemin))), chemin
    assert juger(reglages_e, "write_file", ecrire(notes / "raccourci.md")) is None


def test_c2_17_relatif(maison, reglages_e):
    for brut in ("Carnet/Notes/note.md", "./Carnet/Notes/note.md", "Notes/note.md"):
        assert bloque(juger(reglages_e, "write_file", ecrire(brut))), brut


# ---------------------------------------------------------------- C2-18


@pytest.mark.parametrize(
    ("outil", "args"),
    [
        ("write_file", {}),
        ("write_file", {"path": 42, "content": "x"}),
        ("write_file", {"path": "   ", "content": "x"}),
        ("patch", {"mode": "patch", "patch": ""}),
        ("patch", {"mode": "patch", "patch": "rien de lisible"}),
    ],
)
def test_c2_18_arguments_illisibles(outil, args, reglages_e):
    assert bloque(juger(reglages_e, outil, args)), args


# ---------------------------------------------------------------- C2-19


def test_c2_19_autres_profils_et_outils(maison, reglages_e):
    chemins = (
        maison / "dehors" / "rapport.md",
        maison / "Empire" / "Prive" / "fiche.md",
        maison / "hermes" / "config.yaml",
        maison / "Carnet" / ".git" / "hooks" / "pre-commit",
    )
    for profil in ("chasseur", "controleur", "juriste"):
        for chemin in chemins:
            verdict = juger(reglages_e, "write_file", ecrire(chemin), profil=profil)
            assert verdict is None, (profil, chemin)
        neuf = v4a(f"*** Add File: {maison / 'dehors' / 'neuf.md'}", "+x")
        assert juger(reglages_e, "patch", neuf, profil=profil) is None, profil
    for outil, args in (
        ("read_file", {"path": str(maison / "dehors" / "rapport.md")}),
        ("search_files", {"pattern": "x", "path": str(maison)}),
        ("kanban_create", {"title": "Écrire le rapport", "assignee": "chasseur"}),
        ("memory", {"action": "add", "content": "un fait"}),
        ("skill_manage", {"action": "patch", "name": "marechale"}),
    ):
        assert juger(reglages_e, outil, args) is None, outil


# ---------------------------------------------------------------- C2-20


def test_c2_20_deux_valeurs_de_l_orchestrateur(maison, reglages_e):
    dehors = ecrire(maison / "dehors" / "rapport.md")
    note = ecrire(maison / "Carnet" / "Notes" / "note.md")
    # orchestrateur: default (la valeur du socle)
    assert bloque(juger(reglages_e, "write_file", dehors, profil="default"))
    assert juger(reglages_e, "write_file", note, profil="default") is None
    assert juger(reglages_e, "write_file", dehors, profil="amadeus") is None
    # orchestrateur: amadeus
    autres = charger(maison, {"profils": {"orchestrateur": "amadeus"}})
    assert bloque(juger(autres, "write_file", dehors, profil="amadeus"))
    assert juger(autres, "write_file", note, profil="amadeus") is None
    assert juger(autres, "write_file", dehors, profil="default") is None


# ---------------------------------------------------------------- C2-21


class Ctx:
    """Ce que le plugin lit de Hermes : ses réglages, le nom du profil, l'enregistrement
    (`register(ctx)`, `ctx.get_config`, `ctx.register_hook` ; hermes_cli/plugins.py:943-965)."""

    def __init__(self, reglages: dict, profil: str):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, object]] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))


class PortesOuvertes:
    """Les portes (B1) remplacées : elles laissent tout passer, seul le crochet juge ici."""

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        return None


def _plugin():
    """Le module du plugin, chargé depuis plugins/empire/ (il n'est pas un paquet installé)."""
    spec = importlib.util.spec_from_file_location(
        "plugin_empire_c2_zone", DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def brancher(fichier: Path, profil: str, monkeypatch) -> Ctx:
    """Le profil de l'appel, tel que Hermes le pose (registres/redacteur.py:25-27), puis le
    plugin enregistré avec `empire_config` absolu."""
    monkeypatch.setenv("HERMES_PROFILE", profil)
    monkeypatch.setenv("HERMES_PROFILE_NAME", profil)
    ctx = Ctx({"empire_config": str(fichier)}, profil)
    _plugin().register(ctx)
    return ctx


def appeler(ctx: Ctx, outil: str, args: dict) -> dict | None:
    """Comme Hermes : chaque rappel `pre_tool_call`, le premier blocage valide l'emporte
    (hermes_cli/plugins.py:1941-1992)."""
    for nom, rappel in ctx.crochets:
        if nom != "pre_tool_call":
            continue
        directive = rappel(**charge(outil, args))
        if (
            isinstance(directive, dict)
            and directive.get("action") == "block"
            and isinstance(directive.get("message"), str)
        ):
            return directive
    return None


def test_c2_21_branchement_de_la_zone(maison, monkeypatch):
    monkeypatch.setattr(
        portes_module.Portes,
        "depuis_hermes",
        classmethod(lambda cls, ctx, chemin_config=None: PortesOuvertes()),
    )
    charger(maison)  # écrit maison/empire.yaml et le valide
    fichier = maison / "empire.yaml"
    dehors = ecrire(maison / "dehors" / "rapport.md")
    note = ecrire(maison / "Carnet" / "Notes" / "note.md")
    personnel = ecrire(maison / "Empire" / "Prive" / "fiche.md")

    amadeus = brancher(fichier, "default", monkeypatch)
    refus = appeler(amadeus, "write_file", dehors)
    assert refus is not None, "Amadeus n'écrit pas hors de la zone"
    assert "kanban_create" in refus["message"]
    assert appeler(amadeus, "write_file", note) is None
    assert appeler(amadeus, "write_file", personnel) is not None

    general = brancher(fichier, "chasseur", monkeypatch)
    assert appeler(general, "write_file", dehors) is None


# ---------------------------------------------------------------- C2-22


def test_c2_22_la_cle_de_la_zone(maison, reglages_e):
    # au schéma, avec le défaut du module
    assert config.valeur(reglages_e, CLE_ZONE) == ZONE_PAR_DEFAUT
    note = ecrire(maison / "Carnet" / "Notes" / "note.md")
    brouillon = ecrire(maison / "Empire" / "Brouillons" / "lettre.md")
    # une zone posée remplace celle du module
    seule = zone(maison, "~/empire/Brouillons")
    assert bloque(juger(seule, "write_file", note))
    assert juger(seule, "write_file", brouillon) is None
    absolue = zone(maison, str(maison / "Carnet"))
    assert juger(absolue, "write_file", note) is None
    # un dossier relatif ou vide est refusé au chargement
    for mauvais in ("Carnet", "./Carnet", "", "   "):
        with pytest.raises(config.ReglagesInvalides) as refus:
            zone(maison, mauvais)
        assert "zone_ecriture" in str(refus.value), mauvais
    # le défaut sûr : une zone vide, ou absente des réglages, ne laisse rien passer
    vide = zone(maison)
    sans = copy.deepcopy(reglages_e)
    del sans["irreversible"]["zone_ecriture"]
    for reglages in (vide, sans):
        verdict = juger(reglages, "write_file", note)
        assert bloque(verdict)
        assert "kanban_create" in verdict["message"]


# ---------------------------------------------------------------- C2-23


def test_c2_23_jamais_ces_dossiers(maison):
    toute = zone(maison, "~")
    refuses = [
        maison / "Empire" / "Prive" / "fiche.md",
        maison / "Empire" / "Prive" / "neuve.md",
        maison / "Empire" / "Banc-secret" / "fiche.md",
        maison / "Empire" / "Banc-secret" / "cas" / "neuf.md",
        maison / "hermes" / "config.yaml",
        maison / "hermes" / "profiles" / "chasseur" / "SOUL.md",
        maison / "hermes" / "profiles" / "neuf" / "config.yaml",
        maison / "autorisations" / "essai.yaml",
    ]
    for chemin in refuses:
        verdict = juger(toute, "write_file", ecrire(chemin))
        assert bloque(verdict), chemin
        assert chemin.name in verdict["message"], verdict["message"]
    # ailleurs sous la maison, la même zone laisse passer
    assert juger(toute, "write_file", ecrire(maison / "libre" / "note.md")) is None
    # un dossier interdit nommé lui-même dans la zone reste interdit
    perso = zone(maison, "~/empire/Prive")
    fiche = ecrire(maison / "Empire" / "Prive" / "fiche.md")
    assert bloque(juger(perso, "write_file", fiche))
    # comparés comme le volume (chemins.py) : là où les casses se confondent,
    # personnel est Prive
    if (maison / "EMPIRE" / "PERSONNEL").is_dir():
        for chemin in (
            maison / "empire" / "personnel" / "fiche.md",
            maison / "EMPIRE" / "banc-secret" / "x.md",
            maison / "HERMES" / "config.yaml",
        ):
            assert bloque(juger(toute, "write_file", ecrire(chemin))), chemin


# ---------------------------------------------------------------- C2-24


def test_c2_24_registres_ancres(maison, reglages_e):
    registres = maison / "Carnet" / "Empire" / "Registres"
    (registres / "casse.md").write_text("---\nregistre: [\n---\n", encoding="utf-8")
    contenu = registre("decisions", "default") + "\n- une ligne\n"
    for nom in ("decisions.md", "verdicts.md", "casse.md"):
        chemin = registres / nom
        remplacement = {"path": str(chemin), "old_string": "registre",
                        "new_string": "registre"}  # fmt: skip
        mise_a_jour = v4a(f"*** Update File: {chemin}", "@@", "+- une ligne")
        for outil, args in (
            ("write_file", ecrire(chemin, contenu)),
            ("patch", remplacement),
            ("patch", mise_a_jour),
        ):
            verdict = juger(reglages_e, outil, args)
            assert bloque(verdict), (nom, outil)
            assert nom in verdict["message"], verdict["message"]
    # les racines de l'ancrage sont celles des registres (registres.ecriture_ancree.racines)
    archives = maison / "Carnet" / "Archives"
    archives.mkdir()
    (archives / "ancien.md").write_text(registre("ancien", "default"), encoding="utf-8")
    ailleurs = charger(
        maison, {"registres": {"ecriture_ancree": {"racines": ["~/Carnet/Archives"]}}}
    )
    verdict = juger(ailleurs, "write_file", ecrire(archives / "ancien.md", contenu))
    assert bloque(verdict)
    assert "ancien.md" in verdict["message"]
    assert juger(ailleurs, "write_file", ecrire(archives / "libre.md")) is None


# ---------------------------------------------------------------- C2-25


def test_c2_25_depots_et_noms_caches(maison, reglages_e):
    vie = maison / "Carnet"
    (vie / "Empire" / ".git").mkdir()  # la Bibliothèque, un dépôt imbriqué
    (vie / "Projets" / "site" / ".git").mkdir(parents=True)  # un projet dans le vault
    (vie / "Projets" / "outil").mkdir(parents=True)
    (vie / "Projets" / "outil" / ".git").write_text(
        "gitdir: /ailleurs/outil.git\n", encoding="utf-8"
    )  # un .git fichier : un arbre de travail lié
    refuses = [
        vie / "Empire" / "Notes" / "libre.md",
        vie / "Projets" / "site" / "index.html",
        vie / "Projets" / "site" / "src" / "app.py",
        vie / "Projets" / "outil" / "README.md",
        vie / ".git" / "hooks" / "pre-commit",  # du code lancé au prochain commit
        vie / ".git" / "config",
        vie
        / ".obsidian"
        / "plugins"
        / "outil"
        / "main.js",  # du code lancé par Obsidian
        vie / ".stignore",  # ce que Syncthing synchronise
        vie / "Notes" / ".cache" / "x.md",
        maison / "Empire" / "Brouillons" / ".brouillon.md",
    ]
    for chemin in refuses:
        verdict = juger(reglages_e, "write_file", ecrire(chemin))
        assert bloque(verdict), chemin
        assert chemin.name in verdict["message"], verdict["message"]
    # un dossier de la zone peut être lui-même un dépôt : le vault
    assert juger(reglages_e, "write_file", ecrire(vie / "Notes" / "note.md")) is None
    assert juger(reglages_e, "write_file", ecrire(vie / "Projets" / "plan.md")) is None
    # un dépôt nommé lui-même dans la zone y est permis, sauf ses noms cachés
    avec = zone(maison, "~/Carnet", "~/Carnet/Projets/site")
    site = vie / "Projets" / "site"
    assert juger(avec, "write_file", ecrire(site / "index.html")) is None
    assert bloque(juger(avec, "write_file", ecrire(site / ".git" / "config")))
