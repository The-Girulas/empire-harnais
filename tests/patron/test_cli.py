"""`empire patron …` : codes de sortie (0 accepté, 1 refusé, 2 usage), sortie courte, journal, --json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron import skill

from .exemples import carte_valide, copie, ecrire_md


def lancer(*argv: str) -> int:
    """Le module seul, monté comme `cli.main` le monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def _config(tmp_path: Path, texte: str = "patron: {}\n") -> str:
    chemin = tmp_path / "empire.yaml"
    chemin.write_text(texte, encoding="utf-8")
    return str(chemin)


def test_controle_etape_accepte(sorties, dossier, tmp_path, capsys):
    fichier = ecrire_md(dossier / "mission.md", sorties[2])
    journal = tmp_path / "journal.jsonl"
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(journal),
        "--config",
        _config(tmp_path),
    )
    sortie = capsys.readouterr().out.splitlines()
    assert code == 0
    assert sortie == [f"accepté : {fichier} (étape 2, Cadrer)"]
    entree = json.loads(journal.read_text(encoding="utf-8").splitlines()[-1])
    assert (
        entree["accepte"] is True and entree["etape"] == 2 and entree["manques"] == []
    )


def test_controle_etape_refuse_avec_les_manques(sorties, dossier, tmp_path, capsys):
    sortie = copie(sorties[2])
    del sortie["destination"]
    sortie["appetit"] = ""
    fichier = ecrire_md(dossier / "mission.md", sortie)
    journal = tmp_path / "journal.jsonl"
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(journal),
        "--config",
        _config(tmp_path),
    )
    lignes = capsys.readouterr().out.splitlines()
    assert code == 1
    assert lignes == [
        f"refusé : {fichier} (étape 2, Cadrer), 2 manques",
        "- champ absent : destination",
        "- champ vide : appetit",
    ]
    entree = json.loads(journal.read_text(encoding="utf-8").splitlines()[-1])
    assert entree["accepte"] is False
    assert entree["manques"] == ["champ absent : destination", "champ vide : appetit"]


def test_sortie_courte_et_pointeur_vers_le_journal(sorties, dossier, tmp_path, capsys):
    sortie = copie(sorties[2])
    for cle in ("destination", "appetit", "echeance", "enonce", "hors_perimetre"):
        del sortie[cle]
    fichier = ecrire_md(dossier / "mission.md", sortie)
    journal = tmp_path / "journal.jsonl"
    config = _config(tmp_path, "patron:\n  sortie_lignes_max: 3\n")
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(journal),
        "--config",
        config,
    )
    lignes = capsys.readouterr().out.splitlines()
    assert code == 1
    assert len(lignes) == 3
    assert lignes[-1] == f"… et 4 autres, détail dans {journal}"
    assert len(json.loads(journal.read_text(encoding="utf-8"))["manques"]) == 5


def test_controle_etape_json(sorties, dossier, tmp_path, capsys):
    fichier = ecrire_md(dossier / "classement.md", sorties[1])
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--json",
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    rendu = json.loads(capsys.readouterr().out)
    assert code == 0
    assert (
        rendu["accepte"] is True and rendu["etape"] == 1 and rendu["nom"] == "Classer"
    )
    assert rendu["outils_exiges"] == ["classement", "cynefin"]


def test_controle_etape_etape_imposee(sorties, dossier, tmp_path, capsys):
    fichier = ecrire_md(dossier / "mission.md", sorties[2])
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--etape",
        "3",
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    assert code == 1
    assert (
        "- étape attendue 3 : la sortie dit 2" in capsys.readouterr().out.splitlines()
    )


def test_controle_etape_fichier_absent(tmp_path, capsys):
    code = lancer(
        "patron",
        "controle-etape",
        str(tmp_path / "absent.md"),
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    assert code == 2
    assert "fichier introuvable" in capsys.readouterr().err


def test_controle_etape_sans_etape(tmp_path, capsys):
    fichier = ecrire_md(tmp_path / "x.md", {"titre": "sans étape"})
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    assert code == 2
    assert "étape absente" in capsys.readouterr().err


def test_reglages_illisibles(sorties, dossier, tmp_path, capsys):
    fichier = ecrire_md(dossier / "mission.md", sorties[2])
    code = lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        str(tmp_path / "absent.yaml"),
    )
    assert code == 2
    assert "réglages illisibles" in capsys.readouterr().err


def test_controle_carte(tmp_path, capsys):
    fichier = ecrire_md(tmp_path / "map.md", carte_valide())
    code = lancer(
        "patron",
        "controle-carte",
        str(fichier),
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        f"accepté : {fichier} (carte du brouillard)"
    ]


def test_controle_carte_refuse(tmp_path, capsys):
    carte = copie(carte_valide())
    del carte["facettes"]["ciel"]
    fichier = ecrire_md(tmp_path / "map.md", carte)
    code = lancer(
        "patron",
        "controle-carte",
        str(fichier),
        "--facettes",
        "calendrier",
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )
    assert code == 1
    assert capsys.readouterr().out.splitlines() == [
        f"refusé : {fichier} (carte du brouillard), 2 manques",
        "- facette non couverte : ciel",
        "- facette non couverte : calendrier",
    ]


def test_generer_skill_puis_verifier(tmp_path, capsys):
    cible = tmp_path / "skills" / "patron"
    config = _config(tmp_path, f"chemins:\n  hermes: {tmp_path / 'hermes'}\n")
    assert lancer("patron", "generer-skill", str(cible), "--config", config) == 0
    empreinte = skill.empreinte(skill.rendre())
    assert capsys.readouterr().out.strip().endswith(f"empreinte {empreinte[:16]})")
    assert (
        lancer("patron", "generer-skill", str(cible), "--verifier", "--config", config)
        == 0
    )
    assert capsys.readouterr().out.startswith(f"identique : {cible}")
    (cible / "SKILL.md").write_text(
        "---\nname: patron\n---\nretouché\n", encoding="utf-8"
    )
    assert (
        lancer("patron", "generer-skill", str(cible), "--verifier", "--config", config)
        == 1
    )
    assert capsys.readouterr().out.splitlines() == [
        f"différent : {cible}, 1 écart",
        "- différent : SKILL.md",
    ]


def test_generer_skill_refuse_sous_hermes(tmp_path, capsys):
    hermes = tmp_path / "hermes"
    config = _config(tmp_path, f"chemins:\n  hermes: {hermes}\n")
    code = lancer(
        "patron", "generer-skill", str(hermes / "skills" / "patron"), "--config", config
    )
    assert code == 2
    assert "refusée sous" in capsys.readouterr().err
    assert not hermes.exists()


def _controle_etape_brut(tmp_path: Path, texte: str) -> int:
    fichier = tmp_path / "x.md"
    fichier.write_text(texte, encoding="utf-8")
    return lancer(
        "patron",
        "controle-etape",
        str(fichier),
        "--journal",
        str(tmp_path / "j.jsonl"),
        "--config",
        _config(tmp_path),
    )


def test_controle_etape_sans_champ_etape_message_exact(tmp_path, capsys):
    assert _controle_etape_brut(tmp_path, "---\ntitre: sans étape\n---\n") == 2
    assert capsys.readouterr().err == (
        "erreur : étape absente du frontmatter de x.md (champ etape)\n"
    )


def test_controle_etape_frontmatter_non_ferme(tmp_path, capsys):
    assert _controle_etape_brut(tmp_path, "---\netape: 2\n") == 2
    assert capsys.readouterr().err == (
        "erreur : frontmatter non fermé : une ligne `---` manque\n"
    )


def test_controle_etape_frontmatter_yaml_invalide(tmp_path, capsys):
    assert _controle_etape_brut(tmp_path, "---\netape: [2\n---\n") == 2
    assert capsys.readouterr().err == (
        "erreur : frontmatter YAML invalide : expected ',' or ']', but got "
        "'<stream end>' (ligne 2, colonne 10)\n"
    )
