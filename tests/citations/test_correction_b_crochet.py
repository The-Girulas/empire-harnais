"""Correction de la vague 2, part des branchements : `empire citations verifier` après l'écriture
d'un registre de faits (PI-9 E3 ; arbitrage 17).

Le rappel `transform_tool_result` joint le bilan sous `citations_empire` quand un fichier écrit
répond à `citations.registres` et qu'un fait y est refusé. Sans Hermes.
"""

from __future__ import annotations

import json
from pathlib import Path

from empire_harnais.citations.crochet import Crochet, chemins_ecrits

from . import montage as M

RESULTAT = json.dumps({"success": True, "path": "x"})


def _reglages(base: Path, motifs: list[str] | None) -> dict:
    regl = {
        "chemins": {
            "empire": str(base / "Empire"),
            "hermes": str(base / "hermes"),
            "personnel": str(base / "Prive"),
            "banc_cache": str(base / "Banc-secret"),
        }
    }
    if motifs is not None:
        regl["citations"] = {"registres": motifs}
    return regl


def _ecrire(crochet: Crochet, chemin: Path, outil: str = "write_file") -> str | None:
    args = {"path": str(chemin), "content": "…"}
    return crochet.transform_tool_result(
        tool_name=outil, args=args, result=RESULTAT, status="ok"
    )


def _faux(dossier: Path) -> Path:
    M.sources(dossier)
    return M.registre(
        dossier / "veille" / "faits-semaine.md",
        [M.fait("chaudiere", "../sources/chaudiere.md", M.CITATION_ABSENTE)],
    )


def test_17_un_fait_refuse_est_joint_au_resultat(tmp_path):
    registre = _faux(tmp_path)
    motif = str(tmp_path / "veille" / "*faits*.md")
    rendu = _ecrire(Crochet(lambda: _reglages(tmp_path, [motif])), registre)
    objet = json.loads(rendu)
    assert objet["success"] is True and objet["path"] == "x"
    assert "refusé" in objet["citations_empire"]
    assert '"chaudiere"' in objet["citations_empire"]
    assert M.CITATION_ABSENTE not in objet["citations_empire"]


def test_17_deux_valeurs_de_citations_registres(tmp_path):
    """Essai à deux valeurs : `[]` éteint la règle ; un motif qui répond l'allume."""
    registre = _faux(tmp_path)
    assert _ecrire(Crochet(lambda: _reglages(tmp_path, [])), registre) is None
    assert _ecrire(Crochet(lambda: _reglages(tmp_path, None)), registre) is None
    motif = str(tmp_path / "veille" / "*faits*.md")
    assert _ecrire(Crochet(lambda: _reglages(tmp_path, [motif])), registre)


def test_17_un_registre_verifie_ne_joint_rien(tmp_path):
    vert = M.lot_vert(tmp_path)
    motif = str(tmp_path / "*faits*.md")
    assert _ecrire(Crochet(lambda: _reglages(tmp_path, [motif])), vert) is None


def test_17_un_autre_fichier_un_autre_outil_ou_un_echec_ne_sont_pas_juges(tmp_path):
    registre = _faux(tmp_path)
    motif = str(tmp_path / "veille" / "*faits*.md")
    crochet = Crochet(lambda: _reglages(tmp_path, [motif]))
    assert _ecrire(crochet, tmp_path / "sources" / "loyer.md") is None
    assert _ecrire(crochet, registre, outil="read_file") is None
    args = {"path": str(registre)}
    echec = crochet.transform_tool_result(
        tool_name="write_file", args=args, result=RESULTAT, status="error"
    )
    assert echec is None


def test_17_un_patch_v4a_nomme_le_registre(tmp_path):
    patch = "*** Begin Patch\n*** Update File: /v/faits.md\n@@\n-a\n+b\n*** End Patch\n"
    assert chemins_ecrits("patch", {"patch": patch}) == ["/v/faits.md"]
    assert chemins_ecrits("patch", {"path": "/v/a.md"}) == ["/v/a.md"]


def test_17_le_crochet_ne_leve_jamais(tmp_path):
    def source():
        raise OSError("empire.yaml illisible")

    assert _ecrire(Crochet(source), tmp_path / "faits.md") is None
    mal = Crochet(lambda: {"citations": {"registres": "pas une liste"}})
    assert _ecrire(mal, tmp_path / "faits.md") is None
