"""M3-5 · (c) Le corps du plaidoyer de R70 : `empire cartes plaidoyer-corps`.

`plaidoyer-corps --fiche <fichier YAML ou JSON> --corps <fichier>` prend la demande de
`personnel.jugements.demande_plaidoyer(fiche, reglages)`. Le corps est le JSON d'un objet qui
porte exactement `consigne` (un texte fixe du module : plaider contre le penchant du Monarque) et
`champs` (les quatre champs de la demande, rien d'autre). La sortie standard donne `assignee`
(`profils.controleur`), le chemin du corps et son SHA-256. Aucune demande : code 1, la raison
nommée, rien d'écrit. Consigne et secrets comme en M3-3.
Source : `[source privée]`, M3-5.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from .aides import (
    CONTROLEUR,
    cles,
    ecrire_config,
    faux_secret,
    formes_du_chemin,
    lancer,
    phrase_temoin,
    sha256,
    textes,
)

CHAMPS_DE_LA_DEMANDE = {"situation", "options", "penchant", "raisons"}
CHAMPS_D_AMADEUS = {"avis", "analyse"}


def _fiche(temoin: str, situation: str = "Le Monarque hésite entre deux voies.") -> dict:
    """Une fiche de décision personnelle : le penchant du Monarque écrit, aucun signe ; un avis et
    une analyse d'Amadeus, qui portent la phrase témoin."""
    return {
        "situation": situation,
        "options": ["partir", "rester", "statu quo"],
        "penchant": {"option": "partir", "raisons": ["le calme", "la mer"]},
        "signes": [],
        "avis": f"l'avis d'Amadeus : {temoin}",
        "analyse": f"l'analyse d'Amadeus : {temoin}",
    }


def _ecrire(racine: Path, fiche: dict, forme: str = "yaml", nom: str = "fiche") -> Path:
    chemin = racine / f"{nom}.{forme}"
    if forme == "yaml":
        chemin.write_text(yaml.safe_dump(fiche, allow_unicode=True), encoding="utf-8")
    else:
        chemin.write_text(json.dumps(fiche, ensure_ascii=False), encoding="utf-8")
    return chemin


def _plaider(capsys, racine: Path, fiche: Path, nom: str = "corps.json"):
    cfg = ecrire_config(racine)
    corps = racine / "sorties" / nom
    corps.parent.mkdir(exist_ok=True)
    return lancer(
        capsys, "plaidoyer-corps", "--fiche", fiche, "--corps", corps, "--config", cfg
    ), corps


def test_m3_5_le_corps_porte_exactement_consigne_et_champs(tmp_path, capsys):
    """M3-5 : le corps porte exactement `consigne` et `champs` ; les clés de `champs` sont
    exactement `situation`, `options`, `penchant`, `raisons`, tirées de la fiche."""
    fiche = _fiche(phrase_temoin())
    resultat, corps = _plaider(capsys, tmp_path, _ecrire(tmp_path, fiche))
    assert resultat.code == 0, resultat.texte
    objet = json.loads(corps.read_text(encoding="utf-8"))
    assert set(objet) == {"consigne", "champs"}
    assert set(objet["champs"]) == CHAMPS_DE_LA_DEMANDE
    assert objet["champs"]["situation"] == fiche["situation"]
    assert list(objet["champs"]["options"]) == fiche["options"]
    assert objet["champs"]["penchant"] == fiche["penchant"]["option"]
    assert list(objet["champs"]["raisons"]) == fiche["penchant"]["raisons"]


def test_m3_5_ni_champ_ni_texte_d_amadeus(tmp_path, capsys):
    """M3-5 : une fiche qui porte `avis` et `analyse` avec une phrase témoin construite à
    l'exécution : le corps n'a ni le nom du champ ni la phrase."""
    temoin = phrase_temoin()
    resultat, corps = _plaider(capsys, tmp_path, _ecrire(tmp_path, _fiche(temoin)))
    assert resultat.code == 0, resultat.texte
    texte = corps.read_text(encoding="utf-8")
    assert cles(json.loads(texte)) & CHAMPS_D_AMADEUS == set()
    assert temoin not in texte


def test_m3_5_la_consigne_est_un_texte_fixe_du_module(tmp_path, capsys):
    """M3-5 : `consigne` est un texte fixe du module, le même pour deux fiches, qui dit de
    plaider contre le penchant."""
    un, corps_un = _plaider(
        capsys,
        tmp_path,
        _ecrire(tmp_path, _fiche(phrase_temoin()), nom="un"),
        "un.json",
    )
    autre = _fiche(phrase_temoin(), situation="Le Monarque pèse une autre décision.")
    deux, corps_deux = _plaider(
        capsys, tmp_path, _ecrire(tmp_path, autre, nom="deux"), "deux.json"
    )
    assert un.code == 0 and deux.code == 0
    consigne = json.loads(corps_un.read_text(encoding="utf-8"))["consigne"]
    assert isinstance(consigne, str) and consigne.strip()
    assert consigne == json.loads(corps_deux.read_text(encoding="utf-8"))["consigne"]
    assert "penchant" in consigne


def test_m3_5_une_fiche_json_vaut_une_fiche_yaml(tmp_path, capsys):
    """M3-5 : la fiche est un fichier YAML ou JSON ; les deux donnent le même corps."""
    fiche = _fiche(phrase_temoin())
    en_yaml, corps_yaml = _plaider(
        capsys, tmp_path, _ecrire(tmp_path, fiche, "yaml"), "y.json"
    )
    en_json, corps_json = _plaider(
        capsys, tmp_path, _ecrire(tmp_path, fiche, "json"), "j.json"
    )
    assert en_yaml.code == 0 and en_json.code == 0, en_yaml.texte + en_json.texte
    assert json.loads(corps_yaml.read_text(encoding="utf-8")) == json.loads(
        corps_json.read_text(encoding="utf-8")
    )


def test_m3_5_la_sortie_standard_donne_l_assigne_le_chemin_et_l_empreinte(
    tmp_path, capsys
):
    """M3-5 : la sortie standard donne `assignee` (`profils.controleur`), le chemin du corps et
    son SHA-256 ; le corps est consigné tel quel."""
    resultat, corps = _plaider(
        capsys, tmp_path, _ecrire(tmp_path, _fiche(phrase_temoin()))
    )
    assert resultat.code == 0, resultat.texte
    rendu = resultat.json()
    assert rendu["assignee"] == CONTROLEUR
    valeurs = textes(rendu)
    assert sha256(corps) in valeurs
    assert formes_du_chemin(corps) & set(valeurs)


def test_m3_5_sans_penchant_code_1_rien_d_ecrit(tmp_path, capsys):
    """M3-5 : penchant non écrit : aucune demande, code 1, la raison nommée, aucun fichier."""
    fiche = _fiche(phrase_temoin())
    del fiche["penchant"]
    resultat, corps = _plaider(capsys, tmp_path, _ecrire(tmp_path, fiche))
    assert resultat.code == 1, resultat.texte
    assert not corps.exists()
    assert "penchant" in resultat.texte


def test_m3_5_un_signe_de_l_ecran_code_1_rien_d_ecrit(tmp_path, capsys):
    """M3-5 : avec le signe `danger` : aucune demande, code 1, la raison nommée (le signe ou
    l'écran), aucun fichier."""
    fiche = _fiche(phrase_temoin())
    fiche["signes"] = ["danger"]
    resultat, corps = _plaider(capsys, tmp_path, _ecrire(tmp_path, fiche))
    assert resultat.code == 1, resultat.texte
    assert not corps.exists()
    assert any(mot in resultat.texte for mot in ("signe", "écran", "danger")), (
        resultat.texte
    )


def test_m3_5_un_faux_secret_refuse_tout(tmp_path, capsys):
    """M3-5, secrets comme en M3-3 : une valeur à forme de secret dans la situation : code 1, le
    champ nommé, aucun fichier, la valeur jamais montrée."""
    secret = faux_secret()
    fiche = _fiche(phrase_temoin(), situation=f"Le Monarque a reçu {secret}.")
    resultat, corps = _plaider(capsys, tmp_path, _ecrire(tmp_path, fiche))
    assert resultat.code == 1, resultat.texte
    assert not corps.exists()
    assert secret not in resultat.texte
    assert "situation" in resultat.texte
