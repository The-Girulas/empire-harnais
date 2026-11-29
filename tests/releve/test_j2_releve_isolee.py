"""A7 hors du bac (B1) : la relève de default appliquée puis défaite sur un essai reconstitué, dans
un Hermes isolé, sous la règle 11, lancée à la demande par le pilote.

EMPIRE_RELEVE_ESSAI_J2=<foyer> nomme un HERMES_HOME isolé dans ~/essais/<paquet>, jamais sous
/private/tmp ([source privée], « Le pilote, pour ses propres essais hors du
bac »), où default (la racine) et default-essai sont reconstitués. À côté du foyer :
`profils/default/` (la mise à jour assemblée, son releve.yaml) et `releve-default.json` (le relevé
du default du foyer, dont releve.yaml porte l'empreinte). Le test joue, avec le vrai binaire
`hermes`, la relève par l'option d'essai : préparer, appliquer (témoin à la place du redémarrage),
défaire ; il exige une comparaison sans écart, default-essai supprimé, et la racine inchangée
hors des fichiers que Hermes réécrit seul. Sans la variable, le test est sauté : il ne tourne
jamais sur la production, ni dans le bac.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.releve.empreinte import RACINE_HORS_DEFAULT, comparer, empreinte
from empire_harnais.releve.procedure import appliquer, defaire, preparer

RACINE = os.environ.get("EMPIRE_RELEVE_ESSAI_J2", "")
# Lus à l'import, avant que conftest.py ne redirige HOME.
ESSAIS = Path("~/essais").expanduser().resolve()
PRODUCTION = Path("~/.hermes").expanduser().resolve()
HERMES = "/home/exemple/.local/bin/hermes"

pytestmark = pytest.mark.skipif(
    not RACINE,
    reason="relève de default sur un Hermes isolé : EMPIRE_RELEVE_ESSAI_J2 absente",
)


@pytest.fixture
def foyer() -> Path:
    racine = Path(RACINE).resolve()
    assert racine.is_relative_to(ESSAIS), "le foyer vit sous ~/essais/<paquet>"
    assert not str(racine).startswith(("/private/tmp", "/tmp")), (
        "jamais sous /private/tmp"
    )
    assert racine != PRODUCTION and not racine.is_relative_to(PRODUCTION)
    assert (racine / "profiles" / "default-essai").is_dir(), "default-essai reconstitué"
    return racine


def test_releve_de_default_a_blanc_sur_l_essai_reconstitue(foyer):
    """A7-8, R08 : la relève de default jouée sur default-essai puis défaite rend l'empreinte
    d'avant ; default-essai est supprimé ; la racine n'est pas écrite."""
    base = foyer.parent
    cfg = {
        "chemins": {"hermes": str(foyer)},
        "garde": {
            "dossier_autorisations": str(base / "autorisations-pytest"),
            "journal": str(base / "garde-pytest.jsonl"),
            "dossier_alias": str(base / "bin-alias"),
        },
        "commandes": {"hermes": [HERMES]},
        "releve": {"dossier": str(base / "releves-pytest")},
    }
    chemin_cfg = base / "empire-pytest.yaml"
    chemin_cfg.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    reglages = config.charger(chemin_cfg)
    source = base / "profils" / "default"
    releve = base / "releve-default.json"
    secrets = reglages["releve"]["secrets_non_lus"]
    reecrits = reglages["releve"]["reecrits_par_hermes"]

    rp = preparer("default", source, reglages, executer=True, releve=releve, essai=True)
    assert rp.code == 0, rp.lignes
    (base / "autorisations-pytest").mkdir(exist_ok=True)
    echeance = (dt.datetime.now().astimezone() + dt.timedelta(hours=1)).isoformat()
    (base / "autorisations-pytest" / "C3-essai-default.yaml").write_text(
        yaml.safe_dump(
            {
                "fiche": "C3-essai-default",
                "cibles": rp.donnees["cibles_requises"],
                "echeance": echeance,
            }
        )  # fmt: skip
    )
    avant_racine = empreinte(foyer, secrets, racine_sautee=RACINE_HORS_DEFAULT)
    ra = appliquer("default", reglages, executer=True, redemarrer=False, essai=True)
    assert ra.code == 0, ra.lignes
    rd = defaire("default", reglages, executer=True, redemarrer=False, essai=True)
    assert rd.code == 0, rd.lignes
    assert rd.donnees["ecarts"] == []
    comparaison = json.loads(
        (base / "releves-pytest" / "default-essai" / "comparaison.json").read_text()
    )
    assert comparaison["ecarts"] == []
    assert not (foyer / "profiles" / "default-essai").exists()
    apres_racine = empreinte(foyer, secrets, racine_sautee=RACINE_HORS_DEFAULT)
    assert comparer(avant_racine, apres_racine, reecrits, ()) == []
