"""V25-11 et V25-12 : les sous-commandes, agnostique et borné (spec du paquet V2-5,
[source privée])."""

from __future__ import annotations

import io
from datetime import timedelta

import pytest

from .montage_k import (
    CRITERES_SORTIE,
    T0,
    Horloge,
    crise,
    declarer,
    dossier_crise,
    reglages_pour,
    releve,
)

MODULES = ("attente", "previens", "horizon", "logistique", "silence", "personnelle")


def lancer(reglages, *argv):
    sortie = io.StringIO()
    code = crise("cli").principal(list(argv), reglages, sortie)
    return code, sortie.getvalue()


def declarer_cli(reglages, mode="crise", declencheur="enjeux_depassent", *options):
    code, texte = lancer(
        reglages, "declarer", mode, "--auteur", "orchestrateur", "--chef", "orchestrateur",
        "--objectif", "contenir", "--declencheur", declencheur, *options,
    )  # fmt: skip
    assert code == 0, texte
    return texte


# ------------------------------------------------------------------ V25-11


def test_v25_11_etat_ecrit_le_suppleant(tmp_path):
    r = reglages_pour(tmp_path)
    code, texte = lancer(r, "etat")
    assert code == 0 and "suppleant : -" in texte
    declarer_cli(r, "crise", "enjeux_depassent", "--suppleant", "juriste")
    code, texte = lancer(r, "etat")
    assert code == 0 and "suppleant : juriste" in texte


def test_v25_11_redescendre_avec_l_accord(tmp_path):
    r = reglages_pour(tmp_path, crise__sortie__accord_de="principal")
    declarer_cli(r, "alerte", "visible_exterieur")
    criteres = [x for c in CRITERES_SORTIE for x in ("--critere", c)]
    base = [
        "redescendre",
        "veille",
        "--auteur",
        "orchestrateur",
        "--raison",
        "fin",
        *criteres,
    ]
    code, texte = lancer(r, *base)
    assert code == 2 and "principal" in texte
    code, texte = lancer(r, *base, "--accord", "principal")
    assert code == 0, texte
    assert "veille" in texte


def test_v25_11_attente(tmp_path):
    r = reglages_pour(tmp_path)
    declarer_cli(r, "alerte", "visible_exterieur")
    code, texte = lancer(
        r, "attente", "poser", "d1", "--decision", "notifier l'autorité",
        "--reversibilite", "irreversible", "--delai-dommage", "4h", "--demi-vie", "1h",
        "--heure-limite", "2020-01-01T00:00:00Z", "--auteur", "orchestrateur",
    )  # fmt: skip
    assert code == 0, texte
    code, texte = lancer(
        r, "attente", "poser", "d2", "--decision", "prévenir le client",
        "--reversibilite", "reversible", "--delai-dommage", "4h", "--demi-vie", "1h",
        "--heure-limite", "2999-01-01T00:00:00Z", "--auteur", "orchestrateur",
    )  # fmt: skip
    assert code == 0, texte
    code, texte = lancer(r, "attente", "classer")
    lignes = texte.splitlines()
    assert code == 0
    assert lignes[0] == "d1 irreversible 2020-01-01T00:00:00Z ÉCHUE"
    assert lignes[1].startswith("d2 reversible ") and not lignes[1].endswith("ÉCHUE")
    code, texte = lancer(r, "attente", "decider", "d1", "--auteur", "orchestrateur")
    assert code == 0, texte
    code, texte = lancer(r, "attente", "classer")
    assert [x.split()[0] for x in texte.splitlines()] == ["d2"]


def test_v25_11_previens(tmp_path):
    r = reglages_pour(tmp_path)
    declarer_cli(r, "alerte", "visible_exterieur")
    lancer(
        r, "attente", "poser", "d1", "--decision", "notifier", "--reversibilite",
        "irreversible", "--delai-dommage", "4h", "--demi-vie", "1h",
        "--heure-limite", "2999-01-01T00:00:00Z", "--auteur", "orchestrateur",
    )  # fmt: skip
    code, texte = lancer(
        r, "previens", "poser", "p1", "--condition", "la preuve tombe",
        "--decision", "d1", "--auteur", "orchestrateur",
    )  # fmt: skip
    assert code == 0, texte
    code, texte = lancer(r, "previens", "liste")
    assert code == 0 and texte.splitlines()[0].startswith("p1")
    code, texte = lancer(r, "previens", "poser", "p2", "--condition", "x",
                         "--decision", "d9", "--auteur", "orchestrateur")  # fmt: skip
    assert code == 2
    code, texte = lancer(r, "previens", "clore", "p1", "--auteur", "orchestrateur",
                         "--raison", "sans objet")  # fmt: skip
    assert code == 0, texte
    code, texte = lancer(r, "previens", "liste")
    assert code == 0 and texte.strip() == ""


def test_v25_11_logistique(tmp_path):
    r = reglages_pour(tmp_path)
    declarer_cli(r, "alerte", "visible_exterieur")
    code, texte = lancer(r, "logistique", "noter", "repas", "--qui", "principal")
    assert code == 0, texte
    code, texte = lancer(r, "logistique", "bilan", "--qui", "principal")
    assert code == 0 and "propositions : -" in texte
    code, texte = lancer(r, "logistique", "noter", "sieste", "--qui", "principal")
    assert code == 2


def test_v25_11_router_et_silence(tmp_path):
    r = reglages_pour(
        tmp_path, crise__silence__routines=[{"profil": "poste", "routine": "tri"}]
    )
    declarer_cli(r)
    assert lancer(r, "router", "--niveau", "N2") == (0, "coupe\n")
    assert lancer(r, "router", "--niveau", "N2", "--crise") == (0, "point_situation\n")
    assert lancer(r, "router", "--niveau", "N1") == (0, "immediat\n")
    assert lancer(r, "router", "--niveau", "N9")[0] == 2
    assert lancer(r, "silence") == (0, "pause poste tri\n")


def test_v25_11_personnelle(tmp_path):
    r = reglages_pour(tmp_path, personnel__actif=True)
    declarer_cli(r, "crise", "enjeux_depassent", "--personnelle")
    code, texte = lancer(r, "etat", "--personnelle")
    assert code == 0 and "crise" in texte.splitlines()[0]
    code, texte = lancer(r, "etat")
    assert code == 0 and "veille" in texte.splitlines()[0]
    assert (tmp_path / "Prive" / "Crise" / "registre-modes.jsonl").is_file()


def test_v25_11_exercice(tmp_path):
    r = reglages_pour(tmp_path)
    declarer_cli(r, "alerte", "visible_exterieur", "--exercice")
    code, texte = lancer(
        r, "attente", "poser", "x1", "--decision", "notifier", "--reversibilite",
        "reversible", "--delai-dommage", "4h", "--demi-vie", "1h",
        "--heure-limite", "2999-01-01T00:00:00Z", "--auteur", "orchestrateur", "--exercice",
    )  # fmt: skip
    assert code == 0, texte
    assert (dossier_crise(r) / "attente-exercice.jsonl").is_file()
    assert not (dossier_crise(r) / "attente.jsonl").exists()


@pytest.mark.parametrize(
    ("bon", "mauvais"),
    [
        (["attente", "classer"], ["attente", "poser", "d1"]),
        (["previens", "liste"], ["previens", "poser", "p1"]),
        (["logistique", "bilan", "--qui", "principal"], ["logistique", "bilan"]),
        (["router", "--niveau", "N2"], ["router"]),
    ],
)
def test_v25_11_argument_mal_forme(tmp_path, bon, mauvais):
    r = reglages_pour(tmp_path)
    declarer_cli(r, "alerte", "visible_exterieur")
    assert lancer(r, *bon)[0] == 0
    code, texte = lancer(r, *mauvais)
    assert code == 2 and texte.strip()


# ------------------------------------------------------------------ V25-12


@pytest.mark.parametrize("nom", MODULES)
def test_v25_12_les_modules_neufs(nom):
    assert crise(nom).__name__ == f"empire_harnais.crise.{nom}"


def _actes_de_v2_5(r, h, tempo="debut", duree="2h"):
    declarer(r, h, "crise", declencheurs=["enjeux_depassent"], suppleant="juriste")
    crise("periodes").ouvrir(tempo=tempo, duree=duree, reglages=r, horloge=h)
    crise("attente").poser(
        "d1", decision="notifier", reversibilite="irreversible", delai_dommage="4h",
        demi_vie="1h", heure_limite=T0 + timedelta(hours=6), auteur="orchestrateur",
        reglages=r, horloge=h,
    )  # fmt: skip
    crise("previens").poser("p1", condition="la preuve tombe", decision="d1",
                            auteur="orchestrateur", reglages=r, horloge=h)  # fmt: skip
    crise("previens").revoir(1, ["p1"], auteur="orchestrateur", reglages=r, horloge=h)
    crise("horizon").designer(
        "eclaireur", auteur="orchestrateur", reglages=r, horloge=h
    )
    crise("logistique").noter("repas", qui="principal", reglages=r, horloge=h)
    crise("attente").decider("d1", auteur="orchestrateur", reglages=r, horloge=h)


def test_v25_12_n_ecrit_que_sous_le_dossier_de_crise_et_le_flux(tmp_path):
    r = reglages_pour(tmp_path)
    avant = set(releve(tmp_path))
    _actes_de_v2_5(r, Horloge())
    neufs = set(releve(tmp_path)) - avant
    assert any(n.startswith("Empire/Crise/attente") for n in neufs)
    hors = [n for n in neufs if not n.startswith(("Empire/Crise/", "Empire/Flux/"))]
    assert hors == []


def test_v25_12_la_crise_personnelle_n_ecrit_que_sous_son_dossier(tmp_path):
    r = reglages_pour(tmp_path, personnel__actif=True)
    ctx = crise("personnelle").contexte(r)
    avant = set(releve(tmp_path))
    _actes_de_v2_5(ctx, Horloge(), tempo="juridique_personnel", duree="12h")
    crise("registre").redescendre(
        "alerte", auteur="principal", raison="stable", reglages=ctx,
        horloge=Horloge(T0 + timedelta(hours=1)),
    )  # fmt: skip
    neufs = set(releve(tmp_path)) - avant
    assert neufs
    hors = [n for n in neufs if not n.startswith("Prive/Crise/")]
    assert hors == []
    assert any(n.startswith("Prive/Crise/journal/") for n in neufs)
    assert crise("registre").etat(r)["mode"] == "veille"
    assert crise("registre").etat(ctx)["mode"] == "alerte"
    assert dossier_crise(r).exists() is False
