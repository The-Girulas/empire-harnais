"""M2-9 : la carte du signal naît bloquée (J2, vague A ter).

Critères, liste fermée : `[source privée]` de la campagne, section M2-9,
avec `criteres.md` (M2-2) et `arbitrages.md` (AB2) de la vague A bis. Chaque test porte son
critère dans son nom (`test_m2_9_<n>_...`). Rien n'est exigé au-delà des critères.

- M2-9-1 : la commande que le lanceur du signal (M2-2) lance pour ouvrir la carte porte
  `--initial-status blocked`. L'option est celle de `kanban create`, valeurs `running` et
  `blocked` (`hermes_cli/kanban_parser.py:216`, `hermes_cli/kanban_db.py:107` de Hermes
  v0.22.5 installé). La preuve est l'argv construit, sans rien lancer : le lanceur est mené
  dans le processus du test (`lanceurs.signaux.principal`), `subprocess.run` remplacé par un
  relevé qui rend un code 0, `subprocess.Popen` par une fonction qui lève. La forme
  `--initial-status=blocked`, que l'analyseur de Hermes admet aussi, compte comme
  `--initial-status blocked`.
- M2-9-2 : le reste du lanceur ne change pas. L'argv, l'option retirée, est celui de M2-2,
  élément pour élément. La doc `docs/lanceurs.md` dit que la carte naît bloquée et pourquoi :
  aucun worker ne part sur elle avant qu'un humain ou le bloc la débloque. Les tests de M2
  restent verts sans modification : c'est la commande de tests du paquet.

Aucun test ne lance Hermes ni `sandbox-exec`.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from empire_harnais import config

from .aides import DOC, SIGNAUX, Instance, sortie

OPTION = "--initial-status"
VALEUR = "blocked"
SEUIL = 9
FICHE = {
    "id": "fiche-m2-9-0001",
    "palier": "D2",
    "proposant": "default",
    "signaux": [
        {
            "quoi": "retard de la livraison",
            "seuil": SEUIL,
            "reponse": "passer au second fournisseur",
            "responsable": "general-essai",
        }
    ],
    "criteres_arret": ["si la livraison n'est pas venue au 1er mars, on arrête"],
}
# Le profil du foyer, puis l'assigné de la carte (M2-3, arbitrage AB2).
FOYERS = [("default-essai", "default-essai"), ("default", "default")]


def _pret(tmp_path, monkeypatch, profil):
    """L'instance, le lanceur copié sous son foyer, une fiche et une observation au seuil sous
    le dossier d'état (HOME de l'instance, sans XDG_STATE_HOME)."""
    instance = Instance(tmp_path, profil)
    script = instance.copier(SIGNAUX)
    decision = instance.etat(monkeypatch) / "decision"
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
    return instance, script, decision


def _demande(instance) -> dict:
    """La demande que forme `decision.suivi.suivre_signaux` sur les mêmes réglages."""
    from empire_harnais.decision.suivi import suivre_signaux

    demandes = []
    suivre_signaux(
        FICHE,
        [{"signal": FICHE["signaux"][0]["quoi"], "valeur": SEUIL}],
        instance.reglages(),
        poser=demandes.append,
    )
    assert len(demandes) == 1, demandes
    return demandes[0]


class Releve:
    """`subprocess.run` remplacé : note l'argv, rend un code 0 et `{"id": …}`, ne lance rien."""

    def __init__(self) -> None:
        self.argvs: list[list[str]] = []
        self.interdits: list[str] = []

    def run(self, *args, **kwargs):
        argv = kwargs["args"] if "args" in kwargs else args[0]
        self.argvs.append([str(x) for x in argv])
        texte = '{"id": "t_m2_9_carte"}\n'
        en_texte = any(
            kwargs.get(k) for k in ("text", "universal_newlines", "encoding")
        )
        rendu = texte if en_texte else texte.encode("utf-8")
        vide = "" if en_texte else b""
        return subprocess.CompletedProcess(argv, 0, stdout=rendu, stderr=vide)

    def popen(self, *args, **kwargs):
        self.interdits.append(repr(args[:1]))
        raise AssertionError(
            "M2-9-1 : la preuve se fait sans rien lancer, or subprocess.Popen est appelé"
        )


def _mener(instance, script: Path, monkeypatch) -> tuple[int, Releve]:
    """Le lanceur mené dans le processus du test, comme Hermes le lance : sans argument, depuis
    le dossier de travail qui porte `empire.yaml`, sans `EMPIRE_CONFIG`."""
    from empire_harnais.lanceurs import signaux

    releve = Releve()
    monkeypatch.setattr(subprocess, "run", releve.run)
    monkeypatch.setattr(subprocess, "Popen", releve.popen)
    monkeypatch.chdir(instance.travail)
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    code = signaux.principal(str(script), [])
    return code, releve


def _deplier(argv: list[str]) -> list[str]:
    """`--initial-status=blocked` devient `--initial-status`, `blocked`."""
    deplie: list[str] = []
    for x in argv:
        if x.startswith(OPTION + "="):
            deplie += [OPTION, x[len(OPTION) + 1 :]]
        else:
            deplie.append(x)
    return deplie


def _sans_l_option(argv: list[str]) -> list[str]:
    """Vérifie que l'argv porte `--initial-status blocked`, une fois, après `create` ; rend
    l'argv sans cette paire."""
    deplie = _deplier(argv)
    assert deplie.count(OPTION) == 1, f"{OPTION} {VALEUR} attendu une fois : {argv}"
    i = deplie.index(OPTION)
    assert "create" in deplie[:i], (
        f"{OPTION} doit suivre la sous-commande create : {argv}"
    )
    assert deplie[i + 1 : i + 2] == [VALEUR], f"{OPTION} attendu à {VALEUR} : {argv}"
    return deplie[:i] + deplie[i + 2 :]


# ---------------------------------------------------------------- M2-9-1, l'option


@pytest.mark.parametrize("profil", [profil for profil, _ in FOYERS])
def test_m2_9_1_l_argv_construit_porte_initial_status_blocked_sans_rien_lancer(
    tmp_path, monkeypatch, profil
):
    """M2-9-1 : signal franchi, le lanceur mené sans rien lancer : code 0, un seul argv de
    `kanban create`, qui porte `--initial-status blocked` après `create`. Aucun processus :
    `subprocess.Popen` n'est jamais appelé et le faux `hermes` n'a rien noté."""
    instance, script, _ = _pret(tmp_path, monkeypatch, profil)
    code, releve = _mener(instance, script, monkeypatch)
    assert releve.interdits == []
    assert code == 0, releve.argvs
    assert len(releve.argvs) == 1, releve.argvs
    _sans_l_option(releve.argvs[0])
    assert instance.appels() == []


def test_m2_9_1_lance_comme_hermes_la_commande_porte_initial_status_blocked(
    tmp_path, monkeypatch
):
    """M2-9-1 : le lanceur copié sous le foyer `default-essai`, lancé comme Hermes le lance
    (`[interpréteur, script]`, PATH et HOME seuls) : la commande que note le faux `hermes`
    porte `--initial-status blocked` après `create`."""
    instance, _, _ = _pret(tmp_path, monkeypatch, "default-essai")
    proc = instance.lancer(SIGNAUX)
    assert proc.returncode == 0, sortie(proc)
    appels = instance.appels()
    assert len(appels) == 1, appels
    _sans_l_option(appels[0]["argv"])


# ---------------------------------------------------------------- M2-9-2, le reste


@pytest.mark.parametrize(("profil", "assigne"), FOYERS)
def test_m2_9_2_l_option_retiree_l_argv_est_celui_de_m2_2(
    tmp_path, monkeypatch, profil, assigne
):
    """M2-9-2 : l'option retirée, l'argv est celui de M2-2, élément pour élément :
    `<commandes.hermes> -p <profil du foyer> kanban --board chantier create <titre>
    --body-file <corps> --assignee <assigné> --idempotency-key <clé> --json`, le corps sous
    `<dossier d'état>/decision/corps/`."""
    instance, script, decision = _pret(tmp_path, monkeypatch, profil)
    demande = _demande(instance)
    hermes = config.commande_hermes(instance.reglages())
    code, releve = _mener(instance, script, monkeypatch)
    assert code == 0, releve.argvs
    assert len(releve.argvs) == 1, releve.argvs
    reste = _sans_l_option(releve.argvs[0])
    assert "--body-file" in reste, reste
    corps = reste[reste.index("--body-file") + 1]
    assert Path(corps).resolve().is_relative_to((decision / "corps").resolve()), corps
    attendu = [
        *hermes, "-p", profil, "kanban", "--board", "chantier", "create", demande["titre"],
        "--body-file", corps, "--assignee", assigne,
        "--idempotency-key", demande["cle"], "--json",
    ]  # fmt: skip
    assert reste == attendu


def test_m2_9_2_la_doc_dit_que_la_carte_nait_bloquee_et_pourquoi():
    """M2-9-2 : `docs/lanceurs.md` dit que la carte du signal naît bloquée
    (`--initial-status blocked`) et pourquoi : aucun worker ne part sur elle avant qu'un humain
    ou le bloc la débloque (« débloqu… », ou `unblock`, la commande de Hermes)."""
    assert DOC.is_file(), f"doc absente : {DOC}"
    texte = DOC.read_text(encoding="utf-8")
    plie = texte.casefold()
    manquants = [m for m in (f"{OPTION} {VALEUR}",) if m not in texte]
    manquants += [m for m in ("worker",) if m not in plie]
    if "débloqu" not in plie and "unblock" not in plie:
        manquants.append("débloqu… (ou unblock)")
    assert manquants == [], f"docs/lanceurs.md ne dit pas : {manquants}"
