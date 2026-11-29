"""Les doublons de réglages (I2) : une clé par valeur, lue par `config.valeur`, au socle quand
plusieurs modules la lisent (docs/INTERFACES.md, § 2).

La recherche de la sortie d'I2 est figée ici : aucune ancienne clé ne reste, ni au schéma, ni
dans un defauts.yaml, ni dans l'exemple, ni lue dans le code ; un fichier qui la pose est
refusé. Puis R39 : changer la clé unique change le comportement de chaque module qui la lit.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from empire_harnais import config
from empire_harnais.config import charger, charger_detail, lire_schema

from .conftest import EXEMPLE, RACINE

# Ancienne clé -> la clé unique qui la remplace.
ANCIENNES = {
    "garde.motifs_essai": "profils.suffixe_essai",
    "playbooks.profil": "profils.orchestrateur",
    "flux.motifs_secrets": "secrets.motifs",
    "pulse.motifs_secrets": "secrets.motifs",
    "hermes.cartes.board_campagne": "boards.campagne",
    "hermes.kanban.max_in_progress": "organisation.plafond_agents",
    "garde.hermes_bin": "commandes.hermes",
    "playbooks.hermes": "commandes.hermes",
    "pulse.commandes.hermes": "commandes.hermes",
    "observateur.commande_hermes": "commandes.hermes",
    "garde.services_demarrage": "chemins.services_demarrage",
    "pulse.launchd.dossiers": "chemins.services_demarrage",
    "flux.delai_lecture_ms": "bases.attente_verrou_ms",
    "irreversible.delai_lecture_ms": "bases.attente_verrou_ms",
}
# Les clés uniques lues par plusieurs modules, au socle, avec leur valeur par défaut.
SOCLE_ATTENDU = {
    "profils.orchestrateur": "default",
    "profils.suffixe_essai": "-essai",
    "boards.campagne": None,
    "commandes.hermes": ["hermes"],
    "bases.attente_verrou_ms": 200,
    "chemins.services_demarrage": [
        "~/Library/LaunchAgents",
        "/Library/LaunchAgents",
        "/Library/LaunchDaemons",
    ],
}
# Les lectures relatives d'une ancienne clé, par module (lecteurs propres à chacun).
LECTURES_RELATIVES = re.compile(
    r"""\b(?:g|_lire|lire|R\.lire|rg\.v|v)\(\s*(?:[^,()"']*,\s*)?["'](?:motifs_essai|"""
    r"""hermes_bin|services_demarrage|profil|hermes|motifs_secrets|commandes\.hermes|"""
    r"""commande_hermes|delai_lecture_ms)["']"""
)
SOURCES = [RACINE / "src" / "empire_harnais", RACINE / "plugins"]


def _noeud(schema: dict, cle: str):
    noeud = schema
    for partie in cle.split("."):
        noeud = config.resoudre(noeud, schema).get("properties", {}).get(partie)
        if noeud is None:
            return None
    return noeud


def _fichiers_du_code():
    for dossier in SOURCES:
        for fichier in sorted(dossier.rglob("*")):
            if (
                fichier.suffix in (".py", ".yaml")
                and "__pycache__" not in fichier.parts
            ):
                yield fichier


@pytest.mark.parametrize("ancienne", sorted(ANCIENNES))
def test_l_ancienne_cle_n_est_plus_au_schema(ancienne):
    assert _noeud(lire_schema(), ancienne) is None
    assert _noeud(lire_schema(), ANCIENNES[ancienne]) is not None


@pytest.mark.parametrize("ancienne", sorted(ANCIENNES))
def test_l_ancienne_cle_n_est_dans_aucun_defaut_ni_dans_l_exemple(ancienne):
    modules, _ = config.defauts_modules()
    for nom, donnees in modules.items():
        assert config.valeur(donnees, ancienne, None) is None, nom
    exemple = yaml.safe_load(EXEMPLE.read_text(encoding="utf-8"))
    assert config.valeur(exemple, ancienne, "absente") == "absente"


@pytest.mark.parametrize("ancienne", sorted(ANCIENNES))
def test_un_fichier_qui_pose_l_ancienne_cle_est_refuse(ancienne, ecrire):
    parties = ancienne.split(".")
    texte = "".join(f"{'  ' * i}{p}:\n" for i, p in enumerate(parties[:-1]))
    texte += f"{'  ' * (len(parties) - 1)}{parties[-1]}: [x]\n"
    res = charger_detail(ecrire("u.yaml", texte))
    assert ancienne in [e.chemin for e in res.erreurs]


def test_la_recherche_ne_trouve_aucune_ancienne_cle_dans_le_code():
    """Les noms pointés, partout ; les lectures relatives (`g("hermes_bin")`…), aussi."""
    trouvees = []
    for fichier in _fichiers_du_code():
        texte = fichier.read_text(encoding="utf-8")
        for ancienne in ANCIENNES:
            if re.search(rf"(?<![\w.]){re.escape(ancienne)}(?![\w])", texte):
                trouvees.append(f"{fichier.relative_to(RACINE)} : {ancienne}")
        for m in LECTURES_RELATIVES.finditer(texte):
            trouvees.append(f"{fichier.relative_to(RACINE)} : {m.group(0)}")
    assert trouvees == []


@pytest.mark.parametrize(("cle", "attendu"), sorted(SOCLE_ATTENDU.items()))
def test_la_cle_unique_est_au_socle(cle, attendu):
    assert config.du_socle(cle) == attendu
    assert config.valeur(charger(), cle) == attendu  # règle 3 : sans fichier, le socle


def test_les_motifs_de_secrets_reunissent_ceux_du_flux_et_de_pulse():
    """Pulse avait un motif de plus (le jeton d'un bot, chiffres:texte) : il vaut pour tous."""
    motifs = config.du_socle("secrets.motifs")
    assert r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b" in motifs
    assert "sk-[A-Za-z0-9_-]{12,}" in motifs and len(motifs) == len(set(motifs)) == 6


def test_la_commande_hermes_vide_est_refusee_et_nommee(ecrire):
    """Depuis S1, le schéma porte `minItems: 1` : le chargeur refuse la liste vide, nommée.
    La lecture du réglage la refuse encore pour des réglages partiels, jamais validés."""
    with pytest.raises(config.ReglagesInvalides) as refus:
        charger(ecrire("u.yaml", "commandes:\n  hermes: []\n"))
    (erreur,) = refus.value.erreurs
    assert (erreur.chemin, erreur.valeur) == ("commandes.hermes", [])
    assert erreur.attendu == "au moins un élément"
    with pytest.raises(config.ReglagesInvalides) as refus:
        config.commande_hermes({"commandes": {"hermes": []}})
    (erreur,) = refus.value.erreurs
    assert (erreur.chemin, erreur.valeur) == ("commandes.hermes", [])
    assert config.commande_hermes({}) == ["hermes"]  # partiel : le socle


# ---------------------------------------------------------------- R39 : la clé unique gouverne


def _reglages(ecrire, texte: str) -> dict:
    return charger(ecrire("u.yaml", texte))


def test_le_suffixe_d_essai_gouverne_le_garde_et_la_releve(ecrire):
    from empire_harnais.garde.reglages import construire as garde
    from empire_harnais.garde.zones import est_essai
    from empire_harnais.releve.reglages import construire as releve

    r = _reglages(ecrire, "profils:\n  suffixe_essai: -banc\n")
    assert est_essai("juriste-banc", garde(r)) and not est_essai(
        "juriste-essai", garde(r)
    )
    assert releve(r).profil_essai("poste") == "poste-banc"
    defaut = _reglages(ecrire, "")
    assert est_essai("juriste-essai", garde(defaut))
    assert releve(defaut).profil_essai("poste") == "poste-essai"


def test_l_orchestrateur_et_la_commande_gouvernent_les_playbooks(ecrire):
    from empire_harnais.playbooks import reglages as P

    r = _reglages(
        ecrire,
        "profils:\n  orchestrateur: chef\ncommandes:\n  hermes: [/opt/hermes, -v]\n",
    )
    assert P.profil(r) == "chef"
    assert P.commande_hermes(r) == ["/opt/hermes", "-v"]
    assert (P.profil({}), P.commande_hermes({})) == ("default", ["hermes"])


def test_la_commande_hermes_gouverne_garde_pulse_observateur(ecrire):
    from empire_harnais.garde.reglages import construire as garde
    from empire_harnais.observateur import reglages as O
    from empire_harnais.pulse import reglages as PU

    r = _reglages(ecrire, "commandes:\n  hermes: [/opt/hermes]\n")
    assert garde(r).commande_hermes == ("/opt/hermes",)
    assert PU.commande_hermes(r) == ["/opt/hermes"]
    assert O.commande_hermes(r) == ["/opt/hermes"]


def test_les_motifs_de_secrets_gouvernent_le_flux_et_pulse(ecrire, tmp_path):
    from empire_harnais.flux.ecrire import EvenementRefuse, ecrire as ecrire_flux
    from empire_harnais.pulse import reglages as PU

    (tmp_path / "Empire").mkdir()
    texte = (
        f"chemins:\n  empire: {tmp_path / 'Empire'}\n"
        "secrets:\n  motifs: ['ZZSECRET[0-9]+']\n"
    )
    r = _reglages(ecrire, texte)
    assert PU.motifs_secrets(r) == ["ZZSECRET[0-9]+"]
    with pytest.raises(EvenementRefuse):
        ecrire_flux({"type": "essai", "source": "garde", "outil": "ZZSECRET42"}, r)
    ecrire_flux({"type": "essai", "source": "garde", "outil": "sk-pas-un-motif-ici"}, r)
    assert PU.motifs_secrets({}) == config.du_socle("secrets.motifs")


def test_l_attente_de_lecture_gouverne_flux_portes_observateur_irreversible(ecrire):
    from empire_harnais.flux import reglages as F
    from empire_harnais.observateur import reglages as O
    from empire_harnais.portes import reglages as PO

    r = _reglages(ecrire, "bases:\n  attente_verrou_ms: 1500\n")
    lus = (F.attente_verrou_ms(r), O.delai_lecture_ms(r), PO.delai_ms(r))
    assert lus == (1500, 1500, 1500)
    assert F.attente_verrou_ms({}) == 200


def test_les_services_de_demarrage_gouvernent_le_garde_et_pulse(ecrire, tmp_path):
    from empire_harnais.garde.reglages import construire as garde
    from empire_harnais.pulse import reglages as PU

    agents = tmp_path / "Agents"
    r = _reglages(ecrire, f"chemins:\n  services_demarrage: [{agents}]\n")
    assert garde(r).services_demarrage == (str(agents.resolve()),)
    assert PU.dossiers_launchd(r) == [str(agents)]


# Les motifs de secrets ne sont pas recopiés : une copie figée dans le fichier de l'utilisateur
# masquerait un motif ajouté au socle. L'exemple les nomme en commentaire.
NOMMEES_SEULEMENT = {"secrets.motifs"}


def test_l_exemple_montre_chaque_cle_du_socle():
    texte = EXEMPLE.read_text(encoding="utf-8")
    exemple = yaml.safe_load(texte)
    for racine, valeurs in config.SOCLE.items():
        assert racine in exemple, racine
        for cle in valeurs:
            nom = f"{racine}.{cle}"
            if nom in NOMMEES_SEULEMENT:
                assert nom in texte and config.valeur(exemple, nom, None) is None
            else:
                assert config.valeur(exemple, nom, "absente") != "absente", nom


def test_les_racines_du_socle_sont_decrites_au_schema():
    proprietes = lire_schema()["properties"]
    for racine in config.SOCLE:
        assert str(proprietes[racine].get("description", "")).strip(), racine


def test_aucun_test_ni_code_ne_lit_plus_un_repli_local_du_chargeur():
    """Les replis devenus inutiles depuis la règle 3 du chargeur (INTERFACES § 2) : retirés."""
    from empire_harnais.banc import cli as banc_cli
    from empire_harnais.flux import reglages as F
    from empire_harnais.patron import reglages as PA
    from empire_harnais.playbooks import reglages as PB
    from empire_harnais.pulse import reglages as PU

    assert not hasattr(PA, "charger") and not hasattr(PB, "charger")
    assert not hasattr(banc_cli, "_reglages")
    assert not hasattr(F, "charger_reglages") and not hasattr(PU, "charger_reglages")
    assert not hasattr(F, "defauts_du_module") and not hasattr(PU, "defauts_du_module")


def test_le_repli_voulu_du_garde_reste_ecrit_comme_tel():
    texte = (RACINE / "src" / "empire_harnais" / "garde" / "reglages.py").read_text(
        encoding="utf-8"
    )
    assert "repli voulu" in texte.lower()
    assert Path(config.__file__).name == "config.py"
