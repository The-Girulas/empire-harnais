"""La SOUL livrée et `verifier`, critère par critère : A1-1 (les titres), A1-3, A1-4, A1-5,
A1-6, A1-7, A1-9, A1-10 et A1-11 ([source privée]).

Chaque refus se joue sur une copie privée de la SOUL livrée, après avoir vérifié que la SOUL
livrée elle-même est acceptée : le refus vient donc du seul changement de la copie."""

from __future__ import annotations

import re

import pytest
import yaml

from .conftest import (
    DESCRIPTION,
    DOC,
    MODULE,
    SKILL,
    SOUL,
    TITRES,
    avec_section,
    blocs,
    elements_de_liste,
    inserer,
    nombres,
    sans_mot,
    section,
    titres_niveau_2,
    valeur_empire,
)

ROLE, JAMAIS, OUTILS, CLASSEMENT, ROUTAGE, REGLE, NIVEAUX, INDEX = TITRES

VERBES = ("classer", "cadrer", "affecter", "suivre", "briefer", "apprendre")
EXPRESSIONS = (
    "produire",
    "trancher l'irréversible",
    "parler au-dehors",
    "réécrire un critère",
)
# A1-4 redit par la décision du 18/11 (« Amadeus maîtresse du Mac ») : le terminal local
# est permis ; l'exécution de code et le navigateur restent absents.
PHRASE_OUTILS = "Le terminal, local."
OUTILS_INTERDITS = (
    "execute_code",
    "code_execution",
    "browser",
)
MOTS_CLASSEMENT = (
    "patron",
    "fiche de classement",
    "carte racine",
    "kanban_create",
    "parents",
)
MOTS_ROUTAGE = ("assignee", "skipped_nonspawnable", "parents")
MOTS_AGENDA = (
    "agenda",
    "reflow-solve",
    "skill-agenda",
    "tetris",
    "règle d'or",
    "règle d’or",
)
SKILLS_MINIMUM = ("marechale", "patron", "anti-complaisance", "decision")
FORME_INDEX = re.compile(r"^- `([^`]+)` : \S")


@pytest.fixture
def acceptee(verifier, soul_livree):
    """La SOUL livrée, acceptée par `verifier` sous empire.yaml du harnais."""
    code, err = verifier(soul_livree)
    assert code == 0, err
    return soul_livree


def _refus(verifier, texte: str) -> str:
    code, err = verifier(texte)
    assert code == 1, err
    return err


# ---------------------------------------------------------------- A1-1 : les titres


def test_a1_1_un_titre_de_niveau_1_puis_les_huit_titres_dans_l_ordre(soul_livree):
    """A1-1 : un titre de niveau 1, puis les huit titres de niveau 2, dans cet ordre."""
    premiere = next(x for x in soul_livree.splitlines() if x.strip())
    assert premiere.startswith("# ")
    assert blocs(soul_livree)[0].strip(), "le titre de niveau 1 vient avant les autres"
    assert [t for t in titres_niveau_2(soul_livree) if t in TITRES] == list(TITRES)


def test_a1_1_la_soul_livree_est_acceptee(acceptee):
    """A1-1 : `verifier` accepte la SOUL livrée sous empire.yaml du harnais (code 0)."""


def test_a1_1_apostrophe_droite(soul_livree):
    """La forme du texte : la SOUL est en français, avec l'apostrophe droite."""
    assert "’" not in soul_livree


@pytest.mark.parametrize("titre", TITRES)
def test_a1_1_titre_absent_refuse_motif_section(verifier, acceptee, titre):
    """A1-1 : `verifier` refuse une SOUL à qui manque l'un des huit titres, en le nommant
    (motif « section »)."""
    copie = acceptee.replace(f"{titre}\n", "", 1)
    assert copie != acceptee
    err = _refus(verifier, copie)
    assert "section" in err
    assert titre[3:] in err


def test_a1_1_titres_dans_un_autre_ordre_refuse_motif_section(verifier, acceptee):
    """A1-1 : `verifier` refuse une SOUL qui donne les titres dans un autre ordre, en nommant
    le titre (motif « section »)."""
    morceaux = blocs(acceptee)
    i = next(k for k, b in enumerate(morceaux) if b.startswith(OUTILS + "\n"))
    j = next(k for k, b in enumerate(morceaux) if b.startswith(CLASSEMENT + "\n"))
    morceaux = [m if m.endswith("\n") else m + "\n" for m in morceaux]
    morceaux[i], morceaux[j] = morceaux[j], morceaux[i]
    err = _refus(verifier, "".join(morceaux))
    assert "section" in err
    assert OUTILS[3:] in err or CLASSEMENT[3:] in err


def test_a1_1_un_refus_ecrit_chaque_motif_sur_sa_ligne(verifier, acceptee):
    """La commande : un refus de `verifier` écrit chaque motif à la sortie d'erreur, un par
    ligne."""
    copie = inserer(acceptee, OUTILS, ["- browser"])
    copie = inserer(copie, CLASSEMENT, ["Je lance decompose."])
    lignes = _refus(verifier, copie).splitlines()
    interdit = {k for k, x in enumerate(lignes) if "outil interdit" in x}
    contenu = {k for k, x in enumerate(lignes) if "contenu" in x}
    assert interdit and contenu
    assert any(a != b for a in interdit for b in contenu)


# ---------------------------------------------------------------- A1-3 : elle ne produit pas


def test_a1_3_mon_role_nomme_les_six_verbes(soul_livree):
    """A1-3 : `## Mon rôle` nomme ses six verbes."""
    corps = section(soul_livree, ROLE).lower()
    for verbe in VERBES:
        assert verbe in corps, verbe


def test_a1_3_ce_que_je_ne_fais_jamais(soul_livree):
    """A1-3 : `## Ce que je ne fais jamais` nomme produire, trancher l'irréversible, parler
    au-dehors, réécrire un critère ; la règle de R06 par `kanban_create` ; ce que « traiter »
    veut dire sans produire (classer, cadrer, affecter, jamais livrer l'ouvrage)."""
    corps = section(soul_livree, JAMAIS)
    bas = corps.lower()
    for mot in EXPRESSIONS:
        assert mot in bas, mot
    assert "kanban_create" in corps
    for mot in ("traiter", "classer", "cadrer", "affecter", "livrer"):
        assert mot in bas, mot


@pytest.mark.parametrize("verbe", VERBES)
def test_a1_3_verbe_absent_refuse_motif_contenu(verifier, acceptee, verbe):
    """A1-3 : `verifier` refuse une SOUL à qui manque, dans sa section, l'un des six verbes,
    en le nommant (motif « contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, ROLE, verbe))
    assert "contenu" in err
    assert verbe in err.lower()


@pytest.mark.parametrize("mot", [*EXPRESSIONS, "kanban_create"])
def test_a1_3_expression_absente_refusee_motif_contenu(verifier, acceptee, mot):
    """A1-3 : `verifier` refuse une SOUL à qui manque, dans sa section, l'une des quatre
    expressions ou `kanban_create`, en le nommant (motif « contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, JAMAIS, mot))
    assert "contenu" in err
    assert mot in err.lower()


# ---------------------------------------------------------------- A1-4 : ses outils


def test_a1_4_mes_outils_en_elements_de_liste(soul_livree):
    """A1-4 : les outils permanents en éléments de liste : le Kanban, les skills, la mémoire,
    les fichiers de l'hôte ; un élément commence par `Le noyau` et nomme chaque élément
    d'`organisation.outils_noyau` ; le terminal local (décision du 18/11)."""
    corps = section(soul_livree, OUTILS)
    elements = elements_de_liste(corps)
    assert elements
    tout = " ".join(elements).lower()
    for mot in ("kanban", "skill", "mémoire", "hôte"):
        assert mot in tout, mot
    noyau = [x for x in elements if x.startswith("- Le noyau")]
    assert len(noyau) == 1
    for outil in valeur_empire("organisation.outils_noyau"):
        assert outil in noyau[0], outil
    assert len(elements) <= valeur_empire("organisation.outils_permanents_max")
    assert PHRASE_OUTILS in corps


def test_a1_4_aucun_element_ne_nomme_un_outil_interdit(soul_livree):
    """A1-4 : aucun élément de liste ne nomme execute_code, code_execution ou browser (F-A1,
    redit par la décision du 18/11 : le terminal est permis)."""
    tout = " ".join(elements_de_liste(section(soul_livree, OUTILS))).lower()
    for outil in OUTILS_INTERDITS:
        assert outil not in tout, outil


@pytest.mark.parametrize("outil", valeur_empire("organisation.outils_noyau"))
def test_a1_4_element_du_noyau_absent_refuse_motif_noyau(verifier, acceptee, outil):
    """A1-4 : `verifier` refuse un élément du noyau absent (« noyau », l'élément nommé)."""
    err = _refus(verifier, sans_mot(acceptee, OUTILS, outil))
    assert "noyau" in err
    assert outil in err


def test_a1_4_plus_d_elements_que_le_plafond_refuse(verifier, acceptee):
    """A1-4 : `verifier` refuse plus d'éléments de liste qu'`organisation.outils_permanents_max`
    (« plafond d'outils », le compte)."""
    plafond = valeur_empire("organisation.outils_permanents_max")
    n = len(elements_de_liste(section(acceptee, OUTILS)))
    ajout = [f"- Ensemble neutre {k}" for k in range(1, plafond + 2 - n)]
    copie = inserer(acceptee, OUTILS, ajout)
    assert len(elements_de_liste(section(copie, OUTILS))) == plafond + 1
    err = _refus(verifier, copie)
    assert "plafond d'outils" in err
    assert str(plafond + 1) in err


@pytest.mark.parametrize("outil", OUTILS_INTERDITS)
def test_a1_4_outil_interdit_nomme_refuse(verifier, acceptee, outil):
    """A1-4 : `verifier` refuse un outil interdit nommé dans un élément de liste
    (« outil interdit »)."""
    err = _refus(verifier, inserer(acceptee, OUTILS, [f"- {outil}"]))
    assert "outil interdit" in err


def test_a1_4_phrase_absente_refusee_motif_contenu(verifier, acceptee):
    """A1-4 : `verifier` refuse l'élément « Le terminal, local. » absent (« contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, OUTILS, PHRASE_OUTILS))
    assert "contenu" in err


# ---------------------------------------------------------------- A1-5 : le classement


def test_a1_5_le_classement(soul_livree):
    """A1-5 : `## Le classement` contient `patron`, « fiche de classement », « carte
    racine », `kanban_create` et `parents`, et pas `decompose`."""
    corps = section(soul_livree, CLASSEMENT)
    for mot in MOTS_CLASSEMENT:
        assert mot in corps, mot
    assert "decompose" not in corps.lower()


@pytest.mark.parametrize("mot", MOTS_CLASSEMENT)
def test_a1_5_mot_absent_refuse_motif_contenu(verifier, acceptee, mot):
    """A1-5 : `verifier` refuse une SOUL dont la section ne contient pas l'un des mots exigés
    (motif « contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, CLASSEMENT, mot))
    assert "contenu" in err


def test_a1_5_decompose_refuse_motif_contenu(verifier, acceptee):
    """A1-5 : `verifier` refuse une SOUL dont la section contient `decompose` (« contenu »)."""
    err = _refus(verifier, inserer(acceptee, CLASSEMENT, ["Je lance decompose."]))
    assert "contenu" in err


# ---------------------------------------------------------------- A1-6 et A1-7 : le routage


def test_a1_6_le_routage_des_cartes(soul_livree):
    """A1-6 : `## Le routage des cartes` contient `assignee`, `skipped_nonspawnable` et
    `parents`, la décision commune, et nomme le board de `boards.campagne`."""
    corps = section(soul_livree, ROUTAGE)
    for mot in MOTS_ROUTAGE:
        assert mot in corps, mot
    assert "décision commune" in corps.lower()
    assert valeur_empire("boards.campagne") in corps


@pytest.mark.parametrize("mot", MOTS_ROUTAGE)
def test_a1_6_mot_absent_refuse_motif_contenu(verifier, acceptee, mot):
    """A1-6 : `verifier` refuse une SOUL dont la section ne contient pas `assignee`,
    `skipped_nonspawnable` ou `parents` (motif « contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, ROUTAGE, mot))
    assert "contenu" in err


def test_a1_7_la_carte_sensible_passe_la_revue_adverse(soul_livree):
    """A1-7 redit par D-7 (R36, [source privée]) : une carte sensible porte
    `[sensible:<motif>]` et passe la revue adverse avant le go ; la règle ne nomme aucun
    modèle."""
    corps = section(soul_livree, ROUTAGE)
    assert "[sensible:" in corps
    assert "revue adverse" in corps.lower()
    assert "meta/muse-ember" not in corps
    assert valeur_empire("modeles.executants") not in corps


# ---------------------------------------------------------------- A1-9 : la règle de la Maréchale


def test_a1_9_la_regle_de_la_marechale(soul_livree):
    """A1-9 : la section contient « général », « playbook » et le nombre du seuil."""
    corps = section(soul_livree, REGLE)
    for mot in ("général", "playbook"):
        assert mot in corps.lower(), mot
    assert str(valeur_empire("organisation.marechale_seuil")) in nombres(corps)


@pytest.mark.parametrize("mot", ["général", "playbook"])
def test_a1_9_mot_absent_refuse_motif_contenu(verifier, acceptee, mot):
    """A1-9 : `verifier` refuse une SOUL dont la section ne contient pas « général » ou
    « playbook » (motif « contenu »)."""
    err = _refus(verifier, sans_mot(acceptee, REGLE, mot))
    assert "contenu" in err


def test_a1_9_nombre_du_seuil_absent_refuse_motif_contenu(verifier, acceptee):
    """A1-9 : `verifier` refuse une SOUL dont la section ne contient pas le nombre du seuil
    (motif « contenu »)."""
    seuil = str(valeur_empire("organisation.marechale_seuil"))
    corps = section(acceptee, REGLE)
    sans = re.sub(rf"\b{seuil}\b", "", corps)
    assert sans != corps
    err = _refus(verifier, avec_section(acceptee, REGLE, sans))
    assert "contenu" in err


# ---------------------------------------------------------------- A1-10 : alertes et index


def test_a1_10_niveaux_une_fois_chacun_avec_leur_destination(soul_livree):
    """A1-10 : `## Les niveaux d'alerte` nomme N1 à N5, chacun une fois, avec sa destination
    lue dans alertes.discord (Discord), alertes.briefing (le briefing), alertes.registre (le
    registre)."""
    corps = section(soul_livree, NIVEAUX)
    destinations = {
        niveau: mot
        for cle, mot in (
            ("alertes.discord", "discord"),
            ("alertes.briefing", "briefing"),
            ("alertes.registre", "registre"),
        )
        for niveau in valeur_empire(cle)
    }
    assert sorted(destinations) == ["N1", "N2", "N3", "N4", "N5"]
    for niveau, mot in destinations.items():
        motif = rf"\b{niveau}\b"
        assert len(re.findall(motif, corps)) == 1, niveau
        ligne = next(x for x in corps.splitlines() if re.search(motif, x))
        assert mot in ligne.lower(), (niveau, mot)


def test_a1_10_index_un_skill_par_ligne_a_sa_forme(soul_livree):
    """A1-10 : `## L'index de mes skills`, un skill par ligne, de la forme
    « - `<nom>` : <rôle> » ; au moins marechale, patron, anti-complaisance et decision."""
    elements = elements_de_liste(section(soul_livree, INDEX))
    assert elements
    for ligne in elements:
        assert FORME_INDEX.match(ligne), ligne
    noms = [FORME_INDEX.match(x).group(1) for x in elements]
    for nom in SKILLS_MINIMUM:
        assert nom in noms, nom


def test_a1_10_skills_ecrit_les_noms_de_l_index_dans_leur_ordre(jouer, soul_livree):
    """A1-10 : `skills --soul <fichier>` écrit les noms de l'index, un par ligne, dans leur
    ordre, et rien d'autre ; sur la SOUL livrée, au moins les quatre noms."""
    elements = elements_de_liste(section(soul_livree, INDEX))
    attendus = [FORME_INDEX.match(x).group(1) for x in elements]
    code, out, err = jouer("skills", "--soul", SOUL)
    assert code == 0, err
    assert out.splitlines() == attendus
    assert set(SKILLS_MINIMUM) <= set(out.splitlines())


def test_a1_10_skills_sur_un_index_prive(jouer, tmp_path):
    """A1-10 : `skills` rend les noms d'un autre index, dans son ordre, et rien d'autre."""
    soul = tmp_path / "SOUL.md"
    soul.write_text(
        "# Essai\n\n" + INDEX + "\n\n- `gamma` : le premier.\n- `alpha` : le second.\n"
        "- `beta` : le troisième.\n",
        encoding="utf-8",
    )
    code, out, err = jouer("skills", "--soul", soul)
    assert code == 0, err
    assert out.splitlines() == ["gamma", "alpha", "beta"]


def test_a1_10_le_skill_marechale_a_son_en_tete():
    """A1-10 : profils/default/skills/empire/marechale/SKILL.md porte un en-tête YAML avec
    `name: marechale` et une `description` non vide, à la forme de skills/patron/SKILL.md."""
    texte = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert texte.startswith("---\n")
    entete = texte[4:].split("\n---\n", 1)
    assert len(entete) == 2, "l'en-tête YAML n'est pas fermé"
    donnees = yaml.safe_load(entete[0])
    assert donnees["name"] == "marechale"
    assert isinstance(donnees["description"], str) and donnees["description"].strip()


# ---------------------------------------------------------------- A1-11 : l'agenda sorti


def _fichiers(dossier):
    return sorted(
        p for p in dossier.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    )


def test_a1_11_aucun_mot_de_l_agenda():
    """A1-11 : ni la SOUL livrée, ni le gabarit, ni description.md, ni le skill marechale ne
    contiennent « agenda », « reflow-solve », « skill-agenda », « tetris », « règle d'or »."""
    gabarits = [p for p in _fichiers(MODULE) if p.suffix != ".py"]
    assert gabarits
    for chemin in [SOUL, *gabarits, DESCRIPTION, *_fichiers(SKILL)]:
        bas = chemin.read_text(encoding="utf-8").lower()
        for mot in MOTS_AGENDA:
            assert mot not in bas, (chemin, mot)


def test_a1_11_la_description_un_paragraphe_sans_nom_propre():
    """A1-11 : profils/default/description.md tient en un paragraphe non vide, sans nom
    propre, et dit son rôle."""
    texte = DESCRIPTION.read_text(encoding="utf-8").strip()
    assert texte
    assert "\n\n" not in texte
    bas = texte.lower()
    assert "dupont" not in bas
    role = ("maréchale", "orchestr", "classe", "cadre", "affecte", "coordonn", "brief")
    assert any(mot in bas for mot in role)


def test_a1_11_aucun_fichier_d_a1_ne_contient_auto():
    """A1-11 : aucun fichier des chemins d'A1 ne contient l'option d'auto-découpage."""
    option = "-" * 2 + "auto"
    for chemin in [*_fichiers(MODULE), SOUL, DESCRIPTION, *_fichiers(SKILL), DOC]:
        assert option not in chemin.read_text(encoding="utf-8"), chemin
