"""La procédure entière : préparer, appliquer (à blanc puis pour de bon), défaire, clôturer.

Le vrai garde (A4) juge chaque écriture ; la doublure tient la place de Hermes (voir
doublure_hermes.py) ; l'essai sur un vrai Hermes isolé est test_essai_hermes_isole.py.
"""

from __future__ import annotations

import json
import time

import yaml

from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.procedure import appliquer, cloturer, defaire, preparer

from .conftest import lire_journal_doublure

# Ce que le garde exige pour la relève de la Poste : son dossier ; la racine, car `hermes backup`
# écrit à la racine (garde : commande d'installation) ; et `gateway restart`, qu'il range parmi
# les services de démarrage (garde/hermes_argv.py, GATEWAY_SERVICE).
CIBLES = ["profil:default", "profil:poste", "services_demarrage"]


def _etat(tmp_path) -> dict:
    return json.loads((tmp_path / "releves" / "poste" / "etat.json").read_text())


def _journal(tmp_path) -> list[dict]:
    texte = (tmp_path / "releves" / "poste" / "journal.jsonl").read_text()
    return [json.loads(x) for x in texte.splitlines() if x.strip()]


def _empreinte(poste, reglages):
    return empreinte(poste, reglages["releve"]["secrets_non_lus"])


def test_preparer_a_blanc_n_ecrit_rien_et_nomme_les_cibles(tmp_path, source, reglages):
    r = preparer("poste", source, reglages)
    assert r.code == 0, r.lignes
    assert r.donnees["cibles_requises"] == sorted(CIBLES)
    assert not (tmp_path / "releves").exists()


def test_preparer_pour_de_bon_pose_le_plan_et_le_modele_d_autorisation(
    tmp_path, source, reglages
):
    r = preparer("poste", source, reglages, executer=True)
    assert r.code == 0, r.lignes
    dossier = tmp_path / "releves" / "poste"
    assert dossier.stat().st_mode & 0o777 == 0o700
    assert _etat(tmp_path)["phase"] == "preparee"
    modele = yaml.safe_load((dossier / "autorisation-modele.yaml").read_text())
    assert sorted(modele["cibles"]) == sorted(CIBLES)
    assert not (
        tmp_path / "autorisations"
    ).exists()  # le garde : déposée par le Monarque, pas par l'agent


def test_preparer_refuse_ce_qui_manque(tmp_path, source, reglages, poste):
    import shutil

    shutil.rmtree(poste.parent / "poste-essai")
    manifeste = yaml.safe_load((source / "releve.yaml").read_text())
    manifeste["routines"] = manifeste["routines"][1:]
    (source / "releve.yaml").write_text(yaml.safe_dump(manifeste, allow_unicode=True))
    r = preparer("poste", source, reglages)
    assert r.code == 1
    texte = "\n".join(r.lignes)
    assert "poste-essai" in texte
    assert "routine aaaaaaaaaa01 : aucune décision" in texte


def test_appliquer_sans_autorisation_refuse_et_ne_touche_a_rien(
    tmp_path, source, reglages, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    avant = _empreinte(poste, reglages)
    for executer in (False, True):
        r = appliquer("poste", reglages, executer=executer)
        assert r.code == 1
        assert any("profil:poste" in x for x in r.lignes)
    assert lire_journal_doublure(tmp_path) == []
    assert comparer(avant, _empreinte(poste, reglages), [], ()) == []
    assert not (tmp_path / "releves" / "poste" / "sauvegarde").exists()
    assert _etat(tmp_path)["phase"] == "preparee"


def test_une_autorisation_echue_est_refusee(tmp_path, source, reglages, autoriser):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES, heures=-1)
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 1 and any("échue" in x for x in r.lignes)
    assert lire_journal_doublure(tmp_path) == []


def test_appliquer_a_blanc_dit_tout_et_ne_fait_rien(
    tmp_path, source, reglages, autoriser, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    avant = _empreinte(poste, reglages)
    r = appliquer("poste", reglages)
    assert r.code == 0, r.lignes
    texte = "\n".join(r.lignes)
    assert "à blanc" in texte and "hermes backup" in texte and "cron pause" in texte
    assert lire_journal_doublure(tmp_path) == []
    assert comparer(avant, _empreinte(poste, reglages), [], ()) == []


def test_appliquer_puis_defaire_rend_l_etat_d_avant_octet_pour_octet(
    tmp_path, source, reglages, autoriser, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    jobs_avant = (poste / "cron" / "jobs.json").read_bytes()
    avant = _empreinte(poste, reglages)

    r = appliquer("poste", reglages, executer=True)
    assert r.code == 0, r.lignes
    assert (poste / "SOUL.md").read_text() == "# Le Messager\nNouveau SOUL.\n"
    assert (poste / "skills" / "empire" / "fiche-arme-poste" / "SKILL.md").is_file()
    cfg = yaml.safe_load((poste / "config.yaml").read_text())
    assert cfg["agent"]["max_turns"] == 60 and cfg["plugins"]["enabled"] == ["empire"]
    assert (
        yaml.safe_load((poste / "profile.yaml").read_text())["description"]
        == "Le Messager, relevé."
    )
    jobs = {
        j["id"]: j
        for j in json.loads((poste / "cron" / "jobs.json").read_text())["jobs"]
    }
    assert jobs["aaaaaaaaaa02"]["schedule"]["expr"] == "0 10 * * *"
    assert jobs["aaaaaaaaaa03"]["state"] == "paused"
    ajout = [
        j
        for i, j in jobs.items()
        if i not in ("aaaaaaaaaa01", "aaaaaaaaaa02", "aaaaaaaaaa03")
    ]
    assert (
        len(ajout) == 1 and ajout[0]["enabled"] is True
    )  # créée en pause, reprise à l'étape 4
    assert (
        poste / "memories" / "MEMORY.md"
    ).read_text() == "Entrée factice.\n§\nAutre.\n"
    appels = lire_journal_doublure(tmp_path)
    assert appels[0][0] == "backup"
    assert ["-p", "poste", "gateway", "restart"] in appels
    etat = _etat(tmp_path)
    assert etat["phase"] == "appliquee" and etat["commit_avant"] != etat["commit_apres"]
    etapes = {(x["etape"], x["point"]) for x in _journal(tmp_path) if "duree_ms" in x}
    assert {(2, "sauvegarde"), (3, "routines"), (4, "redemarrage")} <= etapes

    r = defaire("poste", reglages, executer=True)
    assert r.code == 0, r.lignes
    assert (poste / "cron" / "jobs.json").read_bytes() == jobs_avant
    assert (
        comparer(
            avant,
            _empreinte(poste, reglages),
            reglages["releve"]["reecrits_par_hermes"],
            (),
        )
        == []
    )
    assert not (poste / "skills" / "empire").exists()
    assert _etat(tmp_path)["phase"] == "defaite"
    assert (
        json.loads((tmp_path / "releves" / "poste" / "comparaison.json").read_text())[
            "ecarts"
        ]
        == []
    )


def test_le_temoin_remplace_le_redemarrage(tmp_path, source, reglages, autoriser):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    r = appliquer("poste", reglages, executer=True, redemarrer=False)
    assert r.code == 0, r.lignes
    assert not any(a[2:3] == ["gateway"] for a in lire_journal_doublure(tmp_path))
    temoins = [x for x in _journal(tmp_path) if x.get("statut") == "temoin"]
    assert [t["commande"] for t in temoins] == ["hermes -p poste gateway restart"]


def test_une_routine_qui_a_tourne_pendant_l_observation_ne_rejoue_pas(
    tmp_path, source, reglages, autoriser, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True).code == 0
    chemin = poste / "cron" / "jobs.json"
    donnees = json.loads(chemin.read_text())
    donnees["jobs"][0].update(
        last_run_at="2026-10-29T06:00:00+01:00", next_run_at="2026-10-29T12:00:00+01:00"
    )
    chemin.write_text(json.dumps(donnees, indent=2, ensure_ascii=False))
    assert defaire("poste", reglages, executer=True).code == 0
    j = json.loads(chemin.read_text())["jobs"][0]
    assert j["last_run_at"] == "2026-10-29T06:00:00+01:00"
    assert j["next_run_at"] == "2026-10-29T12:00:00+01:00"


def test_une_releve_interrompue_se_defait(
    tmp_path, source, reglages, autoriser, poste, monkeypatch
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    avant = _empreinte(poste, reglages)
    monkeypatch.setenv("DOUBLURE_ECHEC", "describe")
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 1 and _etat(tmp_path)["phase"] == "interrompue"
    assert any("empire releve defaire poste --executer" in x for x in r.lignes)
    monkeypatch.delenv("DOUBLURE_ECHEC")
    assert defaire("poste", reglages, executer=True).code == 0
    assert (
        comparer(
            avant,
            _empreinte(poste, reglages),
            reglages["releve"]["reecrits_par_hermes"],
            (),
        )
        == []
    )


def test_une_source_changee_depuis_la_preparation_est_refusee(
    tmp_path, source, reglages, autoriser
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    (source / "SOUL.md").write_text("changé après la préparation\n")
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 1 and any("source a changé" in x for x in r.lignes)
    assert lire_journal_doublure(tmp_path) == []


def test_cloturer_attend_la_fin_de_l_observation(
    tmp_path, source, ecrire_config, autoriser, hermes
):
    reglages = ecrire_config(controle={"observation": {"apres_releve": {"duree": "1s"}}})
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    assert appliquer("poste", reglages, executer=True).code == 0
    longue = ecrire_config(controle={"observation": {"apres_releve": {"duree": "48h"}}})
    r = cloturer("poste", longue, executer=True)
    assert r.code == 1 and any("observation" in x for x in r.lignes)
    time.sleep(1.1)
    assert cloturer("poste", reglages).code == 0  # à blanc
    assert (hermes / "profiles" / "poste-essai").is_dir()
    assert cloturer("poste", reglages, executer=True).code == 0
    assert not (hermes / "profiles" / "poste-essai").exists()
    assert ["profile", "delete", "poste-essai", "-y"] in lire_journal_doublure(tmp_path)
    assert _etat(tmp_path)["phase"] == "cloturee"


def test_defaire_refuse_sans_releve_appliquee(source, reglages):
    assert preparer("poste", source, reglages, executer=True).code == 0
    r = defaire("poste", reglages, executer=True)
    assert r.code == 1 and any("rien à défaire" in x for x in r.lignes)


def test_les_gestes_du_pilote_sont_donnes_en_clair(tmp_path, source, reglages, autoriser):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 0, r.lignes
    texte = "\n".join(r.lignes)
    assert "hermes -p poste cron run aaaaaaaaaa01" in texte  # active : à essayer une fois
    assert "cron run aaaaaaaaaa03" not in texte  # en pause : rien à essayer
    assert "Officine/messager/mail_watch.py vise -p poste" in texte
    assert "empire releve cloturer poste --executer" in texte


def test_la_releve_de_default_porte_la_configuration_racine(tmp_path, reglages, autoriser, hermes):
    """`default` vit à la racine : sa relève écrit config.yaml racine (cible config_racine) ;
    son empreinte ne prend ni les autres profils ni le code de Hermes."""
    essai = hermes / "profiles" / "default-essai"
    essai.mkdir()
    (essai / "config.yaml").write_text("{}\n")
    src = tmp_path / "profils" / "default"
    (src / "preuves").mkdir(parents=True)
    (src / "preuves" / "examen.md").write_text("ok\n")
    (src / "preuves" / "demo.md").write_text("ok\n")
    (src / "SOUL.md").write_text("Amadeus relevée\n")
    (src / "releve.yaml").write_text(yaml.safe_dump({
        "profil": "default",
        "conditions": {"examen_entree": "preuves/examen.md", "demonstration": "preuves/demo.md"},
        "fichiers": ["SOUL.md"],
        "reglages": {"kanban.auto_decompose": False},
    }))  # fmt: skip
    r = preparer("default", src, reglages, executer=True)
    assert r.code == 0, r.lignes
    assert r.donnees["cibles_requises"] == ["config_racine", "profil:default", "services_demarrage"]
    autoriser(r.donnees["cibles_requises"], fiche="C3-essai-default")
    avant = empreinte(hermes, reglages["releve"]["secrets_non_lus"])
    assert appliquer("default", reglages, executer=True, redemarrer=False).code == 0
    assert (hermes / "SOUL.md").read_text() == "Amadeus relevée\n"
    fichiers = json.loads((tmp_path / "releves" / "default" / "empreinte-avant.json").read_text())["fichiers"]
    assert "SOUL.md" in fichiers and not any(c.startswith("profiles/") for c in fichiers)
    assert defaire("default", reglages, executer=True, redemarrer=False).code == 0
    apres = empreinte(hermes, reglages["releve"]["secrets_non_lus"])
    assert comparer(avant, apres, reglages["releve"]["reecrits_par_hermes"], ()) == []


def test_le_dossier_de_releve_passe_aussi_par_le_garde(tmp_path, source, ecrire_config):
    """Un dossier de relève posé dans une zone protégée (ici les services de démarrage) est
    refusé par le garde, comme toute écriture."""
    agents = tmp_path / "maison" / "Library" / "LaunchAgents"
    agents.mkdir(parents=True)
    reglages = ecrire_config(releve={"dossier": str(agents / "releves")})
    r = preparer("poste", source, reglages, executer=True)
    assert r.code == 1 and any("services de démarrage" in x for x in r.lignes)
    assert not (agents / "releves").exists()


def test_une_mise_a_jour_dans_un_depot_imbrique_est_refusee(tmp_path, reglages, hermes):
    """En production, ~/.hermes/skills porte son propre .git : le point de retour ne le suit
    pas, donc une mise à jour qui y écrirait est refusée à la préparation."""
    (hermes / "profiles" / "default-essai").mkdir()
    (hermes / "skills" / "a").mkdir(parents=True)
    (hermes / "skills" / ".git").mkdir()
    src = tmp_path / "profils" / "default"
    (src / "preuves").mkdir(parents=True)
    (src / "skills" / "a").mkdir(parents=True)
    (src / "skills" / "a" / "SKILL.md").write_text("a\n")
    for nom in ("examen.md", "demo.md"):
        (src / "preuves" / nom).write_text("ok\n")
    (src / "releve.yaml").write_text(yaml.safe_dump({
        "profil": "default",
        "conditions": {"examen_entree": "preuves/examen.md", "demonstration": "preuves/demo.md"},
        "fichiers": ["skills/a/"],
    }))  # fmt: skip
    r = preparer("default", src, reglages)
    assert r.code == 1 and any("dépôt imbriqué skills" in x for x in r.lignes)
