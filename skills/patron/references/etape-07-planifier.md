# Étape 7 · Planifier

Mouvement : Organiser.
Porte : P4 Plan vérifié, fermée par le Contrôleur.

## Entrée

L'option retenue.

## Ce qu'elle doit trancher

1. Quels lots et quelles cartes, selon la règle des 100 % : les enfants couvrent tout le parent, et rien de plus ?
2. Pour chaque carte : une seule chose, son propriétaire, ses critères, sa commande de vérification.
3. Quels contrats d'interface entre les lots qui se touchent ?
4. Quelles dépendances, quels jalons, quelles tolérances par lot ?
5. Quels risques, chacun avec son signal, sa parade et son test ?

## Sortie : le plan et ses cartes en brouillon

Fichier conseillé : `plan.md`. Gabarit : `templates/etape-07-planifier.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `lots` | liste |   | oui |   |
| `lots[].id` | texte |   | oui |   |
| `lots[].proprietaire` | texte |   | oui | un seul propriétaire par lot |
| `lots[].tolerances` | texte |   | oui |   |
| `cartes` | liste |   | oui |   |
| `cartes[].id` | texte |   | oui |   |
| `cartes[].lot` | texte |   | oui |   |
| `cartes[].titre` | texte |   | oui |   |
| `cartes[].proprietaire` | texte |   | oui |   |
| `cartes[].criteres` | liste |   | oui |   |
| `cartes[].verification` | texte |   | oui | la commande de vérification |
| `cartes[].depend_de` | liste |   | non, vide permis |   |
| `cartes[].contrat_fin` | objet |   | oui | le contrat de fin de la carte, en tête de son corps sous patron.fin |
| `cartes[].contrat_fin.resultat` | texte |   | oui | le résultat attendu |
| `cartes[].contrat_fin.verification` | liste |   | oui | un critère d'acceptation par élément, un au moins |
| `cartes[].contrat_fin.contraintes` | liste |   | oui, vide permis |   |
| `cartes[].contrat_fin.perimetre` | texte |   | oui | ce que la carte couvre et ne couvre pas |
| `cartes[].contrat_fin.arret` | texte |   | oui | quand s'arrêter |
| `jalons` | liste |   | oui |   |
| `contrats_interface` | liste |   | oui, vide permis |   |
| `contrats_interface[].entre` | liste |   | oui |   |
| `contrats_interface[].fourni` | texte |   | oui |   |
| `contrats_interface[].forme` | texte |   | oui |   |
| `contrats_interface[].garanties` | texte |   | oui |   |
| `risques` | liste |   | oui |   |
| `risques[].risque` | texte |   | oui |   |
| `risques[].signal` | texte |   | oui |   |
| `risques[].parade` | texte |   | oui |   |
| `risques[].test` | texte |   | oui |   |
| `matrice_decisions` | liste |   | non | la matrice des décisions (EX-245), exigée à la porte réglée par patron.matrice_portes |
| `matrice_decisions[].decision` | texte |   | oui |   |
| `matrice_decisions[].decideur` | texte |   | oui |   |
| `matrice_decisions[].indicateur` | texte |   | oui | l'indicateur déclencheur |
| `matrice_decisions[].heure_limite` | date AAAA-MM-JJ |   | oui | l'heure au delà de laquelle la décision perd sa valeur |
| `matrice_decisions[].options` | liste |   | oui |   |
| `matrice_decisions[].defaut` | texte |   | oui | le choix par défaut, l'une des options de la ligne |
| `palier` | choix | D0 \| D1 \| D2 \| D3 \| aucun | non | le palier, s'il s'agit d'un choix |
| `regimes` | liste |   | non, vide permis | les régimes en jeu |
| `regimes[]` | choix | routine \| decision \| recherche \| crise \| long_cours \| vie | oui |   |
| `declencheurs` | liste |   | non, vide permis | les déclencheurs actifs |
| `declencheurs[]` | choix | reprise \| ecart \| jalon \| revue \| changement_doctrine \| panne_connue \| livrable_versionne | oui |   |
| `mode_crise` | entier | de 0 à 4 | non | le mode de crise déclaré |
| `intensite_controle` | entier | de 0 à 3 | non | l'intensité de contrôle fixée au classement |
| `tour` | entier | au moins 1 | non | le tour de la boucle de retour à cette porte, 1 au premier passage ; exigé quand le niveau exige la porte de l'étape |
| `carte` | texte |   | non | l'identifiant de la carte qui porte l'étape |
| `outils` | outil: trace |   | non | chaque outil obligatoire au contexte, avec sa trace |
| `carte_brouillard` | chemin de la carte du brouillard |   | oui | controle-carte doit passer à la porte P4 |

## Conditions et règles

- `lots[].id` sans doublon.
- `cartes[].id` sans doublon.
- `cartes[].lot` désigne un élément de `lots[].id`.
- `cartes[].depend_de[]` désigne un élément de `cartes[].id`.
- Chaque `lots[].id` a au moins un `cartes[].lot`.
- Aucun cycle dans `cartes` par `depend_de`.
- `contrats_interface[].entre[]` désigne un élément de `lots[].id`.

## Test de sortie

Règle des 100 % (chaque lot a ses cartes, chaque carte son lot) ; un propriétaire par lot ; par carte des critères et une commande de vérification ; aucune dépendance dans le vide ni cycle ; aucune mention « à préciser » ; revue du Contrôleur.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `regle_100` | La règle des 100 % | operation | III ; IV |
| `contrats_interface` | Les contrats d'interface | operation | II |
| `registre_risques` | Le registre des risques et les « si… alors… » | operation | V ; VII |
| `registre_recette` | Le registre de recette : chaque exigence part « en échec » | long_cours ou operation | XVIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | variante_recherche | VI |

