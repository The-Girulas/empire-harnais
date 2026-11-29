"""A3-6 · Le paquet de revue, sans le raisonnement de l'auteur (R16).

Interface : `paquet_revue(entree) -> dict` ; l'entrée porte `revue` (`id`, `intensite`,
`couches`), `carte` (`id`, `titre`, `corps`), `artefact` et `preuves` (des listes de chemins
de fichiers) et `grille`, plus tout autre champ, écarté. `consigner(paquet, dossier, reglages)
-> (chemin, sha256)` écrit le paquet en JSON sous `dossier`, tel quel (`json.loads` des octets
rend le paquet), et rend le chemin et l'empreinte des octets. Un paquet dont une valeur répond
à un motif de `secrets.motifs` lève `ValueError`, qui nomme le champ et jamais la valeur, et
rien n'est écrit.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from .aides import (
    carte,
    faux_secret,
    instantane,
    plan,
    routine_passage,
)

CHAMPS = {"revue", "carte", "artefact", "preuves", "grille"}
ECARTES = ("resume", "commentaires", "raisonnement", "conversation", "justifications")


def _entree(tmp_path: Path, **plus) -> dict:
    texte = tmp_path / "livrable.md"
    texte.write_text("TEMOIN-ARTEFACT-TEXTE\n", encoding="utf-8")
    preuve = tmp_path / "preuve.txt"
    preuve.write_text("TEMOIN-PREUVE-TEXTE\n", encoding="utf-8")
    image = tmp_path / "capture.png"
    image.write_bytes(bytes(range(256)) * 4)
    entree = {
        "revue": {"id": "revue-t1", "intensite": 2, "couches": [1, 2]},
        "carte": {
            "id": "t1",
            "titre": "Le rythme",
            "corps": "TEMOIN-CORPS\n",
            "resume": "TEMOIN-CARTE-RESUME",
        },
        "artefact": [str(texte), str(image)],
        "preuves": [str(preuve)],
        "grille": "TEMOIN-GRILLE",
    }
    for champ in ECARTES:
        entree[champ] = f"TEMOIN-ECARTE-{champ}"
    entree.update(plus)
    return entree


def test_a3_6_le_paquet_n_a_que_ses_champs(controle, tmp_path):
    """A3-6 : le paquet n'a que `revue`, `carte` (id, titre, corps), `artefact`, `preuves` et
    `grille` ; tout autre champ de l'entrée est écarté."""
    paquet = controle.paquet_revue(_entree(tmp_path))
    assert set(paquet) == CHAMPS
    assert set(paquet["carte"]) == {"id", "titre", "corps"}
    assert paquet["revue"] == {"id": "revue-t1", "intensite": 2, "couches": [1, 2]}
    assert paquet["carte"]["corps"] == "TEMOIN-CORPS\n"


def test_a3_6_les_champs_ecartes_sont_absents_des_octets_consignes(
    controle, reglages, tmp_path
):
    """A3-6 (EX-149) : une chaîne témoin unique dans chaque champ écarté, absente des octets
    consignés : résumé de passation, commentaires, raisonnement, conversation, justifications."""
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    chemin, _ = controle.consigner(
        controle.paquet_revue(_entree(tmp_path)), dossier, reglages
    )
    octets = Path(chemin).read_bytes()
    for champ in ECARTES:
        assert f"TEMOIN-ECARTE-{champ}".encode() not in octets, champ
    assert b"TEMOIN-CARTE-RESUME" not in octets
    assert b"TEMOIN-CORPS" in octets and b"TEMOIN-GRILLE" in octets


def test_a3_6_un_fichier_texte_entre_par_son_contenu(controle, tmp_path):
    """A3-6 : un fichier texte de l'artefact ou des preuves y entre par son contenu."""
    texte = json.dumps(controle.paquet_revue(_entree(tmp_path)), ensure_ascii=False)
    assert "TEMOIN-ARTEFACT-TEXTE" in texte
    assert "TEMOIN-PREUVE-TEXTE" in texte


def test_a3_6_un_fichier_non_texte_entre_par_son_chemin_et_son_empreinte(
    controle, tmp_path
):
    """A3-6 : un fichier qui n'est pas du texte y entre par son chemin et son SHA-256."""
    entree = _entree(tmp_path)
    image = Path(entree["artefact"][1])
    texte = json.dumps(controle.paquet_revue(entree), ensure_ascii=False)
    assert hashlib.sha256(image.read_bytes()).hexdigest() in texte
    assert str(image) in texte or image.name in texte


def test_a3_6_le_paquet_est_consigne_tel_quel(controle, reglages, tmp_path):
    """A3-6 : le paquet est consigné tel quel, et l'empreinte rendue est celle des octets."""
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    paquet = controle.paquet_revue(_entree(tmp_path))
    chemin, empreinte = controle.consigner(paquet, dossier, reglages)
    octets = Path(chemin).read_bytes()
    assert Path(chemin).resolve().is_relative_to(dossier.resolve())
    assert json.loads(octets) == paquet
    assert hashlib.sha256(octets).hexdigest() == empreinte


@pytest.mark.parametrize("ou", ["corps", "artefact"])
def test_a3_6_un_faux_secret_n_est_ni_consigne_ni_nomme(
    controle, reglages, tmp_path, ou
):
    """A3-6 : un paquet dont une valeur répond à un motif de `secrets.motifs` n'est pas
    consigné ; le refus nomme le champ, jamais la valeur."""
    secret = faux_secret()
    entree = _entree(tmp_path)
    if ou == "corps":
        entree["carte"]["corps"] = f"la clé {secret} est là\n"
    else:
        Path(entree["artefact"][0]).write_text(f"clé : {secret}\n", encoding="utf-8")
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    with pytest.raises(ValueError) as refus:
        controle.consigner(controle.paquet_revue(entree), dossier, reglages)
    message = str(refus.value)
    assert secret not in message
    assert (
        ou == "corps" and ("corps" in message or "carte" in message)
    ) or ou in message
    assert list(dossier.iterdir()) == []


# ---------------------------------------------------------------- par le script de la routine


def test_a3_6_les_octets_consignes_sont_ceux_que_hermes_recoit(banc):
    """A3-6 : les octets consignés sont égaux à ceux que le faux `hermes` a reçus par
    `--body-file`, et le plan porte leur SHA-256."""
    banc.cartes([carte("t1", routine_passage())])
    sortie = plan(banc.lancer("--executer"))
    (appel,) = banc.appels()
    (paquet,) = sortie["paquets"]
    octets = Path(paquet["chemin"]).read_bytes()
    assert octets.hex() == appel["corps_hex"]
    assert hashlib.sha256(octets).hexdigest() == paquet["sha256"]
    assert Path(appel["argv"][6]).read_bytes() == octets


def test_a3_6_un_faux_secret_n_est_ni_consigne_ni_envoye_par_le_script(banc):
    """A3-6 : un faux secret construit à l'exécution, dans le corps d'une carte tirée, est
    refusé : absent de la sortie, de la sortie d'erreur et de tout fichier écrit ; aucune
    commande n'est lancée pour elle, et le refus nomme le champ."""
    secret = faux_secret()
    c = carte("t1", routine_passage())
    c["body"] += f"\nLa clé : {secret}\n"
    banc.cartes([c])
    avant = instantane(banc.racine)
    sortie = banc.lancer("--executer")
    assert secret not in sortie.stdout and secret not in sortie.stderr
    assert (
        "corps" in sortie.stdout + sortie.stderr
        or "carte" in sortie.stdout + sortie.stderr
    )
    apres = instantane(banc.racine)
    for relatif, etat in apres.items():
        if etat[0] == "fichier" and avant.get(relatif) != etat:
            assert secret.encode() not in (banc.racine / relatif).read_bytes(), relatif
    assert all("revue-t1" not in a["argv"] for a in banc.appels())
