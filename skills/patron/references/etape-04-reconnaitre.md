# Étape 4 · Reconnaître

Mouvement : Comprendre.
Porte : aucune ; ce qui manque va à l'étape suivante qui arbitre.

## Entrée

L'ordre de mission, l'état des ressources, la liste des facettes.

## Ce qu'elle doit trancher

1. Que sait-on (sourcé), qu'ignore-t-on (questions), que croit-on sans preuve ?
2. Le premier éventail part des facettes imposées ; chacune reçoit une question, ou « rien à voir ici » avec sa raison.
3. À chaque réponse : quelles questions nouvelles ouvre-t-elle ?
4. Chaque nœud se ferme dans un état nommé ; on s'arrête après deux passes stériles.
5. Quelles questions manquent ? Un autre, sur une autre famille de modèles, le demande avant la porte P2.

## Sortie : la carte du brouillard et les fiches sourcées

Fichier conseillé : `reconnaissance.md`. Gabarit : `templates/etape-04-reconnaitre.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `carte_brouillard` | chemin de la carte du brouillard |   | oui | le chemin de la carte du brouillard |
| `fiches` | sources |   | oui | les fiches sourcées |
| `questions_manquantes` | objet |   | non | exigé quand le niveau exige une porte de patron.questions_manquantes_portes : les questions que le Contrôleur a demandées, avant la porte |
| `questions_manquantes.par` | texte |   | oui | qui a demandé quelles questions manquent : le Contrôleur |
| `questions_manquantes.reponses` | liste |   | oui, vide permis | chaque question demandée et son sort ; vide si rien ne manque |
| `questions_manquantes.reponses[].question` | texte |   | oui |   |
| `questions_manquantes.reponses[].sort` | choix | ticket \| refus | oui |   |
| `questions_manquantes.reponses[].ticket` | texte |   | non | le ticket ouvert, exigé si sort = ticket |
| `questions_manquantes.reponses[].raison` | texte |   | non | la raison du refus, exigée si sort = refus |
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

## Conditions et règles

- Si `questions_manquantes.reponses[].sort` = ticket : `questions_manquantes.reponses[].ticket` exigé.
- Si `questions_manquantes.reponses[].sort` = refus : `questions_manquantes.reponses[].raison` exigé.
- `questions_manquantes` est exigé quand le niveau exige une porte de `patron.questions_manquantes_portes`.
- `questions_manquantes.par` est le nom du réglage `profils.controleur`, quand il est posé.

## Test de sortie

controle-carte passe sur la carte du brouillard ; dès l'Opération, le Contrôleur a demandé quelles questions manquent, chacune au sort nommé.

## À lire à la demande

- `references/decision-cadre-et-options.md` : aux étapes 2 à 4 de toute décision de palier D1 ou plus : l'idéal d'abord, le pré-défilé, l'arbre MECE.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `wayfinder` | Wayfinder et son harnais : carte du brouillard, états de fermeture, controle-carte | operation | IV |
| `facettes` | Les facettes imposées : les cinq facteurs et la liste de la fiche d'arme | operation | IV |
| `inconnu_inconnu` | La chasse à l'inconnu inconnu : quelles questions manquent ? | operation | IV |
| `vue_de_dehors` | La vue de dehors : taux de base, cas comparables | D1 | VII |
| `distance_temoins` | La distance, les témoins, la défocalisation, le tri des émotions | decision_personnelle | VII |

