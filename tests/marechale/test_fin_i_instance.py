"""Paquet I, I-1, I-2, I-3, I-14 : les jetons de l'instance, leur grammaire, le profil rendu.

Tests d'acceptation de l'auteur neuf, écrits avant le code
([source privée]). Les réglages passent par un
dictionnaire, jamais par le chargeur : le schéma ne connaît pas encore les clés neuves. Le module
s'importe dans une fixture : tant qu'il manque, chaque test échoue seul.
"""

from __future__ import annotations

import hashlib
import importlib
import os
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
MODULE = RACINE / "src" / "empire_harnais" / "marechale"


@pytest.fixture
def instance():
    return importlib.import_module("empire_harnais.marechale.instance")


def reglages(
    titre: str | None = "le Monarque",
    nom: str | None = "Ada Martin",
    appels: dict[str, str | None] | None = None,
    pages: int = 1,
) -> dict:
    """Des réglages d'essai : le principal, les appels par général, la page."""
    generaux = {g: {"appel": a} for g, a in (appels or {}).items()}
    return {
        "principal": {"nom": nom, "titre": titre},
        "generaux": generaux,
        "organisation": {"contexte_soul_pages": pages},
        "profils": {"orchestrateur": "default", "suffixe_essai": "-essai"},
    }


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def arbre(racine: Path) -> dict[str, str]:
    """Le SHA-256 de chaque fichier sous `racine`, par chemin relatif."""
    if not racine.exists():
        return {}
    return {
        p.relative_to(racine).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(racine.rglob("*"))
        if p.is_file()
    }


# ---------------------------------------------------------------- I-1 : les jetons


def test_i_1_appel_et_nom(instance):
    r = instance.rendre("Je sers {{appel}}. Son nom : {{nom}}.", reglages(), "juriste")
    assert r.motifs == () or list(r.motifs) == []
    assert r.texte == "Je sers le Monarque. Son nom : Ada Martin."


def test_i_1_deux_titres_deux_textes(instance):
    """R39, `principal.titre` : deux valeurs, deux textes, chacun sans l'autre."""
    texte = "Je sers {{appel}}."
    un = instance.rendre(texte, reglages(titre="le Monarque"), "poste").texte
    deux = instance.rendre(texte, reglages(titre="la Patronne"), "poste").texte
    assert un == "Je sers le Monarque."
    assert deux == "Je sers la Patronne."


def test_i_1_deux_noms_deux_textes(instance):
    """R39, `principal.nom` : deux valeurs, deux textes, chacun sans l'autre."""
    texte = "Le principal s'appelle {{nom}}."
    un = instance.rendre(texte, reglages(nom="Ada Martin"), "poste").texte
    deux = instance.rendre(texte, reglages(nom="Alix Durand"), "poste").texte
    assert un == "Le principal s'appelle Ada Martin."
    assert deux == "Le principal s'appelle Alix Durand."
    assert "Alix" not in un and "Ada" not in deux


def test_i_1_un_appel_par_general(instance):
    """R39, `generaux.<profil>.appel` : le Juriste a le sien, la Poste prend le titre."""
    r = reglages(titre="le Monarque", appels={"juriste": "Votre Grâce", "poste": None})
    texte = "Je réponds à {{appel}}."
    assert instance.rendre(texte, r, "juriste").texte == "Je réponds à Votre Grâce."
    assert instance.rendre(texte, r, "poste").texte == "Je réponds au Monarque."
    assert instance.rendre(texte, r, "inconnu").texte == "Je réponds au Monarque."


def test_i_1_un_appel_vide_prend_le_titre(instance):
    r = reglages(titre="la Patronne", appels={"poste": "   "})
    assert instance.rendre("{{appel}}", r, "poste").texte == "La Patronne"


def test_i_1_sans_jeton_le_texte_revient_tel_quel(instance):
    texte = "# Titre\n\nAucun jeton ici, ni { appel }, ni {appel}.\n  espace finale \n"
    r = instance.rendre(texte, reglages(titre=None, nom=None), "poste")
    assert r.texte == texte
    assert list(r.motifs) == []


def test_i_1_jeton_inconnu(instance):
    r = instance.rendre("Bonjour {{prenom}} et {{appel}}.", reglages(), "poste")
    assert r.texte is None
    assert "jeton inconnu : {{prenom}}" in r.motifs


@pytest.mark.parametrize(
    ("texte", "regl", "cle"),
    [
        ("{{nom}}", reglages(nom=None), "principal.nom"),
        ("{{nom}}", reglages(nom=""), "principal.nom"),
        ("{{appel}}", reglages(titre=None), "principal.titre"),
        ("{{appel}}", reglages(titre="  "), "principal.titre"),
    ],
    ids=["nom-null", "nom-vide", "titre-null", "titre-blanc"],
)
def test_i_1_valeur_absente(instance, texte, regl, cle):
    r = instance.rendre(texte, regl, "poste")
    assert r.texte is None
    assert f"clé absente des réglages : {cle}" in r.motifs


def test_i_1_valeur_absente_sans_principal(instance):
    r = instance.rendre("{{nom}}", {"generaux": {}}, "poste")
    assert r.texte is None
    assert "clé absente des réglages : principal.nom" in r.motifs


def test_i_1_une_seule_passe(instance):
    """Une valeur qui ressemble à un jeton n'est jamais relue."""
    r = instance.rendre("{{appel}}", reglages(titre="x {{nom}}"), "poste")
    assert r.texte == "X {{nom}}"


# ---------------------------------------------------------------- I-2 : la grammaire


@pytest.mark.parametrize(
    ("texte", "valeur", "attendu"),
    [
        ("le go de {{appel}}", "le Monarque", "le go du Monarque"),
        ("le go de {{appel}}", "les Anciens", "le go des Anciens"),
        ("le go de {{appel}}", "Ada", "le go d'Ada"),
        ("le go de {{appel}}", "Élise", "le go d'Élise"),
        ("le go de {{appel}}", "la Patronne", "le go de la Patronne"),
        ("le go de {{appel}}", "Votre Grâce", "le go de Votre Grâce"),
        ("je réponds à {{appel}}", "le Monarque", "je réponds au Monarque"),
        ("je réponds à {{appel}}", "les Anciens", "je réponds aux Anciens"),
        ("je réponds à {{appel}}", "Ada", "je réponds à Ada"),
        ("je réponds à {{appel}}", "la Patronne", "je réponds à la Patronne"),
        ("{{appel}} tranche.", "le Monarque", "Le Monarque tranche."),
        ("- {{appel}} tranche.", "le Monarque", "- Le Monarque tranche."),
        ("Fait. {{appel}} tranche.", "le Monarque", "Fait. Le Monarque tranche."),
        ("De {{appel}} vient le go.", "le Monarque", "Du Monarque vient le go."),
        (
            "Sur ordre, {{appel}} tranche.",
            "le Monarque",
            "Sur ordre, le Monarque tranche.",
        ),
        ("monde {{appel}}", "le Monarque", "monde le Monarque"),
        ("garde {{appel}}", "Ada", "garde Ada"),
    ],
)
def test_i_2_grammaire(instance, texte, valeur, attendu):
    r = instance.rendre(texte, reglages(titre=valeur), "poste")
    assert list(r.motifs) == []
    assert r.texte == attendu


def test_i_2_grammaire_du_nom(instance):
    r = instance.rendre("le dossier de {{nom}}", reglages(nom="Alix Durand"), "poste")
    assert r.texte == "le dossier d'Alix Durand"


# ---------------------------------------------------------------- I-3 : le profil rendu


def _source(tmp_path: Path, soul: str = "# Le Juriste\n\nJe sers {{appel}}.\n") -> Path:
    src = tmp_path / "profils" / "juriste"
    ecrire(src / "SOUL.md", soul)
    ecrire(src / "description.md", "Le conseil de {{nom}}.\n")
    ecrire(
        src / "skills" / "empire" / "fiche-arme-juriste" / "SKILL.md",
        "---\nname: fiche-arme-juriste\n---\nRendre compte à {{appel}}.\n",
    )
    ecrire(
        src / "skills" / "empire" / "fiche-arme-juriste" / "outil.py",
        "X = '{{appel}}'\n",
    )
    ecrire(src / "releve.yaml", "profil: juriste\nfichiers: [SOUL.md]\n")
    (src / "image.bin").write_bytes(bytes(range(256)))
    return src


def test_i_3_le_profil_rendu(instance, tmp_path):
    src = _source(tmp_path)
    sortie = tmp_path / "rendu"
    motifs = instance.rendre_profil(src, sortie, reglages(), "juriste")
    assert list(motifs) == []
    assert (sortie / "SOUL.md").read_text(
        encoding="utf-8"
    ) == "# Le Juriste\n\nJe sers le Monarque.\n"
    assert (sortie / "description.md").read_text(
        encoding="utf-8"
    ) == "Le conseil d'Ada Martin.\n"
    skill = sortie / "skills" / "empire" / "fiche-arme-juriste" / "SKILL.md"
    assert skill.read_text(encoding="utf-8").endswith("Rendre compte au Monarque.\n")
    # Les autres fichiers : octet pour octet, jetons compris.
    for rel in (
        "skills/empire/fiche-arme-juriste/outil.py",
        "releve.yaml",
        "image.bin",
    ):
        assert (sortie / rel).read_bytes() == (src / rel).read_bytes(), rel
    assert set(arbre(sortie)) == set(arbre(src))


def test_i_3_l_appel_du_general(instance, tmp_path):
    src = _source(tmp_path)
    sortie = tmp_path / "rendu"
    r = reglages(appels={"juriste": "Votre Grâce"})
    assert list(instance.rendre_profil(src, sortie, r, "juriste")) == []
    assert "Je sers Votre Grâce." in (sortie / "SOUL.md").read_text(encoding="utf-8")


def test_i_3_un_jeton_refuse_n_ecrit_rien(instance, tmp_path):
    src = _source(tmp_path)
    ecrire(
        src / "skills" / "empire" / "fiche-arme-juriste" / "SKILL.md", "{{inconnu}}\n"
    )
    sortie = tmp_path / "rendu"
    motifs = list(instance.rendre_profil(src, sortie, reglages(), "juriste"))
    assert any(
        m.startswith("skills/empire/fiche-arme-juriste/SKILL.md : ")
        and "jeton inconnu : {{inconnu}}" in m
        for m in motifs
    ), motifs
    assert arbre(sortie) == {}


def test_i_3_une_valeur_absente_n_ecrit_rien(instance, tmp_path):
    src = _source(tmp_path)
    sortie = tmp_path / "rendu"
    motifs = list(instance.rendre_profil(src, sortie, reglages(nom=None), "juriste"))
    assert any(
        m.startswith("description.md : ") and "principal.nom" in m for m in motifs
    ), motifs
    assert arbre(sortie) == {}


def test_i_3_une_sortie_pleine_est_refusee(instance, tmp_path):
    src = _source(tmp_path)
    sortie = tmp_path / "rendu"
    ecrire(sortie / "deja.txt", "là\n")
    motifs = list(instance.rendre_profil(src, sortie, reglages(), "juriste"))
    assert motifs
    assert arbre(sortie) == {"deja.txt": hashlib.sha256(b"l\xc3\xa0\n").hexdigest()}


def test_i_3_une_sortie_vide_est_admise(instance, tmp_path):
    src = _source(tmp_path)
    sortie = tmp_path / "rendu"
    sortie.mkdir()
    assert list(instance.rendre_profil(src, sortie, reglages(), "juriste")) == []
    assert (sortie / "SOUL.md").is_file()


def test_i_3_un_lien_de_la_source_est_refuse(instance, tmp_path):
    src = _source(tmp_path)
    dehors = ecrire(tmp_path / "dehors.md", "secret {{appel}}\n")
    os.symlink(dehors, src / "lien.md")
    sortie = tmp_path / "rendu"
    motifs = list(instance.rendre_profil(src, sortie, reglages(), "juriste"))
    assert any("lien" in m for m in motifs), motifs
    assert arbre(sortie) == {}


def test_i_3_la_page_se_mesure_apres_le_rendu(instance, tmp_path):
    """R17 : 498 mots et un jeton ; rendu court, il tient ; rendu long, il dépasse."""
    corps = " ".join(["mot"] * 497)
    src = _source(tmp_path, soul=f"{corps} {{{{appel}}}}\n")
    court = tmp_path / "court"
    assert (
        list(instance.rendre_profil(src, court, reglages(titre="Ada"), "juriste")) == []
    )
    assert len((court / "SOUL.md").read_text(encoding="utf-8").split()) == 498
    long_ = tmp_path / "long"
    titre = "Sa Très Haute Majesté le Monarque"
    motifs = list(instance.rendre_profil(src, long_, reglages(titre=titre), "juriste"))
    assert "SOUL.md : page : 503 mots, au-delà de 500" in motifs, motifs
    assert arbre(long_) == {}


def test_i_3_la_page_suit_le_reglage(instance, tmp_path):
    """R39, `organisation.contexte_soul_pages` lue par le rendu du profil : 1 puis 2."""
    corps = " ".join(["mot"] * 700)
    src = _source(tmp_path, soul=f"{corps}\n")
    un = list(
        instance.rendre_profil(src, tmp_path / "un", reglages(pages=1), "juriste")
    )
    deux = list(
        instance.rendre_profil(src, tmp_path / "deux", reglages(pages=2), "juriste")
    )
    assert "SOUL.md : page : 700 mots, au-delà de 500" in un
    assert deux == []


# ---------------------------------------------------------------- I-14 : agnostique


@pytest.mark.parametrize(
    "nom", ["instance.py", "contraintes.py", "contraintes_dures.md"]
)
def test_i_14_le_texte_commun_ne_nomme_personne(nom):
    chemin = MODULE / nom
    assert chemin.is_file(), f"{chemin} absent"
    bas = chemin.read_text(encoding="utf-8").lower()
    assert "monarque" not in bas
    assert "dupont" not in bas
