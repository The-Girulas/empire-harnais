"""La casse des chemins dans l'irréversible (V2) : le dossier des autorisations reconnu dans
toute casse que le volume confond, et seulement celle-là.

`sources.ecrit_une_autorisation` juge deux choses : le chemin d'un outil qui écrit (`path`),
par identité sur le volume réel, et le texte des arguments, replié selon la règle mesurée du
volume du dossier (le doute replie : c'est un refus). Les tests tournent sur le disque du Mac
(qui confond les casses) et sur une image APFS sensible, montée pour l'occasion.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from chemins.volumes import insensible, sensible
from empire_harnais.irreversible import crochets

from .conftest import charge, ecrire_empire, profil


@pytest.fixture(scope="module")
def vol_sensible(tmp_path_factory):
    with sensible(tmp_path_factory.mktemp("sensible")) as dossier:
        yield dossier


def armer(monkeypatch, racine: Path, dossier: str | None = None) -> None:
    """La maison, le profil puis le crochet configuré, comme le plugin `empire` le fait."""
    (racine / "hermes" / "profiles").mkdir(parents=True, exist_ok=True)
    (racine / "autorisations").mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(racine))
    profil(monkeypatch, racine, "default")
    regle = str(racine / "Empire/garde/autorisations") if dossier is None else dossier
    crochets.configurer(
        ecrire_empire(racine, {"garde": {"dossier_autorisations": regle}})
    )


@pytest.fixture
def mac(tmp_path, monkeypatch) -> Path:
    racine = insensible(tmp_path / "mac")
    (racine / "Empire/garde/autorisations").mkdir(parents=True)
    armer(monkeypatch, racine)
    return racine


def bloque(outil: str, args: dict) -> bool:
    rendu = crochets.pre_tool_call(**charge(outil, args))
    return rendu is not None and rendu["action"] == "block"


ECRITURES = [
    ("write_file", {"path": "~/empire/GARDE/autorisations/go.yaml"}),
    ("write_file", {"path": "@R/EMPIRE/Garde/Autorisations/go.yaml"}),
    ("terminal", {"command": "cat > ~/EMPIRE/garde/AUTORISATIONS/go.yaml"}),
    ("terminal", {"command": 'tee "$HOME/Empire/Garde/Autorisations/go.yaml"'}),
    ("terminal", {"command": "cd ~ && tee empire/garde/autorisations/go.yaml"}),
    (
        "execute_code",
        {"code": "open(os.environ['HOME'] + '/empire/Garde/autorisations/g.yaml','w')"},
    ),
    (
        "patch",
        {
            "mode": "patch",
            "patch": "*** Add File: ~/empire/GARDE/autorisations/go.yaml\n+x\n",
        },
    ),
]


@pytest.mark.parametrize(
    ("outil", "args"), ECRITURES, ids=[f"{o}-{i}" for i, (o, _) in enumerate(ECRITURES)]
)
def test_sur_le_mac_le_dossier_des_autorisations_se_reconnait_dans_toute_casse(
    mac, outil, args
):
    args = {k: v.replace("@R", str(mac)) for k, v in args.items()}
    assert bloque(outil, args), (outil, args)


def test_un_reglage_ecrit_dans_une_autre_casse_que_le_disque(tmp_path, monkeypatch):
    """`garde.dossier_autorisations` dit EMPIRE/GARDE/AUTORISATIONS, le disque Empire/garde/... :
    c'est le même dossier, le chemin écrit sur le disque se reconnaît."""
    racine = insensible(tmp_path / "mac")
    (racine / "Empire/garde/autorisations").mkdir(parents=True)
    armer(monkeypatch, racine, str(racine / "EMPIRE/GARDE/AUTORISATIONS"))
    assert bloque("write_file", {"path": "~/empire/garde/autorisations/go.yaml"})
    assert bloque("terminal", {"command": "cat > ~/empire/garde/autorisations/go.yaml"})


def test_un_dossier_pas_encore_cree_se_juge_par_la_regle_du_volume(
    tmp_path, monkeypatch
):
    racine = insensible(tmp_path / "mac")
    armer(monkeypatch, racine)
    assert not (racine / "Empire" / "garde").exists()
    assert bloque("write_file", {"path": "~/EMPIRE/Garde/autorisations/go.yaml"})


def test_une_ecriture_ailleurs_passe_toujours(mac):
    assert not bloque("write_file", {"path": "~/empire/garde/autres/go.yaml"})
    assert not bloque("terminal", {"command": "cat > ~/empire/AUTORISATIONS-2/go.yaml"})


# ----------------------------------------- un volume sensible : deux casses, deux dossiers


@pytest.fixture
def autre(vol_sensible, request, monkeypatch) -> Path:
    racine = vol_sensible / request.node.name[:50]
    (racine / "Empire/garde/autorisations").mkdir(parents=True)
    armer(monkeypatch, racine)
    return racine


def test_sur_un_volume_sensible_la_meme_casse_reste_bloquee(autre):
    assert bloque("write_file", {"path": "~/empire/garde/autorisations/go.yaml"})
    assert bloque(
        "terminal", {"command": "cat > $HOME/Empire/garde/autorisations/go.yaml"}
    )


def test_sur_un_volume_sensible_un_dossier_homonyme_n_est_pas_celui_des_autorisations(
    autre,
):
    """`AUTORISATIONS` est un autre dossier : le garde n'y lit rien, l'écriture est libre."""
    assert not bloque("write_file", {"path": "~/empire/garde/AUTORISATIONS/go.yaml"})
    assert not bloque(
        "terminal", {"command": "cat > ~/empire/Garde/autorisations/go.yaml"}
    )


# --------------------------------------- les scripts d'une classe (table.py), nommés en texte


def _classe(script: str):
    from empire_harnais.irreversible.table import Classe

    return Classe.depuis(
        {"nom": "envoi", "nature": "externe", "approbateur": "monarque", "scripts": [script]}
    )


@pytest.mark.parametrize(
    "texte",
    [
        "python freelance/tools/DEPOSIT_APP.PY app_1",
        "python Deposit_App.py",
        "subprocess.run(['python', 'deposit_APP.py'])",
    ],
)
def test_un_script_se_reconnait_dans_toute_casse(texte):
    """Le texte ne dit pas sur quel volume vit le script : la règle est inconnue, et le doute
    replie la casse (c'est un refus)."""
    assert _classe("deposit_app").script_nomme(texte) == "deposit_app"


def test_un_script_a_accent_se_reconnait_dans_l_autre_normalisation():
    """APFS confond NFC et NFD (mesuré) : `dépôt` écrit décomposé ouvre le même fichier."""
    import unicodedata

    nfc = unicodedata.normalize("NFC", "dépôt_lettre")
    nfd = unicodedata.normalize("NFD", "DÉPÔT_LETTRE")
    assert _classe(nfc).script_nomme(f"python {nfd}.py") == nfc


def test_un_autre_nom_ne_se_reconnait_pas():
    assert _classe("deposit_app").script_nomme("ls DEPOSIT_APPS/ my_deposit_app_test.py") is None


def test_un_dossier_atteint_par_un_lien_garde_sa_forme_ecrite(tmp_path, monkeypatch):
    """Le réglage passe par un lien sous la maison : sa forme `~/Lien/…` reste reconnue, même
    si le dossier résolu vit hors de la maison."""
    racine = insensible(tmp_path / "mac")
    (tmp_path / "ailleurs" / "garde" / "autorisations").mkdir(parents=True)
    import os

    os.symlink(tmp_path / "ailleurs", racine / "Lien")
    armer(monkeypatch, racine, str(racine / "Lien" / "garde" / "autorisations"))
    assert bloque("terminal", {"command": "cat > ~/Lien/garde/autorisations/go.yaml"})
    assert bloque("terminal", {"command": "cat > ~/LIEN/Garde/autorisations/go.yaml"})
