"""C8-3, C8-4, C8-5, C8-7, C8-8, C8-10 : les gestes rendus à blanc.

Spécification : `[source privée]`.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from .conftest import creer, fiche_clone, fiche_forge, gestes_hermes, valeur_option

PERMISES = {
    ("profile", "create"), ("config", "path"), ("memory", "off"), ("curator", "pause"),
    ("config", "set"), ("cron", "create"),
}  # fmt: skip


def _plan(capsys, cfg, ecrire_fiche, fiche) -> dict:
    code, d = creer(capsys, ecrire_fiche(fiche), cfg)
    assert code == 0, d
    return d


@pytest.fixture(params=["recrue", "clone"])
def plan(request, capsys, cfg, ecrire_fiche, source_forge):
    fiche = fiche_forge(source_forge) if request.param == "recrue" else fiche_clone()
    nom = "forge" if request.param == "recrue" else "poste-essai"
    return nom, _plan(capsys, cfg, ecrire_fiche, fiche)


def test_c8_3_chaque_geste_hermes_nomme_son_profil(plan):
    nom, d = plan
    assert d["donnees"]["profil"] == nom
    argvs = gestes_hermes(d)
    assert argvs
    for argv in argvs:
        assert argv[0] == "-p" and len(argv) > 2, argv
    assert argvs[0][:4] == ["-p", "default", "profile", "create"]
    for argv in argvs[1:]:
        assert argv[1] == nom, f"{argv} ne nomme pas le profil créé"
        assert "default" not in argv and "poste" not in argv


def test_c8_4_les_commandes_sont_fermees(plan):
    _, d = plan
    argvs = gestes_hermes(d)
    paires = []
    for argv in argvs:
        if argv[2:] == ["status"]:
            paires.append(("status",))
            continue
        assert tuple(argv[2:4]) in PERMISES, (
            f"commande hors de la liste fermée : {argv}"
        )
        paires.append(tuple(argv[2:4]))
    for unique in (
        ("profile", "create"),
        ("memory", "off"),
        ("curator", "pause"),
        ("status",),
    ):
        assert paires.count(unique) == 1, f"{unique} doit paraître une fois"


def test_c8_4_profile_create_sans_clone(plan):
    nom, d = plan
    create = gestes_hermes(d)[0]
    assert create[4] == nom
    options = [a.split("=", 1)[0] for a in create[5:] if a.startswith("-")]
    assert sorted(options) == ["--description", "--no-alias", "--no-skills"], create
    description = valeur_option(create, "--description")
    assert len(description) == 1 and description[0].strip()
    assert not any(a.startswith(("--clone", "--sync")) for a in create)


def test_c8_5_l_ordre_des_gestes(plan):
    _, d = plan
    gestes = d["donnees"]["gestes"]
    rangs_hermes = [i for i, g in enumerate(gestes) if g["genre"] == "hermes"]
    create, chemin = rangs_hermes[0], rangs_hermes[1]
    assert gestes[chemin]["argv"][2:4] == ["config", "path"]
    assert any(
        gestes[i]["genre"] == "verification" for i in range(create + 1, chemin)
    ), "une vérification (K28) suit profile create, avant config path"

    def rang(paire):
        return next(i for i in rangs_hermes if tuple(gestes[i]["argv"][2:4]) == paire)

    copies = [i for i, g in enumerate(gestes) if g["genre"] == "copie"]
    assert copies, "chaque usage copie au moins SOUL.md"
    assert (
        rang(("memory", "off")) < copies[0] and rang(("curator", "pause")) < copies[0]
    )
    dernier = rangs_hermes[-1]
    assert gestes[dernier]["argv"][2:] == ["status"]
    assert all(create < i < dernier for i in copies)
    for i in rangs_hermes[1:-1]:
        assert create < i < dernier


def test_c8_8_les_reglages_deviennent_config_set(
    capsys, cfg, ecrire_fiche, source_forge
):
    d = _plan(capsys, cfg, ecrire_fiche, fiche_forge(source_forge))
    sets = [a[4:] for a in gestes_hermes(d) if a[2:4] == ["config", "set"]]
    assert [s[0] for s in sets] == [
        "agent.max_turns",
        "model.default",
        "agent.disabled_toolsets",
    ]
    assert all(len(s) == 2 for s in sets), sets
    assert sets[0][1] == "30" and sets[1][1] == "meta/muse-ember"
    assert "\n" not in sets[2][1]
    assert yaml.safe_load(sets[2][1]) == ["terminal", "browser"]


def test_c8_10_les_routines_naissent_en_pause(capsys, cfg, ecrire_fiche, source_forge):
    d = _plan(capsys, cfg, ecrire_fiche, fiche_forge(source_forge))
    crons = [a for a in gestes_hermes(d) if a[2:4] == ["cron", "create"]]
    assert len(crons) == 1
    argv = crons[0]
    assert "--paused" in argv
    assert valeur_option(argv, "--deliver") == ["local"]
    assert valeur_option(argv, "--name") == ["brief"]
    assert valeur_option(argv, "--skill") == ["veille"]
    assert argv[4] == "0 8 * * 1" and "Le brief du lundi." in argv


def _relatifs(d: dict, cle: str, base: Path) -> set[str]:
    return {
        os.path.relpath(os.path.realpath(g[cle]), os.path.realpath(base))
        for g in d["donnees"]["gestes"]
        if g["genre"] == "copie"
    }


def test_c8_7_le_clone_copie_la_liste_fermee(capsys, cfg, ecrire_fiche, hermes, poste):
    d = _plan(capsys, cfg, ecrire_fiche, fiche_clone())
    attendus = {
        "SOUL.md", "memories/MEMORY.md", "memories/USER.md", "skills/email/courriel-imap/SKILL.md",
        "skills/.archive/ancien/SKILL.md", "skills/productivity/notes/SKILL.md",
    }  # fmt: skip
    assert _relatifs(d, "source", poste) == attendus
    assert _relatifs(d, "cible", hermes / "profiles" / "poste-essai") == attendus


def test_c8_7_la_recrue_copie_ses_pieces(
    capsys, cfg, ecrire_fiche, hermes, source_forge
):
    d = _plan(capsys, cfg, ecrire_fiche, fiche_forge(source_forge))
    attendus = {
        "SOUL.md",
        "skills/empire/fiche-arme-forge/SKILL.md",
        "skills/empire/fiche-arme-forge/references/notes.md",
    }
    assert _relatifs(d, "source", source_forge) == attendus
    assert _relatifs(d, "cible", hermes / "profiles" / "forge") == attendus
