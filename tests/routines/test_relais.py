"""A2-6, les deux routines qui livrent en `all` : leur relais lance une fois le script d'origine,
inchangé, `<foyer>/scripts/<script d'origine>`, par l'interpréteur, sous un délai borné. Une
sortie non vide devient une alerte N2 dans la boîte, masquée ; une sortie vide ne donne rien ;
le relais n'écrit rien sur sa sortie quand l'origine réussit ; un échec de l'origine le fait
sortir en échec.
"""

from __future__ import annotations

import time

import pytest

from .conftest import RELAIS, Foyer, faux_secret, octets_sous

PAIRES = sorted(RELAIS.values())


def _origine(foyer: Foyer, nom: str, mode: str, compte, secret: str = "") -> None:
    """Un faux script d'origine qui note chaque lancement, puis parle, se tait ou échoue."""
    corps = {
        "parle": f"print('seuil-depasse ' + {secret!r})\n",
        "tait": "",
        "echoue": "sys.exit(3)\n",
    }[mode]
    (foyer.foyer / "scripts" / nom).write_text(
        "import sys\n"
        f"with open({str(compte)!r}, 'a', encoding='utf-8') as f:\n"
        "    f.write('lance\\n')\n" + corps,
        encoding="utf-8",
    )


def _lancements(compte) -> int:
    return (
        len(compte.read_text(encoding="utf-8").splitlines()) if compte.exists() else 0
    )


@pytest.mark.parametrize(("relais", "origine"), PAIRES)
def test_a2_6_une_origine_qui_parle_donne_une_alerte_n2_masquee(
    routines, tmp_path, monkeypatch, relais, origine
):
    """A2-6 : l'origine parle : une alerte N2 dans la boîte, le faux secret masqué n'y est
    pas ; l'origine est lancée une fois ; la sortie du relais est vide, code 0."""
    foyer = Foyer(tmp_path)
    compte = tmp_path / "compte.txt"
    secret = faux_secret()
    _origine(foyer, origine, "parle", compte, secret)
    r = foyer.lancer(f"amadeus/{relais}")
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""
    assert _lancements(compte) == 1
    etat = foyer.etat(routines, monkeypatch)
    boite = routines.boite(etat)
    assert [a["niveau"] for a in boite] == ["N2"]
    assert "seuil-depasse" in boite[0]["texte"]
    assert secret not in boite[0]["texte"]
    assert secret.encode("utf-8") not in octets_sous(etat), (
        "le faux secret a atteint la boîte"
    )


@pytest.mark.parametrize(("relais", "origine"), PAIRES)
def test_a2_6_une_origine_qui_se_tait_ne_donne_rien(
    routines, tmp_path, monkeypatch, relais, origine
):
    """A2-6 : l'origine se tait : aucune alerte, sortie du relais vide, code 0, un lancement."""
    foyer = Foyer(tmp_path)
    compte = tmp_path / "compte.txt"
    _origine(foyer, origine, "tait", compte)
    r = foyer.lancer(f"amadeus/{relais}")
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""
    assert _lancements(compte) == 1
    assert routines.boite(foyer.etat(routines, monkeypatch)) == []


@pytest.mark.parametrize(("relais", "origine"), PAIRES)
def test_a2_6_une_origine_qui_echoue_fait_sortir_le_relais_en_echec(
    tmp_path, relais, origine
):
    """A2-6 : l'origine échoue : le relais sort avec un code non nul (Hermes livre l'alerte
    d'échec à `failure_deliver`, cron/scheduler.py:3159-3167) ; un seul lancement."""
    foyer = Foyer(tmp_path)
    compte = tmp_path / "compte.txt"
    _origine(foyer, origine, "echoue", compte)
    r = foyer.lancer(f"amadeus/{relais}")
    assert r.returncode != 0
    assert _lancements(compte) == 1


def test_a2_6_le_relais_borne_le_delai_du_script_d_origine(routines, scene):
    """A2-6 : sous un délai borné : une origine qui ne rend pas la main fait sortir le relais en
    échec, dans le délai donné (`relayer(..., delai=)`, en secondes)."""
    origine = scene.racine / "lent.py"
    origine.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    debut = time.monotonic()
    code = routines.relayer(scene.reglages, scene.etat, origine, delai=1)
    assert code != 0
    assert time.monotonic() - debut < 20
