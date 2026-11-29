"""C7-1 à C7-4 · La SOUL de chaque profil tient en une page ; le reste est en skills (R17).

Tests d'acceptation de l'auteur neuf, écrits avant le code (`[source privée]`).
"""

from __future__ import annotations

from pathlib import Path

from .test_c7_montage import (
    ecrire,
    ecrire_config,
    instantane,
    lancer_json,
    lancer_texte,
    par_profil,
    profil,
    sans_processus,  # noqa: F401  (la fixture de C7-21)
    soul_de,
)


def _hermes(tmp_path: Path) -> Path:
    """default (480 mots), poste (500, la borne), chasseur (501) ; un dossier sans config.yaml."""
    hermes = tmp_path / "hermes"
    profil(hermes, "default", soul_de(480, ["marechale"]),
           skills=(("empire/marechale", "marechale"),))  # fmt: skip
    profil(hermes, "poste", soul_de(500, ["fiche-arme-poste", "patron"]),
           skills=(("empire/fiche-arme-poste", "fiche-arme-poste"), ("patron", None)))  # fmt: skip
    profil(hermes, "chasseur", soul_de(501, ["judge-fit"]),
           skills=(("freelance/judge-fit", "judge-fit"),))  # fmt: skip
    ecrire(hermes / "profiles" / "logs" / "SOUL.md", soul_de(10))
    return hermes


def test_c7_1_chaque_profil_est_mesure(tmp_path, capsys):
    hermes = _hermes(tmp_path)
    cfg = ecrire_config(tmp_path, hermes)

    _, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    assert [e["profil"] for e in rapport["profils"]] == ["chasseur", "default", "poste"]
    entrees = par_profil(rapport)
    assert entrees["default"]["mots"] == 480
    assert entrees["poste"]["mots"] == 500
    assert entrees["chasseur"]["mots"] == 501
    assert entrees["default"]["soul"] == str(hermes / "SOUL.md")
    assert entrees["poste"]["soul"] == str(hermes / "profiles" / "poste" / "SOUL.md")
    for entree in rapport["profils"]:
        assert set(entree) >= {"profil", "soul", "mots", "index", "skills_absentes",
                               "motifs", "tient"}  # fmt: skip
    assert rapport["borne_mots"] == 500


def test_c7_2_la_borne_est_incluse_et_le_depassement_nomme(tmp_path, capsys):
    cfg = ecrire_config(tmp_path, _hermes(tmp_path))

    code, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    entrees = par_profil(rapport)
    assert entrees["poste"]["tient"] is True
    assert entrees["poste"]["motifs"] == []
    assert entrees["chasseur"]["tient"] is False
    (motif,) = entrees["chasseur"]["motifs"]
    assert motif.startswith("page")
    assert "501" in motif and "500" in motif
    assert (rapport["tenus"], rapport["non_tenus"]) == (2, 1)
    assert code == 1


def test_c7_2_deux_valeurs_de_contexte_soul_pages(tmp_path, capsys):
    hermes = tmp_path / "hermes"
    profil(hermes, "default", soul_de(700, ["patron"]), skills=(("patron", "patron"),))
    une = ecrire_config(tmp_path, hermes, nom="une.yaml", contexte_soul_pages=1)
    deux = ecrire_config(tmp_path, hermes, nom="deux.yaml", contexte_soul_pages=2)

    code_une, rapport_une = lancer_json(capsys, "soul", "--config", str(une))
    code_deux, rapport_deux = lancer_json(capsys, "soul", "--config", str(deux))

    assert rapport_une["borne_mots"] == 500
    assert par_profil(rapport_une)["default"]["tient"] is False
    assert code_une == 1
    assert rapport_deux["borne_mots"] == 1000
    assert par_profil(rapport_deux)["default"]["tient"] is True
    assert code_deux == 0


def test_c7_2_une_soul_absente(tmp_path, capsys):
    hermes = _hermes(tmp_path)
    profil(hermes, "juriste", None)
    cfg = ecrire_config(tmp_path, hermes)

    code, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    juriste = par_profil(rapport)["juriste"]
    assert juriste["soul"] is None
    assert juriste["mots"] is None
    assert juriste["tient"] is False
    assert any(m.startswith("absente") for m in juriste["motifs"])
    assert code == 1


def test_c7_3_l_index_et_les_skills_installees(tmp_path, capsys):
    """`arme` répond par le `name` de son en-tête (dossier `fiche`), `patron` par son dossier ;
    `vieille` n'est qu'archivée, `quarantaine` n'est que sous `.hub`, `manquante` n'existe pas."""
    hermes = tmp_path / "hermes"
    profil(
        hermes,
        "poste",
        soul_de(200, ["arme", "patron", "vieille", "quarantaine", "manquante"]),
        skills=(
            ("empire/fiche", "arme"),
            ("patron", None),
            (".archive/vieille", "vieille"),
            (".hub/quarantaine", "quarantaine"),
        ),
    )
    cfg = ecrire_config(tmp_path, hermes)

    code, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    poste = par_profil(rapport)["poste"]
    assert poste["index"] == ["arme", "patron", "vieille", "quarantaine", "manquante"]
    assert poste["skills_absentes"] == ["vieille", "quarantaine", "manquante"]
    absentes = [m for m in poste["motifs"] if m.startswith("skill")]
    assert len(absentes) == 3
    assert any("« manquante »" in m for m in absentes)
    assert poste["tient"] is False
    assert code == 1


def test_c7_3_sans_index(tmp_path, capsys):
    hermes = tmp_path / "hermes"
    profil(hermes, "poste", soul_de(120))
    cfg = ecrire_config(tmp_path, hermes)

    _, rapport = lancer_json(capsys, "soul", "--config", str(cfg))

    poste = par_profil(rapport)["poste"]
    assert poste["index"] is None
    assert poste["skills_absentes"] == []
    assert [m for m in poste["motifs"] if m.startswith("index")]
    assert poste["tient"] is False


def test_c7_4_le_filtre_des_profils(tmp_path, capsys):
    cfg = ecrire_config(tmp_path, _hermes(tmp_path))

    code, rapport = lancer_json(
        capsys, "soul", "--config", str(cfg), "--profil", "poste", "--profil", "inconnu"
    )

    assert [e["profil"] for e in rapport["profils"]] == ["inconnu", "poste"]
    inconnu = par_profil(rapport)["inconnu"]
    assert (inconnu["soul"], inconnu["mots"], inconnu["index"]) == (None, None, None)
    assert any(m.startswith("profil") for m in inconnu["motifs"])
    assert inconnu["tient"] is False
    assert code == 1


def test_c7_4_tout_tient_rend_0(tmp_path, capsys):
    cfg = ecrire_config(tmp_path, _hermes(tmp_path))

    code, rapport = lancer_json(
        capsys, "soul", "--config", str(cfg), "--profil", "default", "--profil", "poste"
    )

    assert all(e["tient"] for e in rapport["profils"])
    assert (rapport["tenus"], rapport["non_tenus"]) == (2, 0)
    assert code == 0


def test_c7_4_la_cle_absente_rend_2(tmp_path, capsys):
    cfg = ecrire_config(tmp_path, _hermes(tmp_path), sans=("contexte_soul_pages",))

    code, _, erreur = lancer_texte(capsys, "soul", "--config", str(cfg))

    assert code == 2
    assert "organisation.contexte_soul_pages" in erreur


def test_c7_4_la_mesure_ne_change_rien(tmp_path, capsys, sans_processus):
    hermes = _hermes(tmp_path)
    cfg = ecrire_config(tmp_path, hermes)
    avant = instantane(hermes)

    lancer_json(capsys, "soul", "--config", str(cfg))
    lancer_texte(capsys, "soul", "--config", str(cfg))

    assert instantane(hermes) == avant
