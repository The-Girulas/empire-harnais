"""C13-9 · Le compte rendu de la Poste, routine sans agent portée depuis
Officine/messager/empire_digest.py (lu, jamais lancé). C13-10 · Les briefings de la Maréchale
lisent chaque compte rendu, une fois.

Spécification : [source privée], C13-9 et C13-10.
Faits de Hermes installé : une routine sans agent livre la sortie de son script telle quelle ;
une sortie vide est un passage muet (website/docs/user-guide/features/cron.md:926-929) ; le
document d'un passage est `<foyer>/cron/output/<id>/<AAAA-MM-JJ_HH-MM-SS>.md`
(cron/jobs.py:3384-3395), à l'en-tête `# Cron Job: <nom>` (cron/scheduler.py:1501-1508), puis
`---` et la sortie, ou `**Status:** silent` pour un passage muet (scheduler.py:1566-1574).
"""

from __future__ import annotations

import fcntl
import re
import threading
import time
from datetime import timedelta

import yaml

from empire_harnais import config

from .aides_c13 import CLE, EXEMPLE, PIECES, VERROU, tirer

ORDINAIRE = "syndic@immeuble.invalid"
SURVEILLE = "avocate@cabinet.invalid"


# ---------------------------------------------------------------- C13-9, le compte rendu


def test_c13_9_rien_de_notable_rien_sur_la_sortie(poste, monkeypatch, capsys):
    poste.une_boite()
    p = poste.compte_rendu(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert p.silencieux, "sans rien de notable, la routine se tait"


def test_c13_9_le_compte_rendu_route_ce_que_la_releve_n_a_pas_vu(
    poste, monkeypatch, capsys
):
    serveur = poste.une_boite()
    poste.deposer(
        serveur,
        SURVEILLE,
        "Jugement rendu",
        il_y_a=timedelta(hours=2),
        pieces=PIECES[:1],
    )
    p = poste.compte_rendu(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    [carte] = poste.cartes()
    assert carte["assignee"] == "juriste"
    assert re.match(CLE, carte["cle"] or "")
    assert (carte["corps"] or "").lstrip().startswith("Critères")
    assert [x["nom"] for x in poste.pieces(carte["id"])] == [PIECES[0][0]]
    assert "Jugement rendu" in p.sortie and "juriste" in p.sortie


def test_c13_9_le_compte_rendu_dit_la_releve_depuis_le_dernier_sans_rien_doubler(
    poste, monkeypatch, capsys
):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Pli au juriste")
    poste.deposer(serveur, ORDINAIRE, "Pli à trier")
    assert poste.releve(monkeypatch, capsys).code == 0
    poste.confirmer("ok")
    p = poste.compte_rendu(monkeypatch, capsys)
    assert p.code == 0 and not p.silencieux, p.tout()
    for attendu in ("Pli au juriste", "juriste", "Pli à trier"):
        assert attendu in p.sortie, f"le compte rendu ne dit pas : {attendu}"
    assert len(poste.creations()) == 1, "le compte rendu route de nouveau un mail routé"
    p2 = poste.compte_rendu(monkeypatch, capsys)
    assert p2.code == 0 and p2.silencieux, "un compte rendu ne redit pas le précédent"


def test_c13_9_une_boite_en_panne_entre_au_compte_rendu(poste, monkeypatch, capsys):
    poste.ajouter_boite("principale")
    secours = poste.ajouter_boite("secours")
    secours.injoignable = True
    assert poste.releve(monkeypatch, capsys).code == 0
    p = poste.compte_rendu(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert "secours" in p.sortie


def test_c13_9_le_compte_rendu_attend_que_la_releve_finisse(poste, monkeypatch, capsys):
    """Les deux scripts partagent l'état sous un verrou, `<foyer>/courrier/verrou` ; le compte
    rendu attend qu'il se libère (la relève, elle, passe son tour)."""
    serveur = poste.une_boite()
    poste.deposer(
        serveur, SURVEILLE, "Pli pendant la relève", il_y_a=timedelta(hours=1)
    )
    poste.etat.mkdir(mode=0o700, parents=True, exist_ok=True)
    tenu = open(poste.etat / VERROU, "a")  # noqa: SIM115 (libéré par le fil)
    fcntl.flock(tenu, fcntl.LOCK_EX)

    def liberer() -> None:
        fcntl.flock(tenu, fcntl.LOCK_UN)
        tenu.close()

    threading.Timer(1.0, liberer).start()
    debut = time.monotonic()
    p = poste.compte_rendu(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert time.monotonic() - debut >= 0.9, "le compte rendu n'a pas attendu le verrou"
    assert len(poste.cartes()) == 1


# ---------------------------------------------------------------- C13-10, les briefings


def _reglages(tmp_path) -> dict:
    donnees = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    for cle, nom in (
        ("empire", "vault"),
        ("personnel", "personnel"),
        ("banc_cache", "banc-secret"),
        ("hermes", "hermes"),
    ):
        donnees["chemins"][cle] = str(tmp_path / nom)
    (tmp_path / "hermes").mkdir(exist_ok=True)
    fichier = tmp_path / "empire.yaml"
    fichier.write_text(yaml.safe_dump(donnees, allow_unicode=True), encoding="utf-8")
    return config.charger(fichier)


def _document(
    tmp_path,
    nom: str,
    job: str,
    horodatage: str,
    sortie: str | None,
    echec: bool = False,
) -> None:
    """Un document de passage tel que Hermes l'écrit, sous le foyer de la Poste : muet
    (`sortie` None), en échec (`echec`), ou la sortie après `---` (cron/scheduler.py:1501-1574)."""
    dossier = tmp_path / "hermes" / "profiles" / "poste" / "cron" / "output" / job
    dossier.mkdir(parents=True, exist_ok=True)
    jour, heure = horodatage.split("_")
    tete = (
        f"# Cron Job: {nom}\n\n**Job ID:** {job}\n"
        f"**Run Time:** {jour} {heure.replace('-', ':')}\n**Mode:** no_agent (script)\n"
    )
    if sortie is None:
        corps = "**Status:** silent (empty output)\n"
    elif echec:
        corps = f"**Status:** script failed\n\n{sortie}\n"
    else:
        corps = f"\n---\n\n{sortie}\n"
    (dossier / f"{horodatage}.md").write_text(tete + corps, encoding="utf-8")


def test_c13_10_les_briefings_lisent_chaque_compte_rendu_une_fois(
    tmp_path, monkeypatch
):
    """Chaque document d'une routine `poste-compte-rendu-*` qui n'est pas muet, dans l'ordre,
    une seule fois ; un passage en échec aussi, car il ne prévient personne d'autre (sa sortie
    et son échec restent en `local`) ; jamais le document d'une autre routine."""
    from empire_harnais import routines

    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    reglages = _reglages(tmp_path)
    marques = {x: tirer(x) for x in ("panne", "matin", "soir", "neuf", "releve")}
    cr_0830, cr_1730 = "poste-compte-rendu-0830", "poste-compte-rendu-1730"
    _document(tmp_path, cr_0830, "aaaa11112222", "2026-11-18_08-30-00", None)
    _document(
        tmp_path,
        cr_1730,
        "bbbb33334444",
        "2026-11-18_17-30-00",
        marques["panne"],
        echec=True,
    )
    _document(
        tmp_path, cr_0830, "aaaa11112222", "2026-11-19_08-30-00", marques["matin"]
    )
    _document(tmp_path, cr_1730, "bbbb33334444", "2026-11-19_17-30-00", marques["soir"])
    _document(
        tmp_path,
        "poste-releve",
        "cccc55556666",
        "2026-11-19_17-35-00",
        marques["releve"],
    )
    etat = tmp_path / "etat-default"
    etat.mkdir()
    premier = routines.briefing(reglages, etat, "matin")
    for cle in ("panne", "matin", "soir"):
        assert marques[cle] in premier, (
            f"le briefing ne lit pas le compte rendu ({cle})"
        )
    rangs = [premier.index(marques[c]) for c in ("panne", "matin", "soir")]
    assert rangs == sorted(rangs), "les comptes rendus dans l'ordre de leurs passages"
    assert marques["releve"] not in premier, (
        "seuls les comptes rendus entrent au briefing"
    )
    second = routines.briefing(reglages, etat, "soir")
    vus = [c for c in ("panne", "matin", "soir") if marques[c] in second]
    assert vus == [], f"compte rendu montré deux fois : {vus}"
    _document(tmp_path, cr_0830, "aaaa11112222", "2026-11-20_08-30-00", marques["neuf"])
    troisieme = routines.briefing(reglages, etat, "matin")
    assert marques["neuf"] in troisieme and marques["matin"] not in troisieme
