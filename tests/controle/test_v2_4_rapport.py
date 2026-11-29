"""V2-4 · V24-5 et V24-6 : le commit du harnais et le modèle juge dans chaque rapport (EX-305).

Spécification : [source privée], V24-5 et V24-6.
Interface : `commit_du_harnais(*, fichier=None, depot=None)` rend l'empreinte de 40 caractères
hexadécimaux, lue de `fichier` (le `COMMIT` du module, que `git archive` remplit par
`export-subst`), sinon du `.git` de `depot`, par fichiers, sans processus ;
`rapport_harnais(reglages, *, fichier=None, depot=None)` rend `harnais_commit` et
`modele_juge`. Le plan de la routine porte `rapport` ; chaque paquet consigné, `harnais`.

Aucune commande git : les dépôts d'essai sont des fichiers écrits sous `tmp_path`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from .aides import MODULE, RACINE, avec, carte, exemple, plan, routine_passage

SHA_A = "a" * 40
SHA_B = "0123456789abcdef0123456789abcdef01234567"
SHA_C = "fedcba9876543210fedcba9876543210fedcba98"
EMPREINTE = re.compile(r"^[0-9a-f]{40}$")


def _fichier(dossier: Path, texte: str) -> Path:
    chemin = dossier / "COMMIT"
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def _depot(
    racine: Path, head: str, refs: dict[str, str] | None = None, packed: str = ""
) -> Path:
    git = racine / ".git"
    git.mkdir(parents=True)
    (git / "HEAD").write_text(head + "\n", encoding="utf-8")
    for ref, sha in (refs or {}).items():
        chemin = git / ref
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(sha + "\n", encoding="utf-8")
    if packed:
        (git / "packed-refs").write_text(packed, encoding="utf-8")
    return racine


def _lire_head(git: Path) -> str:
    """L'empreinte de HEAD, lue par fichiers (aide du test, sans git)."""
    head = (git / "HEAD").read_text(encoding="utf-8").strip()
    if not head.startswith("ref: "):
        return head
    ref = head[5:].strip()
    libre = git / ref
    if libre.is_file():
        return libre.read_text(encoding="utf-8").strip()
    for ligne in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
        morceaux = ligne.split()
        if len(morceaux) == 2 and morceaux[1] == ref:
            return morceaux[0]
    raise AssertionError(f"référence introuvable : {ref}")


def commit_attendu() -> str:
    """Le commit du harnais sous essai : le `.git` de l'arbre de travail, ou, dans un export
    figé (sans `.git`), le `COMMIT` que `git archive` a rempli."""
    git = RACINE / ".git"
    if git.is_dir():
        return _lire_head(git)
    return (MODULE / "COMMIT").read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------- V24-5, le commit


def test_v24_5_le_fichier_commit_rempli_l_emporte(controle, tmp_path):
    """V24-5 : `fichier` qui porte une empreinte de 40 caractères l'emporte sur le `.git`."""
    fichier = _fichier(tmp_path, SHA_A + "\n")
    depot = _depot(tmp_path / "depot", SHA_B)
    assert controle.commit_du_harnais(fichier=fichier, depot=depot) == SHA_A


def test_v24_5_un_fichier_non_rempli_renvoie_au_depot(controle, tmp_path):
    """V24-5 : `$Format:%H$` (l'arbre de travail) n'est pas une empreinte : le `.git` de
    `depot`, `HEAD` vers une référence libre."""
    fichier = _fichier(tmp_path, "$Format:%H$\n")
    depot = _depot(
        tmp_path / "depot", "ref: refs/heads/main", {"refs/heads/main": SHA_B}
    )
    assert controle.commit_du_harnais(fichier=fichier, depot=depot) == SHA_B


def test_v24_5_la_reference_dans_packed_refs(controle, tmp_path):
    """V24-5 : une référence absente en fichier libre se lit dans `packed-refs`."""
    packed = (
        "# pack-refs with: peeled fully-peeled sorted\n"
        f"{SHA_A} refs/heads/autre\n"
        f"{SHA_C} refs/heads/main\n"
    )
    depot = _depot(tmp_path / "depot", "ref: refs/heads/main", packed=packed)
    assert controle.commit_du_harnais(fichier=tmp_path / "absent", depot=depot) == SHA_C


def test_v24_5_head_detache(controle, tmp_path):
    """V24-5 : un `HEAD` détaché porte l'empreinte elle-même."""
    depot = _depot(tmp_path / "depot", SHA_B)
    assert controle.commit_du_harnais(fichier=tmp_path / "absent", depot=depot) == SHA_B


def test_v24_5_sans_commit_declare_un_refus(controle, tmp_path):
    """V24-5 : ni fichier rempli ni `.git` : `RefusControle`, qui dit « commit »."""
    vide = tmp_path / "vide"
    vide.mkdir()
    with pytest.raises(controle.RefusControle, match="commit"):
        controle.commit_du_harnais(
            fichier=_fichier(tmp_path, "$Format:%H$"), depot=vide
        )


def test_v24_5_le_module_porte_commit_et_export_subst():
    """V24-5 : le dossier du module porte `COMMIT` (`$Format:%H$` dans l'arbre, rempli dans un
    export) et un `.gitattributes` qui dit `COMMIT export-subst`."""
    texte = (MODULE / "COMMIT").read_text(encoding="utf-8").strip()
    assert texte == "$Format:%H$" or EMPREINTE.match(texte), texte
    attributs = (MODULE / ".gitattributes").read_text(encoding="utf-8").split("\n")
    assert any(ligne.split() == ["COMMIT", "export-subst"] for ligne in attributs)


def test_v24_5_par_defaut_le_commit_du_harnais_sous_essai(controle):
    """V24-5 : sans argument, le commit du harnais sous essai (arbre de travail ou export)."""
    sha = controle.commit_du_harnais()
    assert EMPREINTE.match(sha), sha
    assert sha == commit_attendu()


def test_v24_5_rapport_harnais_et_le_modele_juge(controle, reglages, tmp_path):
    """V24-5 (R39 sur `modeles.controleur`) : `modele_juge` vaut `non choisi` sous
    `modeles.controleur: null`, et le modèle sous `meta/muse-ember`."""
    fichier = _fichier(tmp_path, SHA_A)
    nul = controle.rapport_harnais(
        avec(reglages, "modeles.controleur", None), fichier=fichier, depot=tmp_path
    )
    assert nul == {"harnais_commit": SHA_A, "modele_juge": "non choisi"}
    choisi = controle.rapport_harnais(
        avec(reglages, "modeles.controleur", "meta/muse-ember"),
        fichier=fichier,
        depot=tmp_path,
    )
    assert choisi == {"harnais_commit": SHA_A, "modele_juge": "meta/muse-ember"}


# ---------------------------------------------------------------- V24-6, dans chaque rapport


def test_v24_6_le_plan_de_la_routine_porte_le_rapport(banc):
    """V24-6 : à blanc, le plan porte `rapport` : le commit du harnais et le juge, `non
    choisi` sous l'exemple, puis le modèle posé."""
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    sortie = plan(banc.lancer())
    assert sortie["rapport"] == {
        "harnais_commit": commit_attendu(),
        "modele_juge": "non choisi",
    }
    autre = banc.ecrire_config(
        avec(exemple(), "modeles.controleur", "meta/muse-ember"), nom="autre.yaml"
    )
    sortie = plan(banc.lancer(config_=autre))
    assert sortie["rapport"]["modele_juge"] == "meta/muse-ember"


def test_v24_6_chaque_paquet_consigne_porte_harnais(banc):
    """V24-6 : avec `--executer`, le paquet reçu par `--body-file` porte `harnais`, la table
    du plan."""
    banc.cartes([carte("t1", routine_passage(), "chasseur")])
    sortie = plan(banc.lancer("--executer"))
    (appel,) = banc.appels()
    paquet = json.loads(bytes.fromhex(appel["corps_hex"]).decode("utf-8"))
    assert paquet["harnais"] == sortie["rapport"]
    assert EMPREINTE.match(paquet["harnais"]["harnais_commit"])
