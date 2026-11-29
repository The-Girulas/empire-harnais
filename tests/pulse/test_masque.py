"""Les secrets ne sortent jamais : noms de variables seulement."""

from __future__ import annotations

import json
import plistlib

import pytest

from empire_harnais import config
from empire_harnais.pulse import masque, releve
from empire_harnais.pulse.recenser import (
    CatalogueRefuse,
    recenser,
    verifier_sans_secret,
)
from empire_harnais.pulse.src_scripts import motif_modele, texte_normalise

from .conftest import MACHINE, defauts_pulse, par_id, reglages_pour

MOTIFS = config.du_socle("secrets.motifs")
FAUSSE_CLE = "sk-" + "a1B2c3D4e5F6g7H8i9J0"


def test_affectations_et_drapeaux():
    assert (
        masque.masquer_texte("API_KEY=xyz /bin/run --token abc")
        == "API_KEY=<masqué> /bin/run --token <masqué>"
    )
    assert masque.masquer_texte(f"run {FAUSSE_CLE}", MOTIFS) == "run <masqué>"


def test_cibles_de_livraison():
    assert masque.masquer_cible("telegram:123456789") == "telegram"
    assert masque.masquer_cible(["local", "discord:123"]) == ["local", "discord"]
    assert (
        masque.masquer_cibles_dans("Deliver: telegram:66, local")
        == "Deliver: telegram:<masqué>, local"
    )


def test_un_catalogue_qui_porterait_une_cle_est_refuse():
    with pytest.raises(CatalogueRefuse):
        verifier_sans_secret({"declencheurs": [{"lance": FAUSSE_CLE}]}, MOTIFS)


def test_detection_d_appel_de_modele_sur_les_extraits_reels():
    motifs = defauts_pulse()["pulse"]["motifs_modele"]
    assert motif_modele(MACHINE / "scripts-externes" / "mail_watch.py", motifs)
    assert motif_modele(MACHINE / "scripts-externes" / "empire_digest.py", motifs)
    assert motif_modele(MACHINE / "scripts-externes" / "watchdog.sh", motifs) is None


@pytest.mark.parametrize(
    "texte, attendu",
    [
        ('argv = [UV, "run", "hermes", "-p", "poste", "chat", "--in"]', True),
        ('subprocess.run([UV, "run", "hermes", "-p", profile,\n "chat", "-c"])', True),
        ("hermes -p juriste -z 'question'", True),
        ('[UV, "run", "hermes", "send", "--to", "discord"]', False),
        ("hermes cron list", False),
        ('[ -z "$X" ] && exit 0', False),
    ],
)
def test_motifs_d_appel(texte, attendu, tmp_path):
    f = tmp_path / "s.py"
    f.write_text(texte, encoding="utf-8")
    assert (
        bool(motif_modele(f, defauts_pulse()["pulse"]["motifs_modele"]))
        is attendu
    )
    assert "  " not in texte_normalise(texte)


# ---------------------------------------------------------------- plists et relevé brut


def test_un_plist_qui_porte_une_cle_sort_masque_du_catalogue(tmp_path):
    """Un plist écrit ici (la fixture réelle est déjà masquée et ne prouve rien)."""
    agents = tmp_path / "LaunchAgents"
    agents.mkdir()
    argv = [
        "/usr/local/bin/outil",
        "--api-key",
        "VALEUR",
        "TOKEN=valeur",
        "--auth=VALEUR2",
    ]
    with open(agents / "com.essai.secret.plist", "wb") as f:
        plistlib.dump(
            {"Label": "com.essai.secret", "ProgramArguments": argv, "RunAtLoad": True},
            f,
        )
    reglages = reglages_pour(
        MACHINE, sources=["launchagents"], launchd={"domaine_systeme": []}
    )
    reglages["chemins"]["services_demarrage"] = [str(agents)]
    catalogue = recenser(reglages)
    d = par_id(catalogue)["launchagents:com.essai.secret"]
    assert (
        d["lance"]
        == "/usr/local/bin/outil --api-key <masqué> TOKEN=<masqué> --auth=<masqué>"
    )
    texte = json.dumps(catalogue, ensure_ascii=False)
    assert "VALEUR" not in texte and "=valeur" not in texte


def test_masquer_fichier_masque_la_cible_et_la_cle_d_une_sortie_brute():
    brut = f"  aaaaaaaaaaaa [active]\n    Deliver:   telegram:123456789\n    Script:    x.sh {FAUSSE_CLE}\n"
    sortie = releve.masquer_fichier("cron-default.txt", brut, MOTIFS)
    assert "123456789" not in sortie and FAUSSE_CLE not in sortie
    assert "Deliver:   telegram:<masqué>" in sortie and "x.sh <masqué>" in sortie


def test_capturer_masque_la_sortie_de_hermes(tmp_path):
    """`capturer` lance un exécutable `hermes` qui répond en clair ; rien ne sort en clair."""
    faux = tmp_path / "hermes"
    faux.write_text(
        "#!/bin/sh\n"
        'case "$*" in\n'
        "  'profile list') printf '  default  x  running\\n' ;;\n"
        f"  *cron*) printf '  aaaaaaaaaaaa [active]\\n    Deliver:   telegram:123456789\\n"
        f"    Script:    x.sh {FAUSSE_CLE}\\n' ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    faux.chmod(0o755)
    reglages = {
        **reglages_pour(MACHINE, sources=["cron_hermes"], commandes={"delai_s": 10}),
        "commandes": {"hermes": [str(faux)]},
    }
    textes = releve.capturer(reglages)
    assert sorted(textes) == ["cron-default.txt", "profils.txt"]
    tout = "".join(textes.values())
    assert "123456789" not in tout and FAUSSE_CLE not in tout
    assert "telegram:<masqué>" in textes["cron-default.txt"]
    assert "x.sh <masqué>" in textes["cron-default.txt"]
