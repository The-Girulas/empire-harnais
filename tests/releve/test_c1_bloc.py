"""C1-6 : plusieurs relèves dans un même bloc, `procedure.appliquer_bloc` et `empire releve bloc`.

Spécification : [source privée]. Sources factices et
doublure des trois bots : donnees_c1/fabrique.py ; Hermes est tenu par doublure_hermes.py, dont
DOUBLURE_ECHEC fait échouer un appel. « Aucune commande Hermes » : le journal de la doublure ne
s'allonge pas. Le redémarrage est remplacé par son témoin (`redemarrer=False`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.cli import main
from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.procedure import ErreurUsage, preparer

from .conftest import lire_journal_doublure
from .donnees_c1 import fabrique as f

PANNE = "panne-c1-chasseur"  # une valeur que seule la source factice du Chasseur porte


def _bloc():
    from empire_harnais.releve import procedure

    return procedure.appliquer_bloc


def _cibles(bot: str) -> list[str]:
    return ["profil:default", f"profil:{bot}", "services_demarrage"]


@pytest.fixture
def racine(hermes: Path):
    f.poser_doublure(hermes)
    yield hermes
    f.remettre_droits(hermes)


@pytest.fixture
def reglages_c1(ecrire_config, racine):
    return f.reglages(ecrire_config, racine)


@pytest.fixture
def sources(tmp_path):
    return {bot: f.source_factice(tmp_path, bot) for bot in f.BOTS}


def _preparer(bots, sources, reglages):
    for bot in bots:
        r = preparer(bot, sources[bot], reglages, executer=True)
        assert r.code == 0, r.lignes


def _empreintes(racine, reglages):
    secrets = reglages["releve"]["secrets_non_lus"]
    return {bot: empreinte(racine / "profiles" / bot, secrets) for bot in f.BOTS}


def _inchanges(avant, apres, bots, reecrits=()):
    return {bot: comparer(avant[bot], apres[bot], reecrits, ()) for bot in bots}


# ------------------------------------------------------------------ (a) l'usage


@pytest.mark.parametrize(
    "profils", [[], ["poste", "chasseur", "poste"]], ids=["vide", "double"]
)
def test_c1_6_a_une_liste_vide_ou_un_profil_deux_fois_est_une_erreur_d_usage(
    profils, tmp_path, reglages_c1, sources, autoriser
):
    """C1-6 (a) : ErreurUsage ; rien n'est écrit."""
    _preparer(f.BOTS, sources, reglages_c1)
    autoriser(sorted({c for b in f.BOTS for c in _cibles(b)}), fiche="C3-essai-bloc")
    n = len(lire_journal_doublure(tmp_path))
    with pytest.raises(ErreurUsage):
        _bloc()(profils, reglages_c1, executer=True, redemarrer=False)
    assert len(lire_journal_doublure(tmp_path)) == n
    assert [f.phase(tmp_path, b) for b in f.BOTS] == ["preparee"] * 3


# ------------------------------------------------------------------ (b) tout jugé avant d'écrire


def _non_preparee(tmp_path, sources, reglages):
    _preparer(("poste", "chasseur"), sources, reglages)
    return sorted({c for b in f.BOTS for c in _cibles(b)})


def _sans_autorisation(tmp_path, sources, reglages):
    _preparer(f.BOTS, sources, reglages)
    return sorted({c for b in ("poste", "chasseur") for c in _cibles(b)})


def _source_changee(tmp_path, sources, reglages):
    _preparer(f.BOTS, sources, reglages)
    (sources["juriste"] / "SOUL.md").write_text(
        "# juriste\nChangé après la préparation.\n"
    )
    return sorted({c for b in f.BOTS for c in _cibles(b)})


@pytest.mark.parametrize("cas", [_non_preparee, _sans_autorisation, _source_changee],
                         ids=["juriste-non-preparee", "juriste-sans-autorisation",
                              "source-du-juriste-changee"])  # fmt: skip
def test_c1_6_b_un_seul_refus_et_rien_n_est_ecrit(
    cas, tmp_path, racine, reglages_c1, sources, autoriser
):
    """C1-6 (b) : le refus du dernier profil arrête le bloc avant toute écriture : code 1, le
    profil nommé, aucune commande Hermes, aucune phase changée, aucun profil touché."""
    autoriser(cas(tmp_path, sources, reglages_c1), fiche="C3-essai-bloc")
    phases = [f.phase(tmp_path, b) for b in f.BOTS]
    avant = _empreintes(racine, reglages_c1)
    n = len(lire_journal_doublure(tmp_path))
    r = _bloc()(list(f.BOTS), reglages_c1, executer=True, redemarrer=False)
    assert r.code == 1, r.lignes
    assert "juriste" in "\n".join(r.lignes)
    assert len(lire_journal_doublure(tmp_path)) == n
    assert [f.phase(tmp_path, b) for b in f.BOTS] == phases
    apres = _empreintes(racine, reglages_c1)
    assert _inchanges(avant, apres, f.BOTS) == {b: [] for b in f.BOTS}


# ------------------------------------------------------------------ (c), (e), (f) l'ordre, sans échec


@pytest.mark.parametrize(
    "ordre",
    [["poste", "chasseur", "juriste"], ["juriste", "poste", "chasseur"]],
    ids=["ordre-de-J3", "autre-ordre"],
)
def test_c1_6_c_e_f_les_releves_se_jouent_dans_l_ordre_des_arguments(
    ordre, tmp_path, reglages_c1, sources, autoriser
):
    """C1-6 (c), (e), (f) : une à une, dans l'ordre des arguments ; code 0 ; chaque phase
    appliquee ; donnees["profils"] dans l'ordre du bloc."""
    _preparer(f.BOTS, sources, reglages_c1)
    autoriser(sorted({c for b in f.BOTS for c in _cibles(b)}), fiche="C3-essai-bloc")
    n = len(lire_journal_doublure(tmp_path))
    r = _bloc()(ordre, reglages_c1, executer=True, redemarrer=False)
    assert r.code == 0, r.lignes
    assert f.ordre_du_journal(tmp_path, depuis=n) == ordre
    assert [f.phase(tmp_path, b) for b in ordre] == ["appliquee"] * 3
    entrees = r.donnees["profils"]
    assert [(e["profil"], e["phase"]) for e in entrees] == [
        (b, "appliquee") for b in ordre
    ]


# ------------------------------------------------------------------ (d) l'arrêt et le retour du seul profil en échec


def test_c1_6_d_au_premier_echec_seul_le_profil_en_echec_est_defait(
    tmp_path, racine, reglages_c1, autoriser, monkeypatch
):
    """C1-6 (d) : le Chasseur échoue en pleine mise à jour (un config set refusé par la doublure,
    après la pose de son SOUL et d'un premier réglage). Il est défait, octet pour octet ; la Poste
    reste relevée ; le Juriste n'est pas touché ; code 1, le Chasseur nommé."""
    sources = {
        "poste": f.source_factice(tmp_path, "poste"),
        "chasseur": f.source_factice(
            tmp_path,
            "chasseur",
            reglages_={"agent.max_turns": 60, "display.panne_c1": PANNE},
        ),
        "juriste": f.source_factice(tmp_path, "juriste"),
    }
    _preparer(f.BOTS, sources, reglages_c1)
    autoriser(sorted({c for b in f.BOTS for c in _cibles(b)}), fiche="C3-essai-bloc")
    avant = _empreintes(racine, reglages_c1)
    n = len(lire_journal_doublure(tmp_path))
    monkeypatch.setenv("DOUBLURE_ECHEC", PANNE)

    r = _bloc()(list(f.BOTS), reglages_c1, executer=True, redemarrer=False)

    assert r.code == 1, r.lignes
    assert "chasseur" in "\n".join(r.lignes)
    appels = lire_journal_doublure(tmp_path)[n:]
    assert any(PANNE in a for argv in appels for a in argv), (
        "la panne n'a pas été jouée"
    )
    # Le Chasseur : défait, comme par defaire --executer.
    assert f.phase(tmp_path, "chasseur") == "defaite"
    apres = _empreintes(racine, reglages_c1)
    reecrits = reglages_c1["releve"]["reecrits_par_hermes"]
    assert comparer(avant["chasseur"], apres["chasseur"], reecrits, ()) == []
    # La Poste : relevée, sa pièce posée intacte.
    assert f.phase(tmp_path, "poste") == "appliquee"
    soul = (racine / "profiles" / "poste" / "SOUL.md").read_text(encoding="utf-8")
    assert soul == (sources["poste"] / "SOUL.md").read_text(encoding="utf-8")
    # Le Juriste : ni commande, ni phase changée, ni fichier touché.
    assert f.phase(tmp_path, "juriste") == "preparee"
    assert "juriste" not in [f.profil_de(argv) for argv in appels]
    assert comparer(avant["juriste"], apres["juriste"], (), ()) == []
    entrees = [(e["profil"], e["phase"]) for e in r.donnees["profils"]]
    assert entrees == [
        ("poste", "appliquee"),
        ("chasseur", "defaite"),
        ("juriste", "preparee"),
    ]


# ------------------------------------------------------------------ (g) à blanc


def test_c1_6_g_a_blanc_rien_n_est_fait(
    tmp_path, racine, reglages_c1, sources, autoriser
):
    """C1-6 (g) : sans executer, code 0, aucune commande Hermes, aucune phase changée, aucun
    profil touché."""
    _preparer(f.BOTS, sources, reglages_c1)
    autoriser(sorted({c for b in f.BOTS for c in _cibles(b)}), fiche="C3-essai-bloc")
    avant = _empreintes(racine, reglages_c1)
    n = len(lire_journal_doublure(tmp_path))
    r = _bloc()(list(f.BOTS), reglages_c1, executer=False)
    assert r.code == 0, r.lignes
    assert len(lire_journal_doublure(tmp_path)) == n
    assert [f.phase(tmp_path, b) for b in f.BOTS] == ["preparee"] * 3
    assert _inchanges(avant, _empreintes(racine, reglages_c1), f.BOTS) == {
        b: [] for b in f.BOTS
    }


# ------------------------------------------------------------------ la ligne de commande


def test_c1_6_la_ligne_de_commande(tmp_path, reglages_c1, sources, autoriser, capsys):
    """C1-6 : `empire releve bloc poste chasseur juriste` rend 0 à blanc ; un profil nommé deux
    fois rend 2."""
    _preparer(f.BOTS, sources, reglages_c1)
    autoriser(sorted({c for b in f.BOTS for c in _cibles(b)}), fiche="C3-essai-bloc")
    cfg = str(tmp_path / "empire.yaml")
    code = main(["releve", "bloc", "poste", "chasseur", "juriste", "--config", cfg])
    sortie = capsys.readouterr().out
    assert code == 0, sortie
    assert main(["releve", "bloc", "poste", "poste", "--config", cfg]) == 2
