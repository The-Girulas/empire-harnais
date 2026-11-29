"""J3, C4-3 à C4-10 : le chiffrage de Pulse, chaque déclenchement tracé et chiffré, le muet et le
double signalés (R50).

Spécification : `[source privée]` du dépôt de la campagne. L'interface :
`empire_harnais.pulse.chiffrage.chiffrer(catalogue, bases, *, depuis, jusqu_a, table=None,
intervalle_ticker_s=60)`, et la clé `planification` des entrées `cron_hermes` du catalogue.

Le scénario (`montage_chiffrage.py`) : une journée, le samedi 21/11/2026 en UTC ; deux bases
synthétiques (default, poste) et une absente (juriste) ; un catalogue réduit de onze
déclencheurs. Le module est importé dans chaque test : son absence fait échouer chaque test
pour sa propre cause.
"""

from __future__ import annotations

import importlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from empire_harnais.evaluateur import charger_table
from empire_harnais.pulse.recenser import recenser

from . import montage_chiffrage as m
from .conftest import reglages_pour


def chiffrer(*args, **kwargs):
    module = importlib.import_module("empire_harnais.pulse.chiffrage")
    return module.chiffrer(*args, **kwargs)


@pytest.fixture
def scenario(tmp_path):
    """Le rapport de la journée, et ce qui l'a produit."""
    bases = m.bases_scenario(tmp_path / "hermes")
    table = charger_table(m.table_prix(tmp_path))
    catalogue = m.catalogue_scenario()
    rapport = chiffrer(
        catalogue, bases, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A, table=table
    )
    return {"rapport": rapport, "bases": bases, "table": table, "catalogue": catalogue}


def lignes(rapport):
    return {d["id"]: d for d in rapport["declencheurs"]}


def signaux(rapport):
    return {
        (s["type"], s["raison"], s["declencheur"], tuple(s["sessions"]))
        for s in rapport["signaux"]
    }


def ids_des_sessions(entree):
    return [s["id"] for s in entree["sessions"]]


# ---------------------------------------------------------------- C4-4


def test_c4_4_la_planification_d_une_routine_au_catalogue(catalogue):
    """C4-4 : `planification` tirée de `schedule` : interval, cron ; le reste de l'entrée reste."""
    d = {x["id"]: x for x in catalogue["declencheurs"]}
    assert d["cron_hermes:default:3712ddc75394"]["planification"] == {
        "genre": "interval",
        "minutes": 10,
    }
    assert d["cron_hermes:default:5746af08dbf3"]["planification"] == {
        "genre": "cron",
        "expr": "15 8 * * *",
    }
    assert d["cron_hermes:juriste:199b0e83a208"]["planification"] == {
        "genre": "cron",
        "expr": "0 8 * * 1",
    }
    assert d["cron_hermes:default:3712ddc75394"]["etat"] == "actif"
    for x in catalogue["declencheurs"]:
        if x["categorie"] == "cron_hermes":
            assert "planification" in x, x["id"]


def test_c4_4_une_planification_once_ou_inconnue(machine, crontab):
    """C4-4 : `{"genre": "once"}` pour un tir unique ; `null` pour une forme inconnue. Deux
    routines ajoutées à une copie de l'arbre enregistré, à la forme d'une routine réelle."""
    fichier = machine / "hermes" / "profiles" / "juriste" / "cron" / "jobs.json"
    donnees = json.loads(fichier.read_text(encoding="utf-8-sig"))
    jobs = donnees["jobs"] if isinstance(donnees, dict) else donnees
    gabarit = dict(jobs[0])
    jobs.append(
        {
            **gabarit,
            "id": "0e0e0e0e0e0e",
            "schedule": {
                "kind": "once",
                "run_at": "2026-11-21T08:00:00+00:00",
                "display": "once at 2026-11-21 08:00",
            },
            "schedule_display": "once at 2026-11-21 08:00",
        }
    )
    jobs.append(
        {
            **gabarit,
            "id": "0b0b0b0b0b0b",
            "schedule": {"kind": "lune", "display": "à la pleine lune"},
            "schedule_display": "à la pleine lune",
        }
    )
    fichier.write_text(json.dumps(donnees), encoding="utf-8")
    d = {
        x["id"]: x
        for x in recenser(reglages_pour(machine), crontab_texte=crontab)["declencheurs"]
    }
    assert d["cron_hermes:juriste:0e0e0e0e0e0e"]["planification"] == {"genre": "once"}
    assert d["cron_hermes:juriste:0b0b0b0b0b0b"]["planification"] is None


# ---------------------------------------------------------------- C4-5


def test_c4_5_chaque_declencheur_du_catalogue_a_sa_ligne(scenario):
    """C4-5 : une entrée par déclencheur, au même `id`, avec `categorie`, `profil`, `chiffre`."""
    rapport, catalogue = scenario["rapport"], scenario["catalogue"]
    attendus = [d["id"] for d in catalogue["declencheurs"]]
    obtenus = [d["id"] for d in rapport["declencheurs"]]
    assert sorted(obtenus) == sorted(attendus)
    for d in rapport["declencheurs"]:
        assert {"categorie", "profil", "chiffre"} <= set(d), d["id"]


def test_c4_5_chiffre_vrai_pour_une_routine_a_agent_faux_sinon_avec_raison(scenario):
    """C4-5 : `chiffre` vrai pour `cron_hermes` hors `appel_modele: non` ; faux sinon, raison."""
    d = lignes(scenario["rapport"])
    for rid in (m.VEILLE, m.DOUBLE, m.CHEV, m.PAUSE, m.RARE):
        assert d[m.ident("default", rid)]["chiffre"] is True, rid
    assert d[m.ident("poste", m.RELEVE)]["chiffre"] is True
    for cle in (
        m.ident("default", m.SCRIPT),
        "crontab:mail_watch.py",
        "launchagents:ai.hermes.gateway",
    ):
        assert d[cle]["chiffre"] is False, cle
        assert isinstance(d[cle].get("raison"), str) and d[cle]["raison"].strip(), cle


# ---------------------------------------------------------------- C4-6


def test_c4_6_les_tirs_d_un_declencheur_traces_et_chiffres(scenario):
    """C4-6 : quatre tirs de la veille, par les deux voies ; durées, comptes et coût sommés."""
    veille = lignes(scenario["rapport"])[m.ident("default", m.VEILLE)]
    assert veille["tirs"] == 4
    assert ids_des_sessions(veille) == [m.S_V1, m.S_V2, m.S_V3, m.S_V4]
    assert veille["duree_s"] == 180.0
    assert (
        veille["input_tokens"],
        veille["output_tokens"],
        veille["cache_read_tokens"],
        veille["cache_write_tokens"],
    ) == (4800, 1360, 3200, 0)
    assert veille["cout_usd"] == pytest.approx(4 * m.COUT_VEILLE_UN, abs=1e-9)
    assert veille["sans_cout"] == 0
    premier = veille["sessions"][0]
    assert premier["debut"] == "2026-11-21T02:00:00+00:00"
    assert premier["duree_s"] == 30.0
    assert premier["cout_usd"] == pytest.approx(m.COUT_VEILLE_UN, abs=1e-9)


def test_c4_6_un_cout_inconnu_compte_a_part_jamais_zero(scenario):
    """C4-6 : un tir d'un modèle sans prix : compté dans `sans_cout`, hors de `cout_usd`."""
    double = lignes(scenario["rapport"])[m.ident("default", m.DOUBLE)]
    assert double["tirs"] == 2
    assert double["sans_cout"] == 1
    assert double["cout_usd"] == pytest.approx(m.COUT_D1, abs=1e-9)
    assert double["duree_s"] == 25.0
    inconnu = next(s for s in double["sessions"] if s["id"] == m.S_D2)
    assert "cout_usd" not in inconnu


def test_c4_6_sessions_sans_declencheur_hors_fenetre_et_autre_source(scenario):
    """C4-6 : routine inconnue ou absente : `sessions_sans_declencheur`, avec le profil ; une
    session hors de la fenêtre ou de source `cli` n'apparaît nulle part."""
    rapport = scenario["rapport"]
    orphelines = {s["id"]: s for s in rapport["sessions_sans_declencheur"]}
    assert set(orphelines) == {m.S_ORPHELINE, m.S_AMBIGUE, m.S_AUTRE}
    assert orphelines[m.S_ORPHELINE]["profil"] == "default"
    assert orphelines[m.S_ORPHELINE]["routine"] == "abcabcabcabc"
    texte = json.dumps(rapport, ensure_ascii=False)
    assert m.S_V0 not in texte
    assert m.S_CLI not in texte


def test_c4_6_le_resume_compte_toutes_les_sessions_de_cron_de_la_fenetre(scenario):
    """C4-6 : `resume.tirs` et `resume.cout_usd` sur toutes les sessions de cron de la fenêtre,
    rattachées ou non ; `signaux` et `non_chiffres` comptés."""
    resume = scenario["rapport"]["resume"]
    assert resume["tirs"] == 4 + 2 + 2 + 2 + 3
    attendu = (
        4 * m.COUT_VEILLE_UN
        + m.COUT_D1
        + 2 * m.COUT_C
        + m.COUT_R1
        + m.COUT_R2
        + 3 * m.COUT_PETIT
    )
    assert resume["cout_usd"] == pytest.approx(attendu, abs=1e-9)
    assert resume["signaux"] == 4
    assert resume["non_chiffres"] == 3


def test_c4_6_les_bornes_de_la_fenetre(tmp_path):
    """C4-6 : `depuis` compris, `jusqu_a` exclu."""
    bases = m.bases_scenario(tmp_path / "hermes")
    table = charger_table(m.table_prix(tmp_path))
    catalogue = m.catalogue_scenario()
    debut_v1 = m.DEPUIS + timedelta(hours=2)
    avant = chiffrer(catalogue, bases, depuis=m.DEPUIS, jusqu_a=debut_v1, table=table)
    assert lignes(avant)[m.ident("default", m.VEILLE)]["tirs"] == 0
    pile = chiffrer(
        catalogue,
        bases,
        depuis=debut_v1,
        jusqu_a=debut_v1 + timedelta(seconds=1),
        table=table,
    )
    assert ids_des_sessions(lignes(pile)[m.ident("default", m.VEILLE)]) == [m.S_V1]


# ---------------------------------------------------------------- C4-7 et C4-8


def test_c4_7_et_c4_8_les_quatre_signaux_de_la_journee(scenario):
    """C4-7, C4-8 : un muet sans sortie, un muet sans tir, un double par écart, un double par
    chevauchement ; rien d'autre (pause, garde, fenêtre trop courte, base absente)."""
    assert signaux(scenario["rapport"]) == {
        ("double", "ecart", m.ident("default", m.DOUBLE), (m.S_D1, m.S_D2)),
        ("double", "chevauchement", m.ident("default", m.CHEV), (m.S_C1, m.S_C2)),
        ("muet", "sans_sortie", m.ident("poste", m.RELEVE), (m.S_R1,)),
        ("muet", "sans_tir", m.ident("poste", m.MUETTE), ()),
    }


def test_c4_7_sans_tir_attend_une_fenetre_d_au_moins_deux_intervalles(tmp_path):
    """C4-7 : une heure ne juge pas une routine de 60 min ; deux heures la jugent."""
    bases = m.bases_scenario(tmp_path / "hermes")
    table = charger_table(m.table_prix(tmp_path))
    catalogue = m.catalogue_scenario()
    une_heure = chiffrer(
        catalogue,
        bases,
        depuis=m.DEPUIS,
        jusqu_a=m.DEPUIS + timedelta(hours=1),
        table=table,
    )
    assert signaux(une_heure) == set()
    deux_heures = chiffrer(
        catalogue,
        bases,
        depuis=m.DEPUIS,
        jusqu_a=m.DEPUIS + timedelta(hours=2),
        table=table,
    )
    assert signaux(deux_heures) == {
        ("muet", "sans_tir", m.ident("poste", m.MUETTE), ()),
    }


def test_c4_8_le_seuil_du_double_est_le_parametre(tmp_path):
    """C4-8 : deux tirs à 7 s, le premier fini à 5 s : rien sous un seuil de 5 s ; un double par
    écart sous un seuil de 8 s."""
    bases = m.bases_scenario(tmp_path / "hermes")
    table = charger_table(m.table_prix(tmp_path))
    catalogue = m.catalogue_scenario()
    double = m.ident("default", m.DOUBLE)

    def du_double(seuil):
        rapport = chiffrer(
            catalogue,
            bases,
            depuis=m.DEPUIS,
            jusqu_a=m.JUSQU_A,
            table=table,
            intervalle_ticker_s=seuil,
        )
        return {s for s in signaux(rapport) if s[2] == double}

    assert du_double(5) == set()
    assert du_double(8) == {("double", "ecart", double, (m.S_D1, m.S_D2))}


# ---------------------------------------------------------------- C4-9 et C4-3


def test_c4_9_lecture_seule_base_absente_sans_contenu(scenario):
    """C4-9 : les bases gardent leur empreinte ; la base absente n'est pas créée et son profil
    est nommé ; aucun contenu de session ne sort."""
    bases = scenario["bases"]
    avant = {p: m.empreinte(c) for p, c in bases.items() if c.exists()}
    chiffrer(
        scenario["catalogue"],
        bases,
        depuis=m.DEPUIS,
        jusqu_a=m.JUSQU_A,
        table=scenario["table"],
    )
    assert {p: m.empreinte(c) for p, c in bases.items() if c.exists()} == avant
    assert not bases["juriste"].exists()
    assert scenario["rapport"]["bases_absentes"] == ["juriste"]
    assert m.CONTENU not in json.dumps(scenario["rapport"], ensure_ascii=False)


def test_c4_3_le_chiffrage_ne_lit_que_les_colonnes_permises(tmp_path, monkeypatch):
    """C4-3, par Pulse : toute connexion ouverte par le chiffrage ne lit que les colonnes
    permises ; les heures sont bien lues."""
    bases = m.bases_scenario(tmp_path / "hermes")
    table = charger_table(m.table_prix(tmp_path))
    lectures = m.surveiller(monkeypatch)
    rapport = chiffrer(
        m.catalogue_scenario(), bases, depuis=m.DEPUIS, jusqu_a=m.JUSQU_A, table=table
    )
    assert lectures.refus == []
    assert ("sessions", "started_at") in lectures.vues
    assert ("session_admissions", "request_id") in lectures.vues
    assert lignes(rapport)[m.ident("default", m.VEILLE)]["tirs"] == 4


# ---------------------------------------------------------------- C4-10


def test_c4_10_la_fenetre_rendue_en_utc(tmp_path):
    """C4-10 : `depuis` et `jusqu_a` rendus en ISO 8601, ramenés en UTC."""
    bases = m.bases_scenario(tmp_path / "hermes")
    paris = timezone(timedelta(hours=1))
    rapport = chiffrer(
        m.catalogue_scenario(),
        bases,
        depuis=datetime(2026, 11, 21, 1, 0, tzinfo=paris),
        jusqu_a=datetime(2026, 11, 22, 1, 0, tzinfo=paris),
        table=charger_table(m.table_prix(tmp_path)),
    )
    assert rapport["depuis"] == "2026-11-21T00:00:00+00:00"
    assert rapport["jusqu_a"] == "2026-11-22T00:00:00+00:00"


@pytest.mark.parametrize(
    "depuis, jusqu_a",
    [
        (datetime(2026, 11, 21), datetime(2026, 11, 22)),
        (m.DEPUIS, datetime(2026, 11, 22)),
        (m.JUSQU_A, m.DEPUIS),
        (m.DEPUIS, m.DEPUIS),
    ],
    ids=["sans_fuseau", "fin_sans_fuseau", "inversees", "egales"],
)
def test_c4_10_une_fenetre_invalide_leve(tmp_path, depuis, jusqu_a):
    """C4-10 : une date sans fuseau, ou `depuis` égale ou postérieure à `jusqu_a` : ValueError."""
    bases = m.bases_scenario(tmp_path / "hermes")
    with pytest.raises(ValueError):
        chiffrer(m.catalogue_scenario(), bases, depuis=depuis, jusqu_a=jusqu_a)
