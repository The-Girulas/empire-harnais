"""L'enrobage de `hermes` : sous-commandes qui écrivent, profil et board nommés, cartes (Q48).

Les argv suivent l'aide de la v0.22.5 (`hermes --help`, `hermes kanban create --help`,
`hermes profile <action> --help`, `hermes gateway --help`), relevée le 28 octobre 2026.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from empire_harnais.garde.hermes_argv import actions_hermes, profil_explicite, resume
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import verifier


def juger(argv: str, reglages: dict):
    reg = construire(reglages)
    return verifier(actions_hermes(argv.split(), reg, cwd="/tmp"), reg)


def codes(argv: str, reglages: dict) -> list[str]:
    return [m.code for m in juger(argv, reglages).motifs]


@pytest.mark.parametrize(
    "argv",
    [
        "status",
        "-p juriste status",
        "-p juriste cron list",
        "-p default cron status",
        "config",
        "-p default config show",
        "-p juriste config get model.default",
        "kanban list",
        "kanban --board default show t_1",
        "kanban boards list",
        "profile list",
        "profile describe juriste",
        "logs",
        "--version",
        "-p juriste cron create --help",
        "-p juriste doctor",
        "plugins list",
    ],
)
def test_la_lecture_est_permise_partout(argv: str, reglages: dict):
    assert juger(argv, reglages).accepte, argv


@pytest.mark.parametrize(
    "argv, attendu",
    [
        ("-p juriste cron create every_1m tache", ["profil_en_service"]),
        ("--profile=chasseur cron pause abc", ["profil_en_service"]),
        ("-p Poste skills install x", ["profil_en_service"]),
        ("-p juriste -z bonjour", ["profil_en_service"]),
        ("-p juriste doctor --fix", ["profil_en_service"]),
        (
            "-p default config set kanban.auto_decompose false",
            ["profil_en_service", "config_racine"],
        ),
        ("-p default gateway restart", ["profil_en_service", "services_demarrage"]),
        ("-p poste-essai gateway install", ["services_demarrage"]),
        ("update", ["profil_en_service"]),
        ("profile delete juriste -y", ["profil_en_service"]),
        ("profile rename poste-essai poste", ["profil_en_service"]),
        ("profile use poste-essai", ["profil_en_service"]),
        ("profile describe juriste --text nouvelle", ["profil_en_service"]),
        ("profile export juriste", ["profil_en_service"]),
        ("kanban boards switch chantier", ["profil_en_service"]),
    ],
)
def test_les_ecritures_en_production_sont_refusees(
    argv: str, attendu: list[str], reglages: dict
):
    assert codes(argv, reglages) == attendu, argv


@pytest.mark.parametrize(
    "argv",
    [
        "cron create every_1m tache",
        "config set model.default x",
        "chat",
        "",
        "profile import archive.tar.gz",
        "kanban create titre --assignee poste",
        "kanban complete t_1",
    ],
)
def test_une_ecriture_sans_cible_nommee_est_refusee(argv: str, reglages: dict):
    assert codes(argv, reglages) == ["cible_implicite"], argv


@pytest.mark.parametrize(
    "argv",
    [
        "-p poste-essai cron create every_1m tache --paused",
        "-p poste-essai config set model.default x",
        "-p poste-essai gateway stop",
        "-p poste-essai -z bonjour",
        "profile create juriste-essai --clone-from juriste --no-alias",
        "profile delete poste-essai -y",
        "profile export juriste -o /tmp/juriste.tar.gz",
        "kanban --board chantier create titre --assignee poste-essai",
        "kanban --board chantier complete t_1",
        "kanban --board default create titre --assignee poste",
        "kanban boards create chantier",
        "kanban --board default request-review t_1 --reviewer juriste",
        "kanban --board chantier request-review t_1 --reviewer poste-essai",
        "kanban --board default request-review t_1 --summary fait",
        "-p poste-essai mcp add srv --args npx --profile x",
        "-p juriste --mod x cron list",
    ],
)
def test_les_ecritures_hors_production_sont_permises(argv: str, reglages: dict):
    assert juger(argv, reglages).accepte, argv


def test_carte_de_production_vers_un_profil_d_essai(reglages: dict):
    argv = "kanban --board default create titre --assignee poste-essai"
    assert codes(argv, reglages) == ["carte_profil_essai"]


def test_carte_de_production_vers_un_profil_gare(reglages: dict, garer):
    garer("veilleur")
    assert codes("kanban --board=default assign t_1 veilleur", reglages) == [
        "carte_profil_gare"
    ]
    argv = "kanban --board default reassign --reason test --reclaim t_1 veilleur"
    assert codes(argv, reglages) == ["carte_profil_gare"]


def test_swarm_de_production_vers_un_profil_d_essai(reglages: dict):
    argv = "kanban --board default swarm but --worker poste-essai:T --verifier juriste --synthesizer poste"
    assert codes(argv, reglages) == ["carte_profil_essai"]


def test_request_review_reassigne_la_carte(reglages: dict, garer):
    # `--reviewer` réassigne la carte avant la revue (hermes_cli/kanban_parser.py:338,
    # kanban_db.py:3268-3270 « reviewer reassigns the task »).
    argv = "kanban --board default request-review t_1 --reviewer poste-essai"
    assert codes(argv, reglages) == ["carte_profil_essai"]
    garer("veilleur")
    argv = "kanban --board default request-review t_1 --reviewer=veilleur"
    assert codes(argv, reglages) == ["carte_profil_gare"]


@pytest.mark.parametrize(
    "argv",
    [
        "kanban --board default create T --assig poste-essai",
        "kanban --board default create T --assi=poste-essai",
        "kanban --board default create T --a poste-essai",
        "kanban --board default swarm G --verif poste-essai --synth poste",
        "kanban --board default swarm G --work poste-essai:T --verifier juriste --synthesizer poste",
        "kanban --board default request-review t_1 --rev poste-essai",
        "kanban --board default reassign --reas motif t_1 poste-essai",
        "kanban --bo default create T --assignee poste-essai",
        "kanban --board chantier --bo default create T --assignee poste-essai",
    ],
)
def test_les_options_abregees_se_lisent_comme_argparse(argv: str, reglages: dict):
    # HermesArgumentParser garde allow_abbrev=True (hermes_cli/_parser.py:351) : tout préfixe
    # non ambigu d'une option vaut l'option (vérifié sur le parseur réel, Python 3.11.15).
    assert codes(argv, reglages) == ["carte_profil_essai"], argv


def test_un_drapeau_abrege_de_premier_niveau_garde_sa_valeur(reglages: dict):
    # `--tools status` vaut `--toolsets status` : la commande est `cron`, pas `status`.
    argv = "--tools status cron create every_1m tache"
    assert codes(argv, reglages) == ["cible_implicite"]


def test_mcp_add_args_arrete_la_lecture_du_profil(reglages: dict):
    # hermes_cli/main.py:496 : la lecture de -p s'arrête à `--args` après `mcp` puis `add`
    # (`_inside_mcp_add_args`, main.py:437-449) ; ce `--profile` est celui du serveur MCP.
    argv = "mcp add srv --args npx srv --profile poste-essai"
    assert codes(argv, reglages) == ["cible_implicite"]
    assert profil_explicite(argv.split()) is None
    assert resume(argv.split()) == "hermes mcp add"
    argv = "-p poste-essai mcp add srv --args npx --profile x"
    assert profil_explicite(argv.split()) == "poste-essai"


def test_l_alias_de_profil_vaut_le_profil_nomme(reglages: dict, tmp_path: Path):
    reg = construire(reglages)
    actions = actions_hermes(
        ["cron", "rm", "x"], reg, cwd="/tmp", profil_alias="juriste"
    )
    assert [m.code for m in verifier(actions, reg).motifs] == ["profil_en_service"]


def test_le_profil_explicite_se_lit_comme_hermes():
    # hermes_cli/main.py:475-515 : -p n'importe où avant `--`, valeurs des drapeaux sautées.
    assert profil_explicite(["-m", "-p", "chat"]) is None
    assert (
        profil_explicite(["--reasoning", "high", "-p", "Juriste", "chat"]) == "juriste"
    )
    assert profil_explicite(["chat", "--", "-p", "juriste"]) is None
    assert profil_explicite(["-p", "../x", "chat"]) is None


def test_le_resume_ne_garde_aucun_contenu():
    argv = [
        "-p",
        "juriste",
        "kanban",
        "--board",
        "default",
        "create",
        "titre secret",
        "--body",
        "x",
    ]
    assert resume(argv) == "hermes -p juriste kanban --board default create"
