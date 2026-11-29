"""Les annexes du skill `patron` : portes, niveaux, outils, carte du brouillard, gabarits YAML."""

from __future__ import annotations

from . import contrats
from .pages import _liste, _qui, _seuil
from .rendu import gabarit, tableau


def reference_portes(defauts: dict) -> str:
    c = contrats.charger()
    morceaux = [
        "# Les portes",
        "",
        "Une porte est une condition vérifiable, avec quelqu'un ou quelque chose qui la ferme. "
        "L'étape suivante ne s'ouvre pas tant qu'elle n'est pas passée.",
        "",
    ]
    for p in c["portes"]:
        morceaux += [
            f"## {p['id']} · {p['nom']}",
            "",
            f"- Étape : {p['etape']}.",
            f"- Ce qui doit être vrai : {p['condition']}",
            f"- Qui la ferme : {_qui(p, c['roles'])}.",
            f"- Mécanisme : {p['mecanisme']}",
            f"- Barreau : {p['barreau']}.",
            f"- Le test qui la fait buter : `{p['test_butee']}`.",
        ]
        morceaux += _tenue(p, c["tenues"]) + [""]
    morceaux += [
        "## Forcer un passage",
        "",
        "Du plus faible au plus fort : " + ", ".join(c["barreaux"]) + ".",
        f"Chaque porte de P1 à P9 tient au moins au barreau `{defauts['patron']['barreau_minimal']}`.",
        "Hermes n'a aucun réglage qui interdit de clore une carte sans revue : il faut le crochet.",
        "Le juge du goal mode reste en appui et n'est compté pour aucune porte : il laisse passer "
        "la clôture quand il est injoignable.",
    ]
    return "\n".join(morceaux) + "\n"


def _tenue(p: dict, tenues: dict) -> list[str]:
    """Ce qui tient la porte et le test qui la fait buter par le crochet (P1 à P9)."""
    if not p.get("tenue_par"):
        return []
    return [
        f"- Tenue par : {' ; '.join(tenues[t] for t in p['tenue_par'])}.",
        f"- Le test du crochet : `{p['test_crochet']}`.",
    ]


def reference_niveaux(defauts: dict) -> str:
    c = contrats.charger()
    morceaux = [
        "# Les niveaux",
        "",
        "Le niveau, fixé au classement, dit combien du patron on joue. "
        "Le crochet n'exige que les portes du niveau.",
        "",
    ]
    for n, doctrine in c["niveaux"].items():
        r = defauts["patron"]["niveaux"][n]
        morceaux += [
            f"## {doctrine['nom']}",
            "",
            doctrine["texte"],
            "",
            f"- Étapes jouées : {_liste(r.get('etapes'))}.",
            f"- En une ligne : {_liste(r.get('en_une_ligne'))}.",
            f"- Allégées : {_liste(r.get('allegees'))}.",
            f"- Portes exigées : {_liste(r.get('portes'))}.",
            f"- Portes tenues par le Monarque : {_liste(r.get('portes_monarque'))}.",
            f"- Moyens : {doctrine['moyens']}.",
            "",
        ]
    morceaux += [
        "Une étape jouée en une ligne : la sortie porte `etape`, `niveau`, `sources` et `une_ligne`."
    ]
    return "\n".join(morceaux) + "\n"


def reference_outils(defauts: dict) -> str:
    c = contrats.charger()
    table = defauts["patron"]["outils_obligatoires_des"]
    morceaux = [
        "# La boîte à outils",
        "",
        "Chaque outil a son étape, son seuil d'obligation et son lieu de détail (section de "
        "l'architecture). Le seuil est un réglage : `patron.outils_obligatoires_des` dans empire.yaml. "
        "Les seuils ci-dessous sont les valeurs par défaut.",
        "",
        "Un seuil se lit contre le contexte de la sortie : `niveau`, `palier`, `regimes`, "
        "`declencheurs`, `mode_crise`, `intensite_controle`. Les seuils `au_besoin`, `par_domaine` "
        "et `operation_si_tranche` demandent un jugement : aucun script ne les exige.",
        "",
    ]
    lignes = [
        [
            f"`{o['id']}`",
            o["nom"],
            _liste(o["etapes"]) if o["etapes"] else o.get("moment", " "),
            _seuil(table[o["id"]]),
            o["ou"],
        ]
        for o in c["outils"]
    ]
    morceaux += tableau(["Outil", "Nom", "Étapes", "Obligatoire dès", "Où"], lignes)
    return "\n".join(morceaux) + "\n"


def reference_carte(defauts: dict) -> str:
    c = contrats.charger()["carte_brouillard"]
    x = defauts["patron"]["exploration"]
    morceaux = [
        "# La carte du brouillard",
        "",
        "La carte du brouillard est le graphe des questions de l'étape 4 : un graphe sans cycle de "
        f"nœuds ({', '.join(c['types_noeud'])}). Elle vit en fichier (`{c['fichier']}`), ses nœuds "
        "dans le fichier ou dans un dossier de tickets (`tickets_dossier`, un fichier par nœud). "
        "Gabarit : `templates/carte-brouillard.yaml`.",
        "",
        "## Les règles",
        "",
        f"1. Le premier éventail part des facettes imposées ({', '.join(x['facettes'])}), plus la "
        "liste de la fiche d'arme (`facettes_arme`). Chacune a au moins un nœud, ou « rien à voir "
        "ici » avec sa raison.",
        "2. À chaque réponse : quelles questions nouvelles ? Un nœud fermé porte `questions_nouvelles`.",
        f"3. Chaque nœud est `{c['etat_ouvert']}` ou fermé dans un état nommé : {', '.join(x['etats_fermeture'])}.",
        "4. Une impasse devient un prototype, un risque accepté, ou un changement de destination.",
        f"5. On s'arrête après {x['passes_steriles_arret']} passes stériles de suite (`passes`).",
        "6. Un fait nouveau rejoue les étapes 4 à 7 sur la seule branche touchée.",
        "",
        "## Ce que `controle-carte` refuse",
        "",
        "- une question ouverte sans propriétaire ;",
        "- une dépendance qui pointe dans le vide ;",
        "- un cycle ;",
        "- une facette imposée non couverte, ou « rien à voir ici » sans raison ;",
        "- un brouillard ni vide ni accepté ;",
        "- un nœud dans un état non nommé, ou d'un type non permis ;",
        "- un nœud résolu sans source, un risque accepté sans nom ;",
        "- un nœud fermé sans réponse à « quelles questions nouvelles ? » ;",
        "- un arrêt non prouvé par les passes stériles.",
        "",
        f"Elle doit passer à l'étape 4 et aux portes {', '.join(defauts['patron']['controle_carte_portes'])}.",
    ]
    return "\n".join(morceaux) + "\n"


def gabarit_etape(e: dict, defauts: dict) -> str:
    champs = dict(contrats.champs_de(e))
    if e["porte"] in defauts["patron"]["controle_carte_portes"]:
        champs["carte_brouillard"] = {
            "type": "carte_brouillard",
            "aide": f"controle-carte doit passer à la porte {e['porte']}",
        }
    tete = [
        f"# Gabarit de l'étape {e['numero']} · {e['nom']} : {e['sortie']['nom']}.",
        "# À coller en frontmatter du fichier de sortie, entre deux lignes ---, puis à remplir.",
        "# Contrôle : empire patron controle-etape <fichier>",
    ]
    return "\n".join(tete + gabarit(champs, e["numero"])) + "\n"


def gabarit_brief() -> str:
    """Le gabarit du brief de soldat (V21-13) : les six champs que `brief.verifier_brief` exige."""
    morceaux = [
        "# Gabarit du brief d'un soldat. À remplir, puis à rendre à `delegate_task` par",
        "# brief.tache_hermes : l'objectif devient `goal`, le format de sortie `output_schema`,",
        "# le reste `context`. Hermes valide la réponse contre le schéma (`schema_valid`).",
        'objectif: ""  # texte : ce que le soldat doit rendre',
        "format_sortie:  # un schéma JSON d'objet : type object, properties non vide, required dans properties",
        "  type: object",
        "  properties:",
        "    resultat: {type: string}",
        "  required: [resultat]",
        "outils: []  # liste, un au moins : les outils que le soldat peut employer",
        "limites: []  # liste, une au moins : ce qu'il ne fait pas, son temps, son périmètre",
        'angle: ""  # texte : l\'angle propre à ce soldat ; deux soldats ne partent jamais du même',
        'brouillon: ""  # chemin absolu de son brouillon isolé ; jamais celui d\'un autre soldat',
    ]
    return "\n".join(morceaux) + "\n"


def gabarit_carte(defauts: dict) -> str:
    x = defauts["patron"]["exploration"]
    types = " | ".join(contrats.charger()["carte_brouillard"]["types_noeud"])
    etats = " | ".join(["ouvert", *x["etats_fermeture"]])
    morceaux = [
        "# Gabarit de la carte du brouillard. Contrôle : empire patron controle-carte <fichier>",
        'destination: ""  # texte',
        "facettes:  # chaque facette imposée : des nœuds, ou rien_a_voir avec sa raison",
    ]
    morceaux += [f'  {f}: {{tickets: [], rien_a_voir: ""}}' for f in x["facettes"]]
    morceaux += [
        "facettes_arme: []  # la liste de facettes de la fiche d'arme",
        "noeuds:",
        '  - id: ""',
        f"    type: null  # {types}",
        '    question: ""',
        '    proprietaire: ""',
        "    depend_de: []",
        f"    etat: ouvert  # {etats}",
        '    source: ""  # exigé si resolu_source',
        '    accepte_par: ""  # exigé si risque_accepte',
        "    questions_nouvelles: []  # exigé sur un nœud fermé",
        "brouillard:",
        "  elements: []  # ce qui reste flou",
        '  accepte_par: ""  # exigé si elements',
        "passes: []  # une entrée par passe : {questions_nouvelles: N}",
    ]
    return "\n".join(morceaux) + "\n"
