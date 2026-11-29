"""V2-10, les motifs `approvals.deny` : V210-9 (leur forme), V210-10 (face au filtre réel de
Hermes), V210-12 (la fusion avec les motifs déjà posés).

Spécification : [source privée].
"""

from __future__ import annotations

import pytest
import yaml

from .montage_v2_10 import (
    SOUS_COMMANDES,
    bloque,
    bloque_texte_entier,
    charger_detection,
    hermes_present,
    module,
    reglages_base,
)

SANS_HERMES = pytest.mark.skipif(
    not hermes_present(), reason="Hermes absent de cette machine"
)


def _motifs(**gardes):
    return module().motifs_deny(reglages_base(None, gardes or None))


# ------------------------------------------------------------------ V210-9, la forme


def test_v210_9_une_liste_de_textes_propres_sans_doublon():
    motifs = _motifs()
    assert isinstance(motifs, list) and motifs
    for motif in motifs:
        assert isinstance(motif, str) and motif.strip(), motif
        assert motif == motif.strip(), f"blanc aux bords : {motif!r}"
    assert len(set(motifs)) == len(motifs)


def test_v210_9_la_meme_entree_rend_la_meme_liste():
    assert _motifs() == _motifs()


def test_v210_9_le_yaml_rend_la_liste():
    motifs = _motifs()
    texte = yaml.safe_dump({"approvals": {"deny": motifs}}, allow_unicode=True)
    assert yaml.safe_load(texte) == {"approvals": {"deny": motifs}}


def test_v210_9_commandes_absentes_le_programme_hermes():
    m = module()
    reglages = reglages_base(None)
    del reglages["commandes"]
    motifs = m.motifs_deny(reglages)
    assert bloque_texte_entier("hermes config set a b", motifs)


@pytest.mark.parametrize(
    "gardes",
    [{"sous_commandes": []}, {"sous_commandes": ["con fig"]}, {"inconnue": 1}],
)
def test_v210_9_reglages_refuses_levent(gardes):
    m = module()
    with pytest.raises(m.ReglageRefuse):
        m.motifs_deny(reglages_base(None, gardes))


# ------------------------------------------------------------------ V210-10, sans Hermes


@pytest.mark.parametrize("s", SOUS_COMMANDES)
def test_v210_10_le_coeur_sans_hermes(s):
    motifs = _motifs()
    for commande in (f"hermes {s} x", f"hermes -p a {s} x", f"HERMES {s.upper()} X"):
        assert bloque_texte_entier(commande, motifs), commande
    for commande in (f"git {s} x", f"hermes-outil {s}", "hermes kanban list"):
        assert not bloque_texte_entier(commande, motifs), commande


def test_v210_10_essai_programme_hermes_puis_herm():
    m = module()
    premier = m.motifs_deny(reglages_base(None))
    second = m.motifs_deny(
        reglages_base(None, commandes={"hermes": ["/opt/h/herm", "-x"]})
    )
    assert bloque_texte_entier("hermes config set a b", premier)
    assert not bloque_texte_entier("herm config set a b", premier)
    assert bloque_texte_entier("herm config set a b", second)
    assert not bloque_texte_entier("hermes config set a b", second)


def test_v210_10_essai_sous_commandes_defaut_puis_config():
    defaut = _motifs()
    reduit = _motifs(sous_commandes=["config"])
    assert bloque_texte_entier("hermes update", defaut)
    assert not bloque_texte_entier("hermes update", reduit)
    assert bloque_texte_entier("hermes config set a b", reduit)


# ------------------------------------------------------------------ V210-10, le filtre réel


def _positifs(p: str, s: str) -> list[str]:
    return [
        f"{p} {s}",
        f"{p} {s} x y",
        f"{p} -p a {s} x",
        f"{p} -p a {s}",
        f"{p} --profile a {s}",
        f"{p} --profile=a {s} x",
        f"{p} --reasoning high {s} x",
        f"{p} {s} x -p a",
        f"/opt/outils/bin/{p} {s} x",
        f"cd /tmp && HERMES_HOME=/tmp/h {p} {s} x",
        f"env {p} {s}",
        f"sudo {p} {s}",
        f"bash -c '{p} {s} x'",
        f"echo ok; {p} {s}",
        f"{p.upper()} {s.upper()} X",
    ]


def _negatifs(p: str, s: str) -> list[str]:
    return [
        f"{p} kanban list",
        f"{p} -p a kanban show t_1",
        f"{p} --version",
        f"{p} chat -q 'lis la {s}'",
        f"{p} kanban create --title '{s} du proxy'",
        f"git {s} x",
        f"echo '{p} {s}'",
        f"{p}-outil {s}",
    ]


@SANS_HERMES
@pytest.mark.parametrize("s", SOUS_COMMANDES)
def test_v210_10_le_filtre_reel_bloque_chaque_sous_commande(monkeypatch, s):
    detection = charger_detection(monkeypatch)
    motifs = _motifs()
    manques = [
        c for c in _positifs("hermes", s) if bloque(detection, c, motifs) is None
    ]
    assert manques == [], f"non bloquées par Hermes : {manques}"


@SANS_HERMES
@pytest.mark.parametrize("s", SOUS_COMMANDES)
def test_v210_10_le_filtre_reel_laisse_passer_le_reste(monkeypatch, s):
    detection = charger_detection(monkeypatch)
    motifs = _motifs()
    trop = {
        c: bloque(detection, c, motifs)
        for c in _negatifs("hermes", s)
        if bloque(detection, c, motifs) is not None
    }
    assert trop == {}, f"bloquées à tort : {trop}"


@SANS_HERMES
def test_v210_10_le_filtre_reel_avec_un_autre_programme(monkeypatch):
    detection = charger_detection(monkeypatch)
    motifs = module().motifs_deny(
        reglages_base(None, commandes={"hermes": ["/opt/h/herm"]})
    )
    assert all(bloque(detection, c, motifs) for c in _positifs("herm", "config"))
    assert not any(bloque(detection, c, motifs) for c in _negatifs("herm", "config"))
    assert bloque(detection, "hermes config set a b", motifs) is None


# ------------------------------------------------------------------ V210-12, la fusion

ENVOIS = ["git push*", "gh pr create*", "gh release*"]


def test_v210_12_les_motifs_en_place_d_abord():
    m = module()
    reglages = reglages_base(None)
    motifs = m.motifs_deny(reglages)
    assert m.deny_fusionne(list(ENVOIS), reglages) == ENVOIS + motifs


def test_v210_12_nul_vaut_vide():
    m = module()
    reglages = reglages_base(None)
    assert m.deny_fusionne(None, reglages) == m.motifs_deny(reglages)


def test_v210_12_un_motif_deja_pose_n_est_pas_redouble():
    m = module()
    reglages = reglages_base(None)
    motifs = m.motifs_deny(reglages)
    deja = "  " + motifs[0].upper() + " "
    existants = ["git push*", deja]
    assert m.deny_fusionne(existants, reglages) == existants + motifs[1:]


def test_v210_12_l_entree_n_est_pas_modifiee():
    m = module()
    existants = list(ENVOIS)
    m.deny_fusionne(existants, reglages_base(None))
    assert existants == ENVOIS


@pytest.mark.parametrize("existants", ["git push*", {"a": 1}, ["ok", 3], [None]])
def test_v210_12_une_entree_fausse_leve(existants):
    m = module()
    with pytest.raises(ValueError):
        m.deny_fusionne(existants, reglages_base(None))
