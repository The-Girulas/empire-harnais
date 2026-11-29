"""V2-2, l'écriture et la carte neuve : V22-6 (l'écriture avant P5, EX-090) et V22-9 (la carte
sans bloc d'intention, EX-071 ; le contrat de fin, EX-066, est jugé par V2-1).

Spécification : [source privée].
"""

from __future__ import annotations

import os

import pytest

from .montage_v2_2 import MOI, banc, cartes_defaut, corps, permis, refuse

MARQUE = "CONTENU-SECRET-DE-TEST-0042"


def _montage(tmp_path, etape: int = 5, gardes=None, body: str | None = None):
    espace = tmp_path / "espace"
    espace.mkdir(parents=True)
    dehors = tmp_path / "livrable"
    dehors.mkdir(parents=True)
    cartes = cartes_defaut()
    cartes[MOI] = {"status": "running", "body": corps(etape) if body is None else body}
    return banc(gardes, cartes=cartes, espace=espace), espace, dehors


# ------------------------------------------------------------------ V22-6, l'écriture avant P5


def test_v22_6_ecrire_dans_l_espace_de_la_carte_est_permis(tmp_path):
    b, espace, _ = _montage(tmp_path)
    permis(b.pre("write_file", {"path": str(espace / "sortie.md"), "content": "x"}))
    permis(b.pre("write_file", {"path": "sortie.md", "content": "x"}))
    permis(
        b.pre(
            "patch",
            {"path": str(espace / "sortie.md"), "old_string": "a", "new_string": "b"},
        )
    )


def test_v22_6_ecrire_sur_le_livrable_avant_p5_est_refuse(tmp_path):
    b, _, dehors = _montage(tmp_path)
    message = refuse(
        b.pre("write_file", {"path": str(dehors / "code.py"), "content": MARQUE}),
        "ecriture_avant_p5",
    )
    assert "P5" in message and "5" in message
    assert MARQUE not in message, "le message ne recopie pas le contenu"


def test_v22_6_patch_par_chemin_refuse(tmp_path):
    b, _, dehors = _montage(tmp_path)
    refuse(
        b.pre(
            "patch",
            {
                "mode": "replace",
                "path": str(dehors / "a.py"),
                "old_string": "a",
                "new_string": "b",
            },
        ),
        "ecriture_avant_p5",
    )


@pytest.mark.parametrize(
    "entete",
    [
        "*** Update File: {dehors}/a.py",
        "*** Add File: {dehors}/b.py",
        "*** Delete File: {dehors}/c.py",
        "*** Move File: {espace}/a.md -> {dehors}/a.md",
    ],
)
def test_v22_6_patch_v4a_refuse_hors_de_l_espace(tmp_path, entete):
    b, espace, dehors = _montage(tmp_path)
    texte = (
        "*** Begin Patch\n"
        + entete.format(espace=espace, dehors=dehors)
        + f"\n+{MARQUE}\n*** End Patch\n"
    )
    message = refuse(
        b.pre("patch", {"mode": "patch", "patch": texte}), "ecriture_avant_p5"
    )
    assert MARQUE not in message


def test_v22_6_patch_v4a_dans_l_espace_permis(tmp_path):
    b, espace, _ = _montage(tmp_path)
    texte = (
        f"*** Begin Patch\n*** Update File: {espace}/sortie.md\n+ligne\n*** End Patch\n"
    )
    permis(b.pre("patch", {"mode": "patch", "patch": texte}))


def test_v22_6_les_echappees_sont_resolues(tmp_path):
    b, espace, dehors = _montage(tmp_path)
    refuse(
        b.pre("write_file", {"path": "../livrable/x.py", "content": "x"}),
        "ecriture_avant_p5",
    )
    refuse(
        b.pre(
            "write_file",
            {"path": str(espace / ".." / "livrable" / "x.py"), "content": "x"},
        ),
        "ecriture_avant_p5",
    )
    os.symlink(dehors, espace / "lien")
    refuse(
        b.pre("write_file", {"path": str(espace / "lien" / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
    )


def test_v22_6_le_relatif_s_ancre_sur_terminal_cwd(tmp_path):
    b, espace, dehors = _montage(tmp_path)
    b.environ["TERMINAL_CWD"] = str(dehors)
    refuse(b.pre("write_file", {"path": "x.py", "content": "x"}), "ecriture_avant_p5")
    b.environ["TERMINAL_CWD"] = str(espace)
    permis(b.pre("write_file", {"path": "x.py", "content": "x"}))


@pytest.mark.parametrize(
    "etape,attendu", [(1, True), (5, True), (8, True), (9, False), (12, False)]
)
def test_v22_6_jusqu_a_l_etape_8_par_defaut(tmp_path, etape, attendu):
    b, _, dehors = _montage(tmp_path, etape=etape)
    resultat = b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"})
    if attendu:
        refuse(resultat, "ecriture_avant_p5")
    else:
        permis(resultat)


def test_v22_6_derniere_etape_a_deux_valeurs(tmp_path):
    """Essai de `gardes.avant_p5.derniere_etape` : 8, puis 3, puis 0."""
    b, _, dehors = _montage(
        tmp_path, etape=5, gardes={"avant_p5": {"derniere_etape": 3}}
    )
    permis(b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"}))
    b.cartes.cartes[MOI]["body"] = corps(3)
    refuse(
        b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
    )
    coupe, _, dehors2 = _montage(
        tmp_path / "b", etape=1, gardes={"avant_p5": {"derniere_etape": 0}}
    )
    permis(coupe.pre("write_file", {"path": str(dehors2 / "x.py"), "content": "x"}))


def test_v22_6_hors_patron_rien_n_est_juge(tmp_path):
    b, _, dehors = _montage(tmp_path, body="une carte libre, sans en-tête")
    permis(b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"}))


def test_v22_6_entete_invalide_refuse(tmp_path):
    b, _, dehors = _montage(tmp_path, body="texte\npatron: oui\n")
    refuse(
        b.pre("write_file", {"path": str(dehors / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
    )


def test_v22_6_hors_worker_rien_n_est_juge(tmp_path):
    b = banc(carte_du_worker=None)
    permis(b.pre("write_file", {"path": str(tmp_path / "x.py"), "content": "x"}))


def test_v22_6_carte_inconnue_non_jugee(tmp_path):
    b = banc(carte_du_worker="t_inconnue")
    permis(b.pre("write_file", {"path": str(tmp_path / "x.py"), "content": "x"}))


def test_v22_6_espace_absent_refuse(tmp_path):
    cartes = cartes_defaut()
    cartes[MOI] = {"status": "running", "body": corps(5)}
    b = banc(cartes=cartes)
    refuse(
        b.pre("write_file", {"path": str(tmp_path / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
    )
    b.environ["HERMES_KANBAN_WORKSPACE"] = "relatif/espace"
    refuse(
        b.pre("write_file", {"path": str(tmp_path / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
    )


def test_v22_6_lire_n_est_pas_ecrire(tmp_path):
    b, _, dehors = _montage(tmp_path)
    permis(b.pre("read_file", {"path": str(dehors / "x.py")}))
    permis(b.pre("search_files", {"path": str(dehors)}))


def test_v22_6_carte_illisible_refuse_en_panne(tmp_path):
    def lire(_ident):
        raise RuntimeError("base verrouillée")

    espace = tmp_path / "espace"
    espace.mkdir()
    b = banc(lire_carte=lire, espace=espace)
    refuse(
        b.pre("write_file", {"path": str(tmp_path / "x.py"), "content": "x"}),
        "ecriture_avant_p5",
        panne=True,
    )
    permis(b.pre("read_file", {"path": str(tmp_path / "x.py")}))


# ------------------------------------------------------------------ V22-9, la carte sans intention

INTENTION = (
    "But : rendre la note\n"
    "État final : la note est au dossier\n"
    "Ce qu'on ne fait pas : aucune autre note\n"
)


def _creer(b, body):
    return b.pre("kanban_create", {"title": "t", "assignee": "general-x", "body": body})


def test_v22_9_carte_avec_intention_permise():
    permis(_creer(banc(), corps(9)))
    permis(_creer(banc(), corps(9, texte=INTENTION)))


@pytest.mark.parametrize("manque", ["But", "État final", "Ce qu'on ne fait pas"])
def test_v22_9_une_ligne_d_intention_manque(manque):
    texte = "\n".join(
        ligne for ligne in INTENTION.splitlines() if not ligne.startswith(manque + " :")
    )
    message = refuse(_creer(banc(), corps(9, texte=texte)), "carte_sans_intention")
    assert manque in message


def test_v22_9_ligne_vide_refusee():
    texte = INTENTION.replace("État final : la note est au dossier", "État final :")
    refuse(_creer(banc(), corps(9, texte=texte)), "carte_sans_intention")


def test_v22_9_les_formes_acceptees():
    texte = (
        "### But\nrendre la note\n\n"
        "- **État final** : la note au dossier\n"
        "> CE QU’ON NE FAIT PAS: rien d'autre\n"
    )
    permis(_creer(banc(), corps(9, texte=texte)))


def test_v22_9_un_titre_sans_texte_ne_compte_pas():
    texte = INTENTION.replace("But : rendre la note", "## But\n## Autre titre")
    refuse(_creer(banc(), corps(9, texte=texte)), "carte_sans_intention")


def test_v22_9_butee_n_est_pas_but():
    texte = INTENTION.replace("But : rendre la note", "Butée : rendre la note")
    message = refuse(_creer(banc(), corps(9, texte=texte)), "carte_sans_intention")
    assert "But" in message


def test_v22_9_l_en_tete_ne_compte_pas():
    """L'intention se lit hors de l'en-tête : une clé de l'en-tête n'en tient pas lieu."""
    body = "---\npatron: {etape: 9, niveau: quete}\nBut: x\n---\nÉtat final : y\nCe qu'on ne fait pas : z\n"
    message = refuse(_creer(banc(), body), "carte_sans_intention")
    assert "But" in message


def test_v22_9_le_contrat_de_fin_n_est_pas_juge_ici():
    """Le contrat de fin (EX-066) est jugé par `fin.contrat_de_carte` de V2-1 : la garde ne le
    redemande pas sous une autre forme."""
    permis(_creer(banc(), corps(9, texte=INTENTION)))


def test_v22_9_hors_patron_rien_n_est_juge():
    permis(_creer(banc(), "une carte libre"))
    permis(banc().pre("kanban_create", {"title": "t", "assignee": "general-x"}))


def test_v22_9_entete_invalide_refuse():
    refuse(_creer(banc(), "texte\npatron: oui\n"), "carte_sans_intention")


def test_v22_9_intention_a_deux_valeurs():
    """Essai de `gardes.carte_neuve.intention` : défaut, puis [] ; puis une autre langue."""
    refuse(_creer(banc(), corps(9, texte="rien\n")), "carte_sans_intention")
    vide = banc({"carte_neuve": {"intention": []}})
    permis(_creer(vide, corps(9, texte="rien\n")))
    anglais = banc({"carte_neuve": {"intention": ["Goal", "End state", "Not doing"]}})
    permis(_creer(anglais, corps(9, texte="Goal: x\nEnd state: y\nNot doing: z\n")))
    refuse(_creer(anglais, corps(9, texte=INTENTION)), "carte_sans_intention")
