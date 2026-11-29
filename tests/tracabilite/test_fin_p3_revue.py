"""P3-11 à P3-15 · Le paquet limité d'une revue d'intention à froid (R82 l'outil, EX-242).

Critères : [source privée].
"""

from __future__ import annotations

import datetime as dt
import json
import secrets
from pathlib import Path

import pytest

from .conftest import QUESTIONS_DEFAUT, Instance, module, releve, sha

MAINTENANT = dt.datetime(2026, 11, 18, 15, 4, 5, tzinfo=dt.timezone.utc)
NOM = "J4-20261118T150405Z"

INTENTION = "LIGNE-HORS-EXTRAIT\nBUT-UN : la campagne\nETAT-FINAL-DEUX\nHORS-TROIS\n"
REFERENCE = "REFERENCE-ENTIERE\nsur deux lignes\n"
REGISTRE = "| ID | Statut |\n| --- | --- |\n| R82 | REGISTRE-EN-ECHEC |\n"
DEMO = "DEMO-TRACE : verte\n"
NOTES = "NOTES-PREMIERE\nNOTES-SECONDE-HORS\n"


def faux_secret() -> str:
    """Un faux secret construit à l'exécution, à la forme du premier motif du socle."""
    return "-".join(["sk", "temoin", secrets.token_hex(12)])


def monter(instance: Instance) -> dict[str, list[str]]:
    instance.ecrire("revue/intention.md", INTENTION)
    reference = instance.ecrire("revue/reference.md", REFERENCE)
    instance.ecrire("revue/registre.md", REGISTRE)
    instance.ecrire("revue/demo.txt", DEMO)
    instance.ecrire("revue/notes.md", NOTES)
    return {
        "intention": ["revue/intention.md:2-3"],
        "reference": [str(reference)],
        "registre": ["revue/registre.md"],
        "demonstration": ["revue/demo.txt", "revue/notes.md:1-1"],
    }


def assembler(instance: Instance, pieces: dict, jalon: str = "J4") -> Path:
    return Path(
        module().assembler_revue(
            instance.reglages, pieces, jalon, maintenant=MAINTENANT
        )
    )


def archive(instance: Instance) -> Path:
    return instance.empire / "revues-intention"


# ---------------------------------------------------------------- P3-11, les pièces


def test_fin_p3_11_roles() -> None:
    assert module().ROLES == ("intention", "reference", "registre", "demonstration")


def test_fin_p3_11_role_inconnu(instance: Instance) -> None:
    pieces = monter(instance) | {"humeur": ["revue/demo.txt"]}
    with pytest.raises(ValueError, match="humeur"):
        assembler(instance, pieces)
    assert not archive(instance).exists()


@pytest.mark.parametrize(
    "role", ["intention", "reference", "registre", "demonstration"]
)
def test_fin_p3_11_role_manquant_ou_vide(instance: Instance, role: str) -> None:
    pieces = monter(instance)
    sans = {k: v for k, v in pieces.items() if k != role}
    with pytest.raises(ValueError, match=role):
        assembler(instance, sans)
    with pytest.raises(ValueError, match=role):
        assembler(instance, pieces | {role: []})
    assert not archive(instance).exists()


# ---------------------------------------------------------------- P3-12, les refus


@pytest.mark.parametrize(
    "piece",
    [
        "revue/absente.md",
        "revue/intention.md:4-9",
        "revue/intention.md:3-2",
        "revue/intention.md:0-1",
    ],
)
def test_fin_p3_12_piece_absente_ou_lignes_hors(instance: Instance, piece: str) -> None:
    pieces = monter(instance) | {"intention": [piece]}
    with pytest.raises(ValueError):
        assembler(instance, pieces)
    assert not archive(instance).exists()


def test_fin_p3_12_piece_illisible_en_utf8(instance: Instance) -> None:
    pieces = monter(instance)
    (instance.empire / "revue" / "image.bin").write_bytes(b"\xff\xfe\x00\x81")
    with pytest.raises(ValueError, match="image.bin"):
        assembler(instance, pieces | {"demonstration": ["revue/image.bin"]})
    assert not archive(instance).exists()


@pytest.mark.parametrize("zone", ["hermes", "personnel", "banc"])
def test_fin_p3_12_piece_sous_une_zone_interdite(instance: Instance, zone: str) -> None:
    pieces = monter(instance)
    dossier = getattr(instance, zone)
    (dossier / "piece.md").write_text("contenu interdit\n", encoding="utf-8")
    # Par un lien depuis l'Empire : le chemin se juge résolu.
    lien = instance.empire / f"lien-{zone}"
    lien.symlink_to(dossier, target_is_directory=True)
    for chemin in (str(dossier / "piece.md"), str(lien / "piece.md")):
        with pytest.raises(ValueError):
            assembler(instance, pieces | {"registre": [chemin]})
    assert not archive(instance).exists()


def test_fin_p3_12_secret_refuse_sans_sa_valeur(instance: Instance) -> None:
    pieces = monter(instance)
    secret = faux_secret()
    instance.ecrire("revue/fuite.md", f"jeton : {secret}\n")
    with pytest.raises(ValueError) as refus:
        assembler(instance, pieces | {"demonstration": ["revue/fuite.md"]})
    assert "fuite.md" in str(refus.value)
    assert secret not in str(refus.value)
    assert not archive(instance).exists()


def test_fin_p3_12_jalon_hors_forme(instance: Instance) -> None:
    pieces = monter(instance)
    for jalon in ("J 4", "../J4", "", "-J4"):
        with pytest.raises(ValueError):
            assembler(instance, pieces, jalon=jalon)
    assert not archive(instance).exists()


def test_fin_p3_12_archive_sous_hermes(instance: Instance) -> None:
    pieces = monter(instance)
    instance.regler("tracabilite.revue.archive", str(instance.hermes / "revues"))
    avant = releve(instance.hermes)
    with pytest.raises(ValueError, match=r"tracabilite\.revue\.archive"):
        assembler(instance, pieces)
    assert releve(instance.hermes) == avant


# ---------------------------------------------------------------- P3-13, le paquet


def test_fin_p3_13_dossier_et_ses_deux_fichiers(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    assert dossier == archive(instance) / NOM
    assert sorted(p.name for p in dossier.iterdir()) == ["liste.json", "paquet.md"]


def test_fin_p3_13_jamais_ecrase(instance: Instance) -> None:
    pieces = monter(instance)
    dossier = assembler(instance, pieces)
    avant = releve(dossier)
    with pytest.raises(FileExistsError):
        assembler(instance, pieces)
    assert releve(dossier) == avant


def test_fin_p3_13_tete_du_paquet(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    texte = (dossier / "paquet.md").read_text(encoding="utf-8")
    assert texte.splitlines()[0] == "# Revue d'intention à froid : J4"
    tete = texte[:4000].splitlines()
    for question in QUESTIONS_DEFAUT:
        assert f"- {question}" in tete


def test_fin_p3_13_extraits_tels_quels_dans_l_ordre(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    texte = (dossier / "paquet.md").read_text(encoding="utf-8")
    extraits = [
        "BUT-UN : la campagne\nETAT-FINAL-DEUX\n",
        REFERENCE,
        REGISTRE,
        DEMO,
        "NOTES-PREMIERE\n",
    ]
    positions = [texte.find(x) for x in extraits]
    assert all(p >= 0 for p in positions), positions
    assert positions == sorted(positions)
    for hors in ("LIGNE-HORS-EXTRAIT", "HORS-TROIS", "NOTES-SECONDE-HORS"):
        assert hors not in texte


# ---------------------------------------------------------------- P3-14, la liste exacte


def test_fin_p3_14_liste_exacte_et_empreintes(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    liste = json.loads((dossier / "liste.json").read_text(encoding="utf-8"))
    assert liste["jalon"] == "J4"
    assert liste["date"].endswith("Z")
    date = dt.datetime.fromisoformat(liste["date"].replace("Z", "+00:00"))
    assert date == MAINTENANT
    assert liste["questions"] == QUESTIONS_DEFAUT
    revue = (instance.empire / "revue").resolve()
    attendu = [
        ("intention", revue / "intention.md", [2, 3], "BUT-UN : la campagne\nETAT-FINAL-DEUX\n"),
        ("reference", revue / "reference.md", None, REFERENCE),
        ("registre", revue / "registre.md", None, REGISTRE),
        ("demonstration", revue / "demo.txt", None, DEMO),
        ("demonstration", revue / "notes.md", [1, 1], "NOTES-PREMIERE\n"),
    ]  # fmt: skip
    assert len(liste["pieces"]) == len(attendu)
    for piece, (role, chemin, lignes, extrait) in zip(liste["pieces"], attendu):
        donnees = extrait.encode("utf-8")
        assert piece == {
            "role": role,
            "chemin": str(chemin),
            "lignes": lignes,
            "octets": len(donnees),
            "sha256": sha(donnees),
            "sha256_source": sha(chemin.read_bytes()),
        }
    paquet = (dossier / "paquet.md").read_bytes()
    assert liste["paquet"] == {
        "fichier": "paquet.md",
        "octets": len(paquet),
        "sha256": sha(paquet),
    }


# ---------------------------------------------------------------- P3-15, vérifier, joindre


def test_fin_p3_15_verifier_intact(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    avant = releve(instance.racine)
    assert module().verifier_revue(dossier) == {
        "paquet_intact": True,
        "sources_changees": [],
    }
    assert releve(instance.racine) == avant


def test_fin_p3_15_source_changee_hors_et_dans_l_extrait(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    # Hors de l'extrait (ligne 1 de l'intention) : l'extrait transmis est le même.
    instance.ecrire(
        "revue/intention.md", "AUTRE PREMIERE\n" + INTENTION.split("\n", 1)[1]
    )
    instance.ecrire("revue/demo.txt", "DEMO-TRACE : rouge\n")
    rendu = module().verifier_revue(dossier)
    assert rendu["paquet_intact"] is True
    assert rendu["sources_changees"] == [
        str((instance.empire / "revue/demo.txt").resolve())
    ]


def test_fin_p3_15_paquet_altere(instance: Instance) -> None:
    dossier = assembler(instance, monter(instance))
    with open(dossier / "paquet.md", "a", encoding="utf-8") as f:
        f.write("ajout après coup\n")
    assert module().verifier_revue(dossier)["paquet_intact"] is False


def test_fin_p3_15_joindre_la_reponse(instance: Instance, tmp_path: Path) -> None:
    dossier = assembler(instance, monter(instance))
    reponse = tmp_path / "revue-intention-froid.json"
    reponse.write_text('{"phrase": "En grande partie oui"}\n', encoding="utf-8")
    copie = Path(module().joindre_reponse(dossier, reponse))
    assert copie == dossier / "reponse.json"
    assert copie.read_bytes() == reponse.read_bytes()
    jointe = json.loads((dossier / "jointe.json").read_text(encoding="utf-8"))
    assert jointe == {
        "fichier": "reponse.json",
        "sha256": sha(reponse.read_bytes()),
        "paquet_sha256": sha((dossier / "paquet.md").read_bytes()),
    }
    avant = releve(dossier)
    with pytest.raises(ValueError):
        module().joindre_reponse(dossier, reponse)
    assert releve(dossier) == avant


def test_fin_p3_15_joindre_refuse_un_paquet_altere(
    instance: Instance, tmp_path: Path
) -> None:
    dossier = assembler(instance, monter(instance))
    with open(dossier / "paquet.md", "a", encoding="utf-8") as f:
        f.write("ajout\n")
    reponse = tmp_path / "reponse.md"
    reponse.write_text("oui\n", encoding="utf-8")
    avant = releve(dossier)
    with pytest.raises(ValueError):
        module().joindre_reponse(dossier, reponse)
    assert releve(dossier) == avant


def test_fin_p3_15_script_assembler_verifier_joindre(
    instance: Instance, lancer, tmp_path: Path
) -> None:
    pieces = monter(instance)
    argv = ["revue", "assembler", "--jalon", "J4", "--json"]
    for role, liste in pieces.items():
        for piece in liste:
            argv += ["--piece", f"{role}={piece}"]
    code, sortie, _ = lancer(*argv)
    assert code == 0
    dossier = Path(json.loads(sortie)["dossier"])
    assert dossier.parent == archive(instance)
    assert (dossier / "liste.json").is_file()
    code, _, _ = lancer("revue", "verifier", str(dossier))
    assert code == 0
    reponse = tmp_path / "reponse.md"
    reponse.write_text("oui\n", encoding="utf-8")
    code, _, _ = lancer("revue", "joindre", str(dossier), str(reponse))
    assert code == 0
    assert (dossier / "reponse.md").is_file()
    code, _, _ = lancer("revue", "joindre", str(dossier), str(reponse))
    assert code == 2
    instance.ecrire("revue/demo.txt", "changée\n")
    code, _, _ = lancer("revue", "verifier", str(dossier))
    assert code == 1


def test_fin_p3_15_script_assembler_refuse(instance: Instance, lancer) -> None:
    monter(instance)
    code, _, erreur = lancer(
        "revue", "assembler", "--jalon", "J4", "--piece", "intention=revue/intention.md"
    )
    assert code == 2
    assert "reference" in erreur
    assert not archive(instance).exists()
