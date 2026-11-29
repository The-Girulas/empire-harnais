"""Tests du soldat de C3 : `ecarts`, `controle-ajouts` et `audit`, au-delà des critères.

Ce que les tests d'acceptation de l'auteur ne jugent pas : un profil de J0 absent du catalogue,
une base ou une explication fautive, la sortie texte, un identifiant en double, un bloc
illisible, une date YAML, une règle vide, un catalogue illisible.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .arbre import (
    ID_ENTREE,
    J0,
    arbre_j0,
    arbre_simple,
    champs_manquants,
    dossier_profil,
    ecrire,
    ecrire_yaml,
    empire_yaml,
    entree,
    lancer,
    lancer_json,
    modeles,
    recenser,
    registre,
    skill,
)


def _catalogue(tmp_path: Path, retirer: str | None = None) -> tuple[Path, Path]:
    hermes = arbre_j0(tmp_path)
    if retirer:
        shutil.rmtree(dossier_profil(hermes, retirer))
    config = empire_yaml(tmp_path, hermes)
    assert recenser(config, tmp_path / "s", "--modeles", str(modeles(tmp_path))) == 0
    return config, tmp_path / "s" / "catalogue.json"


def _ecarts(*extra: str) -> int:
    return lancer("ecarts", *extra)


def test_un_profil_de_j0_absent_du_catalogue(tmp_path, capsys):
    config, cat = _catalogue(tmp_path, retirer="chasseur")
    code, rapport = lancer_json(capsys, "ecarts", "--config", str(config),
                                "--catalogue", str(cat), "--base", str(J0))  # fmt: skip
    projection = [(e["type"], e["profil"], e["cle"], e["j0"], e["catalogue"])
                  for e in rapport["ecarts"]]  # fmt: skip
    assert projection == [("profil", "chasseur", "profil", True, False)]
    assert code == 1


def test_une_base_sans_tableau_rend_2(tmp_path):
    config, cat = _catalogue(tmp_path)
    base = ecrire(tmp_path / "base.md", "# Rien\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
    code = _ecarts(
        "--config", str(config), "--catalogue", str(cat), "--base", str(base)
    )
    assert code == 2


def test_une_explication_de_type_inconnu_rend_2(tmp_path, capsys):
    config, cat = _catalogue(tmp_path)
    fichier = ecrire_yaml(tmp_path / "x.yaml",
                          {"explications": [{"type": "bidule", "raison": "Parce que."}]})  # fmt: skip
    code = _ecarts("--config", str(config), "--catalogue", str(cat), "--base", str(J0),
                   "--explications", str(fichier))  # fmt: skip
    assert code == 2
    assert "type parmi" in capsys.readouterr().err


def test_la_sortie_texte_des_ecarts(tmp_path, capsys):
    config, cat = _catalogue(tmp_path, retirer="poste")
    capsys.readouterr()
    code = _ecarts("--config", str(config), "--catalogue", str(cat), "--base", str(J0))
    lignes = capsys.readouterr().out.splitlines()
    assert code == 1
    assert (
        "écart : profil poste profil : J0 True, catalogue False ; non expliqué"
        in lignes
    )
    assert lignes[-1].startswith(
        "1 écarts, 1 non expliqués ; sans base en J0 : modele, outil"
    )


def _config(tmp_path: Path, regle: list[str] | None = None) -> Path:
    hermes = tmp_path / "hermes"
    hermes.mkdir(exist_ok=True)
    if regle is None:
        return empire_yaml(tmp_path, hermes)
    return empire_yaml(tmp_path, hermes, regle=regle)


def test_un_identifiant_en_double_est_un_manque(tmp_path, capsys):
    fichier = registre(tmp_path / "r.md", [entree(), entree()])
    code, rapport = lancer_json(capsys, "controle-ajouts", "--config",
                                str(_config(tmp_path)), "--registre", str(fichier))  # fmt: skip
    assert rapport["entrees"] == 2
    assert champs_manquants(rapport) == {(ID_ENTREE, "id")}
    assert code == 1


def test_un_bloc_yaml_illisible_est_un_manque(tmp_path, capsys):
    fichier = registre(tmp_path / "r.md", [])
    with fichier.open("a", encoding="utf-8") as f:
        f.write("\n## A-2 · Cassé\n\n```yaml\nid: [A-2\n```\n")
    code, rapport = lancer_json(capsys, "controle-ajouts", "--config",
                                str(_config(tmp_path)), "--registre", str(fichier))  # fmt: skip
    assert [m["champ"] for m in rapport["manques"]] == ["bloc"]
    assert code == 1


def test_une_date_yaml_sans_guillemets_est_acceptee(tmp_path, capsys):
    fichier = registre(tmp_path / "r.md", [entree()])
    texte = fichier.read_text(encoding="utf-8").replace(
        "date: '2026-11-17'", "date: 2026-11-17"
    )
    fichier.write_text(texte, encoding="utf-8")
    assert "date: 2026-11-17\n" in texte
    code, rapport = lancer_json(capsys, "controle-ajouts", "--config",
                                str(_config(tmp_path)), "--registre", str(fichier))  # fmt: skip
    assert rapport["manques"] == []
    assert code == 0


def test_une_regle_vide_rend_2(tmp_path, capsys):
    fichier = registre(tmp_path / "r.md", [entree()])
    code = lancer("controle-ajouts", "--config", str(_config(tmp_path, regle=[])),
                  "--registre", str(fichier))  # fmt: skip
    assert code == 2
    assert "extensions.armurerie.regle" in capsys.readouterr().err


def test_l_audit_en_texte_dit_les_ajouts_traces_et_les_retraits(tmp_path, capsys):
    hermes = arbre_simple(tmp_path)
    config = empire_yaml(tmp_path, hermes)
    declaration = str(modeles(tmp_path))
    assert recenser(config, tmp_path / "avant", "--modeles", declaration) == 0
    skill(hermes / "profiles" / "juriste", "juriste", "nouvelle", "nouvelle")
    (hermes / "scripts" / "pulse.py").unlink()
    assert recenser(config, tmp_path / "apres", "--modeles", declaration) == 0
    fichier = registre(tmp_path / "r.md", [entree()])
    capsys.readouterr()
    code = lancer("audit", "--config", str(config),
                  "--avant", str(tmp_path / "avant" / "catalogue.json"),
                  "--apres", str(tmp_path / "apres" / "catalogue.json"),
                  "--registre", str(fichier))  # fmt: skip
    lignes = capsys.readouterr().out.splitlines()
    assert code == 0
    assert "ajout tracé : skill:juriste:nouvelle" in lignes
    assert "retrait : script:default:pulse.py" in lignes


def test_un_catalogue_illisible_rend_2(tmp_path):
    fichier = registre(tmp_path / "r.md", [entree()])
    faux = ecrire(tmp_path / "faux.json", "{pas du json")
    code = lancer("audit", "--config", str(_config(tmp_path)), "--avant", str(faux),
                  "--apres", str(faux), "--registre", str(fichier))  # fmt: skip
    assert code == 2
