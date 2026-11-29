"""Paquet I, correction du bloquant du Contrôleur (I-13, R20) : toute forme de réglage du
terminal Docker qui monte le registre personnel ou la partie cachée du banc est refusée par
`preparer`, quelle que soit sa syntaxe ; le doute vaut refus.

Le code installé de Hermes v0.22.5, relu :
- `docker_extra_args` passe tel quel à `docker run`, en dernier (tools/environments/docker.py:744-748,
  :808-812) ; la CLI de Docker lit ses options courtes à la manière de pflag (`-vVALEUR`,
  `-v=VALEUR`, `-tvVALEUR`) et `--mount` en CSV, clés sans casse, `volume-opt=device=` compris ;
- `docker_mount_cwd_to_workspace` monte sur /workspace le `cwd` de l'hôte, ou le dossier du
  processus si `cwd` manque ou vaut « . », « auto », « cwd » (tools/terminal_tool.py:744-758,
  hermes_cli/config.py:2143-2145, tools/environments/docker.py:878-927) ; le drapeau est vrai pour
  « true », « 1 », « yes » sans casse (tools/terminal_tool_config.py:246-248) ;
- `container_persistent` monte des dossiers pris sous `sandbox_dir` (tools/environments/base.py:187-193,
  tools/environments/docker.py:907-918) ;
- `docker_shared_container_key` reprend le conteneur, donc les montages, de son premier créateur
  (tools/environments/docker.py:764-767, tools/terminal_tool.py:529-533).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from empire_harnais.releve.procedure import preparer

from .test_fin_i_terminal import avec_terminal


def _maison() -> str:
    return os.environ["HOME"]


def _perso() -> str:
    return f"{_maison()}/empire/Prive"


def _banc() -> str:
    return f"{_maison()}/empire/Banc-secret"


def _liens(tmp_path: Path) -> None:
    """Un lien vers le registre (qui existe), un lien pendant vers le banc (qui n'existe pas
    encore) et un lien vers un ancêtre des deux."""
    Path(_perso()).mkdir(parents=True, exist_ok=True)
    (tmp_path / "lien").symlink_to(_perso())
    (tmp_path / "pendant").symlink_to(_banc())
    (tmp_path / "ancetre").symlink_to(f"{_maison()}/Empire")


REFUSEES = {
    "extra-v-colle": lambda t: {"docker_extra_args": [f"-v{_perso()}:/p"]},
    "extra-v-egal": lambda t: {"docker_extra_args": [f"-v={_perso()}:/p:ro"]},
    "extra-groupe-colle": lambda t: {"docker_extra_args": [f"-itv{_perso()}:/p"]},
    "extra-groupe-separe": lambda t: {"docker_extra_args": ["-tv", f"{_banc()}:/b"]},
    "extra-volume-egal": lambda t: {
        "docker_extra_args": [f"--volume={_banc()}/lot:/b"]
    },
    "extra-volume-tilde": lambda t: {
        "docker_extra_args": ["--volume", "~/empire/Banc-secret:/b"]
    },
    "extra-mount-majuscule": lambda t: {
        "docker_extra_args": ["--mount", f"type=bind,Source={_perso()},target=/p"]
    },
    "extra-mount-egal-src": lambda t: {
        "docker_extra_args": [f"--mount=type=bind,src={_perso()},dst=/p,readonly"]
    },
    "extra-mount-guillemets": lambda t: {
        "docker_extra_args": ["--mount", f'"source={_perso()}",target=/p,type=bind']
    },
    "extra-mount-volume-opt": lambda t: {
        "docker_extra_args": [
            "--mount",
            "type=volume,dst=/p,volume-opt=type=none,volume-opt=o=bind,"
            f"volume-opt=device={_perso()}",
        ]
    },
    "extra-volumes-from": lambda t: {"docker_extra_args": ["--volumes-from", "autre"]},
    "extra-v-relatif": lambda t: {"docker_extra_args": ["-v", "./Empire:/p"]},
    "extra-pas-une-liste": lambda t: {"docker_extra_args": f"-v {_perso()}:/p"},
    "volume-lien": lambda t: {"docker_volumes": [f"{t}/lien:/p"]},
    "volume-lien-dessous": lambda t: {"docker_volumes": [f"{t}/lien/affaires:/p:ro"]},
    "volume-lien-pendant": lambda t: {"docker_volumes": [f"{t}/pendant:/b"]},
    "volume-lien-ancetre": lambda t: {"docker_volumes": [f"{t}/ancetre:/e"]},
    "volume-variable": lambda t: {"docker_volumes": ["$HOME/empire/Prive:/p"]},
    "extra-lien": lambda t: {"docker_extra_args": [f"-v{t}/lien:/p"]},
    "cwd-monte": lambda t: {
        "docker_mount_cwd_to_workspace": True,
        "cwd": "~/empire/Prive",
    },
    "cwd-monte-texte": lambda t: {
        "docker_mount_cwd_to_workspace": "yes",
        "cwd": f"{_perso()}/affaires",
    },
    "cwd-monte-lien": lambda t: {
        "docker_mount_cwd_to_workspace": True,
        "cwd": f"{t}/lien",
    },
    "cwd-monte-ancetre": lambda t: {"docker_mount_cwd_to_workspace": True, "cwd": "~"},
    "cwd-monte-sans-cwd": lambda t: {"docker_mount_cwd_to_workspace": True},
    "cwd-monte-point": lambda t: {"docker_mount_cwd_to_workspace": "1", "cwd": "."},
    "cwd-monte-relatif": lambda t: {
        "docker_mount_cwd_to_workspace": True,
        "cwd": "empire/Prive",
    },
    "cwd-sans-drapeau": lambda t: {"cwd": "~/empire/Prive"},
    "bac-sous-la-zone": lambda t: {
        "container_persistent": True,
        "sandbox_dir": "~/empire/Prive/bacs",
    },
    "bac-relatif": lambda t: {"container_persistent": True, "sandbox_dir": "bacs"},
    "conteneur-partage": lambda t: {"docker_shared_container_key": "commun"},
}

CHAMP = {
    "cwd": "cwd",
    "bac": "sandbox_dir",
    "conteneur": "docker_shared_container_key",
    "volume": "docker_volumes",
    "extra": "docker_extra_args",
}


@pytest.mark.parametrize("forme", sorted(REFUSEES))
def test_fin_i_correction_toute_forme_de_montage_d_une_zone_est_refusee(
    tmp_path, source, reglages, forme
):
    assert os.path.expanduser(reglages["chemins"]["personnel"]) == _perso()
    assert os.path.expanduser(reglages["chemins"]["banc_cache"]) == _banc()
    _liens(tmp_path)
    table = {"backend": "docker", **REFUSEES[forme](tmp_path)}
    r = preparer("poste", source, avec_terminal(reglages, table))
    lignes = [x for x in r.lignes if "generaux.poste.terminal" in x]
    assert r.code == 1, (forme, r.lignes)
    assert not (tmp_path / "releves").exists()
    champ = CHAMP[forme.split("-", 1)[0]]
    assert any(champ in x for x in lignes), (forme, lignes)
    assert not any(x.startswith("  [à blanc] config.yaml") for x in r.lignes), r.lignes


PERMISES = {
    "extra-sans-montage": {
        "docker_extra_args": [
            "-e", "CHEMIN=/home/exemple-autre", "-eNIVEAU=vv", "--label", "v=/x",
            "--tmpfs", "/tmp", "-it", "--rm", "--name", "essai",
        ]
    },
    "extra-montages-sains": {
        "docker_extra_args": [
            "--mount", "type=bind,source=/srv/essai,target=/s,readonly",
            "-v", "nomme:/data", "-v/srv/autre:/a", "--volume=/srv/b:/b:ro",
        ]
    },
    "cwd-monte-sain": {"docker_mount_cwd_to_workspace": True, "cwd": "/srv/essai"},
    "cwd-conteneur": {"docker_mount_cwd_to_workspace": False, "cwd": "/workspace"},
    "bac-sain": {"container_persistent": True, "sandbox_dir": "/srv/bacs"},
    "conteneur-propre": {"docker_shared_container_key": ""},
}  # fmt: skip


@pytest.mark.parametrize("forme", sorted(PERMISES))
def test_fin_i_correction_les_formes_saines_passent(tmp_path, source, reglages, forme):
    _liens(tmp_path)
    table = {"backend": "docker", **PERMISES[forme]}
    r = preparer("poste", source, avec_terminal(reglages, table))
    assert r.code == 0, (forme, r.lignes)
    assert any(x.startswith("  [à blanc] config.yaml") for x in r.lignes), r.lignes
