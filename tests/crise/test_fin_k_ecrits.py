"""K-10 à K-12 : les gabarits, les contrôles des écrits, les écrits de l'instance (spec du
paquet K)."""

from __future__ import annotations

import hashlib
import os
from datetime import timedelta
from pathlib import Path

import pytest

from .montage_k import (
    LISTE_OK,
    MARCHE_OK,
    RETEX_OK,
    SCENARIO_OK,
    SECOND_CANAL_OK,
    T0,
    TITRES,
    Horloge,
    crise,
    dossier_ecrits,
    poser,
    reglages_pour,
    sans_section,
)

NOMS = (
    "tableau_situation",
    "journal_decisions",
    "suivi_actions",
    "note_reflexion",
    "retex",
    "liste_urgence",
    "marche_manuelle",
    "scenario_exercice",
)

MARQUES = {
    "tableau_situation": (
        "Situation", "Opérations", "Communication", "Liaisons", "Logistique",
        "fait", "évaluation", "hypothèse", "source", "périmée", "{{appel}}",
    ),
    "journal_decisions": (
        "Décision", "Raison", "Action", "Heure", "Options écartées", "Réversibilité",
        "Ce qui la rouvrirait", "Heure de revue", "{{appel}}",
    ),
    "suivi_actions": ("Nom", "Durée", "Accusé de réception"),
    "note_reflexion": (
        "Qu'est-ce que c'est, vraiment", "pièges", "acteurs inhabituels", "initiatives",
        "explication alternative", "échouer entièrement",
    ),
}  # fmt: skip


@pytest.fixture
def reglages(tmp_path):
    return reglages_pour(tmp_path)


# ------------------------------------------------------------------ K-10


def test_k_10_noms():
    assert tuple(crise("gabarits").NOMS) == NOMS


@pytest.mark.parametrize("nom", NOMS)
def test_k_10_chaque_gabarit_se_lit(nom):
    texte = crise("gabarits").gabarit(nom)
    assert isinstance(texte, str) and texte.strip()
    import empire_harnais.crise as paquet

    fichier = Path(paquet.__file__).parent / "gabarits" / f"{nom}.md"
    assert fichier.read_text(encoding="utf-8") == texte


def test_k_10_nom_inconnu():
    with pytest.raises(KeyError):
        crise("gabarits").gabarit("inconnu")


@pytest.mark.parametrize("nom", sorted(MARQUES))
def test_k_10_marques_des_documents(nom):
    texte = crise("gabarits").gabarit(nom)
    manquent = [m for m in MARQUES[nom] if m not in texte]
    assert manquent == []


def test_k_10_le_tableau_par_fonction_en_titres():
    lignes = crise("gabarits").gabarit("tableau_situation").splitlines()
    titres = {x.lstrip("#").strip() for x in lignes if x.startswith("#")}
    assert {
        "Situation",
        "Opérations",
        "Communication",
        "Liaisons",
        "Logistique",
    } <= titres


@pytest.mark.parametrize("nom", sorted(TITRES))
def test_k_10_titres_des_ecrits(nom):
    lignes = crise("gabarits").gabarit(nom).splitlines()
    manquent = [t for t in TITRES[nom] if f"## {t}" not in lignes]
    assert manquent == []


# ------------------------------------------------------------------ K-11, la liste d'urgence


def test_k_11_liste_qui_tient(reglages):
    assert crise("ecrits").verifier_liste_urgence(LISTE_OK, reglages) == []


def test_k_11_liste_cheffe_ou_chef(reglages):
    texte = LISTE_OK.replace("Cheffe de cellule :", "Chef de cellule :")
    assert crise("ecrits").verifier_liste_urgence(texte, reglages) == []


def test_k_11_liste_nis2_trois_jalons(reglages):
    texte = LISTE_OK.replace(
        "## Premiers gestes",
        "- nis2 : 24h, 72h, 1mois depuis la détection (NIS2, article 23)\n\n## Premiers gestes",
    )
    assert crise("ecrits").verifier_liste_urgence(texte, reglages) == []


LISTE_FAUTIVE = {
    **{f"sans {t}": sans_section(LISTE_OK, t) for t in TITRES["liste_urgence"]},
    "premiere ligne": LISTE_OK.replace("# Liste d'urgence : ", "# Liste : "),
    "jalons faux": LISTE_OK.replace("rgpd : 72h", "rgpd : 48h"),
    "regime inconnu": LISTE_OK.replace("- rgpd : 72h", "- cnil : 72h"),
    "sans base legale": LISTE_OK.replace(" (RGPD, article 33)", ""),
    "heure limite au-dela": LISTE_OK.replace("H+48h", "H+80h"),
    "heure limite illisible": LISTE_OK.replace("H+48h", "demain"),
    "une seule branche": LISTE_OK.split("### Branche B")[0]
    + "## Déclaration d'attente" + LISTE_OK.split("## Déclaration d'attente")[1],
    "branche sans action": LISTE_OK.replace("Action préparée : clore et consigner.\n", ""),
    "branche sans declencheur": LISTE_OK.replace("Déclencheur : aucune donnée exposée.\n", ""),
    "sans decideur": LISTE_OK.replace("Décideur : le principal\n", ""),
    "sans chef": LISTE_OK.replace("Cheffe de cellule : l'orchestrateur\n", ""),
    "attente vide": LISTE_OK.replace(
        "Nous examinons un signalement et reviendrons vers vous sous 24 heures.\n", ""
    ),
    "sans contact": LISTE_OK.replace("- L'autorité de contrôle.\n", ""),
    "sans geste": LISTE_OK.replace("1. Isoler sans effacer.\n2. Préparer la déclaration d'attente.\n", ""),
}  # fmt: skip


@pytest.mark.parametrize("cas", sorted(LISTE_FAUTIVE))
def test_k_11_liste_fautive(reglages, cas):
    assert crise("ecrits").verifier_liste_urgence(LISTE_FAUTIVE[cas], reglages)


# ------------------------------------------------------------------ K-11, les autres écrits


def test_k_11_marche_qui_tient():
    assert crise("ecrits").verifier_marche_manuelle(MARCHE_OK) == []


MARCHE_FAUTIVE = {
    **{f"sans {t}": sans_section(MARCHE_OK, t) for t in TITRES["marche_manuelle"]},
    "deux etapes": MARCHE_OK.replace("3. Consigner à la main, heure par heure.\n", ""),
    "premiere ligne": MARCHE_OK.replace("# Marche manuelle", "# Marche"),
    "section vide": MARCHE_OK.replace(
        "Tout se fait sur papier, depuis la copie hors ligne.\n", ""
    ),
}


@pytest.mark.parametrize("cas", sorted(MARCHE_FAUTIVE))
def test_k_11_marche_fautive(cas):
    assert crise("ecrits").verifier_marche_manuelle(MARCHE_FAUTIVE[cas])


def test_k_11_scenario_qui_tient(reglages):
    assert crise("ecrits").verifier_scenario(SCENARIO_OK, reglages) == []


def test_k_11_scenario_quatre_objectifs(reglages):
    texte = SCENARIO_OK.replace("3. Clore", "3. Clore une période.\n4. Clore")
    assert crise("ecrits").verifier_scenario(texte, reglages) == []


SCENARIO_FAUTIF = {
    **{f"sans {t}": sans_section(SCENARIO_OK, t) for t in TITRES["scenario_exercice"]},
    "premiere ligne": SCENARIO_OK.replace("# Exercice : ", "# Jeu : "),
    "deux objectifs": SCENARIO_OK.replace("3. Clore une période en huit temps.\n", ""),
    "cinq objectifs": SCENARIO_OK.replace("3. Clore", "3. a\n4. b\n5. Clore"),
    "trop court": SCENARIO_OK.replace("Durée : 3h", "Durée : 2h"),
    "duree illisible": SCENARIO_OK.replace("Durée : 3h", "Durée : longtemps"),
    "sans decideur": SCENARIO_OK.replace("Décideur : le principal\n", ""),
    "trois observateurs": SCENARIO_OK.replace("obs1, obs2", "obs1, obs2, obs3"),
    "sans observateur": SCENARIO_OK.replace("Observateurs : obs1, obs2\n", ""),
    "deux injects": SCENARIO_OK.replace("- T+2h : la preuve tombe.\n", ""),
    "injects en desordre": SCENARIO_OK.replace("T+30min", "T+150min").replace("T+2h :", "T+1h :"),
    "inject au-dela": SCENARIO_OK.replace("T+2h :", "T+4h :"),
    "liste non nommee": SCENARIO_OK.replace("liste-urgence-fuite-client.md", "la liste"),
    "sans redescente": SCENARIO_OK.replace("La déclaration et la redescente.", "La déclaration."),
    "sans mode degrade": SCENARIO_OK.replace("- Le mode dégradé.\n", ""),
    "sans cellule": SCENARIO_OK.replace("la note de la cellule de réflexion", "la note"),
    "deux mesures": SCENARIO_OK.replace("- Note de réflexion : une par période.\n", ""),
    "preuves sans retex": SCENARIO_OK.replace(", le retour d'expérience.", "."),
}  # fmt: skip


@pytest.mark.parametrize("cas", sorted(SCENARIO_FAUTIF))
def test_k_11_scenario_fautif(reglages, cas):
    assert crise("ecrits").verifier_scenario(SCENARIO_FAUTIF[cas], reglages)


def test_k_11_retex_qui_tient(reglages):
    assert crise("ecrits").verifier_retex(RETEX_OK, reglages) == []


RETEX_FAUTIF = {
    **{f"sans {t}": sans_section(RETEX_OK, t) for t in TITRES["retex"]},
    "premiere ligne": RETEX_OK.replace("# Retour d'expérience", "# Bilan"),
    "chaud trop tot": RETEX_OK.replace("Délai : 48h", "Délai : 12h"),
    "chaud trop tard": RETEX_OK.replace("Délai : 48h", "Délai : 4j"),
    "froid trop tard": RETEX_OK.replace("Délai : 30j", "Délai : 45j"),
    "changement sans date": RETEX_OK.replace("- 2027-04-01 : ", "- bientôt : "),
    "changement sans responsable": RETEX_OK.replace(
        " (responsable : orchestrateur)", ""
    ),
    "pieces sans journal": RETEX_OK.replace(", le journal des décisions.", "."),
    "sans blame vide": RETEX_OK.replace(
        "On juge le système, jamais les personnes.\n", ""
    ),
}


@pytest.mark.parametrize("cas", sorted(RETEX_FAUTIF))
def test_k_11_retex_fautif(reglages, cas):
    assert crise("ecrits").verifier_retex(RETEX_FAUTIF[cas], reglages)


def test_k_11_second_canal():
    v = crise("ecrits").verifier_second_canal
    assert v(SECOND_CANAL_OK) == []
    assert v(SECOND_CANAL_OK.replace("Source : décision du principal, datée.\n", ""))
    assert v(SECOND_CANAL_OK.replace("Décision : aucun second canal ; la marche manuelle et la copie hors ligne le remplacent.\n", "Décision : \n"))  # fmt: skip


# ------------------------------------------------------------------ K-11, la copie hors ligne


def _sources(tmp_path):
    d = tmp_path / "src"
    d.mkdir()
    a, b = d / "liste-urgence-a.md", d / "contacts.md"
    a.write_text(LISTE_OK, encoding="utf-8")
    b.write_text("# Contacts\n- un rôle\n", encoding="utf-8")
    return [a, b]


def test_k_11_copie_faite_et_juste(tmp_path):
    e = crise("ecrits")
    sources = _sources(tmp_path)
    copie = tmp_path / "copie"
    e.faire_copie(sources, copie, horloge=Horloge())
    manifeste = (copie / "MANIFESTE.txt").read_text(encoding="utf-8").splitlines()
    assert manifeste[0] == "Date : 2027-03-01T09:00:00Z"
    for s in sources:
        sha = hashlib.sha256(s.read_bytes()).hexdigest()
        assert f"{sha}  {s.name}" in manifeste
        assert (copie / s.name).read_bytes() == s.read_bytes()
    assert e.verifier_copie(copie, sources, maintenant=T0 + timedelta(days=1)) == []


def test_k_11_copie_perimee(tmp_path):
    e = crise("ecrits")
    sources = _sources(tmp_path)
    e.faire_copie(sources, tmp_path / "copie", horloge=Horloge())
    sources[0].write_text(LISTE_OK + "\nUne branche de plus.\n", encoding="utf-8")
    assert e.verifier_copie(
        tmp_path / "copie", sources, maintenant=T0 + timedelta(days=1)
    )


def test_k_11_copie_sans_une_source(tmp_path):
    e = crise("ecrits")
    sources = _sources(tmp_path)
    e.faire_copie(sources[:1], tmp_path / "copie", horloge=Horloge())
    assert e.verifier_copie(
        tmp_path / "copie", sources, maintenant=T0 + timedelta(days=1)
    )


def test_k_11_copie_datee_dans_le_futur(tmp_path):
    e = crise("ecrits")
    sources = _sources(tmp_path)
    e.faire_copie(sources, tmp_path / "copie", horloge=Horloge())
    assert e.verifier_copie(
        tmp_path / "copie", sources, maintenant=T0 - timedelta(hours=1)
    )


@pytest.mark.parametrize("cas", ["sans manifeste", "date illisible"])
def test_k_11_manifeste_fautif(tmp_path, cas):
    e = crise("ecrits")
    sources = _sources(tmp_path)
    e.faire_copie(sources, tmp_path / "copie", horloge=Horloge())
    manifeste = tmp_path / "copie" / "MANIFESTE.txt"
    if cas == "sans manifeste":
        manifeste.unlink()
    else:
        lignes = manifeste.read_text(encoding="utf-8").splitlines()
        manifeste.write_text(
            "\n".join(["Date : hier"] + lignes[1:]) + "\n", encoding="utf-8"
        )
    assert e.verifier_copie(
        tmp_path / "copie", sources, maintenant=T0 + timedelta(days=1)
    )


# ------------------------------------------------------------------ K-11, le dossier


def test_k_11_dossier_qui_tient(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert isinstance(rendu, dict) and rendu
    assert {n: m for n, m in rendu.items() if m} == {}


@pytest.mark.parametrize(
    "fichier",
    [
        "marche-manuelle.md",
        "scenario-exercice.md",
        "grille-retex.md",
        "second-canal.md",
        "contacts.md",
    ],
)
def test_k_11_dossier_fichier_absent(tmp_path, reglages, fichier):
    dossier = dossier_ecrits(tmp_path, Horloge())
    (dossier / fichier).unlink()
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert any(rendu.values())


def test_k_11_dossier_sans_liste(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    (dossier / "liste-urgence-fuite-client.md").unlink()
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert any(rendu.values())


def test_k_11_dossier_liste_du_scenario_absente(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    texte = SCENARIO_OK.replace(
        "liste-urgence-fuite-client.md", "liste-urgence-autre.md"
    )
    (dossier / "scenario-exercice.md").write_text(texte, encoding="utf-8")
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert any(rendu.values())


def test_k_11_dossier_copie_perimee(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    (dossier / "marche-manuelle.md").write_text(
        MARCHE_OK + "\nUne étape de plus.\n", encoding="utf-8"
    )
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert any(rendu.values())


def test_k_11_dossier_sans_copie(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    for f in (dossier / "copie-hors-ligne").iterdir():
        f.unlink()
    (dossier / "copie-hors-ligne").rmdir()
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert any(rendu.values())


def test_k_11_dossier_liste_fautive(tmp_path, reglages):
    dossier = dossier_ecrits(tmp_path, Horloge())
    liste = dossier / "liste-urgence-fuite-client.md"
    liste.write_text(LISTE_FAUTIVE["sans base legale"], encoding="utf-8")
    crise("ecrits").faire_copie(
        [liste, dossier / "marche-manuelle.md", dossier / "contacts.md"],
        dossier / "copie-hors-ligne",
        horloge=Horloge(),
    )
    rendu = crise("ecrits").verifier_dossier(
        dossier, reglages, maintenant=T0 + timedelta(days=1)
    )
    assert rendu.get("liste-urgence-fuite-client.md")


# ------------------------------------------------------------------ K-12, l'instance

ECRITS = os.environ.get("EMPIRE_CRISE_ECRITS")


@pytest.mark.skipif(
    not ECRITS,
    reason="EMPIRE_CRISE_ECRITS absent : les écrits de l'instance ne se jugent pas ici",
)
def test_k_12_ecrits_de_l_instance(tmp_path):
    from datetime import datetime, timezone

    dossier = Path(ECRITS)
    assert dossier.is_dir(), f"dossier des écrits absent : {dossier}"
    reglages = reglages_pour(tmp_path)
    e = crise("ecrits")
    rendu = e.verifier_dossier(dossier, reglages, maintenant=datetime.now(timezone.utc))
    assert {n: m for n, m in rendu.items() if m} == {}
    listes = sorted(dossier.glob("liste-urgence-*.md"))
    avec_rgpd = [
        x for x in listes if "\n- rgpd : 72h depuis " in x.read_text(encoding="utf-8")
    ]
    assert avec_rgpd, "aucune liste d'urgence ne porte l'horloge rgpd de 72 h"
    scenario = (dossier / "scenario-exercice.md").read_text(encoding="utf-8")
    assert any(x.name in scenario for x in avec_rgpd), (
        "le scénario ne joue pas la liste à 72 h"
    )


def test_k_13_liste_lit_les_horloges(reglages):
    r = poser(reglages, "crise.horloges", {"rgpd": ["48h"]})
    texte = LISTE_OK.replace("rgpd : 72h", "rgpd : 48h").replace("H+48h", "H+24h")
    e = crise("ecrits")
    assert e.verifier_liste_urgence(texte, r) == []
    assert e.verifier_liste_urgence(texte, reglages)
