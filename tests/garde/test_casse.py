"""La casse des chemins dans le garde (V2) : chaque comparaison qui fonde un refus ou un permis
juge selon le volume réel.

Sur le disque du Mac (APFS, qui confond les casses), un chemin écrit dans une autre casse est
le même : le refus tient. Sur un volume qui distingue les casses (une image APFS sensible,
montée pour l'occasion), deux casses sont deux dossiers : une autorisation n'ouvre que le sien.
"""

from __future__ import annotations

import datetime as dt
import os
import tempfile
from pathlib import Path

import pytest

from chemins.volumes import insensible, sensible
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.reglages import construire
from empire_harnais.garde.regles import Action, verifier

LOIN = dt.datetime(2099, 1, 1).astimezone()


def installer(racine: Path) -> Path:
    """La forme de conftest.hermes : `default` à la racine, les autres sous `Profiles/`.
    Les noms du disque ont une casse à eux, pour qu'aucun test ne passe par hasard."""
    hermes = racine / "Hermes"
    for nom in ("chasseur", "juriste", "poste", "poste-essai"):
        (hermes / "profiles" / nom).mkdir(parents=True)
        (hermes / "profiles" / nom / "SOUL.md").write_text("x\n")
    (hermes / "config.yaml").write_text("{}\n")
    for d in ("LaunchAgents", "tabs", "Empire/garde/autorisations", "bin"):
        (racine / d).mkdir(parents=True)
    return hermes


def regler(racine: Path, **garde) -> dict:
    return {
        "chemins": {
            "hermes": str(racine / "Hermes"),
            "services_demarrage": [str(racine / "LaunchAgents")],
        },
        "garde": {
            "dossier_autorisations": str(racine / "Empire/garde/autorisations"),
            "journal": str(racine / "journal.jsonl"),
            "dossier_alias": str(racine / "bin"),
            "crontab_chemins": [str(racine / "tabs")],
            **garde,
        },
    }


@pytest.fixture(scope="module")
def vol_sensible(tmp_path_factory):
    with sensible(tmp_path_factory.mktemp("sensible")) as dossier:
        yield dossier


@pytest.fixture
def mac(tmp_path) -> Path:
    racine = insensible(tmp_path / "mac")
    installer(racine)
    return racine


@pytest.fixture
def autre(vol_sensible, request) -> Path:
    racine = vol_sensible / request.node.name[:50]
    racine.mkdir()
    installer(racine)
    return racine


def juger(chemin: Path | str, reglages: dict):
    return verifier(Action("ecriture", chemin=str(chemin)), reglages, maintenant=LOIN)


def codes(verdict) -> list[str]:
    return [m.code for m in verdict.motifs]


# ------------------------------------------------- le Mac : une autre casse, le même dossier

ZONES = [
    ("HERMES/PROFILES/JURISTE/soul.md", "profil_en_service", "profil:juriste"),
    ("hermes/Profiles/Poste/NEUF.md", "profil_en_service", "profil:poste"),
    ("HERMES/Config.Yaml", "config_racine", "config_racine"),
    ("HERMES/SOUL.MD", "profil_en_service", "profil:default"),
    ("launchagents/ai.x.PLIST", "services_demarrage", "services_demarrage"),
    ("TABS/amadeus", "crontab", "crontab"),
    ("EMPIRE/Garde/AUTORISATIONS/c2.yaml", "autorisations", "autorisations"),
    ("hermes/PROFILES", "ancetre_protege", "profil:chasseur"),
]


@pytest.mark.parametrize(
    ("rel", "code", "cible"), ZONES, ids=[z[1] + ":" + z[0] for z in ZONES]
)
def test_sur_le_mac_une_autre_casse_touche_la_meme_zone(mac, rel, code, cible):
    v = juger(mac / rel, regler(mac))
    assert not v.accepte
    assert (v.motifs[0].code, v.motifs[0].cible) == (code, cible), v.lignes()


def test_le_profil_se_lit_dans_le_chemin_meme_si_la_racine_change_de_casse(mac):
    """Seul `poste` est en service : `HERMES/profiles/poste` est son dossier, pas `default`."""
    v = juger(
        mac / "HERMES/profiles/poste/SOUL.md", regler(mac, profils_en_service=["poste"])
    )
    assert codes(v) == ["profil_en_service"] and v.motifs[0].cible == "profil:poste"


def test_sur_le_mac_un_profil_d_essai_reste_libre_dans_toute_casse(mac):
    assert juger(mac / "HERMES/PROFILES/POSTE-ESSAI/SOUL.md", regler(mac)).accepte


def test_sur_le_mac_une_autorisation_couvre_son_fichier_dans_toute_casse(mac):
    fiche = mac / "Empire/garde/autorisations/go.yaml"
    fiche.write_text(
        f"fiche: C2-essai\ncibles: [{mac / 'Hermes/profiles/poste/SOUL.md'}]\n"
        "echeance: 2999-01-01T00:00:00+01:00\n"
    )
    assert juger(mac / "HERMES/PROFILES/POSTE/soul.md", regler(mac)).accepte


def test_sur_le_mac_l_alias_de_profil_se_reconnait_dans_toute_casse(mac):
    (mac / "bin" / "poste").write_text('#!/bin/sh\nexec /x/hermes -p poste "$@"\n')
    reg = construire(regler(mac))
    actions = analyser_bash(f"{mac}/BIN/poste config set a.b c", str(mac), reg, {})
    assert not verifier(actions, reg).accepte


PROGRAMMES = [
    "HERMES -p poste config set a.b c",
    "Hermes -p poste cron rm abc",
    "SUDO hermes -p poste config set a.b c",
    "NOHUP HERMES -p juriste profile delete juriste -y",
    "CRONTAB -r",
    "LAUNCHCTL bootout gui/501/com.empire.veille",
    "TEE @R/Hermes/config.yaml < /dev/null",
]


@pytest.mark.parametrize("commande", PROGRAMMES)
def test_sur_le_mac_un_programme_ecrit_dans_une_autre_casse_est_le_meme(mac, commande):
    """Le shell trouve `HERMES` dans le PATH comme `hermes` : même inode sur le Mac."""
    for nom in ("hermes", "sudo", "nohup", "crontab", "launchctl", "tee"):
        (mac / "bin" / nom).write_text("#!/bin/sh\n")
    reg = construire(regler(mac))
    env = {"PATH": str(mac / "bin"), "HOME": str(mac)}
    actions = analyser_bash(commande.replace("@R", str(mac)), str(mac), reg, env)
    assert not verifier(actions, reg).accepte, (commande, actions)


# ------------------------------------- le volume sensible : deux casses, deux dossiers


def test_sur_un_volume_sensible_une_autorisation_n_ouvre_que_son_fichier(autre):
    """Une autorisation pour `SOUL.md` n'ouvre pas `soul.md`, qui est un autre fichier du
    profil en service : le doute ne permet pas, la casse non plus."""
    (autre / "Empire/garde/autorisations/go.yaml").write_text(
        f"fiche: C2-essai\ncibles: [{autre / 'Hermes/profiles/poste/SOUL.md'}]\n"
        "echeance: 2999-01-01T00:00:00+01:00\n"
    )
    assert juger(autre / "Hermes/profiles/poste/SOUL.md", regler(autre)).accepte
    v = juger(autre / "Hermes/profiles/poste/soul.md", regler(autre))
    assert codes(v) == ["profil_en_service"]


def test_sur_un_volume_sensible_une_autorisation_de_dossier_n_ouvre_pas_son_homonyme(
    autre,
):
    (autre / "Hermes/profiles/Poste").mkdir()
    (autre / "Empire/garde/autorisations/go.yaml").write_text(
        f"fiche: C2-essai\ncibles: [{autre / 'Hermes/profiles/Poste'}]\n"
        "echeance: 2999-01-01T00:00:00+01:00\n"
    )
    v = juger(autre / "Hermes/profiles/poste/SOUL.md", regler(autre))
    assert codes(v) == ["profil_en_service"]


def test_sur_un_volume_sensible_un_dossier_homonyme_n_est_pas_la_zone(autre):
    """`launchagents` n'est pas `LaunchAgents` : rien n'y démarre, l'écriture est libre."""
    assert juger(autre / "launchagents/x.plist", regler(autre)).accepte
    assert codes(juger(autre / "LaunchAgents/x.plist", regler(autre))) == [
        "services_demarrage"
    ]


def test_sur_un_volume_sensible_la_zone_de_meme_casse_reste_refusee(autre):
    for rel in ("Hermes/config.yaml", "Hermes/profiles/juriste/SOUL.md", "tabs/x"):
        assert not juger(autre / rel, regler(autre)).accepte, rel


def test_sur_un_volume_sensible_un_programme_d_une_autre_casse_n_est_pas_trouve(autre):
    """`HERMES` n'existe pas dans le PATH : le shell ne le trouvera pas, rien n'est écrit."""
    (autre / "bin" / "hermes").write_text("#!/bin/sh\n")
    reg = construire(regler(autre))
    env = {"PATH": str(autre / "bin"), "HOME": str(autre)}
    assert verifier(
        analyser_bash("HERMES -p poste config set a.b c", str(autre), reg, env), reg
    ).accepte
    assert not verifier(
        analyser_bash("hermes -p poste config set a.b c", str(autre), reg, env), reg
    ).accepte


def test_le_volume_reel_du_mac_confond_les_casses_des_programmes(tmp_path):
    """Sur la vraie machine : /usr/bin/CRONTAB est /usr/bin/crontab (mesuré, pas supposé)."""
    if not os.path.exists("/usr/bin/crontab"):
        pytest.skip("pas de /usr/bin/crontab")
    reg = construire(regler(tmp_path))
    actions = analyser_bash("CRONTAB -r", "/", reg, {"PATH": "/usr/bin"})
    confond = os.path.exists("/usr/bin/CRONTAB")
    assert verifier(actions, reg).accepte is not confond


def test_cd_ecrit_dans_une_autre_casse_ne_change_pas_le_dossier_du_shell(mac):
    """`CD` n'est pas le mot-clé `cd` : le shell lance /usr/bin/cd (sur le Mac, même inode
    que /usr/bin/CD), un script qui ne change pas son dossier. Le garde ne le suit donc pas :
    la redirection qui suit vise toujours la racine de Hermes, et elle est refusée."""
    reg = construire(regler(mac))
    env = {"PATH": "/usr/bin:/bin", "HOME": str(mac)}
    commande = f"cd {mac}/Hermes && CD /tmp && echo x > config.yaml"
    assert not verifier(analyser_bash(commande, str(mac), reg, env), reg).accepte


# ------------------------- les mentions (point 8 du relevé) : une racine nommée `.hermes`
#
# bash_outils._explique retire du texte un indice (`.hermes`) que son chemin explique : le
# chemin mène sous la racine qui porte ce nom, où les zones ont déjà été jugées. La racine porte
# ici le nom de l'installation réelle, comme dans tests/garde/test_bash.py:150-170.

ECRIRE = "node -e \"require('fs').writeFileSync({cible},'')\""
HORS_DE_LA_RACINE = "process.env.HOME+'/{racine}/x'"
DANS_UN_PROFIL = "'~/{racine}/profiles/{profil}/a'"


def installer_point(maison: Path) -> Path:
    """La racine `.hermes` et les autres lieux du garde, tous sous la maison du test."""
    (maison / ".hermes" / "profiles" / "juriste").mkdir(parents=True)
    for d in ("LaunchAgents", "tabs", "Empire/garde/autorisations", "bin"):
        (maison / d).mkdir(parents=True)
    return maison


def regler_point(maison: Path) -> dict:
    """Aucun lieu par défaut : rien ne vise les vrais dossiers de la machine."""
    return {
        "chemins": {
            "hermes": str(maison / ".hermes"),
            "services_demarrage": [str(maison / "LaunchAgents")],
        },
        "garde": {
            "dossier_autorisations": str(maison / "Empire/garde/autorisations"),
            "journal": str(maison / "journal.jsonl"),
            "dossier_alias": str(maison / "bin"),
            "crontab_chemins": [str(maison / "tabs")],
        },
    }


def juger_node(cible: str, maison: Path):
    """La commande `node -e` de test_bash.py, jugée depuis la maison, `HOME` posé sur elle."""
    reg = construire(regler_point(maison))
    commande = ECRIRE.format(cible=cible)
    return verifier(
        analyser_bash(commande, str(maison), reg, {"HOME": str(maison)}), reg
    )


@pytest.fixture
def mac_point(tmp_path) -> Path:
    return installer_point(insensible(Path(os.path.realpath(tmp_path)) / "mac"))


@pytest.fixture
def sensible_point(vol_sensible) -> Path:
    maison = tempfile.mkdtemp(prefix="point-", dir=vol_sensible)
    return installer_point(Path(os.path.realpath(maison)))


@pytest.mark.parametrize("racine", [".hermes", ".HERMES", ".Hermes"])
def test_sur_le_mac_une_expression_hors_de_la_racine_reste_une_mention(
    mac_point, racine
):
    """`HOME+'/.HERMES/x'` donne `/.HERMES/x`, hors de la racine dans toute casse : l'indice
    reste dans le texte, la commande est refusée par la mention seule."""
    v = juger_node(HORS_DE_LA_RACINE.format(racine=racine), mac_point)
    assert codes(v) == ["mention"], v.lignes()


def test_sur_le_mac_un_profil_d_essai_ecrit_dans_une_autre_casse_est_sous_la_racine(
    mac_point,
):
    """`~/.HERMES` est `~/.hermes` sur le Mac (même inode) : le chemin explique son indice,
    le profil d'essai est libre. Une comparaison de chaînes y verrait une mention."""
    assert os.path.samefile(mac_point / ".HERMES", mac_point / ".hermes")
    v = juger_node(DANS_UN_PROFIL.format(racine=".HERMES", profil="x-essai"), mac_point)
    assert v.accepte, v.lignes()


def test_sur_le_mac_un_profil_en_service_ecrit_dans_une_autre_casse_tient_par_sa_zone(
    mac_point,
):
    """Le même chemin vers `juriste` (en service) : refusé par sa zone, sans mention de trop,
    preuve que le chemin a bien été jugé sous la racine."""
    v = juger_node(DANS_UN_PROFIL.format(racine=".HERMES", profil="juriste"), mac_point)
    assert codes(v) == ["profil_en_service"], v.lignes()
    assert v.motifs[0].cible == "profil:juriste"


@pytest.mark.parametrize("homonyme", [False, True], ids=["absent", "homonyme-cree"])
def test_sur_un_volume_sensible_HERMES_n_est_pas_la_racine_et_reste_une_mention(
    sensible_point, homonyme
):
    """Sur un volume qui distingue les casses, `~/.HERMES` n'est pas `~/.hermes`, qu'il
    n'existe pas ou qu'il soit un autre dossier : le chemin n'explique pas son indice, la
    commande est refusée comme mention. Un repli de casse toujours fait y verrait la racine."""
    if homonyme:
        (sensible_point / ".HERMES" / "profiles" / "x-essai").mkdir(parents=True)
        assert not os.path.samefile(
            sensible_point / ".HERMES", sensible_point / ".hermes"
        )
    else:
        assert not (sensible_point / ".HERMES").exists()
    v = juger_node(
        DANS_UN_PROFIL.format(racine=".HERMES", profil="x-essai"), sensible_point
    )
    assert codes(v) == ["mention"], v.lignes()


def test_sur_un_volume_sensible_la_racine_de_meme_casse_explique_son_indice(
    sensible_point,
):
    """Le témoin : `~/.hermes/profiles/x-essai/a` est sous la racine, le profil d'essai libre."""
    v = juger_node(
        DANS_UN_PROFIL.format(racine=".hermes", profil="x-essai"), sensible_point
    )
    assert v.accepte, v.lignes()


def test_sur_un_volume_sensible_une_expression_hors_de_la_racine_reste_une_mention(
    sensible_point,
):
    v = juger_node(HORS_DE_LA_RACINE.format(racine=".HERMES"), sensible_point)
    assert codes(v) == ["mention"], v.lignes()
