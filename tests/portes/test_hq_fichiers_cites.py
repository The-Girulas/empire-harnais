"""HQ · Les fichiers cités joints à la clôture (complément du 14/11) : le test d'acceptation A10.

Spécification : `[source privée]` de la campagne, section « Le complément du 14/11 ». Les
mêmes mots :

- HQ-11. Un fichier cité est un chemin que `controle-etape` lit d'après la sortie : un chemin de
  `sources` (ou d'un champ de type `sources`), un champ de type `chemin`, `carte_brouillard`,
  `generateurs[].sortie`, `passes[].sortie`. La porte de clôture refuse `kanban_complete` et
  `kanban_request_review` d'une carte du patron quand un fichier cité est sous l'espace de
  travail jetable géré de la carte sans figurer dans `artifacts`, ou quand deux fichiers à
  joindre (la sortie et ses fichiers cités sous cet espace) portent le même nom, car Hermes les
  copie à plat. Le refus nomme `artifacts` et le chemin. Pour un espace `dir` ou `worktree`,
  rien ne change.
- A10 (HQ-11) : porte, carte du patron à l'étape 6 au palier D2 sous un réglage qui exige deux
  générateurs, espace jetable géré. Les sorties des générateurs sont sous l'espace et ne sont pas
  dans `artifacts` : refus qui nomme `artifacts` et le chemin. Toutes sont jointes : acceptée.
  Une source citée par chemin sous l'espace et non jointe : refus. Deux fichiers à joindre de
  même nom : refus. Un espace `dir` : comportement de `6b243e3`.

La carte, son espace et la clôture se montent comme A1 (`tests/portes/test_hq_sortie_jointe.py`) :
le Tableau d'essai de `tests/portes/conftest.py`, l'espace écrit dans `tasks` comme Hermes
l'écrit. La fiche est celle d'A6 (`tests/patron/test_hq_fiche_generateurs.py`, `ecrire_fiche`) :
deux générateurs, cinq passes, une sortie de passe citée par un chemin absolu, les autres
relativement au dossier de la fiche. Elle est écrite dans l'espace de la carte et nommée par la
forme unique de clôture (HQ-5) : `metadata.patron.sortie` et `artifacts` au même chemin. Les
réglages de la porte reçoivent les sections `patron`, `decision` et `modeles` de l'exemple
`empire.yaml` (`tests/cartes/aides.py`, `reglages_exemple`) : D2 y exige deux générateurs de deux
familles. Hermes copie chaque fichier joint à plat, sous son seul nom, dans les pièces jointes de
la carte (`_persist_scratch_completion_artifacts`, `hermes_cli/kanban_db.py:2917-2995` ;
`_unique_attachment_path`, :3035-3044, Hermes installé).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from cartes.aides import reglages_exemple
from patron.test_hq_fiche_generateurs import ecrire_fiche, reecrire

from .test_hq_sortie_jointe import OUTILS, carte_avec_espace, entete

# Le socle vert de la fin (L2, R79) : ces essais d'avant L2 closent des cartes de niveau
# operation ; la porte du socle reste active, leur montage lui donne un rapport vert.
pytestmark = pytest.mark.usefixtures("socle_vert")

TID = "t_hq6"


def regler_d2(espace) -> None:
    """Les sections `patron`, `decision` et `modeles` de l'exemple dans les réglages de la porte :
    `decision.options_min.D2.generateurs` vaut 2."""
    exemple = reglages_exemple(espace.racine / "exemple")
    assert exemple["decision"]["options_min"]["D2"]["generateurs"] == 2
    for cle in ("patron", "decision", "modeles"):
        espace.reglages[cle] = exemple[cle]


def carte_d2(espace, genre: str = "scratch") -> Path:
    """La carte du patron à l'étape 6, niveau operation, son espace du genre donné ; rend le
    dossier de l'espace."""
    regler_d2(espace)
    return carte_avec_espace(espace, TID, genre, entete(etape=6, niveau="operation"))


def absolu(chemin_fiche: Path, valeur: str) -> Path:
    p = Path(valeur)
    return p if p.is_absolute() else chemin_fiche.parent / p


def sorties(chemin_fiche: Path, donnees: dict, cle: str) -> list[Path]:
    """Les fichiers cités par `generateurs[].sortie` ou `passes[].sortie`, en chemins absolus."""
    return [absolu(chemin_fiche, e["sortie"]) for e in donnees[cle]]


def clore(
    espace, fiche: Path, joints: list[Path], outil="kanban_complete", voie="argument"
):
    """La clôture à la forme unique : `metadata.patron.sortie` vise la fiche ; `artifacts` (par
    l'argument ou par `metadata.artifacts`) porte la fiche et `joints`, en chemins absolus."""
    artefacts = [str(fiche), *(str(j) for j in joints)]
    metadata: dict = {"patron": {"etape": 6, "sortie": str(fiche)}}
    args: dict = {"task_id": TID, "summary": "la fiche de décision D2"}
    if voie == "argument":
        args["artifacts"] = artefacts
    else:
        metadata["artifacts"] = artefacts
    args["metadata"] = metadata
    return espace.appeler(outil, args)


def nomme(message: str, chemin: Path, cite: str | None = None) -> bool:
    """Le message nomme le chemin : absolu, résolu, ou tel que la fiche le cite."""
    formes = [str(chemin), os.path.realpath(chemin)] + ([cite] if cite else [])
    return any(f in message for f in formes)


def refuse(verdict) -> str:
    assert verdict is not None and verdict["action"] == "block", verdict
    return verdict["message"]


# ---------------------------------------------------------------- les sorties des générateurs


@pytest.mark.parametrize("cle", ["generateurs", "passes"])
@pytest.mark.parametrize("outil", OUTILS)
def test_a10_sorties_des_generateurs_non_jointes_refusees(espace, outil, cle):
    """A10 : la fiche D2 jointe ; les sorties des générateurs (`generateurs[].sortie`), ou celles
    de leurs passes (`passes[].sortie`), sous l'espace jetable géré et hors d'`artifacts`, le
    reste joint. La porte refuse, et le refus nomme `artifacts` et chaque fichier non joint."""
    dossier = carte_d2(espace)
    fiche, donnees = ecrire_fiche(dossier)
    non_joints = sorties(fiche, donnees, cle)
    autre = "passes" if cle == "generateurs" else "generateurs"
    assert all(p.is_file() and p.is_relative_to(dossier) for p in non_joints)

    message = refuse(clore(espace, fiche, sorties(fiche, donnees, autre), outil))
    assert "artifacts" in message, message
    for p, e in zip(non_joints, donnees[cle]):
        assert nomme(message, p, e["sortie"]), (str(p), message)


@pytest.mark.parametrize("voie", ["argument", "metadata"])
@pytest.mark.parametrize("outil", OUTILS)
def test_a10_tous_les_fichiers_cites_joints_acceptee(espace, outil, voie):
    """A10 : la fiche, les sorties des générateurs et celles des passes, toutes sous l'espace et
    toutes dans `artifacts` (par l'argument ou par `metadata.artifacts`) : acceptée."""
    dossier = carte_d2(espace)
    fiche, donnees = ecrire_fiche(dossier)
    joints = sorties(fiche, donnees, "generateurs") + sorties(fiche, donnees, "passes")
    assert len({p.name for p in [fiche, *joints]}) == len(joints) + 1
    assert clore(espace, fiche, joints, outil, voie) is None


# ---------------------------------------------------------------- une source citée par chemin


def fiche_a_source(espace, dossier: Path, forme: str) -> tuple[Path, Path, str]:
    """La fiche D2 dans l'espace ; les sorties des générateurs et des passes dans un dossier
    durable hors de l'espace, citées par chemin absolu (Hermes ne les efface pas) ; une source
    écrite sous l'espace, citée dans `sources` relativement au dossier de la fiche ou par son
    chemin absolu. Rend (fiche, source, la source telle que citée)."""
    durable = espace.racine / "durable"
    _, donnees = ecrire_fiche(durable)
    for cle in ("generateurs", "passes"):
        for e in donnees[cle]:
            e["sortie"] = str(absolu(durable / "fiche.yaml", e["sortie"]))
    source = dossier / "notes" / "releve.md"
    source.parent.mkdir(parents=True)
    source.write_text("# Le relevé\n\nLes faits de la demande.\n", encoding="utf-8")
    cite = "notes/releve.md" if forme == "relative" else str(source)
    donnees["sources"] = ["carte de la demande", cite]
    return reecrire(dossier / "fiche.yaml", donnees), source, cite


SOURCES = pytest.mark.parametrize("forme", ["relative", "absolue"])


@SOURCES
@pytest.mark.parametrize("outil", OUTILS)
def test_a10_une_source_citee_sous_l_espace_non_jointe_refusee(espace, outil, forme):
    """A10 : une source citée par chemin, sous l'espace jetable géré, hors d'`artifacts` ; la
    fiche jointe. La porte refuse, et le refus nomme `artifacts` et la source."""
    dossier = carte_d2(espace)
    fiche, source, cite = fiche_a_source(espace, dossier, forme)
    message = refuse(clore(espace, fiche, [], outil))
    assert "artifacts" in message, message
    assert nomme(message, source, cite), message


@SOURCES
def test_a10_la_source_jointe_est_acceptee(espace, forme):
    """A10, contrôle : la même source jointe : acceptée. Les sorties des générateurs, hors de
    l'espace, n'ont pas à être jointes."""
    dossier = carte_d2(espace)
    fiche, source, _ = fiche_a_source(espace, dossier, forme)
    assert clore(espace, fiche, [source]) is None


# ---------------------------------------------------------------- deux fichiers de même nom


def meme_nom(dossier: Path, fiche: Path, donnees: dict, cas: str) -> list[Path]:
    """Déplace des sorties de générateur pour que deux fichiers à joindre portent le même nom ;
    rend ces deux fichiers. « deux-generateurs » : `generateurs/a/sortie.md` et
    `generateurs/b/sortie.md`. « sortie-et-cite » : la sortie du premier générateur devient
    `generateurs/fiche.yaml`, du nom de la fiche."""
    if cas == "deux-generateurs":
        cibles = ["generateurs/a/sortie.md", "generateurs/b/sortie.md"]
    else:
        cibles = ["generateurs/fiche.yaml"]
    doublons = [fiche] if cas == "sortie-et-cite" else []
    for e, cible in zip(donnees["generateurs"], cibles):
        neuf = dossier / cible
        neuf.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(dossier / e["sortie"], neuf)
        e["sortie"] = cible
        doublons.append(neuf)
    reecrire(fiche, donnees)
    assert len(doublons) == 2 and doublons[0].name == doublons[1].name
    return doublons


MEMES_NOMS = pytest.mark.parametrize("cas", ["deux-generateurs", "sortie-et-cite"])


@MEMES_NOMS
@pytest.mark.parametrize("outil", OUTILS)
def test_a10_deux_fichiers_a_joindre_de_meme_nom_refuses(espace, outil, cas):
    """A10 : tous les fichiers cités joints, mais deux fichiers à joindre sous l'espace portent
    le même nom, que Hermes copierait à plat. La porte refuse, et le refus nomme `artifacts` et
    le chemin de l'un d'eux au moins."""
    dossier = carte_d2(espace)
    fiche, donnees = ecrire_fiche(dossier)
    doublons = meme_nom(dossier, fiche, donnees, cas)
    joints = sorties(fiche, donnees, "generateurs") + sorties(fiche, donnees, "passes")
    message = refuse(clore(espace, fiche, joints, outil))
    assert "artifacts" in message, message
    assert any(nomme(message, p) for p in doublons), message


# ---------------------------------------------------------------- un espace d'un autre genre


@pytest.mark.parametrize("genre", ["dir", "worktree"])
def test_a10_un_espace_d_un_autre_genre_garde_le_comportement_de_6b243e3(espace, genre):
    """A10 : un espace `dir` (et `worktree`, que HQ-11 nomme aussi) : comportement de `6b243e3`.
    La fiche et ses fichiers cités dans l'espace, rien de joint : acceptée. Deux fichiers cités de
    même nom, tous joints : acceptée."""
    dossier = carte_d2(espace, genre)
    fiche, donnees = ecrire_fiche(dossier)
    metadata = {"patron": {"etape": 6, "sortie": str(fiche)}}
    args = {"task_id": TID, "summary": "la fiche de décision D2", "metadata": metadata}
    assert espace.appeler("kanban_complete", args) is None

    meme_nom(dossier, fiche, donnees, "deux-generateurs")
    joints = sorties(fiche, donnees, "generateurs") + sorties(fiche, donnees, "passes")
    assert clore(espace, fiche, joints) is None
