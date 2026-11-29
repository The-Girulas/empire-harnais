# Étape 12 · Clore

Mouvement : Conclure.
Porte : P9 Clôture, fermée par l'orchestrateur.

## Entrée

La livraison acceptée.

## Ce qu'elle doit trancher

1. Les accès sont-ils révoqués, les cartes closes, le dossier archivé ?
2. Le débrief en quatre questions : que devait-il se passer, que s'est-il passé, pourquoi l'écart, que fait-on autrement ?
3. Quelle règle change ? Une leçon qui ne modifie aucun fichier n'est pas apprise.
4. Ce cas est-il la deuxième fois ? Alors un playbook (règle de la Maréchale).

## Sortie : le débrief et les leçons gravées

Fichier conseillé : `debrief.md`. Gabarit : `templates/etape-12-clore.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `demobilisation` | objet |   | oui |   |
| `demobilisation.acces_revoques` | true ou false | true | oui |   |
| `demobilisation.cartes_closes` | true ou false | true | oui |   |
| `demobilisation.archive` | texte |   | oui |   |
| `debrief` | objet |   | oui |   |
| `debrief.prevu` | texte |   | oui | que devait-il se passer ? |
| `debrief.constate` | texte |   | oui | que s'est-il passé ? |
| `debrief.ecart` | texte |   | oui | pourquoi l'écart ? |
| `debrief.autrement` | texte |   | oui | que fait-on autrement ? |
| `lecons` | liste |   | oui, vide permis |   |
| `lecons[].lecon` | texte |   | oui |   |
| `lecons[].fichier` | texte |   | oui | le fichier qui change |
| `lecons[].commit` | texte |   | oui | le commit qui la grave |
| `sans_lecon` | texte |   | non | la raison, si aucune leçon |
| `playbook` | texte |   | oui | écrit, corrigé, ou « aucun » avec sa raison |
| `problemes_transferes` | liste |   | oui, vide permis |   |
| `problemes_transferes[].probleme` | texte |   | oui |   |
| `problemes_transferes[].responsable` | texte |   | oui |   |
| `passation` | objet |   | non | exigé aux étapes de patron.fin.etapes, quand le niveau est dans patron.fin.niveaux : de quoi reprendre la carte sans la relire |
| `passation.etat` | choix | termine \| budget \| bloque | oui | termine ; budget, le budget est atteint ; bloque. L'impossible prend la forme impossible: {raison, preuve} |
| `passation.resume` | texte |   | oui | ce qui a changé |
| `passation.fichiers_changes` | liste |   | oui, vide permis | les fichiers changés |
| `passation.verification` | texte |   | oui | comment c'est vérifié |
| `passation.dependances` | liste |   | oui, vide permis |   |
| `passation.notes_reprise` | texte |   | oui | comment reprendre |
| `passation.risque_residuel` | texte |   | oui | quel risque reste ouvert |
| `passation.raison_blocage` | texte |   | non | exigée si etat = bloque |
| `passation.budget_atteint` | texte |   | non | exigé si etat = budget |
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

- Si `passation.etat` = bloque : `passation.raison_blocage` exigé.
- Si `passation.etat` = budget : `passation.budget_atteint` exigé.
- Si `lecons` est vide, `sans_lecon` est exigé.
- `passation` est exigé quand le niveau est dans `patron.fin.niveaux` et l'étape 12 dans `patron.fin.etapes`.

## Test de sortie

Accès révoqués, cartes closes, archive faite ; débrief en quatre questions ; chaque leçon gravée dans un fichier par un commit, ou « pas de leçon » avec sa raison ; problèmes ouverts transférés ; au niveau réglé, la passation.

## À retenir

- Une carte finie ne se rouvre jamais. La suite est une carte fille, liée à la carte finie par `parents`, dont l'en-tête porte `resume_parent` et `passation_parent`.

## À lire à la demande

- `references/decision-pieges-et-mythes.md` : à l'étape 12, pour la revue de la décision et la mise à jour des bibliothèques.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `debrief` | Le débrief en quatre questions | quete | V |
| `revue_decision` | La revue de décision : processus et résultat séparés | D1 | VII |
| `regle_marechale` | La règle de la Maréchale | toujours | IX |
| `retex_exercice` | Le retour d'expérience sous 72 heures et 30 jours ; l'exercice trimestriel | toute_crise | VIII |
| `revues_personnelles` | Les revues à deux semaines, deux mois et six mois | decision_personnelle | VII |

