"""H4-7 (PO-3, DO-P8) : les Dockerfiles du Juriste et du Trésorier au harnais.

Spécification : [source privée], H4-7. Tests
d'acceptation de l'auteur neuf de la correction H4, écrits avant le code ; le soldat ne les
récrit pas. Aucun test ne bâtit ni ne lance une image : la construction est le geste AS21 de
le Monarque, écrit en tête de chaque Dockerfile.

Les faits relevés par l'auteur le 19/11 :
- pymupdf 1.28.2 : la version que Hermes porte aujourd'hui
  (`hermes-agent/venv/lib/python3.11/site-packages/pymupdf-1.28.2.dist-info`) ;
- hledger 1.52.3 : la page de la version (github.com/simonmichael/hledger/releases/tag/1.52.3)
  porte quatre archives, `hledger-linux-x64.tar.gz`, `hledger-mac-arm64.tar.gz`,
  `hledger-mac-x64.tar.gz`, `hledger-windows-x64.zip` : aucune archive Linux arm64. L'hôte est en
  arm64 : l'image du Trésorier se déclare `--platform=linux/amd64`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

HARNAIS = Path(__file__).resolve().parents[2]
DOCKER = HARNAIS / "docker"
IMAGES = {"juriste": "empire-juriste", "tresorier": "empire-tresorier"}
PYMUPDF = "1.28.2"
HLEDGER = "1.52.3"
ARCHIVE_HLEDGER = "hledger-linux-x64.tar.gz"
# python:3.13-slim épinglé : par condensé, ou par une version de correctif.
BASE_EPINGLEE = re.compile(
    r"^python:(3\.13-slim(-[a-z]+)?@sha256:[0-9a-f]{64}"
    r"|3\.13\.\d+-slim(-[a-z]+)?(@sha256:[0-9a-f]{64})?)$"
)
NOMS_DE_SECRET = re.compile(
    r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PISTE_|OPENROUTER|API_)", re.I
)


def _dockerfile(g: str) -> Path:
    chemin = DOCKER / g / "Dockerfile"
    if not chemin.is_file():
        pytest.fail(f"PO-3 : {chemin.relative_to(HARNAIS)} absent")
    return chemin


def _instructions(texte: str) -> list[tuple[str, str]]:
    """(MOT, reste) de chaque instruction, les lignes continuées par « \\ » jointes."""
    sortie, courante = [], ""
    for ligne in texte.splitlines():
        brute = ligne.strip()
        if not courante and (not brute or brute.startswith("#")):
            continue
        courante += " " + brute.rstrip("\\").strip()
        if not brute.endswith("\\"):
            mot, _, reste = courante.strip().partition(" ")
            sortie.append((mot.upper(), reste.strip()))
            courante = ""
    return sortie


def _tete(texte: str) -> list[str]:
    """Les lignes de commentaire avant la première instruction."""
    tete = []
    for ligne in texte.splitlines():
        if ligne.strip() and not ligne.lstrip().startswith("#"):
            break
        tete.append(ligne)
    return tete


def _from(texte: str) -> tuple[list[str], str]:
    """(options, image) de l'unique FROM : une seule étape."""
    (ligne,) = [r for m, r in _instructions(texte) if m == "FROM"]
    mots = ligne.split()
    images = [x for x in mots if not x.startswith("--")]
    return [x for x in mots if x.startswith("--")], images[0]


@pytest.mark.parametrize("g", sorted(IMAGES))
def test_h4_7_l_image_part_de_python_3_13_slim_epinglee(g):
    """H4-7 : une seule étape, `FROM python:3.13…-slim` épinglée (condensé ou version de
    correctif), jamais `latest` ni l'étiquette mouvante seule. Rouge au 19/11 : absent."""
    texte = _dockerfile(g).read_text(encoding="utf-8")
    _, image = _from(texte)
    assert BASE_EPINGLEE.match(image), image


@pytest.mark.parametrize("g", sorted(IMAGES))
def test_h4_7_aucun_secret_aucun_chemin_hors_du_harnais(g):
    """H4-7 : ni ARG ni ENV à nom de secret, aucun ADD, chaque COPY d'un chemin relatif du
    dossier de l'image, sans « .. » ; aucun chemin de l'hôte. Rouge au 19/11 : absent."""
    chemin = _dockerfile(g)
    texte = chemin.read_text(encoding="utf-8")
    assert "/Users/" not in texte and "~/" not in texte
    fautes = []
    for mot, reste in _instructions(texte):
        if mot in ("ARG", "ENV") and NOMS_DE_SECRET.search(reste.split("=")[0]):
            fautes.append(f"{mot} {reste}")
        if mot == "ADD":
            fautes.append(f"ADD {reste} : un COPY ou un RUN attendu")
        if mot == "COPY":
            sources = [x for x in reste.split()[:-1] if not x.startswith("--")]
            for s in sources:
                if s.startswith(("/", "~")) or ".." in Path(s).parts:
                    fautes.append(f"COPY {s} : hors du harnais")
                elif not (chemin.parent / s).exists():
                    fautes.append(f"COPY {s} : absent du dossier de l'image")
    assert fautes == []


@pytest.mark.parametrize("g", sorted(IMAGES))
def test_h4_7_la_ligne_de_construction_est_en_tete(g):
    """H4-7 (AS21) : un commentaire de tête porte la ligne `docker build` du Monarque, avec
    l'étiquette `empire-<général>:<douze premiers signes du commit jugé>`, tirée du commit et non
    écrite en dur. Rouge au 19/11 : absent."""
    tete = _tete(_dockerfile(g).read_text(encoding="utf-8"))
    construites = [x for x in tete if "docker build" in x]
    assert construites, "aucune ligne docker build en tête"
    etiquette = re.compile(rf"-t\s+\"?{IMAGES[g]}:(\$\S+|<[^>]+>)")
    assert any(etiquette.search(x) for x in construites), construites
    texte_tete = "\n".join(tete)
    assert re.search(r"douze|12", texte_tete), (
        "les douze signes du commit ne sont pas dits"
    )
    assert f"docker/{g}" in texte_tete
    assert not re.search(rf"{IMAGES[g]}:(latest|[0-9a-f]{{12}}\b)", texte_tete)


def test_h4_7_le_juriste_porte_pymupdf_epingle():
    """H4-7 : `pymupdf==1.28.2` installé par pip, sans autre paquet non épinglé. Rouge au
    19/11 : absent."""
    texte = _dockerfile("juriste").read_text(encoding="utf-8")
    runs = " ".join(r for m, r in _instructions(texte) if m == "RUN")
    assert re.search(rf"\bpymupdf=={re.escape(PYMUPDF)}\b", runs, re.I), runs
    installes = re.findall(r"pip3? install ([^;&|]+)", runs)
    paquets = [x for bloc in installes for x in bloc.split() if not x.startswith("-")]
    assert paquets and all("==" in x for x in paquets), paquets


def test_h4_7_le_tresorier_porte_hledger_1_52_3_en_amd64():
    """H4-7 : `FROM --platform=linux/amd64`, l'archive Linux x64 de hledger 1.52.3 tirée de la
    page de la version, et `hledger` dans le PATH de l'image. Rouge au 19/11 : absent."""
    texte = _dockerfile("tresorier").read_text(encoding="utf-8")
    options, _ = _from(texte)
    assert "--platform=linux/amd64" in options, options
    runs = " ".join(r for m, r in _instructions(texte) if m == "RUN")
    url = (
        f"github.com/simonmichael/hledger/releases/download/{HLEDGER}/{ARCHIVE_HLEDGER}"
    )
    assert url in runs, runs
    assert "hledger --version" in runs, (
        "l'image ne vérifie pas son hledger à la construction"
    )
