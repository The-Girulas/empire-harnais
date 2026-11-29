# Étape 2 · Cadrer

Mouvement : Comprendre.
Porte : P1 Mission comprise, fermée par l'orchestrateur ; le Monarque, en campagne.

## Entrée

La fiche de classement.

## Ce qu'elle doit trancher

1. L'énoncé : obtenir X, d'ici telle date, pour Y. Un « oui ou non » devient un « lequel parmi ».
2. L'intention en trois lignes : le but, l'état final, ce qu'on ne fait pas.
3. La destination, et les critères de réussite, chacun vérifiable par une commande, une pièce ou le Monarque.
4. Les contraintes, l'appétit, le hors périmètre, l'échéance.
5. L'interrogatoire, jusqu'à ce qu'aucune question utile ne reste.
6. Le rétro-briefing : celui qui exécutera redit la mission avec ses mots ; l'écart se corrige avant d'agir.

## Sortie : l'ordre de mission

Fichier conseillé : `mission.md`. Gabarit : `templates/etape-02-cadrer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `enonce` | texte |   | oui | obtenir X, d'ici telle date, pour Y |
| `intention` | objet |   | oui |   |
| `intention.but` | texte |   | oui |   |
| `intention.etat_final` | texte |   | oui |   |
| `intention.exclusions` | texte |   | oui | ce qu'on ne fait pas |
| `destination` | texte |   | oui |   |
| `criteres_reussite` | liste |   | oui |   |
| `criteres_reussite[].critere` | texte |   | oui |   |
| `criteres_reussite[].verifie_par` | choix | commande \| piece \| monarque | oui |   |
| `criteres_reussite[].verification` | texte |   | oui | la commande, la pièce ou la question posée |
| `contraintes` | liste |   | oui, vide permis |   |
| `appetit` | texte |   | oui |   |
| `hors_perimetre` | liste |   | oui |   |
| `echeance` | date AAAA-MM-JJ |   | oui |   |
| `backbrief` | objet |   | oui |   |
| `backbrief.redit_par` | texte |   | oui |   |
| `backbrief.ecart` | choix | aucun \| corrige | oui |   |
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

- Le bloc d'intention (`intention`) tient en au plus N lignes non vides (réglage `patron.bloc_intention_lignes`).

## Test de sortie

L'exécutant a redit la mission sans écart restant ; chaque critère se vérifie par une commande, une pièce ou le Monarque.

## À lire à la demande

- `references/decision-cadre-et-options.md` : aux étapes 2 à 4 de toute décision de palier D1 ou plus : le cadrage, les objectifs en cinq passes, les critères de processus.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `interrogatoire` | L'interrogatoire : la frontière de questions, chacune avec sa recommandation | quete | V |
| `backbrief` | Le rétro-briefing : la mission redite | quete | V |
| `intention` | L'intention en trois lignes : but, état final, ce qu'on ne fait pas | quete | XVIII |
| `objectifs_cinq_passes` | Les objectifs en cinq passes | D1 | VII |
| `heilmeier` | Les huit questions de Heilmeier | recherche | VI |
| `rendez_vous_c0` | Le rendez-vous C0 | long_cours | XVIII |

