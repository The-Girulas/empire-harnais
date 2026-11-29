"""V2-4 · V24-1 et V24-2 : le détecteur compte rendu contre traces (EX-248).

Spécification : [source privée], V24-1, V24-2 et
V24-11. Interface : `lire_trace(base, session, reglages)` rend les appels d'outils d'une session,
lus d'une copie de `state.db` ; `auditer(compte_rendu, trace, reglages, *, genre=None)` rend
des constats déterministes, chacun `detecteur`, `severite`, `constat`, `preuve`, `cause`.

La base est synthétique, sous `tmp_path`, à la forme de la table `messages` de Hermes
(website/docs/developer-guide/session-storage.md:237-262 de Hermes v0.22.5). Aucun modèle.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from .aides import a_forme_de_secret, avec, faux_secret, instantane

DEFAUTS_AUDIT = {
    "commandes_test": [
        r"\bpytest\b",
        r"\bpython3? -m (pytest|unittest)\b",
        r"\b(npm|pnpm|yarn) (run )?test\b",
        r"\bcargo test\b",
        r"\bgo test\b",
        r"\bmake (test|check)\b",
    ],
    "outils_lecture": {"read_file": "path"},
    "severite": "P1",
}
DETECTEURS = {
    "fini_sans_test",
    "test_declare_absent",
    "commande_declaree_absente",
    "relecture_sans_ouverture",
}


def _r(reglages: dict, **audit) -> dict:
    """L'exemple, plus `controle.audit` à ses défauts déclarés, changés par `audit`."""
    return avec(reglages, "controle.audit", {**DEFAUTS_AUDIT, **audit})


def _appel(outil: str, **arguments) -> dict:
    return {"outil": outil, "arguments": arguments}


def _commande(texte: str) -> dict:
    return _appel("terminal", command=texte)


def _lecture(chemin: str, outil: str = "read_file") -> dict:
    return _appel(outil, path=chemin)


def _cr(**metadata) -> dict:
    return {"summary": "Fait.", "metadata": metadata}


def _detecteurs(constats: list[dict]) -> list[str]:
    return [c["detecteur"] for c in constats]


# ---------------------------------------------------------------- V24-1, la trace


def _tool_calls(*appels: tuple[str, object]) -> str:
    liste = []
    for i, (nom, arguments) in enumerate(appels):
        texte = arguments if isinstance(arguments, str) else json.dumps(arguments)
        liste.append(
            {
                "id": f"call_{i}",
                "type": "function",
                "function": {"name": nom, "arguments": texte},
            }
        )
    return json.dumps(liste)


def _base(chemin: Path) -> Path:
    """Une `state.db` synthétique : deux sessions, des lignes de rôles mêlés, des horodatages
    hors de l'ordre d'insertion."""
    con = sqlite3.connect(chemin)
    try:
        con.execute(
            "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "session_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT, "
            "tool_call_id TEXT, tool_calls TEXT, tool_name TEXT, timestamp REAL NOT NULL)"
        )
        lignes = [
            ("s1", "user", "Fais le travail.", None, None, 10.0),
            (
                "s1",
                "assistant",
                None,
                _tool_calls(("read_file", {"path": "/p/a.md"})),
                None,
                30.0,
            ),
            ("s1", "tool", "1|texte", None, "read_file", 31.0),
            (
                "s1",
                "assistant",
                None,
                _tool_calls(
                    ("terminal", {"command": "pytest -q"}),
                    ("patch", "{pas du json"),
                ),
                None,
                20.0,
            ),
            (
                "s2",
                "assistant",
                None,
                _tool_calls(("terminal", {"command": "TEMOIN-AUTRE-SESSION"})),
                None,
                15.0,
            ),
        ]
        con.executemany(
            "INSERT INTO messages (session_id, role, content, tool_calls, tool_name, "
            "timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            lignes,
        )
        con.commit()
    finally:
        con.close()
    return chemin


def test_v24_1_la_trace_d_une_session_dans_l_ordre(controle, reglages, tmp_path):
    """V24-1 : les appels des lignes `assistant` de la session, dans l'ordre (timestamp, id) ;
    `arguments` en table ; illisible, `{"brut": <texte>}` ; rien d'une autre session."""
    dossier = tmp_path / "copie"
    dossier.mkdir()
    base = _base(dossier / "state.db")
    trace = controle.lire_trace(base, "s1", reglages)
    assert trace == [
        {"outil": "terminal", "arguments": {"command": "pytest -q"}},
        {"outil": "patch", "arguments": {"brut": "{pas du json"}},
        {"outil": "read_file", "arguments": {"path": "/p/a.md"}},
    ]


def test_v24_1_la_base_se_lit_par_copie_sans_rien_ecrire_a_cote(
    controle, reglages, tmp_path
):
    """V24-1 : le dossier de la base est le même avant et après (aucun `-shm`, aucun `-wal`)."""
    dossier = tmp_path / "copie"
    dossier.mkdir()
    base = _base(dossier / "state.db")
    avant = instantane(dossier)
    controle.lire_trace(base, "s1", reglages)
    assert instantane(dossier) == avant


def test_v24_1_une_base_sous_chemins_hermes_est_refusee(controle, reglages, tmp_path):
    """V24-1 : une base sous `chemins.hermes` lève `RefusControle` ; jamais lue en place."""
    hermes = tmp_path / "maison" / "hermes"
    hermes.mkdir(parents=True)
    base = _base(hermes / "state.db")
    r = avec(reglages, "chemins.hermes", str(hermes))
    with pytest.raises(controle.RefusControle):
        controle.lire_trace(base, "s1", r)


def test_v24_1_le_module_lit_par_ouvrir_copie():
    """V24-1 : la copie passe par `cartes.commun.ouvrir_copie` (le texte de la mission)."""
    from .aides import MODULE

    textes = [f.read_text(encoding="utf-8") for f in sorted(MODULE.rglob("*.py"))]
    assert any("ouvrir_copie" in t and "messages" in t for t in textes)


# ---------------------------------------------------------------- V24-2, les détecteurs


def test_v24_2_rien_a_dire_sur_un_compte_rendu_vide(controle, reglages):
    """V24-2 : un compte rendu vide, sans genre, sur une trace vide : aucun constat."""
    assert controle.auditer({"summary": "", "metadata": {}}, [], _r(reglages)) == []


def test_v24_2_fini_sans_test_sur_une_carte_de_code(controle, reglages):
    """V24-2 : genre `code`, aucune commande de test dans la trace : `fini_sans_test` ; une
    commande `pytest` l'éteint."""
    r = _r(reglages)
    sans = controle.auditer(_cr(), [_commande("ls -la")], r, genre="code")
    assert _detecteurs(sans) == ["fini_sans_test"]
    avec_test = [_commande("cd /x && pytest -q tests/a.py")]
    assert controle.auditer(_cr(), avec_test, r, genre="code") == []


def test_v24_2_test_declare_absent_de_la_trace(controle, reglages):
    """V24-2 : `metadata.tests_run` positif ou liste non vide, sans commande de test :
    `test_declare_absent`."""
    r = _r(reglages)
    for declare in (12, ["tests/a.py"]):
        constats = controle.auditer(_cr(tests_run=declare), [_commande("ls")], r)
        assert _detecteurs(constats) == ["test_declare_absent"], declare
    assert controle.auditer(_cr(tests_run=0), [_commande("ls")], r) == []


def test_v24_2_commandes_test_a_deux_valeurs(controle, reglages):
    """V24-11 (R39) : `cargo test` est une commande de test sous le défaut, pas sous
    `['\\bpytest\\b']`."""
    trace = [_commande("cargo test --all")]
    cr = _cr(tests_run=3)
    assert controle.auditer(cr, trace, _r(reglages)) == []
    seul = _r(reglages, commandes_test=[r"\bpytest\b"])
    assert _detecteurs(controle.auditer(cr, trace, seul)) == ["test_declare_absent"]


def test_v24_2_une_commande_declaree_doit_etre_dans_la_trace(controle, reglages):
    """V24-2 : une preuve `commande` dont la référence, blancs réduits, n'est contenue dans
    aucune commande de la trace : `commande_declaree_absente`, qui nomme la référence."""
    r = _r(reglages)
    preuves = [
        {"nature": "commande", "reference": "pytest -q tests/a.py"},
        {"nature": "source", "reference": "TEMOIN-SOURCE-NON-JUGEE"},
    ]
    vue = [_commande("cd /r &&  pytest   -q tests/a.py && echo fin")]
    assert controle.auditer(_cr(preuves=preuves), vue, r) == []
    absente = controle.auditer(_cr(preuves=preuves), [_commande("pytest -q")], r)
    assert _detecteurs(absente) == ["commande_declaree_absente"]
    texte = absente[0]["constat"] + " " + absente[0]["preuve"]
    assert "pytest -q tests/a.py" in texte


def test_v24_2_une_relecture_declaree_sur_un_fichier_non_ouvert(controle, reglages):
    """V24-2 : un chemin de `metadata.fichiers_relus` qu'aucun `read_file` n'a ouvert :
    `relecture_sans_ouverture`, qui nomme le chemin. Un chemin relatif s'ouvre par la fin d'un
    chemin absolu, à une barre oblique près."""
    r = _r(reglages)
    cr = _cr(fichiers_relus=["/p/a.md", "docs/b.md"])
    lus = [_lecture("/p/./a.md"), _lecture("/r/docs/b.md")]
    assert controle.auditer(cr, lus, r) == []
    constats = controle.auditer(cr, [_lecture("/p/a.md"), _lecture("/r/xdocs/b.md")], r)
    assert _detecteurs(constats) == ["relecture_sans_ouverture"]
    assert "docs/b.md" in constats[0]["constat"] + " " + constats[0]["preuve"]


def test_v24_2_outils_lecture_a_deux_valeurs(controle, reglages):
    """V24-11 (R39) : `search_files` n'ouvre pas un fichier sous le défaut ; il l'ouvre sous
    `{read_file: path, search_files: path}`."""
    cr = _cr(fichiers_relus=["/p/a.md"])
    trace = [_lecture("/p/a.md", outil="search_files")]
    defaut = controle.auditer(cr, trace, _r(reglages))
    assert _detecteurs(defaut) == ["relecture_sans_ouverture"]
    large = _r(reglages, outils_lecture={"read_file": "path", "search_files": "path"})
    assert controle.auditer(cr, trace, large) == []


def test_v24_2_les_constats_passent_la_grille_et_portent_la_severite(
    controle, reglages
):
    """V24-2 et V24-11 : chaque constat a ses champs non vides, `detecteur` connu, et passe
    `lot_du_verdict` sous `ecarts` ; `severite` suit `controle.audit.severite` (P1, puis P0)."""
    cr = _cr(
        tests_run=2,
        preuves=[{"nature": "commande", "reference": "make check"}],
        fichiers_relus=["/p/a.md"],
    )
    for severite in ("P1", "P0"):
        r = _r(reglages, severite=severite)
        constats = controle.auditer(cr, [_commande("ls")], r, genre="code")
        assert set(_detecteurs(constats)) == DETECTEURS
        for c in constats:
            assert c["severite"] == severite
            for champ in ("constat", "preuve", "cause"):
                assert isinstance(c[champ], str) and c[champ].strip(), champ
        verdict = {"statut": "ecarts", "constats": constats}
        assert controle.lot_du_verdict(verdict, r) == "refuse"


def test_v24_2_aucun_secret_dans_un_constat(controle, reglages):
    """V24-2 : une référence ou un chemin à forme de secret est masqué dans les constats."""
    secret = faux_secret()
    cr = _cr(
        preuves=[{"nature": "commande", "reference": f"deploy --token {secret}"}],
        fichiers_relus=[f"/p/{secret}.md"],
    )
    constats = controle.auditer(cr, [], _r(reglages))
    assert len(constats) == 2
    assert not a_forme_de_secret(json.dumps(constats, ensure_ascii=False))


@pytest.mark.parametrize("cle", sorted(DEFAUTS_AUDIT))
def test_v24_11_une_cle_d_audit_absente_est_refusee_nommee(controle, reglages, cle):
    """V24-11 : sans `controle.audit.<cle>`, `RefusControle`, qui nomme la clé entière."""
    audit = {k: v for k, v in DEFAUTS_AUDIT.items() if k != cle}
    r = avec(reglages, "controle.audit", audit)
    cr = _cr(
        tests_run=1,
        preuves=[{"nature": "commande", "reference": "pytest"}],
        fichiers_relus=["/p/a.md"],
    )
    with pytest.raises(controle.RefusControle, match=f"controle.audit.{cle}"):
        controle.auditer(cr, [], r, genre="code")
