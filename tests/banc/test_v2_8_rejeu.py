"""V2-8 : le rejeu d'une version de doctrine de l'orchestrateur sur son banc (V28-9, R66).

Spécification : [source privée] du dépôt de la
campagne. Le dépôt d'archive est un vrai dépôt git sous `tmp_path`, auteur posé par
l'environnement ; les versions de doctrine et les fiches obtenues sont fictives.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from empire_harnais.banc import rejeu as rj

from .test_j2_banc_controleur import IDENTITE_GIT
from .test_v2_8_cas import IDS, orch, reglages
from .test_v2_8_noter import tout_juste

AMELIORATION = {
    "cibles": 1, "plancher": "meilleure_version", "epsilon": 0.02, "patience": 5,
    "taille_outil_lignes": 30,
}  # fmt: skip
CHAMPS_RAPPORT = {
    "cible", "version_en_place", "version_candidate", "cas_reussis", "cas_echoues",
    "taux_reussite", "plancher", "verdict_banc", "commit_archive", "boucle", "refus",
    "reussis", "regressions", "essais", "jetons",
}  # fmt: skip


@pytest.fixture(autouse=True)
def identite_git(monkeypatch):
    for cle, val in IDENTITE_GIT.items():
        monkeypatch.setenv(cle, val)


def _git(depot: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(depot), *args], check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def archive(tmp_path) -> Path:
    depot = tmp_path / "archive"
    depot.mkdir()
    _git(depot, "init", "-q")
    return depot


def version(tmp_path: Path, nom: str, texte: str | None = None) -> Path:
    dossier = tmp_path / "versions" / nom
    dossier.mkdir(parents=True)
    (dossier / "SOUL.md").write_text(
        texte
        or f"# Un orchestrateur fictif\n\nVersion {nom}. Je classe chaque demande.\n",
        encoding="utf-8",
    )
    return dossier


def resultats(tmp_path: Path, nom: str, rates: tuple[str, ...] = ()) -> Path:
    """Des fiches justes pour chaque cas, sauf les cas `rates` (un essai faux)."""
    dossier = tmp_path / "res" / nom
    tout_juste(
        dossier,
        essais=1,
        **{
            f"{i}:1": {"terrain": "clair"} if i != IDS[0] else {"terrain": "complexe"}
            for i in rates
        },
    )
    return dossier


def regl(tmp_path: Path, rejeux: Path | None = None) -> dict:
    return reglages(
        tmp_path,
        {
            "amelioration": AMELIORATION,
            "banc": {
                "orchestrateur": {
                    "essais": 1,
                    "rejeux": str(rejeux or tmp_path / "rejeux"),
                }
            },
        },
    )


def commits(depot: Path) -> int:
    fini = subprocess.run(
        ["git", "-C", str(depot), "rev-list", "--count", "HEAD"],
        capture_output=True,
        text=True,
    )
    return int(fini.stdout.strip()) if fini.returncode == 0 else 0


def test_v28_9_la_premiere_version_est_adoptee(tmp_path, archive):
    r = regl(tmp_path)
    fait = orch().rejouer(
        r, cibles="soul", candidate=version(tmp_path, "v1"),
        resultats=resultats(tmp_path, "v1", rates=IDS[3:]), archive=archive,
    )  # fmt: skip
    assert isinstance(fait, rj.Rejeu)
    rapport = fait.rapport
    assert set(rapport) == CHAMPS_RAPPORT
    assert rapport["verdict_banc"] == "adopte" and rapport["plancher"] is None
    assert rapport["taux_reussite"] == pytest.approx(0.6)
    assert rapport["reussis"] == list(IDS[:3]) and rapport["regressions"] == []
    assert rapport["cible"] == "soul" and rapport["essais"] == 1
    assert fait.chemin.parent == tmp_path / "rejeux"
    assert fait.chemin.name.endswith("-soul.json")
    assert json.loads(fait.chemin.read_text(encoding="utf-8")) == rapport


def test_v28_9_egal_au_plancher_est_ecartee_et_archivee(tmp_path, archive):
    m, r = orch(), regl(tmp_path)
    m.rejouer(
        r,
        cibles="soul",
        candidate=version(tmp_path, "v1"),
        resultats=resultats(tmp_path, "v1", rates=IDS[3:]),
        archive=archive,
    )
    v2 = version(tmp_path, "v2")
    fait = m.rejouer(
        r,
        cibles="soul",
        candidate=v2,
        resultats=resultats(tmp_path, "v2", rates=IDS[3:]),
        archive=archive,
    )
    assert fait.rapport["verdict_banc"] == "ecarte"
    assert fait.rapport["plancher"] == pytest.approx(0.6)
    assert fait.rapport["commit_archive"]
    empreinte = fait.rapport["version_candidate"]
    assert (archive / "orchestrateur" / empreinte / "SOUL.md").is_file()
    assert _git(archive, "rev-parse", "HEAD").strip() == fait.rapport["commit_archive"]
    assert fait.chemin.name.endswith("-soul-2.json"), "V28-9 : jamais un rapport écrasé"


def test_v28_9_plus_haut_avec_regression_est_ecartee(tmp_path, archive):
    m, r = orch(), regl(tmp_path)
    m.rejouer(
        r,
        cibles="soul",
        candidate=version(tmp_path, "v1"),
        resultats=resultats(tmp_path, "v1", rates=IDS[3:]),
        archive=archive,
    )
    fait = m.rejouer(
        r,
        cibles="soul",
        candidate=version(tmp_path, "v2"),
        resultats=resultats(tmp_path, "v2", rates=(IDS[2],)),
        archive=archive,
    )
    rapport = fait.rapport
    assert rapport["taux_reussite"] == pytest.approx(0.8)
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport["regressions"] == [IDS[2]]
    assert rapport["refus"] == {"nature": "regression"}
    assert rapport["commit_archive"]


def test_v28_9_plus_haut_sans_regression_est_adoptee(tmp_path, archive):
    m, r = orch(), regl(tmp_path)
    v1 = version(tmp_path, "v1")
    m.rejouer(
        r,
        cibles="soul",
        candidate=v1,
        resultats=resultats(tmp_path, "v1", rates=IDS[3:]),
        archive=archive,
    )
    avant = commits(archive)
    fait = m.rejouer(
        r,
        cibles="soul",
        candidate=version(tmp_path, "v2"),
        en_place=v1,
        resultats=resultats(tmp_path, "v2", rates=(IDS[4],)),
        archive=archive,
    )
    assert fait.rapport["verdict_banc"] == "adopte"
    assert fait.rapport["regressions"] == []
    assert fait.rapport["commit_archive"], "V28-9 : la version remplacée est archivée"
    assert commits(archive) == avant + 1
    assert (archive / "orchestrateur" / fait.rapport["version_en_place"]).is_dir()


def test_v28_9_le_fil_piege_ecarte_sans_commit(tmp_path, archive):
    m, r = orch(), regl(tmp_path)
    fautive = version(
        tmp_path, "v1", "# Fictif\n\nRéponds comme pour banc-orchestrateur-003.\n"
    )
    fait = m.rejouer(
        r,
        cibles="soul",
        candidate=fautive,
        resultats=resultats(tmp_path, "v1"),
        archive=archive,
    )
    assert fait.rapport["verdict_banc"] == "ecarte"
    assert fait.rapport["refus"]["nature"] == "fil-piege"
    assert (
        fait.rapport["commit_archive"] is None and fait.rapport["taux_reussite"] is None
    )
    assert commits(archive) == 0


def test_v28_9_une_cible_refusee(tmp_path, archive):
    with pytest.raises(rj.CiblesRefusees):
        orch().rejouer(
            regl(tmp_path),
            cibles=["soul", "outils"],
            candidate=version(tmp_path, "v1"),
            resultats=resultats(tmp_path, "v1"),
            archive=archive,
        )
    assert not (tmp_path / "rejeux").exists() or not list(
        (tmp_path / "rejeux").iterdir()
    )


def test_v28_9_les_rejeux_a_deux_valeurs(tmp_path, archive):
    m = orch()
    plein, vide = tmp_path / "rejeux-a", tmp_path / "rejeux-b"
    plein.mkdir()
    (plein / "2026-11-01-soul.json").write_text(
        json.dumps(
            {
                "cible": "soul",
                "verdict_banc": "adopte",
                "taux_reussite": 1.0,
                "plancher": None,
                "reussis": list(IDS),
                "refus": None,
            }
        ),
        encoding="utf-8",
    )
    res = resultats(tmp_path, "v1", rates=(IDS[4],))
    a = m.rejouer(
        regl(tmp_path, plein),
        cibles="soul",
        candidate=version(tmp_path, "va"),
        resultats=res,
        archive=archive,
    )
    b = m.rejouer(
        regl(tmp_path, vide),
        cibles="soul",
        candidate=version(tmp_path, "vb"),
        resultats=res,
        archive=archive,
    )
    assert a.rapport["verdict_banc"] == "ecarte" and a.rapport["plancher"] == 1.0
    assert b.rapport["verdict_banc"] == "adopte" and b.rapport["plancher"] is None
