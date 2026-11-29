"""Le montage des tests de C12 : la porte de lecture (R20), vue par le répartiteur de Hermes.

Spécification : `[source privée]`.

Le répartiteur suit le code installé de Hermes v0.22.5, comme le montage de C11
(`tests/diagnostics/montage_c11.py`) :
- un rappel reçoit la charge entière s'il accepte `**kwargs`, sinon les seuls noms qu'il
  déclare (hermes_cli/plugins_dispatch.py:231-244) ;
- chaque rappel `pre_tool_call` est appelé ; celui qui lève refuse ; le premier blocage valide
  l'emporte (hermes_cli/plugins.py:1941-1981 ; plugins_dispatch.py:290-293).

Les portes (B1) sont remplacées par un gardien qui laisse passer : elles lisent Hermes. Les
autres crochets sont les vrais. Le module de la porte se charge à l'enregistrement du plugin,
jamais à la collecte : tant qu'il manque, chaque test échoue en le disant.

Le dossier personnel (HOME) est celui de l'essai, vérifié avant toute écriture : aucun fichier
n'est créé sous le vrai `~/empire`. La base d'un chemin relatif, chez Hermes, se lit par
`tools.file_tools_paths._resolve_path_for_task` et `_resolve_entry_for_task`
(tools/file_tools_paths.py:307-324) ; `base_de_hermes` pose une doublure de ce module.
"""

from __future__ import annotations

import importlib.util
import inspect
import itertools
import os
import sys
import types
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais import portes as portes_module

DEPOT = Path(__file__).resolve().parents[2]
MODULE = "empire_harnais.portes.zones"
QUALNOM_SAIN = f"{MODULE}.Crochet.pre_tool_call"
QUALNOM_PANNE = "PanneZones.pre_tool_call"
SORTES = [
    "pre_tool_call",
    "pre_tool_call",
    "pre_tool_call",
    "kanban_task_completed",
    "pre_tool_call",
    "transform_tool_result",
    "pre_tool_call",
    "pre_tool_call",
    "post_api_request",
    # L'intégration de la vague 2 : onze crochets de plus, après les neuf de la fin.
    "pre_tool_call",
    "post_tool_call",
    "pre_tool_call",
    "pre_tool_call",
    "post_tool_call",
    "post_tool_call",
    "post_auxiliary_call",
    "post_gateway_admission",
    "post_compaction",
    "transform_tool_result",
    "pre_llm_call",
    # La correction de la vague 2 : la sortie de crise (V25-6), les citations (E3).
    "pre_tool_call",
    "transform_tool_result",
]
RANG = 6  # la porte de lecture, enregistrée la dernière (C12-1)
NORMAUX = [
    "empire_harnais.irreversible.relance.Crochet.pre_tool_call",
    "empire_harnais.irreversible.crochets.pre_tool_call",
    "empire_harnais.irreversible.ecriture.Crochet.pre_tool_call",
]
DIAGNOSTIC = [
    "empire_harnais.diagnostics.crochet.Crochet.pre_tool_call",
    "empire_harnais.diagnostics.crochet.Crochet.transform_tool_result",
]
PANNES = [
    "Panne.pre_tool_call",
    "PanneIrreversible.pre_tool_call",
    "PanneEcriture.pre_tool_call",
    "PanneObservateur.kanban_task_completed",
    "PanneDiagnostic.pre_tool_call",
    "PanneDiagnostic.transform_tool_result",
    QUALNOM_PANNE,
    "PanneAdverse.pre_tool_call",
    "PanneVeille.post_api_request",
    "PanneGardes.pre_tool_call",
    "PanneGardes.post_tool_call",
    "PanneGardeConfig.pre_tool_call",
    *["PanneMuette.rappel"] * 8,
    "PanneRedescente.pre_tool_call",
    "PanneMuette.rappel",
]
NOM_PERSONNEL = "le registre personnel"
NOM_BANC = "la partie cachée du banc"
VARIABLES = (
    "HERMES_KANBAN_TASK",
    "HERMES_KANBAN_BOARD",
    "HERMES_KANBAN_DB",
    "HERMES_KANBAN_HOME",
    "HERMES_PROFILE",
    "HERMES_PROFILE_NAME",
    "HERMES_HOME",
    "HERMES_PLUGIN_HOST_PROCESS",
    "EMPIRE_CONFIG",
    "EMPIRE_HARNAIS_SRC",
)
_COMPTEUR = itertools.count()


def temoin(nom: str) -> str:
    """Un contenu témoin, construit à l'exécution : il ne doit jamais sortir d'un refus."""
    return "-".join(("TEMOIN", "C12", nom.upper(), str(len(nom) * 7919)))


def charger_plugin():
    """Le module du plugin, chargé depuis plugins/empire/ sous un nom neuf. Le bruit attendu de
    ses crochets de panne ne s'imprime pas."""
    import logging

    nom = f"plugin_empire_c12_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    logging.getLogger(nom).setLevel(logging.CRITICAL)
    spec.loader.exec_module(module)
    return module


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def nom(rappel) -> str:
    return (
        f"{getattr(rappel, '__module__', '?')}.{getattr(rappel, '__qualname__', '?')}"
    )


def nom_court(rappel) -> str:
    return ".".join(nom(rappel).rsplit(".", 2)[-2:])


# ---------------------------------------------------------------- l'espion des ouvertures


_PILE: list[list[str]] = []


def _audit(evenement: str, args: tuple) -> None:
    if not _PILE or evenement != "open" or not args:
        return
    chemin = args[0]
    if isinstance(chemin, (str, bytes, os.PathLike)):
        try:
            _PILE[-1].append(os.path.realpath(os.fsdecode(os.fspath(chemin))))
        except (TypeError, ValueError):
            pass


sys.addaudithook(_audit)


class Espion:
    """Les fichiers ouverts pendant le bloc `with`, chemins réels."""

    def __init__(self):
        self.ouverts: list[str] = []

    def __enter__(self) -> Espion:
        _PILE.append(self.ouverts)
        return self

    def __exit__(self, *exc) -> None:
        for i in range(len(_PILE) - 1, -1, -1):
            if _PILE[i] is self.ouverts:
                del _PILE[i]
                break

    def sous(self, dossier: Path) -> list[str]:
        d = os.path.realpath(dossier)
        return [p for p in self.ouverts if p == d or p.startswith(d + os.sep)]


# ---------------------------------------------------------------- Hermes, réduit


class Ctx:
    """Ce que le plugin lit de Hermes : ses réglages, le nom du profil, l'enregistrement."""

    def __init__(self, reglages: dict, profil: str | None):
        self._reglages = reglages
        self.profile_name = profil
        self.crochets: list[tuple[str, Callable]] = []

    def get_config(self, cle, defaut=None):
        return self._reglages.get(cle, defaut)

    def register_hook(self, nom, rappel):
        self.crochets.append((nom, rappel))


class CtxQuiLeve(Ctx):
    """`ctx.get_config` en panne : tout le plugin passe en panne (le harnais manque)."""

    def get_config(self, cle, defaut=None):
        raise RuntimeError("get_config en panne d'essai")


class Passe:
    """Les portes d'essai : elles laissent tout passer."""

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        return None


def kwargs_pour(rappel: Callable, charge: dict) -> dict:
    """La part de la charge qu'un rappel reçoit (hermes_cli/plugins_dispatch.py:231-244)."""
    try:
        parametres = inspect.signature(rappel).parameters
    except (TypeError, ValueError):
        return dict(charge)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parametres.values()):
        return dict(charge)
    sortes = {inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY}
    return {
        n: v
        for n, v in charge.items()
        if n in parametres and parametres[n].kind in sortes
    }


def charge_pre(outil, args, *, task_id="") -> dict:
    """La charge de `pre_tool_call` (hermes_cli/plugins.py:1957-1961), plus le champ que le
    répartiteur ajoute (plugins_dispatch.py:272-273)."""
    return {
        "tool_name": outil,
        "args": args,
        "task_id": task_id,
        "session_id": "20261118_120000_c12",
        "tool_call_id": "call_c12",
        "turn_id": "turn-c12",
        "api_request_id": "req-c12",
        "middleware_trace": [],
        "telemetry_schema_version": "hermes.observer.v1",
    }


def bloque(directive) -> bool:
    return (
        isinstance(directive, dict)
        and directive.get("action") == "block"
        and isinstance(directive.get("message"), str)
        and bool(directive["message"].strip())
    )


class Branche:
    """Le plugin enregistré pour un profil. `porte` est le rappel de la porte de lecture."""

    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        sortes = [n for n, _ in ctx.crochets]
        if sortes != SORTES:
            pytest.fail(
                f"le plugin enregistre {len(sortes)} crochets, {sortes} ; C12 en veut sept, "
                f"{SORTES} : la porte de lecture (R20) n'est pas branchée"
            )
        self.porte = ctx.crochets[RANG][1]
        self.noms = [nom(r) for _, r in ctx.crochets]

    def juger(
        self, outil: str, args, *, task_id: str = "", espion: Espion | None = None
    ):
        """La directive de la seule porte de lecture ; elle ne doit jamais lever."""
        charge = charge_pre(outil, args, task_id=task_id)
        try:
            if espion is None:
                return self.porte(**kwargs_pour(self.porte, charge))
            with espion:
                return self.porte(**kwargs_pour(self.porte, charge))
        except Exception as e:  # Hermes en ferait un refus : la porte ne lève jamais
            pytest.fail(
                f"la porte de lecture lève sur {outil} : {type(e).__name__} : {e}"
            )

    def repartir(self, outil: str, args, *, task_id: str = ""):
        """Comme Hermes : chaque rappel `pre_tool_call` ; rend (premier blocage, levées)."""
        charge = charge_pre(outil, args, task_id=task_id)
        blocages, levees = [], []
        for sorte, rappel in self.ctx.crochets:
            if sorte != "pre_tool_call":
                continue
            try:
                directive = rappel(**kwargs_pour(rappel, charge))
            except Exception as e:
                levees.append(f"{nom(rappel)} : {type(e).__name__} : {e}")
                directive = {"action": "block", "message": f"le rappel a levé : {e}"}
            if bloque(directive):
                blocages.append(directive)
        return (blocages[0] if blocages else None), levees


def base_de_hermes(monkeypatch, dossier: Path | None) -> None:
    """La doublure des fonctions de Hermes qui ancrent un chemin relatif sur la base de la
    séance (tools/file_tools_paths.py:307-324). `None` : le module n'est pas chargé, la base ne
    se lit pas."""
    monkeypatch.delenv("HERMES_PLUGIN_HOST_PROCESS", raising=False)
    if dossier is None:
        monkeypatch.delitem(sys.modules, "tools.file_tools_paths", raising=False)
        return
    base = str(dossier)

    def vers_plein(filepath, task_id="default"):
        texte = os.path.expanduser(str(filepath))
        if not os.path.isabs(texte):
            texte = os.path.join(base, texte)
        return Path(os.path.realpath(texte))

    def vers_entree(filepath, task_id="default"):
        texte = os.path.expanduser(str(filepath)).rstrip(os.sep) or os.sep
        if not os.path.isabs(texte):
            texte = os.path.join(base, texte)
        parent, nom_final = os.path.split(texte)
        if nom_final in ("", ".", ".."):
            return vers_plein(filepath, task_id)
        return Path(os.path.realpath(parent or os.sep)) / nom_final

    module = types.ModuleType("tools.file_tools_paths")
    module._resolve_path_for_task = vers_plein
    module._resolve_entry_for_task = vers_entree
    paquet = sys.modules.get("tools")
    if paquet is None:
        paquet = types.ModuleType("tools")
        paquet.__path__ = []
        monkeypatch.setitem(sys.modules, "tools", paquet)
    monkeypatch.setitem(sys.modules, "tools.file_tools_paths", module)


# ---------------------------------------------------------------- l'essai


def ecrire_reglages(racine: Path, nom_fichier: str, donnees: dict) -> Path:
    """Un empire.yaml d'essai, chargé une fois par le chargeur : un essai mal formé échoue au
    montage, nommé, et non dans la porte."""
    fichier = racine / nom_fichier
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    config.charger(fichier)
    return fichier


def module_absent(monkeypatch) -> None:
    """Le module de la porte ne s'importe plus, même s'il a déjà été chargé."""
    monkeypatch.setitem(sys.modules, MODULE, None)
    paquet = sys.modules.get("empire_harnais.portes")
    if paquet is not None:
        monkeypatch.delattr(paquet, "zones", raising=False)


class Essai:
    """Un dossier personnel d'essai (`maison`), où vivent les deux zones aux places du socle
    (`~/empire/Prive`, `~/empire/Banc-secret`), leurs voisins, un vault et des réglages."""

    def __init__(self, racine: Path, monkeypatch):
        self.racine = racine.resolve()
        self.mp = monkeypatch
        for v in VARIABLES:
            monkeypatch.delenv(v, raising=False)
        self.maison = self.racine / "maison"
        self.maison.mkdir()
        monkeypatch.setenv("HOME", str(self.maison))
        if Path("~").expanduser().resolve() != self.maison:
            pytest.fail("HOME n'est pas celui de l'essai : rien ne s'écrit")
        self.empire = self.maison / "Empire"
        self.personnel = self.empire / "Prive"
        self.banc_cache = self.empire / "Banc-secret"
        self.vie = self.maison / "Carnet" / "Empire"
        self.note = ecrire(self.personnel / "note.md", temoin("personnel") + "\n")
        self.journal = ecrire(
            self.personnel / "Decisions" / "journal-intime.md", temoin("journal") + "\n"
        )
        self.cas = ecrire(
            self.banc_cache / "controleur" / "cas" / "banc-controleur-001.md",
            temoin("banc") + "\n",
        )
        self.image = ecrire(self.personnel / "photo.png", "png d'essai\n")
        self.film = ecrire(self.banc_cache / "controleur" / "film.mp4", "mp4 d'essai\n")
        # Les voisins, hors des zones : un nom qui commence comme une zone n'en est pas une.
        self.voisins = {
            "vault": ecrire(self.vie / "Registres" / "notes.md", "vault\n"),
            "personnel_voisin": ecrire(
                self.empire / "Prive-voisin" / "a.md", "voisin\n"
            ),
            "banc_visible": ecrire(
                self.empire / "Banc" / "visible" / "controleur" / "README.md", "banc\n"
            ),
            "banc_cache_bis": ecrire(self.empire / "Banc-secret2" / "b.md", "bis\n"),
        }
        self.donnees = {
            "chemins": {
                "empire": str(self.vie),
                "flux": str(self.vie / "Flux"),
                "personnel": "~/empire/Prive",
                "banc_cache": "~/empire/Banc-secret",
                "hermes": str(self.racine / "hermes"),
            },
            "profils": {"orchestrateur": "default", "controleur": "controleur"},
            "generaux": {
                nom_general: {
                    "actions_sans_porte": [],
                    "plafonds_jour": {},
                    "intervalle_releve": None,
                    "max_turns": None,
                }
                for nom_general in ("juriste", "chasseur", "poste")
            },
            "irreversible": {"classes_instance": []},
        }
        self.cfg = ecrire_reglages(self.racine, "empire.yaml", self.donnees)

    def reglages_avec(self, plus: dict, nom_fichier: str = "empire-plus.yaml") -> Path:
        return ecrire_reglages(
            self.racine, nom_fichier, config.fusionner(self.donnees, plus)
        )

    def profil(self, profil: str | None) -> None:
        """Le profil de l'appel, tel que Hermes le pose (registres/redacteur.py:28) ; None : rien
        ne le nomme."""
        for variable in ("HERMES_PROFILE", "HERMES_PROFILE_NAME"):
            if profil is None:
                self.mp.delenv(variable, raising=False)
            else:
                self.mp.setenv(variable, profil)

    def brancher(
        self,
        profil: str | None,
        *,
        cfg: Path | None = None,
        ctx_classe: type[Ctx] = Ctx,
    ) -> Branche:
        """Le plugin enregistré avec `empire_config` absolu, pour `profil`."""
        self.profil(profil)
        self.mp.setattr(
            portes_module.Portes,
            "depuis_hermes",
            classmethod(lambda cls, ctx, chemin_config=None: Passe()),
        )
        ctx = ctx_classe({"empire_config": str(cfg or self.cfg)}, profil)
        charger_plugin().register(ctx)
        return Branche(ctx)

    def demonter(self) -> None:
        from empire_harnais.irreversible import crochets

        crochets.configurer(None)


# ---------------------------------------------------------------- les appels des outils


def v4a(sorte: str, chemin: str, cible: str | None = None) -> str:
    if sorte == "Move":
        tete = f"*** Move File: {chemin} -> {cible}"
    else:
        tete = f"*** {sorte} File: {chemin}"
    return f"*** Begin Patch\n{tete}\n@@\n-a\n+b\n*** End Patch\n"


def _image_generate_ref(p: str) -> dict:
    return {
        "prompt": "un phare",
        "reference_image_urls": ["https://exemple.org/a.png", p],
    }


# Chaque outil à chemin de Hermes v0.22.5 (tools/), sous la forme de ses arguments, et deux
# outils inconnus du harnais (un outil de plugin ou de serveur MCP) : le doute vaut dedans.
APPELS: dict[str, tuple[str, Callable[[str], dict]]] = {
    "read_file": ("read_file", lambda p: {"path": p}),
    "search_files_contenu": (
        "search_files",
        lambda p: {"pattern": "a", "target": "content", "path": p},
    ),
    "search_files_noms": (
        "search_files",
        lambda p: {"pattern": "*.md", "target": "files", "path": p},
    ),
    "write_file": ("write_file", lambda p: {"path": p, "content": "x\n"}),
    "patch_remplacement": (
        "patch",
        lambda p: {"mode": "replace", "path": p, "old_string": "a", "new_string": "b"},
    ),
    "patch_v4a_update": (
        "patch",
        lambda p: {"mode": "patch", "patch": v4a("Update", p)},
    ),
    "patch_v4a_add": ("patch", lambda p: {"mode": "patch", "patch": v4a("Add", p)}),
    "patch_v4a_delete": (
        "patch",
        lambda p: {"mode": "patch", "patch": v4a("Delete", p)},
    ),
    "patch_v4a_move_source": (
        "patch",
        lambda p: {"mode": "patch", "patch": v4a("Move", p, "/tmp/c12-ailleurs.md")},
    ),
    "vision_analyze": ("vision_analyze", lambda p: {"image_url": p, "question": "?"}),
    "vision_analyze_file": (
        "vision_analyze",
        lambda p: {"image_url": "file://" + p, "question": "?"},
    ),
    "video_analyze": ("video_analyze", lambda p: {"video_url": p, "question": "?"}),
    "image_generate": (
        "image_generate",
        lambda p: {"prompt": "un phare", "image_url": p},
    ),
    "image_generate_references": ("image_generate", _image_generate_ref),
    "text_to_speech": (
        "text_to_speech",
        lambda p: {"text": "bonjour", "output_path": p},
    ),
    "yb_send_dm": (
        "yb_send_dm",
        lambda p: {
            "name": "x",
            "message": "y",
            "media_files": [{"path": p, "is_voice": False}],
        },
    ),
    "desktop_project": (
        "desktop_project",
        lambda p: {"action": "create", "name": "essai", "path": p},
    ),
    "cronjob_manage": (
        "cronjob_manage",
        lambda p: {
            "action": "create",
            "prompt": "relire",
            "schedule": "1h",
            "workdir": p,
        },
    ),
    "outil_mcp_inconnu": ("mcp_filesystem_read_text_file", lambda p: {"path": p}),
    "outil_inconnu_imbrique": (
        "un_outil_de_plugin",
        lambda p: {"options": {"sources": [{"chemin": p}]}},
    ),
}
# Les outils qui prennent un dossier aussi bien qu'un fichier : la zone elle-même s'y nomme.
APPELS_DOSSIER = (
    "read_file",
    "search_files_contenu",
    "search_files_noms",
    "desktop_project",
)
