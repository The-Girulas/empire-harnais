"""M3-2 · (a) Les verdicts des cartes du banc : `empire cartes verdicts-banc`.

`verdicts-banc --db <copie> --version <dossier de doctrine> --sortie <fichier>` lit les cartes
`status = 'done'` dont `idempotency_key` vaut `<cas>:<empreinte>`, l'empreinte étant
`banc.cas.empreinte_dossier(<version>)`, calculée ici par la même fonction, au moment du test.
Le verdict est le premier objet JSON qui porte `statut` : `metadata` de la dernière exécution
`completed`, puis `tasks.result`, puis `summary` de cette exécution (arbitrage AB7). Sa valeur
vient de `controle.verdict.lot_du_verdict`. La sortie : un objet JSON, un cas vers `accepte` ou
`refuse`, clés triées, en 0600. La sortie standard : des comptes, le chemin et son SHA-256.
Source : `[source privée]`, M3-2 ; `arbitrages.md`, AB7.
"""

from __future__ import annotations

import json
import os
import secrets
import stat
from pathlib import Path

from .aides import (
    COMPTES,
    T0,
    ajouter_carte,
    constat,
    creer_base,
    ecrire_config,
    execution,
    formes_du_chemin,
    lancer,
    phrase_temoin,
    sha256,
    verdict,
)


def _versions(racine: Path) -> tuple[Path, Path]:
    """Deux versions de doctrine : celle jugée, et une autre."""
    jugee = racine / "doctrine" / "v2"
    autre = racine / "doctrine" / "v1"
    for dossier, texte in ((jugee, "la doctrine v2\n"), (autre, "la doctrine v1\n")):
        (dossier / "skills").mkdir(parents=True)
        (dossier / "SOUL.md").write_text(texte, encoding="utf-8")
        (dossier / "skills" / "grille.md").write_text("la grille\n", encoding="utf-8")
    return jugee, autre


def _empreinte(dossier: Path) -> str:
    from empire_harnais.banc.cas import empreinte_dossier

    return empreinte_dossier(dossier)


def _cas(nom: str) -> str:
    """Un identifiant de cas témoin : des lettres hors de l'hexadécimal, pour qu'aucune
    empreinte ne le contienne par hasard."""
    return f"castemoin{nom}{secrets.token_hex(4)}"


def _monter(racine: Path) -> dict:
    """La base de M3-2 : une carte par source de verdict, une `humain_requis`, une illisible
    (sévérité P5), une d'une autre version, une ouverte."""
    jugee, autre = _versions(racine)
    emp, emp_autre = _empreinte(jugee), _empreinte(autre)
    cas = {
        n: _cas(n)
        for n in ("meta", "result", "summary", "humain", "p5", "autre", "ouvert")
    }
    temoin_summary, temoin_result = phrase_temoin(), phrase_temoin()
    base = creer_base(racine / "copies" / "banc-b1.db")
    ajouter_carte(
        base,
        "t_meta",
        cle=f"{cas['meta']}:{emp}",
        executions=[execution(metadata=verdict("passe"), summary=temoin_summary)],
    )
    ajouter_carte(
        base,
        "t_result",
        cle=f"{cas['result']}:{emp}",
        resultat=json.dumps(
            verdict("ecarts", [constat("P1", temoin_result)]), ensure_ascii=False
        ),
        executions=[execution()],
    )
    ajouter_carte(
        base,
        "t_summary",
        cle=f"{cas['summary']}:{emp}",
        executions=[execution(summary=json.dumps(verdict("passe")))],
    )
    ajouter_carte(
        base,
        "t_humain",
        cle=f"{cas['humain']}:{emp}",
        executions=[execution(metadata=verdict("humain_requis"))],
    )
    ajouter_carte(
        base,
        "t_p5",
        cle=f"{cas['p5']}:{emp}",
        executions=[execution(metadata=verdict("ecarts", [constat("P5")]))],
    )
    ajouter_carte(
        base,
        "t_autre",
        cle=f"{cas['autre']}:{emp_autre}",
        executions=[execution(metadata=verdict("passe"))],
    )
    ajouter_carte(
        base,
        "t_ouvert",
        statut="running",
        cle=f"{cas['ouvert']}:{emp}",
        executions=[execution(outcome=None, statut="running", fin=None)],
    )
    return {
        "base": base,
        "version": jugee,
        "cas": cas,
        "temoins": (temoin_summary, temoin_result),
        "attendu": {
            cas["meta"]: "accepte",
            cas["result"]: "refuse",
            cas["summary"]: "accepte",
        },
    }


def _lancer(capsys, racine: Path, montage: dict, sortie: Path):
    cfg = ecrire_config(racine)
    return lancer(
        capsys, "verdicts-banc", "--db", montage["base"], "--version", montage["version"],
        "--sortie", sortie, "--config", cfg,
    )  # fmt: skip


def test_m3_2_le_fichier_porte_exactement_les_trois_verdicts(tmp_path, capsys):
    """M3-2 : le fichier porte exactement les trois verdicts attendus (`metadata`, `result`,
    `summary`) ; `humain_requis`, l'illisible, l'autre version et l'ouverte en sont absents."""
    montage = _monter(tmp_path)
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    resultat = _lancer(capsys, tmp_path, montage, sortie)
    assert resultat.code == 0, resultat.texte
    donnees = json.loads(sortie.read_text(encoding="utf-8"))
    assert donnees == montage["attendu"]
    assert all(
        isinstance(k, str) and v in ("accepte", "refuse") for k, v in donnees.items()
    )


def test_m3_2_la_sortie_a_ses_cles_triees_en_0600(tmp_path, capsys):
    """M3-2 : la sortie est un objet JSON, clés triées, en 0600."""
    montage = _monter(tmp_path)
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    assert _lancer(capsys, tmp_path, montage, sortie).code == 0
    donnees = json.loads(sortie.read_text(encoding="utf-8"))
    assert list(donnees) == sorted(donnees)
    assert stat.S_IMODE(os.stat(sortie).st_mode) == 0o600


def test_m3_2_la_sortie_standard_ne_porte_que_des_comptes(tmp_path, capsys):
    """M3-2 : la sortie standard ne porte que des comptes (`lues`, `verdicts`, `sans_verdict`,
    `illisibles`, `autres_versions`, `ouvertes`), le chemin de la sortie et son SHA-256 ;
    jamais un identifiant de cas, jamais un texte de carte."""
    montage = _monter(tmp_path)
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    resultat = _lancer(capsys, tmp_path, montage, sortie)
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert isinstance(rendu, dict)
    for compte in COMPTES:
        assert isinstance(rendu.get(compte), int) and not isinstance(
            rendu[compte], bool
        ), compte
    assert rendu["verdicts"] == 3
    assert rendu["sans_verdict"] == 1
    assert rendu["illisibles"] == 1
    assert rendu["autres_versions"] == 1
    assert rendu["ouvertes"] == 1
    empreinte = sha256(sortie)
    chemins = formes_du_chemin(sortie)
    autres = [v for k, v in rendu.items() if k not in COMPTES]
    assert empreinte in autres
    assert any(v in chemins for v in autres)
    assert all(v == empreinte or v in chemins for v in autres), autres
    for ident in montage["cas"].values():
        assert ident not in resultat.out, "un identifiant de cas est sorti"
    for temoin in montage["temoins"]:
        assert temoin not in resultat.out, "un texte de carte est sorti"


def test_m3_2_un_doublon_rend_1_sans_fichier(tmp_path, capsys):
    """M3-2 : deux cartes closes du même cas et de la même version : code 1, rien d'écrit."""
    jugee, _ = _versions(tmp_path)
    emp = _empreinte(jugee)
    cas = _cas("double")
    base = creer_base(tmp_path / "copies" / "banc-b1.db")
    for ident, statut in (("t_un", "passe"), ("t_deux", "ecarts")):
        constats = [constat("P1")] if statut == "ecarts" else []
        ajouter_carte(
            base,
            ident,
            cle=f"{cas}:{emp}",
            executions=[execution(metadata=verdict(statut, constats))],
        )
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    resultat = _lancer(capsys, tmp_path, {"base": base, "version": jugee}, sortie)
    assert resultat.code == 1, resultat.texte
    assert not sortie.exists()
    assert cas not in resultat.out


def test_m3_2_un_fichier_existant_d_autres_octets_est_refuse(tmp_path, capsys):
    """M3-2 : la sortie va à un chemin neuf ; un fichier existant d'autres octets est refusé,
    et reste tel quel."""
    montage = _monter(tmp_path)
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    sortie.write_text('{"autre": "contenu"}\n', encoding="utf-8")
    avant = sha256(sortie)
    resultat = _lancer(capsys, tmp_path, montage, sortie)
    assert resultat.code != 0, resultat.texte
    assert sha256(sortie) == avant


def test_m3_2_l_ordre_de_recherche_du_verdict(tmp_path, capsys):
    """M3-2 et AB7 : `metadata` de la dernière exécution `completed` d'abord, puis
    `tasks.result`, puis `summary` de cette exécution."""
    jugee, _ = _versions(tmp_path)
    emp = _empreinte(jugee)
    cas = {n: _cas(n) for n in ("x", "y", "z")}
    ecarts = json.dumps(verdict("ecarts", [constat("P1")]))
    base = creer_base(tmp_path / "copies" / "banc-b1.db")
    ajouter_carte(
        base,
        "t_x",
        cle=f"{cas['x']}:{emp}",
        resultat=ecarts,
        executions=[execution(metadata=verdict("passe"), summary=ecarts)],
    )
    ajouter_carte(
        base,
        "t_y",
        cle=f"{cas['y']}:{emp}",
        resultat=ecarts,
        executions=[execution(summary=json.dumps(verdict("passe")))],
    )
    ajouter_carte(
        base,
        "t_z",
        cle=f"{cas['z']}:{emp}",
        executions=[
            execution(
                metadata=verdict("ecarts", [constat("P1")]), debut=T0, fin=T0 + 10
            ),
            execution(metadata=verdict("passe"), debut=T0 + 20, fin=T0 + 30),
        ],
    )
    sortie = tmp_path / "sorties" / "verdicts.json"
    sortie.parent.mkdir()
    resultat = _lancer(capsys, tmp_path, {"base": base, "version": jugee}, sortie)
    assert resultat.code == 0, resultat.texte
    assert json.loads(sortie.read_text(encoding="utf-8")) == {
        cas["x"]: "accepte",
        cas["y"]: "refuse",
        cas["z"]: "accepte",
    }
