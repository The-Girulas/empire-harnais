"""Les pages du skill `patron` : SKILL.md et ses références, tirées des contrats et des défauts."""

from __future__ import annotations

from typing import Any

from . import contrats
from .rendu import conditions, entete, lignes_champs, regle, slug, tableau

DESCRIPTION = "Le patron : 12 étapes, 10 portes, contrats et gabarits."


def nom_fichier(etape: dict) -> str:
    return f"etape-{etape['numero']:02d}-{slug(etape['nom'])}"


def _qui(porte: dict, roles: dict) -> str:
    noms = []
    for gd in porte["gardiens"]:
        nom = roles[gd["role"]]["nom"]
        noms.append(f"{nom}, {gd['quand']}" if gd.get("quand") else nom)
    return " ; ".join(noms)


def _porte_de(etape: dict) -> dict | None:
    return contrats.porte(etape["porte"]) if etape["porte"] else None


def _liste(valeur: Any) -> str:
    if valeur == "all":
        return "toutes"
    return ", ".join(str(v) for v in valeur) if valeur else "aucune"


def _seuil(seuil: Any) -> str:
    return " ou ".join(seuil) if isinstance(seuil, list) else str(seuil)


def skill_md(defauts: dict) -> str:
    c = contrats.charger()
    meta = {
        "name": "patron",
        "description": DESCRIPTION,
        "version": c["version"],
        "tags": ["methode", "patron", "portes", "controle"],
        "category": "empire",
    }
    morceaux = [entete(meta)] + _introduction(c) + _tableau_patron(c)
    morceaux += _procedure() + _niveaux_courts(c, defauts) + _portes_courtes(c, defauts)
    morceaux += _lectures_a_la_demande()
    morceaux += ["## Les cinq activités continues", ""]
    morceaux += [f"- **{a['nom']}.** {a['texte']}" for a in c["activites_continues"]]
    morceaux += [""] + _pieges(defauts) + _verification()
    return "\n".join(morceaux) + "\n"


def _introduction(c: dict) -> list[str]:
    return [
        "# Le patron",
        "",
        "Un seul patron pour tout travail : 12 étapes en 5 mouvements, 10 portes, 5 activités "
        "qui courent tout du long. Une étape change de contenu selon le domaine, jamais de nature. "
        "La fiche d'arme d'un général l'adapte sans le modifier.",
        "",
        f"Ce skill est généré depuis `contrats.yaml` (version {c['version']}) par "
        "`empire patron generer-skill`. Il est identique sur tous les profils. On ne le retouche "
        "pas à la main : on change `contrats.yaml`, puis on régénère.",
        "",
        "## Quand l'utiliser",
        "",
        "- Avant de jouer une carte qui porte une étape du patron.",
        "- Pour savoir quelle sortie rendre, quel gabarit remplir, quelle porte suit et qui la ferme.",
        "- Pour savoir combien du patron jouer, selon le niveau.",
        "",
    ]


def _tableau_patron(c: dict) -> list[str]:
    lignes = []
    for m in c["mouvements"]:
        for n in m["etapes"]:
            e = contrats.etape(n)
            p = _porte_de(e)
            porte = f"{p['id']} {p['nom']}" if p else "aucune"
            qui = _qui(p, c["roles"]) if p else " "
            lignes.append(
                [m["nom"], f"{n} · {e['nom']}", e["sortie"]["nom"], porte, qui]
            )
    return (
        ["## Le patron en un tableau", ""]
        + tableau(["Mouvement", "Étape", "Sortie", "Porte", "Qui la ferme"], lignes)
        + [
            "",
            "On descend Comprendre et Décider, on remonte Organiser, Conduire et Conclure ; "
            "la porte P9 ramène au classement de la quête suivante.",
            "",
        ]
    )


def _procedure() -> list[str]:
    return [
        "## Procédure",
        "",
        "1. Lire la carte. Son étape et son niveau sont en tête du corps :",
        "",
        "   ```yaml",
        "   ---",
        "   patron:",
        "     etape: 4",
        "     niveau: operation",
        "   ---",
        "   ```",
        "",
        "2. Ouvrir la référence de l'étape, par exemple `references/etape-04-reconnaitre.md`.",
        "3. Copier le gabarit `templates/etape-NN-nom.yaml` en frontmatter d'un fichier Markdown ; "
        "remplir chaque champ.",
        (
            "4. Joindre les sources : au moins une ; un chemin (avec un `/` ou une extension, "
            "relatif au dossier de la sortie) doit exister ; une URL garde son schéma (`https://`)."
        ),
        "5. Déclarer sous `outils:` chaque outil obligatoire au contexte, avec sa trace "
        "(`references/outils.md`).",
        "6. Lancer `empire patron controle-etape <fichier>` ; corriger chaque manque nommé, puis relancer.",
        "7. Clore avec `kanban_complete` ou `kanban_request_review`, sous une seule forme : "
        "`artifacts: [<chemin de la sortie>]` et `metadata: {patron: {etape: N, sortie: "
        "<chemin>}}`, au même chemin. Hermes efface l'espace de travail jetable à la clôture et "
        "n'en garde que ce que nomme `artifacts`, copié à plat sous son seul nom : la porte "
        "refuse une sortie laissée là sans y figurer. Les fichiers que la sortie cite sous cet "
        "espace (sources, chemins, carte du brouillard, sorties des générateurs et des passes) "
        "se joignent aussi dans `artifacts`, chacun sous un nom distinct.",
        "",
    ]


def _lectures_a_la_demande() -> list[str]:
    return [
        "## Les références lues à la demande",
        "",
        "- `references/decision-cadre-et-options.md` : cadrer et voir large, aux étapes 1 à 4.",
        "- `references/decision-pieges-et-mythes.md` : les pièges des outils et les mythes, "
        "aux étapes 6, 8, 9 et 12.",
        "- `templates/brief-soldat.yaml` : le gabarit du brief d'un soldat.",
        "",
    ]


def _niveaux_courts(c: dict, defauts: dict) -> list[str]:
    reglages = defauts["patron"]["niveaux"]
    lignes = [
        [
            c["niveaux"][n]["nom"],
            _liste(r.get("etapes")),
            _liste(r.get("en_une_ligne")),
            _liste(r.get("portes")),
            c["niveaux"][n]["moyens"],
        ]
        for n, r in reglages.items()
    ]
    return (
        ["## Les niveaux", ""]
        + tableau(
            ["Niveau", "Étapes jouées", "En une ligne", "Portes", "Moyens"], lignes
        )
        + [
            "",
            "Une étape jouée en une ligne rend `etape`, `niveau`, `sources` et `une_ligne:` "
            "au lieu des champs de l'étape. Détail : `references/niveaux.md`.",
            "",
        ]
    )


def _portes_courtes(c: dict, defauts: dict) -> list[str]:
    lignes = [
        [
            f"{p['id']} {p['nom']}",
            str(p["etape"]),
            p["condition"],
            _qui(p, c["roles"]),
            p["barreau"],
        ]
        for p in c["portes"]
    ]
    minimal = defauts["patron"]["barreau_minimal"]
    return (
        ["## Les portes", ""]
        + tableau(
            ["Porte", "Étape", "Ce qui doit être vrai", "Qui la ferme", "Barreau"],
            lignes,
        )
        + [
            "",
            "L'échelle de forçage, du plus faible au plus fort : "
            + ", ".join(c["barreaux"])
            + f". Chaque porte de P1 à P9 tient au moins au barreau `{minimal}`. Une porte tenue "
            "seulement par une consigne n'est pas une porte. Mécanismes : `references/portes.md`.",
            "",
        ]
    )


def _pieges(defauts: dict) -> list[str]:
    p = defauts["patron"]
    return [
        "## Pièges",
        "",
        "- Rendre une sortie sans la contrôler. `controle-etape` juge la forme ; le goal mode et le "
        "Contrôleur jugent le fond. Il faut les deux.",
        f"- Tourner en rond. Une boucle de retour s'arrête après {p['boucle_max_tours']} tours "
        f"({p['p4_tours_max']} à P4), puis remonte à l'orchestrateur. Une sortie d'étape "
        "à porte déclare son `tour`, 1 au premier passage.",
        "- Laisser une mention "
        + " ou ".join(f"« {m} »" for m in p["mentions_interdites"])
        + " : elle bloque toute sortie.",
        "- Laisser un nœud ouvert sans propriétaire dans la carte du brouillard : P2 et P4 refusent.",
        "- Plier une règle en silence. « Impossible, voici pourquoi » vaut mieux : la sortie porte "
        "`etape`, `niveau`, `sources` et `impossible: {raison, preuve}`, sans les champs de "
        "l'étape ; jointe comme toute sortie, ni la porte de clôture, ni l'observateur, ni la "
        "reprise ne la pénalisent.",
        "- Finir sans passation. Aux étapes de `patron.fin.etapes` (défaut "
        + ", ".join(str(n) for n in p["fin"]["etapes"])
        + ") et aux niveaux de `patron.fin.niveaux` (défaut "
        + ", ".join(p["fin"]["niveaux"])
        + "), la sortie porte `passation`, même à une étape dont le gabarit ne la montre pas ; "
        "sa forme est celle du gabarit de l'étape 12.",
        "",
    ]


def _verification() -> list[str]:
    return [
        "## Vérification",
        "",
        "- `empire patron controle-etape <fichier>` rend 0 si la sortie est acceptée, 1 si elle est "
        "refusée (un manque par ligne), 2 sur une erreur d'usage. Le détail va au journal.",
        "- `empire patron controle-carte <carte>` fait de même pour la carte du brouillard.",
        "- `empire patron generer-skill <dossier> --verifier` rend 0 si ce skill est identique à sa "
        "génération.",
    ]


def reference_etape(e: dict, defauts: dict) -> str:
    c = contrats.charger()
    p = _porte_de(e)
    mouvement = next(m["nom"] for m in c["mouvements"] if m["id"] == e["mouvement"])
    morceaux = [
        f"# Étape {e['numero']} · {e['nom']}",
        "",
        f"Mouvement : {mouvement}.",
        f"Porte : {p['id']} {p['nom']}, fermée par {_qui(p, c['roles'])}."
        if p
        else "Porte : aucune ; ce qui manque va à l'étape suivante qui arbitre.",
        "",
        "## Entrée",
        "",
        e["entree"].capitalize() + ".",
        "",
        "## Ce qu'elle doit trancher",
        "",
    ]
    morceaux += [f"{i}. {q}" for i, q in enumerate(e["questions"], start=1)]
    champs = dict(contrats.champs_de(e))
    if e["porte"] in defauts["patron"]["controle_carte_portes"]:
        champs["carte_brouillard"] = {
            "type": "carte_brouillard",
            "aide": f"controle-carte doit passer à la porte {e['porte']}",
        }
    morceaux += [
        "",
        f"## Sortie : {e['sortie']['nom']}",
        "",
        f"Fichier conseillé : `{e['sortie']['fichier']}`. Gabarit : `templates/{nom_fichier(e)}.yaml`.",
        "",
    ]
    morceaux += tableau(
        ["Champ", "Type", "Valeurs permises", "Obligatoire", "Aide"],
        lignes_champs(champs),
    )
    phrases = conditions(e["sortie"]["champs"], e["sortie"].get("conditions"))
    phrases += [regle(r) for r in e["sortie"].get("regles", [])]
    if phrases:
        morceaux += ["", "## Conditions et règles", ""] + [f"- {ph}" for ph in phrases]
    morceaux += ["", "## Test de sortie", "", e["test_sortie"], ""]
    morceaux += _rappels(e) + _lectures(e) + _outils_etape(e["numero"], defauts)
    return "\n".join(morceaux) + "\n"


def _rappels(e: dict) -> list[str]:
    """Les consignes propres à l'étape qui ne tiennent pas dans un champ (clé `rappels`)."""
    if not e.get("rappels"):
        return []
    return ["## À retenir", ""] + [f"- {r}" for r in e["rappels"]] + [""]


def _lectures(e: dict) -> list[str]:
    """Les références et gabarits à ouvrir à la demande, à cette étape (clé `lectures`)."""
    if not e.get("lectures"):
        return []
    lignes = []
    for lecture in e["lectures"]:
        fichier = lecture["fichier"]
        chemin = fichier if "/" in fichier else f"references/{fichier}"
        lignes.append(f"- `{chemin}` : {lecture['quand']}.")
    return ["## À lire à la demande", ""] + lignes + [""]


def _outils_etape(n: int, defauts: dict) -> list[str]:
    table = defauts["patron"]["outils_obligatoires_des"]
    lignes = [
        [f"`{o['id']}`", o["nom"], _seuil(table[o["id"]]), o["ou"]]
        for o in contrats.charger()["outils"]
        if n in o["etapes"]
    ]
    if not lignes:
        return []
    return (
        [
            "## Outils de l'étape",
            "",
            "Chaque outil obligatoire au contexte se déclare sous `outils:` "
            "avec sa trace.",
            "",
        ]
        + tableau(["Outil", "Nom", "Obligatoire dès", "Où"], lignes)
        + [""]
    )
