"""L'écriture ancrée en un seul processus : empreinte, refus, remplacement atomique (EX-088)."""

from __future__ import annotations

import hashlib
import os
import stat

import pytest

from empire_harnais.registres import (
    AuteurRefuse,
    EcritureRefusee,
    EnteteInvalide,
    VersionPerimee,
    ecrire,
    empreinte,
    lire,
)

from .conftest import ENTETE_LIVRABLE, ENTETE_REGISTRE


def test_empreinte_est_le_sha256_des_octets_du_fichier_entier(registre):
    contenu, e = lire(registre)
    assert contenu == ENTETE_REGISTRE
    assert e == hashlib.sha256(registre.read_bytes()).hexdigest()
    assert e == empreinte(registre.read_bytes())


def test_lire_garde_les_fins_de_ligne_a_l_octet_pres(tmp_path):
    chemin = tmp_path / "crlf.md"
    chemin.write_bytes(b"---\r\nredacteur: default\r\n---\r\nligne\r\n")
    contenu, e = lire(chemin)
    assert contenu.encode("utf-8") == chemin.read_bytes()
    assert e == hashlib.sha256(chemin.read_bytes()).hexdigest()


def test_ecriture_avec_l_empreinte_lue_passe_et_rend_la_nouvelle(registre):
    contenu, e = lire(registre)
    nouveau = contenu + "\n## E1 · une entrée\n"
    resultat = ecrire(registre, nouveau, e, "default", reglages={})
    assert registre.read_text(encoding="utf-8") == nouveau
    assert resultat.avant == e
    assert resultat.apres == empreinte(nouveau.encode("utf-8"))
    assert resultat.auteur == "default"


def test_ecriture_sur_une_version_perimee_est_refusee_et_donne_l_actuelle(registre):
    contenu, e = lire(registre)
    ecrire(registre, contenu + "A\n", e, "default", reglages={})
    _, actuelle = lire(registre)
    with pytest.raises(VersionPerimee) as refus:
        ecrire(registre, contenu + "B\n", e, "default", reglages={})
    assert refus.value.actuelle == actuelle
    assert "relis" in str(refus.value)
    assert registre.read_text(encoding="utf-8") == contenu + "A\n"


def test_un_auteur_autre_que_le_redacteur_declare_est_refuse(registre):
    contenu, e = lire(registre)
    with pytest.raises(AuteurRefuse) as refus:
        ecrire(registre, contenu + "X\n", e, "chasseur", reglages={})
    assert "default" in str(refus.value) and "chasseur" in str(refus.value)
    assert registre.read_text(encoding="utf-8") == ENTETE_REGISTRE


def test_l_auteur_est_refuse_meme_avec_une_empreinte_perimee(registre):
    """Le refus d'auteur prime : relire ne servirait à rien."""
    with pytest.raises(AuteurRefuse):
        ecrire(registre, "nimporte", "0" * 64, "chasseur", reglages={})


def test_le_redacteur_ne_change_pas_par_une_ecriture(registre):
    contenu, e = lire(registre)
    with pytest.raises(EnteteInvalide) as refus:
        ecrire(
            registre,
            contenu.replace("redacteur: default", "redacteur: chasseur"),
            e,
            "default",
            reglages={},
        )
    assert "redacteur" in str(refus.value)


def test_le_nom_du_registre_ne_change_pas_par_une_ecriture(registre):
    contenu, e = lire(registre)
    with pytest.raises(EnteteInvalide):
        ecrire(
            registre,
            contenu.replace("registre: essais", "registre: autre"),
            e,
            "default",
            reglages={},
        )


def test_un_contenu_sans_en_tete_est_refuse(registre):
    _, e = lire(registre)
    with pytest.raises(EnteteInvalide) as refus:
        ecrire(registre, "plus d'en-tête\n", e, "default", reglages={})
    assert "en-tête" in str(refus.value)


def test_un_fichier_en_place_sans_redacteur_declare_refuse_toute_ecriture(tmp_path):
    chemin = tmp_path / "libre.md"
    chemin.write_text("# Sans en-tête\n", encoding="utf-8")
    contenu, e = lire(chemin)
    with pytest.raises(EnteteInvalide) as refus:
        ecrire(chemin, "---\nredacteur: default\n---\n", e, "default", reglages={})
    assert "rédacteur" in str(refus.value)


def test_un_livrable_s_ecrit_par_son_redacteur(livrable):
    contenu, e = lire(livrable)
    ecrire(livrable, contenu + "Version 2.\n", e, "chasseur", reglages={})
    assert livrable.read_text(encoding="utf-8").endswith("Version 2.\n")


def test_un_livrable_sur_une_version_perimee_est_refuse(livrable):
    contenu, e = lire(livrable)
    ecrire(livrable, contenu + "v2\n", e, "chasseur", reglages={})
    with pytest.raises(VersionPerimee):
        ecrire(livrable, contenu + "v2 bis\n", e, "chasseur", reglages={})


def test_creation_d_un_fichier_neuf_sans_empreinte(tmp_path):
    chemin = tmp_path / "neuf.md"
    resultat = ecrire(chemin, ENTETE_LIVRABLE, None, "chasseur", reglages={})
    assert resultat.avant is None
    assert chemin.read_text(encoding="utf-8") == ENTETE_LIVRABLE


def test_creation_refusee_si_le_fichier_existe_deja(registre):
    with pytest.raises(VersionPerimee) as refus:
        ecrire(registre, ENTETE_REGISTRE, None, "default", reglages={})
    assert refus.value.actuelle == lire(registre)[1]


def test_creation_refusee_si_l_auteur_n_est_pas_le_redacteur_du_contenu(tmp_path):
    with pytest.raises(AuteurRefuse):
        ecrire(tmp_path / "neuf.md", ENTETE_LIVRABLE, None, "default", reglages={})


def test_un_fichier_disparu_depuis_la_lecture_est_une_version_perimee(registre):
    contenu, e = lire(registre)
    registre.unlink()
    with pytest.raises(VersionPerimee) as refus:
        ecrire(registre, contenu, e, "default", reglages={})
    assert refus.value.actuelle is None


def test_dossier_absent_refuse(tmp_path):
    with pytest.raises(EcritureRefusee):
        ecrire(
            tmp_path / "nulle" / "part.md",
            ENTETE_REGISTRE,
            None,
            "default",
            reglages={},
        )


def test_empreinte_mal_formee_est_une_erreur_d_usage(registre):
    with pytest.raises(ValueError):
        ecrire(registre, ENTETE_REGISTRE, "abc", "default", reglages={})


def test_remplacement_atomique_sans_fichier_temporaire_laisse(registre):
    contenu, e = lire(registre)
    ecrire(registre, contenu + "Z\n", e, "default", reglages={})
    assert sorted(p.name for p in registre.parent.iterdir()) == ["essais.md"]


def test_remplacement_change_l_inode_et_garde_les_droits(registre):
    os.chmod(registre, 0o640)
    inode = registre.stat().st_ino
    contenu, e = lire(registre)
    ecrire(registre, contenu + "Z\n", e, "default", reglages={})
    assert registre.stat().st_ino != inode
    assert stat.S_IMODE(registre.stat().st_mode) == 0o640


def test_un_fichier_neuf_dans_un_dossier_prive_reste_prive(tmp_path):
    prive = tmp_path / "prive"
    prive.mkdir(mode=0o700)
    chemin = prive / "neuf.md"
    ecrire(chemin, ENTETE_LIVRABLE, None, "chasseur", reglages={})
    assert stat.S_IMODE(chemin.stat().st_mode) == 0o600


def test_un_lien_symbolique_ecrit_sa_cible_et_reste_un_lien(registre, tmp_path):
    lien = tmp_path / "lien.md"
    lien.symlink_to(registre)
    contenu, e = lire(lien)
    ecrire(lien, contenu + "par le lien\n", e, "default", reglages={})
    assert lien.is_symlink()
    assert registre.read_text(encoding="utf-8").endswith("par le lien\n")


def test_ecrire_le_meme_contenu_ne_reecrit_pas(registre):
    inode = registre.stat().st_ino
    contenu, e = lire(registre)
    resultat = ecrire(registre, contenu, e, "default", reglages={})
    assert resultat.apres == e and not resultat.change
    assert registre.stat().st_ino == inode
