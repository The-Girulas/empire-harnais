"""Le montage commun des tests de C6 : le module chargé à la demande, les fichiers d'essai,
les faux secrets, une fausse `urlopen`.

Spécification : `[source privée]`.

Le module se charge dans chaque test, jamais à la collecte : tant qu'il n'existe pas, chaque
test échoue en le disant. Les faux secrets se construisent à l'exécution (le harnais refuse
toute liste blanche de gitleaks).
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

PAQUET = "empire_harnais.diagnostics"


def module(nom: str = PAQUET):
    """Le module `nom` ; s'il manque parce que le paquet C6 n'existe pas, un échec qui le dit."""
    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        if e.name and e.name.startswith(PAQUET):
            pytest.fail(f"le module {e.name} n'existe pas encore (paquet C6)")
        raise


def diag():
    return module(PAQUET)


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def ecrire_octets(chemin: Path, octets: bytes) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(octets)
    return chemin


def avis(domaine: str, chemin, texte: str, **options) -> list[dict]:
    return diag().diagnostiquer(domaine, chemin, texte, **options)


def codes(liste: list[dict]) -> list[str]:
    return [a["code"] for a in liste]


def numero(texte: str, morceau: str, rang: int = 1) -> int:
    """Le numéro, à partir de 1, de la ligne qui porte `morceau` pour la `rang`-ième fois."""
    vus = 0
    for i, ligne in enumerate(texte.splitlines(), start=1):
        if morceau in ligne:
            vus += 1
            if vus == rang:
                return i
    raise AssertionError(f"{morceau!r} absent du texte d'essai")


def fausse_cle() -> str:
    """Une clé d'API à la forme du motif du socle (`sk-[A-Za-z0-9_-]{12,}`)."""
    return "sk" + "-" + "or" + "v1" + "0" * 24


def etat(racine: Path) -> dict[str, tuple]:
    """Chaque entrée sous `racine` : type, taille, date de modification. Rien n'est lu."""
    vu = {}
    for p in sorted(racine.rglob("*")):
        st = p.lstat()
        vu[str(p.relative_to(racine))] = (p.is_dir(), st.st_size, st.st_mtime_ns)
    return vu


class Reponse:
    """La réponse d'une fausse `urlopen` : un statut, et le gestionnaire de contexte."""

    def __init__(self, statut: int):
        self.status = statut
        self.code = statut

    def getcode(self) -> int:
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def close(self) -> None:
        pass


def fausse_urlopen(issues: dict, appels: list):
    """Une `urlopen` qui note `(méthode, url, timeout)` et rend l'issue prévue : un statut, ou
    une exception levée. Une clé `(méthode, url)` passe avant la clé `url`."""

    def urlopen(requete, data=None, timeout=None, **_):
        url = getattr(requete, "full_url", requete)
        methode = requete.get_method() if hasattr(requete, "get_method") else "GET"
        appels.append((methode, url, timeout))
        if (methode, url) in issues:
            issue = issues[(methode, url)]
        elif url in issues:
            issue = issues[url]
        else:
            raise AssertionError(f"URL non prévue par le test : {methode} {url}")
        if isinstance(issue, BaseException):
            raise issue
        return Reponse(issue)

    return urlopen
