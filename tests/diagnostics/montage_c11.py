"""Le montage des tests de C11 : le répartiteur de Hermes réduit à ce que voit le diagnostic,
le coffre d'essai, l'espion des fichiers ouverts et des dossiers listés.

Spécification : `[source privée]`.

Le répartiteur suit le code installé de Hermes v0.22.5 :
- un rappel reçoit la charge entière s'il accepte `**kwargs`, sinon les seuls noms qu'il
  déclare (hermes_cli/plugins_dispatch.py:231-244) ;
- `pre_tool_call` : chaque rappel est appelé ; celui qui lève donne un refus
  (plugins_dispatch.py:277, 290-293) ; le premier `block` valide refuse l'appel
  (hermes_cli/plugins.py:1941-1981) ; un appel refusé n'a pas de `transform_tool_result`
  (model_tools.py:942-944) ;
- `transform_tool_result` : le premier texte rendu remplace le résultat, un rappel qui lève est
  sauté (model_tools.py:849-866 ; plugins_dispatch.py:256-294).

Seules les portes (B1) sont remplacées, par un gardien qui laisse passer : elles lisent Hermes.
L'irréversible et le crochet d'écriture sont les vrais. Le module du crochet se charge dans
chaque test, jamais à la collecte : tant qu'il n'existe pas, chaque test échoue en le disant.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import itertools
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais import portes as portes_module

DEPOT = Path(__file__).resolve().parents[2]
MODULE = "empire_harnais.diagnostics.crochet"
CLE = "diagnostics_empire"
SESSION = "20261116_230000_c11"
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
# Les rappels du diagnostic, à leur rang d'enregistrement (C11-1).
RANG_PRE, RANG_TRANSFORM = 4, 5
# La porte de lecture de R20 (C12), que ce répartiteur ne juge pas : C11 juge le diagnostic, et
# ses essais écrivent dans les zones en tant que Juriste.
RANG_LECTURE = 6
# Un motif propre aux réglages de l'essai : le socle ne le connaît pas (C11-9, les motifs).
MOTIF_ESSAI = "CLEF-[0-9]{6}"
_COMPTEUR = itertools.count()


def clef_essai() -> str:
    """Une chaîne qui répond à MOTIF_ESSAI, construite à l'exécution."""
    return "CLEF" + "-" + "".join(str(i) for i in range(1, 7))


def crochet_module():
    """Le module du crochet ; s'il manque, un échec qui le dit."""
    try:
        return importlib.import_module(MODULE)
    except ModuleNotFoundError as e:
        if e.name == MODULE:
            pytest.fail(f"le module {MODULE} n'existe pas encore (paquet C11)")
        raise


def diag():
    return importlib.import_module("empire_harnais.diagnostics")


def charger_plugin():
    """Le module du plugin, chargé depuis plugins/empire/ sous un nom neuf."""
    nom = f"plugin_empire_c11_{next(_COMPTEUR)}"
    spec = importlib.util.spec_from_file_location(
        nom, DEPOT / "plugins" / "empire" / "__init__.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def etat(racine: Path) -> dict[str, tuple]:
    """Chaque entrée sous `racine` : type, taille, date de modification. Rien n'est lu."""
    vu = {}
    for p in sorted(racine.rglob("*")):
        st = p.lstat()
        vu[str(p.relative_to(racine))] = (p.is_dir(), st.st_size, st.st_mtime_ns)
    return vu


def _ecarts(avant: dict, apres: dict) -> list[str]:
    return sorted(k for k in set(avant) | set(apres) if avant.get(k) != apres.get(k))


# ---------------------------------------------------------------- l'espion


_PILE: list[dict[str, list[str]]] = []


def _audit(evenement: str, args: tuple) -> None:
    if not _PILE or not args:
        return
    if evenement == "open":
        cle = "ouverts"
    elif evenement in ("os.scandir", "os.listdir"):
        cle = "listes"
    else:
        return
    chemin = args[0]
    if isinstance(chemin, (str, bytes, os.PathLike)):
        try:
            _PILE[-1][cle].append(os.path.realpath(os.fsdecode(os.fspath(chemin))))
        except (TypeError, ValueError):
            pass


sys.addaudithook(_audit)


class Espion:
    """Les fichiers ouverts et les dossiers listés pendant le bloc `with`, chemins réels, sous
    `racine` seulement (les modules de Python et du harnais ne comptent pas)."""

    def __init__(self, racine: Path):
        self.racine = os.path.realpath(racine)
        self._vus: dict[str, list[str]] = {"ouverts": [], "listes": []}

    def __enter__(self) -> Espion:
        _PILE.append(self._vus)
        return self

    def __exit__(self, *exc) -> None:
        for i in range(len(_PILE) - 1, -1, -1):
            if _PILE[i] is self._vus:
                del _PILE[i]
                break

    def _sous(self, cle: str) -> list[str]:
        r = self.racine
        return [p for p in self._vus[cle] if p == r or p.startswith(r + os.sep)]

    @property
    def ouverts(self) -> list[str]:
        return self._sous("ouverts")

    @property
    def listes(self) -> list[str]:
        return self._sous("listes")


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


class Passe:
    """Les portes d'essai : elles laissent tout passer et notent chaque outil vu."""

    def __init__(self):
        self.appels: list[str] = []

    def pre_tool_call(self, tool_name: str = "", args=None, **_charge):
        self.appels.append(tool_name)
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
        nom: valeur
        for nom, valeur in charge.items()
        if nom in parametres and parametres[nom].kind in sortes
    }


def charge_pre(outil, args, *, session=SESSION, appel="call_c11", task_id="") -> dict:
    """La charge de `pre_tool_call` (hermes_cli/plugins.py:1957-1961), plus le champ que le
    répartiteur ajoute (plugins_dispatch.py:272-273)."""
    return {
        "tool_name": outil,
        "args": args,
        "task_id": task_id,
        "session_id": session,
        "tool_call_id": appel,
        "turn_id": "turn-c11",
        "api_request_id": "req-c11",
        "middleware_trace": [],
        "telemetry_schema_version": "hermes.observer.v1",
    }


def charge_transform(
    outil, args, resultat, *, session=SESSION, appel="call_c11", task_id="", status="ok"
) -> dict:
    """La charge de `transform_tool_result` (model_tools.py:857-861)."""
    return {
        "tool_name": outil,
        "args": args,
        "result": resultat,
        "task_id": task_id,
        "session_id": session,
        "tool_call_id": appel,
        "turn_id": "turn-c11",
        "api_request_id": "req-c11",
        "duration_ms": 3,
        "status": status,
        "error_type": None if status == "ok" else "tool_error",
        "error_message": None if status == "ok" else "échec d'essai",
        "telemetry_schema_version": "hermes.observer.v1",
    }


@dataclass
class Issue:
    """Ce qu'un appel a donné : le refus éventuel, le résultat de l'outil et celui que voit le
    modèle, et ce qu'ont fait les seuls rappels du diagnostic."""

    refus: str | None
    original: str
    final: str | None
    ouverts: list[str] = field(default_factory=list)
    listes: list[str] = field(default_factory=list)
    ecarts: list[str] = field(default_factory=list)
    leve: list[str] = field(default_factory=list)
    rendus_pre: list = field(default_factory=list)


class Hermes:
    """Le répartiteur réduit : `pre_tool_call` sur chaque rappel, l'outil, puis
    `transform_tool_result`. Les rappels du diagnostic sont suivis à part."""

    def __init__(self, ctx: Ctx, racine: Path):
        self.ctx = ctx
        self.racine = racine
        sortes = [n for n, _ in ctx.crochets]
        if sortes != SORTES:
            pytest.fail(
                f"le plugin enregistre {len(sortes)} crochets, {sortes} ; C11 en veut six, "
                f"{SORTES} : le branchement du diagnostic manque"
            )
        self.pre_diag = ctx.crochets[RANG_PRE][1]
        self.trans_diag = ctx.crochets[RANG_TRANSFORM][1]
        self._n = itertools.count()

    def _suivi(self, issue: Issue | None, rappel: Callable, charge: dict):
        if issue is None:
            return rappel(**kwargs_pour(rappel, charge))
        avant = etat(self.racine)
        espion = Espion(self.racine)
        try:
            with espion:
                return rappel(**kwargs_pour(rappel, charge))
        except Exception as e:
            issue.leve.append(f"{type(e).__name__} : {e}")
            raise
        finally:
            # Hors de l'espion : le relevé de l'état liste des dossiers lui aussi.
            issue.ouverts += espion.ouverts
            issue.listes += espion.listes
            issue.ecarts += _ecarts(avant, etat(self.racine))

    def pre(self, outil, args, *, session=SESSION, appel="call_c11", task_id="",
            issue: Issue | None = None) -> str | None:  # fmt: skip
        """Le refus de l'appel, ou None : chaque rappel est appelé, le premier blocage valide
        l'emporte, un rappel qui lève refuse (hermes_cli/plugins.py:1958 : des arguments qui
        ne sont pas une table deviennent `{}`)."""
        args = args if isinstance(args, dict) else {}
        charge = charge_pre(outil, args, session=session, appel=appel, task_id=task_id)
        refus = None
        for rang, (nom, rappel) in enumerate(self.ctx.crochets):
            if nom != "pre_tool_call" or rang == RANG_LECTURE:
                continue
            suivi = issue if rang == RANG_PRE else None
            try:
                rendu = self._suivi(suivi, rappel, charge)
            except Exception as e:
                rendu = {"action": "block", "message": f"le rappel {rang} a levé : {e}"}
            if suivi is not None:
                suivi.rendus_pre.append(rendu)
            if (
                refus is None
                and isinstance(rendu, dict)
                and rendu.get("action") == "block"
                and isinstance(rendu.get("message"), str)
                and rendu["message"]
            ):
                refus = rendu["message"]
        return refus

    def transform(self, outil, args, resultat, *, session=SESSION, appel="call_c11",
                  task_id="", status="ok", issue: Issue | None = None):  # fmt: skip
        """Le résultat que voit le modèle : le premier texte rendu, sinon le résultat."""
        charge = charge_transform(
            outil, args, resultat, session=session, appel=appel, task_id=task_id,
            status=status,
        )  # fmt: skip
        for rang, (nom, rappel) in enumerate(self.ctx.crochets):
            if nom != "transform_tool_result":
                continue
            suivi = issue if rang == RANG_TRANSFORM else None
            try:
                rendu = self._suivi(suivi, rappel, charge)
            except Exception:
                continue
            if isinstance(rendu, str):
                return rendu
        return resultat

    def appeler(self, outil, args, faire: Callable[[], object], *, resultat=None,
                session=SESSION, appel=None, status="ok", task_id="") -> Issue:  # fmt: skip
        """Un appel entier. `faire` joue l'outil ; `resultat` est ce qu'il rend."""
        appel = f"call_c11_{next(self._n)}" if appel is None else appel
        original = (
            resultat
            if resultat is not None
            else json.dumps(
                {"bytes_written": 1, "dirs_created": False, "verified": True}
            )
        )
        issue = Issue(refus=None, original=original, final=None)
        issue.refus = self.pre(
            outil, args, session=session, appel=appel, task_id=task_id, issue=issue
        )
        if issue.refus is not None:
            return issue
        faire()
        issue.final = self.transform(
            outil, args, original, session=session, appel=appel, task_id=task_id,
            status=status, issue=issue,
        )  # fmt: skip
        return issue

    def ecrire_fichier(
        self, chemin: Path | str, contenu: str, *, path=None, **options
    ) -> Issue:
        """`write_file` de `contenu` dans `chemin` ; `path` est l'argument tel qu'écrit."""
        cible = Path(chemin)

        def faire():
            ecrire(cible, contenu)

        args = {"path": str(chemin) if path is None else path, "content": contenu}
        options.setdefault(
            "resultat",
            json.dumps(
                {
                    "bytes_written": len(contenu.encode("utf-8")),
                    "dirs_created": False,
                    "verified": True,
                }  # fmt: skip
            ),
        )
        return self.appeler("write_file", args, faire, **options)


def joint(issue: Issue) -> str | None:
    """Le texte joint au résultat, ou None si rien ne l'est. L'écriture doit être passée et
    aucun rappel du diagnostic ne doit avoir levé."""
    assert issue.refus is None, f"l'écriture est refusée : {issue.refus}"
    assert issue.leve == [], f"un rappel du diagnostic a levé : {issue.leve}"
    assert all(r is None for r in issue.rendus_pre), (
        f"le pre_tool_call du diagnostic rend une directive : {issue.rendus_pre}"
    )
    if issue.final == issue.original:
        return None
    objet = json.loads(issue.final)
    assert isinstance(objet, dict), (
        f"le résultat rendu n'est pas un objet JSON : {issue.final!r}"
    )
    assert CLE in objet, f"le résultat rendu n'a pas la clé {CLE} : {issue.final!r}"
    return objet[CLE]


def rien(issue: Issue) -> None:
    """L'écriture passe, rien n'est joint, aucun rappel du diagnostic ne lève."""
    assert joint(issue) is None
    assert issue.final == issue.original


# ---------------------------------------------------------------- le coffre d'essai


def ecrire_reglages(racine: Path, nom: str, donnees: dict) -> Path:
    """Un empire.yaml d'essai, chargé une fois par le chargeur : un essai mal formé échoue au
    montage, nommé, et non dans le crochet."""
    fichier = racine / nom
    # Vague 2 (V2-10) : sans la table du général de la Forge, la garde de la config de Hermes
    # juge tout profil en panne et refuse toute écriture sous chemins.hermes.
    donnees = {**donnees, "generaux": {"forge": {}, **(donnees.get("generaux") or {})}}
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    config.charger(fichier)
    return fichier


class Essai:
    """Trois coffres (un dossier `.obsidian` à leur racine), deux zones, des réglages : la zone
    personnelle est dans le coffre du Juriste, pour que son parcours la croise."""

    def __init__(self, racine: Path, monkeypatch):
        self.racine = racine
        self.mp = monkeypatch
        self.juridique = racine / "Juridique"
        self.finances = racine / "Finances"
        self.vie = racine / "Carnet"
        self.coffre = self.juridique / "Coffre"
        self.reserve = racine / "Reserve"
        for d in (self.juridique, self.finances, self.vie):
            (d / ".obsidian").mkdir(parents=True)
        for d in (self.coffre, self.reserve, racine / "Empire"):
            d.mkdir(parents=True, exist_ok=True)
        self.donnees = {
            "chemins": {
                "empire": str(racine / "Empire"),
                "flux": str(racine / "Empire" / "Flux"),
                "personnel": str(self.coffre),
                "banc_cache": str(self.reserve),
                "hermes": str(racine / "hermes"),
            },
            "secrets": {"motifs": [*config.du_socle("secrets.motifs"), MOTIF_ESSAI]},
            "irreversible": {"classes_instance": []},
        }
        self.cfg = ecrire_reglages(racine, "empire.yaml", self.donnees)

    def reglages_avec(self, plus: dict, nom: str = "empire-plus.yaml") -> Path:
        return ecrire_reglages(self.racine, nom, config.fusionner(self.donnees, plus))

    def ecrire(self, chemin: Path, texte: str) -> Path:
        return ecrire(chemin, texte)

    def brancher(self, profil: str | None, *, cfg: Path | None = None) -> Hermes:
        """Le profil de l'appel, tel que Hermes le pose (registres/redacteur.py:28), puis le
        plugin enregistré avec `empire_config` absolu."""
        for nom in ("HERMES_PROFILE", "HERMES_PROFILE_NAME"):
            if profil is None:
                self.mp.delenv(nom, raising=False)
            else:
                self.mp.setenv(nom, profil)
        self.mp.setattr(
            portes_module.Portes,
            "depuis_hermes",
            classmethod(lambda cls, ctx, chemin_config=None: Passe()),
        )
        ctx = Ctx({"empire_config": str(cfg or self.cfg)}, profil)
        charger_plugin().register(ctx)
        return Hermes(ctx, self.racine)

    def attendu(self, domaine: str, fichier: Path, avant: str | None, *,
                racine: Path | None, cfg: Path | None = None) -> str | None:  # fmt: skip
        """Le texte de `formater` pour cette écriture, calculé par les fonctions de C6 avec les
        réglages de l'essai : sans sonde, ses motifs, ses zones."""
        d = diag()
        reglages = config.charger(cfg or self.cfg)
        motifs = config.valeur(
            reglages, "secrets.motifs", config.du_socle("secrets.motifs")
        )
        resultat = d.apres_ecriture(
            domaine,
            Path(fichier).resolve(),
            avant,
            racine=None if racine is None else Path(racine).resolve(),
            sonde=None,
            motifs=motifs,
            interdits=d.zones_interdites(reglages),
        )
        return d.formater(resultat)

    def demonter(self) -> None:
        from empire_harnais.irreversible import crochets

        crochets.configurer(None)
