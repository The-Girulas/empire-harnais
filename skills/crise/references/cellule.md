# La cellule

## Ce qui doit être vrai

- Chaque fonction allumée par le mode a un titulaire nommé, écrit au tableau de situation.
- Le chef de cellule est le profil de `profils.orchestrateur`. Il ne fait rien de ses mains.
- Seuls les généraux du domaine touché modifient un système.
- La cellule de réflexion n'a aucun commandement.

## Deux couches à ne jamais confondre

La réponse à l'incident est procédurale, opérationnelle et rapide : on applique des procédures. C'est le travail des généraux du domaine. La gestion de crise est stratégique et adaptative : enjeux, acteurs, réputation, là où aucune procédure n'existe. C'est le travail de la cellule.

Deux contresens font échouer une cellule : faire le travail des techniciens, ou appliquer une procédure à un problème qui n'en a pas.

## Qui fait quoi

| Fonction | Titulaire | Fait | Ne fait pas |
| --- | --- | --- | --- |
| Le décideur | {{appel}}, avec un suppléant nommé à froid | tranche le sans-retour, l'argent, le juridique, toute parole vers l'extérieur, la sortie | n'est pas sollicité hors des décisions et de l'exception |
| Le chef de cellule | le profil de `profils.orchestrateur` | tient l'état d'ensemble, le rythme, le tableau ; distribue les tâches | ni action, ni correction, ni lecture de journaux techniques |
| L'adjoint de crise | nommé par le chef au-delà de `crise.adjoint_au_dela` généraux actifs | tient un échelon de plus | ne double pas le chef |
| Le greffe | automatique : le flux, puis la main courante | horodate chaque message, appel d'outil, changement du Tableau et décision, sans effacement | rien ne s'y efface ni ne s'y réécrit |
| La situation | l'Éclaireur et les estimations courantes des généraux | marque chaque fait : fait, évaluation ou hypothèse, avec sa source | ne décide pas |
| Les opérations | les généraux du domaine touché, et eux seuls | modifient le système ; rendent compte au point de situation | ne parlent pas entre eux hors du Tableau |
| La réflexion | le Contrôleur, profil de `profils.controleur`, sur une autre famille de modèles | rend la note de réflexion à chaque période | aucun commandement, aucune action |
| La communication | la Poste rédige ; {{appel}} valide | prépare les déclarations d'attente et les messages | n'envoie rien sans validation |
| Les liaisons | {{appel}}, avec des notes préparées par la Poste ou le Juriste | tient la liste de contacts prête | |
| La logistique et la relève | une routine du chef de cellule | sommeil, repas, relèves, canal silencieux (`tenir.md`) | |

Les noms Éclaireur, Contrôleur, Poste et Juriste sont ceux des profils du harnais. Une instance qui n'a pas l'un d'eux confie la fonction au général le plus proche et l'écrit au tableau.

## Une personne par niveau, et la déférence à l'expertise

Une seule personne décide par niveau. Contrepoids : l'autorité peut migrer vers qui connaît le mieux la situation. Le chef suit l'avis du général qui tient le domaine touché, et l'écrit au journal des décisions.

Une objection à une décision s'écrit au journal des décisions, avec son auteur.

## Le travail de greffe revient aux agents

Main courante, tableau de situation, minuteries, brouillons, vérifications et rappels sont tenus par les agents, pas par {{appel}}. La main courante est séparée du Kanban : le Tableau porte l'état, la main courante l'histoire.

## Ne pas se laisser déborder

- Au-delà de `crise.adjoint_au_dela` généraux actifs, un échelon de plus : l'adjoint de crise.
- Le filtre des « préviens-moi si » : tout le reste attend le point de situation.
- Des tâches minutées, des discussions courtes, un consentement structuré : « y a-t-il une objection forte à ce plan ? ».
- Quand plusieurs généraux délibèrent, chacun parle une fois avant que quiconque parle deux fois, les plus gradés en dernier.
- Chaque consigne reçoit un accusé de réception. Une boucle non fermée est une tâche non faite.
