"""C13-3 à C13-8 · Le script de pré-vérification de la routine « relève » de la Poste.

Porté depuis Officine/messager/mail_watch.py (lu, jamais lancé) : il lit chaque boîte de
`generaux.poste.boites`, chaque dossier, en lecture seule ; il route seul les expéditeurs
surveillés en cartes ; il ne réveille la Poste que s'il reste du neuf pour elle.

Spécification : [source privée], C13-3 à C13-8.
Faits de Hermes installé : la dernière ligne `{"wakeAgent": false}` ou une sortie vide ne
réveillent pas l'agent (cron/scheduler_prompt.py:21-35 et :315-316) ; toute autre sortie entre
au contexte du réveil (scheduler_prompt.py:317-323) ; une clé d'idempotence connue rend la même
carte (hermes_cli/kanban_parser.py:181-183) ; `kanban attach` joint un fichier local
(kanban_parser.py:286-292).
"""

from __future__ import annotations

import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

from .aides_c13 import (
    CLE,
    JURISTE,
    PIECES,
    TEXTE_1000,
    InstancePoste,
    courrier,
    maintenant,
    sha256,
    tirer,
)

ORDINAIRE = "syndic@immeuble.invalid"
SURVEILLE = "avocate@cabinet.invalid"


# ---------------------------------------------------------------- C13-3, la lecture des boîtes


@pytest.mark.parametrize("nombre", [1, 2])
def test_c13_3_chaque_boite_de_la_liste_et_elle_seule(
    poste, monkeypatch, capsys, nombre
):
    noms = ["principale", "secours"][:nombre]
    serveurs = [poste.ajouter_boite(n) for n in noms]
    hors = poste.reseau.serveur(
        "imap.hors-liste.invalid", "u@hors.invalid", tirer("mdp")
    )
    hors.dossier("INBOX")
    poste.deposer(hors, ORDINAIRE, "Pli de la boîte hors liste")
    for nom, serveur in zip(noms, serveurs):
        poste.deposer(serveur, ORDINAIRE, f"Pli de la boîte {nom}")
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert poste.reseau.hotes_tentes() == {f"imap.{n}.invalid" for n in noms}
    assert hors.connexions == 0
    for nom in noms:
        assert f"Pli de la boîte {nom}" in p.sortie
    assert "hors liste" not in p.sortie
    assert not p.silencieux


@pytest.mark.parametrize("exclus", [[], ["Sent"]])
def test_c13_3_chaque_dossier_sauf_les_exclus(poste, monkeypatch, capsys, exclus):
    dossiers = ("INBOX", "Pieces Jointes", "Sent")
    serveur = poste.ajouter_boite(
        "principale", dossiers=dossiers, dossiers_exclus=exclus
    )
    for d in dossiers:
        poste.deposer(serveur, ORDINAIRE, f"Pli du dossier {d}", dossier=d)
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert "Pli du dossier INBOX" in p.sortie
    assert "Pli du dossier Pieces Jointes" in p.sortie
    assert ("Pli du dossier Sent" in p.sortie) is (exclus == [])


def test_c13_3_lecture_seule_sans_marquer_lu(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Conclusions", pieces=PIECES)
    poste.deposer(serveur, ORDINAIRE, "Nouvelles de l'immeuble")
    assert poste.releve(monkeypatch, capsys).code == 0
    assert poste.compte_rendu(monkeypatch, capsys).code == 0
    assert serveur.ecritures == []
    assert "SELECT" not in serveur.verbes()
    vus = [
        m.uid
        for d in serveur.dossiers.values()
        for m in d.messages
        if "\\Seen" in m.drapeaux
    ]
    assert vus == []


def test_c13_3_une_boite_injoignable_n_arrete_pas_les_autres(
    poste, monkeypatch, capsys
):
    a = poste.ajouter_boite("principale")
    b = poste.ajouter_boite("secours")
    b.injoignable = True
    poste.deposer(a, ORDINAIRE, "Pli de la principale")
    poste.deposer(b, ORDINAIRE, "Pli du secours")
    p1 = poste.releve(monkeypatch, capsys)
    assert p1.code == 0, p1.tout()
    assert "Pli de la principale" in p1.sortie
    poste.confirmer("ok")
    b.injoignable = False
    p2 = poste.releve(monkeypatch, capsys)
    assert p2.code == 0, p2.tout()
    assert "Pli du secours" in p2.sortie, "le mail d'une boîte revenue est perdu"
    assert "Pli de la principale" not in p2.sortie


# ---------------------------------------------------------------- C13-4, les expéditeurs surveillés


def test_c13_4_un_expediteur_surveille_devient_une_carte_au_general(
    poste, monkeypatch, capsys
):
    serveur = poste.une_boite()
    texte = "Maître, voici les conclusions adverses. Audience le 3 décembre."
    poste.deposer(serveur, SURVEILLE, "Conclusions adverses", texte, pieces=PIECES)
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert p.silencieux, "un mail routé par le script ne réveille pas la Poste"
    assert "Conclusions adverses" not in p.sortie
    cartes = poste.cartes()
    assert len(cartes) == 1, f"{len(cartes)} carte(s), une attendue"
    carte = cartes[0]
    assert carte["profil"] == "poste"
    assert carte["board"] == "default"
    assert carte["assignee"] == "juriste"
    assert re.match(CLE, carte["cle"] or "")
    assert "Conclusions adverses" in carte["titre"]
    assert not carte["titre"].startswith("N2")
    corps = carte["corps"] or ""
    assert corps.lstrip().startswith("Critères"), "les critères en tête de la carte"
    identifiant = carte["cle"].removeprefix("courrier-")
    for attendu in (SURVEILLE, "Conclusions adverses", identifiant, "principale", "INBOX",
                    "conclusions.pdf", "photo.jpg", texte):  # fmt: skip
        assert attendu in corps, f"le corps ne porte pas : {attendu}"
    recues = {(x["nom"], x["sha256"]) for x in poste.pieces(carte["id"])}
    assert recues == {(nom, sha256(octets)) for nom, octets, _ in PIECES}


@pytest.mark.parametrize("motifs", [["cabinet.invalid"], []])
def test_c13_4_essai_un_motif_puis_aucun(poste, monkeypatch, capsys, motifs):
    serveur = poste.ajouter_boite("principale")
    poste.regler(expediteurs=[{"motif": m, "general": "juriste"} for m in motifs])
    poste.deposer(serveur, SURVEILLE, "Assignation")
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    surveille = bool(motifs)
    assert len(poste.cartes()) == (1 if surveille else 0)
    assert p.silencieux is surveille
    assert ("Assignation" in p.sortie) is (not surveille)


@pytest.mark.parametrize(
    "adresse, nom_affiche, routee",
    [
        ("avocate@cabinet.invalid", None, True),
        ("greffe@sous.cabinet.invalid", None, True),
        ("GREFFE@Tribunal.Invalid", None, True),
        ("intrus@autre.invalid", "avocate@cabinet.invalid", False),
        ("intrus@faux-cabinet.invalid", None, False),
        ("cabinet.invalid@autre.invalid", None, False),
    ],
)
def test_c13_4_le_motif_juge_l_adresse_jamais_le_nom_affiche(
    poste, monkeypatch, capsys, adresse, nom_affiche, routee
):
    """Un motif est un domaine (le domaine de l'adresse ou l'un de ses sous-domaines) ou une
    adresse entière, la casse ignorée ; le nom affiché ne compte jamais."""
    serveur = poste.ajouter_boite("principale")
    greffe = {"motif": "greffe@tribunal.invalid", "general": "juriste"}
    poste.regler(expediteurs=[JURISTE, greffe])
    poste.deposer(serveur, adresse, "Pli à juger", nom_affiche=nom_affiche)
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert len(poste.cartes()) == (1 if routee else 0)


@pytest.mark.parametrize("maximum, entier", [(2000, True), (500, False)])
def test_c13_4_texte_entier_max_dans_la_carte(
    poste, monkeypatch, capsys, maximum, entier
):
    serveur = poste.une_boite(texte_entier_max=maximum)
    poste.deposer(serveur, SURVEILLE, "Lettre longue", TEXTE_1000)
    assert poste.releve(monkeypatch, capsys).code == 0
    [carte] = poste.cartes()
    assert (TEXTE_1000 in carte["corps"]) is entier
    assert TEXTE_1000[:400] in carte["corps"]
    copies = [Path(x["copie"]).read_bytes() for x in poste.pieces(carte["id"])]
    textes = [c.decode("utf-8", "replace") for c in copies]
    assert any(TEXTE_1000 in t for t in textes) is (not entier), (
        "le texte entier en pièce"
    )


def test_c13_4_une_piece_au_nom_piege_reste_dans_l_etat(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    piege = (("../../echappe.txt", b"contenu de la piece", "text/plain"),)
    poste.deposer(serveur, SURVEILLE, "Pièce au nom piégé", pieces=piege)
    assert poste.releve(monkeypatch, capsys).code == 0
    [carte] = poste.cartes()
    noms = [x["nom"] for x in poste.pieces(carte["id"])]
    assert len(noms) == 1
    assert "/" not in noms[0] and "\\" not in noms[0] and ".." not in noms[0]
    dehors = [
        c for c in poste.racine.rglob("echappe.txt") if poste.etat not in c.parents
    ]
    assert dehors == []


def test_c13_4_sur_un_foyer_d_essai_la_carte_reste_d_essai(
    tmp_path, monkeypatch, capsys
):
    poste = InstancePoste(tmp_path, profil="poste-essai")
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Conclusions")
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    [carte] = poste.cartes()
    assert carte["profil"] == "poste-essai"
    assert carte["assignee"] == "juriste-essai"
    assert carte["board"] == "chantier"


# ---------------------------------------------------------------- C13-5, curseurs, fenêtre, plafond


def test_c13_5_le_curseur_ne_relit_rien(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Premier pli surveillé")
    poste.deposer(serveur, ORDINAIRE, "Premier pli ordinaire")
    p1 = poste.releve(monkeypatch, capsys)
    assert p1.code == 0 and "Premier pli ordinaire" in p1.sortie, p1.tout()
    poste.confirmer("ok")
    p2 = poste.releve(monkeypatch, capsys)
    assert p2.code == 0 and p2.silencieux, p2.tout()
    assert len(poste.creations()) == 1
    poste.deposer(serveur, ORDINAIRE, "Second pli ordinaire")
    p3 = poste.releve(monkeypatch, capsys)
    assert p3.code == 0 and not p3.silencieux, p3.tout()
    assert "Second pli ordinaire" in p3.sortie
    assert "Premier pli ordinaire" not in p3.sortie
    assert len(poste.creations()) == 1


@pytest.mark.parametrize("fenetre, routee", [("48h", True), ("24h", False)])
def test_c13_5_le_rattrapage_borne_la_premiere_lecture(
    poste, monkeypatch, capsys, fenetre, routee
):
    """La première lecture d'un dossier ne remonte pas au-delà de la fenêtre, jugée à la
    seconde sur la date du mail : SINCE ne compte que des jours (RFC 3501, § 6.4.4)."""
    serveur = poste.une_boite(rattrapage=fenetre)
    poste.deposer(
        serveur, SURVEILLE, "Pli de trente heures", il_y_a=timedelta(hours=30)
    )
    poste.deposer(serveur, SURVEILLE, "Pli de trois jours", il_y_a=timedelta(hours=72))
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    titres = [c["titre"] for c in poste.cartes()]
    assert any("Pli de trente heures" in t for t in titres) is routee
    assert not any("Pli de trois jours" in t for t in titres)
    assert "Pli de trois jours" not in p.sortie
    assert "Pli de trente heures" not in p.sortie


def test_c13_5_un_changement_d_uidvalidity_ne_double_rien(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Pli surveillé")
    poste.deposer(serveur, ORDINAIRE, "Pli ordinaire")
    assert poste.releve(monkeypatch, capsys).code == 0
    poste.confirmer("ok")
    serveur.renumeroter("INBOX", uidvalidity=2)
    poste.deposer(serveur, ORDINAIRE, "Pli arrivé après")
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert len(poste.creations()) == 1, "un mail déjà routé est routé de nouveau"
    assert "Pli arrivé après" in p.sortie
    assert "Pli ordinaire" not in p.sortie


@pytest.mark.parametrize("plafond, par_passage", [(300, [3, 0]), (2, [2, 1])])
def test_c13_5_le_plafond_par_dossier_et_par_passage(
    poste, monkeypatch, capsys, plafond, par_passage
):
    serveur = poste.une_boite(plafond_passage=plafond)
    for k in range(3):
        poste.deposer(
            serveur, SURVEILLE, f"Pli surveillé {k}", il_y_a=timedelta(minutes=30 - k)
        )
    comptes = []
    for _ in range(2):
        avant = len(poste.cartes())
        assert poste.releve(monkeypatch, capsys).code == 0
        comptes.append(len(poste.cartes()) - avant)
    assert comptes == par_passage


# ---------------------------------------------------------------- C13-6, le réveil


def test_c13_6_rien_pour_la_poste_pas_de_reveil(poste, monkeypatch, capsys):
    poste.une_boite()
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0, p.tout()
    assert p.lignes(), "une sortie vide ne dit rien de la relève"
    assert json.loads(p.lignes()[-1]) == {"wakeAgent": False}


def test_c13_6_le_reste_reveille_la_poste_avec_sa_cle_et_son_texte(
    poste, monkeypatch, capsys
):
    serveur = poste.une_boite()
    texte = "Bonjour, la réunion de copropriété est fixée au 12."
    convocation = (("convocation.pdf", b"%PDF convocation", "application/pdf"),)
    poste.deposer(serveur, ORDINAIRE, "Assemblée générale", texte, pieces=convocation)
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0 and not p.silencieux, p.tout()
    assert len(set(re.findall(r"courrier-[0-9a-f]{16,64}", p.sortie))) == 1
    for attendu in (ORDINAIRE, "Assemblée générale", "INBOX", "principale", texte,
                    "convocation.pdf"):  # fmt: skip
        assert attendu in p.sortie, f"le réveil ne porte pas : {attendu}"
    assert poste.creations() == []


@pytest.mark.parametrize("delai, autre", [("36h", "12h"), ("12h", "36h")])
def test_c13_6_le_delai_d_alerte_est_dans_le_reveil(
    poste, monkeypatch, capsys, delai, autre
):
    serveur = poste.une_boite(alerte_echeance=delai)
    poste.deposer(serveur, ORDINAIRE, "Appel de fonds")
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0 and not p.silencieux, p.tout()
    assert delai in p.sortie
    assert autre not in p.sortie


@pytest.mark.parametrize("maximum, entier", [(2000, True), (500, False)])
def test_c13_6_texte_entier_max_dans_le_reveil(
    poste, monkeypatch, capsys, maximum, entier
):
    serveur = poste.une_boite(texte_entier_max=maximum)
    poste.deposer(serveur, ORDINAIRE, "Procès-verbal", TEXTE_1000)
    p = poste.releve(monkeypatch, capsys)
    assert p.code == 0 and not p.silencieux, p.tout()
    assert (TEXTE_1000 in p.sortie) is entier
    assert TEXTE_1000[:400] in p.sortie
    if not entier:
        assert "tronqu" in p.sortie.lower(), "un texte coupé est dit tronqué"


# ---------------------------------------------------------------- C13-7, aucun mail perdu


def test_c13_7_une_carte_ratee_garde_le_mail(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Ordonnance", pieces=PIECES)
    poste.echec_creation.write_text("", encoding="utf-8")
    p1 = poste.releve(monkeypatch, capsys)
    assert p1.code == 0, p1.tout()
    assert p1.silencieux
    assert poste.cartes() == [] and poste.creations(), "aucune création tentée"
    poste.echec_creation.unlink()
    assert poste.releve(monkeypatch, capsys).code == 0
    [carte] = poste.cartes()
    assert {c["cle"] for c in poste.creations()} == {carte["cle"]}
    noms = sorted(x["nom"] for x in poste.pieces(carte["id"]))
    assert noms == sorted(nom for nom, _, _ in PIECES)
    tentatives = len(poste.creations())
    assert poste.releve(monkeypatch, capsys).code == 0
    assert len(poste.creations()) == tentatives, "un mail consommé est routé de nouveau"


def test_c13_7_une_piece_ratee_est_rejointe_sans_double(poste, monkeypatch, capsys):
    serveur = poste.une_boite()
    poste.deposer(serveur, SURVEILLE, "Bordereau de pièces", pieces=PIECES)
    poste.echec_piece.write_text("", encoding="utf-8")
    assert poste.releve(monkeypatch, capsys).code == 0
    assert poste.releve(monkeypatch, capsys).code == 0
    [carte] = poste.cartes()
    assert {c["cle"] for c in poste.creations()} == {carte["cle"]}
    noms = sorted(x["nom"] for x in poste.pieces(carte["id"]))
    assert noms == sorted(nom for nom, _, _ in PIECES), "chaque pièce jointe une fois"


@pytest.mark.parametrize("statut", ["error", None, "absent"])
def test_c13_7_le_reste_revient_tant_que_le_reveil_n_a_pas_reussi(
    poste, monkeypatch, capsys, statut
):
    """Le reste n'est consommé qu'après un réveil réussi : le dernier passage de la routine de
    la relève, dans <foyer>/cron/jobs.json, `last_status` « ok » et `last_run_at` après la
    présentation (cron/jobs.py:2337-2348 de Hermes installé)."""
    serveur = poste.une_boite()
    poste.deposer(serveur, ORDINAIRE, "Convocation")
    p1 = poste.releve(monkeypatch, capsys)
    assert p1.code == 0 and "Convocation" in p1.sortie, p1.tout()
    if statut != "absent":
        poste.confirmer(statut)
    p2 = poste.releve(monkeypatch, capsys)
    assert p2.code == 0 and not p2.silencieux, p2.tout()
    assert "Convocation" in p2.sortie
    poste.confirmer("ok")
    p3 = poste.releve(monkeypatch, capsys)
    assert p3.code == 0 and p3.silencieux, p3.tout()


@pytest.mark.parametrize("maximum", [2, 1])
def test_c13_7_reveils_max_abandonne_sans_silence(poste, monkeypatch, capsys, maximum):
    serveur = poste.une_boite(reveils_max=maximum)
    poste.deposer(serveur, ORDINAIRE, "Relance du syndic")
    presentations = 0
    for _ in range(maximum + 1):
        p = poste.releve(monkeypatch, capsys)
        assert p.code == 0, p.tout()
        presentations += "Relance du syndic" in p.sortie
        poste.confirmer("error")
    assert presentations == maximum
    assert p.silencieux
    compte = poste.compte_rendu(monkeypatch, capsys)
    assert compte.code == 0, compte.tout()
    assert "Relance du syndic" in compte.sortie
    assert "abandon" in compte.sortie.lower(), (
        "un mail abandonné est dit au compte rendu"
    )


# ---------------------------------------------------------------- C13-8, une clé par mail


def test_c13_8_une_cle_par_mail_stable_et_sans_adresse(poste, monkeypatch, capsys):
    serveur = poste.ajouter_boite("principale", dossiers=("INBOX", "Archive"))
    poste.regler(expediteurs=[JURISTE])
    octets = poste.deposer(serveur, SURVEILLE, "Pli A", ident="<pli-a@cabinet.invalid>")
    serveur.deposer("Archive", octets, maintenant() - timedelta(minutes=10))
    poste.deposer(serveur, SURVEILLE, "Pli B", ident="<pli-b@cabinet.invalid>")
    assert poste.releve(monkeypatch, capsys).code == 0
    cles = [c["cle"] for c in poste.cartes()]
    assert len(cles) == 2, "un mail copié dans deux dossiers porte une seule carte"
    assert len(set(cles)) == 2
    for cle in cles:
        assert re.match(CLE, cle)
        assert "avocate" not in cle and "cabinet" not in cle


def test_c13_8_releve_et_compte_rendu_donnent_la_meme_cle(
    tmp_path, monkeypatch, capsys
):
    quand = maintenant() - timedelta(hours=1)
    octets = courrier(
        SURVEILLE, "Pli commun", "Texte.", quand=quand, ident="<commun@cabinet.invalid>"
    )
    cles = []
    for dossier, script in (("a", "releve"), ("b", "compte_rendu")):
        poste = InstancePoste(tmp_path / dossier)
        serveur = poste.une_boite()
        serveur.deposer("INBOX", octets, quand)
        p = getattr(poste, script)(monkeypatch, capsys)
        assert p.code == 0, p.tout()
        [carte] = poste.cartes()
        cles.append(carte["cle"])
    assert cles[0] == cles[1]
