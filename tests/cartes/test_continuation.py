"""M3-6 · (d) La décision de continuer sur la signature relue (R69) : `empire cartes continuation`.

`continuation --fiche <fichier> --p3 <fichier JSON {empreinte, heure}> --show <fichier>`. La
signature est le dernier commentaire de la carte dont le corps est un objet JSON qui porte
`choix` et `criteres` (une liste de `{critere, verdict}`). Le signataire est l'auteur du
commentaire ; la date est son `created_at`, en ISO 8601 UTC, suffixe `Z`.
`decision.suivi.juger_continuation(fiche, p3, signature)` rend le verdict. La sortie standard
porte le verdict, ses motifs, le signataire et la date. Code 0 acceptée, 1 refusée, 2 aucune
signature. L'empreinte de la P3 se calcule ici par `decision.p3.empreinte`, au moment du test.
Source : `[source privée]`, M3-6.
"""

from __future__ import annotations

import json
from pathlib import Path

from .aides import (
    T0,
    commentaire,
    ecrire_config,
    ecrire_show,
    epoch_de,
    iso_z,
    lancer,
)

PROPOSANT = "default-essai"
SIGNATAIRE = "signataire-essai"
CRITERES = ["le coût passe dix euros", "deux échecs de suite"]
FICHE = {
    "id": "fiche-r69-essai",
    "palier": "D2",
    "proposant": PROPOSANT,
    "criteres_arret": CRITERES,
    "signaux": [
        {"quoi": "coût", "seuil": 10, "reponse": "arrêter", "responsable": PROPOSANT}
    ],
}
HEURE_P3 = iso_z(T0)
APRES = T0 + 3600
AVANT = T0 - 3600


def _signature(
    choix: str = "continuer", verdicts: tuple[str, ...] = ("tenu", "tenu")
) -> str:
    return json.dumps(
        {
            "choix": choix,
            "criteres": [
                {"critere": c, "verdict": v} for c, v in zip(CRITERES, verdicts)
            ],
        },
        ensure_ascii=False,
    )


def _continuer(capsys, racine: Path, commentaires: list[dict]):
    from empire_harnais.decision.p3 import empreinte

    cfg = ecrire_config(racine)
    fiche = racine / "fiche.json"
    fiche.write_text(json.dumps(FICHE, ensure_ascii=False) + "\n", encoding="utf-8")
    p3 = racine / "p3.json"
    p3.write_text(
        json.dumps({"empreinte": empreinte(FICHE), "heure": HEURE_P3}) + "\n",
        encoding="utf-8",
    )
    show = ecrire_show(
        racine / "show.json", statut="blocked", commentaires=commentaires
    )
    return lancer(
        capsys,
        "continuation",
        "--fiche",
        fiche,
        "--p3",
        p3,
        "--show",
        show,
        "--config",
        cfg,
    )


def test_m3_6_un_commentaire_du_proposant_est_refuse(tmp_path, capsys):
    """M3-6 : une signature du proposant : refusée, code 1, motif `proposant`."""
    resultat = _continuer(
        capsys, tmp_path, [commentaire(PROPOSANT, _signature(), APRES)]
    )
    assert resultat.code == 1, resultat.texte
    rendu = resultat.json()
    assert rendu["verdict"] == "refusée"
    assert any("proposant" in motif for motif in rendu["motifs"])


def test_m3_6_un_autre_signataire_apres_la_p3_est_accepte(tmp_path, capsys):
    """M3-6 : d'un autre, les critères tels qu'écrits, daté après l'heure de la P3 : acceptée,
    code 0 ; la sortie porte le verdict, ses motifs, le signataire et la date en ISO 8601 UTC,
    suffixe `Z`."""
    resultat = _continuer(
        capsys, tmp_path, [commentaire(SIGNATAIRE, _signature(), APRES)]
    )
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["verdict"] == "acceptée"
    assert rendu["motifs"] == []
    assert rendu["signataire"] == SIGNATAIRE
    assert rendu["date"].endswith("Z")
    assert epoch_de(rendu["date"]) == APRES


def test_m3_6_continuer_sur_un_critere_franchi_est_refuse(tmp_path, capsys):
    """M3-6 : `continuer` avec un critère `franchi` : refusée, code 1."""
    signature = _signature(verdicts=("tenu", "franchi"))
    resultat = _continuer(capsys, tmp_path, [commentaire(SIGNATAIRE, signature, APRES)])
    assert resultat.code == 1, resultat.texte
    rendu = resultat.json()
    assert rendu["verdict"] == "refusée"
    assert any("franchi" in motif for motif in rendu["motifs"])


def test_m3_6_la_date_est_created_at(tmp_path, capsys):
    """M3-6 : la date de la signature est son `created_at` : datée avant l'heure de la P3, la
    décision est refusée, motif `date`."""
    resultat = _continuer(
        capsys, tmp_path, [commentaire(SIGNATAIRE, _signature(), AVANT)]
    )
    assert resultat.code == 1, resultat.texte
    rendu = resultat.json()
    assert epoch_de(rendu["date"]) == AVANT
    assert any("date" in motif for motif in rendu["motifs"])


def test_m3_6_un_commentaire_de_porte_suivi_de_la_signature(tmp_path, capsys):
    """M3-6 : un commentaire de porte (texte simple) suivi de la signature : la signature est
    lue."""
    commentaires = [
        commentaire(
            "empire",
            "porte garde : refus d'une carte vers un profil en service",
            T0 + 60,
        ),
        commentaire(SIGNATAIRE, _signature(), APRES),
    ]
    resultat = _continuer(capsys, tmp_path, commentaires)
    assert resultat.code == 0, resultat.texte
    assert resultat.json()["signataire"] == SIGNATAIRE


def test_m3_6_la_derniere_signature_compte(tmp_path, capsys):
    """M3-6 : la signature est le dernier commentaire dont le corps est un objet JSON qui porte
    `choix` et `criteres` : ni un texte simple, ni un objet sans `choix` venus après elle."""
    commentaires = [
        commentaire(PROPOSANT, _signature(), APRES - 120),
        commentaire(SIGNATAIRE, _signature(), APRES),
        commentaire("empire", "porte garde : une note après la signature", APRES + 60),
        commentaire(PROPOSANT, json.dumps({"note": "sans choix"}), APRES + 120),
    ]
    resultat = _continuer(capsys, tmp_path, commentaires)
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["signataire"] == SIGNATAIRE
    assert epoch_de(rendu["date"]) == APRES


def test_m3_6_aucune_signature_rend_2(tmp_path, capsys):
    """M3-6 : aucune signature : code 2, sans commentaire comme avec des textes simples."""
    assert _continuer(capsys, tmp_path, []).code == 2
    commentaires = [commentaire("empire", "porte garde : une note", APRES)]
    assert _continuer(capsys, tmp_path, commentaires).code == 2
