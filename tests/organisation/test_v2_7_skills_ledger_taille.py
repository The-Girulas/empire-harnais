"""Paquet V2-7, V27-7 à V27-9 : les clés de skills (EX-528, EX-529), la relecture du ledger du
curateur (EX-530), la taille des fichiers et des fonctions (EX-461).

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Faits de Hermes v0.22.5 :
/home/exemple/.hermes/hermes-agent/agent/skill_utils.py:337-383 (les deux clés de skills) ;
/home/exemple/.hermes/hermes-agent/tools/skill_ledger.py:4, :36-37, :309-312 (le ledger).
Aucun fichier de Hermes n'est lu : le ledger est une copie synthétique sous tmp_path.
"""

from __future__ import annotations

import importlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

UTC = timezone.utc
MAINTENANT = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)
RACINE = Path(__file__).resolve().parents[2]
SRC = RACINE / "src" / "empire_harnais"


@pytest.fixture(autouse=True)
def _isole(monkeypatch, tmp_path):
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


def org():
    return importlib.import_module("empire_harnais.organisation")


def depot(chemin: Path, git_fichier: bool = False) -> Path:
    """Un dossier sous git : `.git` en dossier, ou en fichier comme un arbre de travail lié."""
    chemin.mkdir(parents=True, exist_ok=True)
    if git_fichier:
        (chemin / ".git").write_text("gitdir: /ailleurs\n", encoding="utf-8")
    else:
        (chemin / ".git").mkdir(exist_ok=True)
    return chemin


def instantane(racine: Path) -> dict[str, tuple]:
    etat = {}
    for dossier, sous, noms in os.walk(racine):
        for nom in [*sous, *noms]:
            p = Path(dossier) / nom
            s = p.lstat()
            etat[str(p)] = (s.st_mode, s.st_size, s.st_mtime_ns)
    return etat


# ---------------------------------------------------------------- V27-7 : les clés de skills


def skills(tmp_path, externes, creation):
    r = {"chemins": {"hermes": str(tmp_path / "maison" / ".hermes")}, "hermes": {}}
    table = {}
    if externes is not ...:
        table["external_dirs"] = externes
    if creation is not ...:
        table["create_dir"] = creation
    r["hermes"]["skills"] = table
    return r


def test_v27_7_les_deux_dossiers_sous_git_tiennent(tmp_path):
    commun = depot(tmp_path / "depots" / "commun")
    creation = depot(tmp_path / "depots" / "creation")
    r = skills(tmp_path, [str(commun)], str(creation))
    assert org().verifier_skills(r) == []


def test_v27_7_un_sous_dossier_d_un_depot_et_un_git_en_fichier_tiennent(tmp_path):
    commun = depot(tmp_path / "depots" / "commun", git_fichier=True)
    racine = depot(tmp_path / "depots" / "creation")
    creation = racine / "skills" / "neuves"
    creation.mkdir(parents=True)
    r = skills(tmp_path, [str(commun)], str(creation))
    assert org().verifier_skills(r) == []


def test_v27_7_essai_create_dir_dans_un_depot_puis_hors_de_git(tmp_path):
    """R39, `hermes.skills.create_dir` : dans un dépôt, tenu ; hors de tout dépôt, refusé."""
    commun = depot(tmp_path / "depots" / "commun")
    dedans = depot(tmp_path / "depots" / "creation")
    dehors = tmp_path / "libre" / "creation"
    dehors.mkdir(parents=True)
    assert org().verifier_skills(skills(tmp_path, [str(commun)], str(dedans))) == []
    motifs = org().verifier_skills(skills(tmp_path, [str(commun)], str(dehors)))
    assert len(motifs) == 1
    assert "hermes.skills.create_dir" in motifs[0] and "hors de git" in motifs[0]


def test_v27_7_essai_external_dirs_hors_de_git(tmp_path):
    """R39, `hermes.skills.external_dirs` : un dossier commun hors de git est refusé."""
    dehors = tmp_path / "libre" / "commun"
    dehors.mkdir(parents=True)
    creation = depot(tmp_path / "depots" / "creation")
    motifs = org().verifier_skills(skills(tmp_path, [str(dehors)], str(creation)))
    assert len(motifs) == 1
    assert "hermes.skills.external_dirs" in motifs[0] and "hors de git" in motifs[0]


@pytest.mark.parametrize(
    "externes,creation",
    [(..., ...), (None, None), ([], "")],
    ids=["absentes", "nulles", "vides"],
)
def test_v27_7_les_cles_non_posees(tmp_path, externes, creation):
    motifs = org().verifier_skills(skills(tmp_path, externes, creation))
    assert any("hermes.skills.external_dirs" in m for m in motifs)
    assert any("hermes.skills.create_dir" in m for m in motifs)
    assert all(m.startswith("skills : ") for m in motifs)


def test_v27_7_external_dirs_qui_n_est_pas_une_liste(tmp_path):
    commun = depot(tmp_path / "depots" / "commun")
    creation = depot(tmp_path / "depots" / "creation")
    motifs = org().verifier_skills(skills(tmp_path, str(commun), str(creation)))
    assert motifs and all("hermes.skills.external_dirs" in m for m in motifs)


def test_v27_7_un_chemin_relatif_est_refuse(tmp_path):
    depot(tmp_path / "skills" / "commun")
    creation = depot(tmp_path / "depots" / "creation")
    motifs = org().verifier_skills(skills(tmp_path, ["skills/commun"], str(creation)))
    assert len(motifs) == 1 and "absolu" in motifs[0]


def test_v27_7_le_tilde_est_developpe(tmp_path):
    depot(tmp_path / "maison" / "depots" / "commun")
    creation = depot(tmp_path / "depots" / "creation")
    r = skills(tmp_path, ["~/depots/commun"], str(creation))
    assert org().verifier_skills(r) == []


def test_v27_7_sous_chemins_hermes_refuse(tmp_path):
    sous = depot(tmp_path / "maison" / ".hermes" / "skills-commun")
    creation = depot(tmp_path / "depots" / "creation")
    motifs = org().verifier_skills(skills(tmp_path, [str(sous)], str(creation)))
    assert len(motifs) == 1 and "chemins.hermes" in motifs[0]


def test_v27_7_un_dossier_introuvable(tmp_path):
    commun = depot(tmp_path / "depots" / "commun")
    absent = tmp_path / "depots" / "absent"
    motifs = org().verifier_skills(skills(tmp_path, [str(commun)], str(absent)))
    assert len(motifs) == 1 and "introuvable" in motifs[0]


def test_v27_7_create_dir_aussi_dans_external_dirs(tmp_path):
    commun = depot(tmp_path / "depots" / "commun")
    motifs = org().verifier_skills(skills(tmp_path, [str(commun)], str(commun)))
    assert any("hermes.skills.create_dir" in m and "aussi dans" in m for m in motifs)


def test_v27_7_lecture_seule(tmp_path):
    commun = depot(tmp_path / "depots" / "commun")
    avant = instantane(tmp_path)
    org().verifier_skills(skills(tmp_path, [str(commun)], str(tmp_path / "absent")))
    assert instantane(tmp_path) == avant


# ---------------------------------------------------------------- V27-8 : le ledger


def _ts(delta: timedelta) -> str:
    return (MAINTENANT - delta).isoformat()


def ecrire_ledger(chemin: Path, phrase: str) -> Path:
    """Une copie synthétique du ledger : cinq entrées et quatre lignes illisibles."""
    entrees = [
        {"id": "e0", "ts": _ts(timedelta(hours=1)), "actor": "agent", "action": "create",
         "skill": "a", "evidence": {"note": phrase}, "before": [],
         "after": [{"path": f"/x/{phrase}/SKILL.md", "sha256": "0" * 64}]},
        {"id": "e1", "ts": _ts(timedelta(days=2)), "actor": "agent", "action": "patch",
         "skill": "a", "evidence": {}, "before": [], "after": []},
        {"id": "e2", "ts": _ts(timedelta(days=3)), "actor": "curator", "action": "patch",
         "skill": "b", "evidence": {}, "before": [], "after": []},
        {"id": "e3", "ts": _ts(timedelta(days=5)), "actor": "user", "action": "archive",
         "skill": "c", "evidence": {}, "before": [], "after": []},
        {"id": "e4", "ts": _ts(timedelta(days=10)), "actor": "curator", "action": "delete",
         "skill": "d", "evidence": {}, "before": [], "after": []},
    ]  # fmt: skip
    lignes = [json.dumps(e, ensure_ascii=False) for e in entrees]
    lignes += [
        "pas du json",
        "[1, 2]",
        json.dumps({"id": "e5", "actor": "agent", "action": "patch", "skill": "e"}),
        json.dumps({"id": "e6", "ts": "2026-11-17T00:00:00", "actor": "agent",
                    "action": "patch", "skill": "e"}),
    ]  # fmt: skip
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return chemin


def phrase_temoin() -> str:
    return "-".join(["temoin", "du", "contenu", "jamais", "rendu"])


def lreg(tmp_path, fenetre=...):
    r = {"chemins": {"hermes": str(tmp_path / "maison" / ".hermes")}}
    if fenetre is not ...:
        r["organisation"] = {"ledger_fenetre": fenetre}
    return r


def test_v27_8_la_semaine_relue(tmp_path):
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase_temoin())
    res = org().relire_ledger(copie, lreg(tmp_path, "1sem"), MAINTENANT)
    assert res["depuis"] == "2026-11-11T12:00:00Z"
    assert res["entrees"] == 4
    assert res["par_acteur"] == {"agent": 2, "curator": 1, "user": 1}
    assert res["par_action"] == {"create": 1, "patch": 2, "archive": 1}
    assert [e["id"] for e in res["a_relire"]] == ["e2", "e3"]
    assert all(
        set(e) == {"id", "ts", "actor", "action", "skill"} for e in res["a_relire"]
    )
    assert res["illisibles"] == 4


def test_v27_8_essai_ledger_fenetre_une_semaine_et_un_jour(tmp_path):
    """R39, `organisation.ledger_fenetre` : la même copie, deux fenêtres, deux comptes."""
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase_temoin())
    semaine = org().relire_ledger(copie, lreg(tmp_path, "1sem"), MAINTENANT)
    jour = org().relire_ledger(copie, lreg(tmp_path, "1j"), MAINTENANT)
    assert (semaine["entrees"], jour["entrees"]) == (4, 1)
    assert jour["depuis"] == "2026-11-17T12:00:00Z"
    assert jour["a_relire"] == []


def test_v27_8_sans_cle_la_fenetre_vaut_une_semaine(tmp_path):
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase_temoin())
    assert org().DEFAUTS["ledger_fenetre"] == "1sem"
    assert org().relire_ledger(copie, lreg(tmp_path), MAINTENANT)["entrees"] == 4


def test_v27_8_aucun_contenu_ne_sort(tmp_path):
    phrase = phrase_temoin()
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase)
    res = org().relire_ledger(copie, lreg(tmp_path), MAINTENANT)
    texte = json.dumps(res, ensure_ascii=False)
    assert phrase not in texte
    assert "evidence" not in texte and "sha256" not in texte


def test_v27_8_le_fichier_lu_garde_ses_octets(tmp_path):
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase_temoin())
    octets = copie.read_bytes()
    avant = instantane(tmp_path)
    org().relire_ledger(copie, lreg(tmp_path), MAINTENANT)
    assert copie.read_bytes() == octets
    assert instantane(tmp_path) == avant


def test_v27_8_un_ledger_sous_chemins_hermes_est_refuse(tmp_path):
    en_place = tmp_path / "maison" / ".hermes" / "skills" / ".curator_ledger.jsonl"
    ecrire_ledger(en_place, phrase_temoin())
    with pytest.raises(org().Refus) as e:
        org().relire_ledger(en_place, lreg(tmp_path), MAINTENANT)
    assert "chemins.hermes" in str(e.value)


def test_v27_8_sans_cle_chemins_hermes_vaut_le_socle(tmp_path):
    en_place = tmp_path / "maison" / ".hermes" / "profiles" / "p" / "skills" / "l.jsonl"
    ecrire_ledger(en_place, phrase_temoin())
    with pytest.raises(org().Refus) as e:
        org().relire_ledger(en_place, {}, MAINTENANT)
    assert "chemins.hermes" in str(e.value)


def test_v27_8_un_ledger_absent_est_refuse(tmp_path):
    with pytest.raises(org().Refus):
        org().relire_ledger(tmp_path / "absent.jsonl", lreg(tmp_path), MAINTENANT)


@pytest.mark.parametrize("valeur", ["une semaine", 7, None])
def test_v27_8_fenetre_mal_formee_leve_refus(tmp_path, valeur):
    copie = ecrire_ledger(tmp_path / "copies" / "ledger.jsonl", phrase_temoin())
    with pytest.raises(org().Refus) as e:
        org().relire_ledger(copie, lreg(tmp_path, valeur), MAINTENANT)
    assert "organisation.ledger_fenetre" in str(e.value)


# ---------------------------------------------------------------- V27-9 : la taille


def fichier(chemin: Path, lignes: int) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        "".join(f"x_{i} = {i}\n" for i in range(lignes)), encoding="utf-8"
    )
    return chemin


def fonction(
    chemin: Path,
    lignes: int,
    entete: str = "def f():\n",
    avant: str = "",
    retrait: int = 4,
) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    corps = "".join(" " * retrait + "a = 1\n" for _ in range(lignes - 1))
    chemin.write_text(avant + entete + corps, encoding="utf-8")
    return chemin


def taille(fichier_lignes=..., fonction_lignes=...):
    t = {}
    if fichier_lignes is not ...:
        t["fichier_lignes"] = fichier_lignes
    if fonction_lignes is not ...:
        t["fonction_lignes"] = fonction_lignes
    return {"organisation": {"taille": t}} if t else {}


def test_v27_9_moins_de_400_lignes_au_pied_de_la_lettre(tmp_path):
    assert org().mesurer(fichier(tmp_path / "a.py", 399), taille(400)) == []
    assert org().mesurer(fichier(tmp_path / "f.py", 400), taille(400)) == [
        "taille : f.py : 400 lignes, moins de 400 exigées"
    ]


def test_v27_9_essai_fichier_lignes_400_et_500(tmp_path):
    """R39, `organisation.taille.fichier_lignes` : 450 lignes, refusé sous 400, tenu sous 500."""
    f = fichier(tmp_path / "f.py", 450)
    assert org().mesurer(f, taille(400)) == [
        "taille : f.py : 450 lignes, moins de 400 exigées"
    ]
    assert org().mesurer(f, taille(500)) == []


def test_v27_9_essai_fonction_lignes_50_et_80(tmp_path):
    """R39, `organisation.taille.fonction_lignes` : 60 lignes, refusée sous 50, tenue sous 80."""
    g = fonction(tmp_path / "g.py", 60)
    assert org().mesurer(g, taille(fonction_lignes=50)) == [
        "fonction : g.py:1 f : 60 lignes, moins de 50 exigées"
    ]
    assert org().mesurer(g, taille(fonction_lignes=80)) == []


def test_v27_9_la_borne_des_fonctions(tmp_path):
    assert (
        org().mesurer(fonction(tmp_path / "a.py", 49), taille(fonction_lignes=50)) == []
    )
    assert (
        len(org().mesurer(fonction(tmp_path / "b.py", 50), taille(fonction_lignes=50)))
        == 1
    )


def test_v27_9_methode_et_fonction_asynchrone(tmp_path):
    m = fonction(
        tmp_path / "m.py", 12, entete="    def methode(self):\n", avant="class C:\n", retrait=8
    )
    assert org().mesurer(m, taille(fonction_lignes=10)) == [
        "fonction : m.py:2 methode : 12 lignes, moins de 10 exigées"
    ]
    a = fonction(tmp_path / "s.py", 12, entete="async def tache():\n")
    assert org().mesurer(a, taille(fonction_lignes=10)) == [
        "fonction : s.py:1 tache : 12 lignes, moins de 10 exigées"
    ]


def test_v27_9_un_dossier_hors_pycache(tmp_path):
    racine = tmp_path / "paquet"
    fichier(racine / "sous" / "a.py", 30)
    fichier(racine / "__pycache__" / "b.py", 30)
    fichier(racine / "court.py", 3)
    (racine / "notes.txt").write_text("x\n" * 50, encoding="utf-8")
    assert org().mesurer(racine, taille(20)) == [
        "taille : sous/a.py : 30 lignes, moins de 20 exigées"
    ]


def test_v27_9_un_fichier_illisible(tmp_path):
    c = tmp_path / "c.py"
    c.write_text("def (:\n", encoding="utf-8")
    assert org().mesurer(c, {}) == ["taille : c.py : illisible"]


def test_v27_9_sans_cle_les_defauts(tmp_path):
    assert org().DEFAUTS["taille"] == {"fichier_lignes": 400, "fonction_lignes": 50}
    assert len(org().mesurer(fichier(tmp_path / "f.py", 400), {})) == 1
    assert len(org().mesurer(fonction(tmp_path / "g.py", 50), {})) == 1


@pytest.mark.parametrize(
    "cle,reglage",
    [
        ("organisation.taille.fichier_lignes", taille("quatre cents")),
        ("organisation.taille.fichier_lignes", taille(0)),
        ("organisation.taille.fonction_lignes", taille(fonction_lignes=True)),
    ],
)
def test_v27_9_borne_mal_formee_leve_refus(tmp_path, cle, reglage):
    with pytest.raises(org().Refus) as e:
        org().mesurer(fichier(tmp_path / "f.py", 3), reglage)
    assert cle in str(e.value)


@pytest.mark.parametrize(
    "cible",
    [SRC / "marechale", SRC / "organisation", SRC / "personnel" / "pieces.py"],
    ids=["marechale", "organisation", "pieces"],
)
def test_v27_9_les_fichiers_du_soldat_passent_sous_les_defauts(cible):
    assert cible.exists(), f"absent : {cible}"
    assert org().mesurer(cible, {}) == []
