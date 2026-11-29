"""V2-2, correction du bloquant de V22-10 : une échéance d'ensemble pour l'appel.

Le bloquant ([source privée], critère V22-10) : chaque attente était
bornée seule. Quand `lire_carte` puis `ecrire_flux` ne rendaient pas dans `gardes.delai_s`,
l'appel rendait en deux fois `delai_s`, au delà de la borne du critère (`delai_s` plus une
seconde). Ces tests veulent une échéance unique par appel, que chaque attente consomme.

Spécification : [source privée], V22-10, V22-13.
"""

from __future__ import annotations

import threading
import time

from .montage_v2_2 import banc, refuse


class _EcrivainLent:
    """Un écrivain du flux qui note l'événement puis ne rend pas avant `fin`."""

    def __init__(self, fin: threading.Event):
        self.fin = fin
        self.evenements: list[dict] = []
        self.note = threading.Event()

    def __call__(self, evenement):
        self.evenements.append(dict(evenement))
        self.note.set()
        self.fin.wait(30)


def test_correction_lecteur_et_ecrivain_lents_une_seule_echeance():
    """La preuve du bloquant : delai_s 2, lecteur et écrivain qui ne rendent pas."""
    delai = 2
    fin = threading.Event()

    def lire_lent(*_a, **_k):
        fin.wait(30)

    ecrire = _EcrivainLent(fin)
    b = banc({"delai_s": delai}, lire_carte=lire_lent, flux=ecrire)
    try:
        debut = time.monotonic()
        resultat = b.pre("kanban_unblock", {"task_id": "t9"})
        duree = time.monotonic() - debut
        message = refuse(resultat, "carte_finie", panne=True)
        assert "carte illisible" in message
        assert duree < delai + 1, f"{duree:.2f} s, borne {delai + 1} s"
        assert ecrire.note.wait(1.0), "le refus n'a pas été remis à ecrire_flux"
        assert len(ecrire.evenements) == 1
        assert ecrire.evenements[0]["statut"] == "panne"
    finally:
        fin.set()


def test_correction_cartes_lentes_en_serie_au_terminal():
    """Six cartes de 0,4 s sous delai_s 0,5 : l'échéance de l'appel tient, la carte non lue à
    temps vaut une carte illisible."""
    delai = 0.5
    fin = threading.Event()

    def lire(ident):
        fin.wait(0.4)
        return {"status": "running", "body": ""}

    lignes = "; ".join(f"hermes kanban unblock t_c{i}" for i in range(6))
    b = banc({"delai_s": delai}, lire_carte=lire)
    try:
        debut = time.monotonic()
        resultat = b.pre("terminal", {"command": lignes})
        duree = time.monotonic() - debut
        assert duree < delai + 1, f"{duree:.2f} s, borne {delai + 1} s"
        refuse(resultat, "carte_finie", panne=True)
    finally:
        fin.set()
