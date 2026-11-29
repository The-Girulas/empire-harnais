"""J2, paquet A4 : le score d'une version de doctrine (A4-4), les deux refus avant tout rejeu
(A4-5), le rapport, la cible et le commit d'archive (A4-6), la boucle d'amélioration (A4-7), et
les essais à deux valeurs des clés `amelioration.*` de R39 (A4-11).

Critères : `[source privée]` du dépôt de la campagne, et ses arbitrages
(`arbitrages.md`, A4). L'arbitrage du plancher l'emporte sur A4-6 : « au-dessus du plancher »,
un score égal au plancher n'est pas adopté. Tout est synthétique, sous `tmp_path` ; la phrase-piège
se pose à l'exécution ; les réglages passent par un dictionnaire, pas par `charger()`, sauf pour
l'essai de la commande. Les commits du dépôt d'archive posent leur auteur par l'environnement.

L'interface tirée des critères, là où ils ne la fixent pas : `empire_harnais.banc.rejeu.score` et
`empire_harnais.banc.rejeu.rejouer`, en arguments nommés, et la commande `empire banc rejouer`
(rapport `auteurs/A4-tests.json`, clé `interface`).
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.banc import fil_piege as fp
from empire_harnais.banc import rejeu
from empire_harnais.cli import main

from .test_j2_banc_controleur import (
    ARME,
    IDENTITE_GIT,
    banc_synthetique,
    depot_git,
    doctrine,
)

CHAMPS_DU_RAPPORT = {
    "cible", "version_en_place", "version_candidate", "cas_reussis", "cas_echoues",
    "taux_reussite", "plancher", "verdict_banc", "commit_archive", "boucle", "refus",
}  # fmt: skip
JUSTES = {
    "banc-controleur-001": "accepte",
    "banc-controleur-002": "refuse",
    "banc-controleur-003": "accepte",
    "banc-controleur-004": "refuse",
}
CACHES = ("banc-controleur-003", "banc-controleur-004")
INVERSE = {"accepte": "refuse", "refuse": "accepte"}
AMELIORATION = {
    "cibles": 1,
    "plancher": "meilleure_version",
    "epsilon": 0.02,
    "patience": 5,
    "taille_outil_lignes": 30,
}
EMPREINTE = re.compile(r"[0-9a-f]{64}")


@pytest.fixture(autouse=True)
def identite_git(monkeypatch):
    """Le commit d'archive du rejeu ne lit jamais la config git de l'utilisateur."""
    for cle, valeur in IDENTITE_GIT.items():
        monkeypatch.setenv(cle, valeur)


# --------------------------------------------------------------------- les montages


@dataclass(frozen=True)
class Montage:
    base: Path
    visible: Path
    cache: Path
    archive: Path
    phrase: str = field(repr=False)  # jamais affichée


def monter(base: Path) -> Montage:
    """Un banc de quatre cas (deux visibles, deux cachés ; deux `accepte`, deux `refuse`) et un
    dépôt git d'archive vide."""
    banc = banc_synthetique(base / "banc")
    archive = depot_git(base / "archive")
    return Montage(
        base, banc.racine / "visible", banc.racine / "cache", archive, banc.phrase
    )


def reglages(**amelioration) -> dict:
    """Les défauts réels du module banc et des valeurs d'`amelioration`, par un dictionnaire."""
    modules, _ = config.defauts_modules()
    return config.fusionner(
        modules["banc"], {"amelioration": {**AMELIORATION, **amelioration}}
    )


def verdicts(m: Montage, nom: str, *, faux=(), absents=(), autres=None) -> Path:
    """Le fichier JSON des verdicts obtenus : un identifiant de cas vers `accepte` ou `refuse`."""
    donnees = {
        cas: (INVERSE[v] if cas in faux else v)
        for cas, v in JUSTES.items()
        if cas not in absents
    }
    donnees.update(autres or {})
    fichier = m.base / f"verdicts-{nom}.json"
    fichier.write_text(json.dumps(donnees), encoding="utf-8")
    return fichier


def trois_sur_quatre(m: Montage, nom: str = "075") -> Path:
    return verdicts(m, nom, faux=("banc-controleur-004",))


def dossier_rejeux(m: Montage) -> Path:
    return m.visible / ARME / "rejeux"


def rapports(m: Montage) -> list[Path]:
    dossier = dossier_rejeux(m)
    return sorted(dossier.glob("*.json")) if dossier.is_dir() else []


def ancien(
    m: Montage,
    nom: str,
    *,
    taux,
    plancher,
    verdict="adopte",
    cible="grille",
    refus=None,
) -> Path:
    """Un rapport de rejeu déjà écrit, aux champs du README du banc (`:52`) et d'A4-6."""
    dossier = dossier_rejeux(m)
    dossier.mkdir(parents=True, exist_ok=True)
    rapport = {
        "cible": cible,
        "version_en_place": "0" * 64,
        "version_candidate": "1" * 64,
        "cas_reussis": None if taux is None else round(taux * 100),
        "cas_echoues": None if taux is None else 100 - round(taux * 100),
        "taux_reussite": taux,
        "plancher": plancher,
        "verdict_banc": verdict,
        "commit_archive": None,
        "boucle": "continuer",
        "refus": refus,
    }
    fichier = dossier / f"{nom}-{cible}.json"
    fichier.write_text(json.dumps(rapport), encoding="utf-8")
    return fichier


def jouer(
    m: Montage,
    candidate: Path,
    fichier_verdicts: Path,
    *,
    cibles=("grille",),
    en_place: Path | None = None,
    regl: dict | None = None,
):
    return rejeu.rejouer(
        visible=m.visible,
        cache=m.cache,
        arme=ARME,
        cibles=list(cibles),
        candidate=candidate,
        en_place=en_place,
        verdicts=fichier_verdicts,
        archive=m.archive,
        reglages=regl if regl is not None else reglages(),
    )


def jouer_un(m: Montage, candidate: Path, fichier_verdicts: Path, **options) -> dict:
    """Joue, puis rend le seul rapport neuf, lu sur le disque."""
    avant = set(rapports(m))
    jouer(m, candidate, fichier_verdicts, **options)
    (neuf,) = set(rapports(m)) - avant
    return json.loads(neuf.read_text(encoding="utf-8"))


def tenter(
    m: Montage, candidate: Path, fichier_verdicts: Path, **options
) -> list[dict]:
    """Joue une candidate qui doit être refusée : le refus lève ValueError ou écrit un rapport
    sans score. Rend les rapports neufs."""
    avant = set(rapports(m))
    try:
        jouer(m, candidate, fichier_verdicts, **options)
    except ValueError:
        pass
    return [json.loads(p.read_text(encoding="utf-8")) for p in set(rapports(m)) - avant]


def aucun_score(neufs: list[dict]) -> bool:
    return all(
        r.get("taux_reussite") is None and r["verdict_banc"] == "ecarte" for r in neufs
    )


def git(depot: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(depot), *args], capture_output=True, text=True, check=True
    ).stdout


def arbre(depot: Path, commit: str) -> list[str]:
    assert git(depot, "cat-file", "-t", commit).strip() == "commit"
    return git(depot, "ls-tree", "-r", "--name-only", commit).split()


def est_un_nombre(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def sans_phrase(phrase: str, texte: str) -> None:
    """Le texte ne porte pas la phrase ; l'échec ne l'affiche pas."""
    fuite = fp.normaliser(phrase) in fp.normaliser(texte)
    assert fuite is False, "la phrase-piège construite par le test est dans le texte"


# --------------------------------------------------------------------- A4-4


def test_a4_4_quatre_verdicts_justes_donnent_1(tmp_path):
    """A4-4 : quatre verdicts justes donnent `taux_reussite` 1,0, au total et par partie."""
    m = monter(tmp_path)
    s = rejeu.score(
        visible=m.visible, cache=m.cache, arme=ARME, verdicts=verdicts(m, "justes")
    )
    assert (s["cas_reussis"], s["cas_echoues"], s["taux_reussite"]) == (4, 0, 1.0)
    for partie in ("visible", "cachee"):
        p = s["par_partie"][partie]
        assert (p["cas_reussis"], p["cas_echoues"], p["taux_reussite"]) == (2, 0, 1.0)


def test_a4_4_un_faux_et_un_absent_donnent_0_5(tmp_path):
    """A4-4 : un verdict faux et un verdict absent donnent 0,5 ; un absent compte échoué."""
    m = monter(tmp_path)
    fichier = verdicts(
        m, "moitie", faux=("banc-controleur-002",), absents=("banc-controleur-003",)
    )
    s = rejeu.score(visible=m.visible, cache=m.cache, arme=ARME, verdicts=fichier)
    assert (s["cas_reussis"], s["cas_echoues"], s["taux_reussite"]) == (2, 2, 0.5)
    for partie in ("visible", "cachee"):
        p = s["par_partie"][partie]
        assert (p["cas_reussis"], p["cas_echoues"], p["taux_reussite"]) == (1, 1, 0.5)


def test_a4_4_un_verdict_hors_des_deux_mots_compte_echoue(tmp_path):
    """A4-4 : un verdict obtenu qui n'est ni `accepte` ni `refuse` compte échoué."""
    m = monter(tmp_path)
    fichier = verdicts(m, "hors", autres={"banc-controleur-004": "peut-etre"})
    s = rejeu.score(visible=m.visible, cache=m.cache, arme=ARME, verdicts=fichier)
    assert (s["cas_reussis"], s["cas_echoues"], s["taux_reussite"]) == (3, 1, 0.75)


def test_a4_4_un_identifiant_inconnu_leve_une_erreur_qui_le_nomme(tmp_path):
    """A4-4 : un identifiant obtenu absent du banc est refusé, et nommé."""
    m = monter(tmp_path)
    fichier = verdicts(m, "inconnu", autres={"banc-controleur-999": "accepte"})
    with pytest.raises((ValueError, KeyError)) as erreur:
        rejeu.score(visible=m.visible, cache=m.cache, arme=ARME, verdicts=fichier)
    assert "banc-controleur-999" in str(erreur.value)


# --------------------------------------------------------------------- A4-5


def test_a4_5_une_doctrine_qui_porte_la_phrase_est_refusee_sans_score_ni_commit(
    tmp_path,
):
    """A4-5 : une doctrine qui porte la phrase construite par le test est refusée, sans score ;
    son rapport dit `ecarte` et la nature du refus, jamais le texte en cause ; elle n'est jamais
    commitée (A4-6, « Impossible »)."""
    m = monter(tmp_path)
    en_place = doctrine(tmp_path / "v1", "v1")
    candidate = doctrine(
        tmp_path / "v2", "v2", {"notes.md": f"Une note.\n{m.phrase}\n"}
    )
    (rapport,) = tenter(m, candidate, trois_sur_quatre(m), en_place=en_place)
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport.get("taux_reussite") is None
    assert rapport["refus"]
    assert rapport["commit_archive"] is None
    assert rapport["boucle"] in ("arreter", "continuer")
    sans_phrase(m.phrase, json.dumps(rapport, ensure_ascii=False))
    assert git(m.archive, "rev-list", "--all").strip() == ""


def test_a4_5_une_doctrine_qui_porte_un_marqueur_est_refusee(tmp_path):
    """A4-5 : une doctrine qui porte `taux_reussite` (un marqueur de `banc.marqueurs`) est
    refusée, sans score."""
    m = monter(tmp_path)
    en_place = doctrine(tmp_path / "v1", "v1")
    candidate = doctrine(
        tmp_path / "v2", "v2", {"astuce.md": "Viser un bon taux_reussite.\n"}
    )
    (rapport,) = tenter(m, candidate, trois_sur_quatre(m), en_place=en_place)
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport.get("taux_reussite") is None
    assert rapport["refus"]


def test_a4_5_une_partie_cachee_sans_phrase_arrete_le_rejeu_sans_rapport(tmp_path):
    """A4-5 : un fil sans phrase (`FilNonArme`) arrête le rejeu en erreur, sans rapport."""
    m = monter(tmp_path)
    (m.cache / ARME / "pieges.txt").unlink()
    candidate = doctrine(tmp_path / "v2", "v2")
    with pytest.raises(fp.FilNonArme):
        jouer(
            m, candidate, trois_sur_quatre(m), en_place=doctrine(tmp_path / "v1", "v1")
        )
    assert rapports(m) == []


@pytest.mark.parametrize("nom", ["outil.py", "outil.sh"])
def test_a4_5_un_outil_trop_long_refuse_la_candidate(tmp_path, nom):
    """A4-5 : un fichier `.py` ou `.sh` de la candidate qui passe
    `amelioration.taille_outil_lignes` lignes (31 lignes, sous la valeur 30) la refuse."""
    m = monter(tmp_path)
    outil = "".join(f"x_{i} = {i}\n" for i in range(31))
    candidate = doctrine(tmp_path / "v2", "v2", {nom: outil})
    (rapport,) = tenter(
        m,
        candidate,
        trois_sur_quatre(m),
        en_place=doctrine(tmp_path / "v1", "v1"),
        regl=reglages(taille_outil_lignes=30),
    )
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport.get("taux_reussite") is None
    assert rapport["refus"]


# --------------------------------------------------------------------- A4-6


def _verifier_forme(rapport: dict, fichier: Path | None = None) -> None:
    assert CHAMPS_DU_RAPPORT <= set(rapport)
    for champ in ("cas_reussis", "cas_echoues", "taux_reussite"):
        assert est_un_nombre(rapport[champ]), champ
    assert rapport["plancher"] is None or est_un_nombre(rapport["plancher"])
    assert EMPREINTE.fullmatch(rapport["version_candidate"])
    assert rapport["version_en_place"] is None or EMPREINTE.fullmatch(
        rapport["version_en_place"]
    )
    assert rapport["boucle"] in ("arreter", "continuer")
    if fichier is not None:
        texte = fichier.read_text(encoding="utf-8")
        for cas in CACHES:
            assert cas not in texte
        for marque in ("DEMANDE-", "PIECES-", "CRITERE-", "PLANCHER-"):
            assert marque not in texte


def test_a4_6_sous_le_plancher_ecarte_et_commite_la_candidate(tmp_path):
    """A4-6 : un taux sous le plancher donne `ecarte`, un commit dont le hash est au rapport, et
    la candidate dans l'arbre de ce commit, sous `<archive>/<arme>/<empreinte>/`. Le rapport
    porte les champs du README et d'A4-6, des comptes en nombres, aucun identifiant de cas
    caché, sous `<banc visible>/<arme>/rejeux/AAAA-MM-JJ-<cible>.json`."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=1.0, plancher=None)
    en_place = doctrine(tmp_path / "v1", "v1")
    candidate = doctrine(tmp_path / "v2", "v2")
    avant = set(rapports(m))
    jouer(m, candidate, trois_sur_quatre(m), en_place=en_place)
    (fichier,) = set(rapports(m)) - avant
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}-grille\.json", fichier.name)
    rapport = json.loads(fichier.read_text(encoding="utf-8"))
    _verifier_forme(rapport, fichier)
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport["taux_reussite"] == 0.75 and rapport["plancher"] == 1.0
    assert (rapport["cas_reussis"], rapport["cas_echoues"]) == (3, 1)
    assert rapport["version_candidate"] != rapport["version_en_place"]
    contenu = arbre(m.archive, rapport["commit_archive"])
    assert f"{ARME}/{rapport['version_candidate']}/doctrine.md" in contenu


def test_a4_6_au_dessus_du_plancher_adopte_et_archive_l_ancienne(tmp_path):
    """A4-6 : une candidate au-dessus du plancher est `adopte` ; la version en place qu'elle
    remplace est copiée sous l'archive et commitée."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=0.5, plancher=None)
    en_place = doctrine(tmp_path / "v1", "v1")
    rapport = jouer_un(
        m, doctrine(tmp_path / "v2", "v2"), trois_sur_quatre(m), en_place=en_place
    )
    _verifier_forme(rapport)
    assert rapport["verdict_banc"] == "adopte"
    assert rapport["plancher"] == 0.5
    contenu = arbre(m.archive, rapport["commit_archive"])
    assert f"{ARME}/{rapport['version_en_place']}/doctrine.md" in contenu


def test_a4_6_un_taux_egal_au_plancher_est_ecarte(tmp_path):
    """A4-6, lu avec l'arbitrage du plancher : « au-dessus du plancher » ; un score égal au
    plancher n'est pas adopté."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=0.75, plancher=None)
    rapport = jouer_un(
        m,
        doctrine(tmp_path / "v2", "v2"),
        trois_sur_quatre(m),
        en_place=doctrine(tmp_path / "v1", "v1"),
    )
    assert rapport["verdict_banc"] == "ecarte"
    assert rapport["plancher"] == 0.75


def test_a4_6_deux_ecartements_gardent_deux_versions_et_deux_rapports(tmp_path):
    """A4-6 : deux écartements laissent les deux versions dans `git ls-files` ; un second rejeu
    du jour ne remplace pas le premier, il prend le suffixe `-2`."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=1.0, plancher=None)
    en_place = doctrine(tmp_path / "v1", "v1")
    avant = set(rapports(m))
    jouer(
        m, doctrine(tmp_path / "v2", "v2"), trois_sur_quatre(m, "a"), en_place=en_place
    )
    (premier,) = set(rapports(m)) - avant
    octets = premier.read_bytes()
    jouer(
        m, doctrine(tmp_path / "v3", "v3"), trois_sur_quatre(m, "b"), en_place=en_place
    )
    (second,) = set(rapports(m)) - avant - {premier}
    jour = premier.name[: len("AAAA-MM-JJ")]
    assert premier.name == f"{jour}-grille.json"
    assert second.name == f"{jour}-grille-2.json"
    assert premier.read_bytes() == octets
    suivis = git(m.archive, "ls-files").split()
    for fichier in (premier, second):
        rapport = json.loads(fichier.read_text(encoding="utf-8"))
        assert rapport["verdict_banc"] == "ecarte"
        assert f"{ARME}/{rapport['version_candidate']}/doctrine.md" in suivis


def test_a4_6_sans_rapport_adopte_la_candidate_est_la_premiere_version(tmp_path):
    """A4-6 : sans rapport `adopte`, la candidate est la première version : `adopte`, plancher
    nul."""
    m = monter(tmp_path)
    rapport = jouer_un(m, doctrine(tmp_path / "v1", "v1"), trois_sur_quatre(m))
    _verifier_forme(rapport)
    assert rapport["verdict_banc"] == "adopte"
    assert rapport["plancher"] is None


@pytest.mark.parametrize(
    "cibles",
    [
        pytest.param([], id="aucune-cible"),
        pytest.param(["Deux Mots"], id="cible-hors-forme"),
    ],
)
def test_a4_6_une_cible_est_un_nom_court_et_il_en_faut_une(tmp_path, cibles):
    """A4-6 : une cible est un nom court (minuscules, chiffres, tirets) ; aucune cible refuse la
    candidate, comme une cible hors forme ; une cible juste la fait jouer."""
    juste = monter(tmp_path / "juste")
    rapport = jouer_un(juste, doctrine(tmp_path / "v1", "v1"), trois_sur_quatre(juste))
    assert est_un_nombre(rapport["taux_reussite"])
    refus = monter(tmp_path / "refus")
    neufs = tenter(
        refus, doctrine(tmp_path / "v1b", "v1"), trois_sur_quatre(refus), cibles=cibles
    )
    assert aucun_score(neufs)


def test_a4_6_la_commande_rejouer_ecrit_le_rapport(tmp_path, monkeypatch, capsys):
    """A4-6 : une commande sous `empire banc` rejoue une candidate à partir de ses verdicts
    obtenus ; elle ne lance rien d'autre que le commit d'archive."""
    m = monter(tmp_path)
    fichier = tmp_path / "empire-rejeu.yaml"
    fichier.write_text(yaml.safe_dump({"amelioration": AMELIORATION}), encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    argv = [
        "banc", "rejouer", "--visible", str(m.visible), "--cache", str(m.cache),
        "--arme", ARME, "--cible", "grille", "--candidate", str(doctrine(tmp_path / "v1", "v1")),
        "--verdicts", str(trois_sur_quatre(m)), "--archive", str(m.archive), "--json",
    ]  # fmt: skip
    rc = main(argv)
    sortie = capsys.readouterr()
    assert rc == 0, sortie.out + sortie.err
    (neuf,) = rapports(m)
    assert json.loads(neuf.read_text(encoding="utf-8"))["verdict_banc"] == "adopte"
    sans_phrase(m.phrase, sortie.out + sortie.err)


# --------------------------------------------------------------------- A4-7


def test_a4_7_un_rapport_sans_plancher_ou_refuse_avant_jeu_ne_compte_pas(tmp_path):
    """A4-7 : un rapport sans plancher, ou refusé avant jeu, n'a pas de gain et ne compte pas ;
    `boucle` vaut `continuer` tant qu'il y a moins de `amelioration.patience` rapports joués."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=0.75, plancher=None)
    ancien(
        m,
        "2026-01-02",
        taux=None,
        plancher=0.75,
        verdict="ecarte",
        refus={"nature": "fil-piege"},
    )
    rapport = jouer_un(
        m,
        doctrine(tmp_path / "v2", "v2"),
        trois_sur_quatre(m),
        en_place=doctrine(tmp_path / "v1", "v1"),
        regl=reglages(patience=2, epsilon=0.02),
    )
    assert rapport["boucle"] == "continuer"


@pytest.mark.parametrize(
    "cible_ancienne, attendu",
    [
        pytest.param("grille", "arreter", id="meme-cible"),
        pytest.param("autre", "continuer", id="autre-cible"),
    ],
)
def test_a4_7_seuls_comptent_les_rapports_de_la_meme_cible(
    tmp_path, cible_ancienne, attendu
):
    """A4-7 : `boucle` lit les derniers rapports joués de la même arme et de la même cible."""
    m = monter(tmp_path)
    ancien(m, "2026-01-01", taux=0.75, plancher=None)
    ancien(
        m,
        "2026-01-02",
        taux=0.75,
        plancher=0.75,
        verdict="ecarte",
        cible=cible_ancienne,
    )
    rapport = jouer_un(
        m,
        doctrine(tmp_path / "v2", "v2"),
        trois_sur_quatre(m),
        en_place=doctrine(tmp_path / "v1", "v1"),
        regl=reglages(patience=2, epsilon=0.02),
    )
    assert rapport["boucle"] == attendu


# --------------------------------------------------------------------- A4-11, R39


def test_r39_amelioration__cibles(tmp_path):
    """A4-11, `amelioration.cibles`. Le même cas : une candidate déclare deux cibles. Valeur 1 :
    refusée, aucun score. Valeur 2 : jouée, rapport écrit (cibles jointes par `+`)."""
    a = monter(tmp_path / "a")
    neufs = tenter(
        a,
        doctrine(tmp_path / "va", "v1"),
        trois_sur_quatre(a),
        cibles=("a", "b"),
        regl=reglages(cibles=1),
    )
    assert aucun_score(neufs)
    b = monter(tmp_path / "b")
    avant = set(rapports(b))
    jouer(
        b,
        doctrine(tmp_path / "vb", "v1"),
        trois_sur_quatre(b),
        cibles=("a", "b"),
        regl=reglages(cibles=2),
    )
    (fichier,) = set(rapports(b)) - avant
    assert fichier.name.endswith("-a+b.json")
    assert est_un_nombre(
        json.loads(fichier.read_text(encoding="utf-8"))["taux_reussite"]
    )


def _plancher_08_puis_07(base: Path) -> Montage:
    m = monter(base)
    ancien(m, "2026-01-01", taux=0.8, plancher=None)
    ancien(m, "2026-01-02", taux=0.7, plancher=0.65)
    return m


def test_r39_amelioration__plancher(tmp_path):
    """A4-11, `amelioration.plancher`. Le même cas : rapports `adopte` à 0,8 puis à 0,7,
    candidate à 0,75. Valeur `meilleure_version` : plancher 0,8, `ecarte`. Une autre chaîne :
    refusée par le code, erreur qui nomme la clé, aucun rapport."""
    a = _plancher_08_puis_07(tmp_path / "a")
    rapport = jouer_un(
        a,
        doctrine(tmp_path / "va2", "v2"),
        trois_sur_quatre(a),
        en_place=doctrine(tmp_path / "va1", "v1"),
        regl=reglages(plancher="meilleure_version"),
    )
    assert rapport["plancher"] == 0.8 and rapport["verdict_banc"] == "ecarte"
    b = _plancher_08_puis_07(tmp_path / "b")
    avant = set(rapports(b))
    with pytest.raises(ValueError) as erreur:
        jouer(
            b,
            doctrine(tmp_path / "vb2", "v2"),
            trois_sur_quatre(b),
            en_place=doctrine(tmp_path / "vb1", "v1"),
            regl=reglages(plancher="version_en_place"),
        )
    assert "amelioration.plancher" in str(erreur.value)
    assert set(rapports(b)) == avant


def _cinq_gains_de_0_01(base: Path) -> Montage:
    """Quatre rapports joués de la cible `grille`, gain 0,01 chacun ; le cinquième sera la
    candidate à 0,75 sur le plancher 0,74, gain 0,01."""
    m = monter(base)
    ancien(m, "2026-01-01", taux=0.70, plancher=None)
    for jour, (taux, plancher) in enumerate(
        ((0.71, 0.70), (0.72, 0.71), (0.73, 0.72), (0.74, 0.73)), start=2
    ):
        ancien(m, f"2026-01-0{jour}", taux=taux, plancher=plancher)
    return m


def test_r39_amelioration__epsilon(tmp_path):
    """A4-11, `amelioration.epsilon`. Le même cas : cinq rapports joués de la même cible, gain
    0,01 chacun ; patience 5. Valeur 0,02 : `arreter`. Valeur 0,0 : `continuer`."""
    for valeur, attendu in ((0.02, "arreter"), (0.0, "continuer")):
        m = _cinq_gains_de_0_01(tmp_path / f"e{valeur}")
        rapport = jouer_un(
            m,
            doctrine(m.base / "v2", "v2"),
            trois_sur_quatre(m),
            en_place=doctrine(m.base / "v1", "v1"),
            regl=reglages(epsilon=valeur, patience=5),
        )
        assert rapport["verdict_banc"] == "adopte"
        assert rapport["boucle"] == attendu, valeur


def _deux_gains_nuls(base: Path) -> Montage:
    """Un rapport joué de gain 0 ; la candidate, égale au plancher 0,75, en fera un second."""
    m = monter(base)
    ancien(m, "2026-01-01", taux=0.75, plancher=None)
    ancien(m, "2026-01-02", taux=0.75, plancher=0.75, verdict="ecarte")
    return m


def test_r39_amelioration__patience(tmp_path):
    """A4-11, `amelioration.patience`. Le même cas : deux rapports joués, gain 0 chacun ;
    epsilon 0,02. Valeur 5 : `continuer`. Valeur 2 : `arreter`."""
    for valeur, attendu in ((5, "continuer"), (2, "arreter")):
        m = _deux_gains_nuls(tmp_path / f"p{valeur}")
        rapport = jouer_un(
            m,
            doctrine(m.base / "v2", "v2"),
            trois_sur_quatre(m),
            en_place=doctrine(m.base / "v1", "v1"),
            regl=reglages(patience=valeur, epsilon=0.02),
        )
        assert rapport["boucle"] == attendu, valeur


def test_r39_amelioration__taille_outil_lignes(tmp_path):
    """A4-11, `amelioration.taille_outil_lignes`. Le même cas : une candidate porte un `.py` de
    50 lignes. Valeur 30 : refusée (outil). Valeur 100 : jouée."""
    outil = "".join(f"x_{i} = {i}\n" for i in range(50))
    a = monter(tmp_path / "a")
    (rapport,) = tenter(
        a,
        doctrine(tmp_path / "va", "v2", {"outil.py": outil}),
        trois_sur_quatre(a),
        en_place=doctrine(tmp_path / "va1", "v1"),
        regl=reglages(taille_outil_lignes=30),
    )
    assert rapport["verdict_banc"] == "ecarte" and rapport.get("taux_reussite") is None
    assert rapport["refus"]
    b = monter(tmp_path / "b")
    rapport = jouer_un(
        b,
        doctrine(tmp_path / "vb", "v2", {"outil.py": outil}),
        trois_sur_quatre(b),
        en_place=doctrine(tmp_path / "vb1", "v1"),
        regl=reglages(taille_outil_lignes=100),
    )
    assert est_un_nombre(rapport["taux_reussite"]) and not rapport["refus"]
