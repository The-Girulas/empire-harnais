"""Le test de sortie de A10 : de vrais processus écrivent en même temps (R63, EX-088).

Chaque enfant lit la même version, attend le signal de départ, puis écrit avec l'empreinte
lue. Un seul passe ; l'autre est refusé, relit et réécrit par-dessus la version gagnante.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from empire_harnais.registres import ecrire, empreinte, lire
from empire_harnais.registres.ancre import verrou

from .conftest import ENTETE_REGISTRE, lancer

ECRIVAIN = """
import json, sys, time
from pathlib import Path
from empire_harnais.registres import VersionPerimee, ecrire, lire

chemin, ligne, pret, depart = sys.argv[1:5]
contenu, lue = lire(chemin)
Path(pret).touch()
while not Path(depart).exists():
    time.sleep(0.001)
trace = {"lue": lue, "refus": 0}
while True:
    try:
        trace["apres"] = ecrire(chemin, contenu + ligne + "\\n", lue, "default", reglages={}).apres
        break
    except VersionPerimee as refus:
        trace["refus"] += 1
        if trace["refus"] > 50:
            raise
        contenu, lue = lire(chemin)
        if trace["refus"] == 1:
            trace["actuelle_signalee"] = refus.actuelle
            trace["relue"] = lue
trace["premier"] = "refuse" if trace["refus"] else "ecrit"
print(json.dumps(trace))
"""


def _course(registre: Path, tmp_path: Path, n: int) -> list[dict]:
    """Lance n écrivains réels sur la même version et rend leurs traces."""
    depart = tmp_path / "depart"
    enfants, prets = [], []
    for i in range(n):
        pret = tmp_path / f"pret-{i}"
        prets.append(pret)
        enfants.append(
            lancer(
                ["-c", ECRIVAIN, str(registre), f"ligne {i}", str(pret), str(depart)],
                tmp_path,
            )
        )
    limite = time.monotonic() + 30
    while not all(p.exists() for p in prets):
        assert time.monotonic() < limite, "les enfants n'ont pas lu à temps"
        time.sleep(0.005)
    depart.touch()
    traces = []
    for enfant in enfants:
        sortie, erreur = enfant.communicate(timeout=60)
        assert enfant.returncode == 0, erreur
        traces.append(json.loads(sortie))
    return traces


def test_deux_processus_meme_empreinte_un_seul_passe_l_autre_relit(registre, tmp_path):
    lue = lire(registre)[1]
    traces = _course(registre, tmp_path, 2)
    assert all(t["lue"] == lue for t in traces)
    premiers = sorted(t["premier"] for t in traces)
    assert premiers == ["ecrit", "refuse"]
    gagnant = next(t for t in traces if t["premier"] == "ecrit")
    perdant = next(t for t in traces if t["premier"] == "refuse")
    # Le refusé apprend la version gagnante, la relit, et écrit par-dessus.
    assert perdant["actuelle_signalee"] == gagnant["apres"]
    assert perdant["relue"] == gagnant["apres"]
    assert perdant["refus"] == 1  # refusé une fois, puis écrit après relecture
    final = registre.read_text(encoding="utf-8")
    assert final.startswith(ENTETE_REGISTRE)
    assert "ligne 0\n" in final and "ligne 1\n" in final
    assert lire(registre)[1] == perdant["apres"]


def test_six_processus_meme_empreinte_un_seul_premier_passage(registre, tmp_path):
    traces = _course(registre, tmp_path, 6)
    assert [t["premier"] for t in traces].count("ecrit") == 1
    final = registre.read_text(encoding="utf-8")
    assert all(f"ligne {i}\n" in final for i in range(6))


VERROUILLE = """
import sys
from empire_harnais.registres import VerrouOccupe, ecrire, lire
chemin, attente = sys.argv[1], float(sys.argv[2])
contenu, lue = lire(chemin)
reglages = {"registres": {"verrou_attente_s": attente}}
try:
    ecrire(chemin, contenu + "x\\n", lue, "default", reglages=reglages)
    print("ecrit")
except VerrouOccupe:
    print("verrou-occupe")
"""


def test_le_verrou_tient_entre_processus(registre, tmp_path):
    """Un autre processus qui tient le verrou du dossier fait attendre, puis refuser."""
    with verrou(registre.parent, 5):
        enfant = lancer(["-c", VERROUILLE, str(registre), "0.3"], tmp_path)
        sortie, erreur = enfant.communicate(timeout=30)
    assert sortie.strip() == "verrou-occupe", erreur
    enfant = lancer(["-c", VERROUILLE, str(registre), "0.3"], tmp_path)
    sortie, erreur = enfant.communicate(timeout=30)
    assert sortie.strip() == "ecrit", erreur


LECTEUR = """
import hashlib, sys, time
from pathlib import Path
from empire_harnais.registres import lire
chemin, n, fin = sys.argv[1], int(sys.argv[2]), sys.argv[3]
tete = "---\\nredacteur: default\\n---\\n"
connues = {hashlib.sha256((tete + f"v{i}\\n" * 20000).encode()).hexdigest() for i in range(n + 1)}
lectures = 0
while not Path(fin).exists() or lectures < 50:
    _, e = lire(chemin)
    assert e in connues, "lecture d'une version partielle"
    lectures += 1
print(lectures)
"""


@pytest.mark.parametrize("n", [40])
def test_un_lecteur_ne_voit_jamais_une_version_partielle(tmp_path, n):
    tete = "---\nredacteur: default\n---\n"
    chemin = tmp_path / "gros.md"
    chemin.write_text(tete + "v0\n" * 20000, encoding="utf-8")
    fin = tmp_path / "fin"
    lecteur = lancer(["-c", LECTEUR, str(chemin), str(n), str(fin)], tmp_path)
    lue = lire(chemin)[1]
    for i in range(1, n + 1):
        lue = ecrire(
            chemin, tete + f"v{i}\n" * 20000, lue, "default", reglages={}
        ).apres
    fin.touch()
    sortie, erreur = lecteur.communicate(timeout=60)
    assert lecteur.returncode == 0, erreur
    assert int(sortie) >= 50
    assert lue == empreinte(chemin.read_bytes())


def test_deux_commandes_empire_meme_empreinte_une_seule_passe(registre, tmp_path):
    """La même course par la ligne de commande : codes 0 et 1, et le refusé est invité à relire."""
    lue = lire(registre)[1]
    sources = []
    for i in range(2):
        source = tmp_path / f"source-{i}.md"
        source.write_text(ENTETE_REGISTRE + f"commande {i}\n", encoding="utf-8")
        sources.append(source)
    argv = [
        "-m",
        "empire_harnais.cli",
        "registre",
        "ecrire",
        str(registre),
        "--empreinte",
        lue,
        "--auteur",
        "default",
        "--depuis",
    ]
    enfants = [lancer([*argv, str(s)], tmp_path) for s in sources]
    resultats = []
    for enfant in enfants:
        sortie, erreur = enfant.communicate(timeout=60)
        resultats.append((enfant.returncode, sortie, erreur))
    codes = sorted(code for code, _, _ in resultats)
    assert codes == [0, 1], resultats
    refuse = next(r for r in resultats if r[0] == 1)
    assert "version périmée" in refuse[1] and "relis" in refuse[1]
    final = registre.read_text(encoding="utf-8")
    assert final in {s.read_text(encoding="utf-8") for s in sources}
