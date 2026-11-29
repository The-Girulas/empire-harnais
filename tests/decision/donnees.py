"""Les données fictives des tests du module `decision` (A5) : réglages, fiches, horloge.

Les réglages arrivent aux fonctions en dictionnaire, à la forme fusionnée d'`empire.yaml`,
jamais par `charger()` ([source privée], règle 4). Les valeurs par défaut sont celles
d'`empire.yaml:214-244` ; les noms de profils et du Monarque sont des valeurs d'essai, pour
que le code les lise au lieu de les supposer. Ce fichier n'importe aucun module d'A5 : chaque
test l'importe dans son corps, pour être rouge à part.

HQ-6 (paquet HQ, J2) : D2 exige deux générateurs (`decision.options_min.D2.generateurs`) ; la
fiche D2 se relie donc aux sorties de ses générateurs, écrites dans `sorties/` et citées par leur
chemin absolu, avec leur SHA-256 lu à l'appel.
"""

from __future__ import annotations

import ast
import copy
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

UTC = timezone.utc
RACINE = Path(__file__).resolve().parents[2]
SRC_DECISION = RACINE / "src" / "empire_harnais" / "decision"
SRC_PERSONNEL = RACINE / "src" / "empire_harnais" / "personnel"
SORTIES = Path(__file__).resolve().parent / "sorties"

MAINTENANT = datetime(2026, 11, 12, 10, 0, tzinfo=UTC)
MONARQUE = "Monarque-essai"
ORCHESTRATEUR = "amadeus-essai"
CONTROLEUR = "controleur-essai"

# Les neuf contrôles de P3, dans l'ordre d'A5-1 ; leurs noms sont ceux du verdict.
CONTROLES_P3 = (
    "couverture",
    "table",
    "vue de l'extérieur",
    "pré-mortem",
    "mémoire de dissidence",
    "considérer l'inverse",
    "audit",
    "critères d'arrêt",
    "refroidissement D3",
)

_DEFAUTS: dict[str, Any] = {
    "monarque": MONARQUE,
    "profils": {"orchestrateur": ORCHESTRATEUR, "controleur": CONTROLEUR},
    "decision": {
        "paliers": ["D0", "D1", "D2", "D3"],
        "grille": {
            "faible": {"peu_couteuse": "D0", "couteuse": "D1", "sans_retour": "D1"},
            "moyen": {"peu_couteuse": "D1", "couteuse": "D2", "sans_retour": "D2"},
            "fort": {"peu_couteuse": "D2", "couteuse": "D3", "sans_retour": "D3"},
        },
        "temps": {
            "D0": {"max": "5min", "ordre": "minutes", "par_etapes": False},
            "D1": {"max": "1h", "ordre": "heure", "par_etapes": False},
            "D2": {"max": None, "ordre": "heures_a_jours", "par_etapes": False},
            "D3": {"max": None, "ordre": "jours_a_semaines", "par_etapes": True},
        },
        "options_min": {
            "D1": {
                "options": 3,
                "statu_quo": True,
                "generateurs": 1,
                "generateurs_decorreles": False,
                "stimuli": ["archetypes", "options_disparues"],
            },
            "D2": {
                "options": 5,
                "statu_quo": True,
                "generateurs": 2,
                "generateurs_decorreles": False,
                "stimuli": ["objectif_par_objectif", "ideal_d_abord"],
            },
            "D3": {
                "options": None,
                "statu_quo": True,
                "generateurs": 3,
                "generateurs_decorreles": True,
                "stimuli": ["boite_morphologique", "regard_dehors"],
            },
        },
        "archetypes": [
            "statu_quo",
            "attendre",
            "essai",
            "a_et_b",
            "se_couvrir",
            "abandonner",
            "deleguer",
            "inverse",
        ],
        "saturation_passes": 2,
        "diversite_finalistes_min": 1,
        "objectifs": {
            "passes": 5,
            "nombre": {"min": 7, "max": 10},
            "nombre_d1": {"min": 3, "max": 5},
            "categories": 11,
        },
        "finalistes": {"min": 3, "max": 7},
        "options_en_parallele": {"min": 3, "max": 4},
        "scenarios": {"min": 3, "max": 4},
        "second_ordre": 2,
        "raisons_contraires": {"min": 2, "max": 3},
        "audit_questions": 12,
        "p3_controles": 9,
        "refroidissement_d3": None,
        "revue_echantillon": {"D0": 0.0, "D1": 0.2, "D2": 1.0, "D3": 1.0},
        "signal_alerte": ["N2", "N3"],
        "delphi_tours": {"min": 2, "max": 3},
        "scoring": "brier",
    },
}


def reglages(surcharges: dict[str, Any] | None = None) -> dict[str, Any]:
    """Une copie neuve des réglages d'essai ; `surcharges` pose des clés pointées
    (« decision.temps.D1.max » : « 3h »)."""
    resultat = copy.deepcopy(_DEFAUTS)
    for cle, valeur in (surcharges or {}).items():
        noeud = resultat
        parties = cle.split(".")
        for partie in parties[:-1]:
            noeud = noeud.setdefault(partie, {})
        noeud[parties[-1]] = copy.deepcopy(valeur)
    return resultat


def iso(moment: datetime) -> str:
    """Un horodatage ISO 8601 UTC, suffixe Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_iso(texte: str) -> datetime:
    """Relit un horodatage ISO 8601 UTC à suffixe Z ; refuse toute autre forme."""
    assert isinstance(texte, str) and texte.endswith("Z"), texte
    return datetime.fromisoformat(texte[:-1] + "+00:00")


class Horloge:
    """L'horloge injectée : un appel sans argument rend un datetime UTC conscient."""

    def __init__(self, moment: datetime = MAINTENANT):
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def _sortie(nom: str) -> dict[str, str]:
    """`sortie` (chemin absolu) et `empreinte` (SHA-256) d'un fichier de `sorties/`."""
    chemin = SORTIES / f"{nom}.md"
    return {
        "sortie": str(chemin),
        "empreinte": hashlib.sha256(chemin.read_bytes()).hexdigest(),
    }


def _passe(origine: str, apport: int, generateur: str, rang: int) -> dict[str, Any]:
    return {
        "origine": origine,
        "apport": apport,
        "generateur": generateur,
        **_sortie(f"{generateur}-passe-{rang}"),
    }


def _option(nom: str, generateur: str) -> dict[str, Any]:
    return {
        "nom": nom,
        "description": f"l'option {nom}",
        "risques": ["un risque"],
        "generateur": generateur,
        "passe": 1,
    }


def fiche_d2() -> dict[str, Any]:
    """Une fiche de décision D2 fictive, au dossier P3 complet : chacun des neuf contrôles passe
    avec les réglages par défaut. Les champs du gabarit gardent leur nom
    ([source privée]). Reliée aux sorties de ses générateurs (HQ-6) : soldat-1
    apporte A, B, C et attendre à sa première passe, soldat-2 le statu quo et l'essai réduit à
    la sienne ; les deux dernières passes n'apportent rien. La sortie de soldat-1 cite aussi le
    statu quo, sa référence : `test_r39_decision__diversite_finalistes_min` lui attribue tous les
    finalistes."""
    return {
        "id": "fiche-essai-0042",
        "decision": "choisir entre A, B et C d'ici le 12 décembre, pour l'atelier fictif",
        "palier": "D2",
        "decideur": MONARQUE,
        "proposant": ORCHESTRATEUR,
        "objectifs": [
            {"nom": f"objectif {i}", "mesure": f"mesure {i}"} for i in range(1, 9)
        ],
        "objectifs_passes": 5,
        "options_examinees": ["A", "B", "C", "statu quo", "attendre", "essai réduit"],
        "rejetees": {"C": "test de ruine échoué"},
        "choix": "A",
        "option_en_tete": "A",
        "raisons": ["raison première", "raison seconde"],
        "probabilites": {"succes": 0.6, "retard": 0.3},
        "hypotheses_porteuses": ["le fournisseur tient ses délais"],
        "signaux": [
            {
                "quoi": "retard du fournisseur",
                "seuil": 17,
                "reponse": "basculer vers B",
                "responsable": "general-essai",
            }
        ],
        "criteres_arret": [
            "si l'atelier n'a pas ouvert au 1er février, on arrête",
            "si le coût passe 3000, on revoit",
        ],
        "dissidence": {
            "auteur": CONTROLEUR,
            "memoire": "le meilleur plaidoyer pour B et l'attaque des hypothèses de A",
            "reponse": "réponse écrite au mémoire, point par point",
        },
        "revue": "2027-02-01",
        "stimuli": ["objectif_par_objectif", "ideal_d_abord"],
        "generateurs": [
            {"nom": "soldat-1", "famille": "famille-a", **_sortie("soldat-1")},
            {"nom": "soldat-2", "famille": "famille-b", **_sortie("soldat-2")},
        ],
        "options": [
            *(_option(n, "soldat-1") for n in ("A", "B", "C", "attendre")),
            *(_option(n, "soldat-2") for n in ("statu quo", "essai réduit")),
        ],
        "passes": [
            _passe("objectif_par_objectif", 4, "soldat-1", 1),
            _passe("objectif_par_objectif", 2, "soldat-2", 1),
            _passe("ideal_d_abord", 0, "soldat-1", 2),
            _passe("archetypes", 0, "soldat-2", 2),
        ],
        "generation_debut": iso(MAINTENANT - timedelta(hours=6)),
        "archetypes_examines": list(_DEFAUTS["decision"]["archetypes"]),
        "finalistes": [
            {
                "nom": "A",
                "generateur": "soldat-1",
                "consequences": ["coup 1", "coup 2"],
            },
            {
                "nom": "B",
                "generateur": "soldat-1",
                "consequences": ["coup 1", "coup 2"],
            },
            {
                "nom": "statu quo",
                "generateur": "soldat-2",
                "consequences": ["coup 1", "coup 2"],
            },
        ],
        "table": {
            "criteres": [
                {"nom": "coût", "evaluateur": "evaluateur-1"},
                {"nom": "délai", "evaluateur": "evaluateur-2"},
            ],
            "options": ["A", "B", "statu quo"],
            "bascule": ["si le coût de A dépasse celui de B de 20 %, B passe en tête"],
        },
        "probabilites_credibles": False,
        "scenarios": ["scénario bas", "scénario médian", "scénario haut"],
        "estimation": {"agents": 3, "tours_delphi": 2},
        "vue_exterieure": [
            {
                "quoi": "délai de livraison",
                "taux_base": 0.3,
                "estimation": 0.5,
                "raison": "le fournisseur a livré deux fois à temps cette année",
            }
        ],
        "premortem": {
            "option": "A",
            "causes": [
                {
                    "cause": "le fournisseur lâche",
                    "sort": "surveillée",
                    "signal": "retard du fournisseur",
                },
                {"cause": "le coût dérape", "sort": "traitée"},
                {"cause": "la demande baisse", "sort": "acceptée"},
            ],
        },
        "raisons_contraires": ["raison contraire une", "raison contraire deux"],
        "audit": [
            {"question": f"question {i}", "reponse": f"réponse {i}"}
            for i in range(1, 13)
        ],
    }


def fiche_d3() -> dict[str, Any]:
    """La même fiche au palier D3 : la P3 48 h avant la décision, le mémoire lu entre les deux."""
    fiche = fiche_d2()
    fiche["palier"] = "D3"
    fiche["p3_le"] = iso(MAINTENANT - timedelta(hours=48))
    fiche["decision_le"] = iso(MAINTENANT)
    fiche["dissidence"]["lu_le"] = iso(MAINTENANT - timedelta(hours=24))
    return fiche


def fiche_d1() -> dict[str, Any]:
    """Une fiche D1 : sa génération a commencé il y a 2 h ; une seule passe, qui apporte."""
    fiche = fiche_d2()
    fiche["palier"] = "D1"
    fiche["generation_debut"] = iso(MAINTENANT - timedelta(hours=2))
    fiche["passes"] = [{"origine": "archetypes", "apport": 2}]
    return fiche


def signature(fiche: dict[str, Any], **champs: Any) -> dict[str, Any]:
    """Une signature conforme de la décision de continuer, par un autre que le proposant."""
    resultat = {
        "signataire": CONTROLEUR,
        "date": iso(MAINTENANT + timedelta(days=1)),
        "choix": "continuer",
        "criteres": [
            {"critere": c, "verdict": "tenu"} for c in fiche["criteres_arret"]
        ],
    }
    resultat.update(champs)
    return resultat


# ---------------------------------------------------------------- la lecture des clés (R39)


def _docstrings(arbre: ast.AST) -> set[int]:
    """Les docstrings, comme [source privée] les exclut."""
    ids = set()
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if isinstance(corps, list) and corps and isinstance(corps[0], ast.Expr):
            v = corps[0].value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                ids.add(id(v))
    return ids


def chaines_du_code(dossier: Path) -> set[str]:
    """Les chaînes littérales du code d'exécution d'un dossier, docstrings exclues."""
    assert dossier.is_dir(), f"dossier absent : {dossier}"
    chaines = set()
    for fichier in sorted(dossier.rglob("*.py")):
        if "__pycache__" in fichier.parts:
            continue
        arbre = ast.parse(fichier.read_text(encoding="utf-8"))
        exclus = _docstrings(arbre)
        for n in ast.walk(arbre):
            if (
                isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and id(n) not in exclus
            ):
                chaines.add(n.value)
    return chaines


def cles_non_lues(dossier: Path, cles: tuple[str, ...]) -> list[str]:
    """Les clés dont le nom pointé entier n'est écrit en littéral nulle part dans le code
    (même règle que X39 : la chaîne vaut la clé, ou commence par la clé suivie d'un point)."""
    chaines = chaines_du_code(dossier)
    return [
        cle
        for cle in cles
        if not any(c == cle or c.startswith(cle + ".") for c in chaines)
    ]
