"""V2-2, les bords que le soldat a lus dans le code et que les tests de l'auteur ne nomment pas."""

from __future__ import annotations

import pytest

from .montage_v2_2 import CTRL, FINI, MOI, banc, corps, permis, refuse


@pytest.mark.parametrize(
    "commande",
    [
        f"cd /tmp&&hermes kanban unblock {FINI}",
        f"(hermes kanban unblock {FINI})",
        f"true || hermes kanban unblock {FINI}",
        f"sleep 1 & hermes kanban unblock {FINI}",
        f"env A=1 hermes kanban unblock {FINI}",
    ],
)
def test_soldat_separateurs_sans_blanc(commande):
    refuse(banc().pre("terminal", {"command": commande}), "carte_finie")


def test_soldat_revue_blancs_aux_bords_permis():
    b = banc()
    b.post("read_file", "ok")
    permis(b.pre("kanban_request_review", {"summary": "x", "reviewer": f" {CTRL} "}))


def test_soldat_revue_au_terminal_dans_un_second_segment():
    b = banc()
    refuse(
        b.pre(
            "terminal",
            {"command": f"echo ok; hermes kanban request-review {MOI} --reviewer x"},
        ),
        "revue_sans_controleur",
    )


def test_soldat_titre_suivi_d_une_ligne_blanche_puis_du_texte():
    texte = "## But\n\nrendre la note\nÉtat final : ok\nCe qu'on ne fait pas : rien\n"
    permis(banc().pre("kanban_create", {"title": "t", "body": corps(9, texte=texte)}))


def test_soldat_deplacement_v4a_vers_l_espace_permis(tmp_path):
    espace = tmp_path / "espace"
    espace.mkdir()
    b = banc(espace=espace, cartes={MOI: {"status": "running", "body": corps(5)}})
    texte = f"*** Begin Patch\n*** Move File: {espace}/a.md -> {espace}/b.md\n*** End Patch\n"
    permis(b.pre("patch", {"mode": "patch", "patch": texte}))


def test_soldat_ecriture_sans_chemin_lisible_refusee(tmp_path):
    espace = tmp_path / "espace"
    espace.mkdir()
    b = banc(espace=espace, cartes={MOI: {"status": "running", "body": corps(5)}})
    refuse(b.pre("write_file", {"content": "x"}), "ecriture_avant_p5")


def test_soldat_les_defauts_ne_sont_pas_modifies_par_un_appel():
    from empire_harnais.gardes import reglages

    avant = repr(reglages.DEFAUTS)
    reglages.lire({"gardes": {"carte_finie": {"etats": ["done"]}}})
    assert repr(reglages.DEFAUTS) == avant
