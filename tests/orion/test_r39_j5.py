"""R39, part de J5, lot L3 : l'essai à deux valeurs des clés lues par orion.

Chaque essai pose deux valeurs de la clé dans la même scène et juge deux sorties du harnais.
"""

from __future__ import annotations

import json

import pytest

from . import montage_fin_a1 as M


def _flux_sur_deux_jours(tmp_path):
    M.ecrire_flux(
        tmp_path,
        M.JOUR,
        [
            {"ts": M.ts(50), "type": "outil", "statut": "ok", "profil": "p1", "source": "a"},
            {"ts": M.ts(40), "type": "outil", "statut": "ok", "profil": "p1", "source": "a"},
        ],
    )  # fmt: skip
    M.ecrire_flux(
        tmp_path,
        M.VEILLE,
        [{"ts": M.ts(60 * 24), "type": "outil", "profil": "p3", "source": "a"}],
    )


def _carte_ouverte(db, ident, cree):
    M.carte(
        db, ident, statut="running", assigne="p1", titre=f"Carte {ident}", cree=cree
    )


def _demande(reg, corps):
    from empire_harnais.orion import demande

    vues = []

    def fabrique(**champs):
        vues.append(champs)
        return "t_0001"

    return demande.creer(reg, corps, creer_carte=fabrique), vues


def test_r39_orion__boards(tmp_path):
    # Lecteur : src/empire_harnais/orion/commun.py:118 (`boards`, la liste des boards lus).
    M.board(tmp_path, "default")
    M.board(tmp_path, "b2")
    seul = M.instant(M.reglages(tmp_path, {"boards": ["default"]}))["sources"]
    deux = M.instant(M.reglages(tmp_path, {"boards": ["default", "b2"]}))["sources"]
    assert "tableau:b2" not in seul
    assert seul["tableau:default"]["statut"] == "ok"
    assert deux["tableau:b2"]["statut"] == "ok"
    assert deux["tableau:default"]["statut"] == "ok"
    ordre = [n for n in deux if n.startswith("tableau:")]
    assert ordre == ["tableau:default", "tableau:b2"]


def test_r39_orion__complet(tmp_path):
    # Lecteur : src/empire_harnais/orion/commun.py:72 (`complet`, le format de l'instantané).
    simple = M.instant(M.reglages(tmp_path, {"complet": False}))
    entier = M.instant(M.reglages(tmp_path, {"complet": True}))
    assert simple["format"] == 1
    assert entier["format"] == 2
    for nom in ("routines", "effet", "projets"):
        assert nom not in simple["sources"]
        assert nom in entier["sources"]


def test_r39_orion__couts(tmp_path):
    # Lecteur : src/empire_harnais/orion/commun.py:139 (`couts.fichier`, `chemin_couts`).
    un = tmp_path / "couts-un.jsonl"
    deux = tmp_path / "couts-deux.jsonl"
    un.write_text(json.dumps({"ts": M.ts(10), "depense": 1}) + "\n", encoding="utf-8")
    deux.write_text(json.dumps({"ts": M.ts(10), "depense": 2}) + "\n", encoding="utf-8")
    sans = M.instant(M.reglages(tmp_path))["sources"]
    avec_un = M.instant(M.reglages(tmp_path, {"couts": {"fichier": str(un)}}))[
        "sources"
    ]
    avec_deux = M.instant(M.reglages(tmp_path, {"couts": {"fichier": str(deux)}}))[
        "sources"
    ]
    assert "couts" not in sans
    assert avec_un["couts"]["valeur"] == {"depense": 1}
    assert avec_deux["couts"]["valeur"] == {"depense": 2}


def test_r39_orion__demande(tmp_path):
    # Lecteur : src/empire_harnais/orion/demande.py:27 (`demande.titre_max`).
    corps = {"titre": "Un titre de vingt caractères", "texte": "x"}
    court = M.reglages(tmp_path, {"demande": {"titre_max": 10}})
    long = M.reglages(tmp_path, {"demande": {"titre_max": 200}})
    with pytest.raises(ValueError, match="demande trop longue"):
        _demande(court, corps)
    rendu, vues = _demande(long, corps)
    assert rendu["carte"] == "t_0001"
    assert vues[0]["title"] == "Un titre de vingt caractères"


def test_r39_orion__flux(tmp_path):
    # Lecteur : src/empire_harnais/orion/sources.py:27 (`flux.jours`).
    _flux_sur_deux_jours(tmp_path)
    un = M.instant(M.reglages(tmp_path, {"flux": {"jours": 1}}))["sources"]["flux"]
    deux = M.instant(M.reglages(tmp_path, {"flux": {"jours": 2}}))["sources"]["flux"]
    assert un["valeur"]["evenements"] == 2
    assert un["valeur"]["jours"] == [M.JOUR.isoformat()]
    assert deux["valeur"]["evenements"] == 3
    assert deux["valeur"]["jours"] == [M.VEILLE.isoformat(), M.JOUR.isoformat()]


def test_r39_orion__page(tmp_path):
    # Lecteur : src/empire_harnais/orion/page.py:231 (`_page`, posée dans le document).
    from empire_harnais.orion import page

    a = M.reglages(tmp_path, {"page": {"titre": "Première"}})
    b = M.reglages(tmp_path, {"page": {"titre": "Seconde"}})
    assert page.document(a, M.MAINTENANT)["page"] == {"titre": "Première"}
    assert page.document(b, M.MAINTENANT)["page"] == {"titre": "Seconde"}


def test_r39_orion__projets(tmp_path):
    # Lecteur : src/empire_harnais/orion/commun.py:79 (`projets.dossier`).
    un = tmp_path / "notes-un"
    deux = tmp_path / "notes-deux"
    un.mkdir()
    deux.mkdir()
    (un / "alpha.md").write_text(
        "---\nid: alpha\ntitre: Alpha\n---\ncorps\n", encoding="utf-8"
    )
    (deux / "beta.md").write_text(
        "---\nid: beta\ntitre: Beta\n---\ncorps\n", encoding="utf-8"
    )
    (deux / "gamma.md").write_text(
        "---\nid: gamma\ntitre: Gamma\n---\ncorps\n", encoding="utf-8"
    )
    a = M.instant(
        M.reglages(tmp_path, {"complet": True, "projets": {"dossier": str(un)}})
    )
    b = M.instant(
        M.reglages(tmp_path, {"complet": True, "projets": {"dossier": str(deux)}})
    )
    assert a["sources"]["projets"]["valeur"]["liste"] == [
        {"id": "alpha", "titre": "Alpha"}
    ]
    assert [x["id"] for x in b["sources"]["projets"]["valeur"]["liste"]] == [
        "beta",
        "gamma",
    ]


def test_r39_orion__tableau(tmp_path):
    # Lecteur : src/empire_harnais/orion/complet.py:85 et sources.py:112 (`tableau.max_cartes`).
    db = M.board(tmp_path)
    _carte_ouverte(db, "t1", M.epoque(600))
    _carte_ouverte(db, "t2", M.epoque(590))
    bas = M.instant(M.reglages(tmp_path, {"tableau": {"max_cartes": 1}}))
    haut = M.instant(M.reglages(tmp_path, {"tableau": {"max_cartes": 200}}))
    assert [c["id"] for c in bas["sources"]["tableau:default"]["valeur"]["liste"]] == [
        "t1"
    ]
    assert [c["id"] for c in haut["sources"]["tableau:default"]["valeur"]["liste"]] == [
        "t1",
        "t2",
    ]


def test_r39_profils__orchestrateur(tmp_path):
    # Lecteur : src/empire_harnais/orion/demande.py:75 (`profils.orchestrateur`, l'assigné).
    corps = {"titre": "Une demande", "texte": "x"}
    a, vues_a = _demande(
        M.reglages(tmp_path, profils={"orchestrateur": "chef-a"}), corps
    )
    b, vues_b = _demande(
        M.reglages(tmp_path, profils={"orchestrateur": "chef-b"}), corps
    )
    assert a["assigne"] == "chef-a" and vues_a[0]["assignee"] == "chef-a"
    assert b["assigne"] == "chef-b" and vues_b[0]["assignee"] == "chef-b"


def test_r39_secrets__motifs(tmp_path):
    # Lecteur : src/empire_harnais/orion/commun.py:97 (`secrets.motifs`, le masque et le refus).
    corps = {"titre": "Une clé ZZZ123 à tourner", "texte": "x"}
    zzz = M.reglages(tmp_path, secrets={"motifs": ["ZZZ[0-9]+"]})
    qqq = M.reglages(tmp_path, secrets={"motifs": ["QQQ[0-9]+"]})
    with pytest.raises(ValueError, match="forme de secret"):
        _demande(zzz, corps)
    rendu, vues = _demande(qqq, corps)
    assert rendu["carte"] == "t_0001"
    assert vues[0]["title"] == "Une clé ZZZ123 à tourner"
