"""M2-5 et M2-7 : l'environnement de routine des deux lanceurs, et `docs/lanceurs.md`.

Les deux lanceurs tournent comme Hermes les lance : `[interpréteur, script]`, sans argument,
depuis le dossier de travail, dans un environnement réduit à `PATH` et `HOME`. Hors d'un foyer
de Hermes (aucun `config.yaml` dans son foyer), un lanceur rend 2 et n'écrit rien. Si
`empire_harnais` ne s'importe pas, le code est non nul et le message nomme le champ
`interpreter` de la routine ; aucun script n'ajoute un arbre de sources à `sys.path`. Aucun
n'ouvre le réseau, n'écrit au flux ni ne lit un `.env`.
Source : criteres.md, M2-5 et M2-7 ; cron/scheduler_script.py:400-489 de Hermes installé.
"""

from __future__ import annotations

import re

import pytest

from .aides import (
    DOC,
    ECHANTILLONNER,
    MODULE,
    SCRIPTS,
    SIGNAUX,
    Instance,
    instantane,
    sortie,
)

LANCEURS = (ECHANTILLONNER, SIGNAUX)

# Ce que la recherche de M2-5 ne doit pas trouver, chacun avec son motif. `.env` ne compte que
# comme nom de fichier (`os.environ` n'est pas un `.env`).
INTERDITS = {
    "socket": re.compile(r"\bsocket\b"),
    "urllib": re.compile(r"\burllib\b"),
    "http.client": re.compile(r"\bhttp\.client\b"),
    "EMPIRE_HARNAIS_SRC": re.compile(r"EMPIRE_HARNAIS_SRC"),
    "src/empire-harnais": re.compile(r"src/empire-harnais"),
    "flux.ecrire": re.compile(r"flux\s*\.\s*ecrire|flux\s+import\s+[^\n]*\becrire\b"),
    ".env": re.compile(r"\.env(?![A-Za-z0-9_])"),
}
SYS_PATH = re.compile(
    r"sys\.path\s*(\.\s*(append|insert|extend)\b|\+=|\[[^\]]*\]\s*=)|addsitedir"
)


def _sources() -> list:
    assert MODULE.is_dir(), f"module absent : {MODULE}"
    fichiers = sorted(p for p in MODULE.rglob("*.py") if "__pycache__" not in p.parts)
    assert fichiers, f"aucun fichier Python sous {MODULE}"
    for relatif in LANCEURS:
        script = SCRIPTS / relatif
        assert script.is_file(), f"lanceur absent : {script}"
        fichiers.append(script)
    return fichiers


def _pret(tmp_path, relatif):
    """Un foyer `default-essai` valide, le lanceur copié, de quoi agir s'il s'importait."""
    instance = Instance(tmp_path)
    instance.copier(relatif)
    instance.carte_finie()
    return instance


# ---------------------------------------------------------------- M2-5


@pytest.mark.parametrize("relatif", LANCEURS)
def test_m2_5_hors_d_un_foyer_de_hermes_le_lanceur_rend_2_et_n_ecrit_rien(
    tmp_path, relatif
):
    """M2-5 : chaque lanceur, lancé en place sous `profils/default/scripts/` du harnais (son
    foyer, `profils/default/`, n'a pas de `config.yaml`) : code 2, le refus nommé (le
    `config.yaml` ou le foyer), et ni `profils/default/scripts/` ni `tmp_path` ne changent."""
    foyer = SCRIPTS.parent
    assert not (foyer / "config.yaml").exists()
    instance = Instance(tmp_path)
    script = SCRIPTS / relatif
    assert script.is_file(), f"lanceur absent : {script}"
    avant_harnais = instantane(SCRIPTS)
    avant = instantane(instance.racine)
    proc = instance.lancer(relatif, script=script)
    assert proc.returncode == 2, sortie(proc)
    texte = sortie(proc)
    assert "config.yaml" in texte or str(foyer) in texte, texte
    assert instance.appels() == []
    assert instantane(SCRIPTS) == avant_harnais
    assert instantane(instance.racine) == avant


@pytest.mark.parametrize("relatif", LANCEURS)
def test_m2_5_sans_le_harnais_importable_le_message_nomme_interpreter(
    tmp_path, relatif
):
    """M2-5 : lancé par `[sys.executable, "-S", <script>]` (sans `site`, `empire_harnais` ne
    s'importe pas) : code non nul, un message qui nomme `interpreter`, rien d'écrit."""
    instance = _pret(tmp_path, relatif)
    avant = instantane(instance.racine)
    proc = instance.lancer(relatif, options=("-S",))
    assert proc.returncode != 0, sortie(proc)
    assert "interpreter" in sortie(proc), sortie(proc)
    assert instance.appels() == []
    assert instantane(instance.racine) == avant


def test_m2_5_ni_reseau_ni_arbre_de_sources_ni_flux_ni_env():
    """M2-5 : une recherche sur `src/empire_harnais/lanceurs/` et les deux scripts ne trouve ni
    `socket`, ni `urllib`, ni `http.client`, ni `EMPIRE_HARNAIS_SRC`, ni
    `src/empire-harnais`, ni `flux.ecrire`, ni `.env`."""
    trouves = []
    for fichier in _sources():
        texte = fichier.read_text(encoding="utf-8")
        for nom, motif in INTERDITS.items():
            if motif.search(texte):
                trouves.append(f"{fichier.relative_to(SCRIPTS.parents[2])} : {nom}")
    assert trouves == []


def test_m2_5_aucun_script_n_ajoute_un_arbre_a_sys_path():
    """M2-5 : aucun lanceur ni module n'ajoute un arbre de sources à `sys.path` : le repli de
    `profils/default/scripts/amadeus/suivi.py:12-21` n'est pas repris."""
    trouves = [
        str(f.relative_to(SCRIPTS.parents[2]))
        for f in _sources()
        if SYS_PATH.search(f.read_text(encoding="utf-8"))
    ]
    assert trouves == []


# ---------------------------------------------------------------- M2-7


def test_doc_lanceurs():
    """M2-7 : `docs/lanceurs.md` a son titre (un `# ` de tête qui nomme les lanceurs) et dit
    `--dossier`, `posees.json`, `observations.jsonl`, `interpreter`, `XDG_STATE_HOME` et
    `--verdict`."""
    assert DOC.is_file(), f"doc absente : {DOC}"
    texte = DOC.read_text(encoding="utf-8")
    premiere = next((x for x in texte.splitlines() if x.strip()), "")
    assert premiere.startswith("# ") and "lanceur" in premiere.casefold(), premiere
    mots = (
        "--dossier",
        "posees.json",
        "observations.jsonl",
        "interpreter",
        "XDG_STATE_HOME",
        "--verdict",
    )
    manquants = [m for m in mots if m not in texte]
    assert manquants == [], f"docs/lanceurs.md ne dit pas : {manquants}"
