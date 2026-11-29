"""R39, part de J5 · l'essai à deux valeurs des clés `releve.*` et `depot.releve` (lot L2).

Le contexte d'une relève est celui de `procedure._contexte`, bâti sur les vrais réglages ;
chaque opération jouée est celle de la procédure, sur l'installation synthétique du dossier.
"""

from __future__ import annotations

import subprocess
import threading
import time

import pytest

from empire_harnais.releve import etapes, operations, procedure, retour, secrets_unis
from empire_harnais.releve.operations import Echec
from empire_harnais.releve.routines import VerrouOccupe

from .conftest import JOBS_POSTE, octets_jobs

COMMANDE = ["-p", "poste", "gateway", "status"]
CIBLES = ["profil:default", "profil:poste", "services_demarrage"]


def _contexte(reglages: dict, action: str = "defaire"):
    ctx = procedure._contexte("poste", reglages, action)
    ctx.dossier.creer()
    return ctx


def test_r39_depot__releve(ecrire_config):
    # secrets_unis.py:40 : les noms de clés que le relevé des secrets du dépôt nomme.
    avec = ecrire_config(depot={"releve": {"cles": ["mon_jeton_maison"]}})
    sans = ecrire_config(depot={"releve": {"cles": ["autre_nom"]}})
    chemin, nom = "skills/x/config.yaml:mon_jeton_maison", "mon_jeton_maison"
    assert secrets_unis.cle_secrete(chemin, nom, secrets_unis.regles_depot(avec))
    assert not secrets_unis.cle_secrete(chemin, nom, secrets_unis.regles_depot(sans))


def test_r39_releve__delai_commande_s(ecrire_config, monkeypatch):
    # operations.py:210 : le délai de chaque commande hermes. Un hermes qui met 3 s (simulé).
    reel = subprocess.run

    def lent(argv, *args, **kw):
        if kw.get("timeout") is not None and kw["timeout"] < 3:
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        return reel(argv, *args, **kw)

    monkeypatch.setattr(subprocess, "run", lent)
    court = _contexte(ecrire_config(releve={"delai_commande_s": 1}))
    with pytest.raises(Echec, match="délai de 1 s dépassé"):
        operations.lancer_hermes(court, COMMANDE)
    long = _contexte(ecrire_config(releve={"delai_commande_s": 60}))
    assert isinstance(operations.lancer_hermes(long, COMMANDE), str)


def test_r39_releve__dossier(tmp_path, source, ecrire_config):
    # procedure.py:90 : la relève pose son plan sous releve.dossier.
    for nom in ("releves-a", "releves-b"):
        reglages = ecrire_config(releve={"dossier": str(tmp_path / nom)})
        assert procedure.preparer("poste", source, reglages, executer=True).code == 0
    assert (tmp_path / "releves-a" / "poste" / "etat.json").is_file()
    assert (tmp_path / "releves-b" / "poste" / "etat.json").is_file()
    assert not (tmp_path / "releves" / "poste").exists()


def test_r39_releve__reecrits_par_hermes(ecrire_config, poste):
    # retour.py:213 : un fichier que Hermes réécrit seul n'est pas un écart du retour.
    verdicts = []
    for reecrits in (["logs/*"], []):
        ctx = _contexte(ecrire_config(releve={"reecrits_par_hermes": reecrits}))
        ctx.dossier.ecrire_json(
            "empreinte-avant.json", operations.empreinte_profil(ctx)
        )
        (poste / "logs" / "agent.log").write_text(f"journal {len(verdicts)}\n")
        (operation,) = retour.op_identite(ctx)
        verdicts.append(operation.faire())
        (poste / "logs" / "agent.log").write_text("journal\n")
    assert verdicts[0].startswith("identique octet pour octet")
    assert verdicts[1].startswith("1 écart(s) hors de la relève")


def test_r39_releve__secrets_non_lus(ecrire_config):
    # operations.py:122 : un fichier de la liste n'est jamais lu, son empreinte n'a pas de SHA-256.
    lu = operations.empreinte_profil(
        _contexte(ecrire_config(releve={"secrets_non_lus": [".env"]}))
    )
    tu = operations.empreinte_profil(
        _contexte(ecrire_config(releve={"secrets_non_lus": [".env", "SOUL.md"]}))
    )
    assert "sha256" in lu["fichiers"]["SOUL.md"]
    assert tu["fichiers"]["SOUL.md"]["secret"] is True
    assert "sha256" not in tu["fichiers"]["SOUL.md"]


def test_r39_releve__suivis(ecrire_config):
    # etapes.py:78 : le point de retour git ne suit que la liste blanche releve.suivis.
    suivis = []
    for liste in (["SOUL.md"], ["profile.yaml"]):
        ctx = _contexte(ecrire_config(releve={"suivis": liste}))
        (operation,) = etapes.op_commit_avant(ctx)
        operation.faire()
        pdr = etapes.point_de_retour(ctx)
        suivis.append(sorted(pdr.fichiers(ctx.etat["commit_avant"])))
        ctx.dossier.chemin.joinpath("depot.git").rename(
            ctx.dossier.chemin.joinpath(f"depot-{len(suivis)}.git")
        )
    assert suivis == [["SOUL.md"], ["profile.yaml"]]


def test_r39_releve__verrou_routines_s(ecrire_config, poste, autoriser):
    # retour.py:135 : le temps qu'attend la relève le verrou des routines de Hermes.
    autoriser(CIBLES)
    resultats = []
    for attente in (0.2, 30):
        ctx = _contexte(ecrire_config(releve={"verrou_routines_s": attente}))
        ctx.etat["routines_avant"] = {"present": True}
        (ctx.dossier / "jobs-avant.json").write_bytes(octets_jobs(JOBS_POSTE))
        verrou = (poste / "cron" / ".jobs.lock").open("a+")
        import fcntl

        fcntl.flock(verrou, fcntl.LOCK_EX)
        timer = threading.Timer(
            1.0, lambda f=verrou: (fcntl.flock(f, fcntl.LOCK_UN), f.close())
        )
        timer.start()
        debut = time.monotonic()
        (operation,) = retour.op_routines_comme_avant(ctx)
        try:
            operation.faire()
            resultats.append("rendu")
        except VerrouOccupe:
            resultats.append("occupe")
        timer.join()
        assert (time.monotonic() - debut) < 20
    assert resultats == ["occupe", "rendu"]
