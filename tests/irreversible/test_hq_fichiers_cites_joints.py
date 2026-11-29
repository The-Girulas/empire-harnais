"""HQ · Les fichiers cités lus dans leur copie jointe après la clôture (complément du 14/11) : les
tests d'acceptation A11 et A12.

Spécification : `[source privée]` de la campagne, section « Le complément du 14/11 ». Les
mêmes mots :

- HQ-12. Après la clôture, chaque fichier cité qui manque à son chemin se lit dans sa copie
  jointe, de la même façon que la sortie : la seule entrée de `metadata.artifacts` qui porte son
  nom, ou le nom `<nom>_<n><suffixe>` que Hermes lui donne. Pour une clôture que la porte
  accepte, l'observateur, le branchement et le tableau des routines rendent alors zéro manque.
  Une empreinte (`generateurs[].empreinte`, `passes[].empreinte`) se vérifie sur la copie. Un
  fichier cité manquant sans copie jointe reste un manque : la clôture est reprise (HQ-4).
- A11 (HQ-12) : l'état d'après la clôture, simulé comme A5 (espace effacé, copies sous les pièces
  jointes, `metadata.artifacts` réécrit). La fiche D2 et les sorties des générateurs sont
  jointes, l'une renommée en `<nom>_1<suffixe>` : l'observateur rend « conforme », sans manque.
  Une source jointe : « conforme ». La sortie d'un générateur non jointe : reprise, et le manque
  nomme le fichier.
- A12 (HQ-12) : une copie jointe dont le contenu diffère de l'empreinte déclarée : refus par
  l'empreinte.

L'état d'après la clôture est écrit comme Hermes v0.22.5 l'écrit, comme A5
(`tests/irreversible/test_hq_copie_jointe.py`). Chaque fichier déclaré dans `artifacts` et situé
sous l'espace `scratch` géré de la carte (`<kanban_home>/kanban/workspaces/<carte>`) est copié à
plat dans `<kanban_home>/kanban/attachments/<carte>/`, sous son seul nom, ou sous
`<nom>_<n><suffixe>` quand ce nom y est déjà pris (`_persist_scratch_completion_artifacts`,
`hermes_cli/kanban_db.py:2917-2995` ; `_unique_attachment_path`, :3035-3044) ; un fichier hors de
l'espace reste à son chemin. `metadata["artifacts"]` est réécrit avec les copies,
`metadata.patron.sortie` ne l'est pas. Puis l'espace est effacé (`_cleanup_workspace`,
`hermes_cli/kanban_db_workspace.py:362-408`). Le nom est déjà pris quand une revue antérieure a
copié une pièce du même nom (`request_review`, :3363-3369) : cette copie antérieure n'est pas dans
`metadata["artifacts"]` de la clôture.

La fiche est celle d'A6 (`tests/patron/test_hq_fiche_generateurs.py`, `ecrire_fiche`) : deux
générateurs, cinq passes, la sortie de la passe 1 de `generateur-2` citée par un chemin absolu,
les autres relativement au dossier de la fiche. Le jugement est celui de l'observateur
(`observateur.cloture.juger`, que `traiter_cloture` appelle) : sur une clôture d'agent d'une
carte du patron, aucun manque donne l'action « conforme », un manque donne la reprise
(`observateur/traitement.py`, `traiter_cloture`). Les réglages portent les sections `patron`,
`decision` et `modeles` de l'exemple `empire.yaml` (`tests/cartes/aides.py`) : D2 y exige deux
générateurs.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from cartes.aides import reglages_exemple
from empire_harnais import config
from empire_harnais.observateur import kanban as K
from empire_harnais.observateur.cloture import Jugement, juger
from patron.test_hq_fiche_generateurs import (
    G2,
    REFUS,
    RIEN_DE_NEUF,
    ecrire_fiche,
    reecrire,
)

from .conftest import ecrire_empire

TID = "t_hq6"
ENTETE_6 = "---\npatron:\n  etape: 6\n  niveau: operation\n---\n\nChoisir le rythme.\n"


def reglages_d2(racine: Path) -> dict:
    """Les réglages d'essai de l'irréversible, avec les sections `patron`, `decision` et
    `modeles` de l'exemple : `decision.options_min.D2.generateurs` vaut 2."""
    exemple = reglages_exemple(racine / "exemple")
    plus = {cle: exemple[cle] for cle in ("patron", "decision", "modeles")}
    reglages = config.charger(ecrire_empire(racine, plus))
    assert reglages["decision"]["options_min"]["D2"]["generateurs"] == 2
    return reglages


def espace_de(racine: Path) -> Path:
    """L'espace `scratch` géré de la carte, sous la racine kanban du board `default`."""
    return racine / "hermes" / "kanban" / "workspaces" / TID


def absolu(fiche: Path, valeur: str) -> Path:
    p = Path(valeur)
    return p if p.is_absolute() else fiche.parent / p


def sorties(fiche: Path, donnees: dict) -> list[Path]:
    """Les fichiers cités par `generateurs[].sortie` puis `passes[].sortie`, absolus."""
    return [
        absolu(fiche, e["sortie"])
        for cle in ("generateurs", "passes")
        for e in donnees[cle]
    ]


def clore_comme_hermes(
    racine: Path,
    fiche: Path,
    joints: list[Path],
    anciennes: dict[str, str] | None = None,
) -> dict:
    """L'état d'après la clôture de la carte, sa fiche et `joints` déclarés dans `artifacts` :
    copies à plat sous les pièces jointes, `metadata.artifacts` réécrit, espace effacé. Rend les
    métadonnées du run clos. `anciennes` : les copies d'une revue antérieure, par nom, déjà
    parmi les pièces jointes et absentes de `metadata.artifacts`."""
    espace = espace_de(racine)
    pieces = racine / "hermes" / "kanban" / "attachments" / TID
    pieces.mkdir(parents=True, exist_ok=True)
    for nom, texte in (anciennes or {}).items():
        (pieces / nom).write_text(texte, encoding="utf-8")
    copies: list[str] = []
    for source in [fiche, *joints]:
        if not source.resolve().is_relative_to(espace.resolve()):
            copies.append(str(source))
            continue
        cible, n = pieces / source.name, 1
        while cible.exists():
            cible = pieces / f"{source.stem}_{n}{source.suffix}"
            n += 1
        shutil.copyfile(source, cible)
        copies.append(str(cible.resolve()))
    shutil.rmtree(espace)
    return {
        "patron": {"etape": 6, "sortie": str(fiche)},
        "artifacts": copies,
        "worker_session_id": f"seance-{TID}",
    }


def jugement(racine: Path, meta: dict) -> Jugement:
    """Le jugement de l'observateur sur la clôture d'un worker (l'outil `kanban_complete`)."""
    carte = K.Carte(
        id=TID, titre="Choisir", corps=ENTETE_6, assigne="default", statut="done"
    )
    run = K.Run(id=4, carte=TID, profil="default", outcome="completed", fin=1,
                metadata=meta, pris=True)  # fmt: skip
    j = juger(carte, run, {}, reglages_d2(racine))
    assert (j.patron, j.etape, j.agent) == (True, 6, True), j
    return j


def copie(meta: dict, nom: str) -> Path:
    """La copie jointe dont le nom est donné, parmi `metadata.artifacts`."""
    (trouvee,) = [Path(a) for a in meta["artifacts"] if Path(a).name == nom]
    return trouvee


# ---------------------------------------------------------------- A11 (HQ-12)


# (le fichier cité dont une revue antérieure a déjà copié le nom, son texte antérieur)
RENOMMEES = {
    "generateur": ("generateur-1.md", REFUS),
    "passe-absolue": ("g2-passe-1.md", RIEN_DE_NEUF),
    "fiche": ("fiche.yaml", "etape: 6\nniveau: operation\n"),
}


@pytest.mark.parametrize("renommee", list(RENOMMEES))
def test_a11_la_fiche_et_les_sorties_jointes_sont_conformes(racine, renommee):
    """A11 : la fiche D2, les sorties des générateurs et celles des passes, toutes sous l'espace
    et jointes ; une copie renommée en `<nom>_1<suffixe>`, car une revue antérieure a déjà copié
    une pièce de ce nom, d'un autre texte (la lire donnerait un manque) : la sortie d'un
    générateur citée relativement, la sortie de passe citée par chemin absolu, ou la fiche.
    L'observateur rend « conforme » : aucun manque."""
    fiche, donnees = ecrire_fiche(espace_de(racine))
    nom, ancien = RENOMMEES[renommee]
    meta = clore_comme_hermes(racine, fiche, sorties(fiche, donnees), {nom: ancien})
    p = Path(nom)
    assert copie(meta, f"{p.stem}_1{p.suffix}").read_text(encoding="utf-8") != ancien
    assert not espace_de(racine).exists()

    assert jugement(racine, meta).manques == ()


@pytest.mark.parametrize("forme", ["relative", "absolue"])
def test_a11_une_source_jointe_est_conforme(racine, forme):
    """A11 : une source citée par chemin dans `sources` (relativement au dossier de la fiche ou
    par son chemin absolu), sous l'espace, jointe avec la fiche. Les sorties des générateurs et
    des passes sont hors de l'espace, dans un dossier durable, citées par chemin absolu : Hermes
    ne les touche pas. L'observateur rend « conforme » : aucun manque."""
    durable = racine / "durable"
    _, donnees = ecrire_fiche(durable)
    for cle in ("generateurs", "passes"):
        for e in donnees[cle]:
            e["sortie"] = str(absolu(durable / "fiche.yaml", e["sortie"]))
    espace = espace_de(racine)
    source = espace / "notes" / "releve.md"
    source.parent.mkdir(parents=True)
    source.write_text("# Le relevé\n\nLes faits de la demande.\n", encoding="utf-8")
    donnees["sources"] = [
        "carte de la demande",
        "notes/releve.md" if forme == "relative" else str(source),
    ]
    fiche = reecrire(espace / "fiche.yaml", donnees)
    meta = clore_comme_hermes(racine, fiche, [source])
    assert copie(meta, "releve.md").is_file() and not source.exists()

    assert jugement(racine, meta).manques == ()


def test_a11_la_sortie_d_un_generateur_non_jointe_est_reprise(racine):
    """A11 : la sortie de `generateur-2` n'est pas jointe ; la fiche et tous les autres fichiers
    cités le sont. L'espace effacé, elle n'a ni fichier ni copie : l'observateur relève un manque
    (la reprise), qui nomme ce fichier. Les fichiers joints se lisent dans leur copie : aucun autre
    manque."""
    fiche, donnees = ecrire_fiche(espace_de(racine))
    non_jointe = absolu(fiche, donnees["generateurs"][1]["sortie"])
    assert non_jointe.name == f"{G2}.md"
    joints = [p for p in sorties(fiche, donnees) if p != non_jointe]
    meta = clore_comme_hermes(racine, fiche, joints)

    manques = jugement(racine, meta).manques
    assert manques, "aucun manque : la clôture ne serait pas reprise"
    assert any(non_jointe.name in m for m in manques), manques
    assert all(G2 in m for m in manques), manques


# ---------------------------------------------------------------- A12 (HQ-12)


# (le fichier cité dont la copie est altérée, les mots qui nomment son fautif)
ALTEREES = {
    "generateur": ("generateur-1.md", ("generateur-1",)),
    "passe-absolue": ("g2-passe-1.md", ("g2-passe-1", "passes[1]")),
}


@pytest.mark.parametrize("alteree", list(ALTEREES))
def test_a12_une_copie_jointe_d_une_autre_empreinte_est_refusee(racine, alteree):
    """A12 : tous les fichiers cités joints ; la copie jointe de l'un d'eux (la sortie d'un
    générateur, citée relativement, ou celle d'une passe, citée par chemin absolu) ne porte plus
    l'empreinte que la fiche déclare. L'observateur refuse par l'empreinte : une ligne nomme le
    fautif et dit « empreinte » ; aucune ne le dit absent."""
    fiche, donnees = ecrire_fiche(espace_de(racine))
    meta = clore_comme_hermes(racine, fiche, sorties(fiche, donnees))
    nom, fautif = ALTEREES[alteree]
    alteree_ = copie(meta, nom)
    alteree_.write_text(REFUS, encoding="utf-8")

    manques = jugement(racine, meta).manques
    du_fautif = [m for m in manques if any(f in m for f in fautif)]
    assert any("empreinte" in m.lower() for m in du_fautif), manques
    assert not any("absent" in m.lower() for m in du_fautif), manques
