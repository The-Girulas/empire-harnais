"""C6-6 à C6-9 : l'Éclaireur, les liens vers une note, les liens locaux, les URL, la sonde.

Spécification : `[source privée]`. Aucun réseau : la sonde est
une doublure, ou `urllib.request.urlopen` est remplacée (montage commun).
"""

from __future__ import annotations

import socket
import urllib.error
import urllib.request

import pytest

from .montage import avis, diag, ecrire, fausse_urlopen, numero


def paires(liste):
    return [(a["code"], a["objet"]) for a in liste]


class Sonde:
    """Une sonde d'essai : l'issue prévue par URL, et la liste des URL sondées."""

    def __init__(self, issues: dict[str, str] | None = None, defaut: str = "vivant"):
        self.issues = issues or {}
        self.defaut = defaut
        self.appels: list[str] = []

    def __call__(self, url: str) -> str:
        self.appels.append(url)
        return self.issues.get(url, self.defaut)


# ---------------------------------------------------------------- C6-6, les liens vers une note


def test_c6_6_l_eclaireur_signale_un_lien_vers_une_note_absente(tmp_path):
    ecrire(tmp_path / "Veille" / "modeles.md", "x\n")
    texte = "# Brief\n\nVoir [[modeles]] et [[agents-2026]].\n"
    trouve = avis("eclaireur", tmp_path / "Veille" / "brief.md", texte, racine=tmp_path)
    assert paires(trouve) == [("lien_mort", "agents-2026")]
    assert trouve[0]["ligne"] == 3


# ---------------------------------------------------------------- C6-7, les liens locaux


def test_c6_7_un_lien_local_absent_est_mort(tmp_path):
    veille = tmp_path / "Veille"
    ecrire(veille / "annexes" / "presente.md", "x\n")
    texte = "# Brief\n\n- [une annexe](annexes/presente.md)\n- [une autre](annexes/absente.md)\n"
    trouve = avis("eclaireur", veille / "brief.md", texte)
    assert paires(trouve) == [("lien_mort", "annexes/absente.md")]
    assert trouve[0]["ligne"] == numero(texte, "absente.md")


@pytest.mark.parametrize(
    "lien",
    [
        "[x](presente.md#section)",
        "[x](presente.md?vue=1)",
        "[x](<presente.md>)",
        '[x](presente.md "un titre")',
        "![une image](figure.png)",
        "[x](mon%20fichier.md)",
        "[x](../Veille/presente.md)",
        "[x](sous/)",
    ],
)
def test_c6_7_les_formes_d_un_lien_local_trouve(tmp_path, lien):
    veille = tmp_path / "Veille"
    ecrire(veille / "presente.md", "x\n")
    ecrire(veille / "figure.png", "x\n")
    ecrire(veille / "mon fichier.md", "x\n")
    (veille / "sous").mkdir()
    texte = f"Voir {lien}.\n"
    assert avis("eclaireur", veille / "brief.md", texte) == []


def test_c6_7_un_chemin_absolu_reste_tel_quel(tmp_path):
    present = ecrire(tmp_path / "ailleurs" / "present.md", "x\n")
    absent = tmp_path / "ailleurs" / "absent.md"
    texte = f"[a]({present}) et [b]({absent})\n"
    assert paires(avis("eclaireur", tmp_path / "Veille" / "brief.md", texte)) == [
        ("lien_mort", str(absent))
    ]


@pytest.mark.parametrize(
    "lien",
    [
        "[x](#section)",
        "[x](mailto:quelquun@example.org)",
        "[x](ftp://example.org/f)",
        "[x](obsidian://open?vault=V)",
    ],
)
def test_c6_7_une_ancre_ou_un_autre_schema_n_est_pas_un_lien_local(tmp_path, lien):
    sonde = Sonde(defaut="mort")
    assert (
        avis("eclaireur", tmp_path / "brief.md", f"Voir {lien}.\n", sonde=sonde) == []
    )
    assert sonde.appels == []


def test_c6_7_le_juriste_ne_juge_pas_les_liens_locaux(tmp_path):
    texte = "Voir [l'annexe](annexes/absente.md).\n"
    assert avis("juriste", tmp_path / "DOSSIER.md", texte) == []


# ---------------------------------------------------------------- C6-8, les URL


def test_c6_8_sans_sonde_aucune_url_n_est_jugee(tmp_path):
    texte = "Source : https://example.org/article-retire\n"
    assert avis("eclaireur", tmp_path / "brief.md", texte) == []
    assert avis("eclaireur", tmp_path / "brief.md", texte, sonde=None) == []


@pytest.mark.parametrize(
    "issue, attendu",
    [
        ("mort", [("lien_mort", "https://example.org/a")]),
        ("injoignable", [("lien_injoignable", "https://example.org/a")]),
        ("vivant", []),
    ],
)
def test_c6_8_l_issue_de_la_sonde_fait_l_avis(tmp_path, issue, attendu):
    sonde = Sonde({"https://example.org/a": issue})
    texte = "# Brief\n\nSource : https://example.org/a\n"
    trouve = avis("eclaireur", tmp_path / "brief.md", texte, sonde=sonde)
    assert paires(trouve) == attendu
    assert all(a["ligne"] == 3 for a in trouve)
    assert sonde.appels == ["https://example.org/a"]


@pytest.mark.parametrize(
    "ecrit, url",
    [
        ("Source : https://example.org/a.", "https://example.org/a"),
        ("(voir https://example.org/a)", "https://example.org/a"),
        ("Sources : https://example.org/a, puis la suite", "https://example.org/a"),
        ("[le rapport](https://example.org/a)", "https://example.org/a"),
        ('[le rapport](https://example.org/a "titre")', "https://example.org/a"),
        ("<https://example.org/a>", "https://example.org/a"),
        (
            "http://example.org/chemin?q=1&r=2#frag !",
            "http://example.org/chemin?q=1&r=2#frag",
        ),
        ('"https://example.org/a"', "https://example.org/a"),
        ("[voir](https://example.org/a).", "https://example.org/a"),
    ],
)
def test_c6_8_les_bords_d_une_url(tmp_path, ecrit, url):
    sonde = Sonde(defaut="mort")
    trouve = avis("eclaireur", tmp_path / "brief.md", f"{ecrit}\n", sonde=sonde)
    assert sonde.appels == [url]
    assert paires(trouve) == [("lien_mort", url)]


def test_c6_8_une_url_distincte_n_est_sondee_qu_une_fois(tmp_path):
    sonde = Sonde(defaut="vivant")
    texte = "https://example.org/a\nhttps://example.org/b\n[a](https://example.org/a)\nhttps://example.org/a.\n"
    avis("eclaireur", tmp_path / "brief.md", texte, sonde=sonde)
    assert sorted(sonde.appels) == ["https://example.org/a", "https://example.org/b"]


def test_c6_8_le_juriste_ne_sonde_pas(tmp_path):
    sonde = Sonde(defaut="mort")
    texte = "Article 1240, https://example.org/a, consulté le 2026-11-16.\n"
    assert avis("juriste", tmp_path / "NOTES.md", texte, sonde=sonde) == []
    assert sonde.appels == []


# ---------------------------------------------------------------- C6-9, la sonde par défaut


def http_error(url: str, statut: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, statut, "erreur d'essai", None, None)


URL = "https://example.org/rapport"


@pytest.fixture
def appels():
    return []


def poser(monkeypatch, appels, issues):
    monkeypatch.setattr(urllib.request, "urlopen", fausse_urlopen(issues, appels))


@pytest.mark.parametrize("statut", [200, 204, 301, 399])
def test_c6_9_un_statut_sous_400_est_vivant(monkeypatch, appels, statut):
    poser(monkeypatch, appels, {URL: statut})
    assert diag().sonde_http(URL) == "vivant"
    assert appels == [("HEAD", URL, 5.0)]


@pytest.mark.parametrize("statut", [404, 410])
def test_c6_9_404_et_410_sont_morts(monkeypatch, appels, statut):
    poser(monkeypatch, appels, {URL: http_error(URL, statut)})
    assert diag().sonde_http(URL) == "mort"
    assert [a[0] for a in appels] == ["HEAD"]


@pytest.mark.parametrize("statut", [400, 401, 403, 429, 500, 502, 503])
def test_c6_9_une_autre_erreur_http_est_injoignable(monkeypatch, appels, statut):
    poser(monkeypatch, appels, {URL: http_error(URL, statut)})
    assert diag().sonde_http(URL) == "injoignable"
    assert [a[0] for a in appels] == ["HEAD"]


@pytest.mark.parametrize("refus", [405, 501])
@pytest.mark.parametrize(
    "issue_get, attendu", [(200, "vivant"), (404, "mort"), (403, "injoignable")]
)
def test_c6_9_head_refuse_donne_une_seule_requete_get(
    monkeypatch, appels, refus, issue_get, attendu
):
    get = issue_get if issue_get < 400 else http_error(URL, issue_get)
    poser(
        monkeypatch, appels, {("HEAD", URL): http_error(URL, refus), ("GET", URL): get}
    )
    assert diag().sonde_http(URL) == attendu
    assert [a[0] for a in appels] == ["HEAD", "GET"]


def test_c6_9_un_nom_qui_ne_se_resout_pas_est_mort(monkeypatch, appels):
    erreur = urllib.error.URLError(socket.gaierror(8, "nodename nor servname provided"))
    poser(monkeypatch, appels, {URL: erreur})
    assert diag().sonde_http(URL) == "mort"


@pytest.mark.parametrize(
    "erreur",
    [
        urllib.error.URLError(ConnectionRefusedError(61, "Connection refused")),
        urllib.error.URLError(TimeoutError("timed out")),
        urllib.error.URLError("raison en texte"),
        TimeoutError("timed out"),
        ConnectionResetError(54, "Connection reset by peer"),
        OSError("erreur de système"),
    ],
)
def test_c6_9_le_reste_est_injoignable_sans_lever(monkeypatch, appels, erreur):
    poser(monkeypatch, appels, {URL: erreur})
    assert diag().sonde_http(URL) == "injoignable"


def test_c6_9_le_delai_est_passe_a_urlopen(monkeypatch, appels):
    poser(monkeypatch, appels, {URL: 200})
    assert diag().sonde_http(URL, delai_s=1.5) == "vivant"
    assert appels == [("HEAD", URL, 1.5)]


@pytest.mark.parametrize(
    "url",
    ["ftp://example.org/f", "file:///etc/hosts", "mailto:a@example.org", "example.org"],
)
def test_c6_9_un_autre_schema_leve_value_error_sans_reseau(monkeypatch, appels, url):
    poser(monkeypatch, appels, {})
    with pytest.raises(ValueError):
        diag().sonde_http(url)
    assert appels == []


def test_c6_9_la_sonde_par_defaut_branchee_sur_l_eclaireur(
    monkeypatch, appels, tmp_path
):
    poser(
        monkeypatch,
        appels,
        {
            "https://example.org/mort": http_error("https://example.org/mort", 404),
            "https://example.org/vivant": 200,
        },
    )
    texte = "- https://example.org/mort\n- https://example.org/vivant\n"
    trouve = avis("eclaireur", tmp_path / "brief.md", texte, sonde=diag().sonde_http)
    assert paires(trouve) == [("lien_mort", "https://example.org/mort")]
