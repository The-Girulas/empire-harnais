"""La casse des chemins dans la relève (V2) : la source et le retour arrière.

Chaque comparaison de chemins qui décide d'un refus ou d'un geste juge selon le volume réel
(empire_harnais.chemins) : le dossier de la relève et le dépôt du point de retour hors de
Hermes, les chemins réservés du manifeste, les dépôts imbriqués, les liens de la source, les
dossiers que le retour arrière retire, les chemins suivis et la mémoire. Sur le disque du Mac
(qui confond les casses), une autre casse est le même chemin ; sur une image APFS sensible,
montée pour l'occasion, deux casses sont deux chemins.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
import yaml

from chemins.volumes import insensible, sensible
from empire_harnais import chemins
from empire_harnais.releve.depot_git import PointDeRetour, PointDeRetourInvalide
from empire_harnais.releve.empreinte import comparer, dans_les_suivis, empreinte
from empire_harnais.releve.manifeste import ManifesteInvalide, lire_manifeste
from empire_harnais.releve.procedure import ErreurUsage, preparer
from empire_harnais.releve.source import liens

from .test_depot_git import SECRETS, SUIVIS


@pytest.fixture(scope="module")
def vol_sensible(tmp_path_factory):
    with sensible(tmp_path_factory.mktemp("sensible")) as dossier:
        yield dossier


@pytest.fixture(autouse=True)
def _sur_le_mac(tmp_path):
    """Les montages de conftest vivent sous tmp_path : il doit confondre les casses."""
    insensible(tmp_path / "sonde")


def _reecrire(source: Path, **changements) -> None:
    chemin = source / "releve.yaml"
    donnees = yaml.safe_load(chemin.read_text())
    donnees.update(changements)
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True))


def _refus(source: Path, destination: Path | None) -> str:
    with pytest.raises(ManifesteInvalide) as e:
        lire_manifeste(source, SECRETS, destination=destination)
    return "\n".join(e.value.lignes)


# --------------------------------------------------------------- le Mac : la même place


def test_le_dossier_de_la_releve_ne_vit_pas_dans_hermes_ecrit_dans_une_autre_casse(
    tmp_path, ecrire_config, source
):
    reglages = ecrire_config(releve={"dossier": str(tmp_path / "HERMES" / "Releves")})
    with pytest.raises(ErreurUsage, match="hors de chemins.hermes"):
        preparer("poste", source, reglages)
    assert not (tmp_path / "hermes" / "Releves").exists()


def test_le_depot_du_point_de_retour_ne_vit_pas_dans_le_profil_dans_une_autre_casse(
    tmp_path, poste
):
    ailleurs = tmp_path / "HERMES" / "PROFILES" / "Poste" / "depot.git"
    with pytest.raises(PointDeRetourInvalide, match="hors du dossier du profil"):
        PointDeRetour(ailleurs, poste, SUIVIS, delai_s=60).initialiser()
    assert not (poste / "depot.git").exists()


RESERVES = [
    ("CONFIG.YAML", "réglages"),
    ("Profile.Yaml", "description"),
    ("Cron/jobs.json", "routines"),
    ("MEMORIES/MEMORY.md", "mémoire"),
]


@pytest.mark.parametrize(("fichier", "motif"), RESERVES)
def test_un_chemin_reserve_ecrit_dans_une_autre_casse_est_refuse(
    source, poste, fichier, motif
):
    """Sur le Mac, `CONFIG.YAML` posé dans le profil remplacerait config.yaml : il passerait
    à côté de `hermes config set` et de sa règle des secrets."""
    (source / fichier).parent.mkdir(parents=True, exist_ok=True)
    (source / fichier).write_text("x\n")
    _reecrire(source, fichiers=["SOUL.md", fichier])
    assert motif in _refus(source, poste)


def test_sans_destination_le_doute_refuse_un_chemin_reserve(source):
    (source / "Config.yaml").write_text("x\n")
    _reecrire(source, fichiers=["SOUL.md", "Config.yaml"])
    assert "réglages" in _refus(source, None)


def test_un_fichier_dans_un_depot_imbrique_ecrit_dans_une_autre_casse_est_refuse(
    source, poste, reglages
):
    (poste / "skills" / "email" / ".git").mkdir()
    rel = "SKILLS/Email/courriel-imap/SKILL.md"
    (source / rel).parent.mkdir(parents=True)
    (source / rel).write_text("---\nname: courriel-imap\n---\n")
    _reecrire(source, fichiers=["SOUL.md", rel])
    r = preparer("poste", source, reglages)
    assert r.code == 1 and any("dépôt imbriqué skills/email" in x for x in r.lignes), (
        r.lignes
    )


def test_un_lien_vers_la_source_ecrite_dans_une_autre_casse_reste_dans_la_source(
    tmp_path, source
):
    autre = Path(str(source).replace("/profils/poste", "/PROFILS/Poste"))
    os.symlink(autre / "SOUL.md", source / "lien")
    assert liens(source) == [("lien", False)]


def test_le_retour_ne_retire_pas_un_dossier_d_avant_dont_la_casse_a_change(
    tmp_path, poste
):
    (poste / "skills" / "Vide").mkdir()
    p = PointDeRetour(tmp_path / "releve" / "depot.git", poste, SUIVIS, delai_s=60)
    p.initialiser()
    p.commit("avant")
    avant = empreinte(poste, SECRETS)
    os.rename(poste / "skills" / "Vide", poste / "skills" / "VIDE")
    juges: list = []
    assert p.retirer_dossiers_neufs(avant["dossiers"], juger=juges.append) == []
    assert (poste / "skills" / "VIDE").is_dir() and juges == []


def test_un_chemin_suivi_regle_dans_une_autre_casse_reste_de_la_releve(poste):
    avant = empreinte(poste, SECRETS)
    (poste / "skills" / "email" / "courriel-imap" / "SKILL.md").write_text("changé\n")
    apres = empreinte(poste, SECRETS)
    regle = chemins.regle(poste)
    (ecart,) = comparer(avant, apres, (), ("SKILLS/",), regle=regle)
    assert ecart.domaine == "releve"


def test_la_memoire_se_reconnait_dans_toute_casse_du_disque(poste):
    shutil.move(poste / "memories", poste / "Memo")
    os.rename(poste / "Memo", poste / "Memories")
    regle = chemins.regle(poste)
    assert dans_les_suivis("Memories/MEMORY.md", ("memories/",), regle)
    assert not dans_les_suivis("Memories-2/MEMORY.md", ("memories/",), regle)


# -------------------------------------- le volume sensible : deux casses, deux chemins


@pytest.fixture
def autre(vol_sensible, request, tmp_path, poste, source) -> Path:
    """Un profil `poste` et sa source, copiés sur le volume sensible."""
    racine = vol_sensible / request.node.name[:50]
    shutil.copytree(
        tmp_path / "hermes", racine / "hermes", ignore=shutil.ignore_patterns(".env")
    )
    shutil.copytree(tmp_path / "profils", racine / "profils")
    return racine


def test_sur_un_volume_sensible_un_homonyme_d_un_chemin_reserve_passe(
    autre, source, poste
):
    src, dest = autre / "profils" / "poste", autre / "hermes" / "profiles" / "poste"
    (src / "Config.yaml").write_text("x\n")
    _reecrire(src, fichiers=["SOUL.md", "Config.yaml"])
    assert lire_manifeste(src, SECRETS, destination=dest).fichiers == (
        "SOUL.md",
        "Config.yaml",
    )
    (src / "config.yaml").write_text("x\n")
    _reecrire(src, fichiers=["SOUL.md", "config.yaml"])
    assert "réglages" in _refus(src, dest)


def test_sur_un_volume_sensible_un_depot_homonyme_du_profil_est_ailleurs(
    autre, source, poste
):
    dest = autre / "hermes" / "profiles" / "poste"
    p = PointDeRetour(
        autre / "hermes" / "profiles" / "POSTE" / "depot.git", dest, SUIVIS, 60
    )
    p.initialiser()
    with pytest.raises(PointDeRetourInvalide):
        PointDeRetour(dest / "depot.git", dest, SUIVIS, delai_s=60).initialiser()


def test_sur_un_volume_sensible_un_dossier_homonyme_est_un_dossier_neuf(
    autre, source, poste
):
    dest = autre / "hermes" / "profiles" / "poste"
    (dest / "skills" / "Vide").mkdir()
    avant = empreinte(dest, SECRETS)
    (dest / "skills" / "VIDE").mkdir()
    p = PointDeRetour(autre / "depot.git", dest, SUIVIS, delai_s=60)
    assert p.retirer_dossiers_neufs(avant["dossiers"], juger=lambda c: None) == [
        "skills/VIDE"
    ]
    assert (dest / "skills" / "Vide").is_dir()
