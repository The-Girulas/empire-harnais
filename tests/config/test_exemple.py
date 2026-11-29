"""L'exemple `empire.yaml` : complet, conforme au schéma, porteur des corrections de J0 et de C1."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.config import (
    charger,
    charger_detail,
    lire_schema,
    valeur,
    verifier_schema,
)

from .conftest import DONNEES, EXEMPLE

CORRESPONDANCE = yaml.safe_load(
    (DONNEES / "cles_exigences.yaml").read_text(encoding="utf-8")
)


def brut():
    return yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))


def feuilles(noeud, prefixe=""):
    if isinstance(noeud, dict):
        for cle, x in noeud.items():
            yield from feuilles(x, f"{prefixe}.{cle}" if prefixe else str(cle))
    elif isinstance(noeud, list):
        for x in noeud:
            yield from feuilles(x, prefixe)
    else:
        yield prefixe, noeud


def test_le_schema_est_du_json_du_sous_ensemble():
    schema = json.loads(config.SCHEMA.read_text(encoding="utf-8"))
    verifier_schema(schema)
    assert schema["additionalProperties"] is False


def test_l_exemple_est_accepte_avec_les_modules_reels():
    res = charger_detail(EXEMPLE)
    assert res.erreurs == [], "\n".join(e.ligne() for e in res.erreurs)


def test_l_exemple_est_accepte_sans_aucun_module(modules):
    res = charger_detail(EXEMPLE, dossier_modules=modules)
    assert res.erreurs == [], "\n".join(e.ligne() for e in res.erreurs)


@pytest.mark.parametrize("cle_exigence", sorted(CORRESPONDANCE))
def test_chaque_cle_des_exigences_a_sa_place(cle_exigence):
    donnees = brut()
    for cle in CORRESPONDANCE[cle_exigence]:
        valeur(donnees, cle)  # KeyError si la clé manque dans l'exemple


def test_la_correspondance_couvre_tout_le_paragraphe_3():
    """Relu sur le registre lui-même quand il est là ($EMPIRE_EXIGENCES), sinon sauté."""
    source = os.environ.get("EMPIRE_EXIGENCES")
    if not source or not Path(source).is_file():
        pytest.skip("EMPIRE_EXIGENCES absent : registre hors du dépôt")
    lignes = Path(source).read_text(encoding="utf-8").splitlines()
    debut = lignes.index("## 3. Les paramètres du harnais")
    fin = next(
        i
        for i in range(debut + 1, len(lignes))
        if lignes[i].startswith("### L'ébauche")
    )
    cles = set()
    for ligne in lignes[debut:fin]:
        if ligne.startswith("| `"):
            cles.update(re.findall(r"`([^`]+)`", ligne.split("|")[1]))
    assert cles == set(CORRESPONDANCE)


def test_toutes_les_cles_du_schema_sont_dans_l_exemple():
    """L'exemple montre chaque réglage que le schéma connaît, ou le defauts.yaml commenté du
    module qui le porte : l'exemple ne recopie pas les défauts des modules (une copie figée
    dans le fichier de l'utilisateur masquerait leurs changements).

    Dans une table d'entrées de même forme (les niveaux du patron, les tâches de la passerelle :
    toutes renvoient au même $defs), une clé facultative montrée dans une entrée suffit : le
    module compare ses niveaux à ceux des réglages, et l'absence y est une valeur.
    """
    schema = lire_schema()
    modules, _ = config.defauts_modules()
    donnees = brut()
    for defauts in modules.values():
        donnees = config.fusionner(defauts, donnees)
    # Les motifs de secrets du socle ne sont pas recopiés (tests/config/test_doublons.py).
    donnees = config.fusionner({"secrets": config.SOCLE["secrets"]}, donnees)
    # Déclarées, jamais posées par défaut : les étapes 3 et 4 n'ont pas de porte
    # (patron/contrats.yaml), mais un playbook peut en régler une.
    facultatives = {"playbooks.portes_par_etape.3", "playbooks.portes_par_etape.4"}
    # Retirée par X4 de l'intégration de la vague 2, admise encore pour les fichiers d'instance.
    facultatives.add("organisation.eclaireur_veille")
    # Retirée par D-7 (la revue adverse avant le go), admise encore pour les fichiers d'instance.
    facultatives.add("modeles.carte_sensible")

    def cles_des_entrees(s, d):
        refs = {p.get("$ref") for p in s.get("properties", {}).values()}
        if len(refs) != 1 or None in refs or not isinstance(d, dict):
            return set()
        return {k for x in d.values() if isinstance(x, dict) for k in x}

    def manquantes(s, d, chemin, voisines=frozenset()):
        s = config.resoudre(s, schema)
        entrees = cles_des_entrees(s, d)
        for cle, sous in s.get("properties", {}).items():
            ici = f"{chemin}.{cle}" if chemin else cle
            if not isinstance(d, dict) or cle not in d:
                if cle not in voisines and ici not in facultatives:
                    yield ici
            elif isinstance(d[cle], dict):
                yield from manquantes(sous, d[cle], ici, entrees)

    assert list(manquantes(schema, donnees, "")) == []


def test_corrections_de_j0_et_de_c1():
    donnees = brut()
    assert valeur(donnees, "profils.orchestrateur") == "default"
    assert valeur(donnees, "modeles.selection.origine") == "toute"
    assert valeur(donnees, "modeles.selection.critere") == "qualite_prix"
    assert valeur(donnees, "modeles.selection.index.source") == "artificial_analysis"
    assert valeur(donnees, "organisation.plafond_agents") is None
    # Décision du 18/11 (« Candidatures ») : 15 par jour, le maximum observé plus un tiers.
    assert valeur(donnees, "generaux.chasseur.plafonds_jour.candidatures") == 15
    assert valeur(donnees, "canaux.telegram") is False
    valeurs = [v for _, v in feuilles(donnees)]
    assert "amadeus" not in valeurs, "le profil par défaut s'appelle default"
    assert not any(isinstance(v, str) and "chin" in v.lower() for v in valeurs)


def test_le_plafond_du_chasseur_passe_au_dela_de_10(ecrire):
    texte = EXEMPLE.read_text(encoding="utf-8").replace(
        "candidatures: 15", "candidatures: 25", 1
    )
    reglages = charger(ecrire("plafond.yaml", texte))
    assert valeur(reglages, "generaux.chasseur.plafonds_jour.candidatures") == 25
    texte0 = EXEMPLE.read_text(encoding="utf-8").replace(
        "candidatures: 15", "candidatures: 0", 1
    )
    assert charger_detail(ecrire("zero.yaml", texte0)).erreurs


def test_le_monarque_et_les_profils_sont_des_parametres(ecrire):
    texte = EXEMPLE.read_text(encoding="utf-8")
    texte = re.sub(
        r"^monarque: .*$", 'monarque: "Une autre"', texte, count=1, flags=re.M
    )
    texte = re.sub(
        r"^  orchestrateur: default",
        "  orchestrateur: chef",
        texte,
        count=1,
        flags=re.M,
    )
    reglages = charger(ecrire("autre.yaml", texte))
    assert valeur(reglages, "monarque") == "Une autre"
    assert valeur(reglages, "profils.orchestrateur") == "chef"


def test_l_exemple_n_a_aucun_secret_ni_nom_personnel():
    """Ni nom personnel, ni valeur à forme de secret : les motifs du socle (secrets.motifs),
    ceux mêmes que le flux refuse, ne trouvent rien dans l'exemple."""
    texte = EXEMPLE.read_text(encoding="utf-8")
    for interdit in ("Dupont", "Pegase", "Orion", "api_key", "token:"):
        assert interdit not in texte
    for motif in config.du_socle("secrets.motifs"):
        assert not re.search(motif, texte), motif
