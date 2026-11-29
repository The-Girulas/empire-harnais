# Rendre compte et mener la période

## Ce qui doit être vrai

- Le premier compte rendu suit M/ETHANE, sur le gabarit du premier compte rendu ; chaque point de situation suivant suit les quatre questions de JESIP, sur le gabarit du point de situation.
- Seule une version du tableau validée par {{appel}} sert de compte rendu.
- Chaque période suit les temps de `crise.cycle`, dans l'ordre, et dure dans les bornes de `crise.periode` pour son tempo.
- Chaque « préviens-moi si » ouvert est lié à une décision en attente et revu à chaque période.
- Dès le rang `crise.seuils_outils.cellule_reflexion`, chaque période a sa note de réflexion.

## Le premier compte rendu : M/ETHANE

La première ligne : `# Premier compte rendu : <titre>`. Puis sept sections, dans cet ordre, aucune vide :

| Section | Ce qu'on écrit | Pour une crise numérique ou personnelle |
| --- | --- | --- |
| `## Incident majeur` | la ligne `Déclaré : oui` ou `Déclaré : non` | le mode déclaré, ou pas encore |
| `## Lieu` | le lieu exact | ce qui est touché : système, compte, personne |
| `## Type` | la nature | fuite, panne, fraude, litige, santé |
| `## Dangers` | ce qui menace encore | |
| `## Accès` | par où agir | |
| `## Victimes` | qui est touché, combien | |
| `## Secours` | qui est engagé, qui manque | qui est déjà sur le coup |

Ce qu'on ne sait pas s'écrit « inconnu ». Une section ne reste jamais vide : le vide est une information, il s'écrit.

## Les points de situation suivants : JESIP

La première ligne : `# Point de situation : <titre>`. Avant la première section, trois lignes : `État : <mode, depuis quand>`, `Décision attendue : <laquelle>`, `Prochaine échéance : <heure ISO à fuseau>`. Puis cinq sections, dans cet ordre :

1. `## Que se passe-t-il`
2. `## Quels impacts`
3. `## Quels risques`
4. `## Que peut-il arriver, et que fait-on`
5. `## Risques de l'inaction` : ne rien faire ou tarder est une option, avec ses risques.

## Les quatre documents

| Document | Tenu par | Règle |
| --- | --- | --- |
| La main courante | le flux, tiré par `empire crise main-courante` | tout, horodaté, en ajout seul ; ouverte dès la vigilance |
| Le tableau de situation | le chef de cellule | validé par {{appel}} à chaque période ; chaque version validée gardée ; divisé par fonction ; chaque ligne marquée fait, évaluation ou hypothèse, avec sa source et sa date ; une case vide ou périmée se marque et reste visible |
| Le journal des décisions | le chef de cellule | `decider.md` |
| Le suivi des actions | le chef de cellule | chaque tâche : un nom, une durée, un accusé ; ce qui est échu se rappelle au point de situation |

Les trois derniers existent dès le rang `crise.seuils_outils.documents`. En tête de chacun : l'état, la décision attendue, la prochaine échéance.

## La période

Les temps de `crise.cycle`, dans l'ordre :

1. **Le point de situation.** Le tableau mis à jour, puis validé par {{appel}}.
2. **Les « préviens-moi si ».** Qu'est-ce qui a changé qui pèse sur une décision en attente ? Chacun revu.
3. **Les objectifs de la période.**
4. **Les options.** Au moins `crise.options_min` quand l'enjeu est fort, et le passage de la cellule de réflexion.
5. **La décision**, écrite au journal (`decider.md`).
6. **Les tâches.** Un nom, une durée, un accusé de réception.
7. **L'exécution**, par les opérations.
8. **La revue**, puis la période suivante.

## Les « préviens-moi si »

Une courte liste, au plus `crise.previens.max` ouverts. Chacun est lié à une décision en attente : on pose d'abord la décision (`decider.md`), puis la condition.

```
empire crise previens poser <id> --condition "<ce qui doit me réveiller>" --decision <id de la décision en attente> --auteur <profil>
empire crise previens liste
empire crise previens clore <id> --auteur <profil> --raison "<pourquoi>"
```

Une décision prise clôt ses « préviens-moi si ». La sortie est refusée tant qu'un seul reste ouvert.

Les veilleurs ne réveillent {{appel}} que si une condition est atteinte. Tout le reste attend le point de situation. La route d'une alerte se lit par `empire crise router` (`tenir.md`).

## Le tempo

La durée d'une période suit le tempo, dans les bornes de `crise.periode` : courte au début d'une panne ou d'une attaque (`crise.periode.debut`), plus longue une fois stabilisée (`crise.periode.stable`), à la cadence de `crise.periode.juridique_personnel_par_jour` pour une crise juridique ou personnelle, jamais au-delà de `crise.periode.max`.

La fréquence des comptes rendus se fixe contre le temps dont les généraux ont besoin pour agir. C'est la cellule qui commande le rythme, pas le rythme qui commande la cellule. Une longue crise est une épreuve d'endurance, pas un sprint.

## Les rendez-vous

- Chaque rendez-vous a sa charte : but, entrées, sorties. Un rendez-vous sans sortie n'a pas sa place.
- On protège des plages sans réunion.

## L'horizon futur

La période suivante et les branches se tiennent à part des opérations courantes, par une fonction d'anticipation désignée dès le rang `crise.seuils_outils.horizon`. Elle n'est jamais le chef de cellule : l'adjoint de crise s'il existe, sinon un général qui n'est pas aux opérations. Pour chaque issue possible, au moins `crise.suites.issues_min` : l'issue, l'opération préparée, son déclencheur, l'heure limite de décision.

## En crise, la période remplace le jour

Dès le rang `crise.seuils_outils.cycle_huit_temps`, les briefings ordinaires, la lecture des carnets et le report des alertes N3 et N4 cèdent la place au point de situation de chaque période. Une alerte N3 ou N4 attend le point de situation suivant.

## La note de réflexion

Le Contrôleur répond, à chaque période, aux questions de `crise.reflexion` sur le gabarit du module : qu'est-ce que c'est, vraiment ? quels sont les pièges ? quels acteurs inhabituels comptent ? quelles deux ou trois initiatives lancer maintenant ? Il rend au moins une explication alternative de la situation. Il demande « qu'est-ce qui ferait échouer entièrement notre plan ? », jamais seulement « qu'est-ce qui le ralentirait ? ».
