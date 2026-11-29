"""A3 · Second tour borné : les deux bloquants du Contrôleur neuf d'A3.

Source : `[source privée]` de la campagne, champ `bloquants`. Rien
au-delà de ces deux bloquants.

- A3-7 (comportement cassé). `paquet_recette` ne lit que les tableaux dont l'en-tête porte
  `ID`, `Exigence`, `Preuve attendue` et `Jalon`. La recette réelle range R39 à R96 sous un autre
  en-tête, `| N° | Preuve | Ce qui la prouve | Jalon | Statut |` (`[source privée]` et `:140`).
  La preuve du Contrôleur : `paquet_recette('<campagne>/[source privée]', ['R90'], {}, {})` rend
  « ligne R90 absente de la recette [source privée] », alors que R90 est à `[source privée]`.
  Le critère veut, pour chaque ligne, son identifiant, son exigence, sa preuve attendue et son
  jalon, recopiés cellule pour cellule, sans la colonne Statut ; il ne refuse qu'un identifiant
  absent.
- A3-4 (comportement cassé). `docs/controle.md` doit dire chaque limite de la section « Hors du
  bac et hors du paquet » des critères. Manquent : B2 et le modèle à poser à la fiche C3 ;
  l'étape 17 et le paquet d'A3-7 ; la part de J3 de R68 ; A5 et le plaidoyer contraire ; pour
  A6, le refus d'une clôture en revue sans verdict et celui d'un `kanban_request_review` sans
  relecteur nommé. La preuve du Contrôleur :
  `/usr/bin/grep -n -i -E 'B2|étape 17|J3|A5|plaidoyer|fiche C3' docs/controle.md`, code 1.

Aucun fichier de la campagne n'est lu ici : la recette est une fixture sous `tmp_path`, aux
quatre formes de tableau de la recette réelle (`[source privée]`, `:79`, `:140`, `:151`, cités,
pas lus). Seule pièce du harnais lue : `docs/controle.md`, qu'A3 écrit.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from .aides import RACINE

# ---------------------------------------------------------------- A3-7, la recette réelle

# Les lignes de recette de la fixture : (exigence, preuve attendue, jalon, statut), dans l'ordre
# des colonnes. Sous l'en-tête `N°`, l'exigence est la colonne `Preuve` et la preuve attendue la
# colonne `Ce qui la prouve`.
PREMIER_EN_TETE = {
    "R01": (
        "Une vraie Quête est jouée de bout en bout, chaque porte applicable tenue par du code",
        "la carte racine, ses cartes filles, et les lignes du flux d'événements",
        "J5",
        "en échec TEMOIN-STATUT-R01",
    ),
    "R02": (
        "Une carte qui n'a pas l'artefact de son étape est refusée à la clôture",
        "la trace de chaque refus, avec la liste de ce qui manquait",
        "J1",
        "au vert pour J1 (preuve : `verdicts.json`) TEMOIN-STATUT-R02",
    ),
}
SECOND_EN_TETE = {
    "R39": (
        "Le harnais est un dépôt séparé, réglé par `empire.yaml` ; changer une valeur change "
        "le comportement",
        "le dépôt, sa suite de tests verte, et deux essais à deux valeurs par clé",
        "J2, puis J3",
        "vérifié par le Contrôleur neuf (lancement wf_x) TEMOIN-STATUT-R39",
    ),
    "R68": (
        "Une routine tire l'échantillon de revue par script, « zone dangereuse à 100 % »",
        "la routine, l'historique d'intensité",
        "J2, puis J3",
        "en échec TEMOIN-STATUT-R68",
    ),
    "R90": (
        "Chaque jalon a été vérifié contre `[source privée]` par un sous-agent neuf",
        "le contenu exact transmis et le verdict, par jalon",
        "J1 à J5",
        "au vert pour J1, vérifié par le Contrôleur neuf TEMOIN-STATUT-R90",
    ),
}
TROISIEME_TABLEAU = {
    "R96": (
        "Le patron est fractal : chaque fin d'étape rend son gabarit",
        "pour chaque jalon, `[source privée]` avec ses douze sorties d'étape",
        "J2",
        "en échec TEMOIN-STATUT-R96",
    ),
}
LIGNES = {**PREMIER_EN_TETE, **SECOND_EN_TETE, **TROISIEME_TABLEAU}
TEMOINS_STATUT = [f"TEMOIN-STATUT-{ident}" for ident in LIGNES]
# Le tableau des amendements (`[source privée]`) porte des identifiants de la recette, sous un
# en-tête sans jalon : ce n'est pas une ligne de recette.
AMENDEMENT_R02 = "Un texte d'amendement proposé en J0 TEMOIN-AMENDEMENT-R02"


def _rangees(lignes: dict[str, tuple[str, str, str, str]]) -> list[str]:
    return [f"| {i} | {e} | {p} | {j} | {s} |" for i, (e, p, j, s) in lignes.items()]


@pytest.fixture
def recette_reelle(tmp_path: Path) -> Path:
    """Une recette synthétique aux formes de tableau de la recette réelle : l'en-tête `ID`
    (`[source privée]`), l'en-tête `N°` deux fois (`:79`, `:140`), puis les amendements (`:151`)."""
    lignes = [
        "# Registre de recette d'essai",
        "",
        "## Les preuves de fin",
        "",
        "| ID | Exigence | Preuve attendue | Jalon | Statut |",
        "| --- | --- | --- | --- | --- |",
        *_rangees(PREMIER_EN_TETE),
        "",
        "## Les lignes ajoutées le 28 octobre",
        "",
        "Tirées de la lecture exhaustive du dossier.",
        "",
        "| N° | Preuve | Ce qui la prouve | Jalon | Statut |",
        "| --- | --- | --- | --- | --- |",
        *_rangees(SECOND_EN_TETE),
        "",
        "## Les lignes ajoutées au début de J2",
        "",
        "| N° | Preuve | Ce qui la prouve | Jalon | Statut |",
        "| --- | --- | --- | --- | --- |",
        *_rangees(TROISIEME_TABLEAU),
        "",
        "## Les amendements",
        "",
        "| N° | Texte proposé | Question |",
        "| --- | --- | --- |",
        f"| R02 | {AMENDEMENT_R02} | Q31 |",
        "",
    ]
    chemin = tmp_path / "recette.md"
    chemin.write_text("\n".join(lignes), encoding="utf-8")
    return chemin


def _recopiee(ligne: dict, ident: str) -> None:
    exigence, preuve, jalon, _ = LIGNES[ident]
    assert ligne["id"] == ident
    assert ligne["exigence"].encode() == exigence.encode(), ident
    assert ligne["preuve_attendue"].encode() == preuve.encode(), ident
    assert ligne["jalon"].encode() == jalon.encode(), ident


def test_a3_7_borne_r90_sous_l_en_tete_numero_est_lue(controle, recette_reelle):
    """A3-7, bloquant : la preuve du Contrôleur, `paquet_recette(<recette>, ['R90'], {}, {})`.
    R90 est rangée sous l'en-tête `| N° | Preuve | Ce qui la prouve | Jalon | Statut |` : elle
    est présente, donc lue, et non refusée comme absente."""
    paquet = controle.paquet_recette(recette_reelle, ["R90"], {}, {})
    assert len(paquet["lignes"]) == 1
    _recopiee(paquet["lignes"][0], "R90")


def test_a3_7_borne_chaque_tableau_de_la_recette_est_lu(controle, recette_reelle):
    """A3-7, bloquant : les lignes des deux en-têtes de la recette réelle (R01 et R02 sous `ID`,
    R39, R68, R90 et R96 sous `N°`) entrent au paquet, dans l'ordre donné, identifiant,
    exigence, preuve attendue et jalon recopiés cellule pour cellule. L'amendement de R02 n'est
    pas une ligne de recette : il ne remplace ni ne double la ligne R02."""
    ordre = ["R39", "R02", "R96", "R68", "R01", "R90"]
    paquet = controle.paquet_recette(recette_reelle, ordre, {}, {})
    assert [x["id"] for x in paquet["lignes"]] == ordre
    for ligne in paquet["lignes"]:
        _recopiee(ligne, ligne["id"])
    assert "TEMOIN-AMENDEMENT-R02" not in json.dumps(paquet, ensure_ascii=False)


def test_a3_7_borne_la_colonne_statut_du_second_en_tete_n_y_entre_pas(
    controle, reglages, recette_reelle, tmp_path
):
    """A3-7, bloquant : sous l'en-tête `N°` aussi, la colonne Statut n'entre ni au paquet ni aux
    octets consignés (elle porte les verdicts rendus, par exemple « vérifié par le Contrôleur
    neuf », `[source privée]`)."""
    paquet = controle.paquet_recette(recette_reelle, list(LIGNES), {}, {})
    texte = json.dumps(paquet, ensure_ascii=False)
    dossier = tmp_path / "consignes"
    dossier.mkdir()
    chemin, _ = controle.consigner(paquet, dossier, reglages)
    octets = Path(chemin).read_bytes()
    assert json.loads(octets) == paquet
    for temoin in TEMOINS_STATUT:
        assert temoin not in texte and temoin.encode() not in octets, temoin
    assert "vérifié par le Contrôleur neuf" not in texte


# ---------------------------------------------------------------- A3-4, les limites de la doc

DOC = RACINE / "docs" / "controle.md"

# Chaque limite manquante, et les marques qu'un même alinéa de la doc doit porter pour la dire.
# Les identifiants se cherchent à la casse près, les mots sans la casse.
LIMITES_MANQUANTES = {
    "B2, le modèle en service posé à la fiche C3": (
        r"\bB2\b",
        r"(?i)mod[eè]le",
        r"\bC3\b",
    ),
    "étape 17, la recette de J2 jugée avec le paquet d'A3-7": (
        r"(?i)[ée]tape\s+17\b",
        r"(?i)recette",
    ),
    "la part de J3 de R68": (r"\bR68\b", r"\bJ3\b"),
    "A5, le plaidoyer contraire du module personnel": (r"\bA5\b", r"(?i)plaidoyer"),
    "A6, le refus d'une clôture en revue sans verdict": (
        r"\bA6\b",
        r"(?i)cl[ôo]",
        r"(?i)verdict",
    ),
    "A6, le refus d'un kanban_request_review sans relecteur nommé": (
        r"\bA6\b",
        r"(?i)request[_-]review",
        r"(?i)relecteur|reviewer",
    ),
}


def _alineas(texte: str) -> list[str]:
    """Les alinéas de la doc : un paragraphe, ou un élément de liste, lignes jointes. Un titre
    ou une ligne vide clôt l'alinéa ; une ligne qui commence par « - » ou « * » en ouvre un."""
    alineas: list[str] = []
    courant: list[str] = []
    for ligne in texte.splitlines():
        nue = ligne.strip()
        fin = not nue or nue.startswith("#")
        if fin or re.match(r"[-*] ", nue):
            if courant:
                alineas.append(re.sub(r"\s+", " ", " ".join(courant)))
            courant = []
        if not fin:
            courant.append(nue)
    if courant:
        alineas.append(re.sub(r"\s+", " ", " ".join(courant)))
    return alineas


@pytest.mark.parametrize("limite", list(LIMITES_MANQUANTES))
def test_a3_4_borne_la_doc_dit_la_limite(limite):
    """A3-4, bloquant : `docs/controle.md` dit chaque limite de la section « Hors du bac et hors
    du paquet » des critères. Un alinéa de la doc porte toutes les marques de la limite."""
    marques = LIMITES_MANQUANTES[limite]
    alineas = _alineas(DOC.read_text(encoding="utf-8"))
    assert any(all(re.search(m, a) for m in marques) for a in alineas), (
        f"docs/controle.md ne dit pas la limite « {limite} » : aucun alinéa ne porte "
        f"ensemble {', '.join(marques)}"
    )
