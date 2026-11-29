"""C7-10 à C7-13 · Chaque échange direct entre généraux laisse sa trace (R76).

Tests d'acceptation de l'auteur neuf, écrits avant le code (`[source privée]`).
Un échange est une ligne `message_agent` du flux ; sa trace, un commentaire de la carte par le
même profil (`task_comments`), ou une entrée d'un registre. « Aucun ordre » reste au Contrôleur.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from .test_c7_montage import (
    base_kanban,
    ecrire_config,
    ecrire_flux,
    ecrire_registre,
    empreinte,
    iso,
    lancer_json,
    lancer_texte,
    ligne_flux,
    surveiller,
)

CORPS_T1 = "Message transmis au juriste : le dossier Martin, BODY-T1"


def _scenario(tmp_path: Path) -> dict[str, Path | dict]:
    """Trois échanges partis : poste (carte t_1, tracé au Tableau), chasseur (carte t_2, sans
    trace : le commentaire est d'un autre auteur, ou d'une autre carte), juriste (sans carte,
    tracé au registre). Un message bloqué, d'autres outils, deux lignes illisibles."""
    flux = ecrire_flux(
        tmp_path / "flux" / "2026-11-20.jsonl",
        [
            ligne_flux(0, "poste", carte="t_1"),
            ligne_flux(5, "poste", statut="bloque", carte="t_1"),
            ligne_flux(10, "poste", outil="read_file", carte="t_1"),
            ligne_flux(
                20,
                "poste",
                type_="irreversible",
                statut="permis_go",
                source="irreversible",
                carte="t_1",
            ),  # fmt: skip
            ligne_flux(60, "chasseur", carte="t_2"),
            ligne_flux(120, "juriste"),
            "pas du json",
            ligne_flux(None, "poste", carte="t_1"),
        ],
    )
    kanban = tmp_path / "hermes" / "kanban.db"
    ids = base_kanban(
        kanban,
        [
            ("t_1", "poste", CORPS_T1, 300),
            ("t_2", "juriste", "réponse du juriste", 60),
            ("t_9", "chasseur", "commentaire d'une autre carte", 60),
        ],
    )
    registre = ecrire_registre(
        tmp_path / "registres" / "echanges.md",
        [
            {"id": "E-1", "profil": "juriste", "ts": iso(200)},
            {"id": "E-2", "profil": "poste", "ts": iso(3600 * 5)},
        ],
    )
    return {"flux": flux, "kanban": kanban, "registre": registre, "ids": ids}


def _echanges(capsys, cfg: Path, s: dict, *extra: str):
    return lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(s["flux"]),
        "--kanban", str(s["kanban"]), "--registre", str(s["registre"]), *extra,
    )  # fmt: skip


def _par_profil(rapport: dict) -> dict[str, dict]:
    return {e["profil"]: e for e in rapport["echanges"]}


def test_c7_10_ce_qui_est_un_echange(tmp_path, capsys):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)

    _, rapport = _echanges(capsys, cfg, s)

    assert [e["profil"] for e in rapport["echanges"]] == [
        "poste",
        "chasseur",
        "juriste",
    ]
    assert [e["ts"] for e in rapport["echanges"]] == [iso(0), iso(60), iso(120)]
    assert _par_profil(rapport)["juriste"]["carte"] is None
    assert _par_profil(rapport)["poste"]["carte"] == "t_1"
    (bloque,) = rapport["non_partis"]
    assert (bloque["profil"], bloque["carte"], bloque["statut"]) == (
        "poste",
        "t_1",
        "bloque",
    )
    assert bloque["ts"] == iso(5)
    assert rapport["illisibles"] == 2


def test_c7_11_la_trace_au_tableau(tmp_path, capsys):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)

    _, rapport = _echanges(capsys, cfg, s)

    poste = _par_profil(rapport)["poste"]
    assert poste["trace"] is True
    assert poste["traces"] == [
        {"type": "tableau", "base": str(s["kanban"]), "carte": "t_1",
         "commentaire": s["ids"][CORPS_T1]}
    ]  # fmt: skip
    chasseur = _par_profil(rapport)["chasseur"]
    assert chasseur["traces"] == []
    assert chasseur["trace"] is False


def test_c7_11_deux_valeurs_du_delai(tmp_path, capsys):
    """Le commentaire de t_1 vient 300 s après le message ; un autre, 300 s avant le sien."""
    flux = ecrire_flux(
        tmp_path / "flux" / "court.jsonl",
        [ligne_flux(0, "poste", carte="t_1"), ligne_flux(1000, "poste", carte="t_3")],
    )
    kanban = tmp_path / "hermes" / "kanban-court.db"
    base_kanban(
        kanban, [("t_1", "poste", "après", 300), ("t_3", "poste", "avant", 700)]
    )
    cfg = ecrire_config(tmp_path)

    def lancer_avec(delai: str):
        return lancer_json(
            capsys, "echanges", "--config", str(cfg), "--flux", str(flux),
            "--kanban", str(kanban), "--delai-s", delai,
        )  # fmt: skip

    code_large, large = lancer_avec("600")
    code_serre, serre = lancer_avec("120")

    assert large["delai_s"] == 600
    assert [e["trace"] for e in large["echanges"]] == [True, True]
    assert code_large == 0
    assert serre["delai_s"] == 120
    assert [e["trace"] for e in serre["echanges"]] == [False, False]
    assert serre["sans_trace"] == 2
    assert code_serre == 1


def test_c7_11_le_delai_par_defaut(tmp_path, capsys):
    flux = ecrire_flux(
        tmp_path / "flux" / "defaut.jsonl",
        [ligne_flux(0, "poste", carte="t_1"), ligne_flux(0, "chasseur", carte="t_2")],
    )
    kanban = tmp_path / "hermes" / "kanban.db"
    base_kanban(kanban, [("t_1", "poste", "dans le délai", 800),
                         ("t_2", "chasseur", "hors du délai", 1000)])  # fmt: skip
    cfg = ecrire_config(tmp_path)

    _, rapport = lancer_json(
        capsys,
        "echanges",
        "--config",
        str(cfg),
        "--flux",
        str(flux),
        "--kanban",
        str(kanban),
    )

    assert rapport["delai_s"] == 900
    assert _par_profil(rapport)["poste"]["trace"] is True
    assert _par_profil(rapport)["chasseur"]["trace"] is False


def test_c7_12_la_trace_au_registre(tmp_path, capsys):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)

    _, rapport = _echanges(capsys, cfg, s)

    juriste = _par_profil(rapport)["juriste"]
    assert juriste["traces"] == [
        {"type": "registre", "registre": str(s["registre"]), "entree": "E-1"}
    ]
    assert juriste["trace"] is True
    # L'entrée E-2 est de la Poste, mais cinq heures plus tard : elle ne trace rien.
    assert [t["type"] for t in _par_profil(rapport)["poste"]["traces"]] == ["tableau"]


def test_c7_13_les_codes(tmp_path, capsys):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)
    tous_traces = ecrire_flux(
        tmp_path / "flux" / "traces.jsonl",
        [ligne_flux(0, "poste", carte="t_1"), ligne_flux(120, "juriste")],
    )
    aucun = ecrire_flux(
        tmp_path / "flux" / "aucun.jsonl", [ligne_flux(0, "poste", outil="read_file")]
    )

    code, rapport = _echanges(capsys, cfg, s)
    code_tous, rapport_tous = lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(tous_traces),
        "--kanban", str(s["kanban"]), "--registre", str(s["registre"]),
    )  # fmt: skip
    code_aucun, rapport_aucun = lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(aucun)
    )

    assert rapport["sans_trace"] == 1
    assert code == 1
    assert rapport_tous["sans_trace"] == 0
    assert code_tous == 0
    assert rapport_aucun["echanges"] == []
    assert code_aucun == 0


@pytest.mark.parametrize("option", ["--flux", "--kanban", "--registre"])
def test_c7_13_un_fichier_introuvable_rend_2(tmp_path, capsys, option):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)
    absent = tmp_path / "absent" / "fichier"
    args = {"--flux": str(s["flux"]), "--kanban": str(s["kanban"]),
            "--registre": str(s["registre"])}  # fmt: skip
    args[option] = str(absent)
    argv = [x for cle, valeur in args.items() for x in (cle, valeur)]

    code, _, erreur = lancer_texte(capsys, "echanges", "--config", str(cfg), *argv)

    assert code == 2
    assert str(absent) in erreur
    assert not absent.exists()


def test_c7_21_la_base_est_lue_sans_le_corps(tmp_path, capsys, monkeypatch):
    s = _scenario(tmp_path)
    cfg = ecrire_config(tmp_path)
    avant = empreinte(s["kanban"])
    lectures = surveiller(monkeypatch)

    capsys.readouterr()
    code, rapport = _echanges(capsys, cfg, s)
    code_texte, sortie, erreur = lancer_texte(
        capsys, "echanges", "--config", str(cfg), "--flux", str(s["flux"]),
        "--kanban", str(s["kanban"]),
    )  # fmt: skip

    assert lectures.refus == []
    assert ("task_comments", "body") not in lectures.vues
    assert lectures.vues, (
        "aucune colonne lue : la base n'a pas été ouverte par sqlite3.connect"
    )
    assert empreinte(s["kanban"]) == avant
    assert "BODY-T1" not in sortie + erreur
    assert "BODY-T1" not in str(rapport)
    assert (code, code_texte) == (1, 1)
