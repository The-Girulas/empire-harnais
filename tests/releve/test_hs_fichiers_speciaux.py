"""Paquet HS : l'empreinte et la comparaison devant les fichiers qui ne sont pas ordinaires.

Critères HS-1, HS-2 et HS-4 ([source privée]). La relève de `default` s'est arrêtée sur le
socket de la passerelle (« [Errno 102] Operation not supported on socket »,
[source privée]) : `_fiche` ouvre, pour le hacher, tout ce qui
n'est ni un lien ni un secret. Une file nommée bloquerait cette ouverture sans fin.

Chaque empreinte et chaque comparaison se jouent dans un sous-processus borné : une ouverture qui
bloque fait un rouge, avec la pile de l'enfant, et n'arrête pas la suite. L'enfant compare une
empreinte d'avant relue d'un JSON à une empreinte prise en mémoire, comme la relève relit
empreinte-avant.json (releve/etapes.py:264 et :522).

Le bac refuse de lier un socket Unix (EPERM) : les cas propres au socket s'y sautent, en le
disant, et la file nommée tient le rouge. Hors du bac, ils jouent. Un périphérique ne se crée pas
sans droits d'administrateur : aucun cas ne le bâtit.
"""

from __future__ import annotations

import errno
import fnmatch
import hashlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from empire_harnais.releve.empreinte import est_secret

BORNE = 10  # secondes : au-delà, l'enfant écrit sa pile et s'arrête
MARGE = 20  # secondes de plus avant que le parent ne le tue, si la pile ne vient pas

# Ce qu'une fiche de fichier spécial ne porte jamais : ni contenu, ni taille, ni date (HS-1),
# et ce n'est ni un lien ni un secret.
INTERDITES = {"sha256", "taille", "mtime_ns", "lien", "secret"}

_ENFANT = r"""
import faulthandler, json, sys
entree = json.load(sys.stdin)
sys.path[:0] = entree["chemins"]
faulthandler.dump_traceback_later(entree["borne"], exit=True)
from empire_harnais.releve.empreinte import RACINE_HORS_DEFAULT, comparer, empreinte
sautee = RACINE_HORS_DEFAULT if entree["default"] else ()
e = empreinte(entree["dossier"], entree["secrets"], racine_sautee=sautee)
sortie = {"empreinte": e}
if entree["avant"] is not None:
    ecarts = comparer(entree["avant"], e, entree["reecrits"], entree["suivis"])
    sortie["ecarts"] = [[x.chemin, x.nature, x.domaine] for x in ecarts]
texte = json.dumps(sortie)
faulthandler.cancel_dump_traceback_later()
sys.stdout.write(texte)
"""


def _jouer(
    dossier: Path, R: dict, avant: dict | None = None, default: bool = False
) -> dict:
    """L'empreinte de `dossier` (et, avec `avant`, la comparaison), dans un enfant borné."""
    entree = {
        "chemins": [p for p in sys.path if p],
        "borne": BORNE,
        "default": default,
        "dossier": str(dossier),
        "secrets": list(R["secrets_non_lus"]),
        "reecrits": list(R["reecrits_par_hermes"]),
        "suivis": list(R["suivis"]),
        "avant": avant,
    }
    try:
        r = subprocess.run(
            [sys.executable, "-B", "-c", _ENFANT],
            input=json.dumps(entree),
            capture_output=True,
            encoding="utf-8",
            timeout=BORNE + MARGE,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(
            f"blocage : l'enfant n'a pas rendu en {BORNE + MARGE} s, il est tué",
            pytrace=False,
        )
    if r.returncode != 0:
        cause = "blocage" if "Timeout (" in r.stderr else "erreur"
        pytest.fail(
            f"{cause} : l'empreinte ou la comparaison n'a pas rendu sous la borne de "
            f"{BORNE} s (code {r.returncode}). Pile de l'enfant :\n{r.stderr}",
            pytrace=False,
        )
    return json.loads(r.stdout)


def _octets_secret(fois: int = 1) -> bytes:
    """Un faux secret, construit à l'exécution."""
    valeur = "".join(["faux", "_", "jeton", "_", str(os.getpid())])
    return (f"JETON={valeur}\n" * fois).encode("utf-8")


def _batir(racine: Path) -> Path:
    """Des fichiers ordinaires, deux liens, un secret illisible et deux files nommées."""
    d = racine / "profil"
    (d / "skills" / "a").mkdir(parents=True)
    (d / "SOUL.md").write_text("# Le profil\n")
    (d / "config.yaml").write_text("model:\n  provider: essai\n")
    (d / "skills" / "a" / "SKILL.md").write_text("---\nname: a\n---\n")
    os.symlink("SOUL.md", d / "lien-soul")
    os.symlink("commande.fifo", d / "lien-fifo")
    os.mkfifo(d / "commande.fifo")
    os.chmod(d / "commande.fifo", 0o600)
    os.mkfifo(d / "skills" / "a" / "tube")
    os.chmod(d / "skills" / "a" / "tube", 0o644)
    env = d / ".env"
    env.write_bytes(_octets_secret())
    env.chmod(0)  # illisible : l'ouvrir lèverait une PermissionError
    return d


@pytest.fixture
def sockets():
    ouverts: list[socket.socket] = []
    yield ouverts
    for s in ouverts:
        s.close()


def _lier(
    dossier: Path, nom: str, ouverts: list, obligatoire: bool = True
) -> socket.socket | None:
    """Lie un socket Unix dans `dossier` par un chemin relatif, pour que la longueur bornée d'un
    chemin de socket ne joue pas. Si le bac refuse : saut du cas, ou None si le socket est en
    plus des files nommées."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    ici = os.getcwd()
    os.chdir(dossier)
    try:
        s.bind(nom)
    except OSError as exc:
        s.close()
        if exc.errno not in (errno.EPERM, errno.EACCES):
            raise
        if obligatoire:
            pytest.skip(
                f"le bac refuse de lier un socket Unix ({exc}) ; la file nommée tient"
            )
        return None
    finally:
        os.chdir(ici)
    s.listen(1)
    ouverts.append(s)
    return s


def _ordinaire(p: Path) -> dict:
    """La fiche d'un fichier ordinaire à 55c310c (releve/empreinte.py:69)."""
    return {
        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        "mode": oct(p.stat().st_mode & 0o7777),
    }


def _secret(p: Path) -> dict:
    """La fiche d'un secret à 55c310c (releve/empreinte.py:62-68), sans l'ouvrir."""
    st = os.lstat(p)
    return {
        "secret": True,
        "taille": st.st_size,
        "mtime_ns": st.st_mtime_ns,
        "mode": oct(st.st_mode & 0o7777),
    }


def test_hs4_empreinte_et_comparaison_rendent_sous_la_borne(
    tmp_path, reglages, sockets
):
    """HS-4 et HS-2 : un dossier avec un socket (si le bac le permet) et des files nommées, à
    côté de fichiers ordinaires, de liens et d'un secret ; l'appel de la relève de `default`."""
    R = reglages["releve"]
    d = _batir(tmp_path)
    speciaux = ["commande.fifo", "skills/a/tube"]
    if _lier(d, "gateway.sock", sockets, obligatoire=False) is not None:
        speciaux.append("gateway.sock")
    assert est_secret(".env", R["secrets_non_lus"])
    for rel in speciaux:
        assert not est_secret(rel, R["secrets_non_lus"]), rel

    avant = _jouer(d, R, default=True)["empreinte"]
    rendu = _jouer(d, R, avant=avant, default=True)
    assert rendu["ecarts"] == []

    f = avant["fichiers"]
    ordinaires = ["SOUL.md", "config.yaml", "skills/a/SKILL.md"]
    assert sorted(f) == sorted(
        ordinaires + ["lien-soul", "lien-fifo", ".env"] + speciaux
    )
    for rel in ordinaires:
        assert f[rel] == _ordinaire(d / rel), rel
    assert f["lien-soul"] == {"lien": "SOUL.md"}
    assert f["lien-fifo"] == {"lien": "commande.fifo"}
    assert f[".env"] == _secret(d / ".env")
    assert avant["dossiers"] == ["skills", "skills/a"]
    for rel in speciaux:
        assert f[rel] and not set(f[rel]) & INTERDITES, (rel, f[rel])


def test_hs2_les_ecarts_des_fichiers_ordinaires_sont_ceux_d_avant(
    tmp_path, reglages, sockets
):
    R = reglages["releve"]
    d = _batir(tmp_path)
    _lier(d, "gateway.sock", sockets, obligatoire=False)
    avant = _jouer(d, R)["empreinte"]
    (d / "SOUL.md").write_text("# Le profil, changé\n")
    (d / "nouveau.md").write_text("x\n")
    (d / "skills" / "a" / "SKILL.md").chmod(0o600)
    (d / "skills" / "vide").mkdir()
    (d / "lien-soul").unlink()
    os.symlink("config.yaml", d / "lien-soul")
    env = d / ".env"
    env.chmod(0o600)
    env.write_bytes(_octets_secret(fois=2))
    env.chmod(0)

    ecarts = _jouer(d, R, avant=avant)["ecarts"]
    assert sorted(tuple(e) for e in ecarts) == sorted(
        [
            ("SOUL.md", "modifie", "releve"),
            ("nouveau.md", "ajoute", "hors_releve"),
            ("skills/a/SKILL.md", "mode", "releve"),
            ("lien-soul", "modifie", "hors_releve"),
            (".env", "modifie", "hors_releve"),
            ("skills/vide", "dossier_ajoute", "releve"),
        ]
    )


def test_hs1_la_file_nommee_est_relevee_par_son_mode_sans_contenu_ni_date(
    tmp_path, reglages
):
    R = reglages["releve"]
    d = _batir(tmp_path)
    fifo = d / "commande.fifo"
    avant = _jouer(d, R)["empreinte"]
    fiche = avant["fichiers"]["commande.fifo"]
    assert fiche and not set(fiche) & INTERDITES, fiche

    # Sans date : une date changée ne change ni la fiche ni la comparaison.
    st = os.lstat(fifo)
    os.utime(fifo, ns=(st.st_atime_ns + 10**10, st.st_mtime_ns + 10**10))
    rendu = _jouer(d, R, avant=avant)
    assert rendu["empreinte"]["fichiers"]["commande.fifo"] == fiche
    assert rendu["ecarts"] == []

    # Par son mode : un mode changé fait un écart, sur ce seul chemin.
    fifo.chmod(0o640)
    rendu = _jouer(d, R, avant=avant)
    assert rendu["empreinte"]["fichiers"]["commande.fifo"] != fiche
    assert [e[0] for e in rendu["ecarts"]] == ["commande.fifo"]


def test_hs1_le_socket_est_releve_par_son_type_et_son_mode_sans_contenu(
    tmp_path, reglages, sockets
):
    R = reglages["releve"]
    d = _batir(tmp_path)
    s = _lier(d, "gateway.sock", sockets)
    (d / "gateway.sock").chmod(0o600)  # le mode de commande.fifo
    avant = _jouer(d, R, default=True)["empreinte"]
    fiche = avant["fichiers"]["gateway.sock"]
    assert fiche and not set(fiche) & INTERDITES, fiche
    # Par son type : à mode égal, un socket et une file nommée ne portent pas la même fiche.
    assert fiche != avant["fichiers"]["commande.fifo"]

    # Un socket remplacé par une file nommée de même mode fait un écart, sur ce seul chemin.
    s.close()
    (d / "gateway.sock").unlink()
    os.mkfifo(d / "gateway.sock")
    os.chmod(d / "gateway.sock", 0o600)
    rendu = _jouer(d, R, avant=avant, default=True)
    assert [e[0] for e in rendu["ecarts"]] == ["gateway.sock"]


def test_hs1_un_socket_recrit_ne_fait_pas_d_ecart(tmp_path, reglages, sockets):
    """La passerelle redémarre : son socket est supprimé, puis lié de nouveau, à une autre date.
    Hermes ne le range pas parmi ce qu'il réécrit seul : la comparaison le voit."""
    R = reglages["releve"]
    assert not any(
        fnmatch.fnmatchcase("gateway.sock", m) for m in R["reecrits_par_hermes"]
    )
    d = _batir(tmp_path)
    s = _lier(d, "gateway.sock", sockets)
    avant = _jouer(d, R, default=True)["empreinte"]
    st = os.lstat(d / "gateway.sock")

    s.close()
    (d / "gateway.sock").unlink()
    _lier(d, "gateway.sock", sockets)
    os.utime(d / "gateway.sock", ns=(st.st_atime_ns + 10**10, st.st_mtime_ns + 10**10))

    rendu = _jouer(d, R, avant=avant, default=True)
    assert rendu["ecarts"] == []
