"""Le point de retour git : l'équivalent du dépôt de B2, appelé `git` et nommé comme tel."""

from __future__ import annotations

import pytest

from empire_harnais.releve.depot_git import PointDeRetour, PointDeRetourInvalide
from empire_harnais.releve.empreinte import comparer, empreinte

SUIVIS = (
    "SOUL.md",
    "config.yaml",
    "mcp.json",
    "profile.yaml",
    "skills/",
    "cron/jobs.json",
)
SECRETS = [".env", ".env.*", "auth.json"]


def _point(tmp_path, poste, suivis=SUIVIS) -> PointDeRetour:
    return PointDeRetour(tmp_path / "releve" / "depot.git", poste, suivis, delai_s=60)


def test_le_commit_d_avant_ne_change_aucun_fichier_du_profil(tmp_path, poste):
    avant = empreinte(poste, SECRETS)
    p = _point(tmp_path, poste)
    p.initialiser()
    sha = p.commit("avant")
    assert len(sha) == 40
    assert comparer(avant, empreinte(poste, SECRETS), [], ()) == []
    assert not (poste / ".git").exists()


def test_seuls_les_chemins_suivis_entrent_et_jamais_un_secret(tmp_path, poste):
    p = _point(tmp_path, poste)
    p.initialiser()
    sha = p.commit("avant")
    suivis = set(p.fichiers(sha))
    assert suivis == {
        "SOUL.md", "config.yaml", "profile.yaml", "cron/jobs.json",
        "skills/email/courriel-imap/SKILL.md",
    }  # fmt: skip
    assert ".env" not in suivis and "memories/MEMORY.md" not in suivis
    assert (
        "skills/.usage.json" not in suivis
    )  # comptabilité de Hermes (profile-distributions.md)


def test_le_depot_ne_peut_vivre_dans_le_profil(poste):
    with pytest.raises(PointDeRetourInvalide, match="hors du dossier du profil"):
        PointDeRetour(poste / "depot.git", poste, SUIVIS, delai_s=60).initialiser()


def test_restaurer_rend_les_octets_d_avant_et_retire_les_ajouts(tmp_path, poste):
    p = _point(tmp_path, poste, SUIVIS + ("skills/empire/",))
    p.initialiser()
    sha_avant = p.commit("avant")
    avant = empreinte(poste, SECRETS)
    (poste / "SOUL.md").write_text("Nouveau SOUL\n")
    (poste / "skills" / "empire" / "fiche").mkdir(parents=True)
    (poste / "skills" / "empire" / "fiche" / "SKILL.md").write_text("fiche\n")
    (poste / "profile.yaml").unlink()
    p.commit("après")
    plan = p.plan_restauration(sha_avant, exclus=("cron/jobs.json",))
    assert set(plan.a_ecrire) == {"SOUL.md", "profile.yaml"}
    assert plan.a_retirer == ("skills/empire/fiche/SKILL.md",)
    juges: list = []
    p.restaurer(
        plan,
        modes={
            c: int(m["mode"], 8) for c, m in avant["fichiers"].items() if "mode" in m
        },
        juger=juges.append,
    )
    p.retirer_dossiers_neufs(avant["dossiers"], juger=juges.append)
    assert comparer(avant, empreinte(poste, SECRETS), [], ()) == []
    # Chaque écriture du profil est passée par le juge : fichiers repris, retirés, dossiers vidés.
    assert set(juges) == {
        poste / "SOUL.md", poste / "profile.yaml", poste / "skills/empire/fiche/SKILL.md",
        poste / "skills/empire/fiche", poste / "skills/empire",
    }  # fmt: skip


def test_plan_a_blanc_sans_rien_ecrire_dans_le_depot(tmp_path, poste):
    p = _point(tmp_path, poste)
    p.initialiser()
    sha = p.commit("avant")
    (poste / "SOUL.md").write_text("changé\n")
    objets = sorted((tmp_path / "releve" / "depot.git" / "objects").rglob("*"))
    plan = p.plan_restauration(sha, exclus=())
    assert set(plan.a_ecrire) == {"SOUL.md"}
    assert sorted((tmp_path / "releve" / "depot.git" / "objects").rglob("*")) == objets


def test_un_depot_imbrique_est_signale(tmp_path, poste):
    imbrique = poste / "skills" / "hub" / "outil"
    imbrique.mkdir(parents=True)
    (imbrique / ".git").mkdir()
    (imbrique / "SKILL.md").write_text("x\n")
    p = _point(tmp_path, poste)
    p.initialiser()
    assert p.depots_imbriques() == ["skills/hub/outil"]


SOUS_SKILLS = (
    "skills/x/.envrc", "skills/x/.env", "skills/x/.ssh/id_ed25519",
    "skills/x/.config/gh/hosts.yml", "skills/x/.aws/credentials", "skills/x/home/.netrc",
)  # fmt: skip


def test_un_secret_sous_skills_n_entre_jamais_au_depot(tmp_path, poste, reglages):
    """skills/ est suivi en entier ; git n'applique pas les exclusions des distributions
    (profile-distributions.md:93-95) : les secrets s'excluent à toute profondeur."""
    for rel in SOUS_SKILLS:
        (poste / rel).parent.mkdir(parents=True, exist_ok=True)
        (poste / rel).write_text("secret\n")
    (poste / "skills" / "x" / "SKILL.md").write_text("---\nname: x\n---\n")
    p = PointDeRetour(
        tmp_path / "releve" / "depot.git", poste, SUIVIS, delai_s=60,
        secrets=reglages["releve"]["secrets_non_lus"],
    )  # fmt: skip
    p.initialiser()
    sha = p.commit("avant")
    suivis = set(p.fichiers(sha))
    assert "skills/x/SKILL.md" in suivis
    assert not set(SOUS_SKILLS) & suivis
    assert not set(SOUS_SKILLS) & set(p.etat_courant())


# ------------------------------------------------ manque 4 : chaque rmdir passe par le garde


def _dossiers_neufs(tmp_path, poste):
    p = _point(tmp_path, poste, SUIVIS + ("skills/empire/",))
    p.initialiser()
    p.commit("avant")
    avant = empreinte(poste, SECRETS)
    (poste / "skills" / "empire" / "fiche" / "sous").mkdir(parents=True)
    return p, avant


def test_chaque_dossier_retire_est_juge_avant_son_rmdir(tmp_path, poste):
    p, avant = _dossiers_neufs(tmp_path, poste)
    vus = []

    def juger(chemin):
        assert chemin.is_dir()  # jugé avant d'être retiré
        vus.append(chemin)

    retires = p.retirer_dossiers_neufs(avant["dossiers"], juger=juger)
    assert retires == ["skills/empire/fiche/sous", "skills/empire/fiche", "skills/empire"]
    assert vus == [poste / r for r in retires]
    assert comparer(avant, empreinte(poste, SECRETS), [], ()) == []


def test_un_refus_du_garde_laisse_le_dossier_en_place(tmp_path, poste):
    p, avant = _dossiers_neufs(tmp_path, poste)

    def refuser(chemin):
        raise PermissionError(f"garde : {chemin}")

    with pytest.raises(PermissionError):
        p.retirer_dossiers_neufs(avant["dossiers"], juger=refuser)
    assert (poste / "skills" / "empire" / "fiche" / "sous").is_dir()


def test_restaurer_juge_chaque_dossier_qu_il_recree_avant_son_mkdir(tmp_path, poste):
    import shutil

    p = _point(tmp_path, poste)
    p.initialiser()
    sha = p.commit("avant")
    shutil.rmtree(poste / "skills" / "email")
    plan = p.plan_restauration(sha)
    vus = []

    def juger(chemin):
        if chemin.name in ("email", "courriel-imap"):
            assert not chemin.exists()  # jugé avant d'être créé
        vus.append(chemin)

    p.restaurer(plan, modes={}, juger=juger)
    attendus = [poste / "skills/email", poste / "skills/email/courriel-imap",
                poste / "skills/email/courriel-imap/SKILL.md"]  # fmt: skip
    assert [v for v in vus if v in attendus] == attendus
    assert (poste / "skills/email/courriel-imap/SKILL.md").is_file()


def test_un_refus_du_garde_arrete_la_restauration(tmp_path, poste):
    p = _point(tmp_path, poste)
    p.initialiser()
    sha = p.commit("avant")
    (poste / "SOUL.md").write_text("changé\n")

    def refuser(chemin):
        raise PermissionError(f"garde : {chemin}")

    with pytest.raises(PermissionError):
        p.restaurer(p.plan_restauration(sha), modes={}, juger=refuser)
    assert (poste / "SOUL.md").read_text() == "changé\n"
