"""J2, vague A bis, paquet M1 : la garde des cartes d'essai (B1-4, risque K4, la sentinelle).

Critères : `[source privée]`, section M1, de la campagne (M1-1 à M1-6) ;
arbitrages : `[source privée]` (AB1). Écrits avant le code.

La règle : le crochet `pre_tool_call` des portes juge `kanban_create`, `kanban_request_review` et
`kanban_request_changes` par la porte d'assignation. Quand le profil visé (calculé comme
aujourd'hui, `portes/assignation.py`) est dans `garde.profils_en_service` et que le profil
appelant n'y est pas, l'appel est refusé, quel que soit le board. Une lecture impossible du
profil appelant compte hors de la liste. Q48 juge comme avant.

Le double de Hermes est `HermesEssai` (`tests/portes/conftest.py`), sous-classé ici pour une
lecture du profil qui échoue. Aucun test ne lance Hermes ni `sandbox-exec`. La commande de la
table finale porte M1-6.
"""

from __future__ import annotations

import json
import secrets
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import pytest

from empire_harnais.garde import adaptateurs as garde_adaptateurs
from empire_harnais.garde import regles as garde_regles
from empire_harnais.patron import contrats
from empire_harnais.portes.crochet import FERMEE
from empire_harnais.portes.hermes import AdaptateurHermes
from patron.exemples import ecrire_md

from . import kanban_hermes as kh
from .conftest import HermesEssai
from .test_j2_tableau_portes import clore, dossier_d_essai, entete, sortie_valide

EN_SERVICE = ("default", "chasseur", "juriste", "poste")
APPELANTS_HORS_SERVICE = ("default-essai", "controleur")
REGLE = "garde.profils_en_service"
CODE = "carte_essai_vers_service"
ILLISIBLE = "profil appelant illisible"
AUTEUR_PORTES = "empire-portes"
LECTURES_IMPOSSIBLES = ("leve", "vide", "nul", "nombre")
DOC = Path(__file__).resolve().parents[2] / "docs" / "portes.md"
TITRE_DOC = "La garde des cartes d'essai (B1, M1)"
REGISTRE = (
    "---\nregistre: decisions\nredacteur: default\nrelecture: hebdomadaire\n"
    "lecteurs: [tous]\n---\n\nLignes.\n"
)


# ------------------------------------------------------------------ les doubles et les aides


@dataclass
class HermesIllisible(HermesEssai):
    """Le double dont la lecture du profil appelant échoue : elle lève, ou rend un texte vide,
    `None`, ou autre chose qu'un texte (M1-4)."""

    lecture: str = "leve"

    def profil(self):  # type: ignore[override]
        if self.lecture == "leve":
            raise RuntimeError("lecture du profil impossible (essai)")
        return {"vide": "", "nul": None, "nombre": 42}[self.lecture]


class HermesNatif(HermesEssai):
    """Le double dont la lecture du profil est celle de l'adaptateur natif (`AdaptateurHermes`),
    branché sur un faux `hermes_cli.profiles` (M1-4)."""

    def profil(self):  # type: ignore[override]
        return AdaptateurHermes(None).profil()


def _remplacer_hermes(espace, classe, **plus):
    ancien = espace.hermes
    espace.hermes = classe(
        racine=ancien.racine,
        cwd=ancien.cwd,
        board=ancien.board,
        environ=ancien.environ,
        **plus,
    )
    espace.environ.pop("HERMES_PROFILE", None)
    return espace


def _faux_hermes_cli(monkeypatch, current_profile_name) -> None:
    """Un faux `hermes_cli.profiles` posé dans `sys.modules`, avec la fonction donnée."""
    paquet = types.ModuleType("hermes_cli")
    paquet.__path__ = []  # type: ignore[attr-defined]
    profils = types.ModuleType("hermes_cli.profiles")
    profils.current_profile_name = current_profile_name  # type: ignore[attr-defined]
    paquet.profiles = profils  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "hermes_cli", paquet)
    monkeypatch.setitem(sys.modules, "hermes_cli.profiles", profils)


@pytest.fixture
def garde_essai(espace):
    """L'espace des portes, `garde.profils_en_service` à `[default, chasseur, juriste, poste]`,
    et les bases des boards `chantier` et `banc-b1`."""
    garde = {**espace.reglages["garde"], "profils_en_service": list(EN_SERVICE)}
    espace.reglages = {**espace.reglages, "garde": garde}
    for board in ("chantier", "banc-b1"):
        kh.creer_base(espace.hermes.chemin_db(board))
    return espace


def _appelant(espace, nom: str) -> None:
    """Le profil qui appelle : celui de l'adaptateur, et HERMES_PROFILE de la séance."""
    espace.hermes.profil_nom = nom
    espace.environ["HERMES_PROFILE"] = nom


def _db(espace, board: str) -> Path:
    return espace.hermes.chemin_db(board)


def _chemin_journal(espace) -> Path:
    return Path(espace.reglages["garde"]["journal"])


def _journal(espace) -> list[dict]:
    chemin = _chemin_journal(espace)
    if not chemin.exists():
        return []
    texte = chemin.read_text(encoding="utf-8")
    return [json.loads(x) for x in texte.splitlines() if x.strip()]


def _codes(ligne: dict) -> set[str]:
    return {m.get("code") for m in ligne.get("motifs", [])}


def _creer(espace, assigne: str, board: str | None, titre: str = "t") -> dict | None:
    args = {"title": titre, "assignee": assigne}
    if board is not None:
        args["board"] = board
    return espace.appeler("kanban_create", args)


def _revue(espace, board: str, tid: str = "t_r", **plus) -> dict | None:
    args = {"task_id": tid, "summary": "x", "board": board, **plus}
    return espace.appeler("kanban_request_review", args)


def _changements(espace, board: str, tid: str = "t_r") -> dict | None:
    args = {"task_id": tid, "reason": "à reprendre", "board": board}
    return espace.appeler("kanban_request_changes", args)


def _refuse_par_la_regle(verdict: dict | None) -> str:
    """Le refus de la porte `garde`, qui porte la marque de la règle (M1-2)."""
    assert verdict is not None and verdict["action"] == "block", verdict
    message = verdict["message"]
    assert "Porte garde" in message, message
    assert REGLE in message, message
    return message


def _nouvelles_lignes(espace, avant: int) -> list[dict]:
    return _journal(espace)[avant:]


# ------------------------------------------------------------------ M1-1 : la règle


@pytest.mark.parametrize("appelant", APPELANTS_HORS_SERVICE)
@pytest.mark.parametrize(
    ("assigne", "board"),
    [
        ("default", "chantier"),
        ("chasseur", "banc-b1"),
        (" Default ", "chantier"),
        # Le board de production : Q48 ne refuse pas un profil en service.
        ("juriste", "default"),
        # Le board implicite.
        ("default", None),
    ],
)
def test_m1_1_creation_vers_un_profil_en_service_refusee(
    garde_essai, appelant: str, assigne: str, board: str | None
):
    """M1-1 : `kanban_create` vers un profil en service, par un appelant hors de la liste, est
    refusé quel que soit le board (de production, `chantier`, `banc-b1` ou implicite) ; les noms
    se comparent comme le garde les compare (` Default ` est `default`)."""
    _appelant(garde_essai, appelant)
    _refuse_par_la_regle(_creer(garde_essai, assigne, board))


@pytest.mark.parametrize("appelant", APPELANTS_HORS_SERVICE)
def test_m1_1_revue_vers_un_relecteur_en_service_refusee(garde_essai, appelant: str):
    """M1-1 : `kanban_request_review` avec `reviewer: juriste` est refusé."""
    _appelant(garde_essai, appelant)
    kh.carte(_db(garde_essai, "chantier"), "t_r", "Carte ordinaire.\n")
    _refuse_par_la_regle(_revue(garde_essai, "chantier", reviewer="juriste"))


@pytest.mark.parametrize("appelant", APPELANTS_HORS_SERVICE)
def test_m1_1_revue_sans_relecteur_reprend_le_relecteur_precedent(
    garde_essai, appelant: str
):
    """M1-1 : sans `reviewer`, le relecteur du dernier `changes_requested` (`poste`) est le
    profil visé ; l'appel est refusé."""
    _appelant(garde_essai, appelant)
    db = _db(garde_essai, "chantier")
    kh.carte(db, "t_r", "Carte ordinaire.\n")
    kh.evenement(
        db,
        "t_r",
        "changes_requested",
        {"reason": "r", "implementer": "a", "reviewer": "poste", "status": "ready"},
    )
    _refuse_par_la_regle(_revue(garde_essai, "chantier"))


@pytest.mark.parametrize("appelant", APPELANTS_HORS_SERVICE)
def test_m1_1_changements_vers_l_executant_en_service_refuses(
    garde_essai, appelant: str
):
    """M1-1 : `kanban_request_changes` rend la carte à l'exécutant du dernier
    `review_requested` (`default`) ; l'appel est refusé."""
    _appelant(garde_essai, appelant)
    db = _db(garde_essai, "chantier")
    kh.carte(db, "t_r", "Carte ordinaire.\n")
    kh.evenement(
        db,
        "t_r",
        "review_requested",
        {"summary": "s", "implementer": "default", "reviewer": "controleur"},
    )
    _refuse_par_la_regle(_changements(garde_essai, "chantier"))


# ------------------------------------------------------------------ M1-2 : le refus


@pytest.mark.parametrize("appelant", APPELANTS_HORS_SERVICE)
def test_m1_2_le_message_nomme_l_appelant_le_vise_et_la_regle(
    garde_essai, appelant: str
):
    """M1-2 : le refus est de la porte `garde` ; son message nomme le profil appelant, le
    profil visé et la règle, avec le mot `garde.profils_en_service`."""
    _appelant(garde_essai, appelant)
    message = _refuse_par_la_regle(_creer(garde_essai, "juriste", "chantier"))
    for mot in (appelant, "juriste", REGLE):
        assert mot in message, f"« {mot} » absent du message : {message}"


def test_m1_2_le_refus_va_au_flux(garde_essai):
    """M1-2 : une ligne `type: porte`, `porte: garde`, `statut: bloque`, l'outil et le profil
    appelant."""
    _appelant(garde_essai, "default-essai")
    _refuse_par_la_regle(_creer(garde_essai, "juriste", "chantier"))
    lignes = [x for x in garde_essai.flux() if x.get("porte") == "garde"]
    assert lignes, f"aucune ligne de la porte garde au flux : {garde_essai.flux()}"
    ligne = lignes[-1]
    assert (
        ligne.get("type"),
        ligne.get("statut"),
        ligne.get("outil"),
        ligne.get("profil"),
    ) == ("porte", "bloque", "kanban_create", "default-essai"), ligne


def test_m1_2_une_creation_refusee_s_inscrit_sur_la_carte_du_worker(garde_essai):
    """M1-2 : pour une création, le refus s'inscrit sur la carte du worker qui la tente ; le
    commentaire est relu dans la base d'essai (le board `chantier`)."""
    db = _db(garde_essai, "chantier")
    kh.carte(db, "t_w1", "Une carte ordinaire.\n", assigne="default-essai")
    garde_essai.environ.update(
        {
            "HERMES_KANBAN_TASK": "t_w1",
            "HERMES_KANBAN_BOARD": "chantier",
            "HERMES_KANBAN_DB": str(db),
            "HERMES_KANBAN_RUN_ID": "1",
        }
    )
    _appelant(garde_essai, "default-essai")
    _refuse_par_la_regle(_creer(garde_essai, "default", "chantier"))
    notes = kh.commentaires(db, "t_w1")
    assert notes, "le refus ne s'est pas inscrit sur la carte du worker"
    auteur, texte = notes[-1]
    assert auteur == AUTEUR_PORTES
    assert texte.startswith("Porte garde : kanban_create refusé"), texte
    assert REGLE in texte, texte


def test_m1_2_une_revue_refusee_s_inscrit_sur_la_carte_visee(garde_essai):
    """M1-2 : hors création, le refus s'inscrit sur la carte visée, relue dans la base."""
    _appelant(garde_essai, "default-essai")
    db = _db(garde_essai, "chantier")
    kh.carte(db, "t_r", "Carte ordinaire.\n")
    _refuse_par_la_regle(_revue(garde_essai, "chantier", reviewer="juriste"))
    notes = kh.commentaires(db, "t_r")
    assert notes, "le refus ne s'est pas inscrit sur la carte visée"
    auteur, texte = notes[-1]
    assert auteur == AUTEUR_PORTES
    assert texte.startswith("Porte garde : kanban_request_review refusé"), texte


def test_m1_2_le_journal_du_garde_porte_le_code_et_des_noms_seulement(garde_essai):
    """M1-2 : la dernière ligne du journal du garde a `verdict: refuse` et un motif au code
    `carte_essai_vers_service` ; le titre de la carte, un texte libre, n'y est pas."""
    _appelant(garde_essai, "default-essai")
    temoin = f"phrase temoin {secrets.token_hex(8)}"
    _refuse_par_la_regle(_creer(garde_essai, "juriste", "chantier", titre=temoin))
    derniere = _journal(garde_essai)[-1]
    assert derniere["verdict"] == "refuse", derniere
    assert CODE in _codes(derniere), derniere
    assert temoin not in _chemin_journal(garde_essai).read_text(encoding="utf-8")


def test_m1_2_un_appel_que_q48_refuse_aussi_porte_les_deux_motifs(garde_essai):
    """M1-2 : `poste`, en service et garé, visé sur le board de production par `default-essai` :
    le refus porte le motif de Q48 (garé) et celui de la règle."""
    gare = garde_essai.racine / "hermes" / "profiles" / "poste"
    gare.mkdir(parents=True)
    (gare / "gateway.parked").write_text("", encoding="utf-8")
    _appelant(garde_essai, "default-essai")
    avant = len(_journal(garde_essai))
    message = _refuse_par_la_regle(_creer(garde_essai, "poste", "default"))
    assert "garé" in message, message
    codes = set().union(*(_codes(x) for x in _nouvelles_lignes(garde_essai, avant)))
    assert {"carte_profil_gare", CODE} <= codes, codes


# ------------------------------------------------------------------ M1-3 : ce qui passe


@pytest.mark.parametrize("appelant", ["default", "chasseur", " Default "])
def test_m1_3_un_appelant_en_service_n_est_pas_refuse_par_la_regle(
    garde_essai, appelant: str
):
    """M1-3 : un appelant dans `garde.profils_en_service` n'est refusé par aucune part de la
    règle, sur les trois outils (` Default ` se lit `default`)."""
    _appelant(garde_essai, appelant)
    assert _creer(garde_essai, "chasseur", "chantier") is None
    db = _db(garde_essai, "chantier")
    kh.carte(db, "t_r", "Carte ordinaire.\n")
    assert _revue(garde_essai, "chantier", reviewer="juriste") is None
    kh.carte(db, "t_c", "Carte ordinaire.\n")
    kh.evenement(
        db,
        "t_c",
        "review_requested",
        {"summary": "s", "implementer": "default", "reviewer": "controleur"},
    )
    assert _changements(garde_essai, "chantier", tid="t_c") is None


def test_m1_3_q48_juge_comme_avant_pour_un_appelant_en_service(garde_essai):
    """M1-3 : sur un board de production, Q48 juge comme avant, même pour un appelant en
    service."""
    _appelant(garde_essai, "default")
    avant = len(_journal(garde_essai))
    verdict = _creer(garde_essai, "chasseur-essai", "default")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "profil d'essai (Q48)" in verdict["message"], verdict["message"]
    codes = set().union(*(_codes(x) for x in _nouvelles_lignes(garde_essai, avant)))
    assert codes == {"carte_profil_essai"}, codes


@pytest.mark.parametrize("assigne", ["controleur", "default-essai", "pas-un-profil"])
def test_m1_3_un_profil_vise_hors_de_la_liste_passe(garde_essai, assigne: str):
    """M1-3 : un profil visé hors de la liste n'est pas refusé par la règle."""
    _appelant(garde_essai, "default-essai")
    assert _creer(garde_essai, assigne, "chantier") is None


def test_m1_3_vers_un_profil_d_essai_sur_la_production_q48_seul(garde_essai):
    """M1-3 : `default-essai` vers `chasseur-essai` sur `default` : refusé par Q48 seul."""
    _appelant(garde_essai, "default-essai")
    avant = len(_journal(garde_essai))
    verdict = _creer(garde_essai, "chasseur-essai", "default")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert "profil d'essai (Q48)" in verdict["message"], verdict["message"]
    codes = set().union(*(_codes(x) for x in _nouvelles_lignes(garde_essai, avant)))
    assert "carte_profil_essai" in codes and CODE not in codes, codes


def test_m1_3_une_revue_sans_relecteur_ni_precedent_passe(garde_essai):
    """M1-3 : une demande de revue sans relecteur ni précédent n'assigne personne, et passe."""
    _appelant(garde_essai, "default-essai")
    kh.carte(_db(garde_essai, "chantier"), "t_r", "Carte ordinaire.\n")
    assert _revue(garde_essai, "chantier") is None


@pytest.mark.parametrize(
    "verifier_carte",
    [garde_adaptateurs.verifier_carte, garde_regles.verifier_carte],
    ids=["adaptateurs", "regles"],
)
def test_m1_3_verifier_carte_sans_appelant_rend_le_verdict_d_avant(
    garde_essai, verifier_carte
):
    """M1-3 : `verifier_carte(board, assigne, reglages)`, appelée sans appelant (le garde, ses
    tests), rend le même verdict qu'avant : la règle n'y joue pas."""
    cas = [
        ("chantier", "default", True, set()),
        ("banc-b1", "juriste", True, set()),
        ("default", "juriste", True, set()),
        ("default", "chasseur-essai", False, {"carte_profil_essai"}),
        (None, "juriste", False, {"cible_implicite"}),
    ]
    for board, assigne, accepte, codes in cas:
        verdict = verifier_carte(board, assigne, garde_essai.reglages)
        assert verdict.accepte is accepte, (board, assigne, verdict)
        assert {m.code for m in verdict.motifs} == codes, (board, assigne, verdict)


# ------------------------------------------------------------------ M1-4 : la lecture impossible


@pytest.mark.parametrize("lecture", LECTURES_IMPOSSIBLES)
def test_m1_4_une_lecture_impossible_ferme_la_garde(garde_essai, lecture: str):
    """M1-4 : la lecture du profil appelant lève, rend `""`, `None` ou un nombre : l'appelant
    compte hors de la liste ; un appel vers un profil en service est refusé, le message dit
    « profil appelant illisible » et nomme le profil visé."""
    _remplacer_hermes(garde_essai, HermesIllisible, lecture=lecture)
    verdict = _creer(garde_essai, "default", "chantier")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert ILLISIBLE in verdict["message"], verdict["message"]
    verdict = _creer(garde_essai, "juriste", "chantier")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert ILLISIBLE in verdict["message"] and "juriste" in verdict["message"], verdict


@pytest.mark.parametrize("lecture", LECTURES_IMPOSSIBLES)
def test_m1_4_une_lecture_impossible_laisse_passer_un_autre_profil(
    garde_essai, lecture: str
):
    """M1-4 : un appel vers un profil hors de la liste n'est pas refusé par la règle."""
    _remplacer_hermes(garde_essai, HermesIllisible, lecture=lecture)
    assert _creer(garde_essai, "controleur", "chantier") is None


def test_m1_4_l_adaptateur_ne_remplace_jamais_un_echec_par_default(monkeypatch):
    """M1-4 : un faux `hermes_cli.profiles` dont `current_profile_name` rend son argument de
    défaut (la voie d'échec, hermes_cli/profiles.py:2068-2071) : la lecture de
    `AdaptateurHermes` ne rend pas `default` ; elle lève ou rend `None`."""

    def voie_d_echec(default=None):
        return default

    _faux_hermes_cli(monkeypatch, voie_d_echec)
    try:
        lu = AdaptateurHermes(None).profil()
    except Exception:
        return
    assert lu is None, f"l'adaptateur a rendu {lu!r} sur un échec de lecture"


def test_m1_4_l_adaptateur_rend_le_profil_lu(monkeypatch):
    """M1-4 : un faux qui rend `default-essai` : l'adaptateur rend `default-essai`."""

    def lu(default=None):
        return "default-essai"

    _faux_hermes_cli(monkeypatch, lu)
    assert AdaptateurHermes(None).profil() == "default-essai"


def test_m1_4_par_l_adaptateur_natif_un_echec_ne_se_lit_pas_comme_default(
    garde_essai, monkeypatch
):
    """M1-4 : la lecture de l'adaptateur natif sur la voie d'échec, dans le crochet : une carte
    pour `default` est refusée comme d'un profil illisible, et le registre de `default` ne
    s'écrit pas."""

    def voie_d_echec(default=None):
        return default

    _faux_hermes_cli(monkeypatch, voie_d_echec)
    registre = garde_essai.racine / "travail" / "decisions.md"
    registre.write_text(REGISTRE, encoding="utf-8")
    _remplacer_hermes(garde_essai, HermesNatif)
    verdict = _creer(garde_essai, "default", "chantier")
    assert verdict is not None and verdict["action"] == "block", verdict
    assert ILLISIBLE in verdict["message"], verdict["message"]
    verdict = garde_essai.appeler("write_file", {"path": str(registre), "content": "x"})
    assert verdict is not None and verdict["action"] == "block", verdict


@pytest.mark.parametrize("lecture", LECTURES_IMPOSSIBLES)
def test_m1_4_une_lecture_impossible_ferme_aussi_le_redacteur(
    garde_essai, lecture: str
):
    """M1-4 : une panne de lecture ferme aussi la porte du rédacteur : le registre de
    `default` ne s'écrit pas ; une lecture qui lève passe par la voie de panne existante."""
    registre = garde_essai.racine / "travail" / "decisions.md"
    registre.write_text(REGISTRE, encoding="utf-8")
    _remplacer_hermes(garde_essai, HermesIllisible, lecture=lecture)
    verdict = garde_essai.appeler("write_file", {"path": str(registre), "content": "x"})
    assert verdict is not None and verdict["action"] == "block", verdict
    if lecture == "leve":
        assert FERMEE in verdict["message"], verdict["message"]


@pytest.mark.parametrize("lecture", LECTURES_IMPOSSIBLES)
def test_m1_4_une_lecture_impossible_ferme_aussi_les_gardiens(
    garde_essai, lecture: str
):
    """M1-4 : une panne de lecture ferme aussi la porte des gardiens : P4, dont `controleur`
    est le gardien, ne se clôt pas ; une lecture qui lève passe par la voie de panne."""
    etape = contrats.porte("P4")["etape"]
    travail = dossier_d_essai(garde_essai)
    kh.carte(garde_essai.db, "t_g", entete(etape))
    sortie = ecrire_md(travail / "sortie-P4.md", sortie_valide(etape, travail))
    _remplacer_hermes(garde_essai, HermesIllisible, lecture=lecture)
    verdict = clore(garde_essai, "t_g", sortie)
    assert verdict is not None and verdict["action"] == "block", verdict
    if lecture == "leve":
        assert FERMEE in verdict["message"], verdict["message"]


# ------------------------------------------------------------------ M1-5 : la doc


def _section_garde_essai() -> str:
    lignes = DOC.read_text(encoding="utf-8").splitlines()
    titre = f"## {TITRE_DOC}"
    assert titre in lignes, f"« {titre} » absent de docs/portes.md"
    debut = lignes.index(titre) + 1
    fin = next(
        (i for i in range(debut, len(lignes)) if lignes[i].startswith("## ")),
        len(lignes),
    )
    return "\n".join(lignes[debut:fin])


def test_doc_garde_essai():
    """M1-5 : `docs/portes.md` porte la section « La garde des cartes d'essai (B1, M1) » : la
    règle, les trois outils, la fermeture sur une lecture illisible, et les trois limites (la
    ligne de commande, `plugins.enabled`, `kanban_unblock` et `kanban_link`)."""
    section = _section_garde_essai().lower()
    mots = (
        "garde.profils_en_service",
        "kanban_create",
        "kanban_request_review",
        "kanban_request_changes",
        "illisible",
        "ligne de commande",
        "plugins.enabled",
        "kanban_unblock",
        "kanban_link",
    )
    for mot in mots:
        assert mot in section, f"« {mot} » absent de la section « {TITRE_DOC} »"
