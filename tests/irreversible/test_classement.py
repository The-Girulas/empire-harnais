"""La carte née d'un irréversible relevé au classement (X64, R64 ; EX-107).

Chaque acte sans retour de la fiche de classement (étape 1 du patron, champ `irreversibles`,
patron/contrats.yaml:197) devient une carte pour le Monarque, une seule fois, la classe de
l'acte nommée d'après la table, sans assigné. Les essais tournent sous le bac, sur une base à
la forme de celle de Hermes (kanban_hermes.py, cité) ; le test frère sur le vrai code de Hermes
est dans test_hermes_reel.py (part hors du bac).
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import pytest

from empire_harnais.irreversible import attente, carte, classement, crochets
from empire_harnais.irreversible.table import Table

from . import kanban_hermes as kh
from .conftest import charge, profil

ORIGINE = "t_c1a55e01"
ACTE_GO = "[go:message_agent] écrire à un fournisseur"
ACTE_ATS = "déposer la candidature chez Natan par submit_external"
DEUX = {"titre": "Le dossier Natan", "irreversibles": [ACTE_GO, ACTE_ATS]}
SOURCE = Path(classement.__file__)


@pytest.fixture
def base(racine) -> Path:
    """Le board `default` de l'essai, là où le crochet le cherche (chemins.hermes)."""
    return racine / "hermes" / "kanban.db"


def poser(reglages, base, sortie, kanban=None, origine=ORIGINE):
    kanban = kanban or kh.Tableau()
    conn = kh.ouvrir(base)
    try:
        nees = classement.cartes(sortie, origine, reglages)
        return kanban, classement.poser(kanban, conn, nees)
    finally:
        conn.close()


def lire(base: Path, ident: str) -> tuple[dict, list]:
    conn = kh.ouvrir(base)
    try:
        return kh.carte(conn, ident), kh.evenements(conn, ident)
    finally:
        conn.close()


# ------------------------------------------------------------- deux actes, deux cartes, une fois


def test_deux_irreversibles_donnent_deux_cartes_pour_le_monarque(reglages, base):
    kanban, posees = poser(reglages, base, DEUX)
    assert len(posees) == 2 and len({p.carte for p in posees}) == 2
    for posee, acte in zip(posees, DEUX["irreversibles"]):
        ligne, evts = lire(base, posee.carte)
        assert ligne["assignee"] is None  # aucun worker ne la réclame
        assert (ligne["status"], ligne["block_kind"]) == ("blocked", "needs_input")
        assert ligne["idempotency_key"] == classement.cle(ORIGINE, acte) == posee.cle
        assert ligne["created_by"] == classement.AUTEUR
        assert acte in ligne["body"] and posee.classee
        assert [e[0] for e in evts] == ["created", "blocked", "blocked"]
        assert evts[1][1]["reason"] == "initial_status"
        assert evts[2][1]["kind"] == "needs_input" and evts[2][1]["classified_in_place"]
    _, evts = lire(base, posees[0].carte)
    assert evts[2][1]["reason"] == ACTE_GO  # le marqueur déjà là n'est pas doublé
    _, evts = lire(base, posees[1].carte)
    assert evts[2][1]["reason"] == f"[go:depot_ats] {ACTE_ATS}"


def test_un_second_passage_ne_cree_rien(reglages, base):
    poser(reglages, base, DEUX)
    kanban, posees = poser(reglages, base, DEUX)
    assert posees == [] and kanban.appels == []
    conn = kh.ouvrir(base)
    assert conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 2
    conn.close()


def test_une_sortie_sans_irreversible_n_en_donne_aucune(reglages, base):
    sortie = {"titre": "Rien de grave", "irreversibles": []}
    assert classement.cartes(sortie, ORIGINE, reglages) == []
    kanban, posees = poser(reglages, base, sortie)
    assert posees == [] and kanban.appels == []


def test_une_carte_archivee_par_le_monarque_ne_renait_pas(reglages, base):
    """Hermes rendrait une carte neuve : sa clé d'idempotence ignore les cartes archivées
    (kanban_db.py:1226-1232). La clé de l'acte se relit donc dans toutes les cartes."""
    kanban, (premiere, _) = poser(reglages, base, DEUX)
    conn = kh.ouvrir(base)
    kanban.archiver(conn, premiere.carte)
    conn.close()
    kanban2, posees = poser(reglages, base, DEUX)
    assert posees == [] and kanban2.appels == []


def test_un_acte_repete_ne_donne_qu_une_carte(reglages, base):
    sortie = {"irreversibles": ["écrire à X", "  écrire   à X \n", "écrire à Y"]}
    nees = classement.cartes(sortie, ORIGINE, reglages)
    assert [n.acte for n in nees] == ["écrire à X", "écrire à Y"]


def test_la_cle_est_stable_et_propre_a_l_origine():
    assert classement.cle(ORIGINE, ACTE_ATS) == classement.cle(ORIGINE, ACTE_ATS)
    assert classement.cle(ORIGINE, ACTE_ATS) == classement.cle(
        ORIGINE, f"  {ACTE_ATS} "
    )
    assert classement.cle(ORIGINE, ACTE_ATS) != classement.cle("t_autre001", ACTE_ATS)
    assert classement.cle(ORIGINE, ACTE_ATS).startswith(classement.PREFIXE_CLE)


# ------------------------------------------------------------- la classe, d'après la table


@pytest.mark.parametrize(
    ("acte", "classe", "par"),
    [
        ("[go:depot_ats] déposer chez Y", "depot_ats", "marqueur"),
        ("[go:commande] effacer le dossier", "commande", "marqueur"),
        (ACTE_ATS, "depot_ats", "outil"),
        ("relancer deposit_app pour Natan", "depot_formulaire", "script"),
        ("créer une routine qui écrit chaque lundi", "routine", "nom"),
        ("publier par mcp__notion__create_page", "mcp", "outil"),
        ("payer la commande au terminal", None, "aucune"),
        ("vendre la maison", None, "aucune"),
    ],
)
def test_la_classe_est_nommee_d_apres_la_table(reglages, acte, classe, par):
    trouvee, comment = classement.classer(
        acte, Table.depuis_reglages(reglages), reglages
    )
    assert (trouvee.nom if trouvee else None, comment) == (classe, par)


def test_un_acte_non_classe_a_sa_carte_sans_marqueur(reglages, base):
    _, (posee,) = poser(reglages, base, {"irreversibles": ["vendre la maison"]})
    ligne, evts = lire(base, posee.carte)
    assert "non classé" in ligne["title"] and "vendre la maison" in ligne["title"]
    assert "[go:" not in evts[-1][1]["reason"]
    assert ligne["block_kind"] == "needs_input" and ligne["assignee"] is None


def test_la_carte_nomme_sa_classe_et_son_approbateur(reglages):
    (go, ats) = classement.cartes(DEUX, ORIGINE, reglages)
    assert (go.classe, go.approbateur, go.trouvee_par) == (
        "message_agent",
        "monarque",
        "marqueur",
    )
    assert ats.classe == "depot_ats" and "depot_ats" in ats.titre
    assert ats.raison.startswith("[go:depot_ats] ") and ACTE_ATS in ats.raison
    assert "classe: depot_ats" in ats.corps and f"origine: {ORIGINE}" in ats.corps


# ------------------------------------------------------------- la lecture de la fiche


def test_le_classement_se_lit_dans_classement_md(reglages, racine):
    fiche = racine / "classement.md"
    fiche.write_text(
        "---\ntitre: Le dossier Natan\nirreversibles:\n"
        f'  - "{ACTE_GO}"\n  - {ACTE_ATS}\n---\nNotes libres.\n',
        encoding="utf-8",
    )
    nees = classement.cartes_du_fichier(fiche, ORIGINE, reglages)
    assert [n.acte for n in nees] == [ACTE_GO, ACTE_ATS]


@pytest.mark.parametrize(
    ("sortie", "attendu"),
    [
        ({"titre": "x"}, "irreversibles absent"),
        ({"irreversibles": "écrire à X"}, "une liste"),
        ({"irreversibles": ["écrire", ""]}, "irreversibles[1]"),
        ({"irreversibles": [3]}, "irreversibles[0]"),
        ("pas un dictionnaire", "un dictionnaire"),
    ],
)
def test_une_sortie_mal_formee_est_refusee_et_nommee(reglages, sortie, attendu):
    with pytest.raises(classement.ErreurClassement, match=re.escape(attendu)):
        classement.cartes(sortie, ORIGINE, reglages)


@pytest.mark.parametrize("origine", ["", "   ", None])
def test_une_origine_vide_est_refusee(reglages, origine):
    with pytest.raises(classement.ErreurClassement, match="origine"):
        classement.cartes(DEUX, origine, reglages)


def test_une_fiche_illisible_est_refusee(reglages, racine):
    with pytest.raises(classement.ErreurClassement, match="introuvable"):
        classement.cartes_du_fichier(racine / "absent.md", ORIGINE, reglages)


# ------------------------------------------------------------- aucune assignation


def test_le_code_neuf_n_assigne_jamais(reglages, base):
    kanban, _ = poser(reglages, base, DEUX)
    assert {a[0] for a in kanban.appels} == {"create_task", "block_task"}
    creations = [a for a in kanban.appels if a[0] == "create_task"]
    assert all(a[2] is None and a[3] == "blocked" for a in creations)
    texte = SOURCE.read_text(encoding="utf-8")
    assert re.findall(r"assignee\s*=\s*([^,)\s]+)", texte) == ["None"]
    assert not re.search(r"assign_task|kanban_assign|\bassign\(", texte)


def test_aucun_worker_ne_reclame_la_carte_meme_debloquee(reglages, base):
    kanban, posees = poser(reglages, base, DEUX)
    conn = kh.ouvrir(base)
    for posee in posees:
        kanban.prendre(conn, posee.carte)  # le répartiteur passe : rien à prendre
        assert kanban.unblock_task(conn, posee.carte)
        kanban.prendre(conn, posee.carte)
    assert kh.reclamables(conn, "ready") == [] and kh.reclamables(conn, "blocked") == []
    assert {kh.carte(conn, p.carte)["status"] for p in posees} == {"ready"}
    conn.close()


# ------------------------------------------------------------- la carte, porte du Monarque


def test_aucun_agent_ne_leve_la_carte_nee(
    configure, racine, monkeypatch, reglages, base
):
    profil(monkeypatch, racine, "default")
    _, posees = poser(reglages, base, DEUX)
    ids = [p.carte for p in posees]
    attendues, _ = attente.etat(reglages, os.environ, ids)
    assert attendues == sorted(ids)
    for ident in ids:
        for outil, args in (
            ("kanban_unblock", {"task_id": ident}),
            ("kanban_schedule", {"task_id": ident}),
            ("terminal", {"command": f"hermes kanban unblock {ident}"}),
        ):
            rendu = crochets.pre_tool_call(**charge(outil, args))
            assert rendu["action"] == "block" and "Déblocage refusé" in rendu["message"]


def test_le_oui_du_monarque_se_lit_comme_le_go_de_sa_classe(reglages, base):
    """Le Monarque lève la carte hors de tout agent (Desktop, son shell : unblock_task,
    kanban_db.py:3560-3600). Ses événements portent alors le go de sa classe au sens de
    carte.go_accorde, et d'aucune autre ; la carte non classée n'en porte aucun."""
    sortie = {"irreversibles": [ACTE_GO, "vendre la maison"]}
    kanban, (go, sans) = poser(reglages, base, sortie)
    maintenant = int(time.time())
    marque = carte.marqueur(reglages, "message_agent")
    avant = carte.evenements(base, go.carte, 200)
    assert not carte.go_accorde(avant, marque, maintenant, None)
    conn = kh.ouvrir(base)
    assert kanban.unblock_task(conn, go.carte) and kanban.unblock_task(conn, sans.carte)
    conn.close()
    apres = carte.evenements(base, go.carte, 200)
    assert carte.go_accorde(apres, marque, maintenant, None)
    autre = carte.marqueur(reglages, "depot_ats")
    assert not carte.go_accorde(apres, autre, maintenant, None)
    non_classee = carte.evenements(base, sans.carte, 200)
    assert not any(
        carte.go_accorde(non_classee, carte.marqueur(reglages, c.nom), maintenant, None)
        for c in Table.depuis_reglages(reglages).classes
    )
