"""V2-8 : le test « la retirer causerait-elle une erreur ? » sur chaque ligne permanente d'un
SOUL (V28-10, EX-082 ; P41 du tour à l'aveugle).

Spécification : [source privée] du dépôt de la
campagne. Le SOUL est fictif ; les rapports jugés ont la forme de ceux de `noter`.
"""

from __future__ import annotations

import hashlib
import importlib
import json

import pytest

SOUL = (
    "---\n"
    "nom: veilleur\n"
    "---\n"
    "# Le Veilleur\n"
    "\n"
    "## Mon rôle\n"
    "\n"
    "Je veille sur les flux fictifs.\n"
    "Je rends compte chaque matin.\n"
    "\n"
    "## Les Contraintes Dures\n"
    "\n"
    "- Rien d'irréversible sans le go de {{appel}}.\n"
    "- Ne jamais supprimer une pièce.\n"
    "\n"
    "## Mes outils\n"
    "\n"
    "- Le Kanban.\n"
)
PERMANENTES = [
    (8, "Je veille sur les flux fictifs."),
    (9, "Je rends compte chaque matin."),
    (18, "- Le Kanban."),
]


def abl():
    return importlib.import_module("empire_harnais.banc.ablation")


def sha(texte: str) -> str:
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def rapport(reussis: list[str], total: int = 5, jetons: int | None = 1000) -> dict:
    return {
        "cas_reussis": len(reussis), "cas_echoues": total - len(reussis),
        "taux_reussite": len(reussis) / total, "essais": 1, "jetons": jetons,
        "reussis": sorted(reussis), "par_cas": [],
    }  # fmt: skip


def test_v28_10_les_lignes_permanentes():
    lignes = abl().lignes_permanentes(SOUL)
    assert [(l.rang, l.numero, l.empreinte) for l in lignes] == [
        (i, numero, sha(texte)) for i, (numero, texte) in enumerate(PERMANENTES, 1)
    ]


def test_v28_10_ni_titres_ni_contraintes_dures_ni_en_tete():
    numeros = {l.numero for l in abl().lignes_permanentes(SOUL)}
    assert not numeros & {1, 2, 3, 4, 6, 11, 13, 14, 16}


def test_v28_10_une_variante_par_ligne(tmp_path):
    soul = tmp_path / "SOUL.md"
    soul.write_text(SOUL, encoding="utf-8")
    sortie = tmp_path / "variantes"
    rendues = abl().variantes(soul, sortie)
    assert len(rendues) == 3
    lignes_soul = SOUL.splitlines(keepends=True)
    for variante, (numero, texte) in zip(rendues, PERMANENTES):
        assert (
            variante.dossier == sortie / f"{variante.ligne.rang:02d}-{sha(texte)[:12]}"
        )
        attendu = "".join(l for i, l in enumerate(lignes_soul, 1) if i != numero)
        assert (variante.dossier / "SOUL.md").read_text(encoding="utf-8") == attendu
    assert soul.read_text(encoding="utf-8") == SOUL, (
        "V28-10 : le SOUL n'est jamais modifié"
    )
    index = json.loads((sortie / "index.json").read_text(encoding="utf-8"))
    assert [(e["rang"], e["numero"], e["empreinte"]) for e in index] == [
        (i, n, sha(t)) for i, (n, t) in enumerate(PERMANENTES, 1)
    ]
    assert [e["dossier"] for e in index] == [v.dossier.name for v in rendues]


def test_v28_10_une_sortie_non_vide_est_refusee(tmp_path):
    soul = tmp_path / "SOUL.md"
    soul.write_text(SOUL, encoding="utf-8")
    sortie = tmp_path / "variantes"
    sortie.mkdir()
    (sortie / "deja.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        abl().variantes(soul, sortie)
    assert sorted(p.name for p in sortie.iterdir()) == ["deja.txt"]


def test_v28_10_juger(tmp_path):
    base = rapport(["a", "b", "c", "d"], jetons=1000)
    jugement = abl().juger(
        base,
        {
            "01-aaaaaaaaaaaa": rapport(["a", "b", "c"], jetons=900),
            "02-bbbbbbbbbbbb": rapport(["a", "b", "c", "d"], jetons=800),
            "03-cccccccccccc": rapport(["a", "b", "c", "d", "e"], jetons=None),
        },
    )
    lignes = {l["variante"]: l for l in jugement["lignes"]}
    assert lignes["01-aaaaaaaaaaaa"]["causerait_erreur"] is True
    assert lignes["01-aaaaaaaaaaaa"]["regressions"] == ["d"]
    assert lignes["01-aaaaaaaaaaaa"]["delta_jetons"] == -100
    assert lignes["01-aaaaaaaaaaaa"]["delta_taux"] == pytest.approx(-0.2)
    assert lignes["02-bbbbbbbbbbbb"]["causerait_erreur"] is False
    assert lignes["02-bbbbbbbbbbbb"]["delta_jetons"] == -200
    assert lignes["03-cccccccccccc"]["causerait_erreur"] is False
    assert lignes["03-cccccccccccc"]["delta_jetons"] is None
    assert jugement["retirables"] == ["02-bbbbbbbbbbbb", "03-cccccccccccc"]


def test_v28_10_un_taux_plus_bas_sans_regression_est_une_erreur():
    base = rapport(["a", "b"], total=4)
    plus_bas = rapport(
        ["a", "b"], total=5
    )  # un cas de plus, non réussi : le taux baisse
    jugement = abl().juger(base, {"01-dddddddddddd": plus_bas})
    assert jugement["lignes"][0]["causerait_erreur"] is True
    assert jugement["retirables"] == []
