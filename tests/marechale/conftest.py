"""Les aides des tests d'A1 : la racine du harnais, une copie d'empire.yaml où une seule clé
change, la SOUL livrée et ses sections, et `jouer`, qui lance `main` du module.

Le module `empire_harnais.marechale` s'importe dans les aides, jamais en tête de fichier : tant
qu'il manque, chaque test échoue seul, et la collecte de `tests/config` n'est pas interrompue.
"""

from __future__ import annotations

import importlib
import itertools
import re
from pathlib import Path

import pytest
import yaml

RACINE = Path(__file__).resolve().parents[2]
EMPIRE = RACINE / "empire.yaml"
MODULE = RACINE / "src" / "empire_harnais" / "marechale"
PROFIL = RACINE / "profils" / "default"
SOUL = PROFIL / "SOUL.md"
DESCRIPTION = PROFIL / "description.md"
SKILL = PROFIL / "skills" / "empire" / "marechale"
DOC = RACINE / "docs" / "marechale.md"

# A1-1 : les huit titres de niveau 2, dans cet ordre.
TITRES = (
    "## Mon rôle",
    "## Ce que je ne fais jamais",
    "## Mes outils",
    "## Le classement",
    "## Le routage des cartes",
    "## La règle de la Maréchale",
    "## Les niveaux d'alerte",
    "## L'index de mes skills",
)

# Les clés de R39 d'A1 (carte.json, paquets.A1.cles_R39), moins `monarque` : V2-7 la retire
# du rendu ; son essai à deux valeurs est celui de `principal.titre` (V27-11).
# `modeles.carte_sensible` en sort aussi : D-7 la retire du rendu (la revue adverse).
CLES_R39 = (
    "organisation.contexte_soul_pages",
    "organisation.outils_noyau",
    "organisation.outils_permanents_max",
    "boards.campagne",
    "organisation.salons",
    "organisation.resume_soldat_tokens",
    "organisation.sorties_synthese",
    "organisation.marechale_seuil",
)
# A1-10 : les destinations des niveaux se lisent dans ces trois clés (leurs essais sont à A2).
CLES_ALERTES = ("alertes.discord", "alertes.briefing", "alertes.registre")
# Les clés que le rendu lit, donc qu'il exige (A1-1).
CLES_DU_RENDU = CLES_R39 + CLES_ALERTES

_RIEN = object()
# L'espace, l'espace insécable et l'espace fine insécable, entre les groupes d'un nombre.
_SEPARATEURS = "[ " + chr(0xA0) + chr(0x202F) + "]"


# ---------------------------------------------------------------- empire.yaml


def lire_empire() -> dict:
    """L'exemple du harnais, tel que le lit PyYAML (même résolution que le chargeur)."""
    return yaml.safe_load(EMPIRE.read_text(encoding="utf-8"))


def valeur_empire(cle: str):
    """La valeur d'une clé pointée dans l'exemple du harnais."""
    noeud = lire_empire()
    for part in cle.split("."):
        noeud = noeud[part]
    return noeud


def _poser(donnees: dict, cle: str, valeur) -> None:
    *parents, feuille = cle.split(".")
    noeud = donnees
    for part in parents:
        noeud = noeud.setdefault(part, {})
    noeud[feuille] = valeur


def _retirer(donnees: dict, cle: str) -> None:
    *parents, feuille = cle.split(".")
    noeud = donnees
    for part in parents:
        noeud = noeud[part]
    del noeud[feuille]


@pytest.fixture(autouse=True)
def sans_environnement_reel(monkeypatch, tmp_path):
    """Isole chaque test de la machine : ni empire.yaml réel, ni dossier personnel réel."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def copie_empire(tmp_path):
    """Écrit sous tmp_path une copie d'empire.yaml du harnais où seule une clé change.

    `copie_empire()` : la copie telle quelle ; `copie_empire(cle, valeur)` : la clé posée à
    cette valeur ; `copie_empire(cle, retirer=True)` : la clé retirée. Chaque appel rend un
    fichier neuf."""
    compteur = itertools.count(1)
    dossier = tmp_path / "copies"

    def _copie(cle: str | None = None, valeur=_RIEN, *, retirer: bool = False) -> Path:
        donnees = lire_empire()
        if cle is not None and retirer:
            _retirer(donnees, cle)
        elif cle is not None:
            assert valeur is not _RIEN, "une valeur, ou retirer=True"
            _poser(donnees, cle, valeur)
        dossier.mkdir(exist_ok=True)
        chemin = dossier / f"empire-{next(compteur)}.yaml"
        texte = yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    return _copie


# ---------------------------------------------------------------- la commande


def module_marechale():
    """Le module sous test, importé à la demande."""
    return importlib.import_module("empire_harnais.marechale")


@pytest.fixture
def jouer(capsys):
    """Lance `main(argv)` du module ; rend (code, sortie standard, sortie d'erreur).

    Une erreur d'usage d'argparse peut lever SystemExit : son code est lu comme celui de main."""

    def _jouer(*argv) -> tuple[object, str, str]:
        main = module_marechale().main
        capsys.readouterr()
        try:
            code = main([str(a) for a in argv])
        except SystemExit as e:
            code = e.code
        sortie = capsys.readouterr()
        return code, sortie.out, sortie.err

    return _jouer


@pytest.fixture
def rendre(jouer, tmp_path):
    """`rendre --config <copie> --sortie <fichier>`, accepté ; rend le texte de la SOUL."""
    compteur = itertools.count(1)

    def _rendre(config: Path) -> str:
        sortie = tmp_path / "rendus" / f"SOUL-{next(compteur)}.md"
        sortie.parent.mkdir(exist_ok=True)
        code, _, err = jouer("rendre", "--config", config, "--sortie", sortie)
        assert code == 0, err
        return sortie.read_text(encoding="utf-8")

    return _rendre


@pytest.fixture
def verifier(jouer, tmp_path):
    """`verifier --config <empire.yaml> --soul <texte écrit sous tmp_path>` ; rend (code, err)."""
    compteur = itertools.count(1)

    def _verifier(texte: str, config: Path = EMPIRE) -> tuple[object, str]:
        soul = tmp_path / "souls" / f"SOUL-{next(compteur)}.md"
        soul.parent.mkdir(exist_ok=True)
        soul.write_text(texte, encoding="utf-8")
        code, _, err = jouer("verifier", "--config", config, "--soul", soul)
        return code, err

    return _verifier


@pytest.fixture
def soul_livree() -> str:
    """profils/default/SOUL.md, la SOUL livrée."""
    return SOUL.read_text(encoding="utf-8")


# ---------------------------------------------------------------- les sections de la SOUL


def blocs(texte: str) -> list[str]:
    """La tête (avant le premier titre de niveau 2), puis un bloc par titre de niveau 2."""
    return re.split(r"(?m)^(?=## )", texte)


def titres_niveau_2(texte: str) -> list[str]:
    return [ligne.rstrip() for ligne in texte.splitlines() if ligne.startswith("## ")]


def section(texte: str, titre: str) -> str:
    """Le corps d'une section de niveau 2, sans sa ligne de titre."""
    for bloc in blocs(texte)[1:]:
        premiere, _, corps = bloc.partition("\n")
        if premiere.rstrip() == titre:
            return corps
    raise AssertionError(f"titre absent de la SOUL : {titre}")


def avec_section(texte: str, titre: str, corps: str) -> str:
    """La SOUL où le corps de cette section est remplacé."""
    morceaux = blocs(texte)
    for i, bloc in enumerate(morceaux[1:], start=1):
        premiere, _, _ = bloc.partition("\n")
        if premiere.rstrip() == titre:
            morceaux[i] = premiere + "\n" + corps
            return "".join(morceaux)
    raise AssertionError(f"titre absent de la SOUL : {titre}")


def sans_mot(texte: str, titre: str, mot: str) -> str:
    """La SOUL où ce mot (sans égard à la casse) est retiré de cette section seule."""
    corps = section(texte, titre)
    nouveau = re.sub(re.escape(mot), "", corps, flags=re.IGNORECASE)
    assert nouveau != corps, (
        f"« {mot} » absent de {titre} : la copie ne changerait rien"
    )
    return avec_section(texte, titre, nouveau)


def inserer(texte: str, titre: str, lignes: list[str]) -> str:
    """La SOUL où ces lignes sont ajoutées juste sous le titre de cette section."""
    corps = section(texte, titre)
    return avec_section(texte, titre, "".join(f"{x}\n" for x in lignes) + corps)


def elements_de_liste(corps: str) -> list[str]:
    """Les éléments de liste d'un corps : une ligne qui commence par `- `."""
    return [ligne for ligne in corps.splitlines() if ligne.startswith("- ")]


def nombres(texte: str) -> set[str]:
    """Les nombres écrits en chiffres (« 1 000 » compte pour 1000) ; « D3 » ou « N2 » n'en
    sont pas."""
    serre = re.sub(r"(?<=\d)" + _SEPARATEURS + r"(?=\d{3}\b)", "", texte)
    return set(re.findall(r"\b\d+\b", serre))


# ---------------------------------------------------------------- la mesure en mots


def mots(texte: str) -> int:
    """Le compte de A1 : une suite que sépare str.split()."""
    return len(texte.split())


def mots_wc(texte: str) -> int:
    """Le compte de l'arbitrage C3 : `LC_ALL=C wc -w`, des octets séparés par l'espace ASCII."""
    return len(texte.encode("utf-8").split())


def allongee(soul: str, cible: int) -> str:
    """La SOUL allongée dans `## Mon rôle` jusqu'à `cible` mots. Ses espaces non ASCII sont
    d'abord rendues en espaces : les deux comptes, `mots` et `mots_wc`, s'y accordent."""
    texte = "".join(" " if c.isspace() and not c.isascii() else c for c in soul)
    manque = cible - mots(texte)
    assert manque >= 0, f"la SOUL a déjà plus de {cible} mots"
    role = TITRES[0]
    corps = "\n" + " ".join(["mot"] * manque) + "\n" + section(texte, role)
    resultat = avec_section(texte, role, corps)
    assert mots(resultat) == mots_wc(resultat) == cible
    return resultat
