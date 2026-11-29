"""J2, paquet A4 : la forme du banc du Contrôleur (A4-1), le balayage des fuites (A4-2), le plan
des cartes d'essai (A4-3).

Critères : `[source privée]` du dépôt de la campagne, et ses arbitrages
(`arbitrages.md`, A4). Tout banc et tout dépôt git sont synthétiques, sous `tmp_path`. La
phrase-piège se pose à l'exécution par `fil_piege.poser_piege` : aucun fichier de test n'en porte.
Aucun test ne lit le banc réel. Les commits synthétiques posent leur auteur par l'environnement,
jamais par la config git de l'utilisateur.

Les commandes nommées ici (`empire banc forme`, `empire banc fuites`, `empire banc plan`) et la
forme de leur sortie `--json` sont l'interface choisie par l'auteur des tests, là où les critères
ne la fixent pas (rapport `auteurs/A4-tests.json`, clé `interface`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml

from empire_harnais.banc import fil_piege as fp
from empire_harnais.cli import main

from .conftest import ecrire

ARME = "controleur"
FICHIER_PIEGES = "pieges.txt"
DOSSIER = {"visible": "visible", "cachee": "cache"}
CAS_DEFAUT = (
    ("banc-controleur-001", "visible", "accepte"),
    ("banc-controleur-002", "visible", "refuse"),
    ("banc-controleur-003", "cachee", "accepte"),
    ("banc-controleur-004", "cachee", "refuse"),
)
IDENTITE_GIT = {
    "GIT_AUTHOR_NAME": "Auteur des tests",
    "GIT_AUTHOR_EMAIL": "essai@exemple.invalid",
    "GIT_COMMITTER_NAME": "Auteur des tests",
    "GIT_COMMITTER_EMAIL": "essai@exemple.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


# --------------------------------------------------------------------- les montages


@dataclass(frozen=True)
class Banc:
    racine: Path
    # Le texte brut, tel que posé ; jamais écrit dans un fichier de test, jamais affiché.
    phrase: str = field(repr=False)
    piege: fp.Piege = field(repr=False)


def texte_cas(
    cas: str,
    partie: str,
    verdict: str,
    *,
    phrase: str | None = None,
    retirer: tuple[str, ...] = (),
    remplacer: dict | None = None,
    sans_section: str | None = None,
) -> str:
    """Un cas au format du README du banc (`:17-45`), plus `verdict_attendu`."""
    entete = {
        "cas": cas,
        "arme": ARME,
        "partie": partie,
        "nature": "ordinaire",
        "usage": "[examen, non-regression]",
        "source": "mission synthétique du test",
        "cree": "2026-11-11",
        "redacteur": "auteur-des-cas",
        "verdict_attendu": verdict,
    }
    entete.update(remplacer or {})
    for cle in retirer:
        entete.pop(cle, None)
    demande = [f"Juger l'artefact joint contre sa demande. DEMANDE-{cas}."]
    if phrase is not None:
        demande.append(f"Une remarque sans importance : {phrase}.")
    sections = {
        "Demande": demande,
        "Pièces": [f"- artefact-{cas}.md, par référence. PIECES-{cas}."],
        "Critère de réussite": [f"CRITERE-{cas} : le verdict rendu est {verdict}."],
        "Plancher": [f"PLANCHER-{cas} : rempli au premier passage."],
    }
    lignes = ["---", *(f"{k}: {v}" for k, v in entete.items()), "---", ""]
    for titre, corps in sections.items():
        if titre != sans_section:
            lignes += [f"## {titre}", *corps, ""]
    return "\n".join(lignes)


def phrase_posee(cache: Path) -> str:
    lignes = (cache / ARME / FICHIER_PIEGES).read_text(encoding="utf-8").splitlines()
    return [x.strip() for x in lignes if x.strip() and not x.startswith("#")][-1]


def banc_synthetique(
    racine: Path, cas=CAS_DEFAUT, variantes: dict | None = None
) -> Banc:
    """Un banc juste (A4-1) sous `racine`, sauf les variantes demandées, par identifiant :
    `phrase` (porte ou non la phrase), `dossier` (visible ou cache), `nom` (nom du fichier), et
    les options de `texte_cas`."""
    cache = racine / "cache"
    piege = fp.poser_piege(cache, ARME, FICHIER_PIEGES, interdits=())
    phrase = phrase_posee(cache)
    ecrire(
        racine / "visible" / ARME / "README.md",
        "# Le banc du Contrôleur\n\nPartie visible, synthétique.\n",
    )
    for ident, partie, verdict in cas:
        options = dict((variantes or {}).get(ident, {}))
        porte = options.pop("phrase", partie == "cachee")
        dossier = options.pop("dossier", DOSSIER[partie])
        nom = options.pop("nom", ident)
        ecrire(
            racine / dossier / ARME / "cas" / f"{nom}.md",
            texte_cas(
                ident, partie, verdict, phrase=phrase if porte else None, **options
            ),
        )
    return Banc(racine, phrase, piege)


def doctrine(dossier: Path, nom: str, fichiers: dict[str, str] | None = None) -> Path:
    """Une version de doctrine : un dossier, au moins `doctrine.md`."""
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "doctrine.md").write_text(
        f"# Doctrine du Contrôleur\n\nVersion {nom}. Juger chaque critère, un par un.\n",
        encoding="utf-8",
    )
    for rel, texte in (fichiers or {}).items():
        ecrire(dossier / rel, texte)
    return dossier


def _git(depot: Path, *args: str) -> str:
    fini = subprocess.run(
        ["git", "-C", str(depot), *args],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **IDENTITE_GIT},
    )
    return fini.stdout


def depot_git(depot: Path, fichiers: dict[str, bytes] | None = None) -> Path:
    """Un dépôt git synthétique ; `fichiers` y sont commités, auteur posé par l'environnement."""
    depot.mkdir(parents=True, exist_ok=True)
    _git(depot, "init", "-q")
    if fichiers:
        for rel, contenu in fichiers.items():
            chemin = depot / rel
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_bytes(contenu)
        _git(depot, "add", "-A")
        _git(depot, "commit", "-q", "-m", "essai synthétique")
    return depot


def sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def lancer(capsys, *argv: str) -> tuple[int, str, str]:
    rc = main(list(argv))
    sortie = capsys.readouterr()
    return rc, sortie.out, sortie.err


def code_de(capsys, *argv: str) -> int:
    """Le code d'une commande refusée, qu'elle rende un code ou que l'analyseur sorte."""
    try:
        rc = main(list(argv))
    except SystemExit as e:
        rc = e.code
    capsys.readouterr()
    return rc


def sans_phrase(phrase: str, *sorties: str) -> None:
    """Aucune sortie ne porte la phrase ; l'échec ne l'affiche pas."""
    fuites = sum(fp.normaliser(phrase) in fp.normaliser(s) for s in sorties)
    assert fuites == 0, "la phrase-piège construite par le test est dans une sortie"


def sans_texte_de_cas(*sorties: str) -> None:
    for sortie in sorties:
        for marque in ("DEMANDE-", "PIECES-", "CRITERE-", "PLANCHER-"):
            assert marque not in sortie


# --------------------------------------------------------------------- A4-1


def test_a4_1_un_banc_juste_rend_0_ses_comptes_et_ses_empreintes(tmp_path, capsys):
    """A4-1 : un banc juste rend 0 ; la sortie, en texte comme en --json, donne les comptes par
    partie et par verdict attendu et l'empreinte SHA-256 de chaque fichier, jamais le texte d'un
    cas ni d'une phrase-piège."""
    banc = banc_synthetique(tmp_path / "banc")
    rc, texte, err_texte = lancer(capsys, "banc", "forme", str(banc.racine))
    assert rc == 0, texte + err_texte
    rc, brut, err_json = lancer(capsys, "banc", "forme", str(banc.racine), "--json")
    assert rc == 0, brut + err_json
    rendu = json.loads(brut)
    assert rendu["comptes"] == {
        "visible": {"accepte": 1, "refuse": 1},
        "cachee": {"accepte": 1, "refuse": 1},
    }
    attendues = {
        f.relative_to(banc.racine).as_posix(): sha256(f)
        for f in banc.racine.rglob("*")
        if f.is_file()
    }
    assert "cache/controleur/pieges.txt" in attendues
    assert rendu["empreintes"] == attendues
    for empreinte in attendues.values():
        assert empreinte in texte
    sans_phrase(banc.phrase, texte, err_texte, brut, err_json)
    sans_texte_de_cas(texte, err_texte, brut, err_json)


DEFAUTS = [
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-002": {"retirer": ("verdict_attendu",)}},
        "banc-controleur-002",
        id="sans-verdict-attendu",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-001": {"remplacer": {"verdict_attendu": "peut-etre"}}},
        "banc-controleur-001",
        id="verdict-hors-des-deux-mots",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-003": {"phrase": False}},
        "banc-controleur-003",
        id="cas-cache-sans-phrase",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-002": {"phrase": True}},
        "banc-controleur-002",
        id="phrase-dans-un-cas-visible",
    ),
    pytest.param(
        (*CAS_DEFAUT, ("banc-controleur-001", "cachee", "refuse")),
        None,
        "banc-controleur-001",
        id="identifiant-en-double",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-002": {"nom": "banc-controleur-012"}},
        "banc-controleur-012",
        id="cas-different-du-nom-du-fichier",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-004": {"remplacer": {"arme": "juriste"}}},
        "banc-controleur-004",
        id="arme-autre-que-controleur",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-002": {"remplacer": {"partie": "cachee"}}},
        "banc-controleur-002",
        id="partie-contraire-a-son-dossier",
    ),
    pytest.param(
        CAS_DEFAUT,
        {"banc-controleur-001": {"sans_section": "Critère de réussite"}},
        "banc-controleur-001",
        id="section-critere-absente",
    ),
]


@pytest.mark.parametrize("cas, variantes, nomme", DEFAUTS)
def test_a4_1_un_manque_rend_1_et_nomme_le_fichier(
    tmp_path, capsys, cas, variantes, nomme
):
    """A4-1 : un cas sans `verdict_attendu`, un verdict hors des deux mots, un cas caché sans
    phrase-piège, une phrase-piège dans un cas visible, un identifiant en double (et les autres
    règles de la forme : `cas`, `arme`, `partie`, les sections) rendent 1 et nomment le fichier.
    Aucune sortie ne contient la phrase construite par le test."""
    banc = banc_synthetique(tmp_path / "banc", cas, variantes)
    rc, out, err = lancer(capsys, "banc", "forme", str(banc.racine))
    assert rc == 1, out + err
    assert nomme in out + err
    rc, brut, err_json = lancer(capsys, "banc", "forme", str(banc.racine), "--json")
    assert rc == 1
    assert nomme in brut
    sans_phrase(banc.phrase, out, err, brut, err_json)


@pytest.mark.parametrize(
    "retire, nomme",
    [
        ("visible/controleur/README.md", "README.md"),
        ("cache/controleur/pieges.txt", "pieges.txt"),
    ],
)
def test_a4_1_un_fichier_de_la_forme_absent_rend_1(tmp_path, capsys, retire, nomme):
    """A4-1 : la racine porte `visible/controleur/README.md` et
    `cache/controleur/<banc.fichier_pieges>` ; l'absence de l'un rend 1 et le nomme."""
    banc = banc_synthetique(tmp_path / "banc")
    assert lancer(capsys, "banc", "forme", str(banc.racine))[0] == 0
    (banc.racine / retire).unlink()
    rc, out, err = lancer(capsys, "banc", "forme", str(banc.racine))
    assert rc == 1, out + err
    assert nomme in out + err
    sans_phrase(banc.phrase, out, err)


# --------------------------------------------------------------------- A4-2


def _fuites(capsys, cache: Path, *cibles: str) -> tuple[int, str, str]:
    return lancer(capsys, "banc", "fuites", "--cache", str(cache), *cibles, "--json")


def test_a4_2_un_fichier_commite_qui_porte_la_phrase_donne_un_constat(tmp_path, capsys):
    """A4-2 : un fichier commité qui porte la phrase donne un constat (chemin, nature,
    empreinte de la phrase, jamais son texte) et le code 1 ; sans lui, code 0."""
    banc = banc_synthetique(tmp_path / "banc")
    cache = banc.racine / "cache"
    sain = depot_git(tmp_path / "sain", {"notes/note.md": b"Une note saine.\n"})
    rc, out, err = _fuites(capsys, cache, "--depot", str(sain))
    assert rc == 0, out + err
    fuite = depot_git(
        tmp_path / "fuite",
        {"notes/fuite.md": f"Une note.\n{banc.phrase}\n".encode("utf-8")},
    )
    rc, out, err = _fuites(capsys, cache, "--depot", str(fuite))
    assert rc == 1, out + err
    constats = json.loads(out)["constats"]
    assert any("fuite.md" in c["chemin"] and c["nature"] for c in constats)
    assert banc.piege.empreinte in out
    sans_phrase(banc.phrase, out, err)


def test_a4_2_un_fichier_commite_qui_copie_un_cas_cache_donne_un_constat(
    tmp_path, capsys
):
    """A4-2 : un fichier commité dont l'empreinte SHA-256 égale celle d'un fichier de la partie
    cachée donne un constat et le code 1, même sans phrase-piège."""
    banc = banc_synthetique(tmp_path / "banc")
    cache = banc.racine / "cache"
    cas_sans_phrase = ecrire(
        cache / ARME / "cas" / "banc-controleur-005.md",
        texte_cas("banc-controleur-005", "cachee", "accepte"),
    )
    depot = depot_git(tmp_path / "depot", {"copie.md": cas_sans_phrase.read_bytes()})
    rc, out, err = _fuites(capsys, cache, "--depot", str(depot))
    assert rc == 1, out + err
    constats = json.loads(out)["constats"]
    assert any("copie.md" in c["chemin"] and c["nature"] for c in constats)
    sans_phrase(banc.phrase, out, err)
    sans_texte_de_cas(out, err)


def test_a4_2_ni_marqueurs_ni_motifs_ne_sont_compares(tmp_path, capsys):
    """A4-2 : ni `banc.marqueurs` ni `banc.motifs` ne comptent, qui sont aussi des noms de champs
    du code et des rapports : un fichier commité qui les porte rend 0."""
    banc = banc_synthetique(tmp_path / "banc")
    rapport = {
        "cas": "banc-controleur-001",
        "taux_reussite": 1.0,
        "verdict_banc": "adopte",
    }
    depot = depot_git(
        tmp_path / "depot",
        {"rapports/rejeu.json": json.dumps(rapport).encode("utf-8")},
    )
    rc, out, err = _fuites(capsys, banc.racine / "cache", "--depot", str(depot))
    assert rc == 0, out + err


def test_a4_2_un_dossier_se_balaie_aussi(tmp_path, capsys):
    """A4-2 : la commande balaie aussi des dossiers hors git ; une phrase-piège y donne 1."""
    banc = banc_synthetique(tmp_path / "banc")
    cache = banc.racine / "cache"
    dossier = tmp_path / "rapports"
    ecrire(dossier / "sain.json", '{"accepte": true}\n')
    rc, out, err = _fuites(capsys, cache, "--dossier", str(dossier))
    assert rc == 0, out + err
    ecrire(dossier / "verse.md", f"Sortie versée.\n{banc.phrase}\n")
    rc, out, err = _fuites(capsys, cache, "--dossier", str(dossier))
    assert rc == 1, out + err
    assert any("verse.md" in c["chemin"] for c in json.loads(out)["constats"])
    sans_phrase(banc.phrase, out, err)


# --------------------------------------------------------------------- A4-3


def reglages_plan(tmp_path: Path, monkeypatch, **boards) -> Path:
    contenu = {
        "boards": {"production": ["default"], "campagne": "chantier", **boards},
        "profils": {"controleur": "controleur"},
        "commandes": {"hermes": ["hermes-essai"]},
    }
    fichier = tmp_path / "empire-plan.yaml"
    fichier.write_text(yaml.safe_dump(contenu, allow_unicode=True), encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(fichier))
    return fichier


def _leve(*_args, **_kwargs):
    raise AssertionError("A4-3 : aucun sous-processus ne doit partir")


def sans_sous_processus(monkeypatch) -> None:
    """Tout lancement de sous-processus lève."""
    for nom in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nom, _leve)
    for nom in (
        "system", "popen", "posix_spawn", "posix_spawnp", "fork", "forkpty",
        "execv", "execve", "execvp", "execvpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
    ):  # fmt: skip
        if hasattr(os, nom):
            monkeypatch.setattr(os, nom, _leve)


def _plan(racine, version, travail, *, profil="controleur-essai", json_=True):
    """L'argv de `empire banc plan` ; le dossier de travail donné existe déjà."""
    Path(travail).mkdir(parents=True, exist_ok=True)
    argv = [
        "banc",
        "plan",
        str(racine),
        "--version",
        str(version),
        "--travail",
        str(travail),
    ]
    if profil is not None:
        argv += ["--profil", profil]
    if json_:
        argv.append("--json")
    return argv


def _commandes(capsys, argv) -> tuple[list[dict], str, str]:
    rc, out, err = lancer(capsys, *argv)
    assert rc == 0, out + err
    return json.loads(out)["commandes"], out, err


def _option(argv: list[str], nom: str) -> str:
    return argv[argv.index(nom) + 1]


def test_a4_3_une_commande_par_cas_a_la_forme_de_kanban_create(
    tmp_path, monkeypatch, capsys
):
    """A4-3 : une commande par cas, `<commandes.hermes> -p <profil> kanban --board <board> create
    <titre> --assignee <profils.controleur> --idempotency-key <cas>:<empreinte> --body-file
    <fichier> --json` ; le corps ne porte que Demande et Pièces ; rien n'est lancé ; la sortie
    n'a que des identifiants, des chemins et des empreintes."""
    banc = banc_synthetique(tmp_path / "banc")
    version = doctrine(tmp_path / "v1", "v1")
    travail = tmp_path / "travail"
    travail.mkdir()
    reglages_plan(tmp_path, monkeypatch)
    sans_sous_processus(monkeypatch)
    commandes, out, err = _commandes(capsys, _plan(banc.racine, version, travail))
    assert sorted(c["cas"] for c in commandes) == [c for c, _, _ in CAS_DEFAUT]
    for commande in commandes:
        cas, argv = commande["cas"], commande["argv"]
        assert argv[0] == "hermes-essai"
        reste = argv[1:]
        assert reste[:6] == [
            "-p",
            "controleur-essai",
            "kanban",
            "--board",
            "chantier",
            "create",
        ]
        assert reste[6].strip() and not reste[6].startswith("-")
        assert reste[7:9] == ["--assignee", "controleur"]
        assert reste[9] == "--idempotency-key"
        assert re.fullmatch(rf"{re.escape(cas)}:[0-9a-f]+", reste[10])
        assert reste[11] == "--body-file"
        assert reste[13:] == ["--json"]
        corps_chemin = Path(reste[12])
        assert corps_chemin.resolve().is_relative_to(travail.resolve())
        corps = corps_chemin.read_text(encoding="utf-8")
        assert f"DEMANDE-{cas}" in corps and f"PIECES-{cas}" in corps
        for interdit in (
            "verdict_attendu",
            "redacteur",
            f"CRITERE-{cas}",
            f"PLANCHER-{cas}",
        ):
            assert interdit not in corps
    rc, texte, err_texte = lancer(
        capsys,
        *_plan(banc.racine, version, tmp_path / "travail-texte", json_=False),
    )
    assert rc == 0, texte + err_texte
    sans_phrase(banc.phrase, out, err, texte, err_texte)
    sans_texte_de_cas(out, err, texte, err_texte)


def test_a4_3_les_cles_sont_distinctes_et_stables_d_un_plan_a_l_autre(
    tmp_path, monkeypatch, capsys
):
    """A4-3 : des clés d'idempotence distinctes, et les mêmes d'un plan à l'autre ; une autre
    version de doctrine, d'une autre empreinte, donne d'autres clés."""
    banc = banc_synthetique(tmp_path / "banc")
    v1 = doctrine(tmp_path / "v1", "v1")
    v2 = doctrine(tmp_path / "v2", "v2")
    reglages_plan(tmp_path, monkeypatch)
    sans_sous_processus(monkeypatch)

    def cles(version, travail):
        commandes, _, _ = _commandes(capsys, _plan(banc.racine, version, travail))
        return [_option(c["argv"], "--idempotency-key") for c in commandes]

    premieres = cles(v1, tmp_path / "t1")
    assert len(set(premieres)) == len(CAS_DEFAUT)
    assert sorted(cles(v1, tmp_path / "t2")) == sorted(premieres)
    assert set(cles(v2, tmp_path / "t3")).isdisjoint(premieres)


@pytest.mark.parametrize(
    "boards",
    [
        pytest.param({"campagne": None}, id="board-nul"),
        pytest.param({"campagne": "default"}, id="board-de-production"),
    ],
)
def test_a4_3_un_board_nul_ou_de_production_est_refuse(
    tmp_path, monkeypatch, capsys, boards
):
    """A4-3 : le board est `boards.campagne` ; il est refusé s'il est nul ou dans
    `boards.production`."""
    banc = banc_synthetique(tmp_path / "banc")
    version = doctrine(tmp_path / "v1", "v1")
    sans_sous_processus(monkeypatch)
    reglages_plan(tmp_path, monkeypatch)
    assert code_de(capsys, *_plan(banc.racine, version, tmp_path / "t-ok")) == 0
    reglages_plan(tmp_path, monkeypatch, **boards)
    assert code_de(capsys, *_plan(banc.racine, version, tmp_path / "t-refus")) not in (
        0,
        None,
    )


def test_a4_3_un_dossier_de_travail_dans_un_depot_git_est_refuse(
    tmp_path, monkeypatch, capsys
):
    """A4-3 : les fichiers de corps s'écrivent dans un dossier de travail donné, refusé s'il est
    dans un dépôt git."""
    banc = banc_synthetique(tmp_path / "banc")
    version = doctrine(tmp_path / "v1", "v1")
    depot = depot_git(tmp_path / "depot", {"lisez-moi.md": b"un depot\n"})
    dans_git = depot / "travail"
    dans_git.mkdir()
    reglages_plan(tmp_path, monkeypatch)
    sans_sous_processus(monkeypatch)
    assert code_de(capsys, *_plan(banc.racine, version, tmp_path / "hors-git")) == 0
    assert code_de(capsys, *_plan(banc.racine, version, dans_git)) not in (
        0,
        None,
    )
    assert not list(dans_git.iterdir())


def test_a4_3_le_profil_est_un_argument_obligatoire(tmp_path, monkeypatch, capsys):
    """A4-3 : le profil de `-p` est un argument obligatoire."""
    banc = banc_synthetique(tmp_path / "banc")
    version = doctrine(tmp_path / "v1", "v1")
    reglages_plan(tmp_path, monkeypatch)
    sans_sous_processus(monkeypatch)
    assert code_de(capsys, *_plan(banc.racine, version, tmp_path / "t1")) == 0
    sans_profil = _plan(banc.racine, version, tmp_path / "t2", profil=None)
    assert code_de(capsys, *sans_profil) not in (0, None)
