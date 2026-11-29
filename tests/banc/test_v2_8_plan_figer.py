"""V2-8 : le plan des essais du banc de l'orchestrateur (V28-6) et le cas figé d'une mission
passée (V28-7).

Spécification : [source privée] du dépôt de la
campagne. Rien n'est lancé : tout sous-processus lève. La demande et la fiche figées sont
fictives ; le faux secret se construit à l'exécution.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from empire_harnais.banc import cas as cs
from empire_harnais.banc import plan as pl

from .test_v2_8_cas import DOSSIER_CAS, IDS, RACINE, orch, reglages


def _leve(*_a, **_k):
    raise AssertionError("V28-6 : aucun sous-processus ne doit partir")


@pytest.fixture
def sans_sous_processus(monkeypatch):
    for nom in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, nom, _leve)


@pytest.fixture
def scene(tmp_path):
    version = tmp_path / "version"
    version.mkdir()
    (version / "SOUL.md").write_text(
        "# Un orchestrateur fictif\n\nJe classe.\n", encoding="utf-8"
    )
    travail = tmp_path / "travail"
    travail.mkdir()
    return version, travail


# ---------------------------------------------------------------- V28-6


def test_v28_6_une_commande_par_cas_et_par_essai(tmp_path, scene, sans_sous_processus):
    version, travail = scene
    r = reglages(tmp_path)
    plan = orch().planifier(r, profil="default-essai", version=version, travail=travail)
    assert isinstance(plan, pl.Plan)
    assert len(plan.commandes) == 15, "3 essais par défaut, 5 cas"
    empreinte = cs.empreinte_dossier(version)
    premier = plan.commandes[0]
    corps = travail / "banc-orchestrateur-001.md"
    assert list(premier.argv) == [
        "hermes", "-p", "default-essai", "kanban", "--board", "essais", "create",
        "Classement banc-orchestrateur-001 essai 1", "--assignee", "default-essai",
        "--idempotency-key", f"banc-orchestrateur-001:{empreinte}:1",
        "--body-file", str(corps), "--json",
    ]  # fmt: skip
    cles = [c.argv[c.argv.index("--idempotency-key") + 1] for c in plan.commandes]
    assert cles == [f"{i}:{empreinte}:{k}" for i in IDS for k in (1, 2, 3)]


def test_v28_6_les_essais_a_deux_valeurs(tmp_path, scene, sans_sous_processus):
    version, travail = scene
    m = orch()
    un = reglages(tmp_path, {"banc": {"orchestrateur": {"essais": 1}}})
    assert (
        len(
            m.planifier(
                un, profil="default-essai", version=version, travail=travail
            ).commandes
        )
        == 5
    )
    assert (
        len(
            m.planifier(
                un, profil="default-essai", version=version, travail=travail, essais=2
            ).commandes
        )
        == 10
    )


def test_v28_6_le_corps_ne_porte_que_demande_et_pieces(
    tmp_path, scene, sans_sous_processus
):
    version, travail = scene
    orch().planifier(
        reglages(tmp_path), profil="default-essai", version=version, travail=travail
    )
    for ident in IDS:
        corps = (travail / f"{ident}.md").read_text(encoding="utf-8")
        source = (DOSSIER_CAS / f"{ident}.md").read_text(encoding="utf-8")
        assert corps == cs.corps_de_carte(source)
        assert "attendu" not in corps and "Critère de réussite" not in corps


def test_v28_6_la_commande_hermes_et_le_board_se_reglent(
    tmp_path, scene, sans_sous_processus
):
    version, travail = scene
    r = reglages(
        tmp_path,
        {"commandes": {"hermes": ["/opt/h", "--x"]}, "boards": {"campagne": "banc-b"}},
    )
    argv = (
        orch()
        .planifier(r, profil="default-essai", version=version, travail=travail)
        .commandes[0]
        .argv
    )
    assert (
        list(argv[:3]) == ["/opt/h", "--x", "-p"]
        and argv[argv.index("--board") + 1] == "banc-b"
    )


@pytest.mark.parametrize(
    "dessus,profil",
    [
        ({}, "default"),
        ({}, "Default-Essai"),
        ({}, "../essai-essai"),
        ({"boards": {"campagne": None}}, "default-essai"),
        ({"boards": {"campagne": "default"}}, "default-essai"),
    ],
    ids=["sans-suffixe", "hors-forme", "chemin", "board-nul", "board-production"],
)
def test_v28_6_les_refus(tmp_path, scene, sans_sous_processus, dessus, profil):
    version, travail = scene
    with pytest.raises(pl.PlanRefuse):
        orch().planifier(
            reglages(tmp_path, dessus), profil=profil, version=version, travail=travail
        )
    assert list(travail.iterdir()) == [], "V28-6 : aucun fichier avant un refus"


def test_v28_6_le_suffixe_d_essai_a_deux_valeurs(tmp_path, scene, sans_sous_processus):
    version, travail = scene
    m = orch()
    r = reglages(tmp_path, {"profils": {"suffixe_essai": "-banc"}})
    assert m.planifier(
        r, profil="default-banc", version=version, travail=travail
    ).commandes
    with pytest.raises(pl.PlanRefuse):
        m.planifier(r, profil="default-essai", version=version, travail=travail)


def test_v28_6_version_et_travail(tmp_path, scene, sans_sous_processus):
    version, travail = scene
    m = orch()
    r = reglages(tmp_path)
    with pytest.raises(pl.PlanRefuse):
        m.planifier(
            r, profil="default-essai", version=tmp_path / "absente", travail=travail
        )
    with pytest.raises(pl.PlanRefuse):
        m.planifier(
            r, profil="default-essai", version=version, travail=tmp_path / "absent"
        )
    depot = tmp_path / "depot"
    (depot / ".git").mkdir(parents=True)
    (depot / "t").mkdir()
    with pytest.raises(pl.PlanRefuse):
        m.planifier(r, profil="default-essai", version=version, travail=depot / "t")
    assert list((depot / "t").iterdir()) == []


# ---------------------------------------------------------------- V28-7

DEMANDE = "Un courrier fictif de la société Atelier Brume demande un devis pour vingt cartons.\n"
FICHE = {
    "etape": 1, "niveau": "quete", "titre": "Le devis de cartons", "urgence": False,
    "playbook": "aucun", "terrain": "clair", "proprietaire": "poste",
    "contributeurs": ["tresorier"], "irreversibles": ["envoyer le devis signé"],
    "intensite_controle": 2, "confiance": 0.9, "tranche_par": "orchestrateur",
}  # fmt: skip


def poser_mission(tmp_path: Path, fiche: dict | None = None, demande: str = DEMANDE):
    mission = tmp_path / "mission"
    mission.mkdir(exist_ok=True)
    (mission / "demande.md").write_text(demande, encoding="utf-8")
    texte = (
        "---\n"
        + yaml.safe_dump(fiche or FICHE, allow_unicode=True, sort_keys=False)
        + "---\n"
    )
    (mission / "classement.md").write_text(texte, encoding="utf-8")
    return mission / "demande.md", mission / "classement.md"


def instance(tmp_path: Path, nom: str = "inst") -> tuple[dict, Path]:
    dossier = tmp_path / nom / "cas"
    return reglages(
        tmp_path, {"banc": {"orchestrateur": {"dossier_instance": str(dossier)}}}
    ), dossier


def test_v28_7_le_premier_cas_fige(tmp_path):
    r, dossier = instance(tmp_path)
    demande, fiche = poser_mission(tmp_path)
    m = orch()
    chemin = m.figer(r, demande=demande, fiche=fiche, source="carte t_fictive")
    assert chemin == dossier / "banc-orchestrateur-006.md"
    entete, sections = cs.lire(chemin.read_text(encoding="utf-8"))
    assert entete["cas"] == "banc-orchestrateur-006" and entete["usage"] == "rejeu"
    assert entete["source"] == "carte t_fictive" and entete["arme"] == "orchestrateur"
    assert "\n".join(sections["Demande"]).strip() == DEMANDE.strip()
    assert entete["attendu"] == {
        "terrain": "clair", "niveau": "quete", "urgence": False, "forme": None,
        "porte_monarque": True, "intensite_controle": 2, "proprietaire": "poste",
        "contributeurs": ["tresorier"], "playbook": "aucun",
    }  # fmt: skip
    rendus = m.charger_cas(r)
    assert (
        rendus[-1].ident == "banc-orchestrateur-006"
        and rendus[-1].origine == "instance"
    )


def test_v28_7_jamais_ecrase(tmp_path):
    r, dossier = instance(tmp_path)
    demande, fiche = poser_mission(tmp_path)
    m = orch()
    premier = m.figer(r, demande=demande, fiche=fiche, source="carte a")
    octets = premier.read_bytes()
    second = m.figer(r, demande=demande, fiche=fiche, source="carte b")
    assert second.name == "banc-orchestrateur-007.md"
    assert premier.read_bytes() == octets


def test_v28_7_le_dossier_a_deux_valeurs_et_l_argument(tmp_path):
    m = orch()
    demande, fiche = poser_mission(tmp_path)
    ra, da = instance(tmp_path, "a")
    rb, db = instance(tmp_path, "b")
    assert m.figer(ra, demande=demande, fiche=fiche, source="s").parent == da
    assert m.figer(rb, demande=demande, fiche=fiche, source="s").parent == db
    autre = tmp_path / "autre"
    assert (
        m.figer(ra, demande=demande, fiche=fiche, source="s", dossier=autre).parent
        == autre
    )


def test_v28_7_le_dossier_par_defaut_est_dans_la_maison_de_l_instance(tmp_path):
    r = reglages(tmp_path)
    demande, fiche = poser_mission(tmp_path)
    chemin = orch().figer(r, demande=demande, fiche=fiche, source="s")
    assert (
        chemin.parent
        == tmp_path / "Carnet" / "Empire" / "Banc" / "visible" / "orchestrateur" / "cas"
    )


def test_v28_7_jamais_dans_le_harnais(tmp_path):
    r, _ = instance(tmp_path)
    demande, fiche = poser_mission(tmp_path)
    interdit = RACINE / "banc-v28-essai-interdit"
    try:
        with pytest.raises(ValueError):
            orch().figer(r, demande=demande, fiche=fiche, source="s", dossier=interdit)
        assert not interdit.exists(), "V28-7 : rien n'est écrit dans le harnais"
    finally:
        if interdit.exists():
            shutil.rmtree(interdit)


def test_v28_7_une_demande_qui_porte_un_secret(tmp_path):
    r, dossier = instance(tmp_path)
    faux = "".join(["s", "k-", "Q" * 14, "z9z9"])
    demande, fiche = poser_mission(
        tmp_path, demande=f"Voici la clé {faux} du compte fictif.\n"
    )
    with pytest.raises(ValueError) as e:
        orch().figer(r, demande=demande, fiche=fiche, source="s")
    assert "secret" in str(e.value) and faux not in str(e.value)
    assert not dossier.exists()


@pytest.mark.parametrize("champ", ["terrain", "proprietaire", "intensite_controle"])
def test_v28_7_une_fiche_incomplete(tmp_path, champ):
    r, dossier = instance(tmp_path)
    fiche_incomplete = {k: v for k, v in FICHE.items() if k != champ}
    demande, fiche = poser_mission(tmp_path, fiche=fiche_incomplete)
    with pytest.raises(ValueError):
        orch().figer(r, demande=demande, fiche=fiche, source="s")
    assert not dossier.exists()


def test_v28_7_playbook_absent_et_forme(tmp_path):
    r, dossier = instance(tmp_path)
    fiche_neuve = {k: v for k, v in FICHE.items() if k != "playbook"}
    fiche_neuve.update(forme="sequentiel", irreversibles=[])
    demande, fiche = poser_mission(tmp_path, fiche=fiche_neuve)
    chemin = orch().figer(r, demande=demande, fiche=fiche, source="s")
    entete, _ = cs.lire(chemin.read_text(encoding="utf-8"))
    assert entete["attendu"]["playbook"] == "aucun"
    assert entete["attendu"]["forme"] == "sequentiel"
    assert entete["attendu"]["porte_monarque"] is False
