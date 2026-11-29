# Les réglages et les commandes

Aucune valeur de l'instance n'est écrite dans cette skill. Chaque seuil, durée ou liste se lit dans `empire.yaml` par `empire config montrer <clé>`. Si une clé manque, le module de crise tient son défaut. On ne cite jamais une valeur de mémoire.

## Ce que cette skill lit seule

| Clé | Ce qu'elle règle | Où la skill s'en sert |
| --- | --- | --- |
| `crise.jesip.temps` | le nombre de temps du cycle de JESIP | `decider.md`, le cycle structuré |
| `crise.pause` | la pause structurée : `reflexion` (sa durée) et `pour` (la tâche qu'elle précède) | `decider.md`, la pause |
| `crise.exercice.cadence` | la fréquence de l'exercice sur table | `exercice.md` |

## Ce que le module lit, et que la skill cite

| Clé | Sens |
| --- | --- |
| `profils.orchestrateur` | le profil chef de cellule |
| `profils.controleur` | le profil de la cellule de réflexion |
| `crise.modes` | les modes, du rang 0 au rang 4 |
| `crise.allume` | ce que chaque mode allume, cumulé du rang 1 au mode en cours |
| `crise.declencheurs` | les déclencheurs fixés d'avance, par mode |
| `crise.scenarios` | les scénarios de l'instance : déclencheurs, horloges, critères de sortie propres |
| `crise.horloges` | les régimes d'horloge légale et leurs jalons |
| `crise.mode2_analyse` | la durée d'analyse sans résolution qui fait entrer en alerte |
| `crise.seuils_outils` | le rang où s'allument les documents, le cycle, la cellule de réflexion, le calculateur, l'horizon, le silence |
| `crise.documents` | les quatre documents |
| `crise.cycle`, `crise.cycle_temps` | les temps d'une période, dans l'ordre |
| `crise.periode` | les bornes de durée d'une période selon le tempo |
| `crise.reflexion` | les questions et le nombre d'explications alternatives de la note de réflexion |
| `crise.options_min` | les options exigées quand l'enjeu est fort |
| `crise.jesip.controles` | les contrôles de décision exigés quand l'enjeu est fort |
| `crise.classement.reversibilite` | les classes de réversibilité, de la moins grave à la plus grave |
| `crise.previens.max` | le nombre de « préviens-moi si » ouverts au plus |
| `crise.suites.issues_min` | les issues que les suites d'une période couvrent au moins |
| `crise.adjoint_au_dela` | le nombre de généraux actifs au-delà duquel un adjoint de crise est nommé |
| `crise.releve_chef`, `crise.fatigue` | la relève due du chef et le seuil de fatigue |
| `crise.logistique.repas` | le délai au-delà duquel un repas est proposé |
| `crise.suppleant.designe`, `crise.suppleant.des_rang` | le suppléant du décideur, et le rang dès lequel il est exigé |
| `crise.silence.passe`, `crise.silence.routines` | les niveaux d'alerte qui passent le silence ; les routines suspendues en crise |
| `crise.redescente.saut_max` | les rangs qu'un acte de redescente peut descendre |
| `crise.sortie.criteres`, `crise.sortie.accord_de` | les critères de sortie ; l'identifiant dont l'accord ouvre la sortie |
| `crise.retex` | les délais du retour d'expérience à chaud et à froid |
| `crise.exercice.objectifs`, `crise.exercice.duree_min`, `crise.exercice.observateurs_passifs_max` | les bornes d'un scénario d'exercice |
| `crise.dossier`, `crise.personnelle.dossier` | le dossier de crise ; celui d'une crise personnelle |

Sans suppléant : quand `crise.suppleant.designe` est vide, la crise se mène sans suppléant, et le chef de cellule ne fait que des gestes réversibles, puis attend {{appel}} pour tout le reste.

## Les commandes

Chaque commande d'acte prend `--exercice` pour un exercice. Les codes : 0 ; 1 pour des manques d'écrits ; 2 pour un acte refusé ou un argument mal formé. Un refus ne s'insiste pas : on lit chaque ligne `REFUS :`, on corrige, on relance.

| Commande | Effet |
| --- | --- |
| `empire crise etat [--personnelle]` | le mode, son heure, le chef, le suppléant, ce qui s'allume, les documents |
| `empire crise declarer <mode> --auteur <profil> --chef <profil> --objectif <texte> --declencheur <id> [--scenario <nom>] [--suppleant <id>] [--personnelle]` | écrit l'acte, ou refuse sans rien écrire |
| `empire crise redescendre <mode> --auteur <profil> --raison <texte> [--critere <id>] [--accord <id>] [--personnelle]` | redescend par paliers ; vers le rang 0, les critères et l'accord |
| `empire crise echeances <regime> <depart ISO>` | les jalons d'un régime de `crise.horloges` |
| `empire crise main-courante --debut <ISO> --fin <ISO> [--exercice] [--personnelle]` | la main courante d'une fenêtre |
| `empire crise verifier <dossier>` | juge les écrits à froid du dossier de crise |
| `empire crise attente poser <id> --decision <texte> --reversibilite <classe> --delai-dommage <durée> --demi-vie <durée> --heure-limite <ISO> --auteur <profil>` | pose une décision en attente, classée |
| `empire crise attente decider <id> --auteur <profil>` | la marque prise ; ses « préviens-moi si » se closent |
| `empire crise attente classer` | une ligne par décision en attente, la plus urgente d'abord, `ÉCHUE` si l'échéance est passée |
| `empire crise previens poser <id> --condition <texte> --decision <id> --auteur <profil>` | pose un « préviens-moi si » lié à une décision en attente |
| `empire crise previens clore <id> --auteur <profil> --raison <texte>` | le clôt |
| `empire crise previens liste` | une ligne par « préviens-moi si » ouvert |
| `empire crise logistique noter <quoi> --qui <profil>` | note `sommeil_debut`, `sommeil_fin`, `repas` ou `releve` |
| `empire crise logistique bilan --qui <profil>` | les propositions dues : relève, report du sans-retour, repas |
| `empire crise router --niveau <N> [--crise] [--previens <id>]` | la route d'une alerte : `ordinaire`, `immediat`, `point_situation` ou `coupe` |
| `empire crise silence` | une ligne `<geste> <profil> <routine>` par routine de `crise.silence.routines` |

`--objectif`, `--declencheur` et `--critere` se répètent, un par valeur. Un identifiant de déclencheur vient de `crise.declencheurs` ou du scénario nommé, jamais d'un texte libre.

Les gabarits des documents (premier compte rendu, point de situation, tableau de situation, journal des décisions, suivi des actions, note de réflexion, liste d'urgence, marche manuelle, scénario d'exercice, retour d'expérience) sont ceux du module de crise.

## Ce qui n'a pas de commande

L'ouverture et la clôture d'une période, la revue des « préviens-moi si » d'une période, la désignation de la fonction d'anticipation et la pose des suites existent dans le module, sans sous-commande. Tant qu'elles en manquent, le chef les tient au tableau de situation et au journal des décisions, et le dit au point de situation : « acte tenu à la main, sans registre ».
