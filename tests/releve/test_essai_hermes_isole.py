"""L'essai sur un vrai Hermes isolé (règle 11 de la vague 2), lancé à la demande.

EMPIRE_RELEVE_ESSAI=<racine> nomme un HERMES_HOME isolé (sous /private/tmp/empire-essai-*),
où les profils `poste` et `poste-essai` sont déjà reconstitués, et où la mise à jour est
préparée sous <racine>/../profils/poste/. Le test joue la relève avec le vrai binaire
`hermes` (sauvegarde, config set, profile describe, cron), à blanc puis pour de bon, puis la
défait, et exige l'identité octet pour octet hors des fichiers que Hermes réécrit seul.
La reprise (`gateway restart`) n'est pas jouable ici : elle est remplacée par un témoin.
Sans la variable, le test est sauté : il ne tourne jamais sur la production.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.procedure import appliquer, defaire, preparer

RACINE = os.environ.get("EMPIRE_RELEVE_ESSAI", "")
pytestmark = pytest.mark.skipif(
    not RACINE, reason="essai sur Hermes isolé : EMPIRE_RELEVE_ESSAI absente"
)


@pytest.fixture
def essai() -> Path:
    racine = Path(RACINE).resolve()
    assert str(racine).startswith("/private/tmp/empire-essai-"), (
        "jamais hors d'un Hermes isolé"
    )
    assert racine != Path("~/.hermes").expanduser().resolve()
    return racine


def test_releve_reelle_appliquee_puis_defaite(essai, tmp_path):
    base = essai.parent
    dossier_releves = base / "releves-pytest"
    cfg = {
        "chemins": {"hermes": str(essai)},
        "garde": {
            "dossier_autorisations": str(base / "autorisations-pytest"),
            "journal": str(base / "garde-pytest.jsonl"),
            "dossier_alias": str(base / "bin-alias"),
        },
        "commandes": {"hermes": ["/home/exemple/.local/bin/hermes"]},
        "releve": {"dossier": str(dossier_releves)},
    }
    chemin_cfg = base / "empire-pytest.yaml"
    chemin_cfg.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    reglages = config.charger(chemin_cfg)
    poste = essai / "profiles" / "poste"
    source = base / "profils" / "poste"
    secrets = reglages["releve"]["secrets_non_lus"]

    assert preparer("poste", source, reglages, executer=True).code == 0
    r = appliquer("poste", reglages, executer=True, redemarrer=False)
    assert r.code == 1  # sans autorisation : refus, rien n'est fait
    (base / "autorisations-pytest").mkdir(exist_ok=True)
    echeance = (dt.datetime.now().astimezone() + dt.timedelta(hours=1)).isoformat()
    (base / "autorisations-pytest" / "C3-essai.yaml").write_text(
        yaml.safe_dump(
            {
                "fiche": "C3-essai",
                "cibles": ["profil:poste", "profil:default"],
                "echeance": echeance,
            }
        )  # fmt: skip
    )
    avant = empreinte(poste, secrets)
    assert appliquer("poste", reglages, redemarrer=False).code == 0  # à blanc
    assert comparer(avant, empreinte(poste, secrets), [], ()) == []
    r = appliquer("poste", reglages, executer=True, redemarrer=False)
    assert r.code == 0, r.lignes
    r = defaire("poste", reglages, executer=True, redemarrer=False)
    assert r.code == 0, r.lignes
    ecarts = comparer(
        avant, empreinte(poste, secrets), reglages["releve"]["reecrits_par_hermes"], ()
    )
    assert ecarts == []
    comparaison = json.loads(
        (dossier_releves / "poste" / "comparaison.json").read_text()
    )
    assert comparaison["ecarts"] == []
