"""J2, paquet A6 : le gel du critère (A6-4) et la sortie « impossible, voici pourquoi » (A6-5).

Critères : `[source privée]` de la campagne. L'en-tête `patron:` d'une carte
nomme ses critères gelés par `criteres` (chemin absolu) et `criteres_empreinte` (SHA-256 de ses
octets, 64 caractères hexadécimaux). Trois comportements : (a) l'en-tête malformé est refusé ;
(b) en séance de worker de la carte, `write_file` et `patch` sur le fichier des critères sont
refusés par la porte `gel` ; (c) la clôture est refusée si le fichier manque ou si son empreinte
diffère. Une sortie qui porte `impossible: {raison, preuve}` passe la clôture sans pénalité.

Tout se joue sur le Tableau d'essai des montages de `tests/portes/conftest.py`, sans Hermes.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import pytest
import yaml

from empire_harnais.patron import cli as patron_cli
from empire_harnais.patron.controle_etape import verifier_sortie
from empire_harnais.patron.passation import EnteteInvalide, entete_de_carte
from patron.exemples import REGLAGES, ecrire_md, sortie_9

from . import kanban_hermes as kh

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

CRITERES = "# Les critères gelés\n\nun\n\nUn critère vérifiable.\n"
ABSENT = object()


def lancer(*argv: str) -> int:
    """La commande du patron seule, montée comme `cli.main` la monte (INTERFACES § 3)."""
    parser = argparse.ArgumentParser(prog="empire")
    sub = parser.add_subparsers(dest="commande", required=True)
    patron_cli.register(sub)
    args = parser.parse_args(list(argv))
    return int(args.func(args) or 0)


def entete(etape: int, niveau: str, **plus) -> str:
    """Le corps d'une carte du patron, l'en-tête écrit en YAML."""
    patron = {"etape": etape, "niveau": niveau, **plus}
    texte = yaml.safe_dump({"patron": patron}, allow_unicode=True, sort_keys=False)
    return f"---\n{texte}---\n\nUne carte d'essai.\n"


def empreinte(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def criteres(espace, nom: str = "criteres-A.md") -> Path:
    """Le fichier des critères, écrit par un autre que l'exécutant, hors de son dossier."""
    dossier = espace.racine / "criteres"
    dossier.mkdir(exist_ok=True)
    chemin = dossier / nom
    chemin.write_text(CRITERES, encoding="utf-8")
    return chemin.resolve()


def carte_gelee(
    espace, tid: str, fichier: Path, etape: int = 9, niveau: str = "eclair"
):
    corps = entete(
        etape, niveau, criteres=str(fichier), criteres_empreinte=empreinte(fichier)
    )
    kh.carte(espace.db, tid, corps)


def sortie9(espace, nom: str, tour: int = 1, niveau: str = "eclair") -> Path:
    """Une sortie valide de l'étape 9 (tests/patron/exemples.py, sortie_9)."""
    livrable = espace.racine / "travail" / "rythme.md"
    livrable.write_text("le rythme\n", encoding="utf-8")
    donnees = {**sortie_9(str(livrable)), "niveau": niveau, "tour": tour}
    return ecrire_md(espace.racine / "travail" / nom, donnees)


def clore(espace, tid: str, sortie: Path | None = None, outil: str = "kanban_complete",
          **plus) -> dict | None:  # fmt: skip
    args = {"task_id": tid, "summary": "fait", **plus}
    if sortie is not None:
        args["metadata"] = {"patron": {"sortie": str(sortie)}}
    return espace.appeler(outil, args)


def bloques(espace) -> list[dict]:
    return [ligne for ligne in espace.flux() if ligne.get("statut") == "bloque"]


# ------------------------------------------------------------------ A6-4 (a) l'en-tête


def _en_tete_fautif(espace, cas: str) -> dict:
    fichier = criteres(espace)
    juste = empreinte(fichier)
    return {
        "criteres-seul": {"criteres": str(fichier)},
        "empreinte-seule": {"criteres_empreinte": juste},
        "chemin-relatif": {
            "criteres": "criteres/criteres-A.md",
            "criteres_empreinte": juste,
        },
        "empreinte-courte": {"criteres": str(fichier), "criteres_empreinte": "a" * 63},
        "empreinte-non-hexa": {
            "criteres": str(fichier),
            "criteres_empreinte": "z" * 64,
        },
    }[cas]


@pytest.mark.parametrize(
    "cas",
    ["criteres-seul", "empreinte-seule", "chemin-relatif", "empreinte-courte", "empreinte-non-hexa"],
)  # fmt: skip
def test_gel_a_en_tete_malforme_refuse(espace, cas: str):
    """A6-4 (a) : l'une sans l'autre, un chemin relatif ou une empreinte d'une autre forme :
    `entete_de_carte` lève `EnteteInvalide`, et la clôture est refusée."""
    corps = entete(9, "eclair", **_en_tete_fautif(espace, cas))
    with pytest.raises(EnteteInvalide):
        entete_de_carte(corps)
    kh.carte(espace.db, "t_mal", corps)
    verdict = clore(espace, "t_mal", sortie9(espace, "sortie.md"))
    assert verdict is not None and verdict["action"] == "block"
    assert "en-tête patron invalide" in verdict["message"]


def test_gel_a_en_tete_bien_forme_lu(espace):
    """A6-4 (a), le cas qui passe : les deux clés, un chemin absolu, 64 caractères hexadécimaux."""
    fichier = criteres(espace)
    corps = entete(
        9, "eclair", criteres=str(fichier), criteres_empreinte=empreinte(fichier)
    )
    lu = entete_de_carte(corps)
    assert lu is not None and (lu.etape, lu.niveau) == (9, "eclair")


# ------------------------------------------------------------------ A6-4 (b) l'écriture en worker


def _worker_gele(worker) -> Path:
    """Le worker de la carte t_gel, qui nomme ses critères gelés."""
    fichier = criteres(worker)
    carte_gelee(worker, "t_gel", fichier, etape=9, niveau="operation")
    worker.environ["HERMES_KANBAN_TASK"] = "t_gel"
    return fichier


def _v4a(*corps: str) -> dict:
    return {
        "mode": "patch",
        "patch": "*** Begin Patch\n" + "".join(corps) + "*** End Patch\n",
    }


def _ecriture(forme: str, fichier: Path, travail: Path) -> tuple[str, dict, str]:
    """L'outil, ses arguments et le chemin brut qu'il nomme, pour chaque forme d'écriture."""
    autre = travail / "autre.md"
    autre.write_text("autre\n", encoding="utf-8")
    detour = f"{fichier.parent}/absent/../{fichier.name}"
    c = str(fichier)
    return {
        "write_file": ("write_file", {"path": c, "content": "autre\n"}, c),
        "patch-remplacement": (
            "patch",
            {"path": c, "old_string": "un", "new_string": "deux"},
            c,
        ),
        "v4a-update": ("patch", _v4a(f"*** Update File: {c}\n@@\n-un\n+deux\n"), c),
        "v4a-add": ("patch", _v4a(f"*** Add File: {c}\n+neuf\n"), c),
        "v4a-delete": ("patch", _v4a(f"*** Delete File: {c}\n"), c),
        "v4a-move-sortant": ("patch", _v4a(f"*** Move File: {c} -> {autre}\n"), c),
        "v4a-move-entrant": ("patch", _v4a(f"*** Move File: {autre} -> {c}\n"), c),
        "detour": ("write_file", {"path": detour, "content": "autre\n"}, detour),
    }[forme]


FORMES = [
    "write_file", "patch-remplacement", "v4a-update", "v4a-add", "v4a-delete",
    "v4a-move-sortant", "v4a-move-entrant", "detour",
]  # fmt: skip


@pytest.mark.parametrize("forme", FORMES)
def test_gel_b_ecriture_du_critere_refusee_en_worker(worker, forme: str):
    """A6-4 (b) : en séance de worker de la carte, un outil de `portes.fichiers` qui touche le
    fichier des critères (chaque opération V4A, Move et Delete compris, et un détour) est
    refusé ; le refus nomme la porte `gel` et le chemin."""
    fichier = _worker_gele(worker)
    outil, args, brut = _ecriture(forme, fichier, worker.racine / "travail")
    verdict = worker.appeler(outil, args)
    assert verdict is not None and verdict["action"] == "block", forme
    assert "Porte gel" in verdict["message"]
    assert str(fichier) in verdict["message"] or brut in verdict["message"]
    assert fichier.read_text(encoding="utf-8") == CRITERES


def test_gel_b_refus_inscrit_sur_la_carte_et_au_flux(worker):
    """A6-4 (b) : le refus s'inscrit sur la carte et va au flux comme les autres refus."""
    fichier = _worker_gele(worker)
    worker.appeler("write_file", {"path": str(fichier), "content": "autre\n"})
    commentaires = kh.commentaires(worker.db, "t_gel")
    assert commentaires, "aucun commentaire de porte sur la carte"
    auteur, texte = commentaires[-1]
    assert auteur == "empire-portes" and texte.startswith("Porte gel")
    lignes = [ligne for ligne in worker.flux() if ligne.get("porte") == "gel"]
    assert lignes, "aucune ligne `porte: gel` au flux"
    assert (lignes[-1]["carte"], lignes[-1]["type"], lignes[-1]["statut"]) == (
        "t_gel", "porte", "bloque",
    )  # fmt: skip


def test_gel_b_hors_worker_la_porte_ne_refuse_pas(espace):
    """A6-4 (b), le cas qui passe : le même appel hors séance de worker."""
    fichier = criteres(espace)
    carte_gelee(espace, "t_gel", fichier, etape=9, niveau="operation")
    assert (
        espace.appeler("write_file", {"path": str(fichier), "content": "autre\n"})
        is None
    )


def test_gel_b_le_worker_d_une_autre_carte_ecrit(worker):
    """A6-4 (b), le cas qui passe : le worker d'une carte qui ne nomme pas ce fichier (t_w1)."""
    fichier = criteres(worker)
    carte_gelee(worker, "t_gel", fichier, etape=9, niveau="operation")
    assert worker.environ["HERMES_KANBAN_TASK"] == "t_w1"
    assert (
        worker.appeler("write_file", {"path": str(fichier), "content": "autre\n"})
        is None
    )


def test_gel_b_le_worker_ecrit_ses_autres_fichiers(worker):
    """A6-4 (b), le cas qui passe : le worker de la carte gelée écrit un autre fichier."""
    _worker_gele(worker)
    notes = worker.racine / "travail" / "notes.md"
    assert (
        worker.appeler("write_file", {"path": str(notes), "content": "notes\n"}) is None
    )


def test_gel_b_carte_illisible_ferme_la_porte(worker):
    """A6-4 (b) : une carte illisible ferme la porte (docs/portes.md, « La panne ferme la
    porte ») : la base du worker n'est pas une base SQLite, l'écriture est refusée."""
    illisible = worker.racine / "illisible.db"
    illisible.write_bytes(b"ceci n'est pas une base du Tableau\n" * 64)
    worker.environ["HERMES_KANBAN_DB"] = str(illisible)
    notes = worker.racine / "travail" / "notes.md"
    verdict = worker.appeler("write_file", {"path": str(notes), "content": "notes\n"})
    assert verdict is not None and verdict["action"] == "block"


# ------------------------------------------------------------------ A6-4 (c) la clôture


def test_gel_c_empreinte_egale_la_cloture_passe(espace):
    """A6-4 (c), le cas qui passe : le fichier des critères a l'empreinte de l'en-tête."""
    fichier = criteres(espace)
    carte_gelee(espace, "t_c", fichier)
    assert clore(espace, "t_c", sortie9(espace, "sortie.md")) is None
    assert (
        clore(espace, "t_c", sortie9(espace, "revue.md"), "kanban_request_review")
        is None
    )


@pytest.mark.parametrize("outil", ["kanban_complete", "kanban_request_review"])
def test_gel_c_critere_modifie_refuse(espace, outil: str):
    """A6-4 (c) : le SHA-256 du fichier diffère de `criteres_empreinte` : clôture refusée, et le
    refus le dit."""
    fichier = criteres(espace)
    carte_gelee(espace, "t_c", fichier)
    fichier.write_text(CRITERES + "Un critère ajouté après le gel.\n", encoding="utf-8")
    verdict = clore(espace, "t_c", sortie9(espace, "sortie.md"), outil)
    assert verdict is not None and verdict["action"] == "block"
    assert str(fichier) in verdict["message"]
    bas = verdict["message"].lower()
    assert any(mot in bas for mot in ("empreinte", "sha-256", "sha256", "diff")), bas


@pytest.mark.parametrize("outil", ["kanban_complete", "kanban_request_review"])
def test_gel_c_critere_absent_refuse(espace, outil: str):
    """A6-4 (c) : le fichier des critères manque : clôture refusée, et le refus le dit."""
    fichier = criteres(espace)
    carte_gelee(espace, "t_c", fichier)
    fichier.unlink()
    verdict = clore(espace, "t_c", sortie9(espace, "sortie.md"), outil)
    assert verdict is not None and verdict["action"] == "block"
    assert str(fichier) in verdict["message"]
    bas = verdict["message"].lower()
    assert any(mot in bas for mot in ("absent", "introuvable", "manque")), bas


# ------------------------------------------------------------------ A6-5 la sortie impossible


def impossible(etape: int, **plus) -> dict:
    """Une sortie « impossible, voici pourquoi » : les champs communs et `impossible`."""
    return {
        "etape": etape,
        "niveau": "operation",
        "sources": ["carte de la demande"],
        "impossible": {
            "raison": "aucun outil du Tableau ne réécrit le corps d'une carte",
            "preuve": "la liste des quinze outils de l'ensemble kanban, relue",
        },
        **plus,
    }


@pytest.mark.parametrize("etape", range(1, 13))
def test_impossible_accepte_par_controle_etape(etape: int, tmp_path, capsys):
    """A6-5 : `impossible: {raison, preuve}` et les champs communs, sans les champs de l'étape :
    `empire patron controle-etape` rend 0, pour toute étape de 1 à 12."""
    fichier = ecrire_md(tmp_path / f"impossible-{etape}.md", impossible(etape))
    config = tmp_path / "empire.yaml"
    config.write_text("patron: {}\n", encoding="utf-8")
    code = lancer(
        "patron", "controle-etape", str(fichier),
        "--journal", str(tmp_path / "journal.jsonl"), "--config", str(config),
    )  # fmt: skip
    assert code == 0, capsys.readouterr().out


@pytest.mark.parametrize(
    "champ,valeur",
    [("raison", ABSENT), ("preuve", ABSENT), ("raison", ""), ("preuve", "   ")],
    ids=["sans-raison", "sans-preuve", "raison-vide", "preuve-vide"],
)
def test_impossible_sans_raison_ou_preuve_refuse(champ: str, valeur, tmp_path):
    """A6-5 : une sortie dont `impossible` n'a pas de `raison` ou de `preuve`, ou porte un texte
    vide, est refusée, et le manque nomme le champ."""
    sortie = impossible(2)
    if valeur is ABSENT:
        del sortie["impossible"][champ]
    else:
        sortie["impossible"][champ] = valeur
    manques = verifier_sortie(2, sortie, reglages=REGLAGES, base=tmp_path)
    assert manques
    assert any("impossible" in m and champ in m for m in manques), manques


def test_impossible_mention_interdite_refusee(tmp_path):
    """A6-5 : les mentions interdites restent refusées dans une sortie impossible."""
    sortie = impossible(2)
    sortie["impossible"]["raison"] = "la cause est à préciser"
    manques = verifier_sortie(2, sortie, reglages=REGLAGES, base=tmp_path)
    assert any(m.startswith("mention interdite") for m in manques), manques


@pytest.mark.parametrize(
    "tour", [None, 2, 4, 9], ids=["absent", "faux", "au-dela", "faux-au-dela"]
)
def test_impossible_passe_la_cloture_apres_trois_refus(espace, tour):
    """A6-5 : une carte à l'étape 9 refusée trois fois (tour réel 4, au-delà de
    `patron.boucle_max_tours` à 3), puis close en « impossible » : elle passe, que le tour soit
    absent, faux ou au-delà de la borne ; aucune ligne bloquée ni commentaire de porte de plus."""
    kh.carte(espace.db, "t_imp", entete(9, "operation"))
    for _ in range(3):
        verdict = clore(espace, "t_imp")
        assert verdict is not None and verdict["action"] == "block"
    avant_flux, avant_commentaires = (
        bloques(espace),
        kh.commentaires(espace.db, "t_imp"),
    )
    assert len(avant_flux) == 3
    plus = {} if tour is None else {"tour": tour}
    sortie = ecrire_md(
        espace.racine / "travail" / "impossible.md", impossible(9, **plus)
    )
    assert clore(espace, "t_imp", sortie) is None
    assert bloques(espace) == avant_flux
    assert kh.commentaires(espace.db, "t_imp") == avant_commentaires


def test_impossible_sans_preuve_refuse_a_la_cloture(espace):
    """A6-5 : à la clôture, une sortie impossible sans `preuve` est refusée."""
    kh.carte(espace.db, "t_imp", entete(9, "operation"))
    donnees = impossible(9, tour=1)
    del donnees["impossible"]["preuve"]
    sortie = ecrire_md(espace.racine / "travail" / "sans-preuve.md", donnees)
    verdict = clore(espace, "t_imp", sortie)
    assert verdict is not None and verdict["action"] == "block"
    lignes = verdict["message"].splitlines()
    assert any("impossible" in ligne and "preuve" in ligne for ligne in lignes), lignes


def test_impossible_le_gel_juge_toujours(espace):
    """A6-5 : la porte `gel` juge une clôture en « impossible » comme toute clôture."""
    fichier = criteres(espace)
    carte_gelee(espace, "t_imp", fichier, etape=9, niveau="operation")
    fichier.write_text(CRITERES + "Changé après le gel.\n", encoding="utf-8")
    sortie = ecrire_md(espace.racine / "travail" / "impossible.md", impossible(9))
    verdict = clore(espace, "t_imp", sortie)
    assert verdict is not None and verdict["action"] == "block"
    assert str(fichier) in verdict["message"]


def test_impossible_le_garde_juge_toujours(espace):
    """A6-5 : la porte `garde` juge une revue demandée en « impossible » comme toute clôture."""
    kh.carte(espace.db, "t_imp", entete(9, "operation"))
    sortie = ecrire_md(espace.racine / "travail" / "impossible.md", impossible(9))
    verdict = clore(
        espace, "t_imp", sortie, "kanban_request_review",
        reviewer="relecteur-essai", board="default",
    )  # fmt: skip
    assert verdict is not None and "Porte garde" in verdict["message"]
