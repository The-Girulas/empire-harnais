# La carte du brouillard

La carte du brouillard est le graphe des questions de l'étape 4 : un graphe sans cycle de nœuds (decision, recherche, tache, prototype). Elle vit en fichier (`map.md`), ses nœuds dans le fichier ou dans un dossier de tickets (`tickets_dossier`, un fichier par nœud). Gabarit : `templates/carte-brouillard.yaml`.

## Les règles

1. Le premier éventail part des facettes imposées (voie, ciel, terre, commandement, discipline), plus la liste de la fiche d'arme (`facettes_arme`). Chacune a au moins un nœud, ou « rien à voir ici » avec sa raison.
2. À chaque réponse : quelles questions nouvelles ? Un nœud fermé porte `questions_nouvelles`.
3. Chaque nœud est `ouvert` ou fermé dans un état nommé : resolu_source, decide, risque_accepte, hors_perimetre.
4. Une impasse devient un prototype, un risque accepté, ou un changement de destination.
5. On s'arrête après 2 passes stériles de suite (`passes`).
6. Un fait nouveau rejoue les étapes 4 à 7 sur la seule branche touchée.

## Ce que `controle-carte` refuse

- une question ouverte sans propriétaire ;
- une dépendance qui pointe dans le vide ;
- un cycle ;
- une facette imposée non couverte, ou « rien à voir ici » sans raison ;
- un brouillard ni vide ni accepté ;
- un nœud dans un état non nommé, ou d'un type non permis ;
- un nœud résolu sans source, un risque accepté sans nom ;
- un nœud fermé sans réponse à « quelles questions nouvelles ? » ;
- un arrêt non prouvé par les passes stériles.

Elle doit passer à l'étape 4 et aux portes P2, P4.
