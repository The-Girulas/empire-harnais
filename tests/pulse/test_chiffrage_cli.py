"""J3, C4-11 : la commande `empire pulse chiffrer`, de bout en bout (R50).

Spécification : `[source privée]` du dépôt de la campagne. La commande vit dans
`pulse/cli.py` et s'enregistre par le `register` du module : `cli.py` ne change pas.

Chaque test bâtit un arbre Hermes synthétique sous `tmp_path` (routines `cron/jobs.json` et
`state.db` par profil, à la forme de Hermes v0.22.5) et un empire.yaml qui ne recense que
`cron_hermes`. Aucun test ne lit une base de production ni ne lance hermes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from empire_harnais.cli import main

from . import montage_chiffrage as m

DEPUIS = "2026-11-21T00:00:00+00:00"
JUSQU_A = "2026-11-22T00:00:00+00:00"


def job(
    rid: str,
    *,
    interval: int | None = None,
    expr: str | None = None,
    script: str | None = None,
) -> dict[str, Any]:
    """Une routine de `jobs.json`, aux champs que lit Pulse (cron/jobs.py:1868-1905)."""
    if interval is not None:
        schedule = {
            "kind": "interval",
            "minutes": interval,
            "display": f"every {interval}m",
        }
    else:
        schedule = {"kind": "cron", "expr": expr, "display": expr}
    return {
        "id": rid,
        "name": f"routine {rid}",
        "schedule": schedule,
        "schedule_display": schedule["display"],
        "enabled": True,
        "state": "scheduled",
        "paused_at": None,
        "no_agent": False,
        "script": script,
        "monitor_script": None,
        "monitor_url": None,
        "model": None,
        "skills": [],
        "deliver": "local",
        "workdir": None,
    }


def arbre(tmp_path: Path, profils: dict[str, dict[str, Any]]) -> Path:
    """Un arbre Hermes : la racine est `default`, les autres sous `profiles/<nom>`."""
    racine = tmp_path / "hermes"
    for nom, x in profils.items():
        dossier = racine if nom == "default" else racine / "profiles" / nom
        (dossier / "cron").mkdir(parents=True, exist_ok=True)
        (dossier / "config.yaml").write_text(
            f"model:\n  default: {m.GLM}\n", encoding="utf-8"
        )
        (dossier / "cron" / "jobs.json").write_text(
            json.dumps({"jobs": x.get("jobs", [])}), encoding="utf-8"
        )
        if x.get("base", True):
            m.base_state(
                dossier / "state.db", x.get("sessions", ()), x.get("admissions", ())
            )
    return racine


def choisir(sessions: tuple, ids: set[str]) -> tuple:
    return tuple(s for s in sessions if s[0] in ids)


def arbre_journee(tmp_path: Path) -> Path:
    """default : la veille et le double ; poste : la relève à garde et la muette ; juriste :
    aucune base."""
    defaut = {m.S_V1, m.S_V2, m.S_V3, m.S_V4, m.S_D1, m.S_D2}
    return arbre(
        tmp_path,
        {
            "default": {
                "jobs": [job(m.VEILLE, interval=360), job(m.DOUBLE, expr="0 9 * * *")],
                "sessions": choisir(m.SESSIONS_DEFAULT, defaut),
                "admissions": tuple(a for a in m.ADMISSIONS_DEFAULT if a[2] in defaut),
            },
            "poste": {
                "jobs": [
                    job(m.RELEVE, interval=30, script="detecter_mails.py"),
                    job(m.MUETTE, interval=60),
                ],
                "sessions": m.SESSIONS_POSTE,
            },
            "juriste": {"jobs": [], "base": False},
        },
    )


def arbre_double(tmp_path: Path) -> Path:
    """default seul, avec la seule routine en double."""
    double = {m.S_D1, m.S_D2}
    return arbre(
        tmp_path,
        {
            "default": {
                "jobs": [job(m.DOUBLE, expr="0 9 * * *")],
                "sessions": choisir(m.SESSIONS_DEFAULT, double),
                "admissions": tuple(a for a in m.ADMISSIONS_DEFAULT if a[2] in double),
            }
        },
    )


def config(tmp_path: Path, hermes: Path, **pulse: Any) -> Path:
    (tmp_path / "Empire").mkdir(exist_ok=True)
    reglages = {
        "chemins": {
            "hermes": str(hermes),
            "empire": str(tmp_path / "Empire"),
            "services_demarrage": [str(tmp_path / "LaunchAgents")],
        },
        "pulse": {
            "sources": ["cron_hermes"],
            "hermes_code": str(tmp_path / "hermes-agent"),
            "launchd": {"domaine_systeme": [str(tmp_path / "LaunchDaemons")]},
            **pulse,
        },
    }
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(reglages, allow_unicode=True), encoding="utf-8")
    return fichier


def lancer(capsys, *argv: str) -> tuple[int, str, str]:
    """`empire …` ; une sortie d'argparse (commande inconnue) rend son code, sans lever."""
    try:
        code = main(list(argv))
    except SystemExit as sortie:
        code = sortie.code if isinstance(sortie.code, int) else 2
    lu = capsys.readouterr()
    return code, lu.out, lu.err


def chiffrer(capsys, tmp_path: Path, cfg: Path, *extra: str) -> tuple[int, str, str]:
    return lancer(
        capsys,
        "pulse",
        "chiffrer",
        "--config",
        str(cfg),
        "--prix",
        str(m.table_prix(tmp_path)),
        *extra,
    )


def signaux(rapport: dict[str, Any]) -> set[tuple]:
    return {
        (s["type"], s["raison"], s["declencheur"], tuple(s["sessions"]))
        for s in rapport["signaux"]
    }


SIGNAUX_JOURNEE = {
    ("double", "ecart", m.ident("default", m.DOUBLE), (m.S_D1, m.S_D2)),
    ("muet", "sans_sortie", m.ident("poste", m.RELEVE), (m.S_R1,)),
    ("muet", "sans_tir", m.ident("poste", m.MUETTE), ()),
}


def empreintes(dossier: Path) -> dict[str, str]:
    return {
        str(p.relative_to(dossier)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(dossier.rglob("*"))
        if p.is_file()
    }


def test_c4_11_la_journee_recensee_a_l_instant(tmp_path, capsys):
    """C4-11 : sans `--catalogue`, le catalogue est recensé à l'instant ; les bases sont les
    `state.db` des profils ; trois signaux : code 1 ; le rapport en JSON."""
    cfg = config(tmp_path, arbre_journee(tmp_path))
    code, out, err = chiffrer(
        capsys, tmp_path, cfg, "--depuis", DEPUIS, "--jusqu-a", JUSQU_A, "--json"
    )
    assert code == 1, out + err
    rapport = json.loads(out)
    assert signaux(rapport) == SIGNAUX_JOURNEE
    assert rapport["bases_absentes"] == ["juriste"]
    assert rapport["depuis"] == DEPUIS and rapport["jusqu_a"] == JUSQU_A
    veille = {d["id"]: d for d in rapport["declencheurs"]}[m.ident("default", m.VEILLE)]
    assert veille["tirs"] == 4
    assert veille["cout_usd"] == pytest.approx(4 * m.COUT_VEILLE_UN, abs=1e-9)


def test_c4_11_le_catalogue_donne_et_la_sortie(tmp_path, capsys):
    """C4-11 : `--catalogue` est lu (la muette retirée n'est plus signalée) ; `--sortie` écrit
    `chiffrage.json`, le même JSON, et `chiffrage.md`, qui nomme chaque déclencheur signalé ;
    rien d'autre n'y est écrit."""
    cfg = config(tmp_path, arbre_journee(tmp_path))
    code, out, err = lancer(
        capsys,
        "pulse", "recenser", "--config", str(cfg), "--sortie", str(tmp_path / "recense"),
    )  # fmt: skip
    assert code == 0, out + err
    fichier = tmp_path / "recense" / "catalogue.json"
    catalogue = json.loads(fichier.read_text(encoding="utf-8"))
    catalogue["declencheurs"] = [
        d for d in catalogue["declencheurs"] if d["id"] != m.ident("poste", m.MUETTE)
    ]
    fichier.write_text(json.dumps(catalogue), encoding="utf-8")
    sortie = tmp_path / "chiffrage"
    code, out, err = chiffrer(
        capsys, tmp_path, cfg,
        "--depuis", DEPUIS, "--jusqu-a", JUSQU_A,
        "--catalogue", str(fichier), "--sortie", str(sortie), "--json",
    )  # fmt: skip
    assert code == 1, out + err
    rapport = json.loads(out)
    attendus = {s for s in SIGNAUX_JOURNEE if s[2] != m.ident("poste", m.MUETTE)}
    assert signaux(rapport) == attendus
    assert sorted(p.name for p in sortie.iterdir()) == [
        "chiffrage.json",
        "chiffrage.md",
    ]
    assert (
        json.loads((sortie / "chiffrage.json").read_text(encoding="utf-8")) == rapport
    )
    md = (sortie / "chiffrage.md").read_text(encoding="utf-8")
    for _, _, declencheur, _ in attendus:
        assert declencheur in md, declencheur


def test_c4_11_le_seuil_du_double_vient_des_reglages(tmp_path, capsys):
    """C4-11 : le seuil est `pulse.hermes_defauts.intervalle_ticker_s` : 60 par défaut, deux
    tirs à 7 s font un double (code 1) ; 5 dans empire.yaml, aucun signal (code 0)."""
    hermes = arbre_double(tmp_path)
    code, out, err = chiffrer(
        capsys, tmp_path, config(tmp_path, hermes),
        "--depuis", DEPUIS, "--jusqu-a", JUSQU_A, "--json",
    )  # fmt: skip
    assert code == 1, out + err
    assert signaux(json.loads(out)) == {
        ("double", "ecart", m.ident("default", m.DOUBLE), (m.S_D1, m.S_D2))
    }
    cfg = config(tmp_path, hermes, hermes_defauts={"intervalle_ticker_s": 5})
    code, out, err = chiffrer(
        capsys, tmp_path, cfg, "--depuis", DEPUIS, "--jusqu-a", JUSQU_A, "--json"
    )
    assert code == 0, out + err
    assert json.loads(out)["signaux"] == []


def test_c4_11_sans_json_une_ligne_par_signal_puis_un_resume(tmp_path, capsys):
    """C4-11 : une ligne par signal, qui nomme son type, sa raison et son déclencheur ; puis une
    ligne de résumé."""
    cfg = config(tmp_path, arbre_journee(tmp_path))
    code, out, err = chiffrer(
        capsys, tmp_path, cfg, "--depuis", DEPUIS, "--jusqu-a", JUSQU_A
    )
    assert code == 1, out + err
    lignes = [ligne for ligne in out.splitlines() if ligne.strip()]
    for genre, raison, declencheur, _ in SIGNAUX_JOURNEE:
        assert any(
            declencheur in ligne and genre in ligne and raison in ligne
            for ligne in lignes
        ), (genre, raison, declencheur)
    assert len(lignes) >= len(SIGNAUX_JOURNEE) + 1
    assert not any(d in lignes[-1] for _, _, d, _ in SIGNAUX_JOURNEE)


@pytest.mark.parametrize(
    "cas",
    ["date_sans_fuseau", "bornes_egales", "catalogue_introuvable", "table_illisible"],
)
def test_c4_11_une_erreur_d_usage_rend_2_avec_un_message(tmp_path, capsys, cas):
    """C4-11 : date sans fuseau, bornes égales, catalogue introuvable, table illisible : code 2,
    et un message. D'abord, la commande existe : un code 2 d'argparse pour une action inconnue
    ne compte pas."""
    code, out, err = lancer(capsys, "pulse", "chiffrer", "--help")
    assert code == 0, out + err
    cfg = config(tmp_path, arbre_journee(tmp_path))
    depuis, jusqu_a, extra = DEPUIS, JUSQU_A, []
    if cas == "date_sans_fuseau":
        depuis = "2026-11-21T00:00:00"
    elif cas == "bornes_egales":
        jusqu_a = DEPUIS
    elif cas == "catalogue_introuvable":
        extra = ["--catalogue", str(tmp_path / "absent" / "catalogue.json")]
    prix = m.table_prix(tmp_path)
    if cas == "table_illisible":
        prix.write_text("prix: [ceci n'est pas une table\n", encoding="utf-8")
    code, out, err = lancer(
        capsys,
        "pulse", "chiffrer", "--config", str(cfg), "--prix", str(prix),
        "--depuis", depuis, "--jusqu-a", jusqu_a, *extra,
    )  # fmt: skip
    assert code == 2, out + err
    assert (out + err).strip()


def test_c4_11_rien_n_est_ecrit_hors_de_la_sortie(tmp_path, capsys):
    """C4-11, C4-9 : l'arbre Hermes garde chaque fichier et son empreinte ; la base absente de
    juriste n'est pas créée."""
    hermes = arbre_journee(tmp_path)
    cfg = config(tmp_path, hermes)
    avant = empreintes(hermes)
    code, out, err = chiffrer(
        capsys, tmp_path, cfg, "--depuis", DEPUIS, "--jusqu-a", JUSQU_A, "--json"
    )
    assert code == 1, out + err
    assert empreintes(hermes) == avant
    assert not (hermes / "profiles" / "juriste" / "state.db").exists()
    assert m.CONTENU not in out
