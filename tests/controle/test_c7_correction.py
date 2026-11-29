"""La correction de C7 : C7-21 (la base du Tableau lue sur une copie) et C7-15 (un gros fichier).

Tests de l'auteur neuf de la correction, écrits avant elle. Le soldat ne les récrit pas. Ils
sont tirés des preuves exécutables du Contrôleur de C7
(`[source privée]`, clé `bloquants`).

C7-21. Une base en WAL ouverte en `mode=ro` fait naître `kanban.db-shm` et `kanban.db-wal`
sous `chemins.hermes`, et change les octets de `kanban.db-shm` d'une base vivante. La parade
retenue par le pilote : copier `kanban.db`, et ses fichiers `-wal` et `-shm` s'ils existent,
dans un dossier temporaire hors de `chemins.hermes`, lire la copie, puis l'effacer. Aucun
fichier ne naît ni ne change sous `chemins.hermes`. Le dossier temporaire est celui de
`tempfile`, posé ici sous `tmp_path`.

C7-15. Un fichier de plus de `pulse.appels.TAILLE_MAX` octets (2 000 000) n'est jamais compté
lu sans avoir été lu. Deux parades admises : le lire par morceaux (son adresse est trouvée), ou
le signaler comme non lu, hors de `fichiers_lus`, avec un code non nul.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from empire_harnais.pulse import appels

from .test_c7_montage import (
    PY_PROPRE,
    base_kanban,
    ecrire_config,
    ecrire_flux,
    epoch,
    instantane,
    lancer_json,
    lancer_texte,
    ligne_flux,
    par_chemin,
    script,
    voies,
)

_CONNECT = sqlite3.connect  # le vrai, gardé avant toute surveillance


# ---------------------------------------------------------------- C7-21, les montages


def _temporaire(tmp_path: Path, monkeypatch: Any) -> Path:
    """Le dossier temporaire de `tempfile`, vide, sous `tmp_path` et hors de `hermes`."""
    dossier = tmp_path / "temporaire"
    dossier.mkdir()
    monkeypatch.setenv("TMPDIR", str(dossier))
    monkeypatch.setattr(tempfile, "tempdir", str(dossier))
    return dossier


def _base_wal(chemin: Path, commentaires: list[tuple[str, str, str, int]]) -> None:
    """La base réduite du Tableau, passée en WAL comme celle de Hermes
    (`hermes_cli/kanban_db.py:562-565`), puis fermée : seul `kanban.db` reste."""
    base_kanban(chemin, commentaires)
    con = _CONNECT(chemin)
    try:
        assert con.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    finally:
        con.close()


def _ecrivain_vivant(chemin: Path, carte: str, auteur: str, secondes: int):
    """Un écrivain resté ouvert, comme Hermes en marche : le commentaire n'est que dans le
    WAL, jamais reporté dans `kanban.db` tant que l'écrivain vit."""
    con = _CONNECT(chemin)
    con.execute("PRAGMA wal_autocheckpoint=0")
    con.execute(
        "INSERT INTO task_comments (task_id, author, body, created_at)"
        " VALUES (?, ?, ?, ?)",
        (carte, auteur, "trace dans le WAL", epoch(secondes)),
    )
    con.commit()
    return con


def _echanges(capsys: Any, tmp_path: Path, hermes: Path, kanban: Path):
    flux = ecrire_flux(
        tmp_path / "flux" / "2026-11-20.jsonl", [ligne_flux(0, "poste", carte="t_1")]
    )
    cfg = ecrire_config(tmp_path, hermes)
    return lancer_json(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux), "--kanban", str(kanban),
    )  # fmt: skip


def _rien_sous_hermes(hermes: Path, avant: dict[str, str]) -> None:
    apres = instantane(hermes)
    nes = sorted(set(apres) - set(avant))
    changes = sorted(c for c in avant if apres.get(c) != avant[c])
    assert (nes, changes) == ([], []), (
        f"sous chemins.hermes, nés : {nes} ; changés ou partis : {changes}"
    )


# ---------------------------------------------------------------- C7-21, les tests


def test_c7_21_la_base_close_est_lue_sur_une_copie(tmp_path, capsys, monkeypatch):
    """La preuve du Contrôleur, `controleur-c7.json#bloquants/0` : une base en WAL, close."""
    hermes = tmp_path / "hermes"
    kanban = hermes / "kanban.db"
    _base_wal(kanban, [("t_1", "poste", "trace au Tableau", 300)])
    temporaire = _temporaire(tmp_path, monkeypatch)
    avant = instantane(hermes)
    assert sorted(avant) == ["kanban.db"]

    code, rapport = _echanges(capsys, tmp_path, hermes, kanban)

    _rien_sous_hermes(hermes, avant)
    assert sorted(p.name for p in temporaire.iterdir()) == [], (
        "la copie n'est pas effacée"
    )
    assert code == 0
    (echange,) = rapport["echanges"]
    assert [t["type"] for t in echange["traces"]] == ["tableau"]


def test_c7_21_la_base_vivante_est_lue_avec_son_wal(tmp_path, capsys, monkeypatch):
    """Hermes en marche : `-wal` et `-shm` existent, la trace n'est que dans le WAL. La copie
    les emporte : la trace est trouvée, et aucun octet ne change sous `chemins.hermes`."""
    hermes = tmp_path / "hermes"
    kanban = hermes / "kanban.db"
    _base_wal(kanban, [("t_9", "chasseur", "une autre carte", 60)])
    ecrivain = _ecrivain_vivant(kanban, "t_1", "poste", 300)
    try:
        temporaire = _temporaire(tmp_path, monkeypatch)
        avant = instantane(hermes)
        assert sorted(avant) == ["kanban.db", "kanban.db-shm", "kanban.db-wal"]
        assert (hermes / "kanban.db-wal").stat().st_size > 0

        code, rapport = _echanges(capsys, tmp_path, hermes, kanban)

        _rien_sous_hermes(hermes, avant)
        assert sorted(p.name for p in temporaire.iterdir()) == [], (
            "la copie n'est pas effacée"
        )
    finally:
        ecrivain.close()
    assert code == 0, "la trace du WAL n'est pas lue : la copie a perdu le WAL"
    (echange,) = rapport["echanges"]
    assert [t["type"] for t in echange["traces"]] == ["tableau"]


def test_c7_21_une_base_refusee_ne_laisse_rien(tmp_path, capsys, monkeypatch):
    """Une base en WAL sans `task_comments` : code 2, la base nommée ; ni fichier né sous
    `chemins.hermes`, ni copie restée dans le dossier temporaire."""
    hermes = tmp_path / "hermes"
    kanban = hermes / "kanban.db"
    kanban.parent.mkdir(parents=True)
    con = _CONNECT(kanban)
    try:
        con.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL)")
        con.commit()
        assert con.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    finally:
        con.close()
    temporaire = _temporaire(tmp_path, monkeypatch)
    avant = instantane(hermes)
    assert sorted(avant) == ["kanban.db"]
    flux = ecrire_flux(
        tmp_path / "flux" / "2026-11-20.jsonl", [ligne_flux(0, "poste", carte="t_1")]
    )
    cfg = ecrire_config(tmp_path, hermes)

    code, _, erreur = lancer_texte(
        capsys, "echanges", "--config", str(cfg), "--flux", str(flux), "--kanban", str(kanban),
    )  # fmt: skip

    _rien_sous_hermes(hermes, avant)
    assert sorted(p.name for p in temporaire.iterdir()) == [], (
        "la copie n'est pas effacée"
    )
    assert code == 2
    assert str(kanban) in erreur


# ---------------------------------------------------------------- C7-15, le gros fichier


def _gros(debut: str, ligne: str) -> str:
    """Un fichier de plus de `TAILLE_MAX` octets : `debut`, un commentaire de remplissage, puis
    la `ligne` qui écrit à un bot, après la borne (la preuve du Contrôleur)."""
    texte = debut + "# " + "x" * appels.TAILLE_MAX + "\n" + ligne + "\n"
    assert len(texte.encode("utf-8")) > appels.TAILLE_MAX
    return texte


POST_DISCORD = 'requests.post("https://discord.com/api/v10/channels/1/messages")'
CURL_TELEGRAM = 'curl -s "https://api.telegram.org/bot$JETON/sendMessage" -d "text=$1"'


def _lu_ou_signale(rapport: dict[str, Any], chemin: Path, voie: str, lus: int) -> None:
    """Compté lu, il a été lu : son adresse est trouvée, il est `direct`. Sinon, il est hors de
    `fichiers_lus` et le rapport le nomme."""
    compte = rapport["resume"]["fichiers_lus"]
    if compte == lus:
        fichier = par_chemin(rapport).get(str(chemin))
        assert fichier is not None, f"compté lu, absent du rapport : {chemin}"
        assert voie in voies(fichier["ecritures"])
        assert fichier["statut"] == "direct"
    else:
        assert compte == lus - 1, f"fichiers_lus : {compte}"
        assert str(chemin) in json.dumps(rapport, ensure_ascii=False), (
            f"ni lu ni signalé : {chemin}"
        )


def test_c7_15_un_gros_fichier_n_est_jamais_compte_lu_sans_etre_lu(tmp_path, capsys):
    """La preuve du Contrôleur, `controleur-c7.json#bloquants/1`, en `--json`."""
    hermes = tmp_path / "hermes"
    gros = script(
        hermes / "scripts" / "gros.py", _gros("import requests\n", POST_DISCORD)
    )
    cfg = ecrire_config(tmp_path, hermes)

    code, rapport = lancer_json(capsys, "scripts", "--config", str(cfg))

    assert code != 0, (
        "un fichier de plus de 2 000 000 octets, ni lu ni signalé : code 0"
    )
    _lu_ou_signale(rapport, gros, "api_discord", lus=1)


def test_c7_15_la_sortie_lisible_nomme_le_gros_fichier(tmp_path, capsys):
    """La même preuve, sans `--json`, telle que le Contrôleur l'a jouée."""
    hermes = tmp_path / "hermes"
    gros = script(
        hermes / "scripts" / "gros.py", _gros("import requests\n", POST_DISCORD)
    )
    cfg = ecrire_config(tmp_path, hermes)

    code, sortie, erreur = lancer_texte(capsys, "scripts", "--config", str(cfg))

    assert code != 0, (
        "un fichier de plus de 2 000 000 octets, ni lu ni signalé : code 0"
    )
    assert str(gros) in sortie + erreur


def test_c7_15_un_gros_fichier_d_une_racine(tmp_path, capsys):
    """Le défaut est ouvert pour `--racine` (le Contrôleur) : un gros script qui poste à
    Telegram, à côté d'un script propre."""
    hermes = tmp_path / "hermes"
    hermes.mkdir()
    racine = tmp_path / "depot"
    gros = script(racine / "envoi" / "alerte.sh", _gros("#!/bin/sh\n", CURL_TELEGRAM))
    script(racine / "propre.py", PY_PROPRE)
    cfg = ecrire_config(tmp_path, hermes)

    code, rapport = lancer_json(
        capsys, "scripts", "--config", str(cfg), "--racine", str(racine)
    )

    assert code != 0, (
        "un fichier de plus de 2 000 000 octets, ni lu ni signalé : code 0"
    )
    _lu_ou_signale(rapport, gros, "api_telegram", lus=2)
