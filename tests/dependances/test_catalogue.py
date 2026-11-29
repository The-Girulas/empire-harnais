"""Le relevé des modifications locales des plugins installés depuis un dépôt, sur copie.

Porté de [source privée] (mêmes cas, mêmes attendus), plus les plugins
installés par URL (fiche d'installation sans bloc catalogue). Git ne tourne que sur des copies :
la source n'est jamais touchée, pas même par un index.lock fugace. Les dépôts sont de vrais
dépôts git écrits dans tmp_path."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from empire_harnais.dependances import catalogue as rc

from .conftest import ecrire, lancer_cli

ENV_GIT = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "b6",
    "GIT_AUTHOR_EMAIL": "b6@exemple.invalid",
    "GIT_COMMITTER_NAME": "b6",
    "GIT_COMMITTER_EMAIL": "b6@exemple.invalid",
}


def git(dossier: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=dossier,
        env=ENV_GIT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def depot_git(dossier: Path) -> str:
    """Un dépôt git à une révision : trois lignes suivies, un état ignoré déclaré."""
    ecrire(dossier / "desktop" / "plugin.js", "ligne 1\nligne 2\nligne 3\n")
    ecrire(dossier / ".gitignore", "etat.json\n")
    git(dossier, "init", "-q")
    git(dossier, "add", "-A")
    git(dossier, "commit", "-q", "-m", "épingle")
    return git(dossier, "rev-parse", "HEAD").strip()


def noter_installation(hermes: Path, nom: str, fiche: dict) -> None:
    meta = hermes / "plugins" / ".install-metadata.json"
    lu = json.loads(meta.read_text()) if meta.is_file() else {}
    lu[nom] = fiche
    meta.write_text(json.dumps(lu))


def plugin_du_catalogue(hermes: Path, nom: str) -> Path:
    """Un plugin posé comme le fait le catalogue : dépôt git, copie de commodité, provenance."""
    dossier = hermes / "plugins" / nom
    revision = depot_git(dossier)
    ecrire(
        dossier / ".hermes-catalog.json",
        json.dumps({"catalog_name": nom, "sha": revision}),
    )
    noter_installation(hermes, nom, {"revision": revision, "pinned": True})
    return dossier


def plugin_par_url(hermes: Path, nom: str, catalogue: bool = False) -> Path:
    """Un plugin installé depuis un dépôt (URL) : .git et fiche d'installation, sans fichier de
    provenance dans l'arbre ; `catalogue` y pose le bloc que Hermes écrit pour le catalogue."""
    dossier = hermes / "plugins" / nom
    revision = depot_git(dossier)
    fiche = {
        "revision": revision,
        "pinned": False,
        "source": "https://exemple.invalid/x",
    }
    if catalogue:
        fiche["catalog"] = {"name": nom, "sha": revision, "pin": revision}
    noter_installation(hermes, nom, fiche)
    return dossier


def modifier_comme_le_28_octobre(dossier: Path) -> None:
    """Une ligne suivie remplacée par deux, un fichier ajouté, un état ignoré, du bruit."""
    ecrire(dossier / "desktop" / "plugin.js", "ligne 1\nneuve a\nneuve b\nligne 3\n")
    ecrire(dossier / "__init__.py", "def register(ctx):\n    return None\n")
    ecrire(dossier / "etat.json", "{}\n")
    ecrire(dossier / "__pycache__" / "__init__.cpython-314.pyc", "bruit")


def empreinte(dossier: Path) -> dict[str, tuple[int, int]]:
    """Chemin -> (mtime_ns, taille) de tout l'arbre, dossiers compris (un index.lock fugace
    change la date de .git)."""
    sortie = {".": (dossier.stat().st_mtime_ns, 0)}
    for chemin in dossier.rglob("*"):
        etat = chemin.lstat()
        sortie[str(chemin.relative_to(dossier))] = (etat.st_mtime_ns, etat.st_size)
    return sortie


@pytest.fixture
def hermes(tmp_path: Path) -> Path:
    racine = tmp_path / "hermes"
    ecrire(racine / "config.yaml", "plugins: {enabled: []}\n")
    return racine


@pytest.fixture
def releve(reglages, capsys):
    """`empire dependances catalogue` : (code, relevés lus en JSON)."""

    def _releve(hermes: Path, copies: Path, *options: str):
        code = lancer_cli(
            reglages,
            "catalogue",
            "--hermes",
            str(hermes),
            "--copies",
            str(copies),
            "--json",
            *options,
        )
        return code, json.loads(capsys.readouterr().out)

    return _releve


def test_releve_sur_copie_comme_hermes_classe_les_fichiers(hermes, tmp_path):
    source = plugin_du_catalogue(hermes, "bulletin")
    modifier_comme_le_28_octobre(source)
    releve = rc.relever_plugin(source, tmp_path / "copies", hermes)
    assert releve["modifies"] == [
        {"chemin": "desktop/plugin.js", "ajouts": 2, "retraits": 1}
    ]
    assert releve["non_suivis"] == ["__init__.py"]
    assert releve["ignores"] == ["etat.json"]
    assert releve["revision_epinglee"] == releve["revision_installee"]
    assert releve["copie"].startswith(str(tmp_path / "copies"))


def test_la_source_n_est_jamais_touchee(hermes, tmp_path):
    source = plugin_du_catalogue(hermes, "bulletin")
    modifier_comme_le_28_octobre(source)
    avant = empreinte(source)
    rc.relever_plugin(
        source, tmp_path / "copies", hermes, correctifs=tmp_path / "correctifs"
    )
    assert empreinte(source) == avant
    assert not (source / ".git" / "index.lock").exists()


def test_variables_git_de_l_appelant_ecartees(hermes, tmp_path, monkeypatch):
    """Lancé depuis un crochet git, l'appelant porte GIT_INDEX_FILE : il ne doit pas viser la source."""
    source = plugin_du_catalogue(hermes, "bulletin")
    modifier_comme_le_28_octobre(source)
    monkeypatch.setenv("GIT_INDEX_FILE", str(source / ".git" / "index"))
    avant = empreinte(source)
    rc.relever_plugin(source, tmp_path / "copies", hermes)
    assert empreinte(source) == avant


def test_git_refuse_sous_hermes(hermes, tmp_path):
    source = plugin_du_catalogue(hermes, "bulletin")
    avant = empreinte(source)
    with pytest.raises(rc.Refus):
        rc.git_sur_copie(source, hermes, "status")
    assert empreinte(source) == avant


def test_copies_sous_hermes_refusees(hermes, reglages):
    plugin_du_catalogue(hermes, "bulletin")
    code = lancer_cli(
        reglages,
        "catalogue",
        "--hermes",
        str(hermes),
        "--copies",
        str(hermes / "copies"),
    )
    assert code == 2
    assert not (hermes / "copies").exists()


def test_correctifs_sous_hermes_refuses(hermes, reglages, tmp_path):
    plugin_du_catalogue(hermes, "bulletin")
    code = lancer_cli(
        reglages, "catalogue", "--hermes", str(hermes), "--copies", str(tmp_path / "c"),
        "--correctifs", str(hermes / "correctifs"),
    )  # fmt: skip
    assert code == 2
    assert not (hermes / "correctifs").exists()
    assert not (tmp_path / "c").exists()


def test_git_en_fichier_refuse_sans_lancer_git(hermes, tmp_path):
    dossier = hermes / "plugins" / "pointeur"
    ecrire(dossier / ".git", f"gitdir: {tmp_path / 'ailleurs'}\n")
    ecrire(dossier / ".hermes-catalog.json", "{}")
    releve = rc.relever_plugin(dossier, tmp_path / "copies", hermes)
    assert releve["refus"] == ".git n'est pas un dossier : git n'est pas lancé"
    assert not (tmp_path / "copies").exists()


def test_revision_hors_epingle_signalee(hermes, tmp_path):
    source = plugin_du_catalogue(hermes, "bulletin")
    meta = hermes / "plugins" / ".install-metadata.json"
    meta.write_text(json.dumps({"bulletin": {"revision": "0" * 40}}))
    releve = rc.relever_plugin(source, tmp_path / "copies", hermes)
    assert releve["revision_epinglee"] == "0" * 40
    assert releve["revision_installee"] != "0" * 40
    assert rc.a_preserver(releve)


def test_correctif_rejoue_les_modifications_sur_la_revision_epinglee(hermes, tmp_path):
    source = plugin_du_catalogue(hermes, "bulletin")
    modifier_comme_le_28_octobre(source)
    releve = rc.relever_plugin(
        source, tmp_path / "copies", hermes, correctifs=tmp_path / "c"
    )
    correctif = Path(releve["correctif"])
    assert correctif == tmp_path / "c" / "racine-bulletin.diff"
    vierge = tmp_path / "vierge"
    git(tmp_path, "clone", "-q", str(source), str(vierge))
    git(vierge, "apply", str(correctif))
    for relatif in ("desktop/plugin.js", "__init__.py"):
        assert (vierge / relatif).read_bytes() == (source / relatif).read_bytes()
    assert "__pycache__" not in correctif.read_text()
    assert ".hermes-catalog.json" not in correctif.read_text()


def test_plugin_propre_rien_a_preserver(hermes, tmp_path, releve):
    plugin_du_catalogue(hermes, "propre")
    code, lu = releve(hermes, tmp_path / "copies")
    assert code == 0
    assert [(r["foyer"], r["plugin"]) for r in lu] == [("racine", "propre")]
    assert lu[0]["modifies"] == lu[0]["non_suivis"] == lu[0]["ignores"] == []


def test_profils_et_code_de_sortie(hermes, tmp_path, reglages, capsys):
    plugin_du_catalogue(hermes, "propre")
    profil = hermes / "profiles" / "poste"
    ecrire(profil / "config.yaml", "plugins: {enabled: []}\n")
    modifier_comme_le_28_octobre(plugin_du_catalogue(profil, "bulletin"))
    ecrire(hermes / "plugins" / "maison" / "plugin.yaml", "name: maison\n")
    code = lancer_cli(
        reglages,
        "catalogue",
        "--hermes",
        str(hermes),
        "--copies",
        str(tmp_path / "copies"),
    )
    texte = capsys.readouterr().out
    assert code == 1
    assert "racine:propre : aucune modification locale" in texte
    assert "poste:bulletin : modifié desktop/plugin.js (+2 -1)" in texte
    assert "maison" not in texte


# --- Les plugins installés depuis un dépôt hors catalogue (B6) ---------------------------------


def test_plugin_installe_par_url_releve_comme_depot(hermes, tmp_path, releve):
    """Hermes tient la provenance dans .install-metadata.json, jamais dans l'arbre
    (hermes_cli/plugins_cmd_catalog.py:157-163) : un plugin installé par URL est relevé."""
    modifier_comme_le_28_octobre(plugin_par_url(hermes, "outil"))
    plugin_par_url(hermes, "vitrine", catalogue=True)
    code, lu = releve(hermes, tmp_path / "copies")
    assert code == 1
    par_nom = {r["plugin"]: r for r in lu}
    assert par_nom["outil"]["installation"] == "depot"
    assert par_nom["outil"]["modifies"] == [
        {"chemin": "desktop/plugin.js", "ajouts": 2, "retraits": 1}
    ]
    assert par_nom["vitrine"]["installation"] == "catalogue"
    assert rc.a_preserver(par_nom["vitrine"]) is False


def test_provenance_dans_l_arbre_seule_ne_fait_pas_un_plugin_du_catalogue(
    hermes, tmp_path
):
    """Le fichier .hermes-catalog.json de l'arbre fait relever le plugin (règle d'A8), mais seule
    la fiche d'installation dit « catalogue »."""
    source = plugin_du_catalogue(hermes, "bulletin")
    releve = rc.relever_plugin(source, tmp_path / "copies", hermes)
    assert releve["installation"] == "depot"


def test_depot_sans_fiche_ni_provenance_releve(hermes, tmp_path, releve):
    dossier = hermes / "plugins" / "clone"
    depot_git(dossier)
    code, lu = releve(hermes, tmp_path / "copies")
    assert [(r["plugin"], r["installation"], r["revision_epinglee"]) for r in lu] == [
        ("clone", "depot", None)
    ]
    assert code == 1  # révision hors épingle : aucune épingle notée


def test_reglages_donnent_le_dossier_des_copies(hermes, tmp_path, capsys):
    from .conftest import charger_reglages

    plugin_du_catalogue(hermes, "propre")
    copies = tmp_path / "copies-reglees"
    reglages = charger_reglages(
        tmp_path / "r", f"dependances:\n  catalogue:\n    copies: {copies}\n"
    )
    assert lancer_cli(reglages, "catalogue", "--hermes", str(hermes), "--json") == 0
    lu = json.loads(capsys.readouterr().out)
    assert lu[0]["copie"] == str(copies / "racine-propre")
