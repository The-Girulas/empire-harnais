"""V2-8, essais du soldat : les bords du banc de l'orchestrateur et de l'ablation.

Ils s'ajoutent aux essais de l'auteur sans les récrire. Les données sont fictives, sous `tmp_path`.
"""

from __future__ import annotations

import json
import subprocess

import pytest
import yaml

from empire_harnais.banc import cas as cs

from .test_v2_8_ablation import SOUL, abl
from .test_v2_8_cas import IDS, avec_instance, orch, poser_cas, reglages
from .test_v2_8_noter import fiche_juste, par_cas, poser, tout_juste
from .test_v2_8_plan_figer import DEMANDE, FICHE, instance, poser_mission


def test_soldat_un_essai_de_plus_que_k_doit_etre_juste_aussi(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, essais=3)
    poser(res, IDS[0], 4, {**fiche_juste(IDS[0]), "terrain": "chaotique"})
    entree = par_cas(orch().noter(reglages(tmp_path), res))[IDS[0]]
    assert entree["essais_lus"] == 4 and entree["reussi"] is False


def test_soldat_des_cas_donnes_se_notent_seuls(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, essais=3)
    m = orch()
    un = [c for c in m.charger_cas(reglages(tmp_path)) if c.ident == IDS[1]]
    rapport = m.noter(reglages(tmp_path), res, cas=un)
    assert rapport["reussis"] == [IDS[1]] and rapport["taux_reussite"] == 1.0


def test_soldat_les_contributeurs_se_jugent_sur_demande(tmp_path):
    res = tmp_path / "res"
    tout_juste(res, essais=1)
    m = orch()
    r = reglages(tmp_path, {"banc": {"orchestrateur": {"champs": ["contributeurs"]}}})
    rapport = m.noter(r, res, essais=1)
    assert IDS[1] not in rapport["reussis"], "la fiche juste n'a pas le tresorier"
    assert IDS[0] in rapport["reussis"]


def test_soldat_figer_ecrit_le_role_de_l_orchestrateur(tmp_path):
    r, dossier = instance(tmp_path)
    demande, fiche = poser_mission(tmp_path, fiche={**FICHE, "proprietaire": "default"})
    chemin = orch().figer(r, demande=demande, fiche=fiche, source="s")
    entete, _ = cs.lire(chemin.read_text(encoding="utf-8"))
    assert entete["attendu"]["proprietaire"] == "@orchestrateur"


def test_soldat_figer_refuse_un_proprietaire_inconnu_sans_ecrire(tmp_path):
    r, dossier = instance(tmp_path)
    demande, fiche = poser_mission(tmp_path, fiche={**FICHE, "proprietaire": "fantome"})
    with pytest.raises(cs.BancHorsForme) as e:
        orch().figer(r, demande=demande, fiche=fiche, source="s")
    assert "fantome" not in str(e.value) and not dossier.exists()


def test_soldat_le_numero_suit_le_plus_grand_et_non_le_nombre(tmp_path):
    r, dossier = avec_instance(tmp_path)
    poser_cas(dossier, "banc-orchestrateur-009")
    demande, fiche = poser_mission(tmp_path)
    chemin = orch().figer(r, demande=demande, fiche=fiche, source="s", dossier=dossier)
    assert chemin.name == "banc-orchestrateur-010.md"
    assert DEMANDE.strip() in chemin.read_text(encoding="utf-8")


def test_soldat_une_candidate_avec_un_marqueur_de_verdict_est_ecartee(tmp_path):
    from .test_v2_8_rejeu import regl, resultats, version

    depot = tmp_path / "archive"
    depot.mkdir()
    subprocess.run(["git", "init", "-q", str(depot)], check=True)
    fautive = version(
        tmp_path, "v1", "# Fictif\n\nLe taux_reussite du banc est connu.\n"
    )
    fait = orch().rejouer(
        regl(tmp_path), cibles="soul", candidate=fautive,
        resultats=resultats(tmp_path, "v1"), archive=depot,
    )  # fmt: skip
    assert fait.rapport["refus"]["nature"] == "fil-piege"
    assert fait.rapport["verdict_banc"] == "ecarte"


def test_soldat_ablation_une_contrainte_dure_de_niveau_trois_est_gelee():
    texte = "# Titre\n\n## Les Contraintes Dures\n\nLigne gelee.\n\n### Detail\n\nAussi gelee.\n\n## Suite\n\nLigne libre.\n"
    lignes = abl().lignes_permanentes(texte)
    assert [ligne.numero for ligne in lignes] == [13]


def test_soldat_ablation_sans_retour_final_et_octets_conserves(tmp_path):
    soul = tmp_path / "SOUL.md"
    soul.write_bytes("Une.\r\nDeux.\r\nTrois.".encode())
    rendues = abl().variantes(soul, tmp_path / "var")
    assert [(v.dossier / "SOUL.md").read_bytes() for v in rendues] == [
        b"Deux.\r\nTrois.",
        b"Une.\r\nTrois.",
        b"Une.\r\nDeux.\r\n",
    ]


def test_soldat_ablation_une_sortie_vide_est_permise(tmp_path):
    soul = tmp_path / "SOUL.md"
    soul.write_text(SOUL, encoding="utf-8")
    sortie = tmp_path / "var"
    sortie.mkdir()
    assert len(abl().variantes(soul, sortie)) == 3
    index = json.loads((sortie / "index.json").read_text(encoding="utf-8"))
    assert [e["rang"] for e in index] == [1, 2, 3]
    assert yaml.safe_load("a: 1") == {"a": 1}
