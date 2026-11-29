"""Les essais du soldat de C6 : des cas de la spécification que les tests de l'auteur ne jouent
pas. Ce fichier est au soldat ; les autres fichiers de ce dossier sont à l'auteur.

Spécification : `[source privée]`. Aucun réseau (montage commun).
"""

from __future__ import annotations

import argparse
import http.client
import json
import urllib.request

import pytest

from .montage import diag, ecrire, fausse_cle, module

BOM = chr(0xFEFF)  # la marque d'ordre des octets, écrite en clair : elle est invisible


def cles(liste):
    return [(a["code"], a["ligne"], a["objet"]) for a in liste]


def juger(domaine, chemin, texte, **options):
    return diag().diagnostiquer(domaine, chemin, texte, **options)


# ---------------------------------------------------------------- C6-1, les blocs de code


@pytest.mark.parametrize(
    "texte, ligne",
    [
        ("```\nVoir [[x]].\n", 2),  # une clôture jamais fermée n'enferme rien
        ("```\n~~~\nVoir [[x]].\n", 3),  # l'autre caractère ferme aussi
        ("  ```\nVoir [[x]].\n  ```\n", 2),  # une ligne indentée ne s'ouvre pas sur ```
    ],
)
def test_soldat_c6_1_les_bords_d_un_bloc_de_code(tmp_path, texte, ligne):
    assert cles(juger("juriste", tmp_path / "n.md", texte)) == [
        ("lien_mort", ligne, "x")
    ]


# ---------------------------------------------------------------- C6-2 et C6-3, le Juriste


@pytest.mark.parametrize(
    "texte",
    [
        "Échéance : 15 decembre 2026.\n",  # seuls fevrier et aout sont admis sans accent
        "Délai : 15 maison.\n",  # un mois dans un mot n'est pas un mois
        "Échéance : 2026-12-15 et 2027-01-02.\n",
        "Les articles 12 et 13.\n",  # le mot article, pas articles
        "Une part 12 du gâteau.\n",  # art. avec son point, en mot entier
        "ECLI:FR:CCASS:2020:SO00321., https://x.y, consulté le 2026-01-01\n",
    ],
)
def test_soldat_c6_2_et_3_cas_muets(tmp_path, texte):
    assert juger("juriste", tmp_path / "NOTES.md", texte) == []


def test_soldat_c6_2_la_casse_du_mois_est_ignoree(tmp_path):
    texte = "Échéance : 15 Décembre 2026.\n"
    assert cles(juger("juriste", tmp_path / "NOTES.md", texte)) == [
        ("date_hors_format", 1, "15 Décembre 2026")
    ]


# ---------------------------------------------------------------- C6-5, le nom d'une pièce


def test_soldat_c6_5_un_nom_decompose_reste_valide(tmp_path):
    accent_circonflexe, accent_aigu = chr(0x302), chr(0x301)  # combinants, en clair
    nom = f"2026-03-01-requete{accent_circonflexe}-refere{accent_aigu}.md"
    assert juger("juriste", tmp_path / "PIECES" / nom, "") == []


def test_soldat_c6_5_un_fichier_cache_est_hors_format(tmp_path):
    assert cles(juger("juriste", tmp_path / "PIECES" / ".DS_Store", "")) == [
        ("piece_hors_format", 0, ".DS_Store")
    ]


# ---------------------------------------------------------------- C6-10, le Trésorier


@pytest.mark.parametrize(
    "texte, attendu",
    [
        (
            "2026-03-01=2026-02-30 X\n    a   1 EUR\n    b  -1 EUR\n",
            [("date_impossible", 1, "2026-02-30")],
        ),
        (
            "2026-03-01=02-30 X\n    a   1 EUR\n    b  -1 EUR\n",
            [("date_impossible", 1, "02-30")],
        ),
        (
            "2026-03-01 X\n    a   1 USD @ abc\n    b  -1 EUR\n",
            [("montant_illisible", 2, "a   1 USD @ abc")],
        ),
        (
            "2026-03-01 X\n    a   1  EUR\n    b  -1 EUR\n",
            [("montant_illisible", 2, "a   1  EUR")],
        ),
        (
            "2026-03-01 X\n    a   -€-1\n    b  €1\n",
            [("montant_illisible", 2, "a   -€-1")],
        ),
        (
            "2026-03-01 X\n    a   1 EUR\n    b  -1 EUR\n    (v)  1 000 EUR\n",
            [("montant_illisible", 4, "(v)  1 000 EUR")],
        ),
        ("2026-03-01 X\r\n    a   1 EUR\r\n    b  -1 EUR\r\n", []),
        (
            BOM + "2026-03-01 X\n    a   1 EUR\n    b  -2 EUR\n",
            [("ecriture_desequilibree", 1, "2026-03-01 X")],
        ),
    ],
)
def test_soldat_c6_10_cas_de_bord(tmp_path, texte, attendu):
    assert cles(juger("tresorier", tmp_path / "c.journal", texte)) == attendu


@pytest.mark.parametrize(
    "texte, message",
    [
        (
            "2026-03-01 X\n    a   1\n    b  -2\n",
            "écriture déséquilibrée, somme non nulle : -1 sans devise",
        ),
        (
            "2026-03-01 X\n    a   1 EUR\n    b  -2 EUR\n    [c]  5 EUR\n    [d]  -4 EUR\n",
            "écriture déséquilibrée, somme non nulle : -1 EUR ; 1 EUR (postes entre crochets)",
        ),
    ],
)
def test_soldat_c6_10_le_message_nomme_chaque_devise_et_sa_somme(
    tmp_path, texte, message
):
    assert [
        a["message"] for a in juger("tresorier", tmp_path / "c.journal", texte)
    ] == [message]


# ---------------------------------------------------------------- C6-11, les URL d'avant


def test_soldat_c6_11_une_url_d_avant_dans_un_bloc_de_code_est_sondee(tmp_path):
    note = ecrire(tmp_path / "brief.md", "https://example.org/a\n")
    vues = []

    def sonde(url):
        vues.append(url)
        return "mort"

    avant = "```\nhttps://example.org/a\n```\n"
    r = diag().apres_ecriture("eclaireur", note, avant, sonde=sonde)
    assert vues == ["https://example.org/a"]
    assert [a["objet"] for a in r["avis"]] == ["https://example.org/a"]


# ---------------------------------------------------------------- C6-9, la sonde


@pytest.mark.parametrize(
    "erreur", [http.client.BadStatusLine("x"), http.client.InvalidURL("x")]
)
def test_soldat_c6_9_une_reponse_mal_formee_ne_sort_pas(monkeypatch, erreur):
    def urlopen(*_a, **_k):
        raise erreur

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert diag().sonde_http("https://example.org/a") == "injoignable"


# ---------------------------------------------------------------- C6-15, la commande


def lancer(capsys, *argv):
    cli = module("empire_harnais.diagnostics.cli")
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    cli.register(sub)
    args = parser.parse_args(["diagnostics", "verifier", *argv])
    code = args.func(args)
    sortie = capsys.readouterr()
    return code, sortie.out, sortie.err


def test_soldat_c6_15_une_erreur_d_usage_avec_json_n_ecrit_que_sur_l_erreur(
    capsys, tmp_path
):
    cle = fausse_cle()
    code, out, err = lancer(
        capsys, str(tmp_path / f"{cle}.md"), "--domaine", "juriste", "--json"
    )
    assert (code, out, cle in err, len(err.strip().splitlines())) == (2, "", False, 1)


def test_soldat_c6_15_un_chemin_a_forme_de_secret_est_masque(capsys, tmp_path):
    cle = fausse_cle()
    note = ecrire(tmp_path / f"{cle}.md", "Voir [[absente]].\n")
    code, out, err = lancer(capsys, str(note), "--domaine", "juriste", "--json")
    assert code == 1 and cle not in out + err
    assert json.loads(out)["fichier"].endswith("[masqué].md")
    code, out, err = lancer(capsys, str(note), "--domaine", "juriste")
    assert code == 1 and cle not in out + err


def test_soldat_c6_15_un_domaine_absent_rend_2(capsys, tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", "x\n")
    code, _, err = lancer(capsys, str(note))
    assert code == 2 and err.strip()
