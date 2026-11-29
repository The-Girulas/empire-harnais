"""C6-15 : la commande `empire diagnostics verifier`, posée par `register` sur un analyseur neuf.

Spécification : `[source privée]`. `cli.py` du harnais n'est pas
touché par le paquet : l'enregistrement dans `MODULES` se fait à l'intégration. Aucun réseau :
`urllib.request.urlopen` est remplacée quand la sonde doit tourner.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from .montage import ecrire, fausse_cle, fausse_urlopen, module, numero


def analyseur() -> argparse.ArgumentParser:
    cli = module("empire_harnais.diagnostics.cli")
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    cli.register(sub)
    return parser


def lancer(capsys, *argv: str) -> tuple[int, str, str]:
    args = analyseur().parse_args(["diagnostics", "verifier", *argv])
    code = args.func(args)
    sortie = capsys.readouterr()
    return code, sortie.out, sortie.err


def lancer_json(capsys, *argv: str) -> tuple[int, dict]:
    code, out, _ = lancer(capsys, *argv, "--json")
    return code, json.loads(out)


FAUTE = "# Dossier\n\nÉchéance : 15/12/2026.\n"


def test_c6_15_register_pose_diagnostics_verifier():
    args = analyseur().parse_args(
        ["diagnostics", "verifier", "note.md", "--domaine", "juriste"]
    )
    assert callable(args.func)
    args = analyseur().parse_args(
        [
            "diagnostics", "verifier", "note.md", "--domaine", "eclaireur",
            "--avant", "avant.md", "--racine", ".", "--sans-reseau",
            "--config", "empire.yaml", "--json",
        ]
    )  # fmt: skip
    assert callable(args.func)


def test_c6_15_une_faute_rend_1_et_la_nomme(capsys, tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", FAUTE)
    code, out, _ = lancer(capsys, str(note), "--domaine", "juriste")
    assert code == 1
    assert f":{numero(FAUTE, '15/12/2026')}: date_hors_format" in out
    assert "15/12/2026" in out


def test_c6_15_un_fichier_sain_rend_0(capsys, tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", "# Rien à redire\n")
    code, out, _ = lancer(capsys, str(note), "--domaine", "juriste")
    assert code == 0
    assert "aucun avis" in out


def test_c6_15_la_sortie_json(capsys, tmp_path):
    note = ecrire(tmp_path / "DOSSIER.md", FAUTE)
    code, d = lancer_json(capsys, str(note), "--domaine", "juriste")
    assert code == 1
    assert set(d) == {"code", "domaine", "fichier", "concerne", "avis"}
    assert d["code"] == 1 and d["domaine"] == "juriste" and d["concerne"] is True
    assert Path(d["fichier"]).resolve() == note.resolve()
    assert [(a["code"], a["objet"]) for a in d["avis"]] == [
        ("date_hors_format", "15/12/2026")
    ]
    assert all(set(a) == {"code", "ligne", "objet", "message"} for a in d["avis"])


def test_c6_15_avant_ne_garde_que_les_ecarts_nouveaux(capsys, tmp_path):
    avant = ecrire(tmp_path / "avant.md", FAUTE)
    note = ecrire(tmp_path / "DOSSIER.md", FAUTE + "Voir [[absente]].\n")
    code, d = lancer_json(
        capsys, str(note), "--domaine", "juriste", "--avant", str(avant)
    )
    assert code == 1
    assert [(a["code"], a["objet"]) for a in d["avis"]] == [("lien_mort", "absente")]
    code, d = lancer_json(
        capsys, str(avant), "--domaine", "juriste", "--avant", str(avant)
    )
    assert code == 0 and d["avis"] == []


def test_c6_15_un_fichier_non_concerne_rend_0(capsys, tmp_path):
    note = ecrire(tmp_path / "note.md", "Voir [[absente]].\n")
    code, d = lancer_json(capsys, str(note), "--domaine", "tresorier")
    assert code == 0 and d["concerne"] is False and d["avis"] == []


def test_c6_15_le_tresorier_par_la_commande(capsys, tmp_path):
    texte = "2026-01-20 Courses\n    charges:alimentation    42.50 EUR\n    actifs:banque          -40.00 EUR\n"
    journal = ecrire(tmp_path / "comptabilite.journal", texte)
    code, d = lancer_json(capsys, str(journal), "--domaine", "tresorier")
    assert code == 1
    assert [(a["code"], a["ligne"]) for a in d["avis"]] == [
        ("ecriture_desequilibree", 1)
    ]


@pytest.mark.parametrize(
    "cas", ["domaine", "fichier", "dossier", "avant", "racine", "config"]
)
def test_c6_15_une_erreur_d_usage_rend_2_par_la_fonction(capsys, tmp_path, cas):
    note = ecrire(tmp_path / "DOSSIER.md", FAUTE)
    illisible = ecrire(tmp_path / "illisible.yaml", "secrets: [motifs\n")
    argv = {
        "domaine": [str(note), "--domaine", "forge"],
        "fichier": [str(tmp_path / "absent.md"), "--domaine", "juriste"],
        "dossier": [str(tmp_path), "--domaine", "juriste"],
        "avant": [
            str(note),
            "--domaine",
            "juriste",
            "--avant",
            str(tmp_path / "absent.md"),
        ],
        "racine": [str(note), "--domaine", "juriste", "--racine", str(note)],
        "config": [str(note), "--domaine", "juriste", "--config", str(illisible)],
    }[cas]
    try:
        code, out, err = lancer(capsys, *argv)
    except SystemExit as e:
        pytest.fail(f"argparse a rendu {e.code} : le code 2 doit venir de la fonction")
    assert code == 2
    assert err.strip()


def test_c6_15_la_racine_par_defaut_est_le_dossier_du_fichier(capsys, tmp_path):
    affaire = tmp_path / "Affaire"
    ecrire(affaire / "voisine.md", "x\n")
    note = ecrire(affaire / "DOSSIER.md", "Voir [[voisine]].\n")
    code, _, _ = lancer(capsys, str(note), "--domaine", "juriste")
    assert code == 0
    vide = tmp_path / "vide"
    vide.mkdir()
    code, d = lancer_json(
        capsys, str(note), "--domaine", "juriste", "--racine", str(vide)
    )
    assert code == 1 and [a["objet"] for a in d["avis"]] == ["voisine"]


def test_c6_15_l_eclaireur_sonde_par_defaut(monkeypatch, capsys, tmp_path):
    url = "https://example.org/retire"
    appels = []
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        fausse_urlopen(
            {url: urllib.error.HTTPError(url, 404, "absent", None, None)}, appels
        ),
    )
    note = ecrire(tmp_path / "brief.md", f"Source : {url}\n")
    code, d = lancer_json(capsys, str(note), "--domaine", "eclaireur")
    assert code == 1
    assert [(a["code"], a["objet"]) for a in d["avis"]] == [("lien_mort", url)]
    assert appels == [("HEAD", url, 5.0)]


def test_c6_15_sans_reseau_aucune_sonde(monkeypatch, capsys, tmp_path):
    appels = []
    monkeypatch.setattr(urllib.request, "urlopen", fausse_urlopen({}, appels))
    note = ecrire(tmp_path / "brief.md", "Source : https://example.org/retire\n")
    code, d = lancer_json(capsys, str(note), "--domaine", "eclaireur", "--sans-reseau")
    assert code == 0 and d["avis"] == []
    assert appels == []


def test_c6_15_le_juriste_ne_sonde_pas_par_la_commande(monkeypatch, capsys, tmp_path):
    appels = []
    monkeypatch.setattr(urllib.request, "urlopen", fausse_urlopen({}, appels))
    note = ecrire(
        tmp_path / "NOTES.md",
        "Article 1240, https://example.org/a, consulté le 2026-11-16.\n",
    )
    code, _, _ = lancer(capsys, str(note), "--domaine", "juriste")
    assert code == 0 and appels == []


def test_c6_15_les_motifs_des_reglages_masquent_les_deux_sorties(capsys, tmp_path):
    cfg = ecrire(tmp_path / "empire.yaml", 'secrets:\n  motifs: ["MOTIF[0-9]{6}"]\n')
    note = ecrire(tmp_path / "DOSSIER.md", "Voir [[MOTIF123456]].\n")
    code, out, err = lancer(
        capsys, str(note), "--domaine", "juriste", "--config", str(cfg)
    )
    assert code == 1
    assert "lien_mort" in out
    assert "MOTIF123456" not in out + err
    code, out, err = lancer(
        capsys, str(note), "--domaine", "juriste", "--config", str(cfg), "--json"
    )
    assert code == 1
    assert json.loads(out)["avis"][0]["code"] == "lien_mort"
    assert "MOTIF123456" not in out + err


def test_c6_15_sans_config_les_motifs_du_socle(capsys, tmp_path):
    cle = fausse_cle()
    note = ecrire(tmp_path / "DOSSIER.md", f"Voir [[note-{cle}]] et [[MOTIF123456]].\n")
    code, out, err = lancer(capsys, str(note), "--domaine", "juriste", "--json")
    assert code == 1
    assert cle not in out + err
    assert "MOTIF123456" in out
