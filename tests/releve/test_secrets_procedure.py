"""Les quatre manques du second Contrôleur de B3, joués par la procédure entière.

1. Un réglage à forme de secret en clair est refusé à la préparation ; sa valeur ne sort nulle part.
2. Même passée, la valeur d'un réglage à forme de secret n'est ni au titre, ni au journal.
3. Un lien symbolique de la source est refusé, sans être lu ; le profil ne bouge pas.
4. Chaque `rmdir` (et chaque dossier créé) du profil passe par le garde, au journal du garde.

Le vrai garde (A4), le vrai chargeur (A1), la doublure de Hermes (doublure_hermes.py).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import yaml

from empire_harnais.releve import etapes
from empire_harnais.releve.dossier import DossierReleve
from empire_harnais.releve.empreinte import comparer, empreinte
from empire_harnais.releve.manifeste import lire_manifeste
from empire_harnais.releve.operations import (
    Contexte,
    jouer,
    lancer_hermes,
    lignes_journal,
    lignes_plan,
    titre_hermes,
)
from empire_harnais.releve.procedure import appliquer, defaire, preparer
from empire_harnais.releve.reglages import construire

from .conftest import lire_journal_doublure
from .test_procedure import CIBLES

BRUT = "sk-brut-0123456789abcdef"
MASQUE_HERMES = (
    f"{BRUT[:4]}...{BRUT[-4:]}"  # l'écho de Hermes (agent/redact.py:646-654)
)


def _reglages_du_manifeste(source: Path, reglages: dict) -> None:
    chemin = source / "releve.yaml"
    donnees = yaml.safe_load(chemin.read_text())
    donnees["reglages"] = reglages
    chemin.write_text(yaml.safe_dump(donnees, allow_unicode=True))


def _textes_ecrits(tmp_path: Path) -> str:
    """Tout ce que la relève et le garde ont écrit en clair (le dépôt git, compressé, à part)."""
    textes = []
    for racine in (tmp_path / "releves", tmp_path / "garde"):
        for f in sorted(racine.rglob("*")) if racine.exists() else []:
            if f.is_file() and "depot.git" not in f.parts and f.suffix != ".zip":
                textes.append(f.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(textes)


def _garde(tmp_path: Path) -> list[dict]:
    chemin = tmp_path / "garde" / "journal.jsonl"
    texte = chemin.read_text() if chemin.exists() else ""
    return [json.loads(x) for x in texte.splitlines() if x.strip()]


# ------------------------------------------------------------------------------------ manque 1


def test_preparer_refuse_une_cle_secrete_en_clair_et_ne_l_ecrit_nulle_part(
    tmp_path, source, reglages, poste
):
    _reglages_du_manifeste(source, {"model.api_key": "sk-x", "agent.max_turns": 60})
    avant = empreinte(poste, reglages["releve"]["secrets_non_lus"])
    for executer in (False, True):
        r = preparer("poste", source, reglages, executer=executer)
        assert r.code == 1
        texte = "\n".join(r.lignes)
        assert "reglages : model.api_key : " in texte and "forme de secret" in texte
        assert "sk-x" not in texte and "sk-x" not in json.dumps(r.donnees)
    assert "sk-x" not in _textes_ecrits(tmp_path)
    assert not (tmp_path / "releves" / "poste" / "journal.jsonl").exists()
    assert lire_journal_doublure(tmp_path) == []
    assert (
        comparer(avant, empreinte(poste, reglages["releve"]["secrets_non_lus"]), [], ())
        == []
    )


def test_une_reference_var_passe_et_n_est_ecrite_ni_au_titre_ni_au_journal(
    tmp_path, source, reglages, autoriser, poste
):
    reference = "${OPENROUTER_API_KEY}"
    _reglages_du_manifeste(source, {"model.api_key": reference, "agent.max_turns": 60})
    r = preparer("poste", source, reglages, executer=True)
    assert r.code == 0, r.lignes
    sorties = list(r.lignes)
    autoriser(CIBLES)
    for executer in (False, True):
        r = appliquer("poste", reglages, executer=executer, redemarrer=False)
        assert r.code == 0, r.lignes
        sorties += r.lignes + [json.dumps(r.donnees, ensure_ascii=False)]
    texte = "\n".join(sorties)
    assert "hermes -p poste config set model.api_key '***'" in texte
    assert "hermes -p poste config set agent.max_turns 60" in texte
    for fragment in (reference, "OPENROUTER", "${OP...KEY}"):
        assert fragment not in texte and fragment not in _textes_ecrits(tmp_path)
    # Hermes, lui, a reçu la référence, et config.yaml la porte : il la résout au chargement.
    assert [
        "-p",
        "poste",
        "config",
        "set",
        "model.api_key",
        reference,
    ] in lire_journal_doublure(tmp_path)
    assert (
        yaml.safe_load((poste / "config.yaml").read_text())["model"]["api_key"]
        == reference
    )


FORMES_OUVERTES = {
    "flux": "{env: {GITHUB_TOKEN: ghp_x}}",
    "json": '{"env": {"GITHUB_TOKEN": "ghp_x"}}',
    "bloc": "env:\n  GITHUB_TOKEN: ghp_x\n",
}


def test_preparer_refuse_une_chaine_que_hermes_ouvrirait_en_table(
    tmp_path, source, reglages, poste
):
    """Reprise de B3b : Hermes ouvre la chaîne en table (hermes_cli/config.py:3158-3176,
    3226-3241) et l'écrit, valeur comprise, dans config.yaml ; la relève la refuse avant."""
    avant = empreinte(poste, reglages["releve"]["secrets_non_lus"])
    for forme, valeur in FORMES_OUVERTES.items():
        _reglages_du_manifeste(
            source, {"mcp_servers.gh": valeur, "agent.max_turns": 60}
        )
        r = preparer("poste", source, reglages, executer=True)
        assert r.code == 1, forme
        texte = "\n".join(r.lignes) + json.dumps(r.donnees)
        assert "reglages : mcp_servers.gh.env.GITHUB_TOKEN : " in texte
        assert "ghp_x" not in texte
    assert "ghp_x" not in _textes_ecrits(tmp_path)
    assert not (tmp_path / "releves" / "poste" / "journal.jsonl").exists()
    assert lire_journal_doublure(tmp_path) == []
    assert (
        comparer(avant, empreinte(poste, reglages["releve"]["secrets_non_lus"]), [], ())
        == []
    )


def test_preparer_refuse_une_cle_a_fin_de_ligne(tmp_path, source, reglages):
    _reglages_du_manifeste(source, {"model.api_key\n": "sk-PLAIN-1234567890"})
    r = preparer("poste", source, reglages, executer=True)
    texte = "\n".join(r.lignes) + json.dumps(r.donnees)
    assert r.code == 1 and "'model.api_key\\n' : clé illisible" in texte
    assert "sk-PLAIN" not in texte and "sk-PLAIN" not in _textes_ecrits(tmp_path)


# ------------------------------------------------------------------------------------ manque 2


def _contexte_brut(tmp_path, source, reglages) -> Contexte:
    """Un contexte où la valeur brute a passé, comme si le contrôle du manifeste manquait :
    le titre et le journal doivent tenir seuls (défense en profondeur)."""
    R = construire(reglages)
    ctx = Contexte(
        "poste", R, DossierReleve(R.dossier_releve("poste")), "appliquer", True
    )
    ctx.dossier.creer()
    m = lire_manifeste(source, R.secrets)
    ctx.manifeste = dataclasses.replace(m, reglages={"model.api_key": BRUT})
    return ctx


def _sans_la_valeur(tmp_path, ctx, ops, faites) -> None:
    texte = "\n".join(
        [
            *lignes_plan(ops),
            *lignes_journal(faites),
            json.dumps(faites, ensure_ascii=False),
        ]
    )
    texte += _textes_ecrits(tmp_path)
    for fragment in (BRUT, MASQUE_HERMES, "0123456789"):
        assert fragment not in texte


def test_la_valeur_brute_n_est_ni_au_titre_ni_au_journal(
    tmp_path, source, reglages, autoriser
):
    autoriser(CIBLES)
    ctx = _contexte_brut(tmp_path, source, reglages)
    ops = etapes.op_reglages(ctx)
    assert [op.titre for op in ops] == [
        "hermes -p poste config set model.api_key '***'"
    ]
    faites, echec = jouer(ctx, ops)
    assert echec is None and faites[0]["statut"] == "fait"
    assert [
        "-p",
        "poste",
        "config",
        "set",
        "model.api_key",
        BRUT,
    ] in lire_journal_doublure(tmp_path)
    _sans_la_valeur(tmp_path, ctx, ops, faites)


def test_une_chaine_ouverte_en_table_n_est_ni_au_titre_ni_au_journal_ni_a_la_sortie(
    tmp_path, source, reglages, autoriser
):
    """Reprise de B3b, manque 2 non tenu : la doublure ouvre la chaîne comme Hermes et redit la
    table en clair à son écho (« ✓ Set mcp_servers.gh = {...} », config.py:3520-3526, la clé
    mcp_servers.gh n'ayant pas la forme d'un secret) ; ni le titre, ni la sortie de lancer_hermes,
    ni journal.jsonl (titre et detail) ne portent ghp_x."""
    autoriser(CIBLES)
    for forme in ("flux", "bloc"):
        ctx = _contexte_brut(tmp_path, source, reglages)
        valeur = FORMES_OUVERTES[forme]
        ctx.manifeste = dataclasses.replace(
            ctx.manifeste, reglages={"mcp_servers.gh": valeur}
        )
        argv = ["-p", "poste", "config", "set", "mcp_servers.gh", valeur]
        assert "ghp_x" not in titre_hermes(argv)
        assert "ghp_x" not in lancer_hermes(ctx, argv)
        ops = etapes.op_reglages(ctx)
        faites, echec = jouer(ctx, ops)
        assert echec is None and faites[0]["statut"] == "fait", forme
        assert argv in lire_journal_doublure(tmp_path)  # Hermes, lui, a reçu la valeur
        texte = "\n".join(
            [*lignes_plan(ops), *lignes_journal(faites), json.dumps(faites)]
        )
        assert "ghp_x" not in texte + _textes_ecrits(tmp_path), forme
    # La doublure a bien ouvert la table : la preuve que l'écho la redisait.
    poste = Path(reglages["chemins"]["hermes"]) / "profiles" / "poste"
    assert yaml.safe_load((poste / "config.yaml").read_text())["mcp_servers"]["gh"] == {
        "env": {"GITHUB_TOKEN": "ghp_x"}
    }


def test_une_erreur_de_hermes_qui_redit_la_valeur_est_masquee(
    tmp_path, source, reglages, autoriser, monkeypatch
):
    autoriser(CIBLES)
    monkeypatch.setenv("DOUBLURE_ECHEC", BRUT)  # la doublure recopie l'argv sur stderr
    ctx = _contexte_brut(tmp_path, source, reglages)
    ops = etapes.op_reglages(ctx)
    faites, echec = jouer(ctx, ops)
    assert echec and faites[0]["statut"] == "echec" and "code 1" in faites[0]["detail"]
    assert BRUT not in echec
    _sans_la_valeur(tmp_path, ctx, ops, faites)


def test_un_delai_depasse_ne_redit_pas_la_commande(
    tmp_path, source, ecrire_config, autoriser, monkeypatch
):
    """subprocess.TimeoutExpired recopie l'argv entier dans son message."""
    reglages = ecrire_config(releve={"delai_commande_s": 1})
    autoriser(CIBLES)
    monkeypatch.setenv("DOUBLURE_LENTE", "model.api_key")
    ctx = _contexte_brut(tmp_path, source, reglages)
    ops = etapes.op_reglages(ctx)
    faites, echec = jouer(ctx, ops)
    assert echec and "délai" in faites[0]["detail"]
    assert BRUT not in echec
    _sans_la_valeur(tmp_path, ctx, ops, faites)


# ------------------------------------------------------------------------------------ manque 3


def test_un_lien_vers_un_magasin_est_refuse_et_le_profil_ne_bouge_pas(
    tmp_path, source, reglages, autoriser, poste, hermes
):
    """Le lien vise le .env du profil (illisible) : ouvert, il lèverait PermissionError."""
    fiche = source / "skills" / "empire" / "fiche-arme-poste"
    (fiche / "env.md").symlink_to(poste / ".env")
    avant = empreinte(poste, reglages["releve"]["secrets_non_lus"])
    r = preparer("poste", source, reglages, executer=True)
    assert r.code == 1
    texte = "\n".join(r.lignes)
    assert "skills/empire/fiche-arme-poste/env.md : lien symbolique" in texte
    assert "sort de la source" in texte and str(hermes) not in texte
    assert not (tmp_path / "releves" / "poste").exists()
    assert (
        comparer(avant, empreinte(poste, reglages["releve"]["secrets_non_lus"]), [], ())
        == []
    )


def test_un_lien_pose_apres_la_preparation_est_refuse_a_l_application(
    tmp_path, source, reglages, autoriser, poste
):
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    (source / "skills" / "empire" / "fiche-arme-poste" / "env.md").symlink_to(
        poste / ".env"
    )
    r = appliquer("poste", reglages, executer=True)
    assert r.code == 1 and any("lien symbolique" in x for x in r.lignes)
    assert lire_journal_doublure(tmp_path) == []
    assert not (poste / "skills" / "empire").exists()


# ------------------------------------------------------------------------------------ manque 4


def _ecritures_acceptees(tmp_path) -> int:
    return sum(
        1 for x in _garde(tmp_path)
        if x.get("adaptateur") == "releve" and x["verdict"] == "accepte"
        and x.get("outil") == "ecriture"
    )  # fmt: skip


def test_chaque_dossier_cree_ou_retire_passe_par_le_garde(
    tmp_path, source, reglages, autoriser, poste
):
    """La relève crée skills/empire/ et skills/empire/fiche-arme-poste/, puis le retour les
    retire : chaque mkdir et chaque rmdir est jugé, et consigné au journal du garde, comme
    chaque fichier posé, repris ou retiré."""
    assert preparer("poste", source, reglages, executer=True).code == 0
    autoriser(CIBLES)
    n0 = _ecritures_acceptees(tmp_path)
    assert appliquer("poste", reglages, executer=True, redemarrer=False).code == 0
    n1 = _ecritures_acceptees(tmp_path)
    assert n1 - n0 == 2 + 2  # SOUL.md et SKILL.md posés ; deux dossiers créés
    assert defaire("poste", reglages, executer=True, redemarrer=False).code == 0
    journal = (
        (tmp_path / "releves" / "poste" / "journal.jsonl").read_text().splitlines()
    )
    detail = next(
        json.loads(x)["detail"]
        for x in journal
        if json.loads(x)["point"] == "restaurer_commit"
    )
    assert "2 dossier(s) vide(s) retiré(s)" in detail
    repris, retires = (
        int(detail.split(" repris")[0]),
        int(detail.split(", ")[1].split()[0]),
    )
    # Chaque fichier repris ou retiré, chaque rmdir, et jobs.json remis comme avant.
    assert _ecritures_acceptees(tmp_path) - n1 == repris + retires + 2 + 1
    assert not (poste / "skills" / "empire").exists()
