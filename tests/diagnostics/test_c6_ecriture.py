"""C6-11 à C6-14 : l'écriture jugée, ses seuls écarts nouveaux, le masque, la lecture seule,
le texte pour le modèle.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import ast
import builtins
import io
import os
import sys
from pathlib import Path

import pytest

from .montage import (
    codes,
    diag,
    ecrire,
    ecrire_octets,
    etat,
    fausse_cle,
    module,
    numero,
)


class Sonde:
    def __init__(self, issues: dict[str, str] | None = None, defaut: str = "vivant"):
        self.issues = issues or {}
        self.defaut = defaut
        self.appels: list[str] = []

    def __call__(self, url: str) -> str:
        self.appels.append(url)
        return self.issues.get(url, self.defaut)


def paires(liste):
    return [(a["code"], a["objet"]) for a in liste]


# ---------------------------------------------------------------- C6-11, les écarts nouveaux


def test_c6_11_le_resultat_a_quatre_cles(tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", "Voir [[absente]].\n")
    r = diag().apres_ecriture("juriste", note, None)
    assert set(r) == {"domaine", "fichier", "concerne", "avis"}
    assert r["domaine"] == "juriste"
    assert (
        os.path.isabs(r["fichier"]) and Path(r["fichier"]).resolve() == note.resolve()
    )
    assert r["concerne"] is True
    assert paires(r["avis"]) == [("lien_mort", "absente")]


def test_c6_11_un_fichier_neuf_rend_tous_ses_avis(tmp_path):
    texte = "Échéance : 15/12/2026.\nVoir [[absente]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", texte)
    r = diag().apres_ecriture("juriste", note, None)
    assert r["avis"] == diag().diagnostiquer("juriste", note, texte)
    assert len(r["avis"]) == 2


def test_c6_11_le_fichier_est_lu_sur_le_disque(tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", "Voir [[absente]].\n")
    r = diag().apres_ecriture(
        "juriste", note, "# Ce texte d'avant ne compte que pour la comparaison\n"
    )
    assert paires(r["avis"]) == [("lien_mort", "absente")]


def test_c6_11_un_fichier_absent_leve(tmp_path):
    with pytest.raises(FileNotFoundError):
        diag().apres_ecriture("juriste", tmp_path / "absent.md", None)


def test_c6_11_un_contenu_inchange_ne_rend_rien(tmp_path):
    texte = "Échéance : 15/12/2026.\nVoir [[absente]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", texte)
    assert diag().apres_ecriture("juriste", note, texte)["avis"] == []


def test_c6_11_un_ecart_ancien_deplace_n_est_pas_redit(tmp_path):
    avant = "# Dossier\nVoir [[absente]].\n"
    apres = "# Dossier\n\nUn paragraphe neuf.\n\nVoir [[absente]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", apres)
    assert diag().apres_ecriture("juriste", note, avant)["avis"] == []


def test_c6_11_seul_l_ecart_nouveau_est_rendu_a_sa_ligne(tmp_path):
    avant = "# Dossier\nVoir [[absente]].\n"
    apres = "# Dossier\nVoir [[absente]].\nÉchéance : 15/12/2026.\n"
    note = ecrire(tmp_path / "DOSSIER.md", apres)
    r = diag().apres_ecriture("juriste", note, avant)
    assert [(a["code"], a["ligne"], a["objet"]) for a in r["avis"]] == [
        ("date_hors_format", 3, "15/12/2026")
    ]


def test_c6_11_un_ecart_corrige_disparait_sans_bruit(tmp_path):
    avant = "Échéance : 15/12/2026.\n"
    apres = "Échéance : 2026-12-15.\n"
    note = ecrire(tmp_path / "DOSSIER.md", apres)
    assert diag().apres_ecriture("juriste", note, avant)["avis"] == []


def test_c6_11_une_occurrence_de_plus_d_un_meme_ecart_est_nouvelle(tmp_path):
    avant = "Voir [[absente]].\n"
    apres = "Voir [[absente]].\nEt encore [[absente]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", apres)
    r = diag().apres_ecriture("juriste", note, avant)
    assert [(a["code"], a["ligne"], a["objet"]) for a in r["avis"]] == [
        ("lien_mort", numero(apres, "[[absente]]", 2), "absente")
    ]


def test_c6_11_un_ecart_modifie_est_nouveau(tmp_path):
    avant = "2026-01-20 Courses\n    charges:alimentation    42.50 EUR\n    actifs:banque          -40.00 EUR\n"
    apres = avant.replace("Courses", "Courses du samedi")
    journal = ecrire(tmp_path / "compta.journal", apres)
    r = diag().apres_ecriture("tresorier", journal, avant)
    assert paires(r["avis"]) == [
        ("ecriture_desequilibree", "2026-01-20 Courses du samedi")
    ]


def test_c6_11_une_ecriture_equilibree_rendue_fausse_est_signalee(tmp_path):
    avant = (
        "2026-01-15 Loyer\n    charges:loyer    800 EUR\n    actifs:banque   -800 EUR\n"
    )
    apres = avant.replace("-800 EUR", "-780 EUR")
    journal = ecrire(tmp_path / "compta.journal", apres)
    r = diag().apres_ecriture("tresorier", journal, avant)
    assert [(a["code"], a["ligne"]) for a in r["avis"]] == [
        ("ecriture_desequilibree", 1)
    ]


def test_c6_11_seules_les_url_neuves_sont_sondees(tmp_path):
    avant = "- https://example.org/ancienne\n"
    apres = "- https://example.org/ancienne\n- https://example.org/neuve\n- https://example.org/neuve.\n"
    note = ecrire(tmp_path / "brief.md", apres)
    sonde = Sonde(defaut="mort")
    r = diag().apres_ecriture("eclaireur", note, avant, sonde=sonde)
    assert sonde.appels == ["https://example.org/neuve"]
    assert {a["objet"] for a in r["avis"]} == {"https://example.org/neuve"}


def test_c6_11_sans_avant_chaque_url_distincte_est_sondee_une_fois(tmp_path):
    texte = (
        "- https://example.org/a\n- https://example.org/b\n- https://example.org/a\n"
    )
    note = ecrire(tmp_path / "brief.md", texte)
    sonde = Sonde(defaut="vivant")
    assert diag().apres_ecriture("eclaireur", note, None, sonde=sonde)["avis"] == []
    assert sorted(sonde.appels) == ["https://example.org/a", "https://example.org/b"]


def test_c6_11_une_piece_ne_se_signale_qu_a_sa_naissance(tmp_path):
    piece = ecrire_octets(tmp_path / "PIECES" / "scan.pdf", b"%PDF-1.4\n\xff")
    assert codes(diag().apres_ecriture("juriste", piece, None)["avis"]) == [
        "piece_hors_format"
    ]
    assert diag().apres_ecriture("juriste", piece, "")["avis"] == []


def test_c6_11_un_octet_invalide_ne_bloque_pas_la_lecture(tmp_path):
    note = ecrire_octets(
        tmp_path / "DOSSIER.md", "Voir [[absente]] \xe9.\n".encode("latin-1")
    )
    assert paires(diag().apres_ecriture("juriste", note, None)["avis"]) == [
        ("lien_mort", "absente")
    ]


def test_c6_11_un_fichier_non_concerne(tmp_path):
    note = ecrire(tmp_path / "note.md", "Voir [[absente]].\n")
    r = diag().apres_ecriture("tresorier", note, None)
    assert r["concerne"] is False and r["avis"] == []


# ---------------------------------------------------------------- C6-12, les secrets masqués


def test_c6_12_un_secret_du_socle_est_masque_et_la_sonde_recoit_l_url_entiere(tmp_path):
    cle = fausse_cle()
    url = f"https://example.org/rapport?cle={cle}"
    note = ecrire(tmp_path / "brief.md", f"Source : {url}\n")
    sonde = Sonde(defaut="mort")
    r = diag().apres_ecriture("eclaireur", note, None, sonde=sonde)
    assert sonde.appels == [url]
    assert codes(r["avis"]) == ["lien_mort"]
    for a in r["avis"]:
        assert cle not in a["objet"] and cle not in a["message"]
    texte = diag().formater(r)
    assert texte and cle not in texte


def test_c6_12_les_motifs_passes_remplacent_ceux_du_socle(tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", "Voir [[MOTIF123456]].\n")
    sans = diag().apres_ecriture("juriste", note, None)
    assert [a["objet"] for a in sans["avis"]] == ["MOTIF123456"]
    avec = diag().apres_ecriture("juriste", note, None, motifs=["MOTIF[0-9]{6}"])
    assert codes(avec["avis"]) == ["lien_mort"]
    for a in avec["avis"]:
        assert "MOTIF123456" not in a["objet"] and "MOTIF123456" not in a["message"]


def test_c6_12_le_masque_ne_change_pas_la_comparaison(tmp_path):
    cle = fausse_cle()
    avant = f"Voir [[note-{cle}]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", avant + "Et [[autre]].\n")
    r = diag().apres_ecriture("juriste", note, avant)
    assert paires(r["avis"]) == [("lien_mort", "autre")]


# ---------------------------------------------------------------- C6-13, lecture seule


@pytest.fixture
def ouverts(monkeypatch, tmp_path):
    """Les fichiers sous tmp_path ouverts par `open`, `io.open` ou `os.open` pendant le test."""
    vus: list[Path] = []
    vrai_open, vrai_os_open = builtins.open, os.open

    def noter(f):
        if isinstance(f, (str, bytes, os.PathLike)):
            p = Path(os.fsdecode(f)).resolve()
            if p.is_relative_to(tmp_path.resolve()):
                vus.append(p)

    def espion_open(f, *a, **k):
        noter(f)
        return vrai_open(f, *a, **k)

    def espion_os_open(f, *a, **k):
        noter(f)
        return vrai_os_open(f, *a, **k)

    monkeypatch.setattr(builtins, "open", espion_open)
    monkeypatch.setattr(io, "open", espion_open)
    monkeypatch.setattr(os, "open", espion_os_open)
    return vus


def test_c6_13_rien_n_est_ecrit_et_seul_le_fichier_juge_est_ouvert(tmp_path, ouverts):
    racine = tmp_path / "Juridique"
    ecrire(racine / "Affaire" / "NOTES-STRATEGIE.md", "Voir [[QUESTIONS]].\n")
    ecrire(racine / "Affaire" / ".env", "CLE=" + fausse_cle() + "\n")
    ecrire(racine / "secrets" / "jeton.txt", "x\n")
    note = ecrire(
        racine / "Affaire" / "DOSSIER.md",
        "Voir [[NOTES-STRATEGIE]] et [[QUESTIONS]].\n",
    )
    avant = etat(tmp_path)
    ouverts.clear()  # les écritures du montage ne comptent pas
    r = diag().apres_ecriture("juriste", note, "", racine=racine)
    assert etat(tmp_path) == avant
    assert paires(r["avis"]) == [("lien_mort", "QUESTIONS")]
    assert set(ouverts) <= {note.resolve()}, ouverts


def test_c6_13_le_tresorier_et_l_eclaireur_n_ecrivent_rien(tmp_path, ouverts):
    journal = ecrire(
        tmp_path / "compta.journal", "2026-01-20 X\n    a   1 EUR\n    b  -2 EUR\n"
    )
    note = ecrire(tmp_path / "brief.md", "[a](absente.md) https://example.org/a\n")
    avant = etat(tmp_path)
    ouverts.clear()  # les écritures du montage ne comptent pas
    diag().apres_ecriture("tresorier", journal, None)
    diag().apres_ecriture("eclaireur", note, None, sonde=Sonde(defaut="mort"))
    assert etat(tmp_path) == avant
    assert set(ouverts) <= {journal.resolve(), note.resolve()}, ouverts


def _fichiers_du_module() -> list[Path]:
    paquet = module()
    racine = Path(paquet.__file__).resolve().parent
    return sorted(racine.rglob("*.py"))


def test_c6_13_aucun_import_hors_de_la_bibliotheque_yaml_et_du_harnais():
    permis = set(sys.stdlib_module_names) - {"subprocess"}
    permis |= {"yaml", "empire_harnais"}
    hors = []
    for fichier in _fichiers_du_module():
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        for noeud in ast.walk(arbre):
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif (
                isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module
            ):
                noms = [noeud.module]
            else:
                continue
            for nom in noms:
                if nom.split(".")[0] not in permis:
                    hors.append(f"{fichier.name}: {nom}")
    assert hors == []


# ---------------------------------------------------------------- C6-14, le texte pour le modèle


def test_c6_14_rien_a_dire_rend_none(tmp_path):
    saine = ecrire(tmp_path / "DOSSIER.md", "# Rien à redire\n")
    assert diag().formater(diag().apres_ecriture("juriste", saine, None)) is None
    hors = ecrire(tmp_path / "note.txt", "Voir [[absente]].\n")
    r = diag().apres_ecriture("juriste", hors, None)
    assert r["concerne"] is False
    assert diag().formater(r) is None


def test_c6_14_le_texte_nomme_le_domaine_le_nombre_le_fichier_et_chaque_avis(tmp_path):
    texte = "Échéance : 15/12/2026.\nVoir [[absente]].\n"
    note = ecrire(tmp_path / "DOSSIER.md", texte)
    r = diag().apres_ecriture("juriste", note, None)
    sortie = diag().formater(r)
    assert isinstance(sortie, str)
    lignes = sortie.splitlines()
    assert "juriste" in lignes[0] and "2" in lignes[0] and r["fichier"] in lignes[0]
    assert len(lignes) == 1 + len(r["avis"])
    for ligne, a in zip(lignes[1:], r["avis"]):
        assert ligne.startswith(
            f"{r['fichier']}:{a['ligne']}: {a['code']} : {a['objet']} : "
        )
        assert ligne.endswith(a["message"])
