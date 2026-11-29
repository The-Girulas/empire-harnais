"""La fuite du refus de configuration (paquet H) : les tests d'acceptation, écrits avant le code.

Un refus nommé montre la valeur trouvée. Une clé secrète mal placée sortait donc en clair
(manque 2 du Contrôleur de A1, essai `hermes.environnement.OPENAI_API_KEY`). Les critères :

- H1 : sous un chemin dont un segment contient un mot sensible, sans égard à la casse,
  `Erreur.ligne()` et `Erreur.en_dict()` rendent « (masquée) » à la place de la valeur ;
- H2 : une chaîne qui commence par un préfixe de secret est masquée, quel que soit le chemin ;
- H3 : le masque descend dans un dictionnaire ou une liste ;
- H4 : une valeur ordinaire reste montrée telle quelle ;
- H5 : `empire config verifier` ne sort le faux secret ni en texte ni en JSON.

Aucune valeur à forme de secret n'est écrite ici : le faux secret se bâtit à l'exécution.
Un échec ne le recopie pas non plus : chaque message passe par `caviarde`, chaque
assertion porte sur un compte, jamais sur le texte qui fuit, et aucun test ne reçoit la
valeur en argument.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Any

import pytest

from empire_harnais.cli import main
from empire_harnais.config import Erreur

MASQUE = "(masquée)"
MOTS = (
    "key",
    "token",
    "secret",
    "password",
    "passwd",
    "credential",
    "jeton",
    "mot_de_passe",
)
PREFIXES = ("sk-", "ghp_", "github_pat_", "xox", "AKIA", "eyJ")

# Les deux motifs dont sont faites les valeurs à cacher : un texte et un nombre.
MOTIF = "q7Zx"
CHIFFRES = "7391"
CORPS = MOTIF * 10
NOMBRE = int(CHIFFRES * 3)
_MORCEAU = re.compile(f"(?:{MOTIF})+[{MOTIF}]*|(?:{CHIFFRES})+[{CHIFFRES}]*")

ATTENDU = "aucune clé de ce nom ici (clé inconnue)"
ORIGINE = "fichier utilisateur"
CLE_FUYANTE = "hermes.environnement.OPENAI_API_KEY"


# ---------------------------------------------------------------- les aides


def fuite(texte: str) -> bool:
    """Vrai si le texte laisse voir un morceau d'une valeur à cacher, même coupée à 80."""
    return MOTIF * 2 in texte or CHIFFRES * 2 in texte


def caviarde(texte: str) -> str:
    """Le texte sans la valeur à cacher, pour un message d'échec qui ne la recopie pas."""
    return _MORCEAU.sub("<la valeur, en clair>", texte)


def exiger(manques: list[str]) -> None:
    """Échoue en listant chaque manque ; l'assertion porte sur leur nombre, pas sur un texte."""
    __tracebackhide__ = True
    nombre = len(manques)
    assert nombre == 0, "\n".join(manques)


def manques_de_la_ligne(erreur: Erreur) -> list[str]:
    """Ce qui manque à `ligne()` : rien de la valeur, la marque, et un refus encore nommé."""
    ligne = erreur.ligne()
    nom = erreur.chemin or "(racine)"
    ou = f"ligne() sous {nom}"
    manques = []
    if fuite(ligne):
        manques.append(f"{ou} : la valeur sort en clair : {caviarde(ligne)}")
    if MASQUE not in ligne:
        manques.append(f"{ou} : pas de « {MASQUE} » : {caviarde(ligne)}")
    if not ligne.startswith(f"{nom} : ") or erreur.attendu not in ligne:
        manques.append(f"{ou} : le refus n'est plus nommé : {caviarde(ligne)}")
    return manques


def manques_du_dict(erreur: Erreur, *, remplacee: bool) -> list[str]:
    """Ce qui manque à `en_dict()` : rien de la valeur, la marque à sa place.

    `remplacee` : la valeur est simple, « valeur » doit valoir « (masquée) » tout entier.
    """
    d = erreur.en_dict()
    ou = f"en_dict() sous {erreur.chemin or '(racine)'}"
    entier = json.dumps(d, ensure_ascii=False)
    montree = json.dumps(d["valeur"], ensure_ascii=False)
    manques = []
    if fuite(entier):
        manques.append(f"{ou} : la valeur sort en clair : {caviarde(entier)}")
    if MASQUE not in montree:
        manques.append(f"{ou} : pas de « {MASQUE} » : {caviarde(montree)}")
    if remplacee and d["valeur"] != MASQUE:
        manques.append(f"{ou} : « valeur » ne vaut pas « {MASQUE} »")
    if (d["chemin"], d["attendu"]) != (erreur.chemin, erreur.attendu):
        manques.append(f"{ou} : le refus n'est plus nommé")
    return manques


def manques_des_sorties(
    sortie: str, erreur: str, chemins: tuple[str, ...]
) -> list[str]:
    """Ce qui manque aux deux sorties de la commande : rien de la valeur, chaque clé nommée."""
    manques = []
    if fuite(sortie):
        manques.append(f"la sortie laisse voir la valeur : {caviarde(sortie)}")
    if fuite(erreur):
        manques.append(f"la sortie d'erreur laisse voir la valeur : {caviarde(erreur)}")
    for chemin in chemins:
        if chemin not in sortie:
            manques.append(f"le refus ne nomme pas {chemin} : {caviarde(sortie)}")
    if MASQUE not in sortie:
        manques.append(f"pas de « {MASQUE} » dans la sortie : {caviarde(sortie)}")
    return manques


def manque_du_code(code: int) -> list[str]:
    """Un refus rend 1 : un autre code dit que la commande n'a pas jugé le fichier."""
    return [] if code == 1 else [f"code de sortie {code}, attendu 1"]


def fichier_au_secret(ecrire, secret: str):
    """Un fichier de réglages qui porte la clé mal placée de l'essai de A1."""
    return ecrire(
        "u.yaml", f'hermes:\n  environnement:\n    OPENAI_API_KEY: "{secret}"\n'
    )


def lancer_verifier(chemin, *options: str) -> subprocess.CompletedProcess:
    """`empire config verifier` dans un processus à part, comme l'appellera le pilote."""
    commande = [sys.executable, "-m", "empire_harnais.cli", "config", "verifier"]
    return subprocess.run(
        [*commande, str(chemin), *options],
        capture_output=True,
        text=True,
        cwd=chemin.parent,
        check=False,
    )


# ---------------------------------------------------------------- H1 : le chemin sensible


def formes(mot: str) -> tuple[str, ...]:
    """Le mot dans chaque casse, seul, puis pris dans un nom de clé plus long."""
    alterne = "".join(c.upper() if i % 2 else c for i, c in enumerate(mot))
    return (
        mot,
        mot.upper(),
        mot.capitalize(),
        alterne,
        f"api_{mot}_principal",
        f"OPENAI_{mot.upper()}S",
        f"Le{mot.capitalize()}",
    )


@pytest.mark.parametrize("mot", MOTS)
def test_h1_ligne_masque_la_valeur_sous_chaque_mot_et_chaque_casse(mot):
    """H1 : `ligne()` rend « (masquée) », jamais la valeur, pour chaque mot de la liste,
    en minuscules, en majuscules, en casse mêlée, seul ou pris dans un nom plus long."""
    manques = []
    for segment in formes(mot):
        erreur = Erreur(f"hermes.environnement.{segment}", CORPS, ATTENDU, ORIGINE)
        manques += manques_de_la_ligne(erreur)
    exiger(manques)


@pytest.mark.parametrize("mot", MOTS)
def test_h1_en_dict_masque_la_valeur_sous_chaque_mot_et_chaque_casse(mot):
    """H1 : `en_dict()` rend « (masquée) » sous « valeur », pour chaque mot et chaque casse."""
    manques = []
    for segment in formes(mot):
        erreur = Erreur(f"hermes.environnement.{segment}", CORPS, ATTENDU, ORIGINE)
        manques += manques_du_dict(erreur, remplacee=True)
    exiger(manques)


def test_h1_le_segment_sensible_ou_qu_il_soit_dans_le_chemin():
    """H1 : un seul segment sensible suffit, en tête, au milieu, en fin, ou porteur d'un
    indice de liste."""
    chemins = (
        "SECRET",
        "api_key.region",
        "hermes.token_store.chemin",
        CLE_FUYANTE,
        "generaux.chasseur.jetons[3]",
        "comptes[0].Credentials.nom",
    )
    manques = []
    for chemin in chemins:
        erreur = Erreur(chemin, CORPS, ATTENDU, ORIGINE)
        manques += manques_de_la_ligne(erreur)
        manques += manques_du_dict(erreur, remplacee=True)
    exiger(manques)


def test_h1_toute_valeur_est_masquee_pas_seulement_un_texte():
    """H1 : sous un chemin sensible, un nombre, une liste ou une table ne sortent pas plus
    qu'un texte."""
    valeurs = (
        (NOMBRE, True),
        ([CORPS, CORPS], False),
        ({"valeur": CORPS}, False),
        ({"a": [NOMBRE]}, False),
    )
    manques = []
    for valeur, simple in valeurs:
        erreur = Erreur(CLE_FUYANTE, valeur, ATTENDU, ORIGINE)
        manques += manques_de_la_ligne(erreur)
        manques += manques_du_dict(erreur, remplacee=simple)
    exiger(manques)


# ---------------------------------------------------------------- H2 : la valeur à préfixe

CHEMINS_ORDINAIRES = (
    "",
    "patron.boucle_max_tours",
    "commandes.hermes[0]",
    "hermes.terminal.backend",
)


def secrets_a_prefixe(prefixe: str) -> tuple[str, ...]:
    """Les faux secrets d'un préfixe : un long, un court, et pour `xox` ses suites usuelles."""
    suites = ("", "b-", "p-") if prefixe == "xox" else ("",)
    return tuple(
        prefixe + suite + corps for suite in suites for corps in (CORPS, MOTIF * 2)
    )


@pytest.mark.parametrize("prefixe", PREFIXES)
def test_h2_ligne_masque_une_chaine_a_prefixe_quel_que_soit_le_chemin(prefixe):
    """H2 : une chaîne qui commence par ce préfixe est masquée dans `ligne()`, à la racine
    comme sous un chemin sans aucun mot sensible."""
    manques = []
    for chemin in CHEMINS_ORDINAIRES:
        for secret in secrets_a_prefixe(prefixe):
            manques += manques_de_la_ligne(Erreur(chemin, secret, "texte", ORIGINE))
    exiger(manques)


@pytest.mark.parametrize("prefixe", PREFIXES)
def test_h2_en_dict_masque_une_chaine_a_prefixe_quel_que_soit_le_chemin(prefixe):
    """H2 : la même chaîne vaut « (masquée) » sous « valeur » dans `en_dict()`."""
    manques = []
    for chemin in CHEMINS_ORDINAIRES:
        for secret in secrets_a_prefixe(prefixe):
            erreur = Erreur(chemin, secret, "texte", ORIGINE)
            manques += manques_du_dict(erreur, remplacee=True)
    exiger(manques)


# ---------------------------------------------------------------- H3 : la valeur imbriquée

# Chaque valeur est montrée sous un chemin sans mot sensible : seul son contenu l'est.
# Le test reçoit le nom du cas, pas sa valeur : pytest recopie les arguments d'un échec.
CAS_IMBRIQUES: dict[str, Any] = {
    "table-cle-sensible": {"OPENAI_API_KEY": CORPS},
    "table-profonde": {"a": {"b": {"Mot_De_Passe": CORPS}}},
    "liste-de-tables": [{"nom": "x", "token": CORPS}],
    "liste-sous-cle-sensible": {"jetons": [CORPS, CORPS]},
    "table-sous-cle-sensible": {"credentials": {"nom": CORPS}},
    "nombre-sous-cle-sensible": {"password": NOMBRE},
    "liste-chaine-a-prefixe": ["ordinaire", "ghp_" + CORPS],
    "table-chaine-a-prefixe": {"note": "sk-" + CORPS},
    "liste-de-listes-chaine-a-prefixe": [["eyJ" + CORPS]],
    "profond-chaine-a-prefixe": {"a": [{"b": "AKIA" + CORPS}]},
    "melange": {
        "backend": "docker",
        "env": {"SECRET_TOKEN": CORPS},
        "v": ["xoxb-" + CORPS],
    },
}


@pytest.mark.parametrize("cas", tuple(CAS_IMBRIQUES))
def test_h3_ligne_masque_dans_une_table_ou_une_liste(cas):
    """H3 : une table ou une liste montrée par `ligne()` ne laisse voir ni la valeur d'une
    clé sensible, ni une chaîne à préfixe de secret, à quelque profondeur que ce soit."""
    erreur = Erreur("hermes.environnement", CAS_IMBRIQUES[cas], "table")
    exiger(manques_de_la_ligne(erreur))


@pytest.mark.parametrize("cas", tuple(CAS_IMBRIQUES))
def test_h3_en_dict_masque_dans_une_table_ou_une_liste(cas):
    """H3 : la même table ou la même liste, rendue par `en_dict()`."""
    erreur = Erreur("hermes.environnement", CAS_IMBRIQUES[cas], "table")
    exiger(manques_du_dict(erreur, remplacee=False))


def test_h3_par_la_commande_une_liste_et_une_table_refusees_en_bloc(capsys, ecrire):
    """H3 par la vraie commande : une faute de type montre la liste ou la table entière ;
    ni le texte ni le JSON ne laissent voir ce qu'elle porte."""
    chemin = ecrire(
        "u.yaml",
        "hermes:\n"
        "  environnement:\n"
        f'    - OPENAI_API_KEY: "{CORPS}"\n'
        "patron:\n"
        "  boucle_max_tours:\n"
        f'    note: "sk-{CORPS}"\n',
    )
    refuses = ("hermes.environnement", "patron.boucle_max_tours")
    manques = []
    for options in ((), ("--json",)):
        code = main(["config", "verifier", str(chemin), *options])
        sorties = capsys.readouterr()
        manques += manque_du_code(code)
        manques += manques_des_sorties(sorties.out, sorties.err, refuses)
    exiger(manques)


# ---------------------------------------------------------------- H4 : la valeur ordinaire

# (chemin, valeur, la valeur telle que la ligne la montre)
ORDINAIRES = (
    ("patron.boucle_max_tours", "trois", '"trois"'),
    ("patron.boucle_max_tours", 0, "0"),
    ("budget.avertissement", 1.5, "1.5"),
    ("garde.actif", None, "null"),
    ("garde.actif", True, "true"),
    ("chemins.empire", "~/empire/Bibliotheque", '"~/empire/Bibliotheque"'),
    ("commandes.hermes", [], "[]"),
    ("controle.intensite_initiale_general", "tres_renforce", '"tres_renforce"'),
    ("portes.cloture[1]", "P7", '"P7"'),
    ("monarque", "Élise", '"Élise"'),
    ("", ["a", "b"], '["a", "b"]'),
    (
        "hermes.terminal",
        {"backend": "docker", "docker_volumes": ["/a", "/b"]},
        '{"backend": "docker", "docker_volumes": ["/a", "/b"]}',
    ),
)


def test_h4_les_exemples_ordinaires_ne_portent_ni_mot_ni_prefixe():
    """H4, garde des exemples : aucun ne tombe sous H1, H2 ou H3."""
    for chemin, _, montree in ORDINAIRES:
        texte = f"{chemin} {montree}"
        assert not [mot for mot in MOTS if mot in texte.lower()], texte
        assert not [p for p in PREFIXES if p in texte], texte


def test_h4_ligne_montre_une_valeur_ordinaire_telle_quelle():
    """H4 : sans mot sensible ni préfixe de secret, `ligne()` montre la valeur comme avant."""
    for chemin, valeur, montree in ORDINAIRES:
        ligne = Erreur(chemin, valeur, ATTENDU, ORIGINE).ligne()
        nom = chemin or "(racine)"
        assert ligne == f"{nom} : {montree} ; attendu : {ATTENDU} ({ORIGINE})"


def test_h4_en_dict_garde_une_valeur_ordinaire_telle_quelle():
    """H4 : `en_dict()` rend la valeur ordinaire inchangée, du même type."""
    for chemin, valeur, _ in ORDINAIRES:
        rendue: Any = Erreur(chemin, valeur, ATTENDU, ORIGINE).en_dict()["valeur"]
        assert rendue == valeur and type(rendue) is type(valeur), chemin


def test_h4_la_commande_montre_encore_la_valeur_ordinaire(capsys, ecrire):
    """H4 par la vraie commande : dans un fichier qui porte aussi un faux secret, le refus
    ordinaire garde sa valeur, en texte comme en JSON."""
    chemin = ecrire(
        "u.yaml",
        "patron:\n"
        "  boucle_max_tours: trois\n"
        "hermes:\n"
        "  environnement:\n"
        f'    OPENAI_API_KEY: "sk-{CORPS}"\n',
    )
    assert main(["config", "verifier", str(chemin)]) == 1
    lignes = capsys.readouterr().out.splitlines()
    ordinaire = f'patron.boucle_max_tours : "trois" ; attendu : entier ({ORIGINE})'
    presente = ordinaire in lignes
    assert presente, ordinaire
    assert main(["config", "verifier", str(chemin), "--json"]) == 1
    erreurs = json.loads(capsys.readouterr().out)["erreurs"]
    ordinaires = [e["valeur"] for e in erreurs if e["chemin"] != CLE_FUYANTE]
    assert ordinaires == ["trois"]


# ---------------------------------------------------------------- H5 : la vraie commande

SECRETS_DE_LA_COMMANDE = (
    pytest.param("sk-", id="prefixe-sk"),
    pytest.param("", id="sans-prefixe"),
)


def manques_du_rapport(sortie: str) -> list[str]:
    """Ce qui manque au rapport JSON : un refus, et « (masquée) » sous la clé fuyante."""
    rapport = json.loads(sortie)
    valeurs = [e["valeur"] for e in rapport["erreurs"] if e["chemin"] == CLE_FUYANTE]
    manques = []
    if rapport["accepte"] is not False:
        manques.append("le rapport JSON n'est pas un refus")
    if valeurs != [MASQUE]:
        manques.append(f"le rapport JSON ne rend pas « {MASQUE} » sous {CLE_FUYANTE}")
    return manques


@pytest.mark.parametrize("prefixe", SECRETS_DE_LA_COMMANDE)
def test_h5_verifier_en_texte_ne_sort_pas_le_faux_secret(capsys, ecrire, prefixe):
    """H5 : `empire config verifier` sur `hermes.environnement.OPENAI_API_KEY` : ni la
    sortie ni la sortie d'erreur ne contiennent le faux secret ; le refus reste nommé."""
    chemin = fichier_au_secret(ecrire, prefixe + CORPS)
    code = main(["config", "verifier", str(chemin)])
    sorties = capsys.readouterr()
    manques = manque_du_code(code)
    manques += manques_des_sorties(sorties.out, sorties.err, (CLE_FUYANTE,))
    exiger(manques)


@pytest.mark.parametrize("prefixe", SECRETS_DE_LA_COMMANDE)
def test_h5_verifier_en_json_ne_sort_pas_le_faux_secret(capsys, ecrire, prefixe):
    """H5 : le même fichier avec `--json` : aucune des deux sorties ne contient le faux
    secret, et le rapport rend « (masquée) » sous la clé."""
    chemin = fichier_au_secret(ecrire, prefixe + CORPS)
    code = main(["config", "verifier", str(chemin), "--json"])
    sorties = capsys.readouterr()
    manques = manque_du_code(code)
    manques += manques_des_sorties(sorties.out, sorties.err, (CLE_FUYANTE,))
    manques += manques_du_rapport(sorties.out)
    exiger(manques)


def test_h5_vrai_processus_en_texte(ecrire):
    """H5 : la commande réelle, dans un processus à part, en texte."""
    resultat = lancer_verifier(fichier_au_secret(ecrire, "sk-" + CORPS))
    manques = manque_du_code(resultat.returncode)
    manques += manques_des_sorties(resultat.stdout, resultat.stderr, (CLE_FUYANTE,))
    exiger(manques)


def test_h5_vrai_processus_en_json(ecrire):
    """H5 : la commande réelle, dans un processus à part, avec `--json`."""
    resultat = lancer_verifier(fichier_au_secret(ecrire, "sk-" + CORPS), "--json")
    manques = manque_du_code(resultat.returncode)
    manques += manques_des_sorties(resultat.stdout, resultat.stderr, (CLE_FUYANTE,))
    manques += manques_du_rapport(resultat.stdout)
    exiger(manques)
